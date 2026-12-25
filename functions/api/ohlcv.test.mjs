import test from "node:test";
import assert from "node:assert/strict";
import { normalizeCandles, onRequest } from "./ohlcv.js";

const now = 2_000_000_000_000;
function rows(exchange, count = 40) {
  return Array.from({ length: count }, (_, i) => {
    const t = now - (count - i + 2) * 3_600_000;
    const row = [String(t), "100", "105", "95", "102", "12"];
    return exchange === "binance" ? [t, ...row.slice(1)] : row;
  });
}

test("normalizes and sorts Binance closed candles", () => {
  const input = rows("binance").reverse();
  const result = normalizeCandles("binance", input, "1h", now);
  assert.equal(result.length, 40);
  assert.equal(result[0].open, 100);
  assert.ok(result[0].time < result.at(-1).time);
  assert.equal(Object.hasOwn(result[0], "_start"), false);
});

test("normalizes Bybit and OKX string candle fields", () => {
  for (const exchange of ["bybit", "okx"]) {
    const result = normalizeCandles(exchange, rows(exchange).reverse(), "1h", now);
    assert.equal(result.length, 40);
    assert.equal(result.at(-1).close, 102);
  }
});

test("removes forming candle and duplicate timestamps", () => {
  const input = rows("binance");
  input.push(input.at(-1));
  input.push([now, "100", "105", "95", "102", "12"]);
  const result = normalizeCandles("binance", input, "1h", now);
  assert.equal(result.length, 40);
});

test("rejects conflicting candles with the same timestamp", () => {
  const input = rows("binance");
  input.push([input.at(-1)[0], "100", "106", "95", "102", "12"]);
  assert.throws(() => normalizeCandles("binance", input, "1h", now), /Conflicting candles/);
});

test("rejects invalid OHLCV and insufficient closed history", () => {
  const invalid = rows("binance");
  invalid[0] = [invalid[0][0], "100", "90", "95", "102", "12"];
  assert.throws(() => normalizeCandles("binance", invalid, "1h", now), /Invalid OHLCV/);
  assert.throws(() => normalizeCandles("binance", rows("binance", 10), "1h", now), /Not enough/);
});

test("rejects stale closed candle history", () => {
  const stale = rows("binance").map(row => [row[0] - 6 * 3_600_000, ...row.slice(1)]);
  assert.throws(() => normalizeCandles("binance", stale, "1h", now), /Latest closed candle is stale/);
});

test("applies candle freshness limits using each timeframe duration", () => {
  for (const [interval, duration] of [["15m", 900_000], ["4h", 14_400_000], ["1d", 86_400_000]]) {
    const fresh = Array.from({ length: 30 }, (_, i) => [
      now - (31 - i) * duration, "100", "105", "95", "102", "12"
    ]);
    assert.equal(normalizeCandles("binance", fresh, interval, now).length, 30, interval);
    const stale = fresh.map(row => [row[0] - 3 * duration, ...row.slice(1)]);
    assert.throws(() => normalizeCandles("binance", stale, interval, now), /Latest closed candle is stale/, interval);
  }
});

test("API validates exchange, symbol, timeframe and method before fetching", async () => {
  const call = (query, method = "GET") => onRequest({ request: new Request("https://example.test/api/ohlcv?" + query, { method }) });
  assert.equal((await call("exchange=unknown")).status, 400);
  assert.equal((await call("symbol=BADUSDT")).status, 400);
  assert.equal((await call("interval=2m")).status, 400);
  assert.equal((await call("", "POST")).status, 405);
});

test("API rejects malformed, fractional and unsafe candle limits", async () => {
  const call = query => onRequest({ request: new Request("https://example.test/api/ohlcv?" + query) });
  for (const limit of ["abc", "20oops", "1.5", "-1", "9007199254740992"]) {
    const response = await call("limit=" + encodeURIComponent(limit));
    assert.equal(response.status, 400, limit);
    assert.deepEqual(await response.json(), { error: "Limit must be a positive whole number" });
  }
});

test("API normalizes mocked Bybit and OKX venue envelopes", async () => {
  const originalFetch = globalThis.fetch;
  const nowActual = Date.now();
  const rows = Array.from({ length: 40 }, (_, i) => [
    String(nowActual - (41 - i) * 3_600_000), "100", "105", "95", "102", "12"
  ]);
  try {
    for (const exchange of ["bybit", "okx"]) {
      const payload = exchange === "bybit"
        ? { retCode: 0, result: { list: rows.slice().reverse() } }
        : { code: "0", data: rows.slice().reverse() };
      globalThis.fetch = async () => new Response(JSON.stringify(payload), {
        status: 200, headers: { "content-type": "application/json" }
      });
      const response = await onRequest({ request: new Request(
        `https://example.test/api/ohlcv?exchange=${exchange}&symbol=BTCUSDT&interval=1h`
      ) });
      assert.equal(response.status, 200, exchange);
      const body = await response.json();
      assert.equal(body.exchange, exchange);
      assert.equal(body.candles.length, 40);
      assert.equal(body.candles[0].open, 100);
    }
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("API returns normalized data from a mocked public venue response", async () => {
  const originalFetch = globalThis.fetch;
  const nowActual = Date.now();
  const payload = Array.from({ length: 40 }, (_, i) => [nowActual - (41 - i) * 3_600_000, "100", "105", "95", "102", "12"]);
  globalThis.fetch = async () => new Response(JSON.stringify(payload), { status: 200, headers: { "content-type": "application/json" } });
  try {
    const response = await onRequest({ request: new Request("https://example.test/api/ohlcv?exchange=binance&symbol=BTCUSDT&interval=1h") });
    assert.equal(response.status, 200);
    assert.equal(response.headers.get("cache-control"), "public, max-age=15");
    const body = await response.json();
    assert.equal(body.exchange, "binance");
    assert.equal(body.candles.length, 40);
  } finally {
    globalThis.fetch = originalFetch;
  }
});


test("API fails safely when an exchange is unavailable or returns malformed data", async () => {
  const originalFetch = globalThis.fetch;
  try {
    globalThis.fetch = async () => new Response("upstream unavailable", { status: 503 });
    let response = await onRequest({ request: new Request("https://example.test/api/ohlcv?exchange=binance") });
    assert.equal(response.status, 502);
    assert.equal(response.headers.get("cache-control"), "no-store");
    assert.deepEqual(await response.json(), { error: "Exchange temporarily unavailable" });

    globalThis.fetch = async () => new Response("not-json", { status: 200 });
    response = await onRequest({ request: new Request("https://example.test/api/ohlcv?exchange=binance") });
    assert.equal(response.status, 502);
    assert.deepEqual(await response.json(), { error: "Market data could not be validated. Please retry later." });

    globalThis.fetch = async () => new Response(JSON.stringify({ retCode: 10001, result: { list: [] } }), { status: 200 });
    response = await onRequest({ request: new Request("https://example.test/api/ohlcv?exchange=bybit") });
    assert.equal(response.status, 502);
    assert.deepEqual(await response.json(), { error: "Market data could not be validated. Please retry later." });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("API clamps oversized limits and rejects too-small limits safely", async () => {
  const originalFetch = globalThis.fetch;
  const nowActual = Date.now();
  const payload = Array.from({ length: 200 }, (_, i) => [nowActual - (201 - i) * 3_600_000, "100", "105", "95", "102", "12"]);
  let requestedUrl;
  try {
    globalThis.fetch = async url => {
      requestedUrl = new URL(url);
      return new Response(JSON.stringify(payload), { status: 200 });
    };
    const response = await onRequest({ request: new Request("https://example.test/api/ohlcv?exchange=binance&limit=9999") });
    assert.equal(response.status, 200);
    assert.equal(requestedUrl.searchParams.get("limit"), "200");
    assert.equal((await response.json()).count, 200);

    const smallResponse = await onRequest({ request: new Request("https://example.test/api/ohlcv?exchange=binance&limit=1") });
    assert.equal(smallResponse.status, 200);
    assert.equal(requestedUrl.searchParams.get("limit"), "30");
  } finally {
    globalThis.fetch = originalFetch;
  }
});


test("rejects non-positive, unsafe and malformed candle timestamps", () => {
  const base = rows("binance");
  const negative = base.map(row => row.slice());
  negative[0][0] = -3_600_000;
  assert.throws(() => normalizeCandles("binance", negative, "1h", now), /timestamp/);

  const unsafe = base.map(row => row.slice());
  unsafe[0][0] = Number.MAX_SAFE_INTEGER + 1;
  assert.throws(() => normalizeCandles("binance", unsafe, "1h", now), /timestamp/);

  const malformed = base.map(row => row.slice());
  malformed[0] = [malformed[0][0], "100", "105"];
  assert.throws(() => normalizeCandles("binance", malformed, "1h", now));
});
