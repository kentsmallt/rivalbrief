// Headless-Chrome QA of web/index.html via the DevTools protocol (no extra packages).
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const port = 9333 + Math.floor(Math.random() * 500);
const url = process.argv[2] || "file://" + path.join(root, "web/index.html");
const shot = process.argv[3] || path.join(root, "qa/screenshot.png");
const chrome = spawn("google-chrome", ["--headless=new", "--no-sandbox", "--disable-gpu", `--remote-debugging-port=${port}`, "--window-size=1280,1600", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function targets() {
  for (let i = 0; i < 40; i++) {
    try { const r = await fetch(`http://127.0.0.1:${port}/json`); return await r.json(); } catch { await sleep(250); }
  }
  throw new Error("chrome did not start");
}
const list = await targets();
const page = list.find((t) => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0; const pending = new Map(); const errors = [];
ws.onmessage = (m) => {
  const d = JSON.parse(m.data);
  if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); }
  if (d.method === "Runtime.exceptionThrown") errors.push(d.params.exceptionDetails.text + " " + (d.params.exceptionDetails.exception?.description || ""));
  if (d.method === "Runtime.consoleAPICalled" && d.params.type === "error") errors.push("console.error: " + d.params.args.map((a) => a.value).join(" "));
};
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const evalJs = async (expr) => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send("Runtime.enable"); await send("Page.enable");
await send("Page.navigate", { url });
await sleep(1500);
const title = await evalJs("document.title");
await evalJs("document.getElementById('sample').click()");
await sleep(500);
const res = await evalJs(`JSON.stringify({hidden: document.getElementById('result').hidden, rows: document.querySelectorAll('#snapshot tr').length, gaps: document.querySelectorAll('#gaps .gap').length, adv: document.querySelectorAll('#advs .adv').length, cards: document.querySelectorAll('#cards .card').length, mdLen: document.getElementById('md').textContent.length, firstRow: document.querySelector('#snapshot tr:nth-child(2)')?.innerText, err: document.getElementById('error').textContent})`);
// URL mode against live Context.dev (may be quota limited; record outcome)
await evalJs(`document.getElementById('tab-url').click(); document.getElementById('you-url').value='https://linear.app'; document.getElementById('c1').value='https://www.notion.com'; document.getElementById('run').click();`);
await sleep(8000);
const live = await evalJs(`JSON.stringify({status: document.getElementById('status').textContent, err: document.getElementById('error').textContent, rows: document.querySelectorAll('#snapshot tr').length})`);
await evalJs("document.getElementById('sample').click()"); await sleep(400);
const s = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
fs.writeFileSync(shot, Buffer.from(s.result.data, "base64"));
// mobile layout check
await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
await sleep(300);
const overflow = await evalJs("document.documentElement.scrollWidth > window.innerWidth + 1");
const s2 = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
fs.writeFileSync(shot.replace(/\.png$/, "-mobile.png"), Buffer.from(s2.result.data, "base64"));
console.log(JSON.stringify({ url, title, sample: JSON.parse(res), liveUrlMode: JSON.parse(live), mobileHorizontalOverflow: overflow, jsErrors: errors }, null, 2));
ws.close(); chrome.kill();
process.exit(errors.length ? 1 : 0);
