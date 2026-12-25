"""Read-only public API smoke checks for the configured CCXT exchanges.

This verifies endpoint reachability and basic spot ticker/OHLCV shape only.
It does not place orders, authenticate, or certify trading availability.
"""
import json
import sys
import time

import ccxt
import pandas as pd

from scanner.scan import EXCHANGES, supported_spot_market, valid_ohlcv, valid_price

TIMEFRAME = "1h"
SYMBOL_PREFERENCE = ("BTC/USDT", "ETH/USDT")
TIMEOUT_MS = 15000


def check_exchange(exchange_id):
    started = time.monotonic()
    exchange = None
    try:
        exchange_class = getattr(ccxt, exchange_id)
        exchange = exchange_class({
            "enableRateLimit": True,
            "timeout": TIMEOUT_MS,
            "options": {"defaultType": "spot"},
        })
        if not exchange.has.get("fetchTicker") or not exchange.has.get("fetchOHLCV"):
            raise RuntimeError("CCXT does not expose ticker and OHLCV methods")
        markets = exchange.load_markets()
        symbol = next(
            (candidate for candidate in SYMBOL_PREFERENCE
             if candidate in markets and supported_spot_market(markets[candidate])),
            None,
        )
        if symbol is None:
            raise RuntimeError("No supported active BTC/USDT or ETH/USDT spot market")
        ticker = exchange.fetch_ticker(symbol)
        if not isinstance(ticker, dict) or not valid_price(ticker.get("last")):
            raise RuntimeError("Ticker response has no valid positive last price")
        candles = exchange.fetch_ohlcv(symbol, timeframe=TIMEFRAME, limit=3)
        frame = pd.DataFrame(
            candles, columns=["timestamp", "open", "high", "low", "close", "volume"]
        )
        if len(frame) < 2 or not valid_ohlcv(frame):
            raise RuntimeError("OHLCV response is too short or failed validation")
        return {
            "exchange": exchange_id,
            "status": "PASS",
            "symbol": symbol,
            "ticker_last": float(ticker["last"]),
            "ohlcv_rows": len(frame),
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }
    except Exception as exc:
        return {
            "exchange": exchange_id,
            "status": "FAIL",
            "error": f"{type(exc).__name__}: {str(exc)[:240]}",
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }
    finally:
        if exchange is not None:
            try:
                exchange.close()
            except Exception:
                pass


def main():
    results = [check_exchange(exchange_id) for exchange_id in EXCHANGES]
    passed = sum(result["status"] == "PASS" for result in results)
    print(json.dumps({
        "scope": "unauthenticated read-only public spot ticker and 1h OHLCV",
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }, indent=2))
    return 0 if passed == len(EXCHANGES) else 1


if __name__ == "__main__":
    sys.exit(main())
