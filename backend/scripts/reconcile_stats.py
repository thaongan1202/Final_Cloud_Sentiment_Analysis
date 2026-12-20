"""Script đối soát AP12 (C20 / F7): So sánh STATS#GLOBAL (sharded) với số đếm thực từ REV#."""

from __future__ import annotations

import argparse
import json
import sys
import boto3
from boto3.dynamodb.conditions import Key


def reconcile(table_name: str, region: str) -> int:
    ddb = boto3.resource("dynamodb", region_name=region)
    table = ddb.Table(table_name)

    agg = {"total": 0, "positive": 0, "negative": 0, "neutral": 0, "mixed": 0, "failed": 0}
    resp = table.query(KeyConditionExpression=Key("PK").eq("STATS#GLOBAL"))
    for shard in resp.get("Items", []):
        for k in agg:
            agg[k] += int(shard.get(k, 0))

    actual = {"total": 0, "positive": 0, "negative": 0, "neutral": 0, "mixed": 0, "failed": 0}
    scan_kwargs: dict = {
        "ProjectionExpression": "PK, #st, sentiment",
        "ExpressionAttributeNames": {"#st": "status"},
    }
    while True:
        sresp = table.scan(**scan_kwargs)
        for item in sresp.get("Items", []):
            pk = item.get("PK", "")
            if not pk.startswith("REV#"):
                continue
            status = item.get("status")
            if status == "DONE":
                actual["total"] += 1
                sent = str(item.get("sentiment") or "").lower()
                if sent in actual:
                    actual[sent] += 1
            elif status == "FAILED":
                actual["failed"] += 1
        last_key = sresp.get("LastEvaluatedKey")
        if not last_key:
            break
        scan_kwargs["ExclusiveStartKey"] = last_key

    matched = agg == actual
    result = {
        "tableName": table_name,
        "region": region,
        "statsGlobal": agg,
        "actualFromReviews": actual,
        "matched": matched,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if matched else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AP12 DynamoDB Reconciliation Tool")
    parser.add_argument("--table", required=True, help="DynamoDB TableName")
    parser.add_argument("--region", default="ap-southeast-2", help="AWS Region")
    args = parser.parse_args()
    sys.exit(reconcile(args.table, args.region))