import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from helpers import MODULE_ROOT  # noqa: F401
from lib.coverage import is_denmark, is_evening_postcode, is_sjaelland, normalize_postcode

CPH = ZoneInfo("Europe/Copenhagen")


class CoverageTests(unittest.TestCase):
    def test_normalize_accepts_dk_prefix_and_spaces(self):
        self.assertEqual(normalize_postcode("2100"), 2100)
        self.assertEqual(normalize_postcode("DK-4600"), 4600)
        self.assertEqual(normalize_postcode(" 4000 "), 4000)
        self.assertEqual(normalize_postcode("0999"), 999)
        self.assertFalse(is_evening_postcode("DK", "0999"))
        self.assertIsNone(normalize_postcode(""))
        self.assertIsNone(normalize_postcode("SE-11122"))

    def test_zealand_open_postcodes(self):
        for postcode in (1000, 2100, 3699, 4000, 4600, 4780, 4793):
            self.assertTrue(is_sjaelland(postcode), postcode)
            self.assertTrue(is_evening_postcode("DK", str(postcode)))

    def test_excluded_postcodes(self):
        for postcode in (3700, 3760, 3800, 3900, 4244, 4245, 4305, 4592, 4800, 5000, 8000):
            self.assertFalse(is_sjaelland(postcode), postcode)
            self.assertFalse(is_evening_postcode("DK", str(postcode)))

    def test_sweden_is_excluded(self):
        self.assertFalse(is_denmark("SE"))
        self.assertFalse(is_evening_postcode("SE", "2100"))
        self.assertTrue(is_denmark("DNK"))
        self.assertTrue(is_denmark("Danmark"))


if __name__ == "__main__":
    unittest.main()
