"""TMX 1.4b exporter — translation memory for CAT tools (Trados, memoQ, OmegaT).

Each translation unit carries project properties: alignment id, type,
confidence and status — so downstream tools can filter UNPROVEN units.
Only proven-enough units are exported by default (``min_confidence``).
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from ..storage.db import fetch_aligned_pairs

_HEADER = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<tmx version="1.4">\n'
    '  <header creationtool="ortho-kts" creationtoolversion="0.1.0"'
    ' segtype="sentence" o-tmf="ortho-kts-sqlite" adminlang="en"'
    ' srclang="en" datatype="plaintext"/>\n'
    '  <body>\n'
)


def build_tmx(pairs: list[dict], min_confidence: float = 0.0,
              include_unaligned: bool = False) -> str:
    """Render a TMX document from alignment records."""
    parts = [_HEADER]
    for pair in pairs:
        if pair["align_type"].startswith("UNALIGNED") and not include_unaligned:
            continue
        if float(pair["confidence"]) < min_confidence:
            continue
        src_text = " ".join(s["text"] for s in pair["src"]).strip()
        tgt_text = " ".join(t["text"] for t in pair["tgt"]).strip()
        if not src_text or not tgt_text:
            continue
        tuid = pair["src"][0]["sentence_id"] if pair["src"] else pair["tgt"][0]["sentence_id"]
        parts.append(f'    <tu tuid="{escape(tuid)}" srclang="en">\n')
        parts.append(f'      <prop type="x-alignment-id">A-{pair["alignment_id"]}</prop>\n')
        parts.append(f'      <prop type="x-align-type">{pair["align_type"]}</prop>\n')
        parts.append(f'      <prop type="x-confidence">{pair["confidence"]:.4f}</prop>\n')
        parts.append(f'      <prop type="x-status">{pair["status"]}</prop>\n')
        parts.append(f'      <tuv xml:lang="en"><seg>{escape(src_text)}</seg></tuv>\n')
        parts.append(f'      <tuv xml:lang="ar"><seg>{escape(tgt_text)}</seg></tuv>\n')
        parts.append("    </tu>\n")
    parts.append("  </body>\n</tmx>\n")
    return "".join(parts)


def export_tmx(conn, out_path: str | Path, min_confidence: float = 0.0,
               include_unaligned: bool = False) -> Path:
    pairs = fetch_aligned_pairs(conn)
    xml = build_tmx(pairs, min_confidence=min_confidence, include_unaligned=include_unaligned)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(xml, encoding="utf-8")
    return out
