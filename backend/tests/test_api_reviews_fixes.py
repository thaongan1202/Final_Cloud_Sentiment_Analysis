"""Unit tests for POST /reviews rating validation, 502 stats accounting, and /retry reconciliation."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import boto3
from conftest import ADMIN_CONTEXT
from moto import mock_aws

from common.db import stats_shard_sk


def _load_module(module_name: str, relative_path: str):
    file_path = Path(__file__).resolve().parents[1] / relative_path
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


api_reviews_app = _load_module("api_reviews_fixes_app", "functions/api_reviews/app.py")
reconcile_mod = _load_module("reconcile_stats_fixes", "scripts/reconcile_stats.py")


def _setup_table(region: str = "ap-southeast-2"):
    ddb = boto3.resource("dynamodb", region_name=region)
    return ddb.create_table(
        TableName="TestFeedbackTable",
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )


def _fake_settings():
    return SimpleNamespace(
        table_name="TestFeedbackTable",
        bucket_name="test-uploads-bucket",
        queue_url="",
        max_rows=10000,
        max_chars=1000,
        max_file_bytes=10485760,
        default_language="en",
        confidence_threshold=0.55,
        kp_min_score=0.20,
        shard_count=10,
    )


@mock_aws
def test_api_reviews_rating_validation_and_retry_reconciles(monkeypatch):
    """POST /reviews validates rating; 502 + single-review retry keep STATS#GLOBAL & IMP# consistent."""
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-southeast-2")
    table = _setup_table()
    monkeypatch.setattr(api_reviews_app, "get_settings", _fake_settings)

    # 1. Invalid rating returns 400 instead of 500
    bad_num = api_reviews_app.lambda_handler(
        {"requestContext": ADMIN_CONTEXT, "routeKey": "POST /reviews", "body": json.dumps({"text": "Good!", "rating": 9})},
        None,
    )
    assert bad_num["statusCode"] == 400
    assert json.loads(bad_num["body"])["error"] == "INVALID_RATING"

    bad_str = api_reviews_app.lambda_handler(
        {"requestContext": ADMIN_CONTEXT, "routeKey": "POST /reviews", "body": json.dumps({"text": "Good!", "rating": "abc"})},
        None,
    )
    assert bad_str["statusCode"] == 400
    assert json.loads(bad_str["body"])["error"] == "INVALID_RATING"

    # 2. Failed POST /reviews writes FAILED review + increments STATS#GLOBAL.failed
    def _boom(*args, **kwargs):
        raise RuntimeError("nlp crashed")

    monkeypatch.setattr(api_reviews_app, "analyze_text", _boom)
    fail_resp = api_reviews_app.lambda_handler(
        {
            "requestContext": ADMIN_CONTEXT, "routeKey": "POST /reviews",
            "body": json.dumps({"text": "Great sound, but battery is weak.", "rating": 3}),
        },
        None,
    )
    assert fail_resp["statusCode"] == 502
    failed_id = json.loads(fail_resp["body"])["reviewId"]
    assert reconcile_mod.reconcile("TestFeedbackTable", "ap-southeast-2") == 0

    # 3. Retry manual FAILED review -> DONE, returns needsReview/reviewReasons, decrements failed to 0
    monkeypatch.undo()
    monkeypatch.setattr(api_reviews_app, "get_settings", _fake_settings)
    retry_resp = api_reviews_app.lambda_handler(
        {"requestContext": ADMIN_CONTEXT, "routeKey": "POST /reviews/{id}/retry", "pathParameters": {"id": failed_id}},
        None,
    )
    assert retry_resp["statusCode"] == 200
    retry_body = json.loads(retry_resp["body"])
    assert retry_body["status"] == "DONE"
    assert "needsReview" in retry_body and "reviewReasons" in retry_body
    assert "reviewDate" in retry_body
    assert reconcile_mod.reconcile("TestFeedbackTable", "ap-southeast-2") == 0

    # 4. Retry single FAILED review from COMPLETED_WITH_ERRORS import -> finalizes to COMPLETED
    table.put_item(
        Item={
            "PK": "IMP#imp-single-retry",
            "SK": "META",
            "status": "COMPLETED_WITH_ERRORS",
            "validRows": 1,
            "processed": 0,
            "failed": 1,
        }
    )
    table.put_item(
        Item={
            "PK": "REV#imp-single-retry_000001",
            "SK": "META",
            "status": "FAILED",
            "errorCode": "TRANSIENT_ERR",
            "textOriginal": "Excellent quality and fast delivery!",
            "reviewDate": "2026-12-10",
            "importId": "imp-single-retry",
            "rowNumber": 1,
            "GSI3PK": "IMP#imp-single-retry",
            "GSI3SK": "FAILED#000001",
        }
    )
    table.update_item(
        Key={"PK": "STATS#GLOBAL", "SK": stats_shard_sk("imp-single-retry_000001")},
        UpdateExpression="ADD failed :one",
        ExpressionAttributeValues={":one": 1},
    )
    imp_retry = api_reviews_app.lambda_handler(
        {"requestContext": ADMIN_CONTEXT, "routeKey": "POST /reviews/{id}/retry", "pathParameters": {"id": "imp-single-retry_000001"}},
        None,
    )
    assert imp_retry["statusCode"] == 200
    imp_after = table.get_item(Key={"PK": "IMP#imp-single-retry", "SK": "META"})["Item"]
    assert imp_after["status"] == "COMPLETED"
    assert int(imp_after["processed"]) == 1
    assert int(imp_after["failed"]) == 0
    assert reconcile_mod.reconcile("TestFeedbackTable", "ap-southeast-2") == 0
