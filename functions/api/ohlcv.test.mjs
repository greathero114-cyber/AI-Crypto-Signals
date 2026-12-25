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
  input.push([now - 1_000, "100", "105", "95", "102", "12"]);
  const result = normalizeCandles("binance", input, "1h", now);
  assert.equal(result.length, 40);
});

test("rejects invalid OHLCV and insufficient closed history", () => {
  const invalid = rows("binance");
  invalid[0] = [invalid[0][0], "100", "90", "95", "102", "12"];
  assert.throws(() => normalizeCandles("binance", invalid, "1h", now), /Invalid OHLCV/);
  assert.throws(() => normalizeCandles("binance", rows("binance", 10), "1h", now), /Not enough/);
});

test("API validates exchange, symbol, timeframe and method before fetching", async () => {
  const call = (query, method = "GET") => onRequest({ request: new Request("https://example.test/api/ohlcv?" + query, { method }) });
  assert.equal((await call("exchange=unknown")).status, 400);
  assert.equal((await call("symbol=BADUSDT")).status, 400);
  assert.equal((await call("interval=2m")).status, 400);
  assert.equal((await call("")).status, 502);
  assert.equal((await call("", "POST")).status, 405);
});
