"""Local zero-cost NLP analyzer (VADER sentiment + YAKE key phrases)."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
import yake

from common.text_utils import normalize_keyphrase, normalize_text, sentiment_input


@lru_cache(maxsize=1)
def _vader() -> SentimentIntensityAnalyzer:
    analyzer = SentimentIntensityAnalyzer()
    analyzer.lexicon.update(
        {
            "defective": -3.2,
            "malfunction": -2.6,
            "malfunctioning": -2.6,
            "cracked": -2.2,
            "cracking": -2.0,
            "flimsy": -2.0,
            "leak": -2.2,
            "leaks": -2.2,
            "leaked": -2.2,
            "leaking": -2.2,
            "noisy": -1.8,
            "overheats": -2.5,
            "drawback": -1.8,
            "unusable": -2.8,
            "sturdy": 1.8,
            "durable": 1.8,
            "reliable": 1.8,
            "affordable": 1.6,
        }
    )
    return analyzer


@lru_cache(maxsize=1)
def _yake_extractor() -> yake.KeywordExtractor:
    return yake.KeywordExtractor(
        lan="en",
        n=3,
        dedupLim=0.8,
        dedupFunc="seqm",
        windowsSize=1,
        top=20,
    )


_CONTRAST = re.compile(
    r"\b(?:but|however|although|yet|except|unfortunately|until|whereas)\b", re.I
)


def _review_scores(text: str) -> dict[str, float]:
    analyzer = _vader()
    clean, irony = sentiment_input(text)
    raw = analyzer.polarity_scores(clean)
    if irony and raw["pos"] > 0:
        # Sarcastic praise and an explicit failure point in the same direction.
        # Merely swapping pos and neg can still satisfy the MIXED rule.
        return {
            "pos": 0.0,
            "neg": raw["neg"] + raw["pos"],
            "neu": raw["neu"],
            "compound": -abs(raw["compound"]) or -max(raw["pos"], raw["neg"]),
        }
    # VADER downweights everything before "but". Retain strong opposing
    # opinions about different aspects, even in long reviews.
    clauses = _CONTRAST.split(clean, maxsplit=6)
    if len(clauses) > 1:
        parts = [analyzer.polarity_scores(part) for part in clauses if part.strip()]
        if parts:
            positive = max(parts, key=lambda part: part["compound"])
            negative = min(parts, key=lambda part: part["compound"])
            if positive["compound"] >= 0.3 and negative["compound"] <= -0.3:
                # Pool signed intensity rather than token proportions. Long
                # neutral descriptions should not erase an explicit contrast.
                pos, neg = positive["compound"], -negative["compound"]
                return {
                    "pos": pos / 2,
                    "neg": neg / 2,
                    "neu": 1 - (pos + neg) / 2,
                    "compound": (pos - neg) / 2,
                }
    return raw


def classify_vader_scores(
    vader_scores: dict[str, float],
) -> tuple[str, dict[str, float]]:
    """Map VADER pos/neu/neg/compound to 4 labels (POSITIVE, NEGATIVE, NEUTRAL, MIXED)."""
    pos = max(0.0, float(vader_scores.get("pos", 0.0)))
    neg = max(0.0, float(vader_scores.get("neg", 0.0)))
    neu = max(0.0, float(vader_scores.get("neu", 0.0)))
    compound = float(vader_scores.get("compound", 0.0))

    # Detect mixed sentiment when both positive and negative signals are substantial
    is_mixed = pos >= 0.14 and neg >= 0.14 and (min(pos, neg) / max(pos, neg)) >= 0.45

    if is_mixed:
        sentiment = "MIXED"
        mixed_score = min(1.0, round(2.0 * min(pos, neg) + 0.25, 4))
    elif compound >= 0.05:
        sentiment = "POSITIVE"
        mixed_score = round(min(pos, neg) * 0.5, 4)
    elif compound <= -0.05:
        sentiment = "NEGATIVE"
        mixed_score = round(min(pos, neg) * 0.5, 4)
    else:
        sentiment = "NEUTRAL"
        mixed_score = round(min(pos, neg) * 0.5, 4)

    # Boost dominant class confidence from compound strength while keeping 4-way distribution
    raw_scores = {
        "positive": pos
        + (max(0.0, compound) * 0.5 if sentiment == "POSITIVE" else 0.0),
        "negative": neg
        + (max(0.0, -compound) * 0.5 if sentiment == "NEGATIVE" else 0.0),
        "neutral": neu * (0.6 if sentiment != "NEUTRAL" else 1.0),
        "mixed": mixed_score,
    }
    total = sum(raw_scores.values()) or 1.0
    normalized = {k: round(v / total, 4) for k, v in raw_scores.items()}
    return sentiment, normalized


def extract_keyphrases(
    text: str, *, min_score: float = 0.20, max_items: int = 10
) -> list[dict[str, Any]]:
    """Extract normalized English key phrases with confidence scores in (0, 1]."""
    if not text:
        return []

    raw_phrases = _yake_extractor().extract_keywords(text)
    seen: dict[str, float] = {}
    for phrase, yake_score in raw_phrases:
        # YAKE assigns smaller scores to better phrases; convert to confidence in (0, 1]
        conf = round(1.0 / (1.0 + max(0.0, float(yake_score)) * 10.0), 4)
        if conf < min_score:
            continue
        norm = normalize_keyphrase(phrase)
        if not norm:
            continue
        if norm not in seen or conf > seen[norm]:
            seen[norm] = conf

    sorted_items = sorted(seen.items(), key=lambda kv: (-kv[1], kv[0]))[:max_items]
    return [{"text": k, "score": v} for k, v in sorted_items]


def analyze_text(text: str, *, kp_min_score: float = 0.20) -> dict[str, Any]:
    """Run local sentiment analysis and key phrase extraction on normalized text."""
    clean = normalize_text(text)
    vader_raw = _review_scores(clean)
    sentiment, scores = classify_vader_scores(vader_raw)
    key_phrases = extract_keyphrases(clean, min_score=kp_min_score, max_items=10)
    return {
        "textNormalized": clean,
        "sentiment": sentiment,
        "scores": scores,
        "keyPhrases": key_phrases,
    }
