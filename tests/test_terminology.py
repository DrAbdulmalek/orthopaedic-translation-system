from ortho_kts.storage import add_term, connect, set_status, upsert_concept
from ortho_kts.terminology import TermCandidate, extract_terms, store_candidate


def _pair(aid, en, ar, atype="1:1", conf=0.9):
    return {
        "alignment_id": aid, "align_type": atype, "confidence": conf, "status": "UNPROVEN",
        "src": [{"sentence_id": f"S{aid}", "text": en, "lang": "en", "page": 1}],
        "tgt": [{"sentence_id": f"T{aid}", "text": ar, "lang": "ar", "page": 1}],
    }


def test_extract_finds_repeated_compound():
    pairs = [
        _pair(1, "Avascular necrosis of the femoral head is common.", "النخر اللاوعائي لرأس الفخذ شائع."),
        _pair(2, "Avascular necrosis may follow displaced fractures.", "قد يتبع النخر اللاوعائي الكسور المنزاحة."),
        _pair(3, "MRI detects early avascular necrosis.", "يكتشف الرنين المغناطيسي النخر اللاوعائي المبكر."),
    ]
    cands = extract_terms(pairs, min_count=2)
    avn = next(c for c in cands if c.en_term == "avascular necrosis")
    assert avn.count >= 2
    assert avn.preferred_ar and "النخر" in avn.preferred_ar


def test_unaligned_pairs_excluded():
    pairs = [_pair(1, "Avascular necrosis develops.", "يحدث النخر اللاوعائي.", atype="UNALIGNED_SRC")]
    cands = extract_terms(pairs, min_count=1)
    assert cands == []


def test_store_candidate_creates_concept_with_synonyms(tmp_path):
    conn = connect(tmp_path / "db.sqlite3")
    cand = TermCandidate(
        en_term="avascular necrosis", en_norm="avascular necrosis", count=3,
        ar_variants={"النخر العظمي اللاوعائي": 2, "النخر اللاوعائي": 1, "موت العظم": 1},
        example_alignments=[1],
    )
    cid = store_candidate(conn, cand, subject_field="Hip Surgery")
    assert cid == "C-000001"
    terms = list(conn.execute("SELECT * FROM terms WHERE concept_id = ? ORDER BY term_id", (cid,)))
    en_terms = [t for t in terms if t["lang"] == "en"]
    ar_terms = [t for t in terms if t["lang"] == "ar"]
    assert len(en_terms) == 1 and en_terms[0]["is_preferred"] == 1
    # most frequent AR variant is the SUGGESTED preferred — engine never decides
    assert ar_terms[0]["term_text"] == "النخر العظمي اللاوعائي"
    assert ar_terms[0]["is_preferred"] == 1 and ar_terms[0]["status"] == "UNPROVEN"
    assert sum(1 for t in ar_terms if not t["is_preferred"]) == 2  # synonyms kept
    conn.close()


def test_proven_term_not_overwritten(tmp_path):
    conn = connect(tmp_path / "db.sqlite3")
    upsert_concept(conn, "C-000001", status="PROVEN")
    add_term(conn, "C-000001", "ar", "النخر", "النخر", is_preferred=True)
    set_status(conn, "term", conn.execute("SELECT term_id FROM terms").fetchone()["term_id"], "PROVEN", reviewer="DR_A")
    cand = TermCandidate("avascular necrosis", "avascular necrosis", 5,
                         {"ترجمة جديدة": 5}, [1])
    store_candidate(conn, cand)
    row = conn.execute(
        "SELECT t.status FROM terms t WHERE t.lang='en'"
    ).fetchone()
    assert row["status"] == "UNPROVEN"  # new EN designation enters UNPROVEN…
    proven = conn.execute("SELECT COUNT(*) c FROM terms WHERE status='PROVEN'").fetchone()["c"]
    assert proven == 1  # …but the protected AR term is untouched
    conn.close()
