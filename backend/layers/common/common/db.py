"""DynamoDB single-table access, sharded counters, lease lock, and atomic transactions."""

from __future__ import annotations

import datetime as dt
import zlib
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

_serializer = TypeSerializer()


def to_ddb_value(val: Any) -> Any:
    """Recursively convert floats to Decimal for DynamoDB compatibility."""
    if isinstance(val, float):
        return Decimal(str(round(val, 4)))
    if isinstance(val, dict):
        return {k: to_ddb_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [to_ddb_value(v) for v in val]
    return val


def serialize_item(item: dict[str, Any]) -> dict[str, Any]:
    return {k: _serializer.serialize(to_ddb_value(v)) for k, v in item.items()}


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_now_epoch() -> int:
    return int(dt.datetime.now(dt.timezone.utc).timestamp())


def date_only(iso_or_date: str) -> str:
    return (iso_or_date or utc_now_iso())[:10]


def month_only(iso_or_date: str) -> str:
    return date_only(iso_or_date)[:7]


def stats_shard_sk(review_id: str, shard_count: int = 10) -> str:
    shard = zlib.crc32(review_id.encode("utf-8")) % max(1, shard_count)
    return f"TOTALS#{shard}"


def get_table(table_name: str):
    return boto3.resource("dynamodb").Table(table_name)


def get_ddb_client():
    return boto3.client("dynamodb")


def build_review_item(
    *,
    review_id: str,
    text_original: str,
    language: str,
    source: str,
    review_date: str,
    created_at: str,
    status: str = "PENDING",
    import_id: str | None = None,
    row_number: int | None = None,
    product_id: str | None = None,
    product_name: str | None = None,
    rating: int | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "PK": f"REV#{review_id}",
        "SK": "META",
        "textOriginal": text_original,
        "textSearch": text_original.lower(),
        "language": language,
        "status": status,
        "attempts": 0,
        "source": source,
        "reviewDate": review_date,
        "createdAt": created_at,
        "needsReview": False,
        "reviewReasons": [],
    }
    if import_id:
        item["importId"] = import_id
    if row_number is not None:
        item["rowNumber"] = row_number
    if import_id and row_number is not None:
        item["GSI3PK"] = f"IMP#{import_id}"
        item["GSI3SK"] = f"{status}#{row_number:06d}"
    if product_id:
        item["productId"] = product_id
    if product_name:
        item["productName"] = product_name
    if rating is not None:
        item["rating"] = rating
    return item


def claim_review_for_processing(
    *,
    table_name: str,
    review_id: str,
    claim_id: str,
    lease_seconds: int,
) -> tuple[bool, dict[str, Any] | None]:
    """Lease-lock a review atomically before analysis (Section 6.5)."""
    table = get_table(table_name)
    now_epoch = utc_now_epoch()
    lease_expires = now_epoch + lease_seconds

    try:
        resp = table.update_item(
            Key={"PK": f"REV#{review_id}", "SK": "META"},
            UpdateExpression=(
                "SET #st = :proc, claimId = :cid, claimedAt = :now, "
                "leaseExpiresAt = :exp, GSI3SK = :gsi3sk "
                "ADD attempts :one"
            ),
            ConditionExpression=(
                "#st = :pend OR (#st = :proc AND (attribute_not_exists(leaseExpiresAt) OR leaseExpiresAt < :now))"
            ),
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={
                ":proc": "PROCESSING",
                ":pend": "PENDING",
                ":cid": claim_id,
                ":now": now_epoch,
                ":exp": lease_expires,
                ":one": 1,
                # Placeholder GSI3SK updated safely if rowNumber exists; overwritten on DONE/FAILED
                ":gsi3sk": f"PROCESSING#{review_id}",
            },
            ReturnValues="ALL_NEW",
        )
        attrs = resp["Attributes"]
        if attrs.get("rowNumber") is not None:
            table.update_item(
                Key={"PK": f"REV#{review_id}", "SK": "META"},
                UpdateExpression="SET GSI3SK = :sk",
                ConditionExpression="claimId = :cid",
                ExpressionAttributeValues={
                    ":sk": f"PROCESSING#{int(attrs['rowNumber']):06d}",
                    ":cid": claim_id,
                },
            )
        return True, attrs
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            existing = table.get_item(
                ConsistentRead=True,
                Key={"PK": f"REV#{review_id}", "SK": "META"}
            ).get("Item")
            return False, existing
        raise


def commit_done_review_transaction(
    *,
    table_name: str,
    review_item: dict[str, Any],
    sentiment: str,
    scores: dict[str, float],
    key_phrases: list[dict[str, Any]],
    needs_review: bool,
    review_reasons: list[str],
    shard_count: int = 10,
    expected_claim_id: str | None = None,
    allow_new_put: bool = False,
    expected_status: str | None = None,
) -> None:
    """Atomically write review DONE + sharded global stats + daily stats + import + keyphrases."""
    client = get_ddb_client()
    review_id = review_item["PK"].removeprefix("REV#")
    review_date = date_only(review_item["reviewDate"])
    review_month = month_only(review_date)
    now_iso = utc_now_iso()
    sentiment_lower = sentiment.lower()

    gsi1_pk = f"SENT#{sentiment}"
    gsi1_sk = f"{review_date}#{review_id}"
    gsi2_pk = f"MONTH#{review_month}"
    gsi2_sk = f"{review_date}#{review_id}"

    transact_items: list[dict[str, Any]] = []

    if allow_new_put:
        full_item = {
            **review_item,
            "status": "DONE",
            "sentiment": sentiment,
            "scores": scores,
            "keyPhrases": key_phrases,
            "needsReview": needs_review,
            "reviewReasons": review_reasons,
            "processedAt": now_iso,
            "GSI1PK": gsi1_pk,
            "GSI1SK": gsi1_sk,
            "GSI2PK": gsi2_pk,
            "GSI2SK": gsi2_sk,
        }
        transact_items.append(
            {
                "Put": {
                    "TableName": table_name,
                    "Item": serialize_item(full_item),
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            }
        )
    else:
        cond = "#st = :proc AND claimId = :cid" if expected_claim_id else "#st = :exp_st"
        expr_vals: dict[str, Any] = {
            ":done": "DONE",
            ":sent": sentiment,
            ":scores": to_ddb_value(scores),
            ":kps": to_ddb_value(key_phrases),
            ":nr": needs_review,
            ":reasons": review_reasons,
            ":now": now_iso,
            ":g1pk": gsi1_pk,
            ":g1sk": gsi1_sk,
            ":g2pk": gsi2_pk,
            ":g2sk": gsi2_sk,
        }
        update_expr = (
            "SET #st = :done, sentiment = :sent, scores = :scores, "
            "keyPhrases = :kps, needsReview = :nr, reviewReasons = :reasons, "
            "processedAt = :now, GSI1PK = :g1pk, GSI1SK = :g1sk, "
            "GSI2PK = :g2pk, GSI2SK = :g2sk"
        )
        if review_item.get("importId") and review_item.get("rowNumber") is not None:
            update_expr += ", GSI3SK = :g3sk"
            expr_vals[":g3sk"] = f"DONE#{int(review_item['rowNumber']):06d}"

        update_expr += " REMOVE claimId, leaseExpiresAt, errorCode"
        if expected_claim_id:
            expr_vals[":proc"] = "PROCESSING"
            expr_vals[":cid"] = expected_claim_id
        else:
            expr_vals[":exp_st"] = expected_status or "FAILED"

        transact_items.append(
            {
                "Update": {
                    "TableName": table_name,
                    "Key": serialize_item({"PK": review_item["PK"], "SK": "META"}),
                    "UpdateExpression": update_expr,
                    "ConditionExpression": cond,
                    "ExpressionAttributeNames": {"#st": "status"},
                    "ExpressionAttributeValues": serialize_item(expr_vals),
                }
            }
        )

    # 2. Sharded STATS#GLOBAL counter (avoids hot partition / transaction conflicts)
    shard_sk = stats_shard_sk(review_id, shard_count=shard_count)
    stats_names = {"#tot": "total", "#skey": sentiment_lower}
    stats_vals: dict[str, Any] = {":one": 1}
    stats_expr = "ADD #tot :one, #skey :one"
    if expected_status == "FAILED":
        stats_names["#fail"] = "failed"
        stats_vals[":neg_one"] = -1
        stats_expr += ", #fail :neg_one"
    transact_items.append(
        {
            "Update": {
                "TableName": table_name,
                "Key": serialize_item({"PK": "STATS#GLOBAL", "SK": shard_sk}),
                "UpdateExpression": stats_expr,
                "ExpressionAttributeNames": stats_names,
                "ExpressionAttributeValues": serialize_item(stats_vals),
            }
        }
    )

    # 3. Daily stats STATS#DAY
    transact_items.append(
        {
            "Update": {
                "TableName": table_name,
                "Key": serialize_item({"PK": "STATS#DAY", "SK": review_date}),
                "UpdateExpression": "ADD #tot :one, #skey :one",
                "ExpressionAttributeNames": {"#tot": "total", "#skey": sentiment_lower},
                "ExpressionAttributeValues": serialize_item({":one": 1}),
            }
        }
    )

    # 4. Import counter (if CSV)
    import_id = review_item.get("importId")
    if import_id:
        imp_names = {"#proc": "processed"}
        imp_vals: dict[str, Any] = {":one": 1}
        imp_expr = "ADD #proc :one"
        if expected_status == "FAILED":
            imp_names["#fail"] = "failed"
            imp_vals[":neg_one"] = -1
            imp_expr += ", #fail :neg_one"
        transact_items.append(
            {
                "Update": {
                    "TableName": table_name,
                    "Key": serialize_item({"PK": f"IMP#{import_id}", "SK": "META"}),
                    "UpdateExpression": imp_expr,
                    "ExpressionAttributeNames": imp_names,
                    "ExpressionAttributeValues": serialize_item(imp_vals),
                }
            }
        )

    # 5. Top keyphrases (up to 10 unique phrases, deduplicated for DynamoDB transaction safety)
    seen_kps: set[str] = set()
    for kp in key_phrases:
        kp_text = str(kp.get("text") or "").strip()
        if not kp_text or kp_text in seen_kps:
            continue
        seen_kps.add(kp_text)
        if len(seen_kps) > 10:
            break
        transact_items.append(
            {
                "Update": {
                    "TableName": table_name,
                    "Key": serialize_item(
                        {"PK": f"KP#{sentiment}", "SK": kp_text}
                    ),
                    "UpdateExpression": "SET lastSeen = :now ADD #cnt :one",
                    "ExpressionAttributeNames": {"#cnt": "count"},
                    "ExpressionAttributeValues": serialize_item(
                        {":now": now_iso, ":one": 1}
                    ),
                }
            }
        )

    client.transact_write_items(TransactItems=transact_items)


def mark_review_failed(
    *,
    table_name: str,
    review_id: str,
    error_code: str,
    import_id: str | None = None,
    row_number: int | None = None,
    shard_count: int = 10,
    expected_claim_id: str | None = None,
    new_review_item: dict[str, Any] | None = None,
) -> None:
    """Mark review FAILED + increment failed counters without losing data."""
    client = get_ddb_client()
    now_iso = utc_now_iso()
    shard_sk = stats_shard_sk(review_id, shard_count=shard_count)

    transact_items: list[dict[str, Any]] = []
    if new_review_item is not None:
        failed_item = {
            **new_review_item,
            "GSI2PK": f"MONTH#{month_only(new_review_item['reviewDate'])}",
            "GSI2SK": f"{new_review_item['reviewDate']}#{review_id}",
            "status": "FAILED",
            "errorCode": error_code,
            "processedAt": now_iso,
        }
        transact_items.append(
            {
                "Put": {
                    "TableName": table_name,
                    "Item": serialize_item(failed_item),
                    "ConditionExpression": "attribute_not_exists(PK)",
                }
            }
        )
    else:
        expr_vals: dict[str, Any] = {
            ":fail": "FAILED",
            ":err": error_code,
            ":now": now_iso,
        }
        update_expr = "SET #st = :fail, errorCode = :err, processedAt = :now"
        if row_number is not None:
            update_expr += ", GSI3SK = :g3sk"
            expr_vals[":g3sk"] = f"FAILED#{int(row_number):06d}"

        update_req: dict[str, Any] = {
            "TableName": table_name,
            "Key": serialize_item({"PK": f"REV#{review_id}", "SK": "META"}),
            "UpdateExpression": update_expr,
            "ExpressionAttributeNames": {"#st": "status"},
            "ExpressionAttributeValues": serialize_item(expr_vals),
        }
        if expected_claim_id:
            update_req["ConditionExpression"] = "#st = :proc AND claimId = :cid"
            expr_vals[":proc"] = "PROCESSING"
            expr_vals[":cid"] = expected_claim_id
            update_req["ExpressionAttributeValues"] = serialize_item(expr_vals)
        transact_items.append({"Update": update_req})

    transact_items.append(
        {
            "Update": {
                "TableName": table_name,
                "Key": serialize_item({"PK": "STATS#GLOBAL", "SK": shard_sk}),
                "UpdateExpression": "ADD failed :one",
                "ExpressionAttributeValues": serialize_item({":one": 1}),
            }
        }
    )
    if import_id:
        transact_items.append(
            {
                "Update": {
                    "TableName": table_name,
                    "Key": serialize_item({"PK": f"IMP#{import_id}", "SK": "META"}),
                    "UpdateExpression": "ADD failed :one",
                    "ExpressionAttributeValues": serialize_item({":one": 1}),
                }
            }
        )

    client.transact_write_items(TransactItems=transact_items)


def maybe_finalize_import(*, table_name: str, import_id: str) -> None:
    """Transition import to COMPLETED or COMPLETED_WITH_ERRORS when processed + failed == validRows."""
    table = get_table(table_name)
    imp = table.get_item(ConsistentRead=True, Key={"PK": f"IMP#{import_id}", "SK": "META"}).get("Item")
    if not imp or imp.get("status") not in {"PROCESSING", "COMPLETED_WITH_ERRORS"}:
        return

    valid_rows = int(imp.get("validRows", 0))
    processed = int(imp.get("processed", 0))
    failed = int(imp.get("failed", 0))
    if not valid_rows or processed + failed != valid_rows:
        return

    final_status = "COMPLETED_WITH_ERRORS" if failed or imp.get("invalidRows") else "COMPLETED"
    if imp.get("status") == final_status:
        return
    try:
        table.update_item(
            Key={"PK": f"IMP#{import_id}", "SK": "META"},
            UpdateExpression="SET #st = :final, completedAt = :now",
            ConditionExpression="#st IN (:proc, :cwe) AND #proc = :cur_p AND #fail = :cur_f",
            ExpressionAttributeNames={
                "#st": "status",
                "#proc": "processed",
                "#fail": "failed",
            },
            ExpressionAttributeValues={
                ":final": final_status,
                ":proc": "PROCESSING",
                ":cwe": "COMPLETED_WITH_ERRORS",
                ":cur_p": processed,
                ":cur_f": failed,
                ":now": utc_now_iso(),
            },
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
