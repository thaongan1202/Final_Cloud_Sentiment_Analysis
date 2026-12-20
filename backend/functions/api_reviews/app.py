"""Lambda handler for /reviews routes (Flow A sync analysis & review CRUD)."""

from __future__ import annotations

import time
import uuid
from typing import Any

from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError

from common.analyzer import analyze_text
from common.config import get_settings
from common.db import (
    build_review_item,
    commit_done_review_transaction,
    date_only,
    get_table,
    mark_review_failed,
    maybe_finalize_import,
    utc_now_iso,
)
from common.http_utils import (
    decode_cursor,
    encode_cursor,
    valid_cursor,
    admin_api,
    page_limit,
    json_response,
    log_event,
    parse_json_body,
)
from common.text_utils import (
    valid_product,
    compute_needs_review,
    valid_date,
    validate_review_input,
)

VALID_SENTIMENTS = {"POSITIVE", "NEGATIVE", "NEUTRAL", "MIXED"}


def _handle_create_review(event: dict[str, Any], request_id: str) -> dict[str, Any]:
    settings = get_settings()
    body = parse_json_body(event)
    raw_text = body.get("text", "")
    language = body.get("language")
    product_id = body.get("productId")
    product_name = body.get("productName")
    if not valid_product(product_id, product_name):
        return json_response(400, {"error": "INVALID_PRODUCT"})
    rating_raw = body.get("rating")
    rating: int | None = None
    if rating_raw is not None and str(rating_raw).strip() != "":
        if str(rating_raw) not in {"1", "2", "3", "4", "5"}:
            return json_response(400, {"error": "INVALID_RATING"})

        rating = int(rating_raw)

    norm_text, err = validate_review_input(
        raw_text, language, settings.max_chars, settings.default_language
    )
    if err or norm_text is None:
        return json_response(400, {"error": err or "INVALID_INPUT"})

    review_id = str(uuid.uuid4())
    now_iso = utc_now_iso()
    review_date = body.get("reviewDate") or now_iso[:10]
    if not valid_date(review_date):
        return json_response(400, {"error": "INVALID_DATE"})
    item = build_review_item(
        review_id=review_id,
        text_original=norm_text,
        language=settings.default_language,
        source="MANUAL",
        review_date=review_date,
        created_at=now_iso,
        product_id=str(product_id) if product_id else None,
        product_name=str(product_name) if product_name else None,
        rating=rating,
    )

    t0 = time.perf_counter()
    try:
        analysis = analyze_text(norm_text, kp_min_score=settings.kp_min_score)
        needs_review, reasons = compute_needs_review(
            text=norm_text,
            sentiment=analysis["sentiment"],
            scores=analysis["scores"],
            confidence_threshold=settings.confidence_threshold,
            rating=rating,
        )
        commit_done_review_transaction(
            table_name=settings.table_name,
            review_item=item,
            sentiment=analysis["sentiment"],
            scores=analysis["scores"],
            key_phrases=analysis["keyPhrases"],
            needs_review=needs_review,
            review_reasons=reasons,
            shard_count=settings.shard_count,
            allow_new_put=True,
        )
        log_event(
            stage="api_reviews_create",
            request_id=request_id,
            review_id=review_id,
            duration_ms=(time.perf_counter() - t0) * 1000,
        )
        return json_response(
            201,
            {
                "reviewId": review_id,
                "status": "DONE",
                "sentiment": analysis["sentiment"],
                "scores": analysis["scores"],
                "keyPhrases": analysis["keyPhrases"],
                "needsReview": needs_review,
                "reviewReasons": reasons,
                "reviewDate": review_date,
            },
        )
    except Exception as exc:
        log_event(
            stage="api_reviews_create_failed",
            request_id=request_id,
            review_id=review_id,
            error_code=type(exc).__name__,
            duration_ms=(time.perf_counter() - t0) * 1000,
        )
        try:
            mark_review_failed(
                table_name=settings.table_name,
                review_id=review_id,
                error_code=type(exc).__name__,
                shard_count=settings.shard_count,
                new_review_item=item,
            )
        except Exception:
            log_event(stage="save_failure", request_id=request_id, review_id=review_id)
            return json_response(503, {"error": "SAVE_UNCONFIRMED"})
        return json_response(
            502,
            {
                "error": "ANALYSIS_FAILED",
                "reviewId": review_id,
                "detail": type(exc).__name__,
            },
        )


def _handle_list_reviews(event: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    params = event.get("queryStringParameters") or {}
    sentiment = (params.get("sentiment") or "").upper()
    month = params.get("month") or utc_now_iso()[:7]
    date_from = params.get("from")
    date_to = params.get("to")
    q = (params.get("q") or "").strip().lower()
    needs_review_param = params.get("needsReview")
    cursor = decode_cursor(params.get("cursor"))
    limit = page_limit(params, 100)
    if limit is None or (sentiment and sentiment not in VALID_SENTIMENTS):
        return json_response(400, {"error": "INVALID_QUERY"})
    if not valid_date(f"{month}-01") or needs_review_param not in {
        None,
        "",
        "true",
        "false",
    }:
        return json_response(400, {"error": "INVALID_QUERY"})
    if date_from or date_to:
        if not (valid_date(date_from) and valid_date(date_to) and date_from <= date_to):
            return json_response(400, {"error": "INVALID_DATE"})
        if not sentiment:
            month = params.get("month") or date_from[:7]
            if date_from[:7] != month or date_to[:7] != month:
                return json_response(400, {"error": "INVALID_QUERY"})

    index = "GSI1" if sentiment else "GSI2"
    partition = f"SENT#{sentiment}" if sentiment else f"MONTH#{month}"
    if params.get("cursor") and not valid_cursor(cursor, index, partition, "REV#"):
        return json_response(400, {"error": "INVALID_CURSOR"})
    table = get_table(settings.table_name)
    key_expr = Key(index + "PK").eq(partition)
    if date_from and date_to:
        key_expr &= Key(index + "SK").between(date_from, f"{date_to}~")
    elif sentiment and params.get("month"):
        key_expr &= Key(index + "SK").begins_with(month + "-")
    query_kwargs = {
        "IndexName": index,
        "ScanIndexForward": False,
        "KeyConditionExpression": key_expr,
    }
    if cursor:
        query_kwargs["ExclusiveStartKey"] = cursor

    filter_expr = None
    if q:
        filter_expr = Attr("textSearch").contains(q)
    if needs_review_param:
        nr_cond = Attr("needsReview").eq(needs_review_param == "true")
        filter_expr = nr_cond if filter_expr is None else (filter_expr & nr_cond)
    if filter_expr is not None:
        query_kwargs["FilterExpression"] = filter_expr

    # Limit is applied before DynamoDB filtering. Bound the read cost while
    # returning a resumable cursor even for a page with zero matching rows.
    items = []
    for _ in range(8):
        resp = table.query(Limit=limit - len(items), **query_kwargs)
        items.extend(resp.get("Items", []))
        if len(items) >= limit or not resp.get("LastEvaluatedKey"):
            break
        query_kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
    reviews = [
        {
            "reviewId": it["PK"].removeprefix("REV#"),
            "textOriginal": it.get("textOriginal", ""),
            "sentiment": it.get("sentiment"),
            "scores": it.get("scores"),
            "keyPhrases": it.get("keyPhrases", []),
            "status": it.get("status"),
            "needsReview": bool(it.get("needsReview", False)),
            "reviewReasons": it.get("reviewReasons", []),
            "rating": it.get("rating"),
            "productId": it.get("productId"),
            "reviewDate": it.get("reviewDate"),
            "source": it.get("source"),
        }
        for it in items
    ]
    return json_response(
        200,
        {
            "items": reviews,
            "nextCursor": encode_cursor(resp.get("LastEvaluatedKey")),
        },
    )


def _handle_get_review(review_id: str) -> dict[str, Any]:
    settings = get_settings()
    item = (
        get_table(settings.table_name)
        .get_item(ConsistentRead=True, Key={"PK": f"REV#{review_id}", "SK": "META"})
        .get("Item")
    )
    if not item:
        return json_response(404, {"error": "REVIEW_NOT_FOUND"})
    return json_response(
        200,
        {
            "reviewId": review_id,
            **{k: v for k, v in item.items() if k not in {"PK", "SK", "textSearch"}},
        },
    )


def _handle_retry_review(review_id: str, request_id: str) -> dict[str, Any]:
    settings = get_settings()
    table = get_table(settings.table_name)
    item = table.get_item(
        ConsistentRead=True, Key={"PK": f"REV#{review_id}", "SK": "META"}
    ).get("Item")
    if not item:
        return json_response(404, {"error": "REVIEW_NOT_FOUND"})
    if item.get("status") != "FAILED":
        return json_response(400, {"error": "ONLY_FAILED_REVIEW_CAN_RETRY"})

    text = item.get("textOriginal", "")
    rating = int(item["rating"]) if item.get("rating") is not None else None
    try:
        analysis = analyze_text(text, kp_min_score=settings.kp_min_score)
        needs_review, reasons = compute_needs_review(
            text=text,
            sentiment=analysis["sentiment"],
            scores=analysis["scores"],
            confidence_threshold=settings.confidence_threshold,
            rating=rating,
        )
        commit_done_review_transaction(
            table_name=settings.table_name,
            review_item=item,
            sentiment=analysis["sentiment"],
            scores=analysis["scores"],
            key_phrases=analysis["keyPhrases"],
            needs_review=needs_review,
            review_reasons=reasons,
            shard_count=settings.shard_count,
            expected_status="FAILED",
        )
        if item.get("importId"):
            maybe_finalize_import(
                table_name=settings.table_name,
                import_id=str(item["importId"]),
            )
        log_event(stage="api_reviews_retry", request_id=request_id, review_id=review_id)
        return json_response(
            200,
            {
                "reviewId": review_id,
                "status": "DONE",
                "needsReview": needs_review,
                "reviewReasons": reasons,
                "reviewDate": date_only(str(item.get("reviewDate") or "")),
                **analysis,
            },
        )
    except ClientError as exc:
        return json_response(409, {"error": exc.response["Error"]["Code"]})
    except Exception as exc:
        return json_response(
            502, {"error": "RETRY_FAILED", "detail": type(exc).__name__}
        )


def _handle_patch_review(event: dict[str, Any], review_id: str) -> dict[str, Any]:
    settings = get_settings()
    body = parse_json_body(event)
    if "needsReview" not in body:
        return json_response(400, {"error": "MISSING_NEEDS_REVIEW"})

    needs_review = body["needsReview"]
    if not isinstance(needs_review, bool):
        return json_response(400, {"error": "INVALID_NEEDS_REVIEW"})
    table = get_table(settings.table_name)
    try:
        table.update_item(
            Key={"PK": f"REV#{review_id}", "SK": "META"},
            UpdateExpression="SET needsReview = :nr, flagUpdatedAt = :ts, flagUpdatedBy = :actor",
            ConditionExpression="attribute_exists(PK)",
            ExpressionAttributeValues={
                ":nr": needs_review,
                ":ts": utc_now_iso(),
                ":actor": event["requestContext"]["authorizer"]["jwt"]["claims"].get(
                    "sub", "unknown"
                ),
            },
        )
        return json_response(200, {"reviewId": review_id, "needsReview": needs_review})
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return json_response(404, {"error": "REVIEW_NOT_FOUND"})
        raise


@admin_api
def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    request_id = getattr(context, "aws_request_id", "")
    route_key = event.get("routeKey") or ""
    method = event.get("requestContext", {}).get("http", {}).get("method", "")
    path_params = event.get("pathParameters") or {}
    review_id = path_params.get("id", "")

    if route_key == "POST /reviews" or (method == "POST" and not review_id):
        return _handle_create_review(event, request_id)
    if route_key == "GET /reviews" or (method == "GET" and not review_id):
        return _handle_list_reviews(event)
    if route_key == "GET /reviews/{id}" or (method == "GET" and review_id):
        return _handle_get_review(review_id)
    if route_key == "POST /reviews/{id}/retry" or (method == "POST" and review_id):
        return _handle_retry_review(review_id, request_id)
    if route_key == "PATCH /reviews/{id}" or method == "PATCH":
        return _handle_patch_review(event, review_id)

    return json_response(404, {"error": "ROUTE_NOT_FOUND"})
