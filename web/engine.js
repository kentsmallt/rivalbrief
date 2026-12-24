/* RivalBrief browser engine: a JavaScript port of rivalbrief/extract.py + compare.py.
   Parity with the Python package is checked by tests/parity_check.mjs. */
(function (root) {
  const CTA_WORDS = ["get started", "start free", "start for free", "try free", "try for free", "free trial",
    "sign up", "signup", "book a demo", "request a demo", "get a demo", "schedule a demo",
    "buy now", "subscribe", "download", "contact sales", "talk to sales", "join", "install",
    "start building", "get the app", "claim", "upgrade", "add to cart", "shop now"];
  const PRICE_RE = /(?:(?<sym>US\$|\$|€|£|NT\$|¥)\s?(?<amt1>\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)|(?<amt2>\d+(?:\.\d{1,2})?)\s?(?<cur>USD|EUR|GBP|TWD))(?:\s?(?:\/|per\s)\s?(?<period>mo|month|monthly|yr|year|yearly|annual|annually|user|seat|week|day|credit|request|1k|1,000|page|pages))?/gi;
  const FREE_RE = /\b(free forever|free plan|free tier|\$0\b|free trial|start free|free for)\b/i;
  const LINK_RE = /\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g;
  const HEADING_RE = /^(#{1,6})\s+(.+?)\s*#*\s*$/;
  const IMG_RE = /!\[([^\]]*)\]\([^)]*\)/g;
  const SOCIAL_PROOF_RE = /(\b\d[\d,.]*\s?(?:k|m|\+)?\s+(?:customers|users|teams|companies|developers|downloads|stars|reviews|businesses|creators)\b|\btrusted by\b|\bloved by\b|\bused by\b|\brated\s+\d(?:\.\d)?\b|\b\d(?:\.\d)?\s*\/\s*5\b|\bg2\b|\bproduct hunt\b)/gi;
  const INTEGRATION_HINTS = ["slack", "zapier", "notion", "github", "google", "stripe", "salesforce", "hubspot", "discord",
    "shopify", "wordpress", "figma", "jira", "linear", "vercel", "aws", "openai", "anthropic",
    "mcp", "api", "webhook", "chrome", "vscode", "telegram", "microsoft", "excel", "airtable"];
  const AUDIENCE_PATTERNS = [
    /\bfor\s+([a-z][a-z\s,&\/-]{2,60}?)(?:[.,;:!?]|\s+(?:that|who|to|with|and)\b|$)/gi,
    /\bbuilt\s+for\s+([a-z][a-z\s,&\/-]{2,60}?)(?:[.,;:!?]|$)/gi,
  ];
  const STOP = new Set(`a an the and or but if then than to of in on at by for from with without into over under is are was were be been being
it its this that these those you your we our they their he she as so not no can will just more most all any each every also very
about up out do does did done get got make makes made use uses used using new now here there what which who whom whose how why
when where while because both either neither one two three via per vs built simple reviews pricing integrations`.split(/\s+/));

  const esc = (w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

  function cleanInline(text) {
    text = text.replace(IMG_RE, "");
    text = text.replace(LINK_RE, (m, t) => t);
    text = text.replace(/</g, " ").replace(/>/g, " ");
    text = text.replace(/[*_`|]/g, "");
    return text.replace(/\s+/g, " ").trim();
  }
  function currency(sym, cur) {
    if (cur) return cur.toUpperCase();
    return ({ "$": "USD", "US$": "USD", "€": "EUR", "£": "GBP", "NT$": "TWD", "¥": "JPY" })[sym || "$"] || "USD";
  }
  function extractPrices(text) {
    const out = [], seen = new Set();
    for (const m of text.matchAll(PRICE_RE)) {
      const g = m.groups;
      const amt = g.amt1 || g.amt2;
      const value = parseFloat(String(amt).replace(/,/g, ""));
      if (Number.isNaN(value) || value > 1000000) continue;
      const period = (g.period || "").toLowerCase() || null;
      const cur = currency(g.sym, g.cur);
      const key = `${value}|${cur}|${period}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const start = Math.max(0, m.index - 60);
      out.push({ raw: m[0].trim(), amount: value, currency: cur, period, context: cleanInline(text.slice(start, m.index + m[0].length + 40)) });
    }
    return out;
  }
  const normCta = (s) => s.trim().toLowerCase().replace(/\s+/g, " ").replace(/[ →>!.›»]+$/, "");
  function extractCtas(markdown) {
    const found = [];
    let candidates = [...markdown.matchAll(LINK_RE)].map((m) => m[1]);
    candidates = candidates.concat([...markdown.matchAll(/\*\*([^*\n]{2,40})\*\*/g)].map((m) => m[1]));
    for (const line of markdown.split(/\r?\n/)) {
      const s = cleanInline(line);
      if (s.length >= 2 && s.length <= 32) candidates.push(s);
    }
    const linkTexts = new Set([...markdown.matchAll(LINK_RE)].map((m) => normCta(cleanInline(m[1]))));
    for (const c of candidates) {
      const n = normCta(cleanInline(c));
      if (!n || n.length > 40) continue;
      const contained = [...linkTexts].filter((lt) => lt && lt !== n && n.includes(lt));
      if (contained.length >= 2 || (contained.length === 1 && !linkTexts.has(n) && n.length > contained[0].length + 3)) continue;
      if (CTA_WORDS.some((w) => n === w || n.startsWith(w + " ") || n.endsWith(" " + w) || (n.includes(w) && n.length <= w.length + 14))) {
        const label = cleanInline(c).replace(/^[ →>›»]+|[ →>›»]+$/g, "");
        if (label && !found.some((f) => f.toLowerCase() === label.toLowerCase())) found.push(label);
      }
    }
    return found.slice(0, 12);
  }
  function domain(url) {
    try { return (new URL(url).hostname || "").toLowerCase().replace(/^www\./, ""); } catch (e) { return ""; }
  }
  function profileMarkdown(markdown, url = "", fetchedVia = "") {
    const p = { url, domain: domain(url), title: "", headline: "", subheadline: "", headings: [], ctas: [], prices: [], free_tier: false,
      social_proof: [], integrations: [], audiences: [], word_count: 0, links_internal: 0, links_external: 0, fetched_via: fetchedVia };
    const lines = markdown.split(/\r?\n/);
    const headings = [], paragraphs = [];
    let inCode = false;
    for (const raw of lines) {
      if (raw.trim().startsWith("`".repeat(3))) { inCode = !inCode; continue; }
      if (inCode) continue;
      const h = HEADING_RE.exec(raw.trim());
      if (h) { headings.push([h[1].length, cleanInline(h[2])]); continue; }
      const s = raw.trim();
      if (s && !["|", "---", "==="].some((x) => s.startsWith(x))) {
        const c = cleanInline(s.replace(/^[-*+ ]+/, "").trim());
        if (c) paragraphs.push(c);
      }
    }
    p.headings = headings.map((x) => x[1]).slice(0, 40);
    const h1 = headings.find((x) => x[0] === 1);
    p.headline = h1 ? h1[1] : (headings.length ? headings[0][1] : (paragraphs[0] || ""));
    p.title = p.headline;
    for (const para of paragraphs) {
      if (para === p.headline || para.length < 25) continue;
      if (para.split(/\s+/).filter(Boolean).length < 4) continue;
      p.subheadline = para.slice(0, 280);
      break;
    }
    const kept = []; inCode = false;
    for (const l of lines) {
      if (l.trim().startsWith("`".repeat(3))) { inCode = !inCode; continue; }
      if (!inCode) kept.push(l);
    }
    const plain = kept.map(cleanInline).join("\n");
    p.word_count = (plain.match(/[A-Za-z0-9][A-Za-z0-9'\-]*/g) || []).length;
    p.ctas = extractCtas(markdown);
    p.prices = extractPrices(plain);
    p.free_tier = FREE_RE.test(plain) || p.prices.some((pr) => pr.amount === 0);
    const sp = [];
    for (const m of plain.matchAll(SOCIAL_PROOF_RE)) {
      const ls = plain.lastIndexOf("\n", m.index - 1) + 1;
      let le = plain.indexOf("\n", m.index + m[0].length);
      if (le === -1) le = plain.length;
      const ctx = plain.slice(ls, le).trim().slice(0, 140);
      if (ctx && !sp.includes(ctx)) sp.push(ctx);
    }
    p.social_proof = sp.slice(0, 8);
    const low = plain.toLowerCase();
    p.integrations = INTEGRATION_HINTS.filter((w) => new RegExp("\\b" + esc(w) + "\\b").test(low));
    const aud = [];
    for (const src of [p.headline, p.subheadline, ...p.headings.slice(0, 12)]) {
      for (const rx of AUDIENCE_PATTERNS) {
        for (const m of (src || "").matchAll(rx)) {
          const a = m[1].replace(/^[, ]+|[, ]+$/g, "").toLowerCase();
          if (a.length > 2 && a.length < 60 && !aud.includes(a) && !["free", "a limited"].some((x) => a.startsWith(x))) aud.push(a);
        }
      }
    }
    p.audiences = aud.slice(0, 6);
    const dom = p.domain;
    for (const m of markdown.matchAll(LINK_RE)) {
      const href = m[2];
      if (["#", "mailto:", "tel:"].some((x) => href.startsWith(x))) continue;
      const hd = domain(href);
      if (!hd || !dom || hd === dom || hd.endsWith("." + dom)) p.links_internal++; else p.links_external++;
    }
    return p;
  }

  function keywords(p, top = 25) {
    const text = [p.headline, p.subheadline, ...p.headings].join(" ").toLowerCase();
    const counts = {};
    for (const w of text.match(/[a-z][a-z0-9\-]{2,}/g) || []) {
      if (STOP.has(w) || w.length < 3) continue;
      counts[w] = (counts[w] || 0) + 1;
    }
    return Object.entries(counts).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0)).slice(0, top);
  }
  function lowestPaid(p) {
    const paid = p.prices.filter((pr) => pr.amount > 0 && pr.currency === "USD").map((pr) => pr.amount);
    return paid.length ? Math.min(...paid) : null;
  }
  const g = (x) => String(Number(x.toPrecision(12)));
  function priceCell(p) {
    const lo = lowestPaid(p), bits = [];
    if (p.free_tier) bits.push("free tier");
    if (lo !== null) bits.push(`from $${g(lo)}`);
    else {
      const other = [...new Set(p.prices.filter((pr) => pr.amount > 0).map((pr) => pr.raw))].sort();
      if (other.length) bits.push(other.join(", ").slice(0, 60));
    }
    return bits.join("; ") || "no public price";
  }
  const sortedUniq = (arr) => [...new Set(arr)].sort();
  function compare(you, competitors) {
    const c = { you, competitors, rows: [], gaps: [], advantages: [], shared_keywords: [], competitor_only_keywords: [] };
    c.rows = [you, ...competitors].map((p, i) => ({
      name: p.domain || p.url || (i === 0 ? "you" : "competitor"),
      headline: p.headline, pricing: priceCell(p), ctas: p.ctas.slice(0, 3).join(", ") || "—",
      social_proof: p.social_proof.length ? "yes" : "no", audiences: p.audiences.slice(0, 3).join(", ") || "—",
      integrations: p.integrations.slice(0, 6).join(", ") || "—", words: p.word_count }));
    const yourKw = new Set(keywords(you, 40).map((x) => x[0]));
    const compKw = {};
    for (const comp of competitors) for (const [k] of keywords(comp, 40)) compKw[k] = (compKw[k] || 0) + 1;
    c.shared_keywords = Object.keys(compKw).filter((k) => yourKw.has(k)).sort();
    c.competitor_only_keywords = Object.entries(compKw).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0))
      .filter(([k]) => !yourKw.has(k)).map(([k]) => k).slice(0, 15);
    const yourLo = lowestPaid(you);
    const compLos = competitors.map(lowestPaid).filter((x) => x !== null);
    if (compLos.length) {
      const cheapest = Math.min(...compLos);
      if (yourLo === null) c.gaps.push(`Competitors publish entry prices (lowest $${g(cheapest)}); your page shows no public USD price. Add a visible price or a 'from $X' anchor.`);
      else if (yourLo > cheapest) c.gaps.push(`Your lowest paid plan ($${g(yourLo)}) is above the cheapest competitor entry price ($${g(cheapest)}). Justify the premium on the page or add a lower tier.`);
      else if (yourLo < cheapest) c.advantages.push(`Your entry price ($${g(yourLo)}) undercuts the cheapest competitor ($${g(cheapest)}). Say so explicitly near the CTA.`);
    }
    if (!you.free_tier && competitors.some((p) => p.free_tier)) c.gaps.push("At least one competitor advertises a free tier or free trial; your page does not.");
    if (you.free_tier && competitors.length && !competitors.every((p) => p.free_tier)) c.advantages.push("You advertise a free tier/trial while some competitors do not.");
    if (!you.social_proof.length && competitors.some((p) => p.social_proof.length)) c.gaps.push("Competitors show social proof (customer counts, 'trusted by', ratings); your page shows none detected.");
    if (you.social_proof.length && competitors.length && !competitors.some((p) => p.social_proof.length)) c.advantages.push("You show social proof that competitors on this list do not.");
    if (!you.ctas.length) c.gaps.push("No clear call-to-action detected on your page (e.g. 'Get started', 'Start free trial').");
    if (!you.audiences.length && competitors.some((p) => p.audiences.length)) c.gaps.push("Competitors name their target audience ('for ...'); your headline/subheadline does not.");
    const yourInt = new Set(you.integrations);
    const compInt = new Set(competitors.flatMap((p) => p.integrations));
    const missing = sortedUniq([...compInt].filter((x) => !yourInt.has(x)));
    if (missing.length) c.gaps.push("Integrations competitors mention but your page does not: " + missing.slice(0, 8).join(", ") + ".");
    const extra = sortedUniq([...yourInt].filter((x) => !compInt.has(x)));
    if (extra.length && competitors.length) c.advantages.push("Integrations only you mention: " + extra.slice(0, 8).join(", ") + ".");
    if (competitors.length) {
      const avg = competitors.reduce((s, p) => s + p.word_count, 0) / competitors.length;
      if (avg > 0 && you.word_count < 0.5 * avg) c.gaps.push(`Your page is much shorter (${you.word_count} words) than the competitor average (${avg.toFixed(0)}). Thin pages convert and rank worse.`);
    }
    return c;
  }
  function battlecard(you, comp) {
    const wins = [], risks = [];
    const ylo = lowestPaid(you), clo = lowestPaid(comp);
    if (ylo !== null && clo !== null) {
      if (ylo < clo) wins.push(`Lower entry price: $${g(ylo)} vs $${g(clo)}.`);
      else if (ylo > clo) risks.push(`Higher entry price: $${g(ylo)} vs $${g(clo)}; lead with outcomes, not price.`);
    }
    if (you.free_tier && !comp.free_tier) wins.push("You offer a free tier/trial; they do not advertise one.");
    if (comp.free_tier && !you.free_tier) risks.push("They advertise a free tier/trial; offer a low-risk way to try yours.");
    const onlyYou = sortedUniq(you.integrations.filter((x) => !comp.integrations.includes(x)));
    if (onlyYou.length) wins.push("Integrations they do not mention: " + onlyYou.slice(0, 6).join(", ") + ".");
    const onlyThem = sortedUniq(comp.integrations.filter((x) => !you.integrations.includes(x)));
    if (onlyThem.length) risks.push("Integrations they mention that you do not: " + onlyThem.slice(0, 6).join(", ") + ".");
    if (you.social_proof.length && !comp.social_proof.length) wins.push("You show social proof; their page does not.");
    if (comp.social_proof.length && !you.social_proof.length) risks.push("They show social proof; add testimonials or usage numbers.");
    const name = comp.domain || comp.url || "them";
    return { competitor: name, their_headline: comp.headline, their_pricing: priceCell(comp),
      why_you_win: wins.length ? wins : ["No automatic differentiator found; differentiate on workflow, support or niche fit."],
      watch_outs: risks.length ? risks : ["No automatic risks found."],
      discovery_questions: [`What made you consider ${name}?`, "Which integration or workflow is non-negotiable for your team?", "How do you evaluate price versus time saved?"] };
  }
  function pricingSummary(p) {
    const paid = p.prices.filter((pr) => pr.amount > 0);
    if (!paid.length && !p.free_tier) return "No public prices detected on this page";
    const parts = [];
    if (p.free_tier) parts.push("free tier/trial mentioned");
    if (paid.length) {
      const lo = paid.reduce((a, b) => (b.amount < a.amount ? b : a));
      const hi = paid.reduce((a, b) => (b.amount > a.amount ? b : a));
      parts.push(`lowest paid ${lo.raw}` + (hi !== lo ? `, highest listed ${hi.raw}` : ""));
    }
    return parts.join("; ");
  }
  function toMarkdown(c, generatedAt) {
    const ts = generatedAt || new Date().toISOString().slice(0, 16).replace("T", " ") + " UTC";
    const cell = (s) => String(s).replace(/\|/g, "\\|").replace(/\n/g, " ");
    const L = ["# RivalBrief — Competitor Positioning & Pricing Report", "", `_Generated ${ts} · pages read via Context.dev · extraction is rule-based and reproducible._`, ""];
    L.push("## Snapshot", "", "| Page | Headline | Pricing | Top CTAs | Social proof | Audience | Integrations | Words |", "|---|---|---|---|---|---|---|---:|");
    c.rows.forEach((r, i) => {
      const name = (i === 0 ? "**YOU** · " : "") + r.name;
      L.push("| " + [name, r.headline, r.pricing, r.ctas, r.social_proof, r.audiences, r.integrations, r.words].map(cell).join(" | ") + " |");
    });
    L.push("", "## Gaps to fix on your page", "");
    L.push(...(c.gaps.length ? c.gaps.map((x, i) => `${i + 1}. ${x}`) : ["No automatic gaps detected."]));
    L.push("", "## Your advantages to emphasize", "");
    L.push(...(c.advantages.length ? c.advantages.map((x) => `- ${x}`) : ["No automatic advantages detected; look at workflow and niche fit."]));
    L.push("", "## Messaging keywords", "");
    L.push("- **Shared with competitors:** " + (c.shared_keywords.join(", ") || "—"));
    L.push("- **Competitors use, you don't:** " + (c.competitor_only_keywords.join(", ") || "—"));
    L.push("", "## Battlecards", "");
    for (const comp of c.competitors) {
      const b = battlecard(c.you, comp);
      L.push(`### vs ${b.competitor}`, "", `- **Their headline:** ${b.their_headline || "—"}`, `- **Their pricing:** ${b.their_pricing}`, "- **Why you win:**");
      L.push(...b.why_you_win.map((w) => `  - ${w}`));
      L.push("- **Watch-outs:**");
      L.push(...b.watch_outs.map((w) => `  - ${w}`));
      L.push("- **Discovery questions:**");
      L.push(...b.discovery_questions.map((q) => `  - ${q}`));
      L.push("");
    }
    L.push("## Page details", "");
    [[c.you, "You"], ...c.competitors.map((x) => [x, "Competitor"])].forEach(([p, label]) => {
      L.push(`### ${label}: ${p.domain || p.url || "page"}`, "");
      L.push(`- **Headline:** ${p.headline || "—"}`);
      if (p.subheadline) L.push(`- **Subheadline:** ${p.subheadline}`);
      L.push(`- **Pricing:** ${pricingSummary(p)}`);
      L.push(`- **CTAs:** ${p.ctas.join(", ") || "—"}`);
      L.push(`- **Audience signals:** ${p.audiences.join(", ") || "—"}`);
      L.push(`- **Integrations mentioned:** ${p.integrations.join(", ") || "—"}`);
      L.push(`- **Words:** ${p.word_count} · **Links:** ${p.links_internal} internal / ${p.links_external} external`);
      if (p.social_proof.length) { L.push("- **Social proof:**"); L.push(...p.social_proof.slice(0, 4).map((s) => `  - ${s}`)); }
      if (p.prices.length) L.push("- **Prices found:** " + p.prices.slice(0, 10).map((pr) => pr.raw).join(", "));
      if (p.fetched_via) L.push(`- **Source:** ${p.fetched_via}`);
      L.push("");
    });
    L.push("---", "", "_RivalBrief is a research aid. Verify prices and claims on the live pages before using them in sales material._", "");
    return L.join("\n");
  }
  function toCsv(c) {
    const cols = ["name", "headline", "pricing", "ctas", "social_proof", "audiences", "integrations", "words"];
    const q = (v) => { v = String(v); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
    const rows = [["role", ...cols].join(",")];
    c.rows.forEach((r, i) => rows.push([i === 0 ? "you" : "competitor", ...cols.map((k) => r[k])].map(q).join(",")));
    return rows.join("\r\n") + "\r\n";
  }

  /* Fetch a page as Markdown through Context.dev's keyless reader shortcut. */
  async function fetchMarkdown(url) {
    url = url.trim();
    if (!url) throw new Error("empty URL");
    if (!/^https?:\/\//i.test(url)) url = "https://" + url;
    const resp = await fetch("https://r.context.dev/" + url, { headers: { Accept: "text/markdown, text/plain, */*" } });
    const body = await resp.text();
    if (!resp.ok) {
      let msg = `HTTP ${resp.status}`;
      try { const d = JSON.parse(body); msg = d.message || msg; if (d.error_code === "KEYLESS_LIMIT_REACHED") msg += " — use 'Paste Markdown' mode or the CLI with a free Context.dev API key."; } catch (e) {}
      throw new Error(msg);
    }
    const ct = resp.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      try { const d = JSON.parse(body); const md = typeof d.markdown === "string" ? d.markdown : d.markdown && d.markdown.data; if (md) return { url, markdown: md }; } catch (e) {}
      throw new Error("unexpected JSON from Context.dev");
    }
    return { url, markdown: body };
  }

  const api = { profileMarkdown, compare, battlecard, toMarkdown, toCsv, fetchMarkdown, keywords, priceCell };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.RivalBrief = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
