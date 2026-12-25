const EXCHANGES = new Set(["binance", "bybit", "okx"]);
const INTERVALS = {
  "15m": { duration: 900000, binance: "15m", bybit: "15", okx: "15m" },
  "1h": { duration: 3600000, binance: "1h", bybit: "60", okx: "1H" },
  "4h": { duration: 14400000, binance: "4h", bybit: "240", okx: "4H" },
  "1d": { duration: 86400000, binance: "1d", bybit: "D", okx: "1D" },
  "1w": { duration: 604800000, binance: "1w", bybit: "W", okx: "1W" }
};
const SYMBOLS = new Set(["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT"]);
const MAX_LIMIT = 200;

function json(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": status === 200 ? "public, max-age=15" : "no-store", "x-content-type-options": "nosniff" }
  });
}

export function normalizeCandles(exchange, rows, interval, now = Date.now()) {
  const duration = INTERVALS[interval]?.duration;
  if (!duration || !Array.isArray(rows)) throw new Error("Invalid candle payload");
  const candles = rows.map(row => {
    let time, open, high, low, close, volume;
    if (exchange === "binance") [time, open, high, low, close, volume] = row;
    else if (exchange === "bybit" || exchange === "okx") [time, open, high, low, close, volume] = row;
    else throw new Error("Unsupported exchange");
    const values = [Number(open), Number(high), Number(low), Number(close), Number(volume)];
    const timestamp = Number(time);
    if (!Number.isFinite(timestamp) || !Number.isSafeInteger(timestamp) || timestamp <= 0 || !values.every(Number.isFinite)) throw new Error("Invalid candle timestamp or non-finite value");
    const [o, h, l, c, v] = values;
    if (Math.min(o, h, l, c) <= 0 || v < 0 || h < Math.max(o, c, l) || l > Math.min(o, c, h)) throw new Error("Invalid OHLCV range");
    return { time: Math.floor(timestamp / 1000), open: o, high: h, low: l, close: c, volume: v, _start: timestamp };
  }).filter(candle => candle._start + duration <= now)
    .sort((a, b) => a._start - b._start);
  const unique = [];
  let previousStart = null;
  for (const candle of candles) {
    if (previousStart === candle._start) {
      const previous = unique.at(-1);
      if (previous.open !== candle.open || previous.high !== candle.high
          || previous.low !== candle.low || previous.close !== candle.close
          || previous.volume !== candle.volume) {
        throw new Error("Conflicting candles share a timestamp");
      }
      continue;
    }
    const { _start, ...publicCandle } = candle;
    unique.push(publicCandle);
    previousStart = _start;
  }
  if (unique.length < 30) throw new Error("Not enough closed candles");
  const latestCloseTime = unique.at(-1).time * 1000 + duration;
  if (now - latestCloseTime > duration * 2) {
    throw new Error("Latest closed candle is stale");
  }
  return unique.slice(-MAX_LIMIT);
}

function requestUrl(exchange, symbol, interval, limit) {
  const frame = INTERVALS[interval];
  if (exchange === "binance") {
    const url = new URL("https://api.binance.com/api/v3/klines");
    url.search = new URLSearchParams({ symbol, interval: frame.binance, limit: String(limit) });
    return url;
  }
  if (exchange === "bybit") {
    const url = new URL("https://api.bybit.com/v5/market/kline");
    url.search = new URLSearchParams({ category: "spot", symbol, interval: frame.bybit, limit: String(limit) });
    return url;
  }
  const url = new URL("https://www.okx.com/api/v5/market/candles");
  url.search = new URLSearchParams({ instId: symbol.replace(/USDT$/, "-USDT"), bar: frame.okx, limit: String(limit) });
  return url;
}

function extractRows(exchange, payload) {
  if (exchange === "binance") {
    if (!Array.isArray(payload)) throw new Error("Invalid Binance response");
    return payload;
  }
  if (exchange === "bybit") {
    if (payload?.retCode !== 0 || !Array.isArray(payload?.result?.list)) throw new Error("Bybit market data unavailable");
    return payload.result.list;
  }
  if (payload?.code !== "0" || !Array.isArray(payload?.data)) throw new Error("OKX market data unavailable");
  return payload.data;
}

export async function onRequest({ request }) {
  if (request.method !== "GET") return json({ error: "Method not allowed" }, 405);
  const params = new URL(request.url).searchParams;
  const exchange = (params.get("exchange") || "binance").toLowerCase();
  const symbol = (params.get("symbol") || "BTCUSDT").toUpperCase();
  const interval = params.get("interval") || "1h";
  const rawLimit = params.get("limit");
  const parsedLimit = rawLimit === null ? 200 : (/^\\d+$/.test(rawLimit) ? Number(rawLimit) : NaN);
  if (!EXCHANGES.has(exchange)) return json({ error: "Exchange is not enabled for chart data" }, 400);
  if (!SYMBOLS.has(symbol)) return json({ error: "Symbol is not supported" }, 400);
  if (!INTERVALS[interval]) return json({ error: "Timeframe is not supported" }, 400);
  if (!Number.isSafeInteger(parsedLimit) || parsedLimit <= 0) return json({ error: "Limit must be a positive whole number" }, 400);
  const limit = Math.min(MAX_LIMIT, Math.max(30, parsedLimit));
  try {
    const response = await fetch(requestUrl(exchange, symbol, interval, limit), {
      headers: { accept: "application/json", "user-agent": "AI-Crypto-Signals-Public-Chart/1.0" },
      signal: AbortSignal.timeout(8000)
    });
    if (!response.ok) return json({ error: "Exchange temporarily unavailable" }, 502);
    const rows = extractRows(exchange, await response.json());
    const candles = normalizeCandles(exchange, rows, interval);
    return json({ exchange, symbol, interval, candles, count: candles.length, source: "public spot market data" });
  } catch {
    return json({ error: "Market data could not be validated. Please retry later." }, 502);
  }
}
