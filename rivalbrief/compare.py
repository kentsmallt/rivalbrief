"""Compare your page profile against competitor profiles and draft battlecards."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .extract import PageProfile

STOP = set("""a an the and or but if then than to of in on at by for from with without into over under is are was were be been being
it its this that these those you your we our they their he she as so not no can will just more most all any each every also very
about up out do does did done get got make makes made use uses used using new now here there what which who whom whose how why
when where while because both either neither one two three via per vs built simple reviews pricing integrations""".split())


def keywords(p: PageProfile, top: int = 25) -> list[tuple[str, int]]:
    text = " ".join([p.headline, p.subheadline] + p.headings).lower()
    counts: dict[str, int] = {}
    for w in re.findall(r"[a-z][a-z0-9\-]{2,}", text):
        if w in STOP or len(w) < 3:
            continue
        counts[w] = counts.get(w, 0) + 1
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top]


def lowest_paid(p: PageProfile) -> float | None:
    paid = [pr.amount for pr in p.prices if pr.amount > 0 and pr.currency == "USD"]
    return min(paid) if paid else None


@dataclass
class Comparison:
    you: PageProfile
    competitors: list[PageProfile]
    rows: list[dict] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    advantages: list[str] = field(default_factory=list)
    shared_keywords: list[str] = field(default_factory=list)
    competitor_only_keywords: list[str] = field(default_factory=list)


def price_cell(p: PageProfile) -> str:
    lo = lowest_paid(p)
    bits = []
    if p.free_tier:
        bits.append("free tier")
    if lo is not None:
        bits.append(f"from ${lo:g}")
    else:
        other = sorted({pr.raw for pr in p.prices if pr.amount > 0})
        if other:
            bits.append(", ".join(other)[:60])
    return "; ".join(bits) or "no public price"


def compare(you: PageProfile, competitors: list[PageProfile]) -> Comparison:
    c = Comparison(you=you, competitors=competitors)
    everyone = [you] + competitors
    c.rows = [{
        "name": p.domain or p.url or ("you" if p is you else "competitor"),
        "headline": p.headline,
        "pricing": price_cell(p),
        "ctas": ", ".join(p.ctas[:3]) or "—",
        "social_proof": "yes" if p.social_proof else "no",
        "audiences": ", ".join(p.audiences[:3]) or "—",
        "integrations": ", ".join(p.integrations[:6]) or "—",
        "words": p.word_count,
    } for p in everyone]

    your_kw = {k for k, _ in keywords(you, 40)}
    comp_kw: dict[str, int] = {}
    for comp in competitors:
        for k, _ in keywords(comp, 40):
            comp_kw[k] = comp_kw.get(k, 0) + 1
    c.shared_keywords = sorted([k for k in comp_kw if k in your_kw])
    c.competitor_only_keywords = [k for k, n in sorted(comp_kw.items(), key=lambda kv: (-kv[1], kv[0])) if k not in your_kw][:15]

    your_lo = lowest_paid(you)
    comp_los = [x for x in (lowest_paid(p) for p in competitors) if x is not None]
    if comp_los:
        cheapest = min(comp_los)
        if your_lo is None:
            c.gaps.append(f"Competitors publish entry prices (lowest ${cheapest:g}); your page shows no public USD price. Add a visible price or a 'from $X' anchor.")
        elif your_lo > cheapest:
            c.gaps.append(f"Your lowest paid plan (${your_lo:g}) is above the cheapest competitor entry price (${cheapest:g}). Justify the premium on the page or add a lower tier.")
        elif your_lo < cheapest:
            c.advantages.append(f"Your entry price (${your_lo:g}) undercuts the cheapest competitor (${cheapest:g}). Say so explicitly near the CTA.")
    if not you.free_tier and any(p.free_tier for p in competitors):
        c.gaps.append("At least one competitor advertises a free tier or free trial; your page does not.")
    if you.free_tier and competitors and not all(p.free_tier for p in competitors):
        c.advantages.append("You advertise a free tier/trial while some competitors do not.")

    if not you.social_proof and any(p.social_proof for p in competitors):
        c.gaps.append("Competitors show social proof (customer counts, 'trusted by', ratings); your page shows none detected.")
    if you.social_proof and competitors and not any(p.social_proof for p in competitors):
        c.advantages.append("You show social proof that competitors on this list do not.")

    if not you.ctas:
        c.gaps.append("No clear call-to-action detected on your page (e.g. 'Get started', 'Start free trial').")

    if not you.audiences and any(p.audiences for p in competitors):
        c.gaps.append("Competitors name their target audience ('for ...'); your headline/subheadline does not.")

    your_int = set(you.integrations)
    comp_int: set[str] = set().union(*[set(p.integrations) for p in competitors]) if competitors else set()
    missing = sorted(comp_int - your_int)
    if missing:
        c.gaps.append("Integrations competitors mention but your page does not: " + ", ".join(missing[:8]) + ".")
    extra = sorted(your_int - comp_int)
    if extra and competitors:
        c.advantages.append("Integrations only you mention: " + ", ".join(extra[:8]) + ".")

    if competitors:
        avg_words = sum(p.word_count for p in competitors) / len(competitors)
        if avg_words > 0 and you.word_count < 0.5 * avg_words:
            c.gaps.append(f"Your page is much shorter ({you.word_count} words) than the competitor average ({avg_words:.0f}). Thin pages convert and rank worse.")
    return c


def battlecard(you: PageProfile, comp: PageProfile) -> dict:
    """Draft talking points for selling against one competitor."""
    wins: list[str] = []
    risks: list[str] = []
    ylo, clo = lowest_paid(you), lowest_paid(comp)
    if ylo is not None and clo is not None:
        if ylo < clo:
            wins.append(f"Lower entry price: ${ylo:g} vs ${clo:g}.")
        elif ylo > clo:
            risks.append(f"Higher entry price: ${ylo:g} vs ${clo:g}; lead with outcomes, not price.")
    if you.free_tier and not comp.free_tier:
        wins.append("You offer a free tier/trial; they do not advertise one.")
    if comp.free_tier and not you.free_tier:
        risks.append("They advertise a free tier/trial; offer a low-risk way to try yours.")
    only_you = sorted(set(you.integrations) - set(comp.integrations))
    if only_you:
        wins.append("Integrations they do not mention: " + ", ".join(only_you[:6]) + ".")
    only_them = sorted(set(comp.integrations) - set(you.integrations))
    if only_them:
        risks.append("Integrations they mention that you do not: " + ", ".join(only_them[:6]) + ".")
    if you.social_proof and not comp.social_proof:
        wins.append("You show social proof; their page does not.")
    if comp.social_proof and not you.social_proof:
        risks.append("They show social proof; add testimonials or usage numbers.")
    name = comp.domain or comp.url or "them"
    return {
        "competitor": name,
        "their_headline": comp.headline,
        "their_pricing": price_cell(comp),
        "why_you_win": wins or ["No automatic differentiator found; differentiate on workflow, support or niche fit."],
        "watch_outs": risks or ["No automatic risks found."],
        "discovery_questions": [
            f"What made you consider {name}?",
            "Which integration or workflow is non-negotiable for your team?",
            "How do you evaluate price versus time saved?",
        ],
    }
