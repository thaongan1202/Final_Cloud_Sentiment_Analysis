"""HTTP response helpers and structured JSON logging (no PII text logged)."""

from __future__ import annotations

import json
import logging
from decimal import Decimal
from typing import Any

logger = logging.getLogger("feedback")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(message)s")


class DecimalEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            return int(obj) if obj % 1 == 0 else float(obj)
        return super().default(obj)


def json_response(status_code: int, body: dict[str, Any] | list[Any]) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, cls=DecimalEncoder, ensure_ascii=False),
    }


def parse_json_body(event: dict[str, Any]) -> dict[str, Any]:
    raw = event.get("body")
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    return json.loads(raw)


def log_event(
    *,
    stage: str,
    request_id: str = "",
    review_id: str = "",
    import_id: str = "",
    error_code: str = "",
    duration_ms: float | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """Emit structured JSON log without raw review content (Section 10.1 & 10.2)."""
    payload: dict[str, Any] = {
        "stage": stage,
        "requestId": request_id,
        "reviewId": review_id,
        "importId": import_id,
        "errorCode": error_code,
    }
    if duration_ms is not None:
        payload["durationMs"] = round(duration_ms, 2)
    if extra:
        payload.update(extra)
    logger.info(json.dumps(payload, cls=DecimalEncoder, ensure_ascii=False))
