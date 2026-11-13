"""Tabular exporters: CSV (stdlib) and XLSX (optional openpyxl)."""

from __future__ import annotations

import csv
from pathlib import Path

from ..storage.db import fetch_aligned_pairs

ALIGN_COLUMNS = [
    "alignment_id", "align_type", "confidence", "status",
    "src_sentence_ids", "src_text", "tgt_sentence_ids", "tgt_text",
]

TERM_COLUMNS = [
    "concept_id", "lang", "term_text", "term_norm", "is_preferred",
    "term_type", "status", "source",
]


def export_pairs_csv(conn, out_path: str | Path) -> Path:
    pairs = fetch_aligned_pairs(conn)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as fh:  # BOM → Excel-safe Arabic
        w = csv.writer(fh)
        w.writerow(ALIGN_COLUMNS)
        for p in pairs:
            w.writerow([
                p["alignment_id"], p["align_type"], f'{p["confidence"]:.4f}', p["status"],
                " | ".join(s["sentence_id"] for s in p["src"]),
                " ".join(s["text"] for s in p["src"]),
                " | ".join(t["sentence_id"] for t in p["tgt"]),
                " ".join(t["text"] for t in p["tgt"]),
            ])
    return out


def export_terms_csv(conn, out_path: str | Path) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(TERM_COLUMNS)
        for row in conn.execute(
            """SELECT t.concept_id, t.lang, t.term_text, t.term_norm, t.is_preferred,
                      t.term_type, t.status, t.source
               FROM terms t ORDER BY t.concept_id, t.lang, t.is_preferred DESC"""
        ):
            w.writerow([row[c] for c in TERM_COLUMNS])
    return out


def export_pairs_xlsx(conn, out_path: str | Path) -> Path:
    """Two-sheet workbook: Alignments + Terms. Requires openpyxl."""
    try:
        from openpyxl import Workbook
    except ImportError:
        raise SystemExit("openpyxl is not installed. Install it with: pip install -e '.[excel]'")

    wb = Workbook()
    ws1 = wb.active
    ws1.title = "Alignments"
    ws1.append(ALIGN_COLUMNS)
    for p in fetch_aligned_pairs(conn):
        ws1.append([
            p["alignment_id"], p["align_type"], round(p["confidence"], 4), p["status"],
            " | ".join(s["sentence_id"] for s in p["src"]),
            " ".join(s["text"] for s in p["src"]),
            " | ".join(t["sentence_id"] for t in p["tgt"]),
            " ".join(t["text"] for t in p["tgt"]),
        ])
    ws2 = wb.create_sheet("Terms")
    ws2.append(TERM_COLUMNS)
    for row in conn.execute(
        """SELECT concept_id, lang, term_text, term_norm, is_preferred,
                  term_type, status, source FROM terms
           ORDER BY concept_id, lang, is_preferred DESC"""
    ):
        ws2.append([row[c] for c in TERM_COLUMNS])
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out))
    return out
