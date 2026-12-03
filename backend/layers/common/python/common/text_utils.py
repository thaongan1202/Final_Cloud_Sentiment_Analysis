"""Text normalization, validation, keyphrase cleaning, and needsReview rules."""

from __future__ import annotations

import re
import unicodedata

HTML_TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")
PUNCT_EDGE_RE = re.compile(r"^[\W_]+|[\W_]+$")
LEADING_ARTICLE_RE = re.compile(r"^(?:the|a|an)\s+", re.IGNORECASE)

# Generic nouns/phrases excluded from top key phrases (Section 7.7)
GENERIC_STOP_PHRASES = frozenset(
    {
        "product",
        "item",
        "thing",
        "things",
        "stuff",
        "order",
        "purchase",
        "amazon",
        "review",
        "good",
        "great",
        "bad",
        "nice",
        "one",
    }
)


def normalize_text(raw: str) -> str:
    """Normalize text: Unicode NFC, strip HTML tags, collapse whitespace, keep emojis."""
    text = unicodedata.normalize("NFC", raw or "")
    text = HTML_TAG_RE.sub(" ", text)
    text = WHITESPACE_RE.sub(" ", text).strip()
    return text


def validate_review_input(
    text: str, language: str | None, max_chars: int, default_language: str = "en"
) -> tuple[str | None, str | None]:
    """Return (normalized_text, error_code) where error_code is None if valid."""
    lang = (language or default_language).strip().lower()
    if lang != default_language:
        return None, "UNSUPPORTED_LANGUAGE"

    norm = normalize_text(text)
    if not norm:
        return None, "EMPTY_TEXT"
    if len(norm) > max_chars:
        return None, "TEXT_TOO_LONG"
    return norm, None


def non_latin_letter_ratio(text: str) -> float:
    """Cheap heuristic to flag suspected non-English input without paid APIs."""
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0
    non_ascii_letters = sum(1 for ch in letters if ord(ch) > 127)
    return non_ascii_letters / len(letters)


def normalize_keyphrase(phrase: str) -> str | None:
    """Normalize extracted English phrase per Section 7.7."""
    cleaned = WHITESPACE_RE.sub(" ", (phrase or "").strip().lower())
    cleaned = LEADING_ARTICLE_RE.sub("", cleaned).strip()
    cleaned = PUNCT_EDGE_RE.sub("", cleaned).strip()
    if len(cleaned) < 3 or len(cleaned) > 60:
        return None
    if cleaned in GENERIC_STOP_PHRASES:
        return None
    return cleaned


def compute_needs_review(
    *,
    text: str,
    sentiment: str,
    scores: dict[str, float],
    confidence_threshold: float = 0.55,
    min_chars: int = 12,
    non_latin_threshold: float = 0.25,
    rating: int | None = None,
) -> tuple[bool, list[str]]:
    """Apply Section 8.3 needsReview rules and collect reasons."""
    reasons: list[str] = []
    if sentiment == "MIXED":
        reasons.append("MIXED_SENTIMENT")

    max_score = max(scores.values()) if scores else 0.0
    if max_score < confidence_threshold:
        reasons.append("LOW_CONFIDENCE")

    if len(text) < min_chars:
        reasons.append("VERY_SHORT_TEXT")

    if non_latin_letter_ratio(text) > non_latin_threshold:
        reasons.append("SUSPECTED_NON_ENGLISH")

    if rating is not None:
        if rating <= 2 and sentiment == "POSITIVE":
            reasons.append("RATING_CONFLICT")
        elif rating >= 4 and sentiment == "NEGATIVE":
            reasons.append("RATING_CONFLICT")

    return bool(reasons), reasons
