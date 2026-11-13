from ortho_kts.ar_normalize import is_arabic, normalize_arabic, strip_diacritics


def test_removes_tashkeel():
    assert normalize_arabic("النَّخْرُ العَظْمِيّ") == "النخر العظمي"


def test_unifies_alef_forms():
    # note: ة → ه by default, hence أدوية → ادويه
    assert normalize_arabic("أدوية إسلام آيات") == "ادويه اسلام ايات"


def test_alif_maqsura_to_yaa():
    assert normalize_arabic("على") == "علي"


def test_taa_marbuta_unified_by_default_and_optional():
    assert normalize_arabic("مضاعفة") == "مضاعفه"
    assert normalize_arabic("مضاعفة", unify_taa_marbuta=False) == "مضاعفة"


def test_presentation_forms_folded():
    # lam-alef presentation form ligature ﻻ (U+FEFB) must become لا
    assert normalize_arabic("\uFEFB") == "لا"


def test_tatweel_and_whitespace():
    assert normalize_arabic("عَـــظم   الفخذ") == "عظم الفخذ"


def test_strip_diacritics_keeps_letters():
    assert strip_diacritics("أَحْمَد") == "أحمد"  # alef form preserved here
    assert normalize_arabic("أَحْمَد") == "احمد"


def test_is_arabic():
    assert is_arabic("كسور عنق الفخذ")
    assert not is_arabic("femoral neck fracture")
