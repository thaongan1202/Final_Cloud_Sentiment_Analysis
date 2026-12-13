"""Evaluation script for Muc 8.4 (M2): kappa, 4-class and 3-class metrics,
confusion matrices, error export, per-category breakdown and star conflict.

Usage:
  python3 eval/evaluate.py --kappa eval/test_350.csv
  python3 eval/evaluate.py eval/calibration_100.csv --out eval/results
  python3 eval/evaluate.py eval/hard_cases_40.csv --out eval/results --by-category

Rule: tune thresholds ONLY on calibration_100.csv. Run test_350.csv once, for the final report.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "layers" / "common"))

LABELS_4 = ["POSITIVE", "NEGATIVE", "NEUTRAL", "MIXED"]
LABELS_3 = ["POSITIVE", "NEGATIVE", "NEUTRAL"]
CONTRAST_RE = re.compile(r"\b(but|however|although|though|except|yet|while)\b", re.I)
NEGATION_RE = re.compile(r"\b(not|no|never|n't|cannot|can't|won't|didn't|doesn't|isn't|wasn't)\b|n't", re.I)


def to_3(label: str) -> str:
    return "NEUTRAL" if label == "MIXED" else label


def cohens_kappa(y1: list[str], y2: list[str], labels: list[str]) -> float:
    n = len(y1)
    if n == 0:
        return 0.0
    p_o = sum(a == b for a, b in zip(y1, y2)) / n
    c1, c2 = Counter(y1), Counter(y2)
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
    matrix = {t: {p: 0 for p in labels} for t in labels}
    for t, p in zip(y_true, y_pred):
        if t in matrix and p in matrix[t]:
            matrix[t][p] += 1
    total = len(y_true)
    correct = sum(t == p for t, p in zip(y_true, y_pred))
    acc = correct / total if total else 0.0
    ci_low, ci_high = wilson_95_ci(correct, total)
    per_class, f1s = {}, []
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
        "correct": correct,
        "accuracy": acc,
        "ci95": (ci_low, ci_high),
        "macro_f1": sum(f1s) / len(f1s) if f1s else 0.0,
        "per_class": per_class,
        "confusion_matrix": matrix,
    }


def error_hint(text: str, gold: str, pred: str) -> str:
    """Cheap automatic hint for the error analysis; the team confirms by hand."""
    hints = []
    if len(text) < 25:
        hints.append("short_text")
    if CONTRAST_RE.search(text):
        hints.append("contrast_word")
    if NEGATION_RE.search(text):
        hints.append("negation")
    if gold == "MIXED" or pred == "MIXED":
        hints.append("mixed_boundary")
    return "|".join(hints)


def fmt_matrix(matrix: dict, labels: list[str]) -> str:
    head = "| gold \\ pred | " + " | ".join(labels) + " |"
    sep = "|---|" + "---|" * len(labels)
    rows = [f"| **{t}** | " + " | ".join(str(matrix[t][p]) for p in labels) + " |" for t in labels]
    return "\n".join([head, sep, *rows])


def fmt_metrics(title: str, m: dict, labels: list[str]) -> str:
    lo, hi = m["ci95"]
    lines = [
        f"### {title} (n={m['total']})",
        f"- Accuracy: **{m['accuracy']:.2%}** (95% CI Wilson: {lo:.2%} - {hi:.2%}) | Macro-F1: **{m['macro_f1']:.4f}**",
        "",
        "| Lop | Precision | Recall | F1 | Support |",
        "|---|---|---|---|---|",
    ]
    for lbl in labels:
        s = m["per_class"][lbl]
        lines.append(f"| {lbl} | {s['precision']:.3f} | {s['recall']:.3f} | {s['f1']:.3f} | {s['support']} |")
    lines += ["", "Ma tran nham lan:", "", fmt_matrix(m["confusion_matrix"], labels), ""]
    return "\n".join(lines)


def run_kappa(rows: list[dict]) -> str | None:
    pairs = [
        (r["annotator1_label"].strip(), r["annotator2_label"].strip())
        for r in rows
        if r.get("annotator1_label", "").strip() and r.get("annotator2_label", "").strip()
    ]
    if not pairs:
        return None
    y1, y2 = [list(x) for x in zip(*pairs)]
    k4 = cohens_kappa(y1, y2, LABELS_4)
    k3 = cohens_kappa([to_3(x) for x in y1], [to_3(x) for x in y2], LABELS_3)
    agree = sum(a == b for a, b in pairs)
    return (
        f"Annotated pairs: {len(pairs)} | Agreement: {agree}/{len(pairs)} ({agree/len(pairs):.1%}) | "
        f"Cohen's kappa 4 lop: {k4:.4f} | kappa 3 lop (MIXED->NEUTRAL): {k3:.4f}"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate sentiment labeling & predictions.")
    ap.add_argument("csv_path", type=Path)
    ap.add_argument("--kappa", action="store_true", help="Only compute annotator1 vs annotator2 kappa")
    ap.add_argument("--out", type=Path, help="Directory to save report .md and errors .csv")
    ap.add_argument("--by-category", action="store_true", help="Break accuracy down by 'category' column")
    args = ap.parse_args()

    rows = list(csv.DictReader(args.csv_path.open("r", encoding="utf-8")))

    if args.kappa:
        msg = run_kappa(rows)
        print(msg or "Chua co du lieu o annotator1_label / annotator2_label.")
        return

    from common.analyzer import analyze_text
    from common.text_utils import compute_needs_review

    labeled = [r for r in rows if r.get("gold_label", "").strip() in LABELS_4]
    if not labeled:
        print("Chua co cot gold_label (4 nhan) trong file CSV de cham do chinh xac.")
        return

    y_true, y_pred, errors = [], [], []
    star_conflicts = star_total = review_flagged = 0
    by_cat: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for r in labeled:
        res = analyze_text(r["text"])
        pred, gold = res["sentiment"], r["gold_label"].strip()
        y_true.append(gold)
        y_pred.append(pred)
        rating = int(r["rating"]) if r.get("rating") else None
        needs, reasons = compute_needs_review(
            text=res["textNormalized"], sentiment=pred, scores=res["scores"], rating=rating
        )
        review_flagged += needs
        if rating is not None and (rating <= 2 or rating >= 4):
            star_total += 1
            if (rating <= 2 and pred == "POSITIVE") or (rating >= 4 and pred == "NEGATIVE"):
                star_conflicts += 1
        if r.get("category"):
            by_cat[r["category"]].append((gold, pred))
        if gold != pred:
            errors.append(
                {
                    "sample_id": r.get("sample_id", ""),
                    "text": r["text"],
                    "gold": gold,
                    "pred": pred,
                    "rating": rating if rating is not None else "",
                    "scores": res["scores"],
                    "needsReview": needs,
                    "reviewReasons": "|".join(reasons),
                    "auto_hint": error_hint(r["text"], gold, pred),
                    "error_cause_manual": "",  # team fills: sarcasm/negation/short/slang/ambiguous_gold/...
                }
            )

    m4 = compute_metrics(y_true, y_pred, LABELS_4)
    m3 = compute_metrics([to_3(x) for x in y_true], [to_3(x) for x in y_pred], LABELS_3)

    parts = [
        f"# Ket qua danh gia: {args.csv_path.name}",
        "",
        fmt_metrics("4 lop", m4, LABELS_4),
        fmt_metrics("3 lop (MIXED gop vao NEUTRAL)", m3, LABELS_3),
        f"- Ty le review bi gan needsReview: {review_flagged}/{len(labeled)} ({review_flagged/len(labeled):.1%})",
    ]
    if star_total:
        parts.append(
            f"- Ty le mau thuan so sao (1-2 sao vs POSITIVE, 4-5 sao vs NEGATIVE): "
            f"{star_conflicts}/{star_total} ({star_conflicts/star_total:.1%}) - chi de tham khao, so sao khong phai nhan vang"
        )
    if args.by_category and by_cat:
        parts += ["", "### Theo nhom ca kho", "", "| Nhom | n | Accuracy |", "|---|---|---|"]
        for cat, pairs in sorted(by_cat.items()):
            ok = sum(t == p for t, p in pairs)
            parts.append(f"| {cat} | {len(pairs)} | {ok/len(pairs):.1%} |")
    kappa_msg = run_kappa(rows)
    if kappa_msg:
        parts += ["", "### Do dong thuan giua 2 nguoi gan nhan", kappa_msg]
    report = "\n".join(parts) + "\n"
    print(report)

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        stem = args.csv_path.stem
        (args.out / f"{stem}_report.md").write_text(report, encoding="utf-8")
        if errors:
            with (args.out / f"{stem}_errors.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(errors[0].keys()))
                w.writeheader()
                w.writerows(errors)
        print(f"Da luu bao cao va danh sach loi vao {args.out}/")


if __name__ == "__main__":
    main()
