import unittest

from scanner.exchange_smoke import classify_failure
from scanner.scan import ticker_is_fresh


class ExchangeFailureClassificationTests(unittest.TestCase):
    def test_geo_and_access_restrictions_are_reported_as_blocked(self):
        for message in (
            "HTTP 403 Forbidden: configured to block access from your country",
            "HTTP 451: restricted location",
        ):
            with self.subTest(message=message):
                self.assertEqual(classify_failure(RuntimeError(message)), "BLOCKED")

    def test_unexpected_exchange_errors_remain_failures(self):
        self.assertEqual(classify_failure(TimeoutError("request timed out")), "FAIL")
        self.assertEqual(classify_failure(RuntimeError("invalid OHLCV payload")), "FAIL")

    def test_exchange_ticker_freshness_validation(self):
        now_ms = 1_800_000_000_000
        self.assertTrue(ticker_is_fresh({"last": 100, "timestamp": now_ms}, now_ms))
        self.assertFalse(ticker_is_fresh({"last": 100, "timestamp": now_ms - 600_001}, now_ms))
        self.assertFalse(ticker_is_fresh({"last": 100, "timestamp": now_ms + 120_000}, now_ms))


if __name__ == "__main__":
    unittest.main()
