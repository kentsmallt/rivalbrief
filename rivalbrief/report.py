"""Render comparison results as Markdown, JSON, CSV and standalone HTML."""
from __future__ import annotations

import csv
import html
import io
import json
from datetime import datetime, timezone

from .compare import Comparison, battlecard
from .extract import PageProfile, pricing_summary


def _esc_cell(s: object) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def profile_section(p: PageProfile, label: str) -> list[str]:
    out = [f"### {label}: {p.domain or p.url or 'page'}", ""]
    out.append(f"- **Headline:** {p.headline or '—'}")
    if p.subheadline:
        out.append(f"- **Subheadline:** {p.subheadline}")
    out.append(f"- **Pricing:** {pricing_summary(p)}")
    out.append(f"- **CTAs:** {', '.join(p.ctas) or '—'}")
    out.append(f"- **Audience signals:** {', '.join(p.audiences) or '—'}")
    out.append(f"- **Integrations mentioned:** {', '.join(p.integrations) or '—'}")
    out.append(f"- **Words:** {p.word_count} · **Links:** {p.links_internal} internal / {p.links_external} external")
    if p.social_proof:
        out.append("- **Social proof:**")
        out += [f"  - {s}" for s in p.social_proof[:4]]
    if p.prices:
        out.append("- **Prices found:** " + ", ".join(pr.raw for pr in p.prices[:10]))
    if p.fetched_via:
        out.append(f"- **Source:** {p.fetched_via}")
    out.append("")
    return out


def to_markdown(c: Comparison, generated_at: str | None = None) -> str:
    ts = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    L: list[str] = ["# RivalBrief — Competitor Positioning & Pricing Report", "", f"_Generated {ts} · pages read via Context.dev · extraction is rule-based and reproducible._", ""]
    L += ["## Snapshot", "", "| Page | Headline | Pricing | Top CTAs | Social proof | Audience | Integrations | Words |", "|---|---|---|---|---|---|---|---:|"]
    for i, r in enumerate(c.rows):
        name = ("**YOU** · " if i == 0 else "") + r["name"]
        L.append("| " + " | ".join(_esc_cell(x) for x in [name, r["headline"], r["pricing"], r["ctas"], r["social_proof"], r["audiences"], r["integrations"], r["words"]]) + " |")
    L += ["", "## Gaps to fix on your page", ""]
    L += [f"{i}. {g}" for i, g in enumerate(c.gaps, 1)] or ["No automatic gaps detected."]
    L += ["", "## Your advantages to emphasize", ""]
    L += [f"- {a}" for a in c.advantages] or ["No automatic advantages detected; look at workflow and niche fit."]
    L += ["", "## Messaging keywords", ""]
    L.append("- **Shared with competitors:** " + (", ".join(c.shared_keywords) or "—"))
    L.append("- **Competitors use, you don't:** " + (", ".join(c.competitor_only_keywords) or "—"))
    L += ["", "## Battlecards", ""]
    for comp in c.competitors:
        b = battlecard(c.you, comp)
        L += [f"### vs {b['competitor']}", "", f"- **Their headline:** {b['their_headline'] or '—'}", f"- **Their pricing:** {b['their_pricing']}", "- **Why you win:**"]
        L += [f"  - {w}" for w in b["why_you_win"]]
        L.append("- **Watch-outs:**")
        L += [f"  - {w}" for w in b["watch_outs"]]
        L.append("- **Discovery questions:**")
        L += [f"  - {q}" for q in b["discovery_questions"]]
        L.append("")
    L += ["## Page details", ""]
    L += profile_section(c.you, "You")
    for comp in c.competitors:
        L += profile_section(comp, "Competitor")
    L += ["---", "", "_RivalBrief is a research aid. Verify prices and claims on the live pages before using them in sales material._", ""]
    return "\n".join(L)


def to_json(c: Comparison) -> str:
    return json.dumps({
        "you": c.you.to_dict(),
        "competitors": [p.to_dict() for p in c.competitors],
        "rows": c.rows,
        "gaps": c.gaps,
        "advantages": c.advantages,
        "shared_keywords": c.shared_keywords,
        "competitor_only_keywords": c.competitor_only_keywords,
        "battlecards": [battlecard(c.you, p) for p in c.competitors],
    }, indent=2, ensure_ascii=False)


def to_csv(c: Comparison) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    cols = ["name", "headline", "pricing", "ctas", "social_proof", "audiences", "integrations", "words"]
    w.writerow(["role"] + cols)
    for i, r in enumerate(c.rows):
        w.writerow(["you" if i == 0 else "competitor"] + [r[k] for k in cols])
    return buf.getvalue()


def _md_to_html(md: str) -> str:
    """Tiny Markdown subset renderer (headings, lists, tables, hr, bold/italic). Escapes HTML."""
    import re
    out: list[str] = []
    lines = md.splitlines()
    i = 0
    list_stack: list[str] = []

    def inline(s: str) -> str:
        s = html.escape(s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w_])_(.+?)_(?![\w_])", r"<em>\1</em>", s)
        return s

    def close_lists(to_level: int = 0) -> None:
        while len(list_stack) > to_level:
            out.append("</ul>")
            list_stack.pop()

    while i < len(lines):
        line = lines[i]
        if line.startswith("|"):
            close_lists()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            out.append("<table>")
            for j, r in enumerate(rows):
                cells = [x.strip() for x in r.strip().strip("|").split("|")]
                if j == 1 and all(re.fullmatch(r":?-+:?", x.replace(" ", "")) for x in cells):
                    continue
                tag = "th" if j == 0 else "td"
                out.append("<tr>" + "".join(f"<{tag}>{inline(x)}</{tag}>" for x in cells) + "</tr>")
            out.append("</table>")
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            close_lists()
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
        elif line.strip() == "---":
            close_lists()
            out.append("<hr>")
        elif re.match(r"^\s*[-*]\s+", line) or re.match(r"^\s*\d+\.\s+", line):
            indent = len(line) - len(line.lstrip())
            level = 2 if indent >= 2 else 1
            while len(list_stack) < level:
                out.append("<ul>")
                list_stack.append("ul")
            close_lists(level)
            item = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", line)
            out.append(f"<li>{inline(item)}</li>")
        elif line.strip() == "":
            close_lists()
        else:
            close_lists()
            out.append(f"<p>{inline(line)}</p>")
        i += 1
    close_lists()
    return "\n".join(out)


HTML_CSS = """body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:1040px;margin:2rem auto;padding:0 1rem;color:#1d2330;line-height:1.55}
h1{border-bottom:3px solid #4f46e5;padding-bottom:.3rem}h2{margin-top:2rem;color:#312e81}h3{color:#4338ca}
table{border-collapse:collapse;width:100%;font-size:.92rem}th,td{border:1px solid #d8dbe6;padding:.45rem .6rem;vertical-align:top}th{background:#eef2ff;text-align:left}
li{margin:.15rem 0}hr{border:0;border-top:1px solid #ddd;margin:2rem 0}"""


def to_html(c: Comparison, generated_at: str | None = None) -> str:
    body = _md_to_html(to_markdown(c, generated_at))
    return f"<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>RivalBrief report</title><style>{HTML_CSS}</style></head><body>\n{body}\n</body></html>\n"
