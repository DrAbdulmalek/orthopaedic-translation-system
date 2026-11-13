"""Bilingual seed lexicon — the hook for your existing glossaries.

Cross-lingual lexical matching EN→AR cannot rely on shared surface tokens.
The project premise is that a medical translator already owns glossaries
(CSV/TMX); this module lets those resources drive the fallback aligner:

* ``BilingualLexicon()``                — built-in starter orthopaedic seed
* ``BilingualLexicon.from_csv(path)``   — load your own glossary (en,ar)
* ``set_default_lexicon(...)``          — make it the engine default

Matching rules (conservative, meaning-preserving):
* EN tokens are looked up with light stemming (plural -s/-es).
* AR tokens are compared after normalization plus light clitic stripping
  (``ال``, ``و``) so ``والكسور`` matches seed ``كسور``.
* A seed value may contain alternative groups separated by ``|``; a group of
  several Arabic words must ALL be present (e.g. ``مفصل صناعي``).
"""

from __future__ import annotations

import csv
from pathlib import Path

from .similarity import content_tokens
from ..ar_normalize import is_arabic, normalize_arabic

BUILTIN_SEED: dict[str, str] = {
    "femoral": "فخذ", "head": "رأس", "neck": "عنق", "fracture": "كسر|كسور",
    "blood": "دموي", "supply": "ترويه", "artery": "شريان", "medial": "انسي",
    "circumflex": "منعطف", "displacement": "انزياح", "vascular": "وعائيه",
    "injury": "اذيه|اصابه", "garden": "غاردن", "classification": "تصنيف",
    "type": "نوع", "types": "انواع", "four": "اربعه", "incomplete": "ناقصه",
    "impacted": "مثبته", "displaced": "منزاحه", "completely": "تماما",
    "elderly": "مسنين", "patients": "مرضى", "arthroplasty": "مفصل صناعي|مفصل",
    "preferred": "يفضل|مفضل", "preserve": "يحافظ|حفاظ", "mobility": "حركه",
    "osteosynthesis": "تثبيت", "cannulated": "انبوبيه", "screws": "براغي",
    "native": "اصلي", "younger": "اصغر", "avascular": "لاوعائي",
    "necrosis": "نخر", "nonunion": "عدم تحالف|تحالف", "feared": "اخطر",
    "complications": "مضاعفات", "early": "مبكر", "mobilization": "تحريك",
    "reduces": "يقلل", "risk": "خطر", "pneumonia": "التهاب رئوي|رئوي",
    "pressure": "قرصات", "ulcers": "قرصات|قرحه", "deep": "عميق",
    "vein": "وريد", "thrombosis": "انصتاب", "magnetic": "مغناطيسي",
    "resonance": "رنين", "imaging": "تصوير", "detects": "يكتشف",
    "occult": "خفيه", "hours": "ساعات", "disruption": "تضرر",
    "retinacular": "شبكيه", "vessels": "اوعيه", "receives": "يتلقى",
    "depends": "يعتمد", "amount": "مقدار", "result": "يؤدي",
    "primarily": "رئيسيه",
}


def _ar_token_variants(tok: str) -> set[str]:
    """Surface variants of a normalized Arabic token (clitic stripping)."""
    out = {tok}
    if len(tok) > 4 and tok.startswith("ال"):
        out.add(tok[2:])
    if len(tok) > 3 and tok.startswith("و"):
        out.add(tok[1:])
        if len(tok) > 5 and tok.startswith("وال"):
            out.add(tok[3:])
    return out


def _en_stems(tok: str) -> tuple[str, ...]:
    if len(tok) > 4 and tok.endswith("es"):
        return (tok, tok[:-2])
    if len(tok) > 3 and tok.endswith("s"):
        return (tok, tok[:-1])
    return (tok,)


class BilingualLexicon:
    """EN token → list of AR token-groups (any group may match)."""

    def __init__(self, mapping: dict[str, str] | None = None) -> None:
        raw = mapping if mapping is not None else BUILTIN_SEED
        self.groups: dict[str, list[tuple[str, ...]]] = {}
        for en, ar in raw.items():
            self._add(en, ar)

    def _add(self, en_token: str, ar_value: str) -> None:
        groups: list[tuple[str, ...]] = []
        for alt in ar_value.split("|"):
            toks = tuple(
                t for t in (normalize_arabic(w) for w in alt.split()) if t
            )
            if toks:
                groups.append(toks)
        for stem in _en_stems(en_token.lower()):
            self.groups.setdefault(stem, []).extend(groups)

    @classmethod
    def from_csv(cls, path: str | Path, en_col: str | int = 0, ar_col: str | int = 1) -> "BilingualLexicon":
        """Load a glossary CSV with EN and AR columns (header row expected)."""
        mapping: dict[str, str] = {}
        with Path(path).open(encoding="utf-8-sig") as fh:
            reader = csv.reader(fh)
            header = next(reader, None)
            if header and not any(is_arabic(cell) for cell in header):
                def col_index(spec: str | int) -> int:
                    return header.index(spec) if isinstance(spec, str) else int(spec)
                i_en, i_ar = col_index(en_col), col_index(ar_col)
            else:  # no header — first row is data
                if header:
                    mapping[header[i_en].strip().lower()] = header[i_ar].strip()
                i_en, i_ar = 0, 1
            for row in reader:
                if len(row) <= max(i_en, i_ar):
                    continue
                en, ar = row[i_en].strip(), row[i_ar].strip()
                if en and ar:
                    mapping[en.lower()] = ar
        return cls(mapping)

    def overlap(self, en_text: str, ar_text: str) -> float:
        """Fraction of EN content tokens with a seed-backed AR counterpart."""
        en_toks = set(content_tokens(en_text))
        if not en_toks:
            return 0.0
        ar_raw = set(content_tokens(ar_text))
        ar_set: set[str] = set()
        for tok in ar_raw:
            ar_set |= _ar_token_variants(tok)
        hits = sum(1 for t in en_toks if self._matches(t, ar_set))
        return hits / len(en_toks)

    def _matches(self, en_tok: str, ar_set: set[str]) -> bool:
        for stem in _en_stems(en_tok):
            for group in self.groups.get(stem, ()):
                if all(g in ar_set for g in group):
                    return True
        return False


_default_lexicon = BilingualLexicon()


def get_default_lexicon() -> BilingualLexicon:
    return _default_lexicon


def set_default_lexicon(lexicon: BilingualLexicon) -> None:
    global _default_lexicon
    _default_lexicon = lexicon
