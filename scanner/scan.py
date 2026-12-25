import json, os, time, uuid, math
from datetime import datetime, timezone, timedelta
from pathlib import Path

import ccxt
import pandas as pd
try:
    from .indicators import calculate_indicators
except ImportError:  # Support direct execution by the scheduled scanner script.
    from indicators import calculate_indicators

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "public" / "data"
LIVE_FILE = DATA / "signals.json"
HISTORY_FILE = DATA / "history.json"
EVENTS_FILE = DATA / "signal_events.json"

EXCHANGES = ["binance", "bybit", "okx", "bitget", "kucoin", "gate", "mexc", "htx", "bingx", "poloniex"]
TIMEFRAME = "1h"
MAX_SYMBOLS_PER_EXCHANGE = 15
MIN_QUOTE_VOLUME_USDT = 2_000_000
MIN_RR = 2.0
HISTORY_LIMIT = 5000
STALE_AFTER_MINUTES = 180

STABLE_BASES = {"USDT", "USDC", "BUSD", "TUSD", "FDUSD", "USDE", "DAI", "USDP", "PYUSD", "USDS", "USD1", "USDD", "USTC", "EURC", "EUR", "GBP", "TRY", "BRL"}
LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR", "2L", "2S", "3L", "3S", "5L", "5S")

def supported_spot_market(market):
    """Accept active USDT-quoted spot pairs only; reject stable bases/contracts."""
    if not market or not market.get("active", True):
        return False
    if market.get("quote") != "USDT" or not market.get("spot"):
        return False
    if market.get("swap") or market.get("future") or market.get("contract"):
        return False
    base = str(market.get("base") or "").upper()
    if not base or base in STABLE_BASES:
        return False
    if any(base.endswith(suffix) for suffix in LEVERAGED_SUFFIXES):
        return False
    return True

def now():
    return datetime.now(timezone.utc).isoformat()

def read_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        # Never replace an existing data file with an empty default after corruption.
        raise RuntimeError(f"Refusing to continue: cannot safely read {path.name}") from exc

def write_json(path, payload):
    """Atomically replace a JSON file without sharing a predictable temp path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with tmp.open("x", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        # Persist the directory entry where supported (e.g. POSIX runners).
        try:
            directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass

def ema(series, period):
    return series.ewm(span=period, adjust=False).mean()

def rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False).mean()
    rs = gain / loss.replace(0, 1e-12)
    return 100 - (100 / (1 + rs))

def valid_price(value):
    """Return whether an exchange price is a finite positive number."""
    if isinstance(value, bool):
        return False
    try:
        price = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(price) and price > 0

def valid_quote_volume(value):
    """Accept only finite, nonnegative numeric quote-volume values."""
    if isinstance(value, bool):
        return False
    try:
        volume = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(volume) and volume >= 0

def ticker_quote_volume_usdt(ticker):
    """Return validated USDT quote volume, deriving it safely when needed."""
    if not isinstance(ticker, dict):
        return None
    quote_volume = ticker.get("quoteVolume")
    if quote_volume is None:
        base_volume = ticker.get("baseVolume")
        last_price = ticker.get("last")
        if not valid_quote_volume(base_volume) or not valid_price(last_price):
            return None
        quote_volume = float(base_volume) * float(last_price)
    if not valid_quote_volume(quote_volume):
        return None
    return float(quote_volume)

def ticker_is_fresh(ticker, now_ms=None, max_age_ms=300000):
    """Reject invalid prices and timestamped tickers older than five minutes."""
    if not isinstance(ticker, dict) or not valid_price(ticker.get("last")):
        return False
    stamp = ticker.get("timestamp")
    # Some exchanges omit ticker timestamps; retain compatibility but freshness
    # cannot be independently verified for those responses.
    if stamp is None:
        return True
    if isinstance(stamp, bool):
        return False
    try:
        stamp = float(stamp)
    except (TypeError, ValueError):
        return False
    if not math.isfinite(stamp) or stamp <= 0:
        return False
    current = now_ms if now_ms is not None else time.time() * 1000
    return stamp <= current + 60000 and current - stamp <= max_age_ms

def valid_ohlcv(df):
    """Reject malformed candles before indicators are calculated."""
    required = ["open", "high", "low", "close", "volume"]
    if df is None or not set(required).issubset(df.columns) or len(df) < 2:
        return False
    values = df[required].apply(pd.to_numeric, errors="coerce")
    if values.isna().any().any() or not all(math.isfinite(float(value)) for value in values.to_numpy().ravel()):
        return False
    if (values[["open", "high", "low", "close"]] <= 0).any().any():
        return False
    if (values["volume"] < 0).any():
        return False
    if (values["high"] < values[["open", "low", "close"]].max(axis=1)).any():
        return False
    if (values["low"] > values[["open", "high", "close"]].min(axis=1)).any():
        return False
    if "timestamp" in df.columns:
        stamps = pd.to_numeric(df["timestamp"], errors="coerce")
        if (stamps.isna().any() or not all(math.isfinite(float(value)) for value in stamps)
                or (stamps <= 0).any() or stamps.duplicated().any()
                or not stamps.is_monotonic_increasing):
            return False
    return True

def create_candidate(exchange_name, symbol, df, ticker):
    # Conservative prototype conditions. Not a validated profitable strategy.
    if len(df) < 60 or not valid_ohlcv(df):
        return None
    # Ignore the currently-forming candle; only closed candles may create a signal.
    df = df.iloc[:-1].copy()
    if len(df) < 60 or not valid_ohlcv(df):
        return None
    close = df["close"]
    e20, e50 = ema(close, 20), ema(close, 50)
    rv = rsi(close).iloc[-1]
    last = float(close.iloc[-1])
    prev = float(close.iloc[-2])
    atr = (df["high"] - df["low"]).rolling(14).mean().iloc[-1]
    if pd.isna(atr) or not math.isfinite(float(atr)) or atr <= 0 or not valid_price(last) or not valid_price(prev):
        return None

    side = None
    if e20.iloc[-1] > e50.iloc[-1] and last > e20.iloc[-1] and 50 <= rv <= 67 and last > prev:
        side = "LONG"
        stop = last - 1.5 * float(atr)
        risk = last - stop
        targets = [last + risk * 1.5, last + risk * 2.0, last + risk * 3.0]
    elif e20.iloc[-1] < e50.iloc[-1] and last < e20.iloc[-1] and 33 <= rv <= 50 and last < prev:
        side = "SHORT"
        stop = last + 1.5 * float(atr)
        risk = stop - last
        targets = [last - risk * 1.5, last - risk * 2.0, last - risk * 3.0]
    else:
        return None

    if risk <= 0 or (abs(targets[-1] - last) / risk) < MIN_RR:
        return None

    indicator_snapshot = calculate_indicators(df)

    return {
        "id": str(uuid.uuid4()),
        "symbol": symbol,
        "exchange": exchange_name,
        "timeframe": TIMEFRAME,
        "side": side,
        "entry": round(last, 10),
        "stop_loss": round(stop, 10),
        "targets": [{"price": round(x, 10), "hit": False} for x in targets],
        "entry_hit": False,
        "status": "WAITING",
        "created_at": now(),
        "updated_at": now(),
        "last_price": round(last, 10),
        "data_source": "public exchange OHLCV",
        "market_type": "SPOT",
        "strategy_version": "prototype-0.2-spot-only",
        "indicators": indicator_snapshot
    }

def update_signal(signal, price):
    # Malformed stored records must not crash the full scan or create false hits.
    if not isinstance(signal, dict) or not valid_price(price):
        return signal
    side = signal.get("side")
    if side not in ("LONG", "SHORT"):
        return signal
    if not valid_price(signal.get("entry")) or not valid_price(signal.get("stop_loss")):
        return signal
    targets = signal.get("targets")
    valid_statuses = {"WAITING", "ENTRY_HIT", "TARGET_HIT", "STOP_LOSS", "TARGETS_COMPLETE", "EXPIRED", "CANCELLED"}
    if (not isinstance(signal.get("entry_hit"), bool)
            or signal.get("status") not in valid_statuses
            or not isinstance(targets, list) or not targets
            or any(
                not isinstance(target, dict) or not valid_price(target.get("price"))
                or not isinstance(target.get("hit", False), bool)
                for target in targets
            )):
        return signal
    entry_level = float(signal["entry"])
    stop_level = float(signal["stop_loss"])
    target_levels = [float(target["price"]) for target in targets]
    if side == "LONG":
        if stop_level >= entry_level or any(level <= entry_level for level in target_levels):
            return signal
        if target_levels != sorted(target_levels):
            return signal
    else:
        if stop_level <= entry_level or any(level >= entry_level for level in target_levels):
            return signal
        if target_levels != sorted(target_levels, reverse=True):
            return signal
    price = float(price)
    signal["last_price"] = price
    signal["updated_at"] = now()
    entry = float(signal["entry"])
    sl = float(signal["stop_loss"])

    # Entry is considered reached only after price crosses the entry level.
    if not signal.get("entry_hit"):
        if (side == "LONG" and price <= entry) or (side == "SHORT" and price >= entry):
            signal["entry_hit"] = True
            signal["status"] = "ENTRY_HIT"

    # Conservative intraperiod ambiguity rule: if SL and target are both crossed
    # within one polling interval, prioritize SL to avoid overstating performance.
    if signal.get("entry_hit"):
        stop_hit = price <= sl if side == "LONG" else price >= sl
        if stop_hit:
            signal["status"] = "STOP_LOSS"
            signal["closed_at"] = now()
            return signal

        for target in signal["targets"]:
            hit = price >= target["price"] if side == "LONG" else price <= target["price"]
            if hit and not target["hit"]:
                target["hit"] = True
                target["hit_at"] = now()

        if signal["targets"] and all(t["hit"] for t in signal["targets"]):
            signal["status"] = "TARGETS_COMPLETE"
            signal["closed_at"] = now()
        elif any(t["hit"] for t in signal["targets"]):
            signal["status"] = "TARGET_HIT"
    return signal

def signal_is_expired(signal, cutoff):
    """Validate creation time and determine expiry; malformed timestamps fail closed."""
    created_at = signal.get("created_at") if isinstance(signal, dict) else None
    if not isinstance(created_at, str) or not created_at:
        raise RuntimeError("Refusing to continue: signal creation timestamp is invalid")
    try:
        created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise RuntimeError("Refusing to continue: signal creation timestamp is invalid") from exc
    if created.tzinfo is None or created.utcoffset() is None:
        raise RuntimeError("Refusing to continue: signal creation timestamp has no timezone")
    return created < cutoff

def validate_signal_records(records, label):
    """Reject incomplete signal objects before scanner code indexes their fields."""
    valid_statuses = {"WAITING", "ENTRY_HIT", "TARGET_HIT", "STOP_LOSS", "TARGETS_COMPLETE", "EXPIRED", "CANCELLED"}
    for signal in records:
        if not isinstance(signal, dict):
            raise RuntimeError(f"Refusing to continue: {label} signal record is invalid")
        required_text = ("id", "exchange", "symbol", "side", "status", "created_at")
        if any(not isinstance(signal.get(key), str) or not signal[key].strip() for key in required_text):
            raise RuntimeError(f"Refusing to continue: {label} signal record is incomplete")
        if signal["side"] not in ("LONG", "SHORT") or signal["status"] not in valid_statuses:
            raise RuntimeError(f"Refusing to continue: {label} signal state is invalid")
        if not valid_price(signal.get("entry")) or not valid_price(signal.get("stop_loss")):
            raise RuntimeError(f"Refusing to continue: {label} signal prices are invalid")
        targets = signal.get("targets")
        if (not isinstance(signal.get("entry_hit"), bool)
                or not isinstance(targets, list) or not targets or any(
                    not isinstance(target, dict) or not valid_price(target.get("price"))
                    or not isinstance(target.get("hit", False), bool)
                    for target in targets
                )):
            raise RuntimeError(f"Refusing to continue: {label} signal targets or flags are invalid")
        entry, stop = float(signal["entry"]), float(signal["stop_loss"])
        levels = [float(target["price"]) for target in targets]
        if signal["side"] == "LONG":
            valid_levels = stop < entry and all(level > entry for level in levels) and levels == sorted(levels)
        else:
            valid_levels = stop > entry and all(level < entry for level in levels) and levels == sorted(levels, reverse=True)
        if not valid_levels:
            raise RuntimeError(f"Refusing to continue: {label} signal price levels are inconsistent")
        any_target_hit = any(target.get("hit", False) for target in targets)
        if (signal["status"] in ("ENTRY_HIT", "TARGET_HIT", "STOP_LOSS", "TARGETS_COMPLETE")
                or any_target_hit) and not signal["entry_hit"]:
            raise RuntimeError(f"Refusing to continue: {label} signal status conflicts with entry flag")
        if signal["status"] == "WAITING" and signal["entry_hit"]:
            raise RuntimeError(f"Refusing to continue: {label} waiting signal has a hit entry")
        if signal["status"] == "TARGETS_COMPLETE" and not all(target["hit"] for target in targets):
            raise RuntimeError(f"Refusing to continue: {label} completed signal has unhit targets")
        if signal["status"] == "TARGET_HIT" and not any(target["hit"] for target in targets):
            raise RuntimeError(f"Refusing to continue: {label} target status has no hit target")
    return True


def index_signals(records, label):
    """Validate signal records and reject duplicate IDs instead of silently overwriting."""
    indexed = {}
    for signal in records:
        signal_id = signal.get("id") if isinstance(signal, dict) else None
        if not isinstance(signal_id, str) or not signal_id.strip():
            raise RuntimeError(f"Refusing to continue: {label} signal record is invalid")
        if signal_id in indexed:
            raise RuntimeError(f"Refusing to continue: duplicate signal ID in {label}")
        indexed[signal_id] = signal
    return indexed

def validate_event_records(events):
    """Validate event shape and uniqueness before appending to the ledger."""
    seen = set()
    for event in events:
        event_id = event.get("event_id") if isinstance(event, dict) else None
        required_fields = ("signal_id", "event_type", "occurred_at")
        valid_event_types = {
            "SIGNAL_CREATED", "ENTRY_HIT", "TARGET_HIT", "STOP_LOSS",
            "TARGETS_COMPLETE", "SIGNAL_EXPIRED", "SIGNAL_CANCELLED", "STATUS_CHANGED",
        }
        if (not isinstance(event_id, str) or not event_id.strip()
                or any(not isinstance(event.get(key), str) or not event[key].strip()
                       for key in required_fields)
                or event.get("event_type") not in valid_event_types):
            raise RuntimeError("Refusing to continue: event ledger contains an invalid record")
        try:
            occurred = datetime.fromisoformat(event["occurred_at"].replace("Z", "+00:00"))
        except ValueError as exc:
            raise RuntimeError("Refusing to continue: event timestamp is invalid") from exc
        if occurred.tzinfo is None or occurred.utcoffset() is None:
            raise RuntimeError("Refusing to continue: event timestamp has no timezone")
        if event_id in seen:
            raise RuntimeError("Refusing to continue: duplicate event ID in ledger")
        seen.add(event_id)
    return True

def build_signal_events(previous_signals, current_signals, existing_events=None):
    """Return newly observed lifecycle events without mutating prior records."""
    import hashlib
    existing_events = existing_events or []
    known_ids = {event.get("event_id") for event in existing_events}
    events = []

    def add(signal, event_type, details=None):
        payload = {
            "signal_id": signal.get("id"), "event_type": event_type,
            "occurred_at": signal.get("updated_at") or signal.get("created_at") or now(),
            "symbol": signal.get("symbol"), "exchange": signal.get("exchange"),
            "side": signal.get("side"), "status": signal.get("status"),
        }
        if details:
            payload.update(details)
        fingerprint = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        event_id = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
        if event_id not in known_ids:
            payload["event_id"] = event_id
            events.append(payload)
            known_ids.add(event_id)

    for signal_id, current in current_signals.items():
        previous = previous_signals.get(signal_id)
        if previous is None:
            add(current, "SIGNAL_CREATED")
            continue
        if not previous.get("entry_hit") and current.get("entry_hit"):
            add(current, "ENTRY_HIT")
        old_targets, new_targets = previous.get("targets") or [], current.get("targets") or []
        for index, target in enumerate(new_targets):
            old_hit = index < len(old_targets) and bool(old_targets[index].get("hit"))
            if not old_hit and target.get("hit"):
                add(current, "TARGET_HIT", {"target_index": index + 1, "target_price": target.get("price")})
        old_status, new_status = previous.get("status"), current.get("status")
        if old_status != new_status:
            event_type = {
                "STOP_LOSS": "STOP_LOSS", "TARGETS_COMPLETE": "TARGETS_COMPLETE",
                "EXPIRED": "SIGNAL_EXPIRED", "CANCELLED": "SIGNAL_CANCELLED",
            }.get(new_status, "STATUS_CHANGED")
            add(current, event_type, {"previous_status": old_status, "new_status": new_status})
    return events


def fetch_exchange(exchange_id):
    cls = getattr(ccxt, exchange_id)
    ex = cls({"enableRateLimit": True, "timeout": 20000})
    if not ex.has.get("fetchTickers") or not ex.has.get("fetchOHLCV"):
        raise RuntimeError(f"{exchange_id} does not support the required public ticker/OHLCV methods")
    ex.load_markets()
    tickers = ex.fetch_tickers()
    candidates = []
    for symbol, market in ex.markets.items():
        if not supported_spot_market(market):
            continue
        ticker = tickers.get(symbol) or {}
        quote_volume = ticker_quote_volume_usdt(ticker)
        if quote_volume is not None and quote_volume >= MIN_QUOTE_VOLUME_USDT:
            candidates.append((symbol, quote_volume))
    candidates.sort(key=lambda x: x[1], reverse=True)
    return ex, [s for s, _ in candidates[:MAX_SYMBOLS_PER_EXCHANGE]], tickers

def main():
    DATA.mkdir(exist_ok=True)
    live = read_json(LIVE_FILE, {"updated_at": None, "signals": []})
    history = read_json(HISTORY_FILE, {"updated_at": None, "signals": []})
    if not isinstance(live, dict) or not isinstance(live.get("signals"), list):
        raise RuntimeError("Refusing to continue: signals.json has an invalid structure")
    if not isinstance(history, dict) or not isinstance(history.get("signals"), list):
        raise RuntimeError("Refusing to continue: history.json has an invalid structure")
    validate_signal_records(live["signals"], "live")
    validate_signal_records(history["signals"], "history")
    current = index_signals(live["signals"], "live")
    previous = json.loads(json.dumps(current))
    event_ledger = read_json(EVENTS_FILE, {"events": []})
    if not isinstance(event_ledger, dict) or not isinstance(event_ledger.get("events", []), list):
        raise RuntimeError("Refusing to continue: signal_events.json has an invalid structure")
    events = event_ledger.get("events", [])
    validate_event_records(events)
    archived = index_signals(history["signals"], "history")

    # Refresh existing active signals using public tickers where possible.
    for exid in EXCHANGES:
        try:
            ex = getattr(ccxt, exid)({"enableRateLimit": True, "timeout": 20000})
            tickers = ex.fetch_tickers()
            for sid, sig in list(current.items()):
                if sig["exchange"] != exid or sig["status"] in ("STOP_LOSS","TARGETS_COMPLETE","EXPIRED","CANCELLED"):
                    continue
                ticker = tickers.get(sig["symbol"], {})
                price = ticker.get("last")
                if ticker_is_fresh(ticker):
                    current[sid] = update_signal(sig, float(price))
        except Exception as e:
            print(f"[WARN] {exid} ticker refresh failed: {type(e).__name__}: {e}")

    # Generate new candidates. Do not force a quota.
    for exid in EXCHANGES:
        try:
            ex, symbols, tickers = fetch_exchange(exid)
            for symbol in symbols:
                try:
                    candles = ex.fetch_ohlcv(symbol, timeframe=TIMEFRAME, limit=101)
                    df = pd.DataFrame(candles, columns=["timestamp","open","high","low","close","volume"])
                    ticker = tickers.get(symbol, {})
                    last_price = ticker.get("last")
                    if not ticker_is_fresh(ticker):
                        continue
                    candidate = create_candidate(exid, symbol, df, ticker)
                    if candidate:
                        # Avoid duplicate open signals for same exchange/symbol/side.
                        exists = any(s["exchange"] == exid and s["symbol"] == symbol and
                                     s["side"] == candidate["side"] and
                                     s["status"] not in ("STOP_LOSS","TARGETS_COMPLETE","EXPIRED","CANCELLED")
                                     for s in current.values())
                        if not exists:
                            current[candidate["id"]] = candidate
                except Exception as e:
                    print(f"[WARN] candle fetch failed {exid} {symbol}: {type(e).__name__}")
                time.sleep(max(0.05, ex.rateLimit / 1000))
        except Exception as e:
            print(f"[WARN] exchange scan failed {exid}: {type(e).__name__}: {e}")

    # Expire old open signals; do not leave stale signals looking active.
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    for sig in current.values():
        if sig["status"] not in ("STOP_LOSS","TARGETS_COMPLETE","EXPIRED","CANCELLED"):
            if signal_is_expired(sig, cutoff):
                sig["status"] = "EXPIRED"
                sig["closed_at"] = now()
                sig["updated_at"] = now()

    # Append lifecycle events; previously written event records are never edited.
    events.extend(build_signal_events(previous, current, events))

    # Merge all known signals into archive, preserving latest known state per signal.
    for sig in current.values():
        archived[sig["id"]] = sig
    all_history = sorted(archived.values(), key=lambda x: x.get("created_at",""))[-HISTORY_LIMIT:]
    active = [s for s in current.values() if s["status"] not in ("STOP_LOSS","TARGETS_COMPLETE","EXPIRED","CANCELLED")]

    write_json(LIVE_FILE, {"updated_at": now(), "signals": sorted(active, key=lambda x:x["created_at"], reverse=True)})
    write_json(HISTORY_FILE, {"updated_at": now(), "signals": all_history})
    write_json(EVENTS_FILE, {"updated_at": now(), "events": events})
    print(f"Scan finished. Active: {len(active)} | Archived: {len(all_history)}")

if __name__ == "__main__":
    main()
