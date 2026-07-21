import unittest

from skills.startup_boss_data_fetcher.normalizer import (
    normalize_amount,
    normalize_date,
    normalize_duration,
    normalize_quantity,
)


class TestNormalizer(unittest.TestCase):
    def test_duration_unit_conversion(self):
        self.assertEqual(normalize_duration("3600000毫秒"), 1.0)
        self.assertEqual(normalize_duration("3600秒"), 1.0)
        self.assertEqual(normalize_duration("60分钟"), 1.0)
        self.assertEqual(normalize_duration("1.25小时"), 1.25)
        self.assertEqual(normalize_duration({"value": 7200, "unit": "seconds"}), 2.0)

    def test_amount_conversion(self):
        self.assertEqual(normalize_amount("100000"), 100000.0)
        self.assertEqual(normalize_amount("10万"), 100000.0)
        self.assertEqual(normalize_amount("10.5万"), 105000.0)
        self.assertEqual(normalize_amount("¥100000"), 100000.0)

    def test_date_and_quantity_conversion(self):
        self.assertEqual(normalize_date("20260707"), "2026-07-07")
        self.assertEqual(normalize_quantity("12.8"), 12)


if __name__ == "__main__":
    unittest.main()
