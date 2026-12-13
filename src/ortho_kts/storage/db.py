"""SQLite storage layer — thin, explicit helpers over the unified schema.

The schema (see ``schema.sql``) is the single source of truth for every
export format; TMX/TBX/XLIFF/CSV are all views over these tables.
"""

from __future__ import annotations

import json
import sqlite3
from importlib import resources
from pathlib import Path

_SCHEMA_CACHE: str | None = None


def load_schema_sql() -> str:
    global _SCHEMA_CACHE
    if _SCHEMA_CACHE is None:
        _SCHEMA_CACHE = resources.files("ortho_kts.storage").joinpath("schema.sql").read_text(encoding="utf-8")
    return _SCHEMA_CACHE


def connect(db_path: str | Path) -> sqlite3.Connection:
    """Open (creating if needed) a database and apply the schema."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(load_schema_sql())
    conn.commit()
    return conn


def add_book(conn: sqlite3.Connection, book_code: str, **meta) -> int:
    cur = conn.execute(
        """INSERT INTO books (book_code, title_en, title_ar, edition, year, isbn, license, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(book_code) DO UPDATE SET notes=excluded.notes""",
        (
            book_code,
            meta.get("title_en"),
            meta.get("title_ar"),
            meta.get("edition"),
            meta.get("year"),
            meta.get("isbn"),
            meta.get("license", "owned-copy"),
            meta.get("notes"),
        ),
    )
    conn.commit()
    row = conn.execute("SELECT book_id FROM books WHERE book_code = ?", (book_code,)).fetchone()
    return int(row["book_id"])


def add_document(conn: sqlite3.Connection, book_id: int, role: str, lang: str, file_path: str | None = None) -> int:
    cur = conn.execute(
        "INSERT INTO documents (book_id, role, lang, file_path) VALUES (?, ?, ?, ?)",
        (book_id, role, lang, file_path),
    )
    conn.commit()
    return int(cur.lastrowid)


def add_segment(
    conn: sqlite3.Connection,
    doc_id: int,
    sentence_id: str,
    text: str,
    text_norm: str,
    lang: str,
    **meta,
) -> int:
    cur = conn.execute(
        """INSERT INTO segments (doc_id, sentence_id, text, text_norm, lang,
                                 page, bbox_json, section_path, para_index, sent_index, kind)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            doc_id,
            sentence_id,
            text,
            text_norm,
            lang,
            meta.get("page"),
            json.dumps(meta["bbox"]) if meta.get("bbox") is not None else None,
            meta.get("section_path"),
            meta.get("para_index"),
            meta.get("sent_index"),
            meta.get("kind", "body"),
        ),
    )
    conn.commit()
    return int(cur.lastrowid)


def add_alignment(
    conn: sqlite3.Connection,
    src_ids: list[str],
    tgt_ids: list[str],
    align_type: str,
    confidence: float,
    book_id: int | None = None,
    breakdown: dict | None = None,
) -> int:
    cur = conn.execute(
        """INSERT INTO alignments (src_segment_ids, tgt_segment_ids, book_id, align_type,
                                   confidence, breakdown_json, status)
           VALUES (?, ?, ?, ?, ?, ?, 'UNPROVEN')""",
        (
            json.dumps(src_ids, ensure_ascii=False),
            json.dumps(tgt_ids, ensure_ascii=False),
            book_id,
            align_type,
            confidence,
            json.dumps(breakdown or {}, ensure_ascii=False),
        ),
    )
    conn.commit()
    return int(cur.lastrowid)


def add_flag(conn: sqlite3.Connection, alignment_id: int, flag_type: str, detail: str = "") -> int:
    cur = conn.execute(
        "INSERT INTO qa_flags (alignment_id, flag_type, detail) VALUES (?, ?, ?)",
        (alignment_id, flag_type, detail),
    )
    conn.commit()
    return int(cur.lastrowid)


def upsert_concept(conn: sqlite3.Connection, concept_id: str, **meta) -> None:
    conn.execute(
        """INSERT INTO concepts (concept_id, subject_field, definition, definition_lang,
                                 related_json, external_json, status)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(concept_id) DO UPDATE SET
             subject_field = COALESCE(excluded.subject_field, concepts.subject_field),
             definition    = COALESCE(excluded.definition, concepts.definition),
             external_json = COALESCE(excluded.external_json, concepts.external_json)""",
        (
            concept_id,
            meta.get("subject_field"),
            meta.get("definition"),
            meta.get("definition_lang"),
            json.dumps(meta["related"], ensure_ascii=False) if meta.get("related") else None,
            json.dumps(meta["external"], ensure_ascii=False) if meta.get("external") else None,
            meta.get("status", "UNPROVEN"),
        ),
    )
    conn.commit()


def add_term(
    conn: sqlite3.Connection,
    concept_id: str,
    lang: str,
    term_text: str,
    term_norm: str,
    is_preferred: bool = False,
    term_type: str = "fullForm",
    alignment_id: int | None = None,
    confidence: float | None = None,
    source: str | None = None,
) -> int:
    cur = conn.execute(
        """INSERT INTO terms (concept_id, lang, term_text, term_norm, term_type,
                              is_preferred, status, alignment_id, confidence, source)
           VALUES (?, ?, ?, ?, ?, ?, 'UNPROVEN', ?, ?, ?)
           ON CONFLICT(concept_id, lang, term_norm) DO UPDATE SET
             confidence = COALESCE(excluded.confidence, terms.confidence)""",
        (concept_id, lang, term_text, term_norm, term_type, int(is_preferred),
         alignment_id, confidence, source),
    )
    conn.commit()
    return int(cur.lastrowid)


def set_status(conn: sqlite3.Connection, entity: str, entity_id: int | str, status: str, reviewer: str | None = None) -> None:
    """Transition an existing record and journal the decision atomically.

    Invalid entity names and missing record IDs fail closed: no orphan correction
    entry is written and no success-shaped no-op is reported.
    """
    if status not in {"PROVEN", "UNPROVEN", "BLOCKED"}:
        raise ValueError(f"illegal status: {status}")
    targets = {
        "alignment": ("alignments", "alignment_id"),
        "term": ("terms", "term_id"),
        "concept": ("concepts", "concept_id"),
    }
    if entity not in targets:
        raise ValueError(f"illegal entity: {entity}")
    table, id_col = targets[entity]

    with conn:
        old = conn.execute(
            f"SELECT status FROM {table} WHERE {id_col} = ?", (entity_id,)
        ).fetchone()
        if old is None:
            raise ValueError(f"{entity} not found: {entity_id}")
        updated = conn.execute(
            f"UPDATE {table} SET status = ?, reviewer = COALESCE(?, reviewer),"
            f" reviewed_at = datetime('now') WHERE {id_col} = ?",
            (status, reviewer, entity_id),
        )
        if updated.rowcount != 1:
            raise RuntimeError(f"status update affected {updated.rowcount} rows")
        conn.execute(
            "INSERT INTO corrections (entity, entity_id, field, old_value, new_value, reviewer) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (entity, str(entity_id), "status", old["status"], status, reviewer),
        )


def next_concept_id(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT COUNT(*) AS c FROM concepts").fetchone()
    return f"C-{row['c'] + 1:06d}"


def fetch_aligned_pairs(conn: sqlite3.Connection) -> list[dict]:
    """Alignment rows with resolved segment texts (for exports & reports)."""
    out: list[dict] = []
    for row in conn.execute("SELECT * FROM alignments ORDER BY alignment_id"):
        src_ids = json.loads(row["src_segment_ids"])
        tgt_ids = json.loads(row["tgt_segment_ids"])

        def texts(ids: list[str]) -> list[dict]:
            res = []
            for sid in ids:
                r = conn.execute(
                    "SELECT sentence_id, text, lang, page FROM segments WHERE sentence_id = ?", (sid,)
                ).fetchone()
                if r:
                    res.append(dict(r))
            return res

        out.append(
            {
                "alignment_id": row["alignment_id"],
                "align_type": row["align_type"],
                "confidence": row["confidence"],
                "status": row["status"],
                "src": texts(src_ids),
                "tgt": texts(tgt_ids),
            }
        )
    return out
