#!/usr/bin/env node
// Headless Three.js plate renderer (DES-50): frame-script.json -> <output>/<shot>/frame_000001.png ...
// Usage: node render.mjs --script FRAME_SCRIPT.json --output DIR [--report REPORT.json]
import { mkdir, writeFile, access } from "node:fs/promises";
import { join } from "node:path";
import { parseArgs } from "node:util";
import puppeteer from "puppeteer-core";
import { serve } from "./server.mjs";

const CHROME_CANDIDATES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"].flatMap((n) =>
  ["/usr/bin", "/usr/local/bin", "/snap/bin", `${process.env.HOME}/.local/bin`].map((d) => join(d, n)));

async function findChrome() {
  for (const cand of [process.env.CHROME_BIN, ...CHROME_CANDIDATES].filter(Boolean)) {
    try { await access(cand); return cand; } catch { /* next */ }
  }
  throw new Error("no Chrome/Chromium found; set CHROME_BIN");
}

const { values } = parseArgs({ options: { script: { type: "string" }, output: { type: "string" }, report: { type: "string" } } });
if (!values.script || !values.output) {
  console.error("usage: node render.mjs --script FRAME_SCRIPT.json --output DIR [--report REPORT.json]");
  process.exit(2);
}

const { server, port } = await serve({ scriptPath: values.script });
let browser;
try {
  browser = await puppeteer.launch({
    executablePath: await findChrome(),
    headless: true,
    args: ["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--hide-scrollbars"],
  });
  const page = await browser.newPage();
  page.on("pageerror", (e) => { throw e; });
  await page.goto(`http://127.0.0.1:${port}/render.html`);
  await page.waitForFunction("window.__ready === true || window.__error", { timeout: 60000 });
  const error = await page.evaluate("window.__error");
  if (error) throw new Error(error);
  const info = await page.evaluate("window.__info");
  const shot = info.shot_id;
  const dir = join(values.output, shot);
  await mkdir(dir, { recursive: true });
  for (let i = 0; i < info.frames_n; i++) {
    const dataUrl = await page.evaluate((n) => window.__renderFrame(n), i);
    await writeFile(join(dir, `frame_${String(i + 1).padStart(6, "0")}.png`), Buffer.from(dataUrl.split(",")[1], "base64"));
  }
  if (values.report) await writeFile(values.report, JSON.stringify({ ...info, renderer: info.renderer, frames_written: info.frames_n }));
} finally {
  await browser?.close();
  server.close();
}
