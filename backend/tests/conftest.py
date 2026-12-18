"""Pytest configuration: expose common layer and lambda handlers on sys.path."""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
LAYER_PYTHON = BACKEND_DIR / "layers" / "common"
if str(LAYER_PYTHON) not in sys.path:
    sys.path.insert(0, str(LAYER_PYTHON))

os.environ.setdefault("AWS_DEFAULT_REGION", "ap-southeast-2")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("TABLE_NAME", "feedback-sentiment-test")
os.environ.setdefault("BUCKET_NAME", "feedback-sentiment-uploads-test")
os.environ.setdefault("SHARD_COUNT", "10")

ADMIN_CONTEXT = {"authorizer": {"jwt": {"claims": {"cognito:groups": ["admin"]}}}}
