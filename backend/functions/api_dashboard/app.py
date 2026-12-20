"""Lambda handler for /dashboard/* routes (read-only DynamoDB aggregations)."""

from __future__ import annotations

from heapq import nsmallest
from typing import Any

from common.text_utils import valid_date

from boto3.dynamodb.conditions import Key

from common.config import get_settings
from common.db import get_table, utc_now_iso
from common.http_utils import admin_api, json_response


def _pages(table, **query):
    while True:
        response = table.query(ConsistentRead=True, **query)
        yield from response.get("Items", [])
        if not response.get("LastEvaluatedKey"):
            return
        query["ExclusiveStartKey"] = response["LastEvaluatedKey"]


def _handle_summary() -> dict[str, Any]:
    settings = get_settings()
    table = get_table(settings.table_name)
    shards = _pages(table, KeyConditionExpression=Key("PK").eq("STATS#GLOBAL"))
    totals = {
        "total": 0,
        "positive": 0,
        "negative": 0,
        "neutral": 0,
        "mixed": 0,
        "failed": 0,
    }
    for shard in shards:
        for key in totals:
            totals[key] += int(shard.get(key, 0))

    done_total = totals["total"] or 0
    return json_response(
        200,
        {
            **totals,
            "satisfactionRate": round(totals["positive"] / done_total, 4)
            if done_total
            else 0.0,
            "negativeRate": round(totals["negative"] / done_total, 4)
            if done_total
            else 0.0,
            "attentionRate": round(
                (totals["negative"] + totals["mixed"]) / done_total, 4
            )
            if done_total
            else 0.0,
        },
    )


def _handle_timeseries(event: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    params = event.get("queryStringParameters") or {}
    today = utc_now_iso()[:10]
    date_from = params.get("from") or f"{today[:7]}-01"
    date_to = params.get("to") or today

    if not valid_date(date_from) or not valid_date(date_to) or date_from > date_to:
        return json_response(400, {"error": "INVALID_DATE"})

    days = _pages(
        get_table(settings.table_name),
        KeyConditionExpression=(
            Key("PK").eq("STATS#DAY") & Key("SK").between(date_from, date_to)
        ),
        ScanIndexForward=True,
    )
    items = [
        {
            "date": it["SK"],
            "total": int(it.get("total", 0)),
            "positive": int(it.get("positive", 0)),
            "negative": int(it.get("negative", 0)),
            "neutral": int(it.get("neutral", 0)),
            "mixed": int(it.get("mixed", 0)),
        }
        for it in days
    ]
    return json_response(200, {"items": items, "from": date_from, "to": date_to})


def _handle_keyphrases(event: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    params = event.get("queryStringParameters") or {}
    sentiment = (params.get("sentiment") or "NEGATIVE").upper()
    if sentiment not in {"POSITIVE", "NEGATIVE", "NEUTRAL", "MIXED"}:
        return json_response(400, {"error": "INVALID_SENTIMENT"})

    table = get_table(settings.table_name)
    phrases = _pages(table, KeyConditionExpression=Key("PK").eq(f"KP#{sentiment}"))
    sorted_items = nsmallest(
        20, phrases, key=lambda x: (-int(x.get("count", 0)), x["SK"])
    )

    return json_response(
        200,
        {
            "sentiment": sentiment,
            "items": [
                {
                    "text": it["SK"],
                    "count": int(it.get("count", 0)),
                    "lastSeen": it.get("lastSeen"),
                }
                for it in sorted_items
            ],
        },
    )


@admin_api
def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    route_key = event.get("routeKey") or ""
    raw_path = event.get("rawPath") or ""

    if route_key == "GET /dashboard/summary" or raw_path.endswith("/dashboard/summary"):
        return _handle_summary()
    if route_key == "GET /dashboard/timeseries" or raw_path.endswith(
        "/dashboard/timeseries"
    ):
        return _handle_timeseries(event)
    if route_key == "GET /dashboard/keyphrases" or raw_path.endswith(
        "/dashboard/keyphrases"
    ):
        return _handle_keyphrases(event)

    return json_response(404, {"error": "ROUTE_NOT_FOUND"})
