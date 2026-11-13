"""Sentence segmentation inspired by SRX, tuned for medical text.

Medical books break naive ``.``-splitting: abbreviations (fig., e.g., vs.,
Dr.), decimals (4.5 mm), enumerations, and mixed EN/AR fragments.  This
module protects known abbreviations and numeric patterns, then splits on
sentence-final punctuation followed by a plausible sentence start.
"""

from __future__ import annotations

import re

# Abbreviations whose final dot must NOT end a sentence.
EN_ABBREVIATIONS = {
    "fig", "figs", "e.g", "i.e", "vs", "cf", "approx", "no", "nos", "vol",
    "pp", "p", "ch", "chapt", "ed", "eds", "et al", "al", "dr", "prof",
    "mr", "ms", "jr", "sr", "st", "inc", "ltd", "dept", "univ", "approx",
    "tab", "tbl", "resp", "post-op", "pre-op", "intra-op",
}
# Arabic uses fewer dot abbreviations, but "د." (doctor) and "الط." appear.
AR_ABBREVIATIONS = {"د", "أ.د", "الط", "ص"}

_PLACE = "\x00"

_EN_ABBREV_RE = re.compile(
    r"\b(" + "|".join(re.escape(a) for a in sorted(EN_ABBREVIATIONS, key=len, reverse=True)) + r")\.",
    re.IGNORECASE,
)
_AR_ABBREV_RE = re.compile(
    r"\b(" + "|".join(re.escape(a) for a in sorted(AR_ABBREVIATIONS, key=len, reverse=True)) + r")\."
)
# Decimal numbers: 4.5 — protect the dot inside.
_DECIMAL_RE = re.compile(r"(?<=\d)\.(?=\d)")

# Sentence end + whitespace + plausible start (capital letter, digit,
# opening quote/bracket, or any Arabic letter).
_SENT_BOUNDARY_RE = re.compile(
    r"(?<=[.!?؟…])\s+(?=(?:[A-Z0-9(\"'\u0600-\u06FF]))"
)


def _protect(text: str) -> str:
    text = _EN_ABBREV_RE.sub(r"\1" + _PLACE, text)
    text = _AR_ABBREV_RE.sub(r"\1" + _PLACE, text)
    text = _DECIMAL_RE.sub(_PLACE, text)
    return text


def _restore(text: str) -> str:
    return text.replace(_PLACE, ".")


def split_sentences(text: str, lang: str = "en") -> list[str]:
    """Split a paragraph into sentences.

    ``lang`` is ``"en"`` or ``"ar"`` (kept for future per-language rules;
    the abbreviation sets of both are always applied because medical
    Arabic text freely embeds Latin abbreviations).
    """
    if not text or not text.strip():
        return []
    protected = _protect(text.strip())
    parts = _SENT_BOUNDARY_RE.split(protected)
    return [_restore(p).strip() for p in parts if p and p.strip()]


def split_paragraphs(text: str) -> list[str]:
    """Split raw text into paragraphs on blank lines / single newlines."""
    paras: list[str] = []
    for chunk in re.split(r"\n\s*\n", text):
        for line in chunk.splitlines():
            line = line.strip()
            if line:
                paras.append(line)
    return paras


def segment_text(text: str, lang: str, para_prefix: str = "P") -> list[dict]:
    """Segment raw text into sentence records.

    Returns a list of dicts::

        {"para_index": 0, "sent_index": 0, "text": ..., "id_suffix": "P0001_S0001"}
    """
    records: list[dict] = []
    for pi, para in enumerate(split_paragraphs(text), start=1):
        for si, sent in enumerate(split_sentences(para, lang), start=1):
            records.append(
                {
                    "para_index": pi,
                    "sent_index": si,
                    "text": sent,
                    "id_suffix": f"{para_prefix}{pi:04d}_S{si:04d}",
                }
            )
    return records
