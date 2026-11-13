"""Command-line interface: ortho-kts <command> …"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .extraction import export_jsonl, extract_blocks
from .export import export_pairs_csv, export_pairs_xlsx, export_terms_csv, export_tbx, export_tmx, export_xliff
from .pipeline import run_pilot
from .qa import export_report
from .storage import connect


def _cmd_pilot(args) -> int:
    summary = run_pilot(
        args.src, args.tgt, args.out,
        book_code=args.book_code,
        use_semantic=args.semantic,
        low_confidence=args.low_confidence,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def _cmd_align(args) -> int:
    from .pipeline import align_files

    summary = align_files(
        args.src, args.tgt, args.db,
        book_code=args.book_code,
        use_semantic=args.semantic,
        lexicon_csv=args.lexicon,
        low_confidence=args.low_confidence,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def _cmd_init_db(args) -> int:
    conn = connect(args.db)
    conn.close()
    print(f"schema ready: {args.db}")
    return 0


def _cmd_extract_pdf(args) -> int:
    blocks = extract_blocks(args.pdf)
    out = export_jsonl(blocks, args.out)
    print(f"{len(blocks)} blocks → {out}")
    return 0


def _cmd_terms(args) -> int:
    from .terminology import extract_terms, store_all
    from .pipeline import _quick_pairs

    conn = connect(args.db)
    pairs = _quick_pairs(conn)
    candidates = extract_terms(pairs, min_count=args.min_count, top_k=args.top_k)
    ids = store_all(conn, candidates)
    conflicts = _mark_conflicts(conn)
    print(f"candidates: {len(candidates)} → concepts stored/updated: {len(ids)}; BLOCKED conflicts: {len(conflicts)}")
    conn.close()
    return 0


def _mark_conflicts(conn):
    from .terminology import blocked_conflicts

    return blocked_conflicts(conn)


def _cmd_export(args) -> int:
    conn = connect(args.db)
    out = Path(args.out)
    made: list[str] = []
    fmts = [f.strip().lower() for f in args.format.split(",")]
    for fmt in fmts:
        if fmt == "tmx":
            made.append(str(export_tmx(conn, out / "memory.tmx", min_confidence=args.min_confidence)))
        elif fmt == "tbx":
            made.append(str(export_tbx(conn, out / "terminology.tbx")))
        elif fmt == "xliff":
            made.append(str(export_xliff(conn, out / "review.xliff")))
        elif fmt == "csv":
            made.append(str(export_pairs_csv(conn, out / "alignments.csv")))
            made.append(str(export_terms_csv(conn, out / "terms.csv")))
        elif fmt == "xlsx":
            made.append(str(export_pairs_xlsx(conn, out / "alignments.xlsx")))
        else:
            print(f"unknown format: {fmt}", file=sys.stderr)
    conn.close()
    for m in made:
        print(m)
    return 0


def _cmd_report(args) -> int:
    conn = connect(args.db)
    path = export_report(conn, args.out)
    conn.close()
    print(str(path))
    return 0


def _cmd_stats(args) -> int:
    conn = connect(args.db)
    stats = {
        "segments": conn.execute("SELECT COUNT(*) c FROM segments").fetchone()["c"],
        "alignments": conn.execute("SELECT COUNT(*) c FROM alignments").fetchone()["c"],
        "unproven": conn.execute("SELECT COUNT(*) c FROM alignments WHERE status='UNPROVEN'").fetchone()["c"],
        "proven": conn.execute("SELECT COUNT(*) c FROM alignments WHERE status='PROVEN'").fetchone()["c"],
        "blocked": conn.execute("SELECT COUNT(*) c FROM alignments WHERE status='BLOCKED'").fetchone()["c"],
        "concepts": conn.execute("SELECT COUNT(*) c FROM concepts").fetchone()["c"],
        "terms": conn.execute("SELECT COUNT(*) c FROM terms").fetchone()["c"],
        "open_flags": conn.execute("SELECT COUNT(*) c FROM qa_flags WHERE resolved=0").fetchone()["c"],
    }
    conn.close()
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


def _cmd_set_status(args) -> int:
    from .storage import set_status

    conn = connect(args.db)
    set_status(conn, args.entity, args.id, args.status.upper(), reviewer=args.reviewer)
    conn.close()
    print(f"{args.entity} {args.id} → {args.status.upper()}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ortho-kts", description="Orthopaedic Knowledge & Translation System")
    p.add_argument("--version", action="version", version=f"ortho-kts {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("pilot", help="full demo pipeline over two text files")
    sp.add_argument("--src", required=True, help="source (EN) text file")
    sp.add_argument("--tgt", required=True, help="target (AR) text file")
    sp.add_argument("--out", required=True, help="output directory")
    sp.add_argument("--book-code", default="SAMPLE")
    sp.add_argument("--semantic", action="store_true", help="use sentence-transformers if available")
    sp.add_argument("--low-confidence", type=float, default=0.45)
    sp.set_defaults(func=_cmd_pilot)

    sp = sub.add_parser("align", help="segment + align two text files into a DB")
    sp.add_argument("--src", required=True, help="source (EN) text file")
    sp.add_argument("--tgt", required=True, help="target (AR) text file")
    sp.add_argument("--db", required=True, help="SQLite database path (created if missing)")
    sp.add_argument("--book-code", default="SAMPLE")
    sp.add_argument("--semantic", action="store_true", help="use sentence-transformers if available")
    sp.add_argument("--lexicon", default=None, help="glossary CSV (en,ar) to power cross-lingual matching")
    sp.add_argument("--low-confidence", type=float, default=0.45)
    sp.set_defaults(func=_cmd_align)

    sp = sub.add_parser("init-db", help="create the unified schema")
    sp.add_argument("--db", required=True)
    sp.set_defaults(func=_cmd_init_db)

    sp = sub.add_parser("extract-pdf", help="PDF → JSONL blocks with bbox (requires [pdf] extra)")
    sp.add_argument("--pdf", required=True)
    sp.add_argument("--out", required=True)
    sp.set_defaults(func=_cmd_extract_pdf)

    sp = sub.add_parser("terms", help="extract & store terminology candidates")
    sp.add_argument("--db", required=True)
    sp.add_argument("--min-count", type=int, default=1)
    sp.add_argument("--top-k", type=int, default=25)
    sp.set_defaults(func=_cmd_terms)

    sp = sub.add_parser("export", help="export formats: tmx,tbx,xliff,csv,xlsx")
    sp.add_argument("--db", required=True)
    sp.add_argument("--format", required=True)
    sp.add_argument("--out", required=True)
    sp.add_argument("--min-confidence", type=float, default=0.3)
    sp.set_defaults(func=_cmd_export)

    sp = sub.add_parser("report", help="QA HTML report")
    sp.add_argument("--db", required=True)
    sp.add_argument("--out", required=True)
    sp.set_defaults(func=_cmd_report)

    sp = sub.add_parser("stats", help="database counters")
    sp.add_argument("--db", required=True)
    sp.set_defaults(func=_cmd_stats)

    sp = sub.add_parser("set-status", help="reviewer decision: PROVEN/UNPROVEN/BLOCKED")
    sp.add_argument("--db", required=True)
    sp.add_argument("--entity", choices=["alignment", "term", "concept"], required=True)
    sp.add_argument("--id", required=True)
    sp.add_argument("--status", choices=["proven", "unproven", "blocked"], required=True)
    sp.add_argument("--reviewer", default=None)
    sp.set_defaults(func=_cmd_set_status)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
