"""Multi-word term (MWT) candidate extraction from aligned sentence pairs.

Orthopaedic terms are compounds ("medial femoral circumflex artery",
"comminuted intra-articular distal radius fracture"), not single words.
This module scans the *source* sentences of every alignment for repeated
n-grams, ranks them, then harvests the Arabic variants that co-occur in the
aligned target sentences — every candidate is born UNPROVEN and needs human
(or gold-standard) validation before it can influence translation.

This is deliberately heuristic and dependency-free; spaCy / CAMeL Tools can
be layered later without changing the storage interface.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from ..ar_normalize import is_arabic, normalize_arabic
from ..alignment.similarity import content_tokens, tokenize

EN_STOP_EDGES = {
    "the", "a", "an", "of", "in", "on", "at", "to", "for", "with", "by",
    "from", "and", "or", "is", "are", "was", "were", "be", "may", "can",
    "this", "that", "its", "their", "when", "while", "into", "than", "then",
    "not", "no", "other", "such", "each", "most", "more", "less", "between",
    "after", "before", "during", "within", "without", "which", "these", "those",
}
AR_STOP_EDGES = {
    "في", "من", "على", "إلى", "عن", "مع", "أو", "او", "و", "هذا", "هذه",
    "التي", "الذي", "قد", "لا", "ما", "هو", "هي", "بين", "عند", "كل", "بعد",
    "قبل", "حيث", "لكن", "أن", "ان", "إن", "ا", "ه",
}

MEDICAL_HINTS = (
    "fracture", "necrosis", "artery", "arterial", "vein", "nerve", "joint",
    "bone", "muscle", "ligament", "tendon", "cartilage", "femoral", "femur",
    "tibial", "tibia", "acetabular", "pelvic", "spinal", "clavicle",
    "arthroplasty", "osteosynthesis", "fixation", "dislocation", "syndrome",
    "classification", "osteo", "chondr", "arthr", "myo", "ost",
)


@dataclass
class TermCandidate:
    """One bilingual term candidate (status UNPROVEN until reviewed)."""

    en_term: str
    en_norm: str
    count: int
    ar_variants: Counter = field(default_factory=Counter)
    example_alignments: list[int] = field(default_factory=list)

    @property
    def preferred_ar(self) -> str | None:
        return self.ar_variants.most_common(1)[0][0] if self.ar_variants else None

    def to_dict(self) -> dict:
        return {
            "en_term": self.en_term,
            "en_norm": self.en_norm,
            "count": self.count,
            "ar_variants": dict(self.ar_variants.most_common()),
            "example_alignments": self.example_alignments[:10],
            "preferred_ar": self.preferred_ar,
        }


def _en_ngrams(tokens: list[str], lo: int = 1, hi: int = 4):
    for size in range(lo, hi + 1):
        for i in range(len(tokens) - size + 1):
            yield tokens[i : i + size]


def _is_valid_en_edge(tok: str) -> bool:
    return tok not in EN_STOP_EDGES and len(tok) > 1


def extract_en_candidates(src_texts: list[str], min_count: int = 1) -> Counter:
    """Count normalized EN n-grams that do not start/end with a stopword."""
    counter: Counter = Counter()
    for text in src_texts:
        toks = tokenize(text)
        for gram in _en_ngrams(toks):
            if not _is_valid_en_edge(gram[0]) or not _is_valid_en_edge(gram[-1]):
                continue
            counter[" ".join(gram)] += 1
    return counter


def _score(candidate: str, count: int) -> float:
    words = candidate.split()
    score = float(count)
    score *= 1.0 + 0.15 * (len(words) - 1)          # prefer compounds
    lowered = candidate.lower()
    if any(h in lowered for h in MEDICAL_HINTS):
        score *= 1.6                                 # domain relevance bonus
    return score


def extract_terms(
    aligned_pairs: list[dict],
    min_count: int = 1,
    top_k: int | None = None,
) -> list[TermCandidate]:
    """Extract bilingual term candidates from alignment records.

    ``aligned_pairs`` — output of :func:`ortho_kts.storage.db.fetch_aligned_pairs`.
    Only non-unaligned pairs contribute; AR variants are taken from the whole
    aligned target span so 1:N merges still feed the terminology store.
    """
    counts = Counter()
    occurrences: dict[str, list[int]] = defaultdict(list)
    src_lookup: dict[int, dict] = {}

    for pair in aligned_pairs:
        aid = pair["alignment_id"]
        if pair["align_type"].startswith("UNALIGNED"):
            continue
        src_join = " ".join(s["text"] for s in pair["src"])
        src_lookup[aid] = src_join
        for gram, c in extract_en_candidates([src_join]).items():
            if c >= 1:
                counts[gram] += c
                occurrences[gram].append(aid)

    ar_counter_per_term: dict[str, Counter] = defaultdict(Counter)
    for pair in aligned_pairs:
        if pair["align_type"].startswith("UNALIGNED"):
            continue
        aid = pair["alignment_id"]
        src_join = src_lookup.get(aid, "")
        tgt_join = " ".join(t["text"] for t in pair["tgt"])
        for gram in counts:
            if _contains_phrase(src_join, gram):
                ar_counter_per_term[gram].update(_ar_variants(tgt_join))

    candidates: list[TermCandidate] = []
    for gram, count in counts.items():
        if count < min_count:
            continue
        cand = TermCandidate(
            en_term=gram,
            en_norm=gram.lower(),
            count=count,
            ar_variants=ar_counter_per_term.get(gram, Counter()),
            example_alignments=occurrences.get(gram, [])[:10],
        )
        candidates.append(cand)

    candidates.sort(key=lambda c: _score(c.en_term, c.count), reverse=True)
    if top_k:
        candidates = candidates[:top_k]
    return candidates


def _contains_phrase(text: str, phrase: str) -> bool:
    return f" {phrase.lower()} " in f" {text.lower()} "


def _ar_variants(text: str, lo: int = 2, hi: int = 4) -> Counter:
    """Candidate AR multi-word renderings co-occurring with an EN term."""
    variants: Counter = Counter()
    toks = tokenize(text)  # Arabic path applies normalization inside
    for size in range(lo, hi + 1):
        for i in range(len(toks) - size + 1):
            span = toks[i : i + size]
            if span[0] in AR_STOP_EDGES or span[-1] in AR_STOP_EDGES:
                continue
            variants[" ".join(span)] += 1
    return variants
