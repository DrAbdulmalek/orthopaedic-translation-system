"""QA report generator — self-contained RTL HTML for human review.

The report summarizes alignment health: type/status distributions, confidence
bins, suspected omissions/additions and BLOCKED concepts — the working queue
for the reviewer (doctor).  It never decides anything by itself: low-trust
items stay UNPROVEN until a human upgrades or blocks them.
"""

from __future__ import annotations

import html
from pathlib import Path

from ..storage.db import fetch_aligned_pairs

_CSS = """
:root { --ink:#1a2332; --muted:#5a6a7e; --line:#dde4ec; --bg:#f6f8fb; --card:#fff; }
* { box-sizing: border-box; }
body { font-family: "Noto Naskh Arabic", "Noto Sans Arabic", Tahoma, sans-serif;
       color: var(--ink); background: var(--bg); margin: 0; padding: 2rem; }
h1 { font-size: 1.4rem; } h2 { font-size: 1.1rem; margin-top: 2rem; }
.cards { display: flex; gap: 1rem; flex-wrap: wrap; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 10px;
        padding: 1rem 1.4rem; min-width: 9rem; }
.card .num { font-size: 1.6rem; font-weight: 700; }
.card .lbl { color: var(--muted); font-size: .85rem; }
table { border-collapse: collapse; width: 100%; background: var(--card);
        border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }
th, td { padding: .5rem .7rem; border-bottom: 1px solid var(--line);
         text-align: right; font-size: .9rem; vertical-align: top; }
th { background: #eef2f8; }
tr.unaligned td { background: #fff4f4; }
.badge { display: inline-block; padding: .1rem .55rem; border-radius: 999px;
         font-size: .75rem; font-weight: 600; }
.b-proven { background: #e3f7e8; color: #1c7c38; }
.b-unproven { background: #fff3d6; color: #946800; }
.b-blocked { background: #fde3e3; color: #b3261e; }
.bar { height: .7rem; background: #eef2f8; border-radius: 4px; overflow: hidden; }
.bar i { display: block; height: 100%; background: #4c7df0; }
.muted { color: var(--muted); font-size: .85rem; }
"""

_BADGE = {"PROVEN": "b-proven", "UNPROVEN": "b-unproven", "BLOCKED": "b-blocked"}


def _esc(t: str, limit: int = 220) -> str:
    t = html.escape((t or "").replace("\n", " "))
    return t if len(t) <= limit else t[: limit - 1] + "…"


def build_report(conn, title: str = "Ortho-KTS — تقرير ضمان الجودة") -> str:
    pairs = fetch_aligned_pairs(conn)
    total = len(pairs)
    n_conf = sum(1 for p in pairs if not p["align_type"].startswith("UNALIGNED"))
    flags = list(
        conn.execute(
            """SELECT f.flag_type, COUNT(*) AS n FROM qa_flags f
               WHERE f.resolved = 0 GROUP BY f.flag_type"""
        )
    )
    status_counts = {"PROVEN": 0, "UNPROVEN": 0, "BLOCKED": 0}
    for p in pairs:
        status_counts[p["status"]] = status_counts.get(p["status"], 0) + 1

    bins = [(0.0, 0.4), (0.4, 0.6), (0.6, 0.75), (0.75, 0.9), (0.9, 1.01)]
    bin_counts = [0] * len(bins)
    for p in pairs:
        if p["align_type"].startswith("UNALIGNED"):
            continue
        for i, (lo, hi) in enumerate(bins):
            if lo <= p["confidence"] < hi:
                bin_counts[i] += 1
                break

    out = [
        "<!DOCTYPE html>\n<html lang=\"ar\" dir=\"rtl\">\n<head><meta charset=\"utf-8\">",
        f"<title>{_esc(title)}</title><style>{_CSS}</style></head>\n<body>",
        f"<h1>{_esc(title)}</h1>",
        '<p class="muted">تقرير محلي — لا يُرسل أي محتوى إلى الخارج. حالة كل بند تُدار يدوياً عبر الواجهة أو أوامر SQL/CLI.</p>',
        '<div class="cards">',
        f'<div class="card"><div class="num">{total}</div><div class="lbl">إجمالي المحاذات</div></div>',
        f'<div class="card"><div class="num">{n_conf}</div><div class="lbl">محاذات مقيمة</div></div>',
        f'<div class="card"><div class="num">{status_counts["UNPROVEN"]}</div><div class="lbl">UNPROVEN</div></div>',
        f'<div class="card"><div class="num">{status_counts["PROVEN"]}</div><div class="lbl">PROVEN</div></div>',
        f'<div class="card"><div class="num">{status_counts["BLOCKED"]}</div><div class="lbl">BLOCKED</div></div>',
        "</div>",
        "<h2>توزيع درجات الثقة</h2><table><tr><th>النطاق</th><th>العدد</th><th></th></tr>",
    ]
    max_c = max(bin_counts) or 1
    for (lo, hi), c in zip(bins, bin_counts):
        out.append(
            f"<tr><td>{lo:.2f} – {hi:.2f}</td><td>{c}</td>"
            f'<td><div class="bar"><i style="width:{100 * c // max_c}%"></i></div></td></tr>'
        )
    out.append("</table>")

    out.append("<h2>أعلام التدقيق المفتوحة</h2>")
    if flags:
        out.append("<table><tr><th>النوع</th><th>العدد</th></tr>")
        for f in flags:
            out.append(f"<tr><td>{_esc(f['flag_type'])}</td><td>{f['n']}</td></tr>")
        out.append("</table>")
    else:
        out.append('<p class="muted">لا أعلام مفتوحة.</p>')

    out.append("<h2>المحاذات (مرتبة تصاعدياً بالثقة — راجع الأضعف أولاً)</h2>")
    out.append('<table><tr><th>#</th><th>النوع</th><th>الثقة</th><th>الحالة</th><th>المصدر (EN)</th><th>الهدف (AR)</th></tr>')
    for p in sorted(pairs, key=lambda x: x["confidence"]):
        cls = ' class="unaligned"' if p["align_type"].startswith("UNALIGNED") else ""
        badge = _BADGE.get(p["status"], "b-unproven")
        out.append(
            f"<tr{cls}><td>A-{p['alignment_id']}</td><td>{_esc(p['align_type'])}</td>"
            f"<td>{p['confidence']:.2f}</td>"
            f"<td><span class='badge {badge}'>{p['status']}</span></td>"
            f"<td dir='ltr'>{_esc(' '.join(s['text'] for s in p['src']))}</td>"
            f"<td>{_esc(' '.join(t['text'] for t in p['tgt']))}</td></tr>"
        )
    out.append("</table>")

    out.append("<h2>مفاهيم BLOCKED (تعارضات مترادفات عربية)</h2>")
    conflicts = list(
        conn.execute(
            """SELECT c.concept_id, c.subject_field, GROUP_CONCAT(t.term_text, ' · ') AS variants
               FROM concepts c JOIN terms t ON t.concept_id = c.concept_id AND t.lang='ar'
               WHERE c.status = 'BLOCKED' GROUP BY c.concept_id"""
        )
    )
    if conflicts:
        out.append("<table><tr><th>المفهوم</th><th>المجال</th><th>المترادفات العربية</th></tr>")
        for c in conflicts:
            out.append(f"<tr><td>{_esc(c['concept_id'])}</td><td>{_esc(c['subject_field'] or '—')}</td><td>{_esc(c['variants'])}</td></tr>")
        out.append("</table>")
    else:
        out.append('<p class="muted">لا تعارضات مصنفة BLOCKED.</p>')

    out.append("</body></html>")
    return "\n".join(out)


def export_report(conn, out_path: str | Path) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_report(conn), encoding="utf-8")
    return out
