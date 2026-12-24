// Checks that web/engine.js produces the same profiles, comparison and Markdown as the Python package.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const engine = require("../web/engine.js");

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const pages = [
  ["samples/you.md", "https://tasklane.example"],
  ["samples/comp_a.md", "https://flowboard.example"],
  ["samples/comp_b.md", "https://kanvana.example"],
];
const py = JSON.parse(execFileSync("python3", ["-c", `
import json, sys
sys.path.insert(0, ${JSON.stringify(root)})
from rivalbrief.extract import profile_markdown
from rivalbrief.compare import compare
from rivalbrief.report import to_markdown, to_csv
pages = json.loads(sys.argv[1])
profs = [profile_markdown(open(f, encoding="utf-8").read(), url=u, fetched_via="local file " + f) for f, u in pages]
c = compare(profs[0], profs[1:])
print(json.dumps({"profiles": [p.to_dict() for p in profs], "cmp": {"rows": c.rows, "gaps": c.gaps, "advantages": c.advantages, "shared": c.shared_keywords, "only": c.competitor_only_keywords}, "md": to_markdown(c, "FIXED"), "csv": to_csv(c)}, ensure_ascii=False))
`, JSON.stringify(pages)], { encoding: "utf-8" }));

const jsProfiles = pages.map(([f, u]) => engine.profileMarkdown(fs.readFileSync(path.join(root, f), "utf-8"), u, "local file " + f));
const jsCmp = engine.compare(jsProfiles[0], jsProfiles.slice(1));
let failures = 0;
const eq = (label, a, b) => {
  const sa = JSON.stringify(a), sb = JSON.stringify(b);
  if (sa !== sb) { failures++; console.log(`MISMATCH ${label}\n  py: ${sa}\n  js: ${sb}`); } else console.log(`ok ${label}`);
};
// compare profiles field by field (price key order may differ)
py.profiles.forEach((pp, i) => {
  const jp = jsProfiles[i];
  for (const k of Object.keys(pp)) {
    if (k === "prices") eq(`profile[${i}].prices`, pp.prices.map((x) => [x.raw, x.amount, x.currency, x.period]), jp.prices.map((x) => [x.raw, x.amount, x.currency, x.period]));
    else eq(`profile[${i}].${k}`, pp[k], jp[k]);
  }
});
eq("rows", py.cmp.rows, jsCmp.rows);
eq("gaps", py.cmp.gaps, jsCmp.gaps);
eq("advantages", py.cmp.advantages, jsCmp.advantages);
eq("shared_keywords", py.cmp.shared, jsCmp.shared_keywords);
eq("competitor_only_keywords", py.cmp.only, jsCmp.competitor_only_keywords);
eq("markdown", py.md, engine.toMarkdown(jsCmp, "FIXED"));
eq("csv", py.csv.replace(/\r\n/g, "\n"), engine.toCsv(jsCmp).replace(/\r\n/g, "\n"));
console.log(failures ? `PARITY FAILED (${failures})` : "PARITY OK");
process.exit(failures ? 1 : 0);
