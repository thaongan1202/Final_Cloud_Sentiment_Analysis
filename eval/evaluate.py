"""Evaluation script for Mục 8.4: Cohen's kappa, 4-class & 3-class metrics, star conflict."""

from __future__ import annotations

import argparse
import csv
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "layers" / "common" / "python"))

LABELS_4 = ["POSITIVE", "NEGATIVE", "NEUTRAL", "MIXED"]
LABELS_3 = ["POSITIVE", "NEGATIVE", "NEUTRAL"]


def cohens_kappa(y1: list[str], y2: list[str], labels: list[str]) -> float:
    n = len(y1)
    if n == 0:
        return 0.0
    p_o = sum(a == b for a, b in zip(y1, y2)) / n
    c1 = Counter(y1)
    c2 = Counter(y2)
    p_e = sum((c1[l] / n) * (c2[l] / n) for l in labels)
    if math.isclose(1.0 - p_e, 0.0):
        return 1.0
    return (p_o - p_e) / (1.0 - p_e)


def wilson_95_ci(correct: int, total: int) -> tuple[float, float]:
    if total == 0:
        return (0.0, 0.0)
    z = 1.96
    p = correct / total
    denom = 1.0 + z * z / total
    center = (p + z * z / (2 * total)) / denom
    half = (z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def compute_metrics(y_true: list[str], y_pred: list[str], labels: list[str]) -> dict:
    matrix: dict[str, dict[str, int]] = {
        t: {p: 0 for p in labels} for t in labels
    }
    for t, p in zip(y_true, y_pred):
        if t in matrix and p in matrix[t]:
            matrix[t][p] += 1

    total = len(y_true)
    correct = sum(t == p for t, p in zip(y_true, y_pred))
    acc = correct / total if total else 0.0
    ci_low, ci_high = wilson_95_ci(correct, total)

    per_class = {}
    f1s = []
    for lbl in labels:
        tp = matrix[lbl][lbl]
        fp = sum(matrix[t][lbl] for t in labels if t != lbl)
        fn = sum(matrix[lbl][p] for p in labels if p != lbl)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        per_class[lbl] = {"precision": prec, "recall": rec, "f1": f1, "support": tp + fn}
        f1s.append(f1)

    return {
        "total": total,
        "accuracy": acc,
        "ci95": (ci_low, ci_high),
        "macro_f1": sum(f1s) / len(f1s) if f1s else 0.0,
        "per_class": per_class,
        "confusion_matrix": matrix,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate sentiment labeling & predictions.")
    parser.add_argument("csv_path", type=Path, help="Path to labeled CSV")
    parser.add_argument("--kappa", action="store_true", help="Compute annotator1 vs annotator2 kappa")
    args = parser.parse_args()

    rows = list(csv.DictReader(args.csv_path.open("r", encoding="utf-8")))
    if args.kappa:
        pairs = [
            (r["annotator1_label"].strip(), r["annotator2_label"].strip())
            for r in rows
            if r.get("annotator1_label", "").strip() and r.get("annotator2_label", "").strip()
        ]
        if not pairs:
            print("Chưa có dữ liệu ở annotator1_label / annotator2_label.")
            return
        y1, y2 = zip(*pairs)
        k = cohens_kappa(list(y1), list(y2), LABELS_4)
        agree = sum(a == b for a, b in pairs)
        print(f"Annotated pairs: {len(pairs)} | Agreement: {agree}/{len(pairs)} ({agree/len(pairs):.1%}) | Cohen's kappa: {k:.4f}")
        return

    # pyrefly: ignore[missing-import]
    from common.analyzer import analyze_text  # local import after sys.path setup

    labeled = [r for r in rows if r.get("gold_label", "").strip() in LABELS_4]
    if not labeled:
        print("Chưa có cột gold_label (4 nhãn) trong file CSV để chấm độ chính xác.")
        return

    y_true, y_pred = [], []
    star_conflicts = 0
    star_total = 0
    for r in labeled:
        res = analyze_text(r["text"])
        pred = res["sentiment"]
        gold = r["gold_label"].strip()
        y_true.append(gold)
        y_pred.append(pred)
        rating = int(r["rating"]) if r.get("rating") else None
        if rating is not None and (rating <= 2 or rating >= 4):
            star_total += 1
            if (rating <= 2 and pred == "POSITIVE") or (rating >= 4 and pred == "NEGATIVE"):
                star_conflicts += 1

    m4 = compute_metrics(y_true, y_pred, LABELS_4)
    y_true3 = ["NEUTRAL" if x == "MIXED" else x for x in y_true]
    y_pred3 = ["NEUTRAL" if x == "MIXED" else x for x in y_pred]
    m3 = compute_metrics(y_true3, y_pred3, LABELS_3)

    print(f"=== 4-Class Evaluation (n={m4['total']}) ===")
    print(f"Accuracy: {m4['accuracy']:.2%} (95% CI: {m4['ci95'][0]:.2%} - {m4['ci95'][1]:.2%}) | Macro-F1: {m4['macro_f1']:.4f}")
    for lbl, stats in m4["per_class"].items():
        print(f"  {lbl:8s}: P={stats['precision']:.3f} R={stats['recall']:.3f} F1={stats['f1']:.3f} (n={stats['support']})")
    print(f"\n=== 3-Class Evaluation (MIXED->NEUTRAL, n={m3['total']}) ===")
    print(f"Accuracy: {m3['accuracy']:.2%} | Macro-F1: {m3['macro_f1']:.4f}")
    if star_total:
        print(f"\nStar-rating conflict rate (on 1-2 & 4-5 stars): {star_conflicts}/{star_total} ({star_conflicts/star_total:.2%})")


if __name__ == "__main__":
    main()
