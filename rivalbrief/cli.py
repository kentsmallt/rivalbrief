"""rivalbrief command line interface.

Examples:
  rivalbrief compare --you https://your.app --them https://competitor1.com --them https://competitor2.com/pricing
  rivalbrief compare --you-file samples/you.md --them-file samples/comp_a.md --out report
  rivalbrief profile https://competitor.com
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .compare import compare
from .extract import PageProfile, profile_markdown
from .fetch import FetchError, fetch_markdown
from .report import to_csv, to_html, to_json, to_markdown


def _load(url: str | None, file: str | None) -> PageProfile:
    if file:
        md = Path(file).read_text(encoding="utf-8")
        src = url or ""
        return profile_markdown(md, url=src, fetched_via=f"local file {file}")
    assert url
    res = fetch_markdown(url)
    return profile_markdown(res.markdown, url=res.url, fetched_via=res.via)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rivalbrief", description="Competitor positioning & pricing briefs from public web pages via Context.dev.")
    ap.add_argument("--version", action="version", version=f"rivalbrief {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("compare", help="compare your page with one or more competitors")
    c.add_argument("--you", help="your page URL")
    c.add_argument("--you-file", help="Markdown file of your page (offline / saved Context.dev output)")
    c.add_argument("--them", action="append", default=[], help="competitor URL (repeatable)")
    c.add_argument("--them-file", action="append", default=[], help="competitor Markdown file (repeatable; pair with --them-url for labeling)")
    c.add_argument("--them-url", action="append", default=[], help="label URL for the matching --them-file")
    c.add_argument("--out", default="rivalbrief-report", help="output path prefix (default: rivalbrief-report)")
    c.add_argument("--formats", default="md,html,json,csv", help="comma list of md,html,json,csv")

    p = sub.add_parser("profile", help="extract a single page profile as JSON")
    p.add_argument("url", nargs="?")
    p.add_argument("--file", help="Markdown file instead of URL")

    a = ap.parse_args(argv)
    try:
        if a.cmd == "profile":
            if not a.url and not a.file:
                ap.error("profile needs a URL or --file")
            prof = _load(a.url, a.file)
            print(json.dumps(prof.to_dict(), indent=2, ensure_ascii=False))
            return 0

        if not a.you and not a.you_file:
            ap.error("compare needs --you URL or --you-file")
        if not a.them and not a.them_file:
            ap.error("compare needs at least one --them URL or --them-file")
        you = _load(a.you, a.you_file)
        comps = [_load(u, None) for u in a.them]
        for i, f in enumerate(a.them_file):
            label = a.them_url[i] if i < len(a.them_url) else None
            comps.append(_load(label, f))
        comp = compare(you, comps)
        fmts = [x.strip() for x in a.formats.split(",") if x.strip()]
        writers = {"md": to_markdown, "html": to_html, "json": to_json, "csv": to_csv}
        written = []
        for f in fmts:
            if f not in writers:
                ap.error(f"unknown format {f}")
            path = Path(f"{a.out}.{f}")
            path.write_text(writers[f](comp), encoding="utf-8")
            written.append(str(path))
        print(f"Compared your page with {len(comps)} competitor(s).")
        print(f"Gaps found: {len(comp.gaps)} · Advantages: {len(comp.advantages)}")
        for g in comp.gaps:
            print(f"  GAP: {g}")
        print("Wrote: " + ", ".join(written))
        return 0
    except FetchError as e:
        print(f"rivalbrief: fetch failed: {e}", file=sys.stderr)
        if e.code == "KEYLESS_LIMIT_REACHED":
            print("rivalbrief: the shared keyless quota is exhausted. Set CONTEXT_DEV_API_KEY (free key: https://www.context.dev/signup) or use --*-file with saved Markdown.", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"rivalbrief: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
