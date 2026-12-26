// node render.mjs <outdir> "<frames: a-b or a,b,c>" [width]
import { chromium } from "playwright";
import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const [outDir, spec, wArg] = process.argv.slice(2);
const width = +(wArg || process.env.W || 1920), height = +(process.env.H || Math.round(width * 9 / 16));
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "web");
const types = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json" };
const srv = http.createServer((q, r) => { const p = path.join(root, decodeURIComponent(q.url.split("?")[0])); fs.readFile(p, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { "Content-Type": types[path.extname(p)] || "application/octet-stream" }); r.end(d); }); });
await new Promise((res) => srv.listen(0, res));
const port = srv.address().port;
const frames = [];
for (const part of spec.split(",")) { const [a, b] = part.split("-").map(Number); if (b === undefined) frames.push(a); else for (let f = a; f <= b; f++) frames.push(f); }
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--disable-gpu-sandbox"] });
const page = await browser.newPage({ viewport: { width, height } });
page.on("console", (m) => { if (m.type() === "error" || m.type() === "warning") console.log("[page]", m.text().slice(0, 300)); });
page.on("pageerror", (e) => { console.log("[pageerror]", e.message); });
await page.goto(`http://localhost:${port}/index.html?w=${width}&h=${height}`);
await page.waitForFunction(() => window.ready === true, null, { timeout: 120000 });
const t0 = Date.now(); let n = 0;
for (const f of frames) {
  const file = path.join(outDir, `f${String(f).padStart(5, "0")}.jpg`);
  if (process.env.RESUME && fs.existsSync(file)) continue;
  let url;
  try {
    url = await page.evaluate((fr) => { window.renderFrame(fr); return document.querySelector("canvas").toDataURL("image/jpeg", 0.95); }, f);
  } catch (err) {
    console.error(`FAIL frame ${f}:`, err?.message || err);
    throw err;
  }
  fs.writeFileSync(file, Buffer.from(url.split(",")[1], "base64"));
  n++;
  if (n % 10 === 0 || n === 1) console.log(`frame ${f} done (${n}/${frames.length}) ${((Date.now() - t0) / n / 1000).toFixed(2)} s/frame`);
}
console.log("DONE", n, "frames", ((Date.now() - t0) / 1000).toFixed(1), "s");
await browser.close(); srv.close();
