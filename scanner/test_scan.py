import unittest
from unittest.mock import patch

import pandas as pd

from scanner.scan import create_candidate, supported_spot_market, update_signal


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

    def test_target_not_counted_before_entry(self):
        s = update_signal(self.signal(), 106.0)
        self.assertFalse(s["entry_hit"])
        self.assertFalse(s["targets"][0]["hit"])


if __name__ == "__main__":
    unittest.main()
