"""Fetch small, non-commercial academic samples from Amazon Reviews 2023 (McAuley Lab).

Source: https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023
Category used: Appliances.jsonl (streamed via HTTP Range so only a small prefix is downloaded).
Excludes user_id to avoid PII / re-identification.
"""

from __future__ import annotations

import csv
import datetime as dt
import html
import json
import random
import urllib.request
from pathlib import Path

DATASET_URL = (
    "https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/"
    "resolve/main/raw/review_categories/Appliances.jsonl"
)
# ~10 MB gives ~20,000+ raw JSONL lines — enough for stratified eval + 5,000-row large CSV demo
RANGE_BYTES = "bytes=0-10485759"
SEED = 20261202


def clean_text(title: str, text: str) -> str:
    combined = f"{title.strip()}. {text.strip()}" if title.strip() else text.strip()
    combined = html.unescape(combined).replace("\r\n", " ").replace("\n", " ")
    return " ".join(combined.split())


def fetch_raw_reviews() -> list[dict]:
    req = urllib.request.Request(
        DATASET_URL,
        headers={"Range": RANGE_BYTES, "User-Agent": "HCMUTE-Cloud-Project-Eval/1.0"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw_bytes = resp.read()

    lines = raw_bytes.decode("utf-8", errors="ignore").splitlines()
    # Drop the last potentially truncated line from HTTP Range cut
    if lines:
        lines = lines[:-1]

    records: list[dict] = []
    seen_texts: set[str] = set()
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue

        text = clean_text(str(row.get("title", "")), str(row.get("text", "")))
        if not text or len(text) < 5 or len(text) > 1000:
            continue
        if text in seen_texts:
            continue
        seen_texts.add(text)

        rating_val = row.get("rating")
        try:
            rating = int(round(float(rating_val)))
        except (TypeError, ValueError):
            continue
        if rating < 1 or rating > 5:
            continue

        ts_ms = row.get("timestamp")
        try:
            created_at = dt.datetime.fromtimestamp(
                int(ts_ms) / 1000.0, tz=dt.timezone.utc
            ).strftime("%Y-%m-%d")
        except (TypeError, ValueError, OSError):
            created_at = "2023-01-01"

        records.append(
            {
                "text": text,
                "rating": rating,
                "productId": str(row.get("parent_asin") or row.get("asin") or ""),
                "created_at": created_at,
                "language": "en",
            }
        )
    return records


def stratified_sample(
    records: list[dict], counts_by_rating: dict[int, int], rng: random.Random
) -> tuple[list[dict], list[dict]]:
    buckets: dict[int, list[dict]] = {r: [] for r in range(1, 6)}
    for rec in records:
        buckets[rec["rating"]].append(rec)

    chosen: list[dict] = []
    chosen_texts: set[str] = set()
    for rating, target_n in counts_by_rating.items():
        pool = buckets[rating]
        rng.shuffle(pool)
        take = pool[:target_n]
        chosen.extend(take)
        chosen_texts.update(item["text"] for item in take)

    remaining = [r for r in records if r["text"] not in chosen_texts]
    rng.shuffle(chosen)
    return chosen, remaining


def write_eval_csv(path: Path, rows: list[dict]) -> None:
    fieldnames = [
        "sample_id",
        "text",
        "rating",
        "productId",
        "created_at",
        "annotator1_label",
        "annotator2_label",
        "gold_label",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for idx, row in enumerate(rows, start=1):
            writer.writerow(
                {
                    "sample_id": f"S{idx:04d}",
                    "text": row["text"],
                    "rating": row["rating"],
                    "productId": row["productId"],
                    "created_at": row["created_at"],
                    "annotator1_label": "",
                    "annotator2_label": "",
                    "gold_label": "",
                }
            )


def write_import_csv(path: Path, rows: list[dict]) -> None:
    fieldnames = ["text", "rating", "productId", "created_at", "language"]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    rng = random.Random(SEED)

    records = fetch_raw_reviews()
    print(f"Fetched {len(records)} clean unique reviews (<=1000 chars).")

    # 100 calibration samples balanced across ratings 1..5 (20 each)
    cal_rows, rem = stratified_sample(
        records, {1: 20, 2: 20, 3: 20, 4: 20, 5: 20}, rng
    )
    write_eval_csv(out_dir / "calibration_100.csv", cal_rows)

    # 350 test samples balanced across ratings 1..5 (70 each)
    test_rows, rem = stratified_sample(
        rem, {1: 70, 2: 70, 3: 70, 4: 70, 5: 70}, rng
    )
    write_eval_csv(out_dir / "test_350.csv", test_rows)

    # 20 small dev smoke-test rows & 5,000 large-CSV benchmark rows
    rng.shuffle(rem)
    write_import_csv(out_dir / "demo_small_20.csv", rem[:20])
    large_n = min(5000, len(rem))
    write_import_csv(out_dir / "demo_large_5000.csv", rem[:large_n])
    print(
        f"Wrote calibration_100.csv ({len(cal_rows)}), "
        f"test_350.csv ({len(test_rows)}), "
        f"demo_small_20.csv (20), "
        f"demo_large_5000.csv ({large_n})."
    )


if __name__ == "__main__":
    main()
