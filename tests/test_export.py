import csv
import xml.etree.ElementTree as ET

from ortho_kts.export import (
    build_tbx,
    build_tmx,
    build_xliff,
    export_pairs_csv,
    export_terms_csv,
    load_concepts,
)
from ortho_kts.storage import (
    add_alignment,
    add_book,
    add_document,
    add_segment,
    add_term,
    connect,
    upsert_concept,
)

PAIR = {
    "alignment_id": 1,
    "align_type": "1:1",
    "confidence": 0.87,
    "status": "UNPROVEN",
    "src": [{"sentence_id": "SAMPLE_P0001_S0001", "text": "The femoral head …", "lang": "en", "page": 1}],
    "tgt": [{"sentence_id": "SAMPLE_P0001_S0001", "text": "رأس عظم الفخذ …", "lang": "ar", "page": 1}],
}


def test_tmx_wellformed_and_props():
    xml = build_tmx([PAIR])
    root = ET.fromstring(xml)
    assert root.tag == "tmx" and root.attrib["version"] == "1.4"
    tu = root.find("body/tu")
    props = {p.attrib["type"]: p.text for p in tu.findall("prop")}
    assert props["x-alignment-id"] == "A-1"
    assert props["x-confidence"] == "0.8700"
    tuvs = tu.findall("tuv")
    assert {t.attrib["{http://www.w3.org/XML/1998/namespace}lang"] for t in tuvs} == {"en", "ar"}


def test_tmx_min_confidence_filter():
    low = dict(PAIR, confidence=0.2)
    high = dict(PAIR, confidence=0.9)
    xml = build_tmx([low, high], min_confidence=0.3)
    assert "0.9000" in xml      # high-confidence unit kept
    assert "0.2000" not in xml  # low-confidence unit dropped


def test_tmx_unaligned_excluded():
    un = dict(PAIR, align_type="UNALIGNED_SRC")
    assert "<tu " not in build_tmx([un])


def test_tmx_escapes_xml():
    dangerous = dict(PAIR, src=[{"sentence_id": "S1", "text": "a < b & c > d", "lang": "en", "page": 1}])
    root = ET.fromstring(build_tmx([dangerous]))  # must not raise
    seg = root.find("body/tu/tuv/seg")
    assert seg.text == "a < b & c > d"


CONCEPT = {
    "concept_id": "C-000001",
    "subject_field": "Hip Surgery",
    "status": "UNPROVEN",
    "terms": [
        {"lang": "en", "text": "Avascular Necrosis", "is_preferred": True,
         "term_type": "fullForm", "status": "UNPROVEN", "source": "count=3"},
        {"lang": "ar", "text": "النخر العظمي اللاوعائي", "is_preferred": True,
         "term_type": "fullForm", "status": "UNPROVEN", "source": "cooccur=2"},
        {"lang": "ar", "text": "النخر اللاوعائي", "is_preferred": False,
         "term_type": "variant", "status": "UNPROVEN", "source": "cooccur=1"},
    ],
}


def test_tbx_structure():
    root = ET.fromstring(build_tbx([CONCEPT]))
    ns = {"t": "urn:iso:std:iso:30042:ed-2"}
    entries = root.findall("t:text/t:body/t:conceptEntry", ns)
    assert len(entries) == 1
    assert entries[0].attrib["id"] == "C-000001"
    lang_secs = entries[0].findall("t:langSec", ns)
    assert {s.attrib["{http://www.w3.org/XML/1998/namespace}lang"] for s in lang_secs} == {"en", "ar"}


def test_xliff_units():
    xml = build_xliff([PAIR])
    root = ET.fromstring(xml)
    assert root.attrib["version"] == "2.0"
    ns = {"x": "urn:oasis:names:tc:xliff:document:2.0"}
    unit = root.find("x:file/x:unit", ns)
    assert unit.attrib["id"] == "A-1"
    assert unit.find("x:segment/x:source", ns).text.startswith("The femoral head")


def test_csv_exports(tmp_path):
    conn = connect(tmp_path / "db.sqlite3")
    book_id = add_book(conn, "SAMPLE")
    doc_src = add_document(conn, book_id, "source", "en")
    doc_tgt = add_document(conn, book_id, "target", "ar")
    s1 = add_segment(conn, doc_src, "SAMPLE_EN_P0001_S0001", "Hello femur.", "hello femur", "en")
    t1 = add_segment(conn, doc_tgt, "SAMPLE_AR_P0001_S0001", "مرحبا الفخذ.", "مرحبا الفخذ", "ar")
    add_alignment(conn, [s1], [t1], "1:1", 0.9)
    upsert_concept(conn, "C-000001", subject_field="Ortho")
    add_term(conn, "C-000001", "en", "femur", "femur")

    p1 = export_pairs_csv(conn, tmp_path / "a.csv")
    p2 = export_terms_csv(conn, tmp_path / "t.csv")
    with p1.open(encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    assert rows[0][0] == "alignment_id" and len(rows) == 2
    with p2.open(encoding="utf-8-sig") as fh:
        trows = list(csv.reader(fh))
    assert any("femur" in r for r in trows)
    conn.close()


def test_load_concepts_roundtrip(tmp_path):
    conn = connect(tmp_path / "db.sqlite3")
    upsert_concept(conn, "C-000001", subject_field="Hip")
    add_term(conn, "C-000001", "en", "AVN", "avn", is_preferred=True, term_type="abbreviation")
    concepts = load_concepts(conn)
    assert concepts[0]["concept_id"] == "C-000001"
    assert concepts[0]["terms"][0]["text"] == "AVN"
    conn.close()
