from ortho_kts.alignment.similarity import (
    char_ngram_similarity,
    lexical_similarity,
    number_match,
    token_overlap,
)


def test_identical_sentences_high():
    a = "The femoral head receives its blood supply primarily from the medial femoral circumflex artery."
    assert token_overlap(a, a) == 1.0
    assert lexical_similarity(a, a) > 0.9


def test_paraphrase_pairs_moderate():
    en = "Avascular necrosis and nonunion are the two most feared complications of femoral neck fractures."
    ar = "يُعد النخر اللاوعائي وعدم التحالف أخطر مضاعفات كسور عنق الفخذ."
    # Cross-lingual matching is bridged by the bilingual seed lexicon:
    # related medical pairs land in a moderate band, far above unrelated ones.
    score = lexical_similarity(en, ar)
    assert 0.2 < score < 0.9


def test_unrelated_low():
    assert lexical_similarity("The scalpel is sterile.", "Reduce and immobilize the joint now.") < 0.35


def test_char_ngram_monotonic():
    a = "osteosynthesis with cannulated screws"
    b = "osteosynthesis with cannulated screw"   # near-duplicate
    c = "total hip arthroplasty through posterolateral approach"
    assert char_ngram_similarity(a, b) > char_ngram_similarity(a, c)


def test_number_match():
    assert number_match("fracture at 128.5 degrees", "angle 128.5 recorded") == 1.0
    # ASCII digits only — Roman numerals (Garden I–IV) are deliberately ignored
    assert number_match("types I and II", "Garden type III") == 0.5
    assert number_match("no numbers here", "still none") == 0.5
