"""XLIFF 2.0 exporter — round-trip file for human review in CAT tools.

The reviewer fixes targets in memoQ / Trados / OmegaT / Phrase; the corrected
file can then be re-imported (see WORKFLOW.md) to upgrade alignments to
PROVEN and journal every change in ``corrections``.
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape


def build_xliff(pairs: list[dict], src_lang: str = "en", trg_lang: str = "ar") -> str:
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<xliff xmlns="urn:oasis:names:tc:xliff:document:2.0" version="2.0"'
        f' srcLang="{src_lang}" trgLang="{trg_lang}">\n'
        '  <file id="f1" original="ortho-kts-alignments">\n'
    ]
    for pair in pairs:
        if pair["align_type"].startswith("UNALIGNED"):
            continue
        src_text = " ".join(s["text"] for s in pair["src"]).strip()
        tgt_text = " ".join(t["text"] for t in pair["tgt"]).strip()
        if not src_text:
            continue
        parts.append(
            f'    <unit id="A-{pair["alignment_id"]}">\n'
            f'      <metadata>\n'
            f'        <prop type="confidence">{pair["confidence"]:.4f}</prop>\n'
            f'        <prop type="alignType">{escape(pair["align_type"])}</prop>\n'
            f'        <prop type="status">{pair["status"]}</prop>\n'
            f'      </metadata>\n'
            f'      <segment state="{_state(pair)}">\n'
            f'        <source>{escape(src_text)}</source>\n'
            f'        <target>{escape(tgt_text)}</target>\n'
            f'      </segment>\n'
            f'    </unit>\n'
        )
    parts.append("  </file>\n</xliff>\n")
    return "".join(parts)


def _state(pair: dict) -> str:
    if pair["status"] == "PROVEN":
        return "final"
    if pair["status"] == "BLOCKED":
        return "review"
    return "translated"


def export_xliff(conn, out_path: str | Path) -> Path:
    from ..storage.db import fetch_aligned_pairs

    xml = build_xliff(fetch_aligned_pairs(conn))
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(xml, encoding="utf-8")
    return out
