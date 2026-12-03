"""Shared configuration loaded from Lambda environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    table_name: str
    bucket_name: str
    queue_url: str
    allowed_origin: str
    default_language: str
    max_rows: int
    max_chars: int
    max_file_bytes: int
    confidence_threshold: float
    kp_min_score: float
    lease_seconds: int
    shard_count: int
    log_level: str


def get_settings() -> Settings:
    return Settings(
        table_name=os.environ.get("TABLE_NAME", ""),
        bucket_name=os.environ.get("BUCKET_NAME", ""),
        queue_url=os.environ.get("QUEUE_URL", ""),
        allowed_origin=os.environ.get("ALLOWED_ORIGIN", "*"),
        default_language=os.environ.get("DEFAULT_LANGUAGE", "en").lower(),
        max_rows=int(os.environ.get("MAX_ROWS", "10000")),
        max_chars=int(os.environ.get("MAX_CHARS", "1000")),
        max_file_bytes=int(os.environ.get("MAX_FILE_BYTES", "10485760")),
        confidence_threshold=float(os.environ.get("CONFIDENCE_THRESHOLD", "0.55")),
        kp_min_score=float(os.environ.get("KP_MIN_SCORE", "0.20")),
        lease_seconds=int(os.environ.get("LEASE_SECONDS", "120")),
        shard_count=max(1, int(os.environ.get("SHARD_COUNT", "10"))),
        log_level=os.environ.get("LOG_LEVEL", "INFO"),
    )
