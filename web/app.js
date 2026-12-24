(function () {
  const $ = (id) => document.getElementById(id);
  let mode = "url", last = null;
  const setMode = (m) => {
    mode = m;
    $("mode-url").hidden = m !== "url";
    $("mode-paste").hidden = m !== "paste";
    $("tab-url").classList.toggle("active", m === "url");
    $("tab-paste").classList.toggle("active", m === "paste");
  };
  $("tab-url").onclick = () => setMode("url");
  $("tab-paste").onclick = () => setMode("paste");
  $("sample").onclick = () => {
    const s = window.RIVALBRIEF_SAMPLES;
    setMode("paste");
    $("you-md-url").value = s.you.url; $("you-md").value = s.you.md;
    $("c1-md-url").value = s.comps[0].url; $("c1-md").value = s.comps[0].md;
    $("c2-md-url").value = s.comps[1].url; $("c2-md").value = s.comps[1].md;
    run();
  };
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };

  async function gather() {
    const E = window.RivalBrief;
    if (mode === "paste") {
      if (!$("you-md").value.trim()) throw new Error("Paste your page Markdown.");
      const you = E.profileMarkdown($("you-md").value, $("you-md-url").value.trim(), "pasted Markdown");
      const comps = [];
      for (const k of ["c1", "c2"]) {
        const md = $(k + "-md").value;
        if (md.trim()) comps.push(E.profileMarkdown(md, $(k + "-md-url").value.trim(), "pasted Markdown"));
      }
      if (!comps.length) throw new Error("Paste at least one competitor's Markdown.");
      return { you, comps };
    }
    const youUrl = $("you-url").value.trim();
    const compUrls = ["c1", "c2", "c3"].map((k) => $(k).value.trim()).filter(Boolean);
    if (!youUrl) throw new Error("Enter your page URL.");
    if (!compUrls.length) throw new Error("Enter at least one competitor URL.");
    $("status").textContent = "Reading pages via Context.dev…";
    const results = await Promise.all([youUrl, ...compUrls].map((u) => E.fetchMarkdown(u)));
    const profs = results.map((r) => E.profileMarkdown(r.markdown, r.url, "context.dev keyless reader"));
    return { you: profs[0], comps: profs.slice(1) };
  }

  function render(c) {
    const E = window.RivalBrief;
    const t = $("snapshot"); t.replaceChildren();
    const cols = [["name", "Page"], ["headline", "Headline"], ["pricing", "Pricing"], ["ctas", "Top CTAs"], ["social_proof", "Social proof"], ["audiences", "Audience"], ["integrations", "Integrations"], ["words", "Words"]];
    const hr = el("tr"); cols.forEach(([, h]) => hr.appendChild(el("th", h))); t.appendChild(hr);
    c.rows.forEach((r, i) => { const tr = el("tr"); cols.forEach(([k]) => tr.appendChild(el("td", (k === "name" && i === 0 ? "YOU · " : "") + r[k]))); t.appendChild(tr); });
    const gaps = $("gaps"); gaps.replaceChildren();
    (c.gaps.length ? c.gaps : ["No automatic gaps detected."]).forEach((x) => gaps.appendChild(el("div", x, "gap")));
    const adv = $("advs"); adv.replaceChildren();
    (c.advantages.length ? c.advantages : ["No automatic advantages detected; look at workflow and niche fit."]).forEach((x) => adv.appendChild(el("div", x, "adv")));
    $("kw").textContent = "Shared: " + (c.shared_keywords.join(", ") || "—") + " · Competitors use, you don't: " + (c.competitor_only_keywords.join(", ") || "—");
    const cards = $("cards"); cards.replaceChildren();
    c.competitors.forEach((comp) => {
      const b = E.battlecard(c.you, comp);
      const box = el("div", undefined, "card");
      box.appendChild(el("strong", "vs " + b.competitor));
      box.appendChild(el("div", "Their headline: " + (b.their_headline || "—") + " · Their pricing: " + b.their_pricing, "muted"));
      const w = el("div"); w.appendChild(el("em", "Why you win:")); const wl = el("ul"); b.why_you_win.forEach((x) => wl.appendChild(el("li", x))); w.appendChild(wl); box.appendChild(w);
      const r = el("div"); r.appendChild(el("em", "Watch-outs:")); const rl = el("ul"); b.watch_outs.forEach((x) => rl.appendChild(el("li", x))); r.appendChild(rl); box.appendChild(r);
      cards.appendChild(box);
    });
    const md = E.toMarkdown(c);
    $("md").textContent = md;
    last = { c, md };
    $("result").hidden = false;
  }

  async function run() {
    $("error").textContent = ""; $("status").textContent = "";
    try {
      const { you, comps } = await gather();
      render(window.RivalBrief.compare(you, comps));
      $("status").textContent = `Compared with ${comps.length} competitor(s).`;
    } catch (e) {
      $("error").textContent = String(e && e.message ? e.message : e);
      $("status").textContent = "";
    }
  }
  $("run").onclick = run;

  function download(name, text, type) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type }));
    a.download = name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  $("dl-md").onclick = () => last && download("rivalbrief-report.md", last.md, "text/markdown");
  $("dl-csv").onclick = () => last && download("rivalbrief-report.csv", window.RivalBrief.toCsv(last.c), "text/csv");
  $("dl-json").onclick = () => last && download("rivalbrief-report.json", JSON.stringify({ rows: last.c.rows, gaps: last.c.gaps, advantages: last.c.advantages, you: last.c.you, competitors: last.c.competitors }, null, 2), "application/json");
  $("copy-md").onclick = async () => { if (last) { try { await navigator.clipboard.writeText(last.md); $("status").textContent = "Markdown copied."; } catch (e) { $("status").textContent = "Copy failed; open the full report below."; } } };
})();
