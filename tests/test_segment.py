from ortho_kts.segmentation import segment_text, split_sentences


def test_abbreviation_not_split():
    text = "Dr. Smith reviewed Fig. 3 in the OR. He reduced the fracture."
    sents = split_sentences(text)
    assert len(sents) == 2
    assert sents[0].startswith("Dr. Smith")
    assert "Fig. 3" in sents[0]


def test_decimal_not_split():
    text = "The neck-shaft angle was 128.5 degrees. Reduction was accepted."
    sents = split_sentences(text)
    assert len(sents) == 2
    assert "128.5" in sents[0]


def test_eg_protection():
    text = "Use small fragments, e.g. butterflies. Remove devitalized bone."
    sents = split_sentences(text)
    assert len(sents) == 2


def test_arabic_split():
    text = "يُعد النخر اللاوعائي مضاعفة خطيرة. وقد يسبب انهياراً تحت الغضروف."
    sents = split_sentences(text, lang="ar")
    assert len(sents) == 2
    assert sents[0].endswith("خطيرة.")
    assert sents[1].startswith("وقد")


def test_segment_text_ids():
    records = segment_text("First sentence here. Second one follows.\nNew paragraph. Short.", "en")
    assert records[0]["id_suffix"] == "P0001_S0001"
    assert records[1]["id_suffix"] == "P0001_S0002"
    assert records[2]["id_suffix"] == "P0002_S0001"
    assert all(r["text"] for r in records)
