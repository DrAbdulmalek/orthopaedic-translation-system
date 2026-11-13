"""Storage package: unified SQLite schema + access helpers."""

from .db import (
    add_alignment,
    add_book,
    add_document,
    add_flag,
    add_segment,
    add_term,
    connect,
    fetch_aligned_pairs,
    load_schema_sql,
    next_concept_id,
    set_status,
    upsert_concept,
)

__all__ = [
    "connect", "load_schema_sql", "add_book", "add_document", "add_segment",
    "add_alignment", "add_flag", "upsert_concept", "add_term", "set_status",
    "next_concept_id", "fetch_aligned_pairs",
]
