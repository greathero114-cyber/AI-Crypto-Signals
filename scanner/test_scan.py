import unittest

from scanner.scan import supported_spot_market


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


if __name__ == "__main__":
    unittest.main()
