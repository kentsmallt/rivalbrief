# RivalBrief

**Competitor positioning & pricing briefs from public web pages, read through [Context.dev](https://www.context.dev).**

Give RivalBrief your landing page and up to a few competitor pages. It returns a snapshot table (headline, pricing, CTAs, social proof, audience, integrations), a list of concrete **gaps to fix on your page**, **advantages to emphasize**, keyword differences, and a **sales battlecard per competitor**. Output: Markdown, HTML, JSON and CSV.

- 🌐 **Web app (no install):** https://kentsmallt.github.io/rivalbrief/
- 🐍 **CLI:** `python -m rivalbrief compare --you … --them …`
- 🔌 Zero runtime dependencies (Python standard library only)
- ✅ 26 Python tests + 3 Node tests, including a Python↔JavaScript parity check

![RivalBrief web app](qa/screenshot.png)

## Quick start (CLI)

```bash
git clone https://github.com/kentsmallt/rivalbrief && cd rivalbrief

# Live mode: pages are read via Context.dev's keyless reader (shared daily quota)
python -m rivalbrief compare \
  --you https://yourproduct.com \
  --them https://competitor-one.com \
  --them https://competitor-two.com/pricing \
  --out rivalbrief-report

# Higher limits: use a free Context.dev API key (1,000 free credits, no card)
export CONTEXT_DEV_API_KEY=...   # never commit keys

# Offline mode: analyse Markdown you already saved (e.g. Context.dev output)
python -m rivalbrief compare --you-file samples/you.md --you https://tasklane.example \
  --them-file samples/comp_a.md --them-url https://flowboard.example \
  --them-file samples/comp_b.md --them-url https://kanvana.example

# One page profile as JSON
python -m rivalbrief profile https://competitor-one.com
```

Outputs: `rivalbrief-report.md`, `.html`, `.json`, `.csv`.

## How Context.dev is used

| Mode | Endpoint | Key |
|---|---|---|
| Keyless reader | `GET https://r.context.dev/<url>` | none (shared daily quota per IP) |
| API key | `POST https://api.context.dev/v1/web/scrape` with `formats.markdown=true`, `sharedParams.mainContentOnly=true` | `CONTEXT_DEV_API_KEY` |
| Web app | `fetch("https://r.context.dev/" + url)` from the browser | none |

If the keyless quota is exhausted, RivalBrief reports `KEYLESS_LIMIT_REACHED` and suggests the API key or offline file mode.

## What it extracts

- **Headline / subheadline** from the first H1 and first substantial paragraph
- **Prices** (`$12/month`, `€9 per month`, `49 USD per year`, `$1,200/yr` …) and **free tier / free trial** mentions
- **CTAs** (`Get started`, `Start free trial`, `Book a demo`, `Sign up` …)
- **Social proof** (customer/user counts, “trusted by”, ratings, G2, Product Hunt)
- **Audience phrases** (“for agencies …”, “built for …”) and **integration mentions**
- Word count and internal/external link counts

All extraction is rule-based and deterministic, so results are reproducible and testable. It is a research aid: verify prices and claims on live pages before using them in sales material.

## Tests

```bash
python -m unittest discover -s tests -v   # 26 tests: extraction, comparison, reports, fetch + CLI against a local fake Context.dev server
node --test tests/*.test.mjs              # 3 tests incl. Python↔JS parity of the browser engine
node qa/browser_qa.mjs                    # headless Chrome smoke test of the web app (optional)
```

## Web app

`web/` is a static site (GitHub Pages). It supports live URL fetching via Context.dev and an offline “Paste Markdown” mode, and exports Markdown / CSV / JSON. The browser engine (`web/engine.js`) is a port of the Python logic; `tests/parity_check.mjs` asserts identical output.

## License

MIT
