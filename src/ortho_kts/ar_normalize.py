"""Arabic text normalization for terminology matching.

Raw Arabic medical text varies in spelling (alef forms, taa marbuta, alif
maqsura, diacritics, presentation forms).  Direct string matching fails on
these variants, so every Arabic segment and term is normalized before being
stored in ``text_normalized`` columns and used in alignment or term lookup.

Normalization decisions here are conservative (meaning-preserving):
we never merge two *content* distinctions — e.g. ``ة``/``ه`` unification is
optional because some minimal pairs exist, but alef unification is safe.
"""

from __future__ import annotations

import re
import unicodedata

# Diacritics (tashkeel), Quranic annotation signs, and small high letters.
_TASHKEEL_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
# Tatweel / kashida — pure justification glyph, no meaning.
_TATWEEL = "\u0640"
# Alef variants that unify to plain alef without changing meaning.
_ALEF_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا"})
# Alif maqsura is orthographically identical to yaa in most matching contexts.
_MAQSURA = str.maketrans({"ى": "ي"})


def normalize_arabic(text: str, unify_taa_marbuta: bool = True) -> str:
    """Return the matching-normalized form of ``text``.

    Steps (order matters):
      1. NFKC — folds Arabic presentation forms (U+FB50–U+FEFF) back to
         standard code points, e.g. lam-alef ligatures ``ﻻ`` → ``لا``.
      2. Strip tashkeel and tatweel.
      3. Unify alef forms أ/إ/آ/ٱ → ا.
      4. ى → ي.
      5. Optionally ة → ه (default on; disable for strict orthography).
      6. Collapse whitespace.
    """
    if not text:
        return ""
    out = unicodedata.normalize("NFKC", text)
    out = _TASHKEEL_RE.sub("", out)
    out = out.replace(_TATWEEL, "")
    out = out.translate(_ALEF_MAP)
    out = out.translate(_MAQSURA)
    if unify_taa_marbuta:
        out = out.replace("ة", "ه")
    out = " ".join(out.split())
    return out.strip()


def strip_diacritics(text: str) -> str:
    """Remove only tashkeel + tatweel — keeps alef/taa-marbuta distinctions."""
    out = _TASHKEEL_RE.sub("", unicodedata.normalize("NFKC", text))
    return out.replace(_TATWEEL, "")


AR_LETTER_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


def is_arabic(text: str) -> bool:
    """True if the text contains Arabic-script letters."""
    return bool(AR_LETTER_RE.search(text or ""))
