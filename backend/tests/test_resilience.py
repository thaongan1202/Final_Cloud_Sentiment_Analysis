"""Boundary and recovery tests using isolated tables, queues and buckets."""

import json
import os
from unittest.mock import Mock

from moto import mock_aws

from common.analyzer import analyze_text
from common.text_utils import compute_needs_review
from common.db import get_table
from test_pipeline_e2e import _load_lambda, _setup_aws_resources
from test_regression import event


def call(module, route, expected=200, **args):
    result = module.lambda_handler(event(route, **args), None)
    assert result["statusCode"] == expected, result
    return json.loads(result["body"])


def test_domain_sentiment():
    for text, label in [
        ("My kettle stopped working.", "NEGATIVE"),
        ("The housing is sturdy but the reservoir leaks.", "MIXED"),
        ("This adapter doesn’t fit.", "NEGATIVE"),
        ("Wow, fantastic craftsmanship!", "POSITIVE"),
        ("Wow, perfect seal. It never leaks.", "POSITIVE"),
        ("Oh brilliant, it broke again.", "NEGATIVE"),
        ("Yeah right, excellent printer, the motor failed.", "NEGATIVE"),
        ("It is reliable and affordable.", "POSITIVE"),
        ("The carton contains six units.", "NEUTRAL"),
    ]:
        result = analyze_text(text)
        assert result["textNormalized"] == text
        assert result["sentiment"] == label
        _, reasons = compute_needs_review(
            text=text, sentiment=label, scores=result["scores"]
        )
        assert ("SUSPECTED_IRONY" in reasons) == text.startswith(
            ("Oh brilliant", "Yeah right")
        )
        assert abs(sum(result["scores"].values()) - 1) < 0.001


def test_csv_headers_and_metadata():
    parse = _load_lambda("csv_parser").parse_csv_bytes

    def rows(data):
        return parse(
            raw_bytes=data,
            import_id="a",
            max_rows=2,
            max_chars=1000,
            default_language="en",
        )

    for header in [b"text,text", b"text, text "]:
        assert rows(header + b"\nhello,world")[-1] == "DUPLICATE_COLUMN_NAMES"
    assert rows(b"text,\nhello,world")[-1] == "INVALID_CSV_HEADERS"
    assert rows(b"text,productId\nOK," + b"a" * 513)[3][0]["error"] == "INVALID_PRODUCT"
    call(
        _load_lambda("api_reviews"),
        "POST /reviews",
        400,
        body={"text": "Hi", "productName": []},
    )


@mock_aws
def test_csv_overwrite_and_stale_failure():
    s3, _, _ = _setup_aws_resources()
    api = _load_lambda("api_imports")
    parser = _load_lambda("csv_parser")
    bucket = os.environ["BUCKET_NAME"]
    data = call(api, "POST /imports", 201, body={"fileName": "a.csv", "fileSize": 20})
    assert "ap-southeast-2" in data["presignedPost"]["url"]
    key = data["s3Key"]
    token = s3.put_object(Bucket=bucket, Key=key, Body=b"text\nHello")["ETag"]
    obj = {"key": key, "eTag": "stale"}
    payload = {"Records": [{"s3": {"object": obj, "bucket": {"name": bucket}}}]}

    def status():
        return call(api, "GET /imports/{id}", pathParameters={"id": data["importId"]})

    parser.lambda_handler(payload, None)
    assert status()["status"] == "CREATED"
    obj["eTag"] = token
    parser.lambda_handler(payload, None)
    obj["eTag"] = s3.put_object(Bucket=bucket, Key=key, Body=b"text\nX\nY")["ETag"]
    parser.lambda_handler(payload, None)
    parser._fail_import(os.environ["TABLE_NAME"], data["importId"], "STALE")
    assert status()["validRows"] == 1 and status()["status"] == "PROCESSING"


@mock_aws
def test_all_rows_rejected():
    s3, _, _ = _setup_aws_resources()
    api = _load_lambda("api_imports")
    bucket = os.environ["BUCKET_NAME"]
    data = call(api, "POST /imports", 201, body={"fileName": "bad.csv", "fileSize": 20})
    key = data["s3Key"]
    s3.put_object(Bucket=bucket, Key=key, Body=b"text,rating\nHi,9")
    _load_lambda("csv_parser").lambda_handler(
        {"Records": [{"s3": {"object": {"key": key}, "bucket": {"name": bucket}}}]},
        None,
    )
    batch = call(api, "GET /imports/{id}", pathParameters={"id": data["importId"]})
    assert batch["invalidRows"] == 1 and batch["completedAt"]
    assert batch["status"] == "COMPLETED_WITH_ERRORS"


@mock_aws
def test_retry_cursor_and_history(monkeypatch):
    _setup_aws_resources()
    api = _load_lambda("api_imports")
    table = get_table(os.environ["TABLE_NAME"])
    for name in ("a", "b"):
        table.put_item(
            Item={
                "PK": "IMP#" + name,
                "SK": "META",
                "GSI2PK": "IMPORTS",
                "GSI2SK": name,
                "status": "PROCESSING",
            }
        )
    page = call(api, "GET /imports", queryStringParameters={"limit": "1"})
    other = call(
        api, "GET /imports", queryStringParameters={"cursor": page["nextCursor"]}
    )
    assert [result["items"][0]["importId"] for result in (page, other)] == ["b", "a"]
    for i in range(21):
        table.put_item(
            Item={
                "PK": f"REV#a_{i:06}",
                "SK": "META",
                "status": "PENDING",
                "GSI3PK": "IMP#a",
                "GSI3SK": f"PENDING#{i:06}",
                "rowNumber": i,
            }
        )
    sent = []

    def send(url, messages):
        sent.extend(m["reviewId"] for m in messages)
        return len(messages)

    monkeypatch.setattr(api, "_send_sqs_batches", send)
    route = "POST /imports/{id}/retry-failed"
    cursor = None
    for n in (10, 10, 1):
        result = call(
            api,
            route,
            pathParameters={"id": "a"},
            queryStringParameters={"cursor": cursor},
        )
        assert result["requeued"] == n
        cursor = result["nextCursor"]
        if cursor:
            call(
                api,
                route,
                400,
                pathParameters={"id": "b"},
                queryStringParameters={"cursor": cursor},
            )
    assert cursor is None and len(set(sent)) == len(sent) == 21


@mock_aws
def test_partial_worker_and_finalize(monkeypatch):
    _setup_aws_resources()
    worker = _load_lambda("sentiment_worker")
    table = get_table(os.environ["TABLE_NAME"])
    for rid in ["bad", "ok"]:
        table.put_item(
            Item={"PK": "REV#" + rid, "SK": "META", "status": "DONE", "importId": rid}
        )
    original = worker.claim_review_for_processing

    def claim(**kwargs):
        if kwargs["review_id"] == "busy":
            raise TimeoutError
        return original(**kwargs)

    def finalize(**kwargs):
        if kwargs["import_id"] == "bad":
            raise TimeoutError

    monkeypatch.setattr(worker, "claim_review_for_processing", claim)
    monkeypatch.setattr(worker, "maybe_finalize_import", finalize)
    records = [
        {"messageId": rid, "body": json.dumps({"reviewId": rid})}
        for rid in ("busy", "ok", "missing", "bad")
    ]
    records.insert(0, {"messageId": "malformed", "body": "{"})
    failed = worker.lambda_handler({"Records": records}, None)["batchItemFailures"]
    assert [x["itemIdentifier"] for x in failed] == [
        "malformed",
        "busy",
        "missing",
        "bad",
    ]


@mock_aws
def test_filtered_pages_and_flag_actor():
    _setup_aws_resources()
    api = _load_lambda("api_reviews")
    table = get_table(os.environ["TABLE_NAME"])
    for i in range(10):
        table.put_item(
            Item={
                "PK": f"REV#{i}",
                "SK": "META",
                "GSI2PK": "MONTH#2026-12",
                "GSI2SK": f"2026-12-01#{i}",
                "textSearch": "needle" if i in (0, 1) else "other",
            }
        )
    args = {"q": "needle", "limit": "1", "month": "2026-12"}
    page = call(api, "GET /reviews", queryStringParameters=args)
    assert page["nextCursor"] and not page["items"]
    args["cursor"] = page["nextCursor"]
    page = call(api, "GET /reviews", queryStringParameters=args)
    assert page["items"][0]["reviewId"] == "1"
    call(api, "GET /reviews", 400, queryStringParameters={**args, "month": "2026-11"})
    args["cursor"] = page["nextCursor"]
    assert (
        call(api, "GET /reviews", queryStringParameters=args)["items"][0]["reviewId"]
        == "0"
    )
    request = event(
        "PATCH /reviews/{id}", pathParameters={"id": "0"}, body={"needsReview": True}
    )
    request["requestContext"] = {
        "authorizer": {"jwt": {"claims": {"sub": "actor", "cognito:groups": ["admin"]}}}
    }
    assert api.lambda_handler(request, None)["statusCode"] == 200
    item = table.get_item(Key={"PK": "REV#0", "SK": "META"})["Item"]
    assert item["flagUpdatedBy"] == "actor" and item["flagUpdatedAt"]


def test_invalid_ranges():
    for api, route in [
        ("api_reviews", "GET /reviews"),
        ("api_dashboard", "GET /dashboard/timeseries"),
    ]:
        for first, last in [("2026-02-29", "2026-03-01"), ("2026-12-31", "2026-12-30")]:
            call(
                _load_lambda(api),
                route,
                400,
                queryStringParameters={"from": first, "to": last},
            )


def test_dashboard_pages(monkeypatch):
    api = _load_lambda("api_dashboard")
    table = Mock()
    monkeypatch.setattr(api, "get_table", lambda name: table)
    table.query.side_effect = [
        {
            "Items": [{"SK": str(i), "count": i} for i in range(22)],
            "LastEvaluatedKey": {"SK": "last"},
        },
        {"Items": [{"SK": "winner", "count": 100}]},
        {
            "Items": [{"SK": "2026-12-01", "total": 1}],
            "LastEvaluatedKey": {"SK": "last"},
        },
        {"Items": [{"SK": "2026-12-02", "total": 2}]},
    ]
    items = call(api, "GET /dashboard/keyphrases")["items"]
    assert len(items) == 20 and items[0]["text"] == "winner" and items[-1]["count"] == 3
    assert table.query.call_args.kwargs["ExclusiveStartKey"] == {"SK": "last"}
    assert len(call(api, "GET /dashboard/timeseries")["items"]) == 2
