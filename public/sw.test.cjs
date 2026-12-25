const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

function loadWorker(existingCaches) {
  const handlers = {};
  const deleted = [];
  let claimed = false;
  const self = {
    addEventListener(name, callback) { handlers[name] = callback; },
    location: { origin: "https://signals.example" },
    clients: { claim: async () => { claimed = true; } }
  };
  const caches = {
    keys: async () => existingCaches,
    delete: async name => { deleted.push(name); return true; }
  };
  const source = fs.readFileSync(require.resolve("./sw.js"), "utf8");
  vm.runInNewContext(source, { self, caches, URL, Promise });
  return { handlers, deleted, get claimed() { return claimed; } };
}

test("activation removes only outdated caches owned by this app", async () => {
  const worker = loadWorker([
    "ai-crypto-signals-v6",
    "ai-crypto-signals-v7",
    "unrelated-site-cache"
  ]);
  let activation;
  worker.handlers.activate({ waitUntil(promise) { activation = promise; } });
  await activation;
  assert.deepEqual(worker.deleted, ["ai-crypto-signals-v6"]);
  assert.equal(worker.claimed, true);
});

test("fetch handler never intercepts external, API, data, or non-GET requests", () => {
  const worker = loadWorker([]);
  const requests = [
    new Request("https://cdn.example/library.js"),
    new Request("https://signals.example/api/ohlcv"),
    new Request("https://signals.example/data/signals.json"),
    new Request("https://signals.example/index.html", { method: "POST" })
  ];
  for (const request of requests) {
    let intercepted = false;
    worker.handlers.fetch({ request, respondWith() { intercepted = true; } });
    assert.equal(intercepted, false, request.url);
  }
});
