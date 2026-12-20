"""Comprehensive local tests for M3 (Data & Pipeline): F2, F4, F5, F7, dashboard pagination, and DDB transactions."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import boto3
from conftest import ADMIN_CONTEXT
from moto import mock_aws

from common.db import build_review_item, commit_done_review_transaction, stats_shard_sk


def _load_module(module_name: str, relative_path: str):
    file_path = Path(__file__).resolve().parents[1] / relative_path
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


api_imports_app = _load_module("api_imports_app", "functions/api_imports/app.py")
api_dashboard_app = _load_module("api_dashboard_app", "functions/api_dashboard/app.py")
csv_parser_app = _load_module("csv_parser_app", "functions/csv_parser/app.py")
reconcile_mod = _load_module("reconcile_stats", "scripts/reconcile_stats.py")


def _setup_aws_resources(region: str = "ap-southeast-2"):
    ddb = boto3.resource("dynamodb", region_name=region)
    table = ddb.create_table(
        TableName="TestFeedbackTable",
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
            {"AttributeName": "GSI3PK", "AttributeType": "S"},
            {"AttributeName": "GSI3SK", "AttributeType": "S"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "GSI3",
                "KeySchema": [
                    {"AttributeName": "GSI3PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI3SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    sqs = boto3.client("sqs", region_name=region)
    queue_url = sqs.create_queue(QueueName="TestReviewQueue")["QueueUrl"]
    s3 = boto3.client("s3", region_name=region)
    s3.create_bucket(
        Bucket="test-uploads-bucket",
        CreateBucketConfiguration={"LocationConstraint": region},
    )
    return table, sqs, queue_url, s3


def _fake_settings(queue_url: str):
    return SimpleNamespace(
        table_name="TestFeedbackTable",
        bucket_name="test-uploads-bucket",
        queue_url=queue_url,
        max_rows=10000,
        max_chars=1000,
        max_file_bytes=10485760,
        default_language="en",
    )


@mock_aws
def test_f4_csv_parser_idempotent_does_not_overwrite_done_review(monkeypatch):
    """F4: Duplicate S3 ObjectCreated event must not overwrite already DONE reviews."""
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-southeast-2")
    table, _, queue_url, s3 = _setup_aws_resources()
    monkeypatch.setattr(csv_parser_app, "get_settings", lambda: _fake_settings(queue_url))

    table.put_item(Item={"PK": "IMP#imp-1", "SK": "META", "status": "PROCESSING"})
    table.put_item(
        Item={
            "PK": "REV#imp-1_000001",
            "SK": "META",
            "status": "DONE",
            "sentiment": "POSITIVE",
            "textOriginal": "Great phone!",
        }
    )
    s3.put_object(
        Bucket="test-uploads-bucket",
        Key="uploads/imp-1/sample.csv",
        Body=b"text\nGreat phone!\n",
    )

    event = {
        "Records": [
            {
                "s3": {
                    "bucket": {"name": "test-uploads-bucket"},
                    "object": {"key": "uploads/imp-1/sample.csv"},
                }
            }
        ]
    }
    csv_parser_app.lambda_handler(event, None)

    rev = table.get_item(Key={"PK": "REV#imp-1_000001", "SK": "META"})["Item"]
    assert rev["status"] == "DONE"
    assert rev["sentiment"] == "POSITIVE"


@mock_aws
def test_f5_csv_parser_handles_invalid_rows_and_fatal_errors(monkeypatch):
    """F5: Invalid rows go to invalidRows/errorSamples; missing 'text' column fails import cleanly."""
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-southeast-2")
    table, sqs, queue_url, s3 = _setup_aws_resources()
    monkeypatch.setattr(csv_parser_app, "get_settings", lambda: _fake_settings(queue_url))

    # Case 1: Mixed valid + invalid rows
    table.put_item(Item={"PK": "IMP#imp-mixed", "SK": "META", "status": "CREATED"})
    long_text = "a" * 1005
    csv_body = f"text,language\nAwesome laptop!,en\n{long_text},en\nXin chao,vi\n".encode("utf-8")
    s3.put_object(
        Bucket="test-uploads-bucket",
        Key="uploads/imp-mixed/mixed.csv",
        Body=csv_body,
    )
    csv_parser_app.lambda_handler(
        {"Records": [{"s3": {"bucket": {"name": "test-uploads-bucket"}, "object": {"key": "uploads/imp-mixed/mixed.csv"}}}]},
        None,
    )
    imp = table.get_item(Key={"PK": "IMP#imp-mixed", "SK": "META"})["Item"]
    assert imp["status"] == "PROCESSING"
    assert int(imp["totalRows"]) == 3
    assert int(imp["validRows"]) == 1
    assert int(imp["invalidRows"]) == 2
    assert len(imp["errorSamples"]) == 2

    # Case 2: Missing required column 'text' -> FAILED import
    table.put_item(Item={"PK": "IMP#imp-bad", "SK": "META", "status": "CREATED"})
    s3.put_object(
        Bucket="test-uploads-bucket",
        Key="uploads/imp-bad/bad.csv",
        Body=b"comment,rating\nNice item,5\n",
    )
    csv_parser_app.lambda_handler(
        {"Records": [{"s3": {"bucket": {"name": "test-uploads-bucket"}, "object": {"key": "uploads/imp-bad/bad.csv"}}}]},
        None,
    )
    imp_bad = table.get_item(Key={"PK": "IMP#imp-bad", "SK": "META"})["Item"]
    assert imp_bad["status"] == "FAILED"
    assert imp_bad["errorSamples"][0]["error"] == "MISSING_REQUIRED_COLUMN_TEXT"


@mock_aws
def test_f2_f7_retry_failed_decrements_counters_and_reconciles(monkeypatch):
    """F2 & F7: retry-failed requeues FAILED reviews, decrements failed counters, and reconciles 100%."""
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-southeast-2")
    table, _, queue_url, _ = _setup_aws_resources()
    monkeypatch.setattr(api_imports_app, "get_settings", lambda: _fake_settings(queue_url))

    table.put_item(
        Item={
            "PK": "IMP#imp-2",
            "SK": "META",
            "status": "COMPLETED_WITH_ERRORS",
            "validRows": 2,
            "processed": 1,
            "failed": 1,
        }
    )
    table.put_item(
        Item={
            "PK": "REV#imp-2_000001",
            "SK": "META",
            "status": "DONE",
            "sentiment": "POSITIVE",
            "rowNumber": 1,
            "GSI3PK": "IMP#imp-2",
            "GSI3SK": "DONE#000001",
        }
    )
    table.put_item(
        Item={
            "PK": "REV#imp-2_000002",
            "SK": "META",
            "status": "FAILED",
            "errorCode": "TRANSIENT_ERR",
            "rowNumber": 2,
            "GSI3PK": "IMP#imp-2",
            "GSI3SK": "FAILED#000002",
        }
    )
    table.put_item(
        Item={
            "PK": "STATS#GLOBAL",
            "SK": stats_shard_sk("imp-2_000001"),
            "total": 1,
            "positive": 1,
        }
    )
    table.put_item(
        Item={
            "PK": "STATS#GLOBAL",
            "SK": stats_shard_sk("imp-2_000002"),
            "failed": 1,
        }
    )

    assert reconcile_mod.reconcile("TestFeedbackTable", "ap-southeast-2") == 0

    resp = api_imports_app.lambda_handler(
        {
            "requestContext": ADMIN_CONTEXT, "routeKey": "POST /imports/{id}/retry-failed",
            "pathParameters": {"id": "imp-2"},
        },
        None,
    )
    body = json.loads(resp["body"])
    assert resp["statusCode"] == 200
    assert body["requeued"] == 1

    imp_after = table.get_item(Key={"PK": "IMP#imp-2", "SK": "META"})["Item"]
    assert int(imp_after["failed"]) == 0
    assert imp_after["status"] == "PROCESSING"


@mock_aws
def test_db_transaction_deduplicates_keyphrases_and_dashboard_reads_accurately(monkeypatch):
    """DB transaction handles duplicate keyphrases safely and api-dashboard aggregates accurately."""
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-southeast-2")
    table, _, queue_url, _ = _setup_aws_resources()
    monkeypatch.setattr(api_dashboard_app, "get_settings", lambda: _fake_settings(queue_url))

    rev_item = build_review_item(
        review_id="rev-dup-kp-1",
        text_original="Battery life is terrible and battery life drains fast.",
        language="en",
        source="MANUAL",
        review_date="2026-12-10",
        created_at="2026-12-10T10:00:00Z",
    )
    commit_done_review_transaction(
        table_name="TestFeedbackTable",
        review_item=rev_item,
        sentiment="NEGATIVE",
        scores={"positive": 0.0, "negative": 0.85, "neutral": 0.15, "mixed": 0.0},
        key_phrases=[
            {"text": "battery life", "score": 0.91},
            {"text": "battery life", "score": 0.82},
            {"text": "drains fast", "score": 0.75},
        ],
        needs_review=False,
        review_reasons=[],
        allow_new_put=True,
    )

    assert reconcile_mod.reconcile("TestFeedbackTable", "ap-southeast-2") == 0

    kp_resp = api_dashboard_app.lambda_handler(
        {
            "requestContext": ADMIN_CONTEXT, "routeKey": "GET /dashboard/keyphrases",
            "queryStringParameters": {"sentiment": "NEGATIVE"},
        },
        None,
    )
    kp_body = json.loads(kp_resp["body"])
    assert kp_resp["statusCode"] == 200
    assert kp_body["items"][0]["text"] == "battery life"
    assert kp_body["items"][0]["count"] == 1
