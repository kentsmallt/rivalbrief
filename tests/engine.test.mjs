import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const engine = require("../web/engine.js");

test("browser engine matches Python package (profiles, comparison, markdown, csv)", () => {
  const out = execFileSync("node", ["tests/parity_check.mjs"], { encoding: "utf-8" });
  assert.match(out, /PARITY OK/);
});

test("prices and CTAs are extracted", () => {
  const p = engine.profileMarkdown("# X\n\n[Start free trial](/t)\n\nPro $12/mo", "https://x.example");
  assert.deepEqual(p.prices.map((x) => x.amount), [12]);
  assert.ok(p.ctas.includes("Start free trial"));
  assert.equal(p.free_tier, true);
});

test("markdown report escapes pipe characters inside table cells", () => {
  const you = engine.profileMarkdown("# A", "https://a.example");
  const c = engine.compare(you, [engine.profileMarkdown("# C", "https://c.example")]);
  c.rows[0].headline = "A | B";
  const md = engine.toMarkdown(c, "T");
  assert.ok(md.includes("A \\\| B"));
});
