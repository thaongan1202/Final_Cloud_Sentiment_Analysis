"""HTTP response helpers and structured JSON logging (no PII text logged)."""

from __future__ import annotations

import base64
import json
import logging
import re
from functools import wraps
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
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    return value if isinstance(value, dict) else {}


def admin_api(handler):
    """HTTP API validates the JWT. Trust only its authorizer context for groups."""

    @wraps(handler)
    def guarded(event, context):
        auth = (event.get("requestContext") or {}).get("authorizer") or {}
        claims = (auth.get("jwt") or {}).get("claims") or {}
        if not claims:
            return json_response(401, {"error": "UNAUTHORIZED"})
        groups = claims.get("cognito:groups", [])
        if isinstance(groups, str):
            # HTTP API may stringify an array, e.g. "[staff admin]".
            groups = re.findall(r"[^,\s\[\]\"']+", groups)
        if not isinstance(groups, list) or "admin" not in groups:
            return json_response(403, {"error": "ADMIN_REQUIRED"})
        return handler(event, context)

    return guarded


def page_limit(params, maximum):
    try:
        return min(maximum, max(1, int(params.get("limit") or 20)))
    except (TypeError, ValueError):
        return None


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


def encode_cursor(key: dict[str, Any] | None) -> str | None:
    if not key:
        return None
    return base64.urlsafe_b64encode(json.dumps(key).encode("utf-8")).decode("ascii")


def decode_cursor(cursor: str | None) -> dict[str, Any] | None:
    if not cursor:
        return None
    try:
        return json.loads(
            base64.b64decode(cursor, altchars=b"-_", validate=True).decode("utf-8")
        )
    except (ValueError, TypeError):
        return None


def valid_cursor(key, index, partition, prefix):
    return (
        isinstance(key, dict)
        and set(key) == {"PK", "SK", index + "PK", index + "SK"}
        and all(
            isinstance(v, str) and 0 < len(v.encode("utf-8")) <= 1024
            for v in key.values()
        )
        and key["PK"].startswith(prefix)
        and key["SK"] == "META"
        and key[index + "PK"] == partition
    )
