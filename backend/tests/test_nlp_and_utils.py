"""Unit tests for text normalization, validation, VADER+YAKE analyzer, and CSV parser."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from common.analyzer import analyze_text
from common.text_utils import (
    compute_needs_review,
    normalize_keyphrase,
    normalize_text,
    validate_review_input,
)


def _load_lambda(name: str):
    app_path = Path(__file__).resolve().parent.parent / "functions" / name / "app.py"
    spec = importlib.util.spec_from_file_location(f"{name}_app", app_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_normalize_and_validate_text() -> None:
    raw = "  <b>Great</b>   product! 😊  "
    assert normalize_text(raw) == "Great product! 😊"

    ok, err = validate_review_input(raw, "en", max_chars=1000)
    assert err is None
    assert ok == "Great product! 😊"

    _, err_lang = validate_review_input("Xin chao", "vi", max_chars=1000)
    assert err_lang == "UNSUPPORTED_LANGUAGE"

    _, err_empty = validate_review_input("   <br/>  ", "en", max_chars=1000)
    assert err_empty == "EMPTY_TEXT"

    _, err_long = validate_review_input("a" * 1001, "en", max_chars=1000)
    assert err_long == "TEXT_TOO_LONG"


def test_analyzer_four_classes_and_keyphrases() -> None:
    pos = analyze_text("Amazing appliance! Works fast, quiet motor, and super easy to clean.")
    assert pos["sentiment"] == "POSITIVE"
    assert len(pos["keyPhrases"]) >= 1

    neg = analyze_text("Terrible quality, motor broke after two days and customer service was awful.")
    assert neg["sentiment"] == "NEGATIVE"

    neu = analyze_text("Arrived in a cardboard box on Tuesday.")
    assert neu["sentiment"] == "NEUTRAL"

    mixed = analyze_text("Great performance and super quiet, however the plastic lid broke and leaked terribly.")
    assert mixed["sentiment"] == "MIXED"


def test_keyphrase_normalization_and_needs_review() -> None:
    assert normalize_keyphrase("The Product!") is None
    assert normalize_keyphrase("The Stainless Steel Blade.") == "stainless steel blade"

    flagged, reasons = compute_needs_review(
        text="Great!",
        sentiment="POSITIVE",
        scores={"positive": 0.45, "negative": 0.05, "neutral": 0.45, "mixed": 0.05},
        confidence_threshold=0.55,
        min_chars=12,
        rating=1,
    )
    assert flagged is True
    assert set(reasons) == {"LOW_CONFIDENCE", "VERY_SHORT_TEXT", "RATING_CONFLICT"}


def test_csv_parser_handles_quotes_bom_ansi_and_limits() -> None:
    csv_parser = _load_lambda("csv_parser")

    # Valid UTF-8 with BOM, quoted comma, blank line, and 1 invalid row
    csv_content = (
        "\ufefftext,rating,productId,created_at\n"
        '"Works great, easy to install!",5,B001,2026-12-01\n'
        "\n"
        "Too bad,1,B002,2026-12-01\n"
        ",3,B003,2026-12-01\n"
    ).encode("utf-8")

    items, total, invalid, samples, fatal = csv_parser.parse_csv_bytes(
        raw_bytes=csv_content,
        import_id="imp-1",
        max_rows=100,
        max_chars=1000,
        default_language="en",
    )
    assert fatal is None
    assert total == 3
    assert len(items) == 2
    assert invalid == 1
    assert samples[0]["error"] == "EMPTY_TEXT"
    assert items[0]["PK"] == "REV#imp-1_000001"
    assert items[0]["rating"] == 5

    # Reject non-UTF8 (ANSI/Windows-1252 smart quote)
    bad_bytes = b"text\nIt\x92s broken\n"
    _, _, _, _, fatal_enc = csv_parser.parse_csv_bytes(
        raw_bytes=bad_bytes,
        import_id="imp-2",
        max_rows=100,
        max_chars=1000,
        default_language="en",
    )
    assert fatal_enc == "INVALID_UTF8_ENCODING"


def test_csv_parser_rejects_duplicate_column_names() -> None:
    csv_parser = _load_lambda("csv_parser")
    for header in ("text,text,rating", "text, Text ,rating", "text,rating,rating"):
        raw = f"{header}\nGreat product,Terrible product,1\n".encode("utf-8")
        items, total, _, _, fatal = csv_parser.parse_csv_bytes(
            raw_bytes=raw,
            import_id="dup",
            max_rows=100,
            max_chars=1000,
            default_language="en",
        )
        assert fatal == "DUPLICATE_COLUMN_NAMES", header
        assert items == [] and total == 0
