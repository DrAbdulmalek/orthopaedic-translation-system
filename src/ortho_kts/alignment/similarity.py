"""Lexical similarity measures for EN–AR sentence pairs.

Used as the always-available fallback when no embedding model is installed,
and as a component of the composite confidence score even when semantic
embeddings are active.  All measures return values in [0, 1].
"""

from __future__ import annotations

import math
import re

from ..ar_normalize import is_arabic, normalize_arabic

_TOKEN_RE = re.compile(r"[\w\u0600-\u06FF]+(?:[-'][\w\u0600-\u06FF]+)*", re.UNICODE)
_NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")

_EN_STOPWORDS = {
    "the", "a", "an", "of", "in", "on", "at", "to", "for", "with", "by",
    "from", "as", "is", "are", "was", "were", "be", "been", "may", "can",
    "and", "or", "but", "not", "its", "this", "that", "these", "those",
    "it", "their", "when", "while", "into", "than", "then", "such", "other",
}
_AR_STOPWORDS = {
    "في", "من", "على", "إلى", "عن", "مع", "أو", "او", "و", "هذا", "هذه",
    "ذلك", "التي", "الذي", "قد", "لا", "ما", "هو", "هي", "بين", "عند",
    "كل", "بعد", "قبل", "حيث", "لكن", "أن", "ان", "إن",
}


def tokenize(text: str) -> list[str]:
    """Lowercased / normalized tokens, stopwords kept (drop later if needed)."""
    if is_arabic(text or ""):
        text = normalize_arabic(text or "")
        return [t for t in _TOKEN_RE.findall(text)]
    return [t.lower() for t in _TOKEN_RE.findall(text or "")]


def content_tokens(text: str) -> list[str]:
    """Tokens with stopwords removed (per-language list)."""
    toks = tokenize(text)
    if is_arabic(text or ""):
        return [t for t in toks if t not in _AR_STOPWORDS and len(t) > 1]
    return [t for t in toks if t not in _EN_STOPWORDS and len(t) > 1]


def token_overlap(a: str, b: str) -> float:
    """Weighted Jaccard overlap of content tokens."""
    ta, tb = content_tokens(a), content_tokens(b)
    if not ta or not tb:
        return 0.0
    sa, sb = set(ta), set(tb)
    inter = len(sa & sb)
    union = len(sa | sb)
    return inter / union if union else 0.0


def char_ngrams(text: str, n: int = 3) -> set[str]:
    s = " ".join(content_tokens(text))
    if len(s) < n:
        return {s} if s else set()
    return {s[i : i + n] for i in range(len(s) - n + 1)}


def char_ngram_similarity(a: str, b: str, n: int = 3) -> float:
    ga, gb = char_ngrams(a, n), char_ngrams(b, n)
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / len(ga | gb)


def numbers(text: str) -> set[str]:
    """Digit sequences with decimal separators unified to '.', roman-free."""
    return {m.group().replace(",", ".") for m in _NUM_RE.finditer(text or "")}


def number_match(a: str, b: str) -> float:
    """1.0 when all numbers shared, partial credit for overlap, 0.5 neutral
    when neither side has numbers (no penalty for pure-prose sentences)."""
    na, nb = numbers(a), numbers(b)
    if not na and not nb:
        return 0.5
    if not na or not nb:
        return 0.0
    inter = len(na & nb)
    union = len(na | nb)
    return inter / union


def length_ratio_penalty(a: str, b: str, sigma: float = 0.45) -> float:
    """Gaussian prior on log length ratio — penalizes grossly unequal pairs
    while staying mild inside the typical EN→AR ratio band (≈0.7–1.3)."""
    la, lb = len((a or "").strip()), len((b or "").strip())
    if la == 0 or lb == 0:
        return 0.0
    ratio = lb / la
    if not (0.1 < ratio < 10.0):
        return 0.05
    log_r = math.log(ratio)
    return math.exp(-0.5 * (log_r / sigma) ** 2)


def lexical_similarity(a: str, b: str) -> float:
    """Composite lexical similarity used by the fallback aligner.

    Cross-lingual pairs (one side Arabic, one side Latin) are scored through
    the bilingual seed lexicon (see ``lexicon.py`` — plug your own glossary
    with ``set_default_lexicon``); mono-lingual pairs use token overlap.

    Cross-lingual: 0.72 × lexicon overlap + 0.28 × number match.
    Mono-lingual: 0.55 × token overlap + 0.30 × char-trigram + 0.15 × number.
    Both multiplied by the length-ratio prior.
    """
    if not (a or "").strip() or not (b or "").strip():
        return 0.0
    if is_arabic(a) != is_arabic(b):
        from .lexicon import get_default_lexicon

        en, ar = (b, a) if is_arabic(a) else (a, b)
        base = 0.72 * get_default_lexicon().overlap(en, ar) + 0.28 * number_match(a, b)
        return base * length_ratio_penalty(a, b)
    base = 0.55 * token_overlap(a, b) + 0.30 * char_ngram_similarity(a, b) + 0.15 * number_match(a, b)
    return base * length_ratio_penalty(a, b)
