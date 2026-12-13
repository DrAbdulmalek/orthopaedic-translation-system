import json

import pytest

from ortho_kts.storage import (
    add_alignment,
    add_book,
    add_document,
    add_flag,
    add_segment,
    add_term,
    connect,
    set_status,
    upsert_concept,
)


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "test.db")
    yield c
    c.close()


def test_schema_created(conn):
    tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"books", "documents", "segments", "alignments", "concepts", "terms",
            "corrections", "qa_flags"} <= tables


def test_book_document_segment_roundtrip(conn):
    book_id = add_book(conn, "CAMPBELL", title_en="Campbell's", edition="14th", year=2020)
    doc = add_document(conn, book_id, "source", "en", "book.pdf")
    sid = add_segment(conn, doc, "CAMPBELL_P0001_S0001", "The femoral head …", "femoral head", "en", page=1)
    row = conn.execute("SELECT sentence_id, text FROM segments WHERE segment_id = ?", (sid,)).fetchone()
    assert row["sentence_id"] == "CAMPBELL_P0001_S0001"


def test_duplicate_sentence_id_rejected(conn):
    book_id = add_book(conn, "SAMPLE")
    doc = add_document(conn, book_id, "source", "en")
    add_segment(conn, doc, "SAMPLE_P0001_S0001", "A.", "a", "en")
    with pytest.raises(Exception):
        add_segment(conn, doc, "SAMPLE_P0001_S0001", "B.", "b", "en")


def test_alignment_json_and_status(conn):
    book_id = add_book(conn, "SAMPLE")
    doc = add_document(conn, book_id, "source", "en")
    s1 = add_segment(conn, doc, "SAMPLE_P0001_S0001", "A.", "a", "en")
    s2 = add_segment(conn, doc, "SAMPLE_P0001_S0002", "B.", "b", "en")
    aid = add_alignment(conn, [s1], [s2], "1:1", 0.87, book_id=book_id, breakdown={"x": 1})
    row = conn.execute("SELECT * FROM alignments WHERE alignment_id = ?", (aid,)).fetchone()
    assert json.loads(row["src_segment_ids"]) == [s1]
    assert row["status"] == "UNPROVEN"
    assert json.loads(row["breakdown_json"]) == {"x": 1}


def test_status_transition_journaled_in_corrections(conn):
    book_id = add_book(conn, "SAMPLE")
    doc = add_document(conn, book_id, "source", "en")
    s1 = add_segment(conn, doc, "SAMPLE_P0001_S0001", "A.", "a", "en")
    s2 = add_segment(conn, doc, "SAMPLE_P0001_S0002", "B.", "b", "en")
    aid = add_alignment(conn, [s1], [s2], "1:1", 0.9)
    set_status(conn, "alignment", aid, "PROVEN", reviewer="DR_A")
    row = conn.execute("SELECT status, reviewer FROM alignments WHERE alignment_id = ?", (aid,)).fetchone()
    assert row["status"] == "PROVEN" and row["reviewer"] == "DR_A"
    corr = conn.execute("SELECT * FROM corrections").fetchone()
    assert corr["old_value"] == "UNPROVEN" and corr["new_value"] == "PROVEN"


def test_illegal_status_rejected(conn):
    book_id = add_book(conn, "SAMPLE")
    doc = add_document(conn, book_id, "source", "en")
    s1 = add_segment(conn, doc, "SAMPLE_P0001_S0001", "A.", "a", "en")
    s2 = add_segment(conn, doc, "SAMPLE_P0001_S0002", "B.", "b", "en")
    aid = add_alignment(conn, [s1], [s2], "1:1", 0.9)
    with pytest.raises(ValueError):
        set_status(conn, "alignment", aid, "MAYBE")


def test_duplicate_term_upserts_not_duplicates(conn):
    upsert_concept(conn, "C-000001", subject_field="Hip Surgery")
    add_term(conn, "C-000001", "en", "Avascular Necrosis", "avascular necrosis", is_preferred=True)
    add_term(conn, "C-000001", "en", "Avascular necrosis", "avascular necrosis")  # same norm
    n = conn.execute(
        "SELECT COUNT(*) c FROM terms WHERE concept_id='C-000001' AND lang='en'"
    ).fetchone()["c"]
    assert n == 1  # UNIQUE(concept_id, lang, term_norm) + ON CONFLICT upsert


def test_flags(conn):
    book_id = add_book(conn, "SAMPLE")
    doc = add_document(conn, book_id, "source", "en")
    s1 = add_segment(conn, doc, "SAMPLE_P0001_S0001", "A.", "a", "en")
    s2 = add_segment(conn, doc, "SAMPLE_P0001_S0002", "B.", "b", "en")
    aid = add_alignment(conn, [s1], [s2], "1:1", 0.2)
    add_flag(conn, aid, "LOW_CONFIDENCE", "0.20 < 0.45")
    n = conn.execute("SELECT COUNT(*) c FROM qa_flags WHERE resolved=0").fetchone()["c"]
    assert n == 1


def test_set_status_rejects_missing_record_without_journal(conn):
    with pytest.raises(ValueError, match="alignment not found"):
        set_status(conn, "alignment", 999999, "PROVEN", reviewer="DR_A")
    assert conn.execute("SELECT COUNT(*) FROM corrections").fetchone()[0] == 0


def test_set_status_rejects_unknown_entity_without_journal(conn):
    with pytest.raises(ValueError, match="illegal entity"):
        set_status(conn, "patient", "SYNTHETIC-1", "PROVEN", reviewer="DR_A")
    assert conn.execute("SELECT COUNT(*) FROM corrections").fetchone()[0] == 0
