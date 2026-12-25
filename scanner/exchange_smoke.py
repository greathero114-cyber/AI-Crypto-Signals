"""Read-only public API smoke checks for the configured CCXT exchanges.

This verifies endpoint reachability and basic spot ticker/OHLCV shape only.
It does not place orders, authenticate, or certify trading availability.
"""
import json
import sys
import time

import ccxt
import pandas as pd

from scanner.scan import EXCHANGES, supported_spot_market, ticker_is_fresh, valid_ohlcv, valid_price

TIMEFRAME = "1h"
SYMBOL_PREFERENCE = ("BTC/USDT", "ETH/USDT")
TIMEOUT_MS = 15000


def classify_failure(exc):
    """Separate access restrictions from unexpected API/data failures."""
    status = getattr(exc, "http_status", None)
    message = str(exc).lower()
    if status in (403, 451) or any(
        marker in message for marker in ("403 forbidden", "451", "restricted location",
                                         "configured to block access from your country")
    ):
        return "BLOCKED"
    return "FAIL"


def ticker_result_status(ticker):
    """Do not call timestamp-less tickers fully verified."""
    return "PASS" if ticker.get("timestamp") is not None else "PASS_UNVERIFIED_TIMESTAMP"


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
        if not ticker_is_fresh(ticker):
            raise RuntimeError("Ticker response is stale or has an invalid timestamp")
        candles = exchange.fetch_ohlcv(symbol, timeframe=TIMEFRAME, limit=3)
        frame = pd.DataFrame(
            candles, columns=["timestamp", "open", "high", "low", "close", "volume"]
        )
        if len(frame) < 2 or not valid_ohlcv(frame):
            raise RuntimeError("OHLCV response is too short or failed validation")
        return {
            "exchange": exchange_id,
            "status": ticker_result_status(ticker),
            "symbol": symbol,
            "ticker_last": float(ticker["last"]),
            "ticker_timestamp_verified": ticker.get("timestamp") is not None,
            "ohlcv_rows": len(frame),
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }
    except Exception as exc:
        return {
            "exchange": exchange_id,
            "status": classify_failure(exc),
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
    unverified = sum(result["status"] == "PASS_UNVERIFIED_TIMESTAMP" for result in results)
    blocked = sum(result["status"] == "BLOCKED" for result in results)
    failed = sum(result["status"] == "FAIL" for result in results)
    print(json.dumps({
        "scope": "unauthenticated read-only public spot ticker and 1h OHLCV",
        "passed_with_verified_ticker_timestamp": passed,
        "passed_without_exchange_ticker_timestamp": unverified,
        "blocked_by_access_policy_or_region": blocked,
        "unexpected_failures": failed,
        "results": results,
    }, indent=2))
    # Access-policy blocks are reported distinctly; only unexpected errors fail CI.
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
