"""Kiểm tra bổ sung dữ liệu CSV và phát lại sự kiện trên Moto."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend/layers/common"))
sys.path.insert(0, str(ROOT / "backend/tests"))

# Bộ thử chỉ sử dụng tài nguyên giả lập của Moto.
os.environ.update(
    AWS_ACCESS_KEY_ID="testing",
    AWS_SECRET_ACCESS_KEY="testing",
    AWS_SESSION_TOKEN="testing",
    AWS_DEFAULT_REGION="ap-southeast-2",
    TABLE_NAME="feedback-sentiment-test",
    BUCKET_NAME="feedback-sentiment-uploads-test",
    SHARD_COUNT="10",
)

import boto3  # noqa: E402
from conftest import ADMIN_CONTEXT  # noqa: E402
from moto import mock_aws  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "pipeline_test_helpers", ROOT / "backend/tests/test_pipeline_e2e.py"
)
assert spec and spec.loader
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)


def check_csv() -> bool:
    parser = helpers._load_lambda("csv_parser")
    ok = True
    for filename, expected in [("demo_small_20.csv", 20), ("demo_large_5000.csv", 5000)]:
        raw = (ROOT / "eval" / filename).read_bytes()
        start = time.perf_counter()
        items, total, invalid, _, fatal = parser.parse_csv_bytes(
            raw_bytes=raw, import_id="sample", max_rows=10000,
            max_chars=1000, default_language="en",
        )
        elapsed = (time.perf_counter() - start) * 1000
        passed = total == expected and len(items) == expected and invalid == 0 and fatal is None
        print(f"{'PASS' if passed else 'FAIL'} {filename}: {len(items)}/{total} hợp lệ, {elapsed:.2f} ms")
        ok = ok and passed

    _, _, _, _, fatal = parser.parse_csv_bytes(
        raw_bytes=b"text,text,rating\nGreat product,Terrible product,1\n",
        import_id="duplicate", max_rows=10000, max_chars=1000, default_language="en",
    )
    rejected = fatal is not None
    print(f"{'PASS' if rejected else 'FAIL'} Cột text trùng: fatal={fatal}")
    return ok and rejected


@mock_aws
def check_s3_replay() -> bool:
    s3, sqs, queue_url = helpers._setup_aws_resources()
    imports = helpers._load_lambda("api_imports")
    parser = helpers._load_lambda("csv_parser")
    worker = helpers._load_lambda("sentiment_worker")
    dashboard = helpers._load_lambda("api_dashboard")
    response = imports.lambda_handler(
        {
            "requestContext": ADMIN_CONTEXT,
            "routeKey": "POST /imports",
            "body": json.dumps({"fileName": "sample.csv", "fileSize": 40}),
        },
        None,
    )
    data = json.loads(response["body"])
    key = data["s3Key"]
    s3.put_object(Bucket=os.environ["BUCKET_NAME"], Key=key, Body=b"text,rating\nExcellent product,5\n")
    event = {"Records": [{"s3": {"bucket": {"name": os.environ["BUCKET_NAME"]}, "object": {"key": key}}}]}
    table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    review_key = {"PK": f"REV#{data['importId']}_000001", "SK": "META"}

    def consume(allow_empty: bool = False) -> None:
        messages = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10).get("Messages", [])
        if not messages:
            if allow_empty:
                return
            raise RuntimeError("Không nhận được thông điệp từ hàng đợi giả lập")
        records = [
            {"messageId": m["MessageId"], "body": m["Body"], "attributes": {"ApproximateReceiveCount": "1"}}
            for m in messages
        ]
        result = worker.lambda_handler({"Records": records}, None)
        if result.get("batchItemFailures"):
            raise RuntimeError(f"Worker trả lỗi: {result['batchItemFailures']}")
        for message in messages:
            sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"])

    def total() -> int:
        result = dashboard.lambda_handler(
            {"requestContext": ADMIN_CONTEXT, "routeKey": "GET /dashboard/summary"}, None
        )
        return int(json.loads(result["body"])["total"])

    parser.lambda_handler(event, None)
    consume()
    before_status = table.get_item(Key=review_key)["Item"]["status"]
    before_total = total()
    parser.lambda_handler(event, None)
    replay_status = table.get_item(Key=review_key)["Item"]["status"]
    # Sau khi sửa lỗi, sự kiện phát lại bị bỏ qua nên có thể không còn thông điệp nào.
    consume(allow_empty=True)
    after_total = total()
    passed = before_status == "DONE" and replay_status == "DONE" and before_total == after_total
    print(
        f"{'PASS' if passed else 'FAIL'} Phát lại S3: trạng thái {before_status} → {replay_status}, "
        f"tổng {before_total} → {after_total}"
    )
    return passed


if __name__ == "__main__":
    csv_ok = check_csv()
    replay_ok = check_s3_replay()
    sys.exit(0 if csv_ok and replay_ok else 1)
