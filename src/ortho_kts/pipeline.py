"""End-to-end pilot pipeline: segment → align → store → terms → export → report.

One call produces the full first deliverable of the pilot plan from two plain
text files (one sentence-flow text per language), mirroring the execution
plan agreed for the project: a small, measurable experiment before scaling.
"""

from __future__ import annotations

from pathlib import Path

from . import __version__
from .alignment import align, flag_issues, make_similarity_fn
from .alignment.embedder import build_embedder
from .ar_normalize import is_arabic, normalize_arabic
from .alignment.similarity import tokenize
from .segmentation import segment_text
from .storage import (
    add_alignment,
    add_book,
    add_document,
    add_flag,
    add_segment,
    connect,
)
from .terminology import extract_terms, store_all
from .export import export_pairs_csv, export_tbx, export_tmx
from .qa import export_report


def _read(path: str | Path) -> str:
    return Path(path).read_text(encoding="utf-8")


def align_files(
    src_path: str | Path,
    tgt_path: str | Path,
    db_path: str | Path,
    book_code: str = "SAMPLE",
    use_semantic: bool = False,
    lexicon_csv: str | Path | None = None,
    low_confidence: float = 0.45,
) -> dict:
    """Segment + align two text files into an existing (created-on-demand) DB.

    Optionally plugs a user glossary CSV (en, ar columns) as the cross-lingual
    lexicon — the integration point for your real TMX-derived wordlists.
    """
    if lexicon_csv:
        from .alignment.lexicon import BilingualLexicon, set_default_lexicon

        set_default_lexicon(BilingualLexicon.from_csv(lexicon_csv))

    src_text, tgt_text = _read(src_path), _read(tgt_path)
    embedder = build_embedder() if use_semantic else None
    sim_fn = make_similarity_fn(embedder)

    conn = connect(db_path)
    book_id = add_book(conn, book_code)
    doc_src = add_document(conn, book_id, "source", "en", str(src_path))
    doc_tgt = add_document(conn, book_id, "target", "ar", str(tgt_path))

    src_records = segment_text(src_text, "en")
    tgt_records = segment_text(tgt_text, "ar")
    src_ids = _store_segments(conn, src_records, doc_src, book_code, "en")
    tgt_ids = _store_segments(conn, tgt_records, doc_tgt, book_code, "ar")

    result = align(
        [r["text"] for r in src_records],
        [r["text"] for r in tgt_records],
        sim_fn,
    )
    flags = flag_issues(result, low_confidence=low_confidence)
    flags_by_index: dict[int, list[dict]] = {}
    for f in flags:
        flags_by_index.setdefault(f["alignment_index"], []).append(f)

    for idx, a in enumerate(result.alignments, start=1):
        alignment_id = add_alignment(
            conn,
            [src_ids[i] for i in a.src_indexes],
            [tgt_ids[i] for i in a.tgt_indexes],
            a.align_type,
            a.confidence,
            book_id=book_id,
            breakdown=a.breakdown,
        )
        for f in flags_by_index.get(idx, []):
            add_flag(conn, alignment_id, f["flag_type"], f["detail"])

    summary = {
        "db": str(db_path),
        "src_sentences": len(src_records),
        "tgt_sentences": len(tgt_records),
        "alignments": len(result.alignments),
        "type_counts": result.type_counts,
        "flags": len(flags),
        "semantic_model": embedder.model_name if embedder else "lexical-only (fallback)",
    }
    conn.close()
    return summary


def _store_segments(conn, records: list[dict], doc_id: int, book_code: str, lang: str) -> list[str]:
    ids: list[str] = []
    for r in records:
        # language-qualified ids keep source/target unique in one namespace:
        # SAMPLE_EN_P0001_S0001 vs SAMPLE_AR_P0001_S0001
        sid = f"{book_code}_{lang.upper()}_{r['id_suffix']}"
        add_segment(
            conn, doc_id, sid, r["text"],
            normalize_arabic(r["text"]) if lang == "ar" else " ".join(tokenize(r["text"])),
            lang, para_index=r["para_index"], sent_index=r["sent_index"],
        )
        ids.append(sid)
    return ids


def run_pilot(
    src_path: str | Path,
    tgt_path: str | Path,
    out_dir: str | Path,
    book_code: str = "SAMPLE",
    use_semantic: bool = False,
    low_confidence: float = 0.45,
) -> dict:
    """Run the full pipeline; returns a summary dict (also printed by CLI)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    db_path = out / "pilot.sqlite3"
    if db_path.exists():  # pilot is a fresh demo run, not an incremental load
        db_path.unlink()

    src_text, tgt_text = _read(src_path), _read(tgt_path)

    embedder = build_embedder() if use_semantic else None
    sim_fn = make_similarity_fn(embedder)

    conn = connect(db_path)
    book_id = add_book(conn, book_code, title_en="Pilot source", title_ar="النسخة التجريبية")
    doc_src = add_document(conn, book_id, "source", "en", str(src_path))
    doc_tgt = add_document(conn, book_id, "target", "ar", str(tgt_path))

    src_records = segment_text(src_text, "en")
    tgt_records = segment_text(tgt_text, "ar")
    src_ids = _store_segments(conn, src_records, doc_src, book_code, "en")
    tgt_ids = _store_segments(conn, tgt_records, doc_tgt, book_code, "ar")

    result = align(
        [r["text"] for r in src_records],
        [r["text"] for r in tgt_records],
        sim_fn,
    )
    flags = flag_issues(result, low_confidence=low_confidence)

    flags_by_index: dict[int, list[dict]] = {}
    for f in flags:
        flags_by_index.setdefault(f["alignment_index"], []).append(f)

    for idx, a in enumerate(result.alignments, start=1):
        alignment_id = add_alignment(
            conn,
            [src_ids[i] for i in a.src_indexes],
            [tgt_ids[i] for i in a.tgt_indexes],
            a.align_type,
            a.confidence,
            book_id=book_id,
            breakdown=a.breakdown,
        )
        for f in flags_by_index.get(idx, []):
            add_flag(conn, alignment_id, f["flag_type"], f["detail"])

    pairs_for_terms = _quick_pairs(conn)
    candidates = extract_terms(pairs_for_terms, min_count=1, top_k=25)
    concept_ids = store_all(conn, candidates, subject_field="Orthopaedics — Pilot")

    tmx_path = export_tmx(conn, out / "pilot.tmx", min_confidence=0.30)
    csv_path = export_pairs_csv(conn, out / "pilot_alignments.csv")
    terms_csv = _export_terms(conn, out / "pilot_terms.csv")
    tbx_path = export_tbx(conn, out / "pilot_terms.tbx")
    report_path = export_report(conn, out / "pilot_report.html")

    summary = {
        "db": str(db_path),
        "src_sentences": len(src_records),
        "tgt_sentences": len(tgt_records),
        "alignments": len(result.alignments),
        "type_counts": result.type_counts,
        "skipped_src": result.skipped_src,
        "skipped_tgt": result.skipped_tgt,
        "flags": len(flags),
        "term_candidates": len(candidates),
        "concepts_stored": len(concept_ids),
        "semantic_model": embedder.model_name if embedder else "lexical-only (fallback)",
        "version": __version__,
        "outputs": {
            "tmx": str(tmx_path),
            "csv": str(csv_path),
            "terms_csv": str(terms_csv),
            "tbx": str(tbx_path),
            "report": str(report_path),
        },
    }
    conn.close()
    return summary


def _quick_pairs(conn) -> list[dict]:
    """Lightweight pair view for term extraction (avoids circular import)."""
    import json

    pairs = []
    for row in conn.execute("SELECT * FROM alignments ORDER BY alignment_id"):
        src_ids = json.loads(row["src_segment_ids"])
        tgt_ids = json.loads(row["tgt_segment_ids"])

        def grab(ids):
            res = []
            for sid in ids:
                r = conn.execute("SELECT sentence_id, text FROM segments WHERE sentence_id = ?", (sid,)).fetchone()
                if r:
                    res.append({"sentence_id": r["sentence_id"], "text": r["text"]})
            return res

        pairs.append(
            {
                "alignment_id": row["alignment_id"],
                "align_type": row["align_type"],
                "confidence": row["confidence"],
                "status": row["status"],
                "src": grab(src_ids),
                "tgt": grab(tgt_ids),
            }
        )
    return pairs


def _export_terms(conn, out_path: Path) -> Path:
    from .export.tables import export_terms_csv

    return export_terms_csv(conn, out_path)
