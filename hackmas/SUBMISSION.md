# Hackmas 2026 (Context.dev) — RivalBrief submission package

**Contest:** Hackmas 2026 by Context.dev — https://hackmas.dev/ · Leaderboard: https://hackmas.dev/leaderboard/
**Window:** Dec 20, 2026 10:00 PT → Jan 20, 2027 10:00 PT (**Jan 21, 2027 02:00 Taipei**)
**Prize pool:** $70,000 cash, top 15 by **verified contest profit** (1st $22,000 · 2nd $12,000 · 3rd $8,000 … 15th $1,000)
**Leaderboard snapshot (2026-12-25 ~02:00 Taipei):** only 3 listed products show any revenue; leader “Blinkproof” $230.12, then $10.00 and $8.54. Most listed entries show $0.

## Eligibility check (from official rules on hackmas.dev)
- Free to enter; solo or teams up to 3. ✅
- Must use Context.dev somewhere in the product. ✅ RivalBrief reads every page through Context.dev (`r.context.dev` keyless reader in web + CLI; `api.context.dev/v1/web/scrape` when `CONTEXT_DEV_API_KEY` is set).
- Product must be **new**: any work on the submitted product or revenue from it before Dec 20, 2026 10:00 PT disqualifies. ✅ RivalBrief was created 2026-12-25 (first commit in the new repo `kentsmallt/rivalbrief`).
- Must **enter and accept the rules before you start building** — see “Timing risk” below.
- Sales: only completed customer payments during the contest count; no self-purchases, test payments, prior launches.
- Verification: add TrustMRR link on the leaderboard (“Edit your product”); keep a separate product ID/checkout link; export transactions (order IDs, dates, currency, amounts, refunds, chargebacks, fees) plus marketing/delivery costs.

## Product
| Field | Value |
|---|---|
| Name | RivalBrief — Competitor Positioning & Pricing Briefs |
| Live web app | https://kentsmallt.github.io/rivalbrief/ (HTTP 200 verified) |
| Public repo (MIT) | https://github.com/kentsmallt/rivalbrief |
| Demo video | `demo/rivalbrief_demo_1080p.mp4` (36 s, 1920×1080, −14.8 LUFS, TP −5.3 dBFS) |
| One-liner | Paste your URL + up to 3 competitor URLs → snapshot of pricing/CTAs/social proof, gaps to fix, advantages, and a sales battlecard per competitor. |
| Target buyers | Indie SaaS founders, product marketers, sales teams, agencies doing competitor research |
| Tests | `python -m unittest discover -s tests` → 26/26 OK · `node --test tests/*.test.mjs` → 3/3 pass (incl. Python↔JS parity) |

## Suggested leaderboard / product fields (copy-paste)
- **Product name:** RivalBrief
- **Product URL:** https://kentsmallt.github.io/rivalbrief/
- **Repository:** https://github.com/kentsmallt/rivalbrief
- **Description:** RivalBrief turns your landing page and your competitors' pages into a competitor brief: pricing, CTAs, social proof, positioning gaps, advantages and sales battlecards. Every page is read as clean Markdown through Context.dev (keyless reader or API key); the analysis is deterministic and runs in the browser or via the open-source CLI.
- **How Context.dev is used:** fetches each URL as rendered Markdown via Context.dev's reader shortcut `https://r.context.dev/<url>` (web app + CLI keyless mode) or the Context.dev scrape API `POST https://api.context.dev/v1/web/scrape` with a free API key.
- **TrustMRR link:** add after a payment provider is connected (requires a paid product + TrustMRR setup).

## Browser steps for entry (needs signed-in browser; not done by executor)
1. Open https://hackmas.dev/ → sign up / enter (free) → accept rules. Use the account/email the user chooses.
2. Build was already done on 2026-12-25; if the rules are enforced strictly as “enter before building”, note the timing risk below.
3. On https://hackmas.dev/leaderboard/ → “Edit your product” → product URL https://kentsmallt.github.io/rivalbrief/ (+ TrustMRR link once sales exist).

## Monetization plan (needed to rank: prizes depend on verified profit)
1. Keep the web app + CLI free (distribution + proof).
2. Paid tier idea: “RivalBrief Pro” — batch competitor sets, scheduled weekly re-checks with change diffs, white-label PDF/HTML reports for agencies. Fixed price (e.g. $19 starter / $49 pro), sold through our existing store once the user approves listing/payment setup.
3. Distribution: DEV.to article “Automate competitor pricing research with Context.dev”, README, GitHub Pages SEO title, and Hackmas build-in-public posts (posting requires the usual channel owner).

## Timing risk (honest)
The rules say to enter and accept the rules **before** you start building. RivalBrief was built 2026-12-25 without a Hackmas entry having been made. If organizers enforce this strictly, the entry could be disqualified; if not enforced, the product still qualifies as new (created after Dec 20). Enter as soon as possible.

## Live-fetch status at build time
Context.dev's shared keyless daily quota was exhausted from this box on 2026-12-25 ~02:00 Taipei (HTTP 429 `KEYLESS_LIMIT_REACHED`, resets 00:00 UTC = 08:00 Taipei). The web app shows this message and offers the offline “Paste Markdown” mode; the CLI supports `CONTEXT_DEV_API_KEY` or `--*-file`. Offline sample mode verified end-to-end in headless Chrome with no JS errors.
