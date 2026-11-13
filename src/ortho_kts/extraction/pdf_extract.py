"""PDF extraction (optional, requires the ``pdf`` extra: PyMuPDF).

Extracts page text blocks with bounding boxes so every sentence can be
traced back to its exact position in the source PDF.  Captions (Fig./Figure/
Table/شكل/جدول) are tagged as kind='caption' to keep them out of the body
alignment stream, per the project workflow.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

try:  # optional dependency
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover - exercised only without the extra
    fitz = None

_CAPTION_RE = re.compile(
    r"^\s*(fig(?:ure)?\.?\s*\d|table\s*\d|fig\w*\s*\.|شكل\s*\d|جدول\s*\d)",
    re.IGNORECASE,
)


def require_pymupdf() -> None:
    if fitz is None:
        raise SystemExit(
            "PyMuPDF is not installed. Install the optional extra:  pip install -e '.[pdf]'"
        )


def extract_blocks(pdf_path: str | Path) -> list[dict]:
    """Return text blocks: {page, bbox, text, kind} with 1-based pages."""
    require_pymupdf()
    blocks: list[dict] = []
    doc = fitz.open(str(pdf_path))
    try:
        for pno, page in enumerate(doc, start=1):
            for b in page.get_text("blocks") or []:
                x0, y0, x1, y1, text = b[0], b[1], b[2], b[3], (b[4] or "").strip()
                if not text:
                    continue
                kind = "caption" if _CAPTION_RE.match(text) else "body"
                blocks.append(
                    {"page": pno, "bbox": [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)],
                     "text": text, "kind": kind}
                )
    finally:
        doc.close()
    return blocks


def export_jsonl(blocks: list[dict], out_path: str | Path) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for b in blocks:
            fh.write(json.dumps(b, ensure_ascii=False) + "\n")
    return out
