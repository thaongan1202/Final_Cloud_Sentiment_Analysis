"""Lambda triggered by S3 ObjectCreated on uploads/: validates CSV, stores PENDING items, queues SQS."""

from __future__ import annotations

import csv
import io
import json
import math
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import boto3
from botocore.exceptions import ClientError

from common.config import get_settings
from common.db import (
    build_review_item,
    get_ddb_client,
    serialize_item,
    get_table,
    utc_now_iso,
)
from common.http_utils import log_event
from common.text_utils import valid_product, valid_date, validate_review_input


def _fail_import(table_name: str, import_id: str, reason: str) -> None:
    try:
        get_table(table_name).update_item(
            Key={"PK": f"IMP#{import_id}", "SK": "META"},
            UpdateExpression="SET #st = :fail, completedAt = :now, errorSamples = :errs",
            ConditionExpression=(
                "#st IN (:created, :parsing) OR "
                "(#st = :processing AND attribute_not_exists(queuedAt))"
            ),
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={
                ":created": "CREATED",
                ":parsing": "PARSING",
                ":processing": "PROCESSING",
                ":fail": "FAILED",
                ":now": utc_now_iso(),
                ":errs": [{"row": 0, "error": reason}],
            },
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise


def _claim_import(table: Any, import_id: str) -> str:
    """Decide how to handle an S3 event for this import (S3 delivers events at-least-once).

    Returns:
      "FIRST"  - first delivery: import moved CREATED -> PARSING, nothing written yet.
      "RESUME" - an earlier attempt stopped before every row was queued; redo it safely.
      "SKIP"   - rows were already parsed and queued: this is a replayed event, ignore it.
    """
    key = {"PK": f"IMP#{import_id}", "SK": "META"}
    try:
        table.update_item(
            Key=key,
            UpdateExpression="SET #st = :parsing, parseStartedAt = :now",
            ConditionExpression="attribute_not_exists(PK) OR #st = :created",
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={
                ":parsing": "PARSING",
                ":created": "CREATED",
                ":now": utc_now_iso(),
            },
        )
        return "FIRST"
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise

    current = table.get_item(Key=key, ConsistentRead=True).get("Item") or {}
    status = current.get("status")
    if status == "PARSING":
        return "RESUME"
    if status == "PROCESSING" and "queuedAt" not in current:
        return "RESUME"
    return "SKIP"


def _put_pending_idempotent(client, table_name, item: dict[str, Any]) -> None:
    """Insert PENDING review only if it does not already exist (idempotent for duplicate S3 events)."""
    try:
        client.put_item(
            TableName=table_name,
            Item=serialize_item(item),
            ConditionExpression="attribute_not_exists(PK)",
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise


def _send_batch_with_retry(
    sqs_client: Any, queue_url: str, messages: list[dict[str, str]]
) -> list[dict[str, Any]]:
    """Send up to 10 messages via SendMessageBatch and retry Failed entries."""
    pending = [
        {"Id": str(idx), "MessageBody": json.dumps(msg)}
        for idx, msg in enumerate(messages)
    ]
    for attempt in range(3):
        if not pending:
            return []
        resp = sqs_client.send_message_batch(QueueUrl=queue_url, Entries=pending)
        failed_ids = {f["Id"]: f for f in resp.get("Failed", [])}
        if not failed_ids:
            return []
        pending = [entry for entry in pending if entry["Id"] in failed_ids]
        time.sleep(0.2 * (attempt + 1))
    return pending


def parse_csv_bytes(
    *,
    raw_bytes: bytes,
    import_id: str,
    max_rows: int,
    max_chars: int,
    default_language: str,
) -> tuple[list[dict[str, Any]], int, int, list[dict[str, Any]], str | None]:
    """Parse and validate CSV bytes into review items + invalid row stats."""
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return [], 0, 0, [], "INVALID_UTF8_ENCODING"

    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    try:
        return _parse_rows(reader, import_id, max_rows, max_chars, default_language)
    except csv.Error:
        return [], 0, 0, [], "INVALID_CSV"


def _parse_rows(reader, import_id, max_rows, max_chars, default_language):
    if not reader.fieldnames:
        return [], 0, 0, [], "EMPTY_CSV"

    fields = [f.strip() if f else "" for f in reader.fieldnames]
    if any(not f for f in fields):
        return [], 0, 0, [], "INVALID_CSV_HEADERS"
    seen = set()
    for field in fields:
        if field.lower() in seen:
            return [], 0, 0, [], "DUPLICATE_COLUMN_NAMES"
        seen.add(field.lower())
    norm_fields = {f: f for f in fields}
    if "text" not in norm_fields:
        return [], 0, 0, [], "MISSING_REQUIRED_COLUMN_TEXT"

    now_iso = utc_now_iso()
    valid_items: list[dict[str, Any]] = []
    invalid_rows = 0
    error_samples: list[dict[str, Any]] = []
    total_rows = 0

    for row_idx, raw_row in enumerate(reader, start=1):
        if None not in raw_row and not any((v or "").strip() for v in raw_row.values()):
            continue

        total_rows += 1
        if total_rows > max_rows:
            return [], total_rows, invalid_rows, error_samples, "MAX_ROWS_EXCEEDED"

        row = {k.strip(): (v or "").strip() for k, v in raw_row.items() if k}
        raw_text = row.get("text", "")
        lang = row.get("language") or default_language
        norm_text, err = validate_review_input(
            raw_text, lang, max_chars, default_language
        )
        if not valid_product(row.get("productId"), row.get("productName")):
            err = "INVALID_PRODUCT"
        if None in raw_row:
            err = "EXTRA_COLUMNS"
        review_date = row.get("created_at") or now_iso[:10]
        if not valid_date(review_date):
            err = "INVALID_DATE"
        rating = None
        if row.get("rating"):
            try:
                value = float(row["rating"])
                if (
                    not math.isfinite(value)
                    or not value.is_integer()
                    or not 1 <= value <= 5
                ):
                    raise ValueError
                rating = int(value)
            except ValueError:
                err = "INVALID_RATING"
        if err or norm_text is None:
            invalid_rows += 1
            if len(error_samples) < 20:
                error_samples.append({"row": row_idx, "error": err or "INVALID_ROW"})
            continue

        review_id = f"{import_id}_{row_idx:06d}"
        valid_items.append(
            build_review_item(
                review_id=review_id,
                text_original=norm_text,
                language=default_language,
                source="CSV",
                review_date=review_date,
                created_at=now_iso,
                status="PENDING",
                import_id=import_id,
                row_number=row_idx,
                product_id=row.get("productId") or None,
                product_name=row.get("productName") or None,
                rating=rating,
            )
        )

    if not total_rows:
        return [], 0, 0, [], "EMPTY_CSV"
    return valid_items, total_rows, invalid_rows, error_samples, None


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    settings = get_settings()
    request_id = getattr(context, "aws_request_id", "")
    s3 = boto3.client("s3")
    sqs = boto3.client("sqs")
    table = get_table(settings.table_name)

    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
        parts = key.split("/")
        if len(parts) < 3 or parts[0] != "uploads":
            continue
        import_id = parts[1]

        imp = table.get_item(
            Key={"PK": f"IMP#{import_id}", "SK": "META"}, ConsistentRead=True
        ).get("Item")
        if not imp or imp.get("status") not in {"CREATED", "PARSING", "PROCESSING"}:
            continue
        if bucket != settings.bucket_name or imp.get("s3Key", key) != key:
            continue
        if not key.lower().endswith(".csv"):
            _fail_import(settings.table_name, import_id, "ONLY_CSV_ALLOWED")
            continue

        head = s3.head_object(Bucket=bucket, Key=key)
        etag = head["ETag"].strip('"')
        event_tag = record["s3"]["object"].get("eTag", etag).strip('"')
        if event_tag != etag or imp.get("sourceETag", etag) != etag:
            continue
        if head["ContentLength"] > settings.max_file_bytes:
            _fail_import(settings.table_name, import_id, "FILE_TOO_LARGE")
            continue

        raw_bytes = s3.get_object(Bucket=bucket, Key=key, IfMatch=head["ETag"])[
            "Body"
        ].read()
        # Pin the content before inserting any row. Duplicate notifications may
        # resume the same bytes after an interrupted write, never another file.
        try:
            table.update_item(
                Key={"PK": f"IMP#{import_id}", "SK": "META"},
                UpdateExpression="SET sourceETag = :tag",
                ConditionExpression=(
                    "#st IN (:created, :parsing, :proc) AND "
                    "(attribute_not_exists(sourceETag) OR sourceETag = :tag)"
                ),
                ExpressionAttributeNames={"#st": "status"},
                ExpressionAttributeValues={
                    ":tag": etag,
                    ":created": "CREATED",
                    ":proc": "PROCESSING",
                    ":parsing": "PARSING",
                },
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                continue
            raise
        claim = _claim_import(table, import_id)
        if claim == "SKIP":
            log_event(
                stage="csv_parser_duplicate_event",
                request_id=request_id,
                import_id=import_id,
                error_code="DUPLICATE_S3_EVENT_IGNORED",
            )
            continue

        valid_items, total_rows, invalid_rows, error_samples, fatal_err = (
            parse_csv_bytes(
                raw_bytes=raw_bytes,
                import_id=import_id,
                max_rows=settings.max_rows,
                max_chars=settings.max_chars,
                default_language=settings.default_language,
            )
        )
        if fatal_err:
            _fail_import(settings.table_name, import_id, fatal_err)
            log_event(
                stage="csv_parser_fatal",
                request_id=request_id,
                import_id=import_id,
                error_code=fatal_err,
            )
            continue

        client = get_ddb_client()
        with ThreadPoolExecutor(max_workers=10) as pool:
            list(
                pool.map(
                    lambda it: _put_pending_idempotent(client, settings.table_name, it),
                    valid_items,
                )
            )

        imp_status = "PROCESSING" if valid_items else "COMPLETED_WITH_ERRORS"
        try:
            table.update_item(
                Key={"PK": f"IMP#{import_id}", "SK": "META"},
                UpdateExpression=(
                    "SET #st = :st, totalRows = :tot, validRows = :val, "
                    "invalidRows = :inv, errorSamples = :errs"
                    + ("" if valid_items else ", completedAt = :now")
                ),
                ConditionExpression=(
                    "#st = :parsing OR (#st = :processing AND attribute_not_exists(queuedAt))"
                ),
                ExpressionAttributeNames={"#st": "status"},
                ExpressionAttributeValues={
                    ":st": imp_status,
                    ":tot": total_rows,
                    ":val": len(valid_items),
                    ":inv": invalid_rows,
                    ":errs": error_samples,
                    ":parsing": "PARSING",
                    ":processing": "PROCESSING",
                    **({} if valid_items else {":now": utc_now_iso()}),
                },
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            log_event(
                stage="csv_parser_duplicate_event",
                request_id=request_id,
                import_id=import_id,
                error_code="IMPORT_ALREADY_PUBLISHED",
            )
            continue

        failed_sqs_entries: list[dict[str, Any]] = []
        messages = [
            {"reviewId": it["PK"].removeprefix("REV#"), "importId": import_id}
            for it in valid_items
        ]
        for i in range(0, len(messages), 10):
            failed = _send_batch_with_retry(
                sqs, settings.queue_url, messages[i : i + 10]
            )
            failed_sqs_entries.extend(failed)

        if failed_sqs_entries:
            log_event(
                stage="csv_parser_sqs_failed",
                request_id=request_id,
                import_id=import_id,
                error_code="SQS_BATCH_SEND_PARTIAL_FAILURE",
                extra={"failedCount": len(failed_sqs_entries)},
            )
            raise RuntimeError("SQS_BATCH_SEND_PARTIAL_FAILURE")

        # A retry may resume until every row has been queued successfully.
        table.update_item(
            Key={"PK": f"IMP#{import_id}", "SK": "META"},
            UpdateExpression="SET queuedAt = :now",
            ExpressionAttributeValues={":now": utc_now_iso()},
        )

        log_event(
            stage="csv_parser_done",
            request_id=request_id,
            import_id=import_id,
            extra={"validRows": len(valid_items), "invalidRows": invalid_rows},
        )

    return {"status": "ok"}
