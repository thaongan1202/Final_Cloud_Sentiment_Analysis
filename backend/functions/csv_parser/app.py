"""Lambda triggered by S3 ObjectCreated on uploads/: validates CSV, stores PENDING items, queues SQS."""

from __future__ import annotations

import csv
import io
import json
import time
import urllib.parse
from typing import Any

import boto3
from botocore.exceptions import ClientError

from common.config import get_settings
from common.db import build_review_item, get_table, utc_now_iso
from common.http_utils import log_event
from common.text_utils import validate_review_input


def _fail_import(table_name: str, import_id: str, reason: str) -> None:
    get_table(table_name).update_item(
        Key={"PK": f"IMP#{import_id}", "SK": "META"},
        UpdateExpression="SET #st = :fail, completedAt = :now, errorSamples = :errs",
        ExpressionAttributeNames={"#st": "status"},
        ExpressionAttributeValues={
            ":fail": "FAILED",
            ":now": utc_now_iso(),
            ":errs": [{"row": 0, "error": reason}],
        },
    )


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


def _put_items_if_pending(table: Any, items: list[dict[str, Any]]) -> None:
    """Write review rows only if they are new or still PENDING (never reset DONE/FAILED rows)."""
    for item in items:
        try:
            table.put_item(
                Item=item,
                ConditionExpression="attribute_not_exists(PK) OR #st = :pending",
                ExpressionAttributeNames={"#st": "status"},
                ExpressionAttributeValues={":pending": "PENDING"},
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise


def _send_batch_with_retry(sqs_client: Any, queue_url: str, messages: list[dict[str, str]]) -> list[dict[str, Any]]:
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

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return [], 0, 0, [], "EMPTY_CSV"

    stripped_fields = [f.strip() for f in reader.fieldnames if f and f.strip()]
    # csv.DictReader silently keeps only the LAST value of a repeated header, so a file with
    # two "text" columns would be analysed with the wrong column. Reject it explicitly.
    seen_fields: set[str] = set()
    for field in stripped_fields:
        if field.lower() in seen_fields:
            return [], 0, 0, [], "DUPLICATE_COLUMN_NAMES"
        seen_fields.add(field.lower())

    norm_fields = {f: f for f in stripped_fields}
    if "text" not in norm_fields:
        return [], 0, 0, [], "MISSING_REQUIRED_COLUMN_TEXT"

    now_iso = utc_now_iso()
    valid_items: list[dict[str, Any]] = []
    invalid_rows = 0
    error_samples: list[dict[str, Any]] = []
    total_rows = 0

    for row_idx, raw_row in enumerate(reader, start=1):
        # Skip completely blank lines
        if not any((v or "").strip() for v in raw_row.values()):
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
        if err or norm_text is None:
            invalid_rows += 1
            if len(error_samples) < 20:
                error_samples.append({"row": row_idx, "error": err or "INVALID_ROW"})
            continue

        rating: int | None = None
        if row.get("rating"):
            try:
                parsed_rating = int(round(float(row["rating"])))
                if 1 <= parsed_rating <= 5:
                    rating = parsed_rating
            except ValueError:
                pass

        review_date = (row.get("created_at") or now_iso)[:10]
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

        # S3 event notifications are delivered at-least-once. Claim the import first so a
        # replayed event never rewrites reviews that the worker already moved to DONE.
        claim = _claim_import(table, import_id)
        if claim == "SKIP":
            log_event(
                stage="csv_parser_duplicate_event",
                request_id=request_id,
                import_id=import_id,
                error_code="DUPLICATE_S3_EVENT_IGNORED",
            )
            continue

        if not key.lower().endswith(".csv"):
            _fail_import(settings.table_name, import_id, "ONLY_CSV_ALLOWED")
            continue

        head = s3.head_object(Bucket=bucket, Key=key)
        if head["ContentLength"] > settings.max_file_bytes:
            _fail_import(settings.table_name, import_id, "FILE_TOO_LARGE")
            continue

        raw_bytes = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
        valid_items, total_rows, invalid_rows, error_samples, fatal_err = parse_csv_bytes(
            raw_bytes=raw_bytes,
            import_id=import_id,
            max_rows=settings.max_rows,
            max_chars=settings.max_chars,
            default_language=settings.default_language,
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

        if claim == "FIRST":
            # First delivery: no review of this import exists yet, batch write is safe and fast.
            with table.batch_writer() as batch:
                for item in valid_items:
                    batch.put_item(Item=item)
        else:
            # A previous attempt stopped half-way (claim == "RESUME"): only (re)write rows that do
            # not exist yet or are still PENDING, never touch PROCESSING / DONE / FAILED rows.
            _put_items_if_pending(table, valid_items)

        imp_status = "PROCESSING" if valid_items else "COMPLETED_WITH_ERRORS"
        try:
            table.update_item(
                Key={"PK": f"IMP#{import_id}", "SK": "META"},
                UpdateExpression=(
                    "SET #st = :st, totalRows = :tot, validRows = :val, "
                    "invalidRows = :inv, errorSamples = :errs"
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
                },
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            # Another concurrent delivery of the same event already published the counts.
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
            failed = _send_batch_with_retry(sqs, settings.queue_url, messages[i : i + 10])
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

        # Mark that every row was queued: from now on a replayed S3 event is ignored.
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
