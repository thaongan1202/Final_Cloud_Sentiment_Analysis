"""Lambda handler for /imports routes (presigned POST, status, retry-failed)."""

from __future__ import annotations

import json
import uuid
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from boto3.dynamodb.conditions import Key

from common.config import get_settings
from common.db import (
    get_ddb_client,
    serialize_item,
    get_table,
    stats_shard_sk,
    utc_now_epoch,
    utc_now_iso,
)
from common.http_utils import (
    decode_cursor,
    encode_cursor,
    valid_cursor,
    admin_api,
    page_limit,
    json_response,
    log_event,
    parse_json_body,
)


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
    file_name = body.get("fileName")
    if not isinstance(file_name, str) or len(file_name.encode("utf-8")) > 900:
        return json_response(400, {"error": "INVALID_FILE_NAME"})
    file_name = file_name.strip()
    file_size = body.get("fileSize")
    if type(file_size) is not int:
        return json_response(400, {"error": "FILE_SIZE_OUT_OF_RANGE"})

    if any(ord(char) < 32 for char in file_name) or "${" in file_name:
        return json_response(400, {"error": "INVALID_FILE_NAME"})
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

    s3 = boto3.client(
        "s3",
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )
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
    limit = page_limit(params, 50)
    if limit is None:
        return json_response(400, {"error": "INVALID_QUERY"})
    start = decode_cursor(params.get("cursor"))
    if params.get("cursor") and not valid_cursor(start, "GSI2", "IMPORTS", "IMP#"):
        return json_response(400, {"error": "INVALID_CURSOR"})
    resp = get_table(settings.table_name).query(
        **({"ExclusiveStartKey": start} if start else {}),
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
    return json_response(
        200, {"items": items, "nextCursor": encode_cursor(resp.get("LastEvaluatedKey"))}
    )


def _handle_get_import(import_id: str) -> dict[str, Any]:
    settings = get_settings()
    table = get_table(settings.table_name)
    imp = table.get_item(
        ConsistentRead=True, Key={"PK": f"IMP#{import_id}", "SK": "META"}
    ).get("Item")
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
            **{
                k: v
                for k, v in imp.items()
                if k not in {"PK", "SK", "GSI2PK", "GSI2SK"}
            },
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


def _handle_retry_failed(
    import_id: str, request_id: str, cursor=None
) -> dict[str, Any]:
    settings = get_settings()
    table = get_table(settings.table_name)
    imp = table.get_item(
        ConsistentRead=True, Key={"PK": f"IMP#{import_id}", "SK": "META"}
    ).get("Item")
    if not imp:
        return json_response(404, {"error": "IMPORT_NOT_FOUND"})

    # Visit PENDING first so transitions to PENDING cannot re-enter this pass.
    prefixes = ("PENDING#", "PROCESSING#", "FAILED#")
    start = decode_cursor(cursor)
    phase = 0
    if cursor:
        if not valid_cursor(start, "GSI3", f"IMP#{import_id}", "REV#"):
            return json_response(400, {"error": "INVALID_CURSOR"})
        prefix = start["GSI3SK"].partition("#")[0] + "#"
        if prefix not in prefixes:
            return json_response(400, {"error": "INVALID_CURSOR"})
        phase = prefixes.index(prefix)
    now_epoch = utc_now_epoch()
    enqueued = 0
    next_key = None
    try:
        for prefix in prefixes[phase:]:
            response = table.query(
                IndexName="GSI3",
                KeyConditionExpression=(
                    Key("GSI3PK").eq(f"IMP#{import_id}")
                    & Key("GSI3SK").begins_with(prefix)
                ),
                Limit=10,
                **({"ExclusiveStartKey": start} if start else {}),
            )
            start = None
            messages = []
            for item in response.get("Items", []):
                if (
                    prefix == "PROCESSING#"
                    and int(item.get("leaseExpiresAt") or 0) >= now_epoch
                ):
                    continue
                if _reset_for_retry(settings, item, import_id, now_epoch):
                    messages.append(
                        {
                            "reviewId": item["PK"].removeprefix("REV#"),
                            "importId": import_id,
                        }
                    )
            if messages:
                sent = _send_sqs_batches(settings.queue_url, messages)
                enqueued += sent
                if sent != len(messages):
                    return json_response(
                        503, {"error": "QUEUE_RETRY_NEEDED", "requeued": enqueued}
                    )
            next_key = response.get("LastEvaluatedKey")
            if next_key:
                break
    except (ClientError, BotoCoreError):
        log_event(stage="retry_send_error", request_id=request_id, import_id=import_id)
        return json_response(503, {"error": "QUEUE_RETRY_NEEDED", "requeued": enqueued})
    log_event(
        stage="api_imports_retry_failed",
        request_id=request_id,
        import_id=import_id,
        extra={"requeued": enqueued},
    )
    return json_response(
        200,
        {
            "importId": import_id,
            "requeued": enqueued,
            "nextCursor": encode_cursor(next_key),
        },
    )


def _reset_for_retry(settings, item, import_id, now):
    """GSI3 can be stale. Verify the source state before changing either counter."""
    state = item["status"]
    if state not in {"PENDING", "PROCESSING", "FAILED"}:
        return False
    values = {
        ":old": state,
        ":new": "PENDING",
        ":sk": f"PENDING#{int(item['rowNumber']):06d}",
    }
    condition = "#st = :old"
    if state == "PROCESSING":
        condition += (
            " AND (attribute_not_exists(leaseExpiresAt) OR leaseExpiresAt < :now)"
        )
        values[":now"] = now

    def update(pk, sk, expression, vals, **extra):
        return {
            "Update": {
                "TableName": settings.table_name,
                "Key": serialize_item({"PK": pk, "SK": sk}),
                "UpdateExpression": expression,
                "ExpressionAttributeValues": serialize_item(vals),
                **extra,
            }
        }

    names = {"#st": "status"}
    actions = [
        update(
            item["PK"],
            "META",
            "SET #st = :new, GSI3SK = :sk REMOVE claimId, leaseExpiresAt, errorCode",
            values,
            ConditionExpression=condition,
            ExpressionAttributeNames=names,
        )
    ]
    if state == "FAILED":
        shard = stats_shard_sk(
            item["PK"].removeprefix("REV#"), getattr(settings, "shard_count", 10)
        )
        actions.extend(
            [
                update(
                    "STATS#GLOBAL",
                    shard,
                    "ADD failed :delta",
                    {":delta": -1, ":zero": 0},
                    ConditionExpression="failed > :zero",
                ),
                update(
                    f"IMP#{import_id}",
                    "META",
                    "SET #st = :running REMOVE completedAt ADD failed :delta",
                    {":running": "PROCESSING", ":delta": -1, ":zero": 0},
                    ConditionExpression="failed > :zero",
                    ExpressionAttributeNames=names,
                ),
            ]
        )
    try:
        get_ddb_client().transact_write_items(TransactItems=actions)
    except ClientError as exc:
        reasons = exc.response.get("CancellationReasons") or []
        if reasons and reasons[0].get("Code") == "ConditionalCheckFailed":
            return False
        raise
    return True


@admin_api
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
    if route_key == "POST /imports/{id}/retry-failed" or (
        method == "POST" and import_id
    ):
        return _handle_retry_failed(
            import_id,
            request_id,
            (event.get("queryStringParameters") or {}).get("cursor"),
        )

    return json_response(404, {"error": "ROUTE_NOT_FOUND"})
