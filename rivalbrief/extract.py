"""Deterministic extraction of positioning signals from page Markdown.

Everything here is rule-based (regex + keyword scoring). No LLM calls, no network,
so results are reproducible and unit-testable. Input is Markdown as returned by
Context.dev's reader/scrape endpoints (or any Markdown file).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from typing import Iterable
from urllib.parse import urlparse

CTA_WORDS = [
    "get started", "start free", "start for free", "try free", "try for free", "free trial",
    "sign up", "signup", "book a demo", "request a demo", "get a demo", "schedule a demo",
    "buy now", "subscribe", "download", "contact sales", "talk to sales", "join", "install",
    "start building", "get the app", "claim", "upgrade", "add to cart", "shop now",
]

PRICE_RE = re.compile(
    r"(?:(?P<sym>US\$|\$|€|£|NT\$|¥)\s?(?P<amt1>\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)"
    r"|(?P<amt2>\d+(?:\.\d{1,2})?)\s?(?P<cur>USD|EUR|GBP|TWD))"
    r"(?:\s?(?:/|per\s)\s?(?P<period>mo|month|monthly|yr|year|yearly|annual|annually|user|seat|week|day|credit|request|1k|1,000|page|pages))?",
    re.I,
)
FREE_RE = re.compile(r"\b(free forever|free plan|free tier|\$0\b|free trial|start free|free for)\b", re.I)
LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
IMG_RE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
SOCIAL_PROOF_RE = re.compile(
    r"(\b\d[\d,.]*\s?(?:k|m|\+)?\s+(?:customers|users|teams|companies|developers|downloads|stars|reviews|businesses|creators)\b"
    r"|\btrusted by\b|\bloved by\b|\bused by\b|\brated\s+\d(?:\.\d)?\b|\b\d(?:\.\d)?\s*/\s*5\b|\bg2\b|\bproduct hunt\b)",
    re.I,
)
INTEGRATION_HINTS = [
    "slack", "zapier", "notion", "github", "google", "stripe", "salesforce", "hubspot", "discord",
    "shopify", "wordpress", "figma", "jira", "linear", "vercel", "aws", "openai", "anthropic",
    "mcp", "api", "webhook", "chrome", "vscode", "telegram", "microsoft", "excel", "airtable",
]

AUDIENCE_PATTERNS = [
    (re.compile(r"\bfor\s+([a-z][a-z\s,&/-]{2,60}?)(?:[.,;:!?]|\s+(?:that|who|to|with|and)\b|$)", re.I), 1),
    (re.compile(r"\bbuilt\s+for\s+([a-z][a-z\s,&/-]{2,60}?)(?:[.,;:!?]|$)", re.I), 1),
]


@dataclass
class Price:
    raw: str
    amount: float
    currency: str
    period: str | None = None
    context: str = ""


@dataclass
class PageProfile:
    url: str = ""
    domain: str = ""
    title: str = ""
    headline: str = ""
    subheadline: str = ""
    headings: list[str] = field(default_factory=list)
    ctas: list[str] = field(default_factory=list)
    prices: list[Price] = field(default_factory=list)
    free_tier: bool = False
    social_proof: list[str] = field(default_factory=list)
    integrations: list[str] = field(default_factory=list)
    audiences: list[str] = field(default_factory=list)
    word_count: int = 0
    links_internal: int = 0
    links_external: int = 0
    fetched_via: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def _clean_inline(text: str) -> str:
    text = IMG_RE.sub("", text)
    text = LINK_RE.sub(lambda m: m.group(1), text)
    text = text.replace("<", " ").replace(">", " ")
    text = re.sub(r"[*_\`|]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _currency(sym: str | None, cur: str | None) -> str:
    if cur:
        return cur.upper()
    return {"$": "USD", "US$": "USD", "€": "EUR", "£": "GBP", "NT$": "TWD", "¥": "JPY"}.get(sym or "$", "USD")


def extract_prices(text: str) -> list[Price]:
    out: list[Price] = []
    seen: set[str] = set()
    for m in PRICE_RE.finditer(text):
        amt = m.group("amt1") or m.group("amt2")
        try:
            value = float(amt.replace(",", ""))
        except (TypeError, ValueError):
            continue
        # ignore obvious non-prices like years "$2026"? keep; ignore huge ids
        if value > 1_000_000:
            continue
        raw = m.group(0).strip()
        period = (m.group("period") or "").lower() or None
        key = f"{value}|{_currency(m.group('sym'), m.group('cur'))}|{period}"
        if key in seen:
            continue
        seen.add(key)
        start = max(0, m.start() - 60)
        ctx = _clean_inline(text[start:m.end() + 40])
        out.append(Price(raw=raw, amount=value, currency=_currency(m.group("sym"), m.group("cur")), period=period, context=ctx))
    return out


def _norm_cta(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower().rstrip(" →>!.›»"))


def extract_ctas(markdown: str) -> list[str]:
    found: list[str] = []
    # link texts and button-like bold texts
    candidates = [m.group(1) for m in LINK_RE.finditer(markdown)]
    candidates += re.findall(r"\*\*([^*\n]{2,40})\*\*", markdown)
    for line in markdown.splitlines():
        s = _clean_inline(line)
        if 2 <= len(s) <= 32:
            candidates.append(s)
    link_texts = {_norm_cta(_clean_inline(m.group(1))) for m in LINK_RE.finditer(markdown)}
    for c in candidates:
        n = _norm_cta(_clean_inline(c))
        if not n or len(n) > 40:
            continue
        # drop a whole line that merely concatenates several link labels ("Start free trial Book a demo")
        contained = [lt for lt in link_texts if lt and lt != n and lt in n]
        if len(contained) >= 2 or (contained and n not in link_texts and len(contained) == 1 and len(n) > len(contained[0]) + 3):
            continue
        if any(n == w or n.startswith(w + " ") or n.endswith(" " + w) or (w in n and len(n) <= len(w) + 14) for w in CTA_WORDS):
            label = _clean_inline(c).strip(" →>›»")
            if label and label.lower() not in [f.lower() for f in found]:
                found.append(label)
    return found[:12]


def _domain(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""


def profile_markdown(markdown: str, url: str = "", fetched_via: str = "") -> PageProfile:
    p = PageProfile(url=url, domain=_domain(url), fetched_via=fetched_via)
    lines = markdown.splitlines()
    headings: list[tuple[int, str]] = []
    paragraphs: list[str] = []
    in_code = False
    for raw in lines:
        if raw.strip().startswith("`" * 3):
            in_code = not in_code
            continue
        if in_code:
            continue
        h = HEADING_RE.match(raw.strip())
        if h:
            headings.append((len(h.group(1)), _clean_inline(h.group(2))))
            continue
        s = raw.strip()
        if s and not s.startswith(("|", "---", "===")):
            c = _clean_inline(s.lstrip("-*+ ").strip())
            if c:
                paragraphs.append(c)

    p.headings = [h for _, h in headings][:40]
    # headline: first h1, else first heading, else first paragraph
    h1 = next((h for lvl, h in headings if lvl == 1), None)
    p.headline = h1 or (headings[0][1] if headings else (paragraphs[0] if paragraphs else ""))
    # title: prefer a markdown title comment-free first heading
    p.title = p.headline
    # subheadline: first sentence-like paragraph after headline that isn't a nav item
    for para in paragraphs:
        if para == p.headline or len(para) < 25:
            continue
        if len(para.split()) < 4:
            continue
        p.subheadline = para[:280]
        break

    kept, in_code = [], False
    for l in lines:
        if l.strip().startswith("`" * 3):
            in_code = not in_code
            continue
        if not in_code:
            kept.append(l)
    plain = "\n".join(_clean_inline(l) for l in kept)
    p.word_count = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", plain))
    p.ctas = extract_ctas(markdown)
    p.prices = extract_prices(plain)
    p.free_tier = bool(FREE_RE.search(plain)) or any(pr.amount == 0 for pr in p.prices)

    sp: list[str] = []
    for m in SOCIAL_PROOF_RE.finditer(plain):
        s = m.group(0).strip()
        # capture a little context around the match for readability
        ls = plain.rfind("\n", 0, m.start()) + 1
        le = plain.find("\n", m.end())
        le = len(plain) if le == -1 else le
        ctx = plain[ls:le].strip()[:140]
        if ctx and ctx not in sp:
            sp.append(ctx)
    p.social_proof = sp[:8]

    low = plain.lower()
    p.integrations = [w for w in INTEGRATION_HINTS if re.search(r"\b" + re.escape(w) + r"\b", low)]

    aud: list[str] = []
    for src in [p.headline, p.subheadline] + p.headings[:12]:
        for rx, gi in AUDIENCE_PATTERNS:
            for m in rx.finditer(src or ""):
                a = m.group(gi).strip(" ,").lower()
                if 2 < len(a) < 60 and a not in aud and not a.startswith(("free", "a limited")):
                    aud.append(a)
    p.audiences = aud[:6]

    dom = p.domain
    for m in LINK_RE.finditer(markdown):
        href = m.group(2)
        if href.startswith(("#", "mailto:", "tel:")):
            continue
        hd = _domain(href)
        if not hd or not dom or hd == dom or hd.endswith("." + dom):
            p.links_internal += 1
        else:
            p.links_external += 1
    return p


def pricing_summary(p: PageProfile) -> str:
    paid = [pr for pr in p.prices if pr.amount > 0]
    if not paid and not p.free_tier:
        return "No public prices detected on this page"
    parts = []
    if p.free_tier:
        parts.append("free tier/trial mentioned")
    if paid:
        lo = min(paid, key=lambda x: x.amount)
        hi = max(paid, key=lambda x: x.amount)
        fmt = lambda pr: f"{pr.raw}"
        parts.append(f"lowest paid {fmt(lo)}" + (f", highest listed {fmt(hi)}" if hi is not lo else ""))
    return "; ".join(parts)
