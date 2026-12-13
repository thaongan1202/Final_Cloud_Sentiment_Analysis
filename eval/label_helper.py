"""Terminal helper for labeling (Muc 8.4). Shows only `text`, never the star rating or the other annotator's label.

  python3 eval/label_helper.py eval/calibration_100.csv --annotator 1     # label (resumable, saves after each item)
  python3 eval/label_helper.py eval/calibration_100.csv --finalize        # copy agreed labels into gold_label, list disagreements

Keys: p=POSITIVE  n=NEGATIVE  u=NEUTRAL  m=MIXED  s=skip  b=back one item  q=quit
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

KEYS = {"p": "POSITIVE", "n": "NEGATIVE", "u": "NEUTRAL", "m": "MIXED"}
LABELS = set(KEYS.values())


def load(path: Path) -> tuple[list[str], list[dict]]:
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def save(path: Path, fields: list[str], rows: list[dict]) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def finalize(path: Path) -> None:
    fields, rows = load(path)
    agreed = disagreed = pending = 0
    todo = []
    for r in rows:
        a1, a2 = r["annotator1_label"].strip(), r["annotator2_label"].strip()
        if not a1 or not a2:
            pending += 1
        elif a1 == a2:
            if not r["gold_label"].strip():
                r["gold_label"] = a1
            agreed += 1
        else:
            disagreed += 1
            if not r["gold_label"].strip():
                todo.append(r)
    save(path, fields, rows)
    print(f"Dong thuan: {agreed} | Bat dong: {disagreed} | Chua du 2 nhan: {pending}")
    if todo:
        print("\nCac dong bat dong can nguoi thu 3 chot vao cot gold_label:")
        for r in todo:
            print(f"- {r['sample_id']}: A1={r['annotator1_label']} A2={r['annotator2_label']} | {r['text'][:110]}")


def label(path: Path, annotator: int) -> None:
    col = f"annotator{annotator}_label"
    fields, rows = load(path)
    idx = next((i for i, r in enumerate(rows) if not r[col].strip()), len(rows))
    print(__doc__)
    while idx < len(rows):
        r = rows[idx]
        done = sum(1 for x in rows if x[col].strip())
        print(f"\n[{done}/{len(rows)}] {r['sample_id']}\n{r['text']}\n")
        k = input("Nhan (p/n/u/m, s, b, q): ").strip().lower()
        if k == "q":
            break
        if k == "b":
            idx = max(0, idx - 1)
            continue
        if k == "s":
            idx += 1
            continue
        if k in KEYS:
            r[col] = KEYS[k]
            save(path, fields, rows)
            idx += 1
        else:
            print("Phim khong hop le.")
    print(f"Da luu. Da gan {sum(1 for x in rows if x[col].strip())}/{len(rows)}.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path", type=Path)
    ap.add_argument("--annotator", type=int, choices=[1, 2])
    ap.add_argument("--finalize", action="store_true")
    a = ap.parse_args()
    if a.finalize:
        finalize(a.csv_path)
    elif a.annotator:
        label(a.csv_path, a.annotator)
    else:
        ap.error("Can --annotator 1|2 hoac --finalize")


if __name__ == "__main__":
    main()
