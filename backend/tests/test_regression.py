"""Regression checks for admin authorization, data validation and retry safety."""

import json
import os

import pytest
from botocore.exceptions import ClientError
from moto import mock_aws

from common.config import get_settings
from common.db import get_table, mark_review_failed, stats_shard_sk
from conftest import ADMIN_CONTEXT
from test_pipeline_e2e import _load_lambda, _setup_aws_resources


def event(route, **kwargs):
    return {"requestContext": ADMIN_CONTEXT, "routeKey": route, **kwargs}


def test_admin_only():
    for module in ("api_reviews", "api_imports", "api_dashboard"):
        call = _load_lambda(module).lambda_handler
        assert call({"headers": {"cognito:groups": "admin"}}, None)["statusCode"] == 401
        for groups, expected in [
            (["staff"], 403),
            ("[administrator]", 403),
            ("[staff admin]", 404),
        ]:
            ctx = {"authorizer": {"jwt": {"claims": {"cognito:groups": groups}}}}
            assert call({"requestContext": ctx}, None)["statusCode"] == expected


def test_invalid_http_input():
    reviews = _load_lambda("api_reviews").lambda_handler
    imports = _load_lambda("api_imports").lambda_handler
    for body in [
        "{",
        "[]",
        {"text": None},
        {"text": "Hi", "rating": 2.9},
        {"text": "Hi", "reviewDate": "2026-02-30"},
        {"text": "Hi", "language": 1},
    ]:
        assert reviews(event("POST /reviews", body=body), None)["statusCode"] == 400
    assert (
        reviews(event("PATCH /reviews/{id}", body={"needsReview": "false"}), None)["statusCode"]
        == 400
    )
    assert (
        imports(event("POST /imports", body={"fileName": "a.csv", "fileSize": "bad"}), None)[
            "statusCode"
        ]
        == 400
    )
    for handler, route in [(reviews, "GET /reviews"), (imports, "GET /imports")]:
        assert (
            handler(event(route, queryStringParameters={"limit": "bad"}), None)["statusCode"] == 400
        )
    assert (
        reviews(event("GET /reviews", queryStringParameters={"cursor": "!"}), None)["statusCode"]
        == 400
    )


def test_csv_invalid_fields():
    parse = _load_lambda("csv_parser").parse_csv_bytes

    def run(raw):
        return parse(
            raw_bytes=raw, import_id="a", max_rows=10, max_chars=1000, default_language="en"
        )

    assert run(b"text\n")[-1] == "EMPTY_CSV"
    assert run(b'text\n"oops')[-1] == "INVALID_CSV"
    rows, total, bad, samples, err = run(
        b"text,rating,created_at\nGreat,5.0,2026-12-18\nBad,inf,\nNo,4,2026-02-29\nOops,4,,extra"
    )
    assert (len(rows), total, bad, err) == (1, 4, 3, None)
    assert [r["error"] for r in samples] == ["INVALID_RATING", "INVALID_DATE", "EXTRA_COLUMNS"]


@mock_aws
def test_stale_retry_and_rollback():
    _setup_aws_resources()
    reset = _load_lambda("api_imports")._reset_for_retry
    settings = get_settings()
    table = get_table(settings.table_name)
    key = {"PK": "REV#a_000001", "SK": "META"}
    stale = {**key, "status": "FAILED", "rowNumber": 1}
    table.put_item(Item={**stale, "status": "DONE"})
    assert not reset(settings, stale, "a", 100)
    assert table.get_item(Key=key)["Item"]["status"] == "DONE"
    table.put_item(Item={**stale, "status": "PROCESSING", "leaseExpiresAt": 101})
    assert not reset(settings, {**stale, "status": "PROCESSING"}, "a", 100)
    table.put_item(Item=stale)
    table.put_item(Item={"PK": "STATS#GLOBAL", "SK": stats_shard_sk("a_000001"), "failed": 1})
    with pytest.raises(ClientError):
        reset(settings, stale, "a", 100)
    assert table.get_item(Key=key)["Item"]["status"] == "FAILED"
    table.put_item(Item={"PK": "IMP#a", "SK": "META", "failed": 1})
    assert reset(settings, stale, "a", 100)
    assert not reset(settings, stale, "a", 100)


@mock_aws
def test_partial_queue_failure_is_recoverable(monkeypatch):
    _setup_aws_resources()
    api = _load_lambda("api_imports")
    table = get_table(os.environ["TABLE_NAME"])
    table.put_item(Item={"PK": "IMP#a", "SK": "META", "status": "PROCESSING"})
    table.put_item(
        Item={
            "PK": "REV#a_000001",
            "SK": "META",
            "status": "PENDING",
            "GSI3PK": "IMP#a",
            "GSI3SK": "PENDING#000001",
            "rowNumber": 1,
        }
    )
    request = event("POST /imports/{id}/retry-failed", pathParameters={"id": "a"})
    with monkeypatch.context() as patch:
        patch.setattr(api, "_send_sqs_batches", lambda *args: 0)
        assert api.lambda_handler(request, None)["statusCode"] == 503
    assert json.loads(api.lambda_handler(request, None)["body"])["requeued"] == 1


@mock_aws
def test_failed_discovery_and_pagination():
    _setup_aws_resources()
    api = _load_lambda("api_reviews")
    for rid in ["a", "b"]:
        mark_review_failed(
            table_name=os.environ["TABLE_NAME"],
            review_id=rid,
            error_code="TEST",
            new_review_item={"PK": "REV#" + rid, "SK": "META", "reviewDate": "2026-12-01"},
        )
    query = {"month": "2026-12", "limit": "1"}

    def page():
        return json.loads(
            api.lambda_handler(event("GET /reviews", queryStringParameters=query), None)["body"]
        )

    first = page()
    assert first["items"][0]["status"] == "FAILED"
    query["cursor"] = first["nextCursor"]
    assert first["items"] != page()["items"]
