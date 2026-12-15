"""Lambda handler for /imports routes (presigned POST, status, retry-failed)."""

from __future__ import annotations

import json
import uuid
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key

from common.config import get_settings
from common.db import get_table, stats_shard_sk, utc_now_epoch, utc_now_iso
from common.http_utils import json_response, log_event, parse_json_body


def _send_sqs_batches(queue_url: str, messages: list[dict[str, str]]) -> int:
    sqs = boto3.client("sqs")
    sent = 0
    for i in range(0, len(messages), 10):
        chunk = messages[i : i + 10]
        entries = [
            {"Id": str(idx), "MessageBody": json.dumps(msg)}
            for idx, msg in enumerate(chunk)
        ]
        resp = sqs.send_message_batch(QueueUrl=queue_url, Entries=entries)
        sent += len(resp.get("Successful", []))
    return sent


def _handle_create_import(event: dict[str, Any], request_id: str) -> dict[str, Any]:
    settings = get_settings()
    body = parse_json_body(event)
    file_name = str(body.get("fileName") or "").strip()
    file_size = int(body.get("fileSize") or 0)

    if not file_name.lower().endswith(".csv"):
        return json_response(400, {"error": "ONLY_CSV_ALLOWED"})
    if file_size <= 0 or file_size > settings.max_file_bytes:
        return json_response(
            400,
            {"error": "FILE_SIZE_OUT_OF_RANGE", "maxBytes": settings.max_file_bytes},
        )

    import_id = str(uuid.uuid4())
    safe_name = file_name.replace("/", "_").replace("\\", "_")
    s3_key = f"uploads/{import_id}/{safe_name}"
    now_iso = utc_now_iso()

    table = get_table(settings.table_name)
    table.put_item(
        Item={
            "PK": f"IMP#{import_id}",
            "SK": "META",
            "GSI2PK": "IMPORTS",
            "GSI2SK": f"{now_iso}#{import_id}",
            "fileName": safe_name,
            "s3Key": s3_key,
            "status": "CREATED",
            "totalRows": 0,
            "validRows": 0,
            "invalidRows": 0,
            "processed": 0,
            "failed": 0,
            "errorSamples": [],
            "createdAt": now_iso,
        }
    )

    s3 = boto3.client("s3")
    presigned = s3.generate_presigned_post(
        Bucket=settings.bucket_name,
        Key=s3_key,
        Fields={"Content-Type": "text/csv"},
        Conditions=[
            {"Content-Type": "text/csv"},
            ["content-length-range", 1, settings.max_file_bytes],
            ["starts-with", "$key", f"uploads/{import_id}/"],
        ],
        ExpiresIn=300,
    )
    log_event(stage="api_imports_create", request_id=request_id, import_id=import_id)
    return json_response(
        201,
        {
            "importId": import_id,
            "s3Key": s3_key,
            "presignedPost": presigned,
        },
    )


def _handle_list_imports(event: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    params = event.get("queryStringParameters") or {}
    limit = min(50, max(1, int(params.get("limit") or 20)))
    resp = get_table(settings.table_name).query(
        IndexName="GSI2",
        KeyConditionExpression=Key("GSI2PK").eq("IMPORTS"),
        ScanIndexForward=False,
        Limit=limit,
    )
    items = [
        {
            "importId": it["PK"].removeprefix("IMP#"),
            "fileName": it.get("fileName"),
            "status": it.get("status"),
            "totalRows": it.get("totalRows", 0),
            "validRows": it.get("validRows", 0),
            "invalidRows": it.get("invalidRows", 0),
            "processed": it.get("processed", 0),
            "failed": it.get("failed", 0),
            "createdAt": it.get("createdAt"),
            "completedAt": it.get("completedAt"),
        }
        for it in resp.get("Items", [])
    ]
    return json_response(200, {"items": items})


def _handle_get_import(import_id: str) -> dict[str, Any]:
    settings = get_settings()
    table = get_table(settings.table_name)
    imp = table.get_item(Key={"PK": f"IMP#{import_id}", "SK": "META"}).get("Item")
    if not imp:
        return json_response(404, {"error": "IMPORT_NOT_FOUND"})

    failed_rows = table.query(
        IndexName="GSI3",
        KeyConditionExpression=(
            Key("GSI3PK").eq(f"IMP#{import_id}") & Key("GSI3SK").begins_with("FAILED#")
        ),
        Limit=20,
    ).get("Items", [])

    return json_response(
        200,
        {
            "importId": import_id,
            **{k: v for k, v in imp.items() if k not in {"PK", "SK", "GSI2PK", "GSI2SK"}},
            "failedSamples": [
                {
                    "reviewId": r["PK"].removeprefix("REV#"),
                    "rowNumber": r.get("rowNumber"),
                    "errorCode": r.get("errorCode"),
                }
                for r in failed_rows
            ],
        },
    )


def _handle_retry_failed(import_id: str, request_id: str) -> dict[str, Any]:
    settings = get_settings()
    table = get_table(settings.table_name)
    imp = table.get_item(Key={"PK": f"IMP#{import_id}", "SK": "META"}).get("Item")
    if not imp:
        return json_response(404, {"error": "IMPORT_NOT_FOUND"})

    now_epoch = utc_now_epoch()
    candidates: list[dict[str, Any]] = []

    for prefix in ("FAILED#", "PROCESSING#", "PENDING#"):
        query_kwargs: dict[str, Any] = {
            "IndexName": "GSI3",
            "KeyConditionExpression": (
                Key("GSI3PK").eq(f"IMP#{import_id}") & Key("GSI3SK").begins_with(prefix)
            ),
        }
        while True:
            resp = table.query(**query_kwargs)
            for item in resp.get("Items", []):
                if prefix == "PROCESSING#":
                    lease_exp = int(item.get("leaseExpiresAt") or 0)
                    if lease_exp >= now_epoch:
                        continue
                candidates.append(item)
            last_key = resp.get("LastEvaluatedKey")
            if not last_key:
                break
            query_kwargs["ExclusiveStartKey"] = last_key

    messages: list[dict[str, str]] = []
    retried_from_failed = 0

    for item in candidates:
        review_id = item["PK"].removeprefix("REV#")
        row_num = int(item.get("rowNumber") or 0)
        was_failed = item.get("status") == "FAILED"

        table.update_item(
            Key={"PK": item["PK"], "SK": "META"},
            UpdateExpression="SET #st = :pend, GSI3SK = :g3sk REMOVE claimId, leaseExpiresAt, errorCode",
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={
                ":pend": "PENDING",
                ":g3sk": f"PENDING#{row_num:06d}",
            },
        )
        if was_failed:
            retried_from_failed += 1
            shard_sk = stats_shard_sk(review_id)
            table.update_item(
                Key={"PK": "STATS#GLOBAL", "SK": shard_sk},
                UpdateExpression="ADD failed :neg",
                ExpressionAttributeValues={":neg": -1},
            )
        messages.append({"reviewId": review_id, "importId": import_id})

    enqueued = _send_sqs_batches(settings.queue_url, messages) if messages else 0
    if enqueued > 0:
        update_expr = "SET #st = :proc"
        expr_vals: dict[str, Any] = {":proc": "PROCESSING"}
        if retried_from_failed > 0:
            update_expr += " ADD failed :neg_fail"
            expr_vals[":neg_fail"] = -retried_from_failed
        table.update_item(
            Key={"PK": f"IMP#{import_id}", "SK": "META"},
            UpdateExpression=update_expr,
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues=expr_vals,
        )

    log_event(
        stage="api_imports_retry_failed",
        request_id=request_id,
        import_id=import_id,
        extra={"requeued": enqueued, "retriedFromFailed": retried_from_failed},
    )
    return json_response(200, {"importId": import_id, "requeued": enqueued})


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    request_id = getattr(context, "aws_request_id", "")
    route_key = event.get("routeKey") or ""
    method = event.get("requestContext", {}).get("http", {}).get("method", "")
    path_params = event.get("pathParameters") or {}
    import_id = path_params.get("id", "")

    if route_key == "POST /imports" or (method == "POST" and not import_id):
        return _handle_create_import(event, request_id)
    if route_key == "GET /imports" or (method == "GET" and not import_id):
        return _handle_list_imports(event)
    if route_key == "GET /imports/{id}" or (method == "GET" and import_id):
        return _handle_get_import(import_id)
    if route_key == "POST /imports/{id}/retry-failed" or (method == "POST" and import_id):
        return _handle_retry_failed(import_id, request_id)

    return json_response(404, {"error": "ROUTE_NOT_FOUND"})