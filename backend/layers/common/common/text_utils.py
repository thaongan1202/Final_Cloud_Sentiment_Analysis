"""Text normalization, validation, keyphrase cleaning, and needsReview rules."""

from __future__ import annotations

import re
from datetime import date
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


def valid_product(product_id, product_name):
    return all(
        value is None or (isinstance(value, str) and len(value) <= 512)
        for value in (product_id, product_name)
    )


def valid_date(value: str) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except (ValueError, TypeError):
        return False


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
    if not isinstance(text, str) or (
        language is not None and not isinstance(language, str)
    ):
        return None, "INVALID_INPUT"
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


# Product reviews use failure verbs that the general lexicon often treats as
# neutral. Apply these rules to sentiment only, never to stored text or YAKE.
_DEFECT = re.compile(
    r"\b(?:stop(?:s|ped)? (?:working|running|charging)|"
    r"(?:(?:does|did|do|will|would|can|could) not|doesn't|didn't|don't|won't|can't|wouldn't|never) "
    r"(?:work|fit|start|charge|turn on|last|function)|"
    r"dead on arrival|fell apart|falls? (?:apart|off)|broke down|"
    r"waste of (?:time|money)|not (?:as )?(?:advertised|described|accurate)|"
    r"too (?:small|large|short|tight|loose|noisy|loud|expensive))\b",
    re.I,
)
_IRONY = re.compile(r"^yeah[ ,]+right\b|(?:/s|🙄)\s*[.!?]*$", re.I)
_EXCLAMATION = re.compile(
    r"^(?:oh|wow)[ ,!]+(?:great|brilliant|perfect|fantastic|wonderful)\b", re.I
)
_FAILURE = re.compile(
    r"\b(?:defective|died|dead|broken|broke|failed|ruined|cracked|leak(?:ed|s|ing)?)\b",
    re.I,
)


def sentiment_input(text: str) -> tuple[str, bool]:
    """Mark explicit irony or an exclamation followed by a non-negated fault."""
    clean = _DEFECT.sub("defective", text.replace("’", "'"))
    if _IRONY.search(clean):
        return clean, True
    if _EXCLAMATION.search(clean):
        for fault in _FAILURE.finditer(clean):
            context = clean[: fault.start()].lower().split()[-3:]
            if not any(
                w in {"no", "not", "never", "without"} or w.endswith("n't")
                for w in context
            ):
                return clean, True
    return clean, False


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
    if sentiment_input(text)[1]:
        reasons.append("SUSPECTED_IRONY")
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
