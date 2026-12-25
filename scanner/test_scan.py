import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import ccxt

from scanner.scan import EXCHANGES, create_candidate, read_json, write_json, supported_spot_market, update_signal, valid_price, valid_quote_volume, ticker_quote_volume_usdt, valid_ohlcv, ticker_is_fresh, index_signals, validate_event_records, signal_is_expired, validate_signal_records
from scanner.indicators import INDICATOR_REGISTRY, calculate_indicators


class ExchangeCoverageTests(unittest.TestCase):
    def test_configures_ten_unique_ccxt_exchanges(self):
        self.assertEqual(len(EXCHANGES), 10)
        self.assertEqual(len(set(EXCHANGES)), 10)
        for exchange_id in EXCHANGES:
            self.assertTrue(hasattr(ccxt, exchange_id), exchange_id)

    def test_includes_requested_major_exchanges(self):
        for exchange_id in ("binance", "okx", "bybit", "bitget", "kucoin"):
            self.assertIn(exchange_id, EXCHANGES)


class MarketUniverseTests(unittest.TestCase):
    def market(self, **overrides):
        data = {"active": True, "quote": "USDT", "spot": True,
                "swap": False, "future": False, "contract": False, "base": "BTC"}
        data.update(overrides)
        return data

    def test_accepts_active_spot_pair(self):
        self.assertTrue(supported_spot_market(self.market()))

    def test_rejects_stablecoin_base(self):
        self.assertFalse(supported_spot_market(self.market(base="USDC")))

    def test_rejects_inactive_market(self):
        self.assertFalse(supported_spot_market(self.market(active=False)))

    def test_rejects_non_usdt_quote(self):
        self.assertFalse(supported_spot_market(self.market(quote="BTC")))

    def test_rejects_swap_and_contract_markets(self):
        self.assertFalse(supported_spot_market(self.market(spot=False, swap=True)))
        self.assertFalse(supported_spot_market(self.market(contract=True)))

    def test_rejects_leveraged_tokens(self):
        self.assertFalse(supported_spot_market(self.market(base="BTCUP")))
        self.assertFalse(supported_spot_market(self.market(base="ETH3L")))



class QuoteVolumeValidationTests(unittest.TestCase):
    def test_prefers_valid_quote_volume(self):
        self.assertEqual(ticker_quote_volume_usdt({"quoteVolume": "2500000", "baseVolume": 1, "last": 1}), 2500000.0)

    def test_derives_quote_volume_from_valid_base_volume_and_price(self):
        self.assertEqual(ticker_quote_volume_usdt({"quoteVolume": None, "baseVolume": "25", "last": "100000"}), 2500000.0)

    def test_rejects_malformed_fallback_fields_without_raising(self):
        invalid = [
            {"quoteVolume": None, "baseVolume": "bad", "last": "100"},
            {"quoteVolume": None, "baseVolume": 25, "last": "bad"},
            {"quoteVolume": None, "baseVolume": True, "last": 100},
            {"quoteVolume": None, "baseVolume": 25, "last": False},
            None,
        ]
        for ticker in invalid:
            self.assertIsNone(ticker_quote_volume_usdt(ticker), ticker)

    def test_accepts_finite_nonnegative_quote_volume(self):
        for value in (0, 1, "2500000.5"):
            self.assertTrue(valid_quote_volume(value), value)

    def test_rejects_invalid_quote_volume(self):
        for value in (None, "bad", True, False, -1, float("nan"), float("inf"), -float("inf")):
            self.assertFalse(valid_quote_volume(value), value)


class TickerFreshnessTests(unittest.TestCase):
    def test_accepts_recent_ticker(self):
        self.assertTrue(ticker_is_fresh({"last": 100, "timestamp": 9500}, now_ms=10000))

    def test_rejects_stale_ticker(self):
        self.assertFalse(ticker_is_fresh({"last": 100, "timestamp": 1}, now_ms=400000))

    def test_rejects_future_or_invalid_timestamp(self):
        self.assertFalse(ticker_is_fresh({"last": 100, "timestamp": 200000}, now_ms=100000))
        self.assertFalse(ticker_is_fresh({"last": 100, "timestamp": "bad"}, now_ms=100000))

    def test_missing_timestamp_remains_compatible_but_requires_valid_price(self):
        self.assertTrue(ticker_is_fresh({"last": 100}))
        self.assertFalse(ticker_is_fresh({"last": 0}))
        self.assertFalse(ticker_is_fresh({"last": True}))

    def test_rejects_nonfinite_and_boolean_timestamps(self):
        for stamp in (True, False, float("nan"), float("inf"), -float("inf"), 0, -1):
            self.assertFalse(ticker_is_fresh({"last": 100, "timestamp": stamp}, now_ms=100000))

    def test_enforces_staleness_and_future_skew_boundaries(self):
        now_ms = 1000000
        self.assertTrue(ticker_is_fresh({"last": 100, "timestamp": now_ms - 300000}, now_ms=now_ms))
        self.assertFalse(ticker_is_fresh({"last": 100, "timestamp": now_ms - 300001}, now_ms=now_ms))
        self.assertTrue(ticker_is_fresh({"last": 100, "timestamp": now_ms + 60000}, now_ms=now_ms))
        self.assertFalse(ticker_is_fresh({"last": 100, "timestamp": now_ms + 60001}, now_ms=now_ms))


class InputValidationTests(unittest.TestCase):
    def test_valid_price_rejects_nonfinite_and_nonpositive_values(self):
        for value in (None, "bad", True, False, 0, -1, float("nan"), float("inf"), -float("inf")):
            self.assertFalse(valid_price(value), value)
        self.assertTrue(valid_price("0.00001"))

    def test_ohlcv_rejects_nan_negative_volume_and_impossible_ranges(self):
        base = CandidateGenerationTests().candles()
        self.assertTrue(valid_ohlcv(base))
        bad = base.copy()
        bad.loc[0, "close"] = float("nan")
        self.assertFalse(valid_ohlcv(bad))
        bad = base.copy()
        bad.loc[0, "volume"] = -1
        self.assertFalse(valid_ohlcv(bad))
        bad = base.copy()
        bad.loc[0, "high"] = 1
        self.assertFalse(valid_ohlcv(bad))

    def test_ohlcv_rejects_duplicate_or_out_of_order_timestamps(self):
        base = CandidateGenerationTests().candles()
        base["timestamp"] = range(1, len(base) + 1)
        self.assertTrue(valid_ohlcv(base))
        duplicate = base.copy()
        duplicate.loc[2, "timestamp"] = duplicate.loc[1, "timestamp"]
        self.assertFalse(valid_ohlcv(duplicate))
        unordered = base.copy()
        unordered.loc[2, "timestamp"] = -1
        self.assertFalse(valid_ohlcv(unordered))

    def test_ohlcv_rejects_nonpositive_and_nonfinite_timestamps(self):
        base = CandidateGenerationTests().candles()
        base["timestamp"] = pd.Series(range(1, len(base) + 1), dtype="object")
        for invalid in (0, -1, float("nan"), float("inf"), -float("inf"), "bad"):
            bad = base.copy()
            bad.loc[3, "timestamp"] = invalid
            self.assertFalse(valid_ohlcv(bad), invalid)


class FreeIndicatorTests(unittest.TestCase):
    def candles(self, count=80):
        rows = []
        for i in range(count):
            close = 100 + i * 0.4 + (i % 5) * 0.15
            rows.append({"open": close - 0.2, "high": close + 0.8,
                         "low": close - 0.7, "close": close, "volume": 1000 + i})
        return pd.DataFrame(rows)

    def test_registry_indicators_are_all_free(self):
        self.assertGreaterEqual(len(INDICATOR_REGISTRY), 10)
        self.assertTrue(all(item["free"] is True for item in INDICATOR_REGISTRY))

    def test_calculates_trend_momentum_volatility_and_volume_indicators(self):
        result = calculate_indicators(self.candles())
        for key in ("sma_20", "ema_50", "rsi_14", "macd",
                    "bollinger_upper", "atr_14", "stochastic_k",
                    "adx_14", "vwap", "obv", "ichimoku_span_b"):
            self.assertIn(key, result)
            self.assertIsNotNone(result[key], key)
            self.assertTrue(math.isfinite(result[key]), key)
        self.assertEqual(result["calculated_from"], "closed OHLCV candles")

    def test_rejects_invalid_ohlcv_input(self):
        bad = self.candles()
        bad.loc[5, "volume"] = -1
        with self.assertRaises(ValueError):
            calculate_indicators(bad)


class CandidateGenerationTests(unittest.TestCase):
    def candles(self, count=61):
        rows = []
        for i in range(count):
            close = 100.0 + i
            rows.append({"open": close - 0.5, "high": close + 1.0,
                         "low": close - 1.0, "close": close, "volume": 1000.0})
        return pd.DataFrame(rows)

    @patch("scanner.scan.rsi")
    @patch("scanner.scan.ema")
    def test_candidate_uses_last_closed_candle_not_forming_candle(self, mock_ema, mock_rsi):
        df = self.candles()
        df.loc[df.index[-1], ["open", "high", "low", "close"]] = [998, 1000, 997, 999]
        mock_ema.side_effect = [
            pd.Series([12.0] * 60),
            pd.Series([11.0] * 60),
        ]
        mock_rsi.return_value = pd.Series([55.0] * 60)

        candidate = create_candidate("binance", "BTC/USDT", df, {})

        self.assertIsNotNone(candidate)
        self.assertEqual(candidate["entry"], 159.0)
        self.assertEqual(candidate["market_type"], "SPOT")
        self.assertIn("rsi_14", candidate["indicators"])
        self.assertIn("macd", candidate["indicators"])

    def test_candidate_requires_sixty_closed_candles(self):
        self.assertIsNone(create_candidate("binance", "BTC/USDT", self.candles(60), {}))


class SignalLifecycleTests(unittest.TestCase):
    def signal(self, side="LONG"):
        if side == "LONG":
            return {"side": side, "entry": 100.0, "stop_loss": 95.0,
                    "targets": [{"price": 105.0, "hit": False},
                                {"price": 110.0, "hit": False}],
                    "entry_hit": False, "status": "WAITING"}
        return {"side": side, "entry": 100.0, "stop_loss": 105.0,
                "targets": [{"price": 95.0, "hit": False},
                            {"price": 90.0, "hit": False}],
                "entry_hit": False, "status": "WAITING"}

    def test_long_entry_and_target_progress(self):
        s = update_signal(self.signal(), 99.0)
        self.assertTrue(s["entry_hit"])
        self.assertEqual(s["status"], "ENTRY_HIT")
        s = update_signal(s, 104.0)
        self.assertEqual(s["status"], "ENTRY_HIT")
        s = update_signal(s, 106.0)
        self.assertEqual(s["status"], "TARGET_HIT")
        self.assertTrue(s["targets"][0]["hit"])

    def test_long_stop_loss_closes_signal(self):
        s = update_signal(self.signal(), 94.0)
        self.assertEqual(s["status"], "STOP_LOSS")
        self.assertIn("closed_at", s)

    def test_short_entry_and_target_progress(self):
        s = update_signal(self.signal("SHORT"), 101.0)
        self.assertTrue(s["entry_hit"])
        s = update_signal(s, 94.0)
        self.assertEqual(s["status"], "TARGET_HIT")
        self.assertTrue(s["targets"][0]["hit"])

    def test_short_stop_loss_closes_signal(self):
        s = update_signal(self.signal("SHORT"), 106.0)
        self.assertEqual(s["status"], "STOP_LOSS")

    def test_invalid_price_does_not_mutate_signal(self):
        s = self.signal()
        original = json.loads(json.dumps(s))
        for price in (float("nan"), float("inf"), 0, -1):
            self.assertEqual(update_signal(s, price), original)

    def test_malformed_signal_levels_do_not_crash_or_mutate(self):
        malformed = []
        invalid_side = self.signal()
        invalid_side["side"] = "INVALID"
        malformed.append(invalid_side)
        invalid_entry = self.signal()
        invalid_entry["entry"] = "bad"
        malformed.append(invalid_entry)
        invalid_stop = self.signal()
        invalid_stop["stop_loss"] = float("nan")
        malformed.append(invalid_stop)
        invalid_targets = self.signal()
        invalid_targets["targets"] = None
        malformed.append(invalid_targets)
        invalid_target_price = self.signal()
        invalid_target_price["targets"] = [{"price": "bad", "hit": False}]
        malformed.append(invalid_target_price)
        invalid_target_flag = self.signal()
        invalid_target_flag["targets"] = [{"price": 105.0, "hit": "yes"}]
        malformed.append(invalid_target_flag)
        invalid_entry_flag = self.signal()
        invalid_entry_flag["entry_hit"] = "false"
        malformed.append(invalid_entry_flag)
        invalid_status = self.signal()
        invalid_status["status"] = "UNKNOWN"
        malformed.append(invalid_status)
        empty_targets = self.signal()
        empty_targets["targets"] = []
        malformed.append(empty_targets)
        long_bad_stop = self.signal()
        long_bad_stop["stop_loss"] = 101.0
        malformed.append(long_bad_stop)
        long_bad_target = self.signal()
        long_bad_target["targets"][0]["price"] = 99.0
        malformed.append(long_bad_target)
        long_unordered_targets = self.signal()
        long_unordered_targets["targets"] = [
            {"price": 110.0, "hit": False}, {"price": 105.0, "hit": False}
        ]
        malformed.append(long_unordered_targets)
        short_bad_levels = self.signal("SHORT")
        short_bad_levels["stop_loss"] = 99.0
        malformed.append(short_bad_levels)
        for signal in malformed:
            with self.subTest(signal=signal):
                original = dict(signal)
                original_targets = [dict(target) for target in signal.get("targets", [])] if isinstance(signal.get("targets"), list) else signal.get("targets")
                self.assertIs(update_signal(signal, 90.0), signal)
                self.assertEqual(signal.get("side"), original.get("side"))
                self.assertEqual(signal.get("entry"), original.get("entry"))
                if isinstance(original.get("stop_loss"), float) and math.isnan(original["stop_loss"]):
                    self.assertTrue(math.isnan(signal["stop_loss"]))
                else:
                    self.assertEqual(signal.get("stop_loss"), original.get("stop_loss"))
                self.assertEqual(signal.get("targets"), original_targets)

    def test_target_not_counted_before_entry(self):
        s = update_signal(self.signal(), 106.0)
        self.assertFalse(s["entry_hit"])
        self.assertFalse(s["targets"][0]["hit"])




class SignalEventLedgerTests(unittest.TestCase):
    def signal(self, **overrides):
        signal = {
            "id": "signal-1", "symbol": "BTC/USDT", "exchange": "binance",
            "side": "LONG", "status": "WAITING", "entry_hit": False,
            "targets": [{"price": 105.0, "hit": False}, {"price": 110.0, "hit": False}],
            "created_at": "2026-01-01T00:00:00+00:00",
            "updated_at": "2026-01-01T00:00:00+00:00",
        }
        signal.update(overrides)
        return signal

    def test_new_signal_creates_one_event(self):
        from scanner.scan import build_signal_events
        events = build_signal_events({}, {"signal-1": self.signal()})
        self.assertEqual([e["event_type"] for e in events], ["SIGNAL_CREATED"])

    def test_entry_and_target_transitions_are_separate_events(self):
        from scanner.scan import build_signal_events
        previous = {"signal-1": self.signal()}
        current = self.signal(entry_hit=True, status="TARGET_HIT",
            targets=[{"price": 105.0, "hit": True}, {"price": 110.0, "hit": False}],
            updated_at="2026-01-01T01:00:00+00:00")
        events = build_signal_events(previous, {"signal-1": current})
        self.assertEqual([e["event_type"] for e in events],
                         ["ENTRY_HIT", "TARGET_HIT", "STATUS_CHANGED"])
        self.assertEqual(events[1]["target_index"], 1)

    def test_stop_loss_is_recorded_as_terminal_event(self):
        from scanner.scan import build_signal_events
        previous = {"signal-1": self.signal(entry_hit=True, status="ENTRY_HIT")}
        current = self.signal(entry_hit=True, status="STOP_LOSS",
                              updated_at="2026-01-01T02:00:00+00:00")
        events = build_signal_events(previous, {"signal-1": current})
        self.assertEqual(events[0]["event_type"], "STOP_LOSS")
        self.assertEqual(events[0]["previous_status"], "ENTRY_HIT")

    def test_existing_event_records_are_not_modified_or_duplicated(self):
        from scanner.scan import build_signal_events
        previous = {"signal-1": self.signal()}
        current = self.signal(entry_hit=True, status="ENTRY_HIT",
                              updated_at="2026-01-01T01:00:00+00:00")
        first = build_signal_events(previous, {"signal-1": current})
        snapshot = [dict(event) for event in first]
        second = build_signal_events(previous, {"signal-1": current}, first)
        self.assertEqual(second, [])
        self.assertEqual(first, snapshot)

    def test_legacy_baseline_does_not_invent_past_events(self):
        from scanner.scan import build_signal_events
        legacy = self.signal()
        self.assertEqual(build_signal_events({"signal-1": legacy}, {"signal-1": legacy}), [])




class SignalExpiryValidationTests(unittest.TestCase):
    def test_expiry_uses_timezone_aware_creation_time(self):
        cutoff = pd.Timestamp("2026-01-02T00:00:00Z").to_pydatetime()
        self.assertTrue(signal_is_expired({"created_at": "2026-01-01T00:00:00+00:00"}, cutoff))
        self.assertFalse(signal_is_expired({"created_at": "2026-01-03T00:00:00+00:00"}, cutoff))

    def test_invalid_or_timezone_naive_creation_time_fails_closed(self):
        cutoff = pd.Timestamp("2026-01-02T00:00:00Z").to_pydatetime()
        for value in (None, "", "not-a-date", "2026-01-01T00:00:00"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(RuntimeError, "creation timestamp"):
                    signal_is_expired({"created_at": value}, cutoff)


class DataIntegrityTests(unittest.TestCase):
    def test_signal_record_validation_accepts_complete_signal(self):
        record = {"id": "s1", "exchange": "binance", "symbol": "BTC/USDT",
                  "side": "LONG", "status": "WAITING", "created_at": "2026-01-01T00:00:00+00:00",
                  "entry": 100, "stop_loss": 95, "entry_hit": False,
                  "targets": [{"price": 105, "hit": False}]}
        self.assertTrue(validate_signal_records([record], "live"))

    def test_signal_record_validation_rejects_missing_runtime_fields(self):
        record = {"id": "s1"}
        with self.assertRaisesRegex(RuntimeError, "incomplete"):
            validate_signal_records([record], "live")

    def test_signal_record_validation_rejects_inconsistent_lifecycle_flags(self):
        base = {"id": "s1", "exchange": "binance", "symbol": "BTC/USDT",
                "side": "LONG", "status": "WAITING", "created_at": "2026-01-01T00:00:00+00:00",
                "entry": 100, "stop_loss": 95, "entry_hit": False,
                "targets": [{"price": 105, "hit": False}, {"price": 110, "hit": False}]}
        cases = []
        bad_flag = dict(base, entry_hit="false")
        cases.append(bad_flag)
        status_without_entry = dict(base, status="TARGET_HIT")
        cases.append(status_without_entry)
        waiting_with_entry = dict(base, entry_hit=True)
        cases.append(waiting_with_entry)
        target_without_entry = dict(base, targets=[{"price": 105, "hit": True}])
        cases.append(target_without_entry)
        completed_early = dict(base, status="TARGETS_COMPLETE", entry_hit=True)
        cases.append(completed_early)
        target_without_hit = dict(base, status="TARGET_HIT", entry_hit=True)
        cases.append(target_without_hit)
        for record in cases:
            with self.subTest(record=record):
                with self.assertRaises(RuntimeError):
                    validate_signal_records([record], "live")

    def test_signal_record_validation_rejects_invalid_state_and_targets(self):
        base = {"id": "s1", "exchange": "binance", "symbol": "BTC/USDT",
                "side": "LONG", "status": "WAITING", "created_at": "2026-01-01T00:00:00+00:00",
                "entry": 100, "stop_loss": 95, "targets": [{"price": 105}]}
        for key, value in (("status", "UNKNOWN"), ("side", "SIDEWAYS"), ("targets", []),
                           ("targets", [{"price": "bad"}])):
            record = dict(base)
            record[key] = value
            with self.subTest(key=key, value=value):
                with self.assertRaises(RuntimeError):
                    validate_signal_records([record], "history")

    def test_signal_index_rejects_duplicate_ids(self):
        records = [{"id": "same"}, {"id": "same"}]
        with self.assertRaisesRegex(RuntimeError, "duplicate signal ID"):
            index_signals(records, "live")

    def test_signal_index_rejects_blank_and_unhashable_identifiers(self):
        for signal_id in ("", "   ", [], {}):
            with self.subTest(signal_id=signal_id):
                with self.assertRaisesRegex(RuntimeError, "record is invalid"):
                    index_signals([{"id": signal_id}], "live")

    def test_signal_index_accepts_unique_records(self):
        result = index_signals([{"id": "a"}, {"id": "b"}], "history")
        self.assertEqual(set(result), {"a", "b"})

    def test_event_ledger_rejects_duplicate_ids(self):
        first = {"event_id": "e1", "signal_id": "s1", "event_type": "SIGNAL_CREATED",
                 "occurred_at": "2026-01-01T00:00:00+00:00"}
        second = dict(first)
        with self.assertRaisesRegex(RuntimeError, "duplicate event ID"):
            validate_event_records([first, second])

    def test_event_ledger_rejects_blank_and_unhashable_identifiers(self):
        for event_id in ("", "   ", [], {}):
            with self.subTest(event_id=event_id):
                with self.assertRaisesRegex(RuntimeError, "invalid record"):
                    validate_event_records([{"event_id": event_id}])

    def test_event_ledger_rejects_unknown_types_and_invalid_timestamps(self):
        base = {"event_id": "e1", "signal_id": "s1", "event_type": "SIGNAL_CREATED",
                "occurred_at": "2026-01-01T00:00:00+00:00"}
        for key, value in (("event_type", "UNKNOWN_EVENT"),
                           ("occurred_at", "not-a-date"),
                           ("occurred_at", "2026-01-01T00:00:00")):
            record = dict(base, **{key: value})
            with self.subTest(key=key, value=value):
                with self.assertRaises(RuntimeError):
                    validate_event_records([record])

    def test_event_ledger_rejects_missing_required_fields(self):
        for missing in ("signal_id", "event_type", "occurred_at"):
            record = {"event_id": "e1", "signal_id": "s1", "event_type": "SIGNAL_CREATED",
                      "occurred_at": "2026-01-01T00:00:00+00:00"}
            del record[missing]
            with self.subTest(missing=missing):
                with self.assertRaisesRegex(RuntimeError, "invalid record"):
                    validate_event_records([record])

    def test_event_ledger_rejects_malformed_records(self):
        with self.assertRaisesRegex(RuntimeError, "invalid record"):
            validate_event_records([{"type": "TARGET_HIT"}])


class AtomicDataWriteTests(unittest.TestCase):
    def test_write_json_replaces_file_with_valid_json_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signals.json"
            path.write_text('{"old": true}')
            write_json(path, {"signals": [{"id": "new"}]})
            self.assertEqual(json.loads(path.read_text()), {"signals": [{"id": "new"}]})
            self.assertEqual(list(Path(directory).glob("*.tmp")), [])
            self.assertEqual(list(Path(directory).glob(".*.tmp")), [])

    def test_serialization_failure_preserves_original_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signals.json"
            path.write_text('{"safe": true}')
            with self.assertRaises(TypeError):
                write_json(path, {"not_json": object()})
            self.assertEqual(json.loads(path.read_text()), {"safe": True})
            self.assertEqual(list(Path(directory).glob(".*.tmp")), [])


class SafeDataReadTests(unittest.TestCase):
    def test_missing_file_uses_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'missing.json'
            self.assertEqual(read_json(path, {'signals': []}), {'signals': []})

    def test_corrupt_existing_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'signals.json'
            path.write_text('{\"signals\": [')
            with self.assertRaisesRegex(RuntimeError, 'Refusing to continue'):
                read_json(path, {'signals': []})

    def test_valid_json_is_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'signals.json'
            path.write_text(json.dumps({'signals': [{'id': 's1'}]}))
            self.assertEqual(read_json(path, {}), {'signals': [{'id': 's1'}]})


if __name__ == "__main__":
    unittest.main()
