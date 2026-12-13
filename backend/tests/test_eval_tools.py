"""Tests for eval/evaluate.py metrics and eval/label_helper.py finalize logic."""

from __future__ import annotations

import csv
import importlib.util
from pathlib import Path

EVAL = Path(__file__).resolve().parents[2] / "eval"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, EVAL / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_kappa_perfect_and_chance() -> None:
    ev = _load("evaluate")
    y = ["POSITIVE", "NEGATIVE", "NEUTRAL", "MIXED"] * 5
    assert ev.cohens_kappa(y, y, ev.LABELS_4) == 1.0
    a = ["POSITIVE", "NEGATIVE"] * 10
    b = ["POSITIVE", "POSITIVE", "NEGATIVE", "NEGATIVE"] * 5
    assert abs(ev.cohens_kappa(a, b, ev.LABELS_4)) < 1e-9


def test_metrics_and_three_class_merge() -> None:
    ev = _load("evaluate")
    t = ["POSITIVE", "NEGATIVE", "MIXED", "NEUTRAL"]
    p = ["POSITIVE", "NEGATIVE", "NEUTRAL", "NEUTRAL"]
    m4 = ev.compute_metrics(t, p, ev.LABELS_4)
    assert m4["accuracy"] == 0.75 and m4["confusion_matrix"]["MIXED"]["NEUTRAL"] == 1
    m3 = ev.compute_metrics([ev.to_3(x) for x in t], [ev.to_3(x) for x in p], ev.LABELS_3)
    assert m3["accuracy"] == 1.0


def test_label_helper_finalize(tmp_path: Path) -> None:
    lh = _load("label_helper")
    f = tmp_path / "s.csv"
    fields = ["sample_id", "text", "annotator1_label", "annotator2_label", "gold_label"]
    rows = [
        ["S1", "x", "POSITIVE", "POSITIVE", ""],
        ["S2", "y", "POSITIVE", "NEGATIVE", ""],
        ["S3", "z", "NEUTRAL", "", ""],
    ]
    with f.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(fields)
        w.writerows(rows)
    lh.finalize(f)
    out = list(csv.DictReader(f.open(encoding="utf-8")))
    assert out[0]["gold_label"] == "POSITIVE"
    assert out[1]["gold_label"] == "" and out[2]["gold_label"] == ""
