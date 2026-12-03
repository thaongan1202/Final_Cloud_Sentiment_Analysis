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
    failures: list[dict[str, str]] = []
    touched_imports: set[str] = set()

    for record in event.get("Records", []):
        message_id = record["messageId"]
        attrs = record.get("attributes") or {}
        receive_count = int(attrs.get("ApproximateReceiveCount", "1"))

        try:
            body = json.loads(record["body"])
            review_id = str(body["reviewId"])
            import_id = body.get("importId")
        except Exception:
            # Permanent malformed message — do not retry endlessly
            continue

        if import_id:
            touched_imports.add(import_id)

        claim_id = str(uuid.uuid4())
        t0 = time.perf_counter()
        claimed, item = claim_review_for_processing(
            table_name=settings.table_name,
            review_id=review_id,
            claim_id=claim_id,
            lease_seconds=settings.lease_seconds,
        )

        if not claimed:
            if not item:
                # Review item does not exist
                continue
            cur_status = item.get("status")
            if cur_status in {"DONE", "FAILED"}:
                # Already finalized — acknowledge & delete SQS message
                continue
            # Another worker currently holds active lease -> transient retry
            failures.append({"itemIdentifier": message_id})
            continue

        assert item is not None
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
            continue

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
        except ClientError as exc:
            err_code = exc.response["Error"]["Code"]
            if err_code == "ConditionalCheckFailedException":
                # Another worker took over or review already finalized -> skip
                continue
            if receive_count >= MAX_RECEIVE_COUNT:
                mark_review_failed(
                    table_name=settings.table_name,
                    review_id=review_id,
                    error_code=err_code,
                    import_id=item.get("importId"),
                    row_number=row_num,
                    shard_count=settings.shard_count,
                    expected_claim_id=claim_id,
                )
            else:
                failures.append({"itemIdentifier": message_id})
            log_event(
                stage="worker_ddb_error",
                request_id=request_id,
                review_id=review_id,
                import_id=str(item.get("importId") or ""),
                error_code=err_code,
            )
        except Exception as exc:
            err_name = type(exc).__name__
            if receive_count >= MAX_RECEIVE_COUNT:
                mark_review_failed(
                    table_name=settings.table_name,
                    review_id=review_id,
                    error_code=err_name,
                    import_id=item.get("importId"),
                    row_number=row_num,
                    shard_count=settings.shard_count,
                    expected_claim_id=claim_id,
                )
            else:
                failures.append({"itemIdentifier": message_id})
            log_event(
                stage="worker_unexpected_error",
                request_id=request_id,
                review_id=review_id,
                import_id=str(item.get("importId") or ""),
                error_code=err_name,
            )

    for imp_id in touched_imports:
        try:
            maybe_finalize_import(table_name=settings.table_name, import_id=imp_id)
        except Exception:
            pass

    return {"batchItemFailures": failures}
