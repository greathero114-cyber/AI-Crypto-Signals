import unittest

from scanner.exchange_smoke import classify_failure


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


if __name__ == "__main__":
    unittest.main()
