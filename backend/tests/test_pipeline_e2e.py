"""End-to-end mocked AWS tests (moto DynamoDB + S3 + SQS) for Flow A, Flow B, idempotency, and sharded counters."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import boto3
from conftest import ADMIN_CONTEXT
from moto import mock_aws


def _load_lambda(name: str):
    app_path = Path(__file__).resolve().parent.parent / "functions" / name / "app.py"
    spec = importlib.util.spec_from_file_location(f"{name}_e2e_app", app_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _setup_aws_resources():
    ddb = boto3.client("dynamodb", region_name="ap-southeast-2")
    ddb.create_table(
        TableName=os.environ["TABLE_NAME"],
        BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
            {"AttributeName": "GSI1PK", "AttributeType": "S"},
            {"AttributeName": "GSI1SK", "AttributeType": "S"},
            {"AttributeName": "GSI2PK", "AttributeType": "S"},
            {"AttributeName": "GSI2SK", "AttributeType": "S"},
            {"AttributeName": "GSI3PK", "AttributeType": "S"},
            {"AttributeName": "GSI3SK", "AttributeType": "S"},
        ],
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "GSI1",
                "KeySchema": [
                    {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
            {
                "IndexName": "GSI2",
                "KeySchema": [
                    {"AttributeName": "GSI2PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI2SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
            {
                "IndexName": "GSI3",
                "KeySchema": [
                    {"AttributeName": "GSI3PK", "KeyType": "HASH"},
                    {"AttributeName": "GSI3SK", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            },
        ],
    )
    s3 = boto3.client("s3", region_name="ap-southeast-2")
    s3.create_bucket(
        Bucket=os.environ["BUCKET_NAME"],
        CreateBucketConfiguration={"LocationConstraint": "ap-southeast-2"},
    )
    sqs = boto3.client("sqs", region_name="ap-southeast-2")
    q_url = sqs.create_queue(QueueName="feedback-test-queue")["QueueUrl"]
    os.environ["QUEUE_URL"] = q_url
    return s3, sqs, q_url


@mock_aws
def test_flow_a_and_dashboard_summary() -> None:
    _setup_aws_resources()
    api_reviews = _load_lambda("api_reviews")
    api_dashboard = _load_lambda("api_dashboard")

    resp = api_reviews.lambda_handler(
        {
            "requestContext": ADMIN_CONTEXT, "routeKey": "POST /reviews",
            "body": json.dumps(
                {
                    "text": "Excellent coffee maker, heats up super fast and very quiet!",
                    "rating": 5,
                    "productId": "P100",
                    "reviewDate": "2026-12-03",
                }
            ),
        },
        None,
    )
    assert resp["statusCode"] == 201
    created = json.loads(resp["body"])
    assert created["sentiment"] == "POSITIVE"
    assert created["status"] == "DONE"

    dash = api_dashboard.lambda_handler({"requestContext": ADMIN_CONTEXT, "routeKey": "GET /dashboard/summary"}, None)
    assert dash["statusCode"] == 200
    summary = json.loads(dash["body"])
    assert summary["total"] == 1
    assert summary["positive"] == 1
    assert summary["satisfactionRate"] == 1.0


@mock_aws
def test_flow_b_csv_to_worker_and_idempotency() -> None:
    s3, sqs, q_url = _setup_aws_resources()
    api_imports = _load_lambda("api_imports")
    csv_parser = _load_lambda("csv_parser")
    worker = _load_lambda("sentiment_worker")
    api_dashboard = _load_lambda("api_dashboard")

    # 1. Create import & get presigned POST
    imp_resp = api_imports.lambda_handler(
        {
            "requestContext": ADMIN_CONTEXT, "routeKey": "POST /imports",
            "body": json.dumps({"fileName": "batch.csv", "fileSize": 256}),
        },
        None,
    )
    assert imp_resp["statusCode"] == 201
    imp_data = json.loads(imp_resp["body"])
    import_id = imp_data["importId"]
    s3_key = imp_data["s3Key"]

    # 2. Upload CSV directly to S3 and invoke csv_parser
    csv_body = (
        "text,rating,created_at\n"
        '"Awesome blender, super smooth!",5,2026-12-03\n'
        '"Broken handle out of the box, terrible!",1,2026-12-03\n'
    ).encode("utf-8")
    s3.put_object(Bucket=os.environ["BUCKET_NAME"], Key=s3_key, Body=csv_body)

    csv_parser.lambda_handler(
        {
            "Records": [
                {
                    "s3": {
                        "bucket": {"name": os.environ["BUCKET_NAME"]},
                        "object": {"key": s3_key},
                    }
                }
            ]
        },
        None,
    )

    # 3. Consume SQS messages with sentiment_worker
    msgs = sqs.receive_message(QueueUrl=q_url, MaxNumberOfMessages=10).get("Messages", [])
    assert len(msgs) == 2

    sqs_event = {
        "Records": [
            {
                "messageId": m["MessageId"],
                "body": m["Body"],
                "attributes": {"ApproximateReceiveCount": "1"},
            }
            for m in msgs
        ]
    }
    res = worker.lambda_handler(sqs_event, None)
    assert res == {"batchItemFailures": []}

    # 4. Idempotency check (F3): deliver exact same SQS batch again -> counts MUST NOT double!
    res_dup = worker.lambda_handler(sqs_event, None)
    assert res_dup == {"batchItemFailures": []}

    # 5. Verify import status COMPLETED & dashboard counts == 2
    imp_status = json.loads(
        api_imports.lambda_handler(
            {"requestContext": ADMIN_CONTEXT, "routeKey": "GET /imports/{id}", "pathParameters": {"id": import_id}},
            None,
        )["body"]
    )
    assert imp_status["status"] == "COMPLETED"
    assert imp_status["processed"] == 2

    summary = json.loads(
        api_dashboard.lambda_handler({"requestContext": ADMIN_CONTEXT, "routeKey": "GET /dashboard/summary"}, None)["body"]
    )
    assert summary["total"] == 2
    assert summary["positive"] == 1
    assert summary["negative"] == 1

    # 6. S3 event replay (at-least-once delivery): the same ObjectCreated event arrives again.
    #    Already-DONE reviews must stay DONE and dashboard totals must not change.
    s3_event = {
        "Records": [
            {
                "s3": {
                    "bucket": {"name": os.environ["BUCKET_NAME"]},
                    "object": {"key": s3_key},
                }
            }
        ]
    }
    csv_parser.lambda_handler(s3_event, None)
    replay_msgs = sqs.receive_message(QueueUrl=q_url, MaxNumberOfMessages=10).get("Messages", [])
    assert replay_msgs == []

    table = boto3.resource("dynamodb", region_name="ap-southeast-2").Table(os.environ["TABLE_NAME"])
    for row in (1, 2):
        item = table.get_item(Key={"PK": f"REV#{import_id}_{row:06d}", "SK": "META"})["Item"]
        assert item["status"] == "DONE"

    summary_after = json.loads(
        api_dashboard.lambda_handler(
            {"requestContext": ADMIN_CONTEXT, "routeKey": "GET /dashboard/summary"}, None
        )["body"]
    )
    assert summary_after["total"] == 2
    imp_after = json.loads(
        api_imports.lambda_handler(
            {"requestContext": ADMIN_CONTEXT, "routeKey": "GET /imports/{id}", "pathParameters": {"id": import_id}},
            None,
        )["body"]
    )
    assert imp_after["status"] == "COMPLETED"


@mock_aws
def test_csv_parser_resumes_after_partial_failure() -> None:
    """If the first attempt stopped before queueing (status PARSING), a retry still finishes the import."""
    s3, sqs, q_url = _setup_aws_resources()
    api_imports = _load_lambda("api_imports")
    csv_parser = _load_lambda("csv_parser")

    imp_data = json.loads(
        api_imports.lambda_handler(
            {"requestContext": ADMIN_CONTEXT, "routeKey": "POST /imports", "body": json.dumps({"fileName": "r.csv", "fileSize": 64})},
            None,
        )["body"]
    )
    import_id, s3_key = imp_data["importId"], imp_data["s3Key"]
    s3.put_object(
        Bucket=os.environ["BUCKET_NAME"], Key=s3_key, Body=b"text\nGreat value for money\n"
    )

    table = boto3.resource("dynamodb", region_name="ap-southeast-2").Table(os.environ["TABLE_NAME"])
    # Simulate a crash right after the claim: import is PARSING, nothing queued yet.
    table.update_item(
        Key={"PK": f"IMP#{import_id}", "SK": "META"},
        UpdateExpression="SET #st = :p",
        ExpressionAttributeNames={"#st": "status"},
        ExpressionAttributeValues={":p": "PARSING"},
    )
    event = {
        "Records": [
            {"s3": {"bucket": {"name": os.environ["BUCKET_NAME"]}, "object": {"key": s3_key}}}
        ]
    }
    csv_parser.lambda_handler(event, None)
    msgs = sqs.receive_message(QueueUrl=q_url, MaxNumberOfMessages=10).get("Messages", [])
    assert len(msgs) == 1
    imp = table.get_item(Key={"PK": f"IMP#{import_id}", "SK": "META"})["Item"]
    assert imp["status"] == "PROCESSING"
    assert "queuedAt" in imp
