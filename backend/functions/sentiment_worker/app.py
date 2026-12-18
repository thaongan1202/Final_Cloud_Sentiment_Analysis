"""Lambda SQS worker: lease-locks review, runs local NLP, commits atomic transaction."""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

from botocore.exceptions import ClientError

from common.analyzer import analyze_text
from common.config import get_settings
from common.db import (
    claim_review_for_processing,
    commit_done_review_transaction,
    mark_review_failed,
    maybe_finalize_import,
)
from common.http_utils import log_event
from common.text_utils import compute_needs_review, validate_review_input

MAX_RECEIVE_COUNT = 3


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    settings = get_settings()
    request_id = getattr(context, "aws_request_id", "")
    failures = []
    # One replay per import suffices if the final state transition failed.
    finalize = {}
    for record in event.get("Records", []):
        message_id = record["messageId"]
        try:
            body = json.loads(record["body"])
            review_id = body["reviewId"]
            if not isinstance(review_id, str) or not review_id.strip():
                raise ValueError("INVALID_REVIEW_ID")
            receive_count = int(
                (record.get("attributes") or {}).get("ApproximateReceiveCount", 1)
            )
            import_id = _process_review(settings, review_id, receive_count, request_id)
            if import_id:
                finalize[import_id] = message_id
        except Exception as exc:
            # Leave poison records to the queue redrive policy. Never log payloads.
            log_event(
                stage="worker_retry",
                request_id=request_id,
                error_code=type(exc).__name__,
            )
            failures.append({"itemIdentifier": message_id})

    for import_id, message_id in finalize.items():
        try:
            maybe_finalize_import(table_name=settings.table_name, import_id=import_id)
        except Exception as exc:
            log_event(
                stage="import_finalize_failed",
                request_id=request_id,
                import_id=import_id,
                error_code=type(exc).__name__,
            )
            failures.append({"itemIdentifier": message_id})
    return {"batchItemFailures": failures}


def _process_review(settings, review_id, receive_count, request_id):
    claim_id = str(uuid.uuid4())
    t0 = time.perf_counter()
    claimed, item = claim_review_for_processing(
        table_name=settings.table_name,
        review_id=review_id,
        claim_id=claim_id,
        lease_seconds=settings.lease_seconds,
    )

    if not item:
        raise LookupError("REVIEW_NOT_FOUND")
    # Use the persisted association, including on replay of a completed review.
    import_id = item.get("importId")
    if not claimed:
        if item.get("status") in {"DONE", "FAILED"}:
            return import_id
        raise RuntimeError("LEASE_ACTIVE")

    row_num = int(item["rowNumber"]) if item.get("rowNumber") is not None else None
    raw_text = item.get("textOriginal", "")
    lang = item.get("language", settings.default_language)
    rating = int(item["rating"]) if item.get("rating") is not None else None

    norm_text, perm_err = validate_review_input(
        raw_text, lang, settings.max_chars, settings.default_language
    )
    if perm_err or norm_text is None:
        # Permanent validation error: mark FAILED and delete SQS message
        mark_review_failed(
            table_name=settings.table_name,
            review_id=review_id,
            error_code=perm_err or "INVALID_INPUT",
            import_id=item.get("importId"),
            row_number=row_num,
            shard_count=settings.shard_count,
            expected_claim_id=claim_id,
        )
        log_event(
            stage="worker_permanent_error",
            request_id=request_id,
            review_id=review_id,
            import_id=str(item.get("importId") or ""),
            error_code=perm_err or "INVALID_INPUT",
        )
        return import_id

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
            expected_claim_id=claim_id,
        )
        log_event(
            stage="worker_done",
            request_id=request_id,
            review_id=review_id,
            import_id=str(item.get("importId") or ""),
            duration_ms=(time.perf_counter() - t0) * 1000,
        )
    except Exception as exc:
        if receive_count < MAX_RECEIVE_COUNT:
            raise
        code = (
            exc.response["Error"]["Code"]
            if isinstance(exc, ClientError)
            else type(exc).__name__
        )
        mark_review_failed(
            table_name=settings.table_name,
            review_id=review_id,
            error_code=code,
            import_id=import_id,
            row_number=row_num,
            shard_count=settings.shard_count,
            expected_claim_id=claim_id,
        )
        log_event(
            stage="worker_failed",
            request_id=request_id,
            review_id=review_id,
            import_id=import_id or "",
            error_code=code,
        )
    return import_id
