const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = __dirname;
const html = fs.readFileSync(path.join(root, "index.html"), "utf8");

test("all local page assets and scripts exist", () => {
  const references = [
    ...[...html.matchAll(/(?:src|href)="\.\/([^"]+)"/g)].map(match => match[1])
  ].filter(name => !name.startsWith("http"));
  for (const asset of references) {
    assert.ok(fs.existsSync(path.join(root, asset)), "Missing page asset: " + asset);
  }
});

test("PWA manifest is valid and points to an existing icon", () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(root, "manifest.webmanifest"), "utf8"));
  assert.ok(manifest.name);
  assert.ok(manifest.short_name);
  assert.equal(manifest.display, "standalone");
  for (const icon of manifest.icons || []) {
    assert.ok(fs.existsSync(path.join(root, icon.src.replace(/^\.\//, ""))), "Missing PWA icon: " + icon.src);
  }
});

test("service worker precache list contains only existing local files", () => {
  const worker = fs.readFileSync(path.join(root, "sw.js"), "utf8");
  const match = worker.match(/const CORE=\[([^\]]*)\]/);
  assert.ok(match, "Service worker core asset list is missing");
  const assets = [...match[1].matchAll(/"([^"]+)"/g)].map(item => item[1]);
  for (const asset of assets) {
    assert.ok(fs.existsSync(path.join(root, asset.replace(/^\.\//, ""))), "Missing precached asset: " + asset);
  }
});

test("public page discloses rule-based analysis and non-execution limitations", () => {
  assert.match(html, /RULE-BASED · NOT AI/);
  assert.match(html, /does not place trades/i);
  assert.match(html, /No profit or accuracy is guaranteed/i);
});

test("Cloudflare Pages security headers enforce safe defaults", () => {
  const headers = fs.readFileSync(path.join(root, "_headers"), "utf8");
  assert.match(headers, /^\/\*\s*$/m);
  for (const name of ["X-Content-Type-Options: nosniff", "Referrer-Policy: strict-origin-when-cross-origin", "X-Frame-Options: DENY", "Permissions-Policy: camera=(), microphone=(), geolocation=()"]) {
    assert.ok(headers.includes(name), "Missing security header: " + name);
  }
  assert.match(headers, /Content-Security-Policy:.*default-src 'self'/);
  assert.match(headers, /script-src 'self' https:\/\/unpkg\.com/);
  assert.match(headers, /style-src 'self' 'unsafe-inline'/);
  assert.match(headers, /object-src 'none'/);
  assert.match(headers, /frame-ancestors 'none'/);
});
