from ortho_kts.alignment import align, flag_issues
from ortho_kts.alignment.lexicon import BilingualLexicon
from ortho_kts.alignment.similarity import lexical_similarity

EN = [
    "The femoral head receives its blood supply primarily from the medial femoral circumflex artery.",
    "Disruption of the retinacular vessels may result in avascular necrosis.",
    "The risk depends on fracture displacement and vascular injury.",
]
AR = [
    "يتلقى رأس عظم الفخذ ترويته الدموية بصورة رئيسية من الشريان الفخذي المنعطف الإنسي.",
    "قد يؤدي تضرر الأوعية الشبكية إلى النخر العظمي اللاوعائي.",
    "يعتمد خطر حدوث ذلك على مقدار انزياح الكسر والأذية الوعائية.",
]


def test_lexicon_overlap_true_pair():
    lex = BilingualLexicon()
    score = lex.overlap(EN[0], AR[0])
    assert score > 0.5


def test_lexicon_overlap_false_pair():
    lex = BilingualLexicon()
    score = lex.overlap(EN[0], AR[2])
    assert score < 0.35


def test_cross_lingual_similarity_true_vs_false():
    true_pair = lexical_similarity(EN[2], AR[2])
    false_pair = lexical_similarity(EN[0], AR[2])
    assert true_pair > 0.45
    assert true_pair > false_pair + 0.2


def test_perfect_monolingual_pairs_align_1to1():
    src = ["Osteosynthesis preserves the femoral head.", "Early mobilization reduces risk.", "MRI detects occult fractures."]
    tgt = [s + "" for s in src]
    result = align(src, tgt, lexical_similarity)
    types = [a.align_type for a in result.alignments]
    assert types == ["1:1", "1:1", "1:1"]
    assert all(a.confidence > 0.9 for a in result.alignments)


def test_bilingual_sample_aligns():
    result = align(EN, AR, lexical_similarity)
    types = [a.align_type for a in result.alignments]
    assert types.count("1:1") == 3
    assert all(a.confidence > 0.4 for a in result.alignments if not a.is_unaligned)


def test_translator_split_detected_1toN():
    src = [
        "In displaced fractures in elderly patients, arthroplasty is often preferred to preserve mobility.",
        "Osteosynthesis with cannulated screws preserves the native femoral head.",
    ]
    tgt = [
        "في الكسور المنزاحة عند المرضى المسنين، يُفضَّل غالباً استخدام المفصل الصناعي.",
        "والهدف من ذلك الحفاظ على القدرة على الحركة لأطول فترة ممكنة.",
        "يحافظ التثبيت العظمي بالبراغي الأنبوبية على رأس الفخذ الأصلي.",
    ]
    result = align(src, tgt, lexical_similarity)
    types = [a.align_type for a in result.alignments]
    assert "1:2" in types


def test_omission_surfaces_as_unaligned():
    result = align(EN, AR[1:], lexical_similarity)  # translator dropped AR[0]
    types = [a.align_type for a in result.alignments]
    assert "UNALIGNED_SRC" in types
    flags = flag_issues(result)
    assert any(f["flag_type"] == "SUSPECTED_OMISSION" for f in flags)


def test_unrelated_texts_stay_unaligned():
    src = ["Quarterly revenue increased by shareholders.", "The committee approved the budget."]
    tgt = AR
    result = align(src, tgt, lexical_similarity)
    aligned = [a for a in result.alignments if not a.is_unaligned]
    assert all(a.confidence < 0.4 for a in aligned)
