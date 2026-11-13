#!/usr/bin/env python3
"""Run the pilot pipeline on the bundled sample chapter (femoral head)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ortho_kts.pipeline import run_pilot  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out" / "pilot"
    summary = run_pilot(
        ROOT / "data" / "samples" / "femoral_head_en.txt",
        ROOT / "data" / "samples" / "femoral_head_ar.txt",
        out,
        book_code="SAMPLE",
    )
    import json

    print(json.dumps(summary, ensure_ascii=False, indent=2))
