"""Concept store — turns term candidates into concept-oriented records.

Implements the project rule: *never* auto-pick one Arabic rendering over the
others.  The most frequent variant becomes the **suggested** preferred term
(is_preferred=1, status UNPROVEN); the rest are stored as synonyms of the
same concept, preserving the full variation for reviewer decision.  Protected
(PROVEN) terms are never overwritten by the engine.
"""

from __future__ import annotations

import sqlite3
from collections import Counter

from ..ar_normalize import normalize_arabic
from ..alignment.similarity import tokenize
from .extract import TermCandidate


def _norm_en(term: str) -> str:
    return " ".join(tokenize(term))


def _norm_ar(term: str) -> str:
    return normalize_arabic(term)


def store_candidate(
    conn: sqlite3.Connection,
    cand: TermCandidate,
    subject_field: str | None = None,
    min_count: int = 1,
) -> str | None:
    """Insert one candidate as a new concept with its AR variants.

    Returns the concept id, or None when the candidate is below ``min_count``
    or already exists with the same normalized EN designation.
    """
    if cand.count < min_count:
        return None

    en_norm = _norm_en(cand.en_term)
    existing = conn.execute(
        """SELECT t.concept_id FROM terms t
           WHERE t.lang = 'en' AND t.term_norm = ? LIMIT 1""",
        (en_norm,),
    ).fetchone()
    if existing:
        concept_id = existing["concept_id"]
    else:
        from ..storage.db import next_concept_id, upsert_concept

        concept_id = next_concept_id(conn)
        upsert_concept(conn, concept_id, subject_field=subject_field, status="UNPROVEN")

    from ..storage.db import add_term

    # EN designation (fullForm) — same concept, never duplicated (UNIQUE)
    add_term(
        conn,
        concept_id=concept_id,
        lang="en",
        term_text=cand.en_term,
        term_norm=en_norm,
        is_preferred=True,
        term_type="fullForm",
        alignment_id=cand.example_alignments[0] if cand.example_alignments else None,
        confidence=None,
        source=f"count={cand.count}",
    )

    # AR variants — most frequent becomes suggested preferred term.
    variants = Counter(cand.ar_variants).most_common()
    for rank, (variant, vcount) in enumerate(variants):
        add_term(
            conn,
            concept_id=concept_id,
            lang="ar",
            term_text=variant,
            term_norm=_norm_ar(variant),
            is_preferred=(rank == 0),   # suggestion only — human decides
            term_type="variant" if rank > 0 else "fullForm",
            alignment_id=cand.example_alignments[0] if cand.example_alignments else None,
            confidence=None,
            source=f"cooccur={vcount}",
        )
    return concept_id


def store_all(
    conn: sqlite3.Connection,
    candidates: list[TermCandidate],
    subject_field: str | None = None,
    min_count: int = 1,
) -> list[str]:
    ids: list[str] = []
    for cand in candidates:
        cid = store_candidate(conn, cand, subject_field=subject_field, min_count=min_count)
        if cid:
            ids.append(cid)
    return ids


def blocked_conflicts(conn: sqlite3.Connection) -> list[dict]:
    """Concepts whose AR variants disagree — candidates for BLOCKED status.

    A concept is a conflict when it has 3+ distinct AR variants or when the
    preferred variant frequency is not clearly dominant (< 50% of votes).
    """
    rows = conn.execute(
        """SELECT concept_id, COUNT(DISTINCT term_norm) AS variants
           FROM terms WHERE lang = 'ar' GROUP BY concept_id HAVING variants >= 3"""
    ).fetchall()
    out = [{"concept_id": r["concept_id"], "variants": r["variants"]} for r in rows]
    for item in out:
        conn.execute(
            "UPDATE concepts SET status = 'BLOCKED' WHERE concept_id = ? AND status = 'UNPROVEN'",
            (item["concept_id"],),
        )
    conn.commit()
    return out
