import fs from "node:fs/promises";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outputPath = path.join(root, "social-card.png");
const contentTypes = new Map([
  [".png", "image/png"],
  [".woff2", "font/woff2"]
]);
const allowed = new Set([
  "/assets/app-icon.png",
  "/assets/screenshot-home.png",
  "/assets/fonts/Fraunces-opsz-wght-latin.woff2"
]);

const svg = await fs.readFile(path.join(root, "social-card.svg"), "utf8");
const wrapper = `<!doctype html>
<html><head><meta charset="utf-8"><style>
@font-face {
  font-family: "Fraunces";
  src: url("/assets/fonts/Fraunces-opsz-wght-latin.woff2") format("woff2");
  font-weight: 100 900;
  font-display: block;
}
html, body { margin: 0; width: 1200px; height: 630px; overflow: hidden; }
svg { display: block; width: 1200px; height: 630px; }
</style></head><body>${svg}</body></html>`;

const served = new Set();
const server = http.createServer(async (request, response) => {
  const pathname = new URL(request.url, "http://127.0.0.1").pathname;
  if (pathname === "/") {
    response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    response.end(wrapper);
    return;
  }
  if (!allowed.has(pathname)) {
    response.writeHead(404);
    response.end();
    return;
  }
  served.add(pathname);
  response.writeHead(200, { "Content-Type": contentTypes.get(path.extname(pathname)) });
  response.end(await fs.readFile(path.join(root, pathname)));
});

await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  await page.goto(`http://127.0.0.1:${server.address().port}/`, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  const missing = [...allowed].filter((resource) => !served.has(resource));
  if (missing.length) {
    throw new Error(`Social card did not load: ${missing.join(", ")}`);
  }
  await page.screenshot({ path: outputPath, type: "png" });
  console.log(`Wrote ${outputPath}`);
} finally {
  await browser.close();
  server.close();
}
