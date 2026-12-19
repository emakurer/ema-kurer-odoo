import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from helpers import MODULE_ROOT  # noqa: F401
from lib.cutoff import (
    checkout_label,
    delivery_day,
    delivery_sentence,
    is_before_cutoff,
    normalize_cutoff,
)

CPH = ZoneInfo("Europe/Copenhagen")
UTC = ZoneInfo("UTC")


class CutoffTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_cutoff("9:05"), "09:05")
        self.assertEqual(normalize_cutoff("15:00"), "15:00")
        self.assertEqual(normalize_cutoff("25:00"), "15:00")
        self.assertEqual(normalize_cutoff(""), "15:00")

    def test_strict_cutoff(self):
        before = datetime(2026, 12, 8, 14, 59, tzinfo=CPH)
        at = datetime(2026, 12, 8, 15, 0, tzinfo=CPH)
        after = datetime(2026, 12, 8, 15, 1, tzinfo=CPH)
        self.assertTrue(is_before_cutoff("15:00", before))
        self.assertFalse(is_before_cutoff("15:00", at))
        self.assertFalse(is_before_cutoff("15:00", after))

    def test_utc_converts_to_copenhagen(self):
        still_open = datetime(2026, 12, 8, 13, 59, tzinfo=UTC)
        closed = datetime(2026, 12, 8, 14, 0, tzinfo=UTC)
        self.assertTrue(is_before_cutoff("15:00", still_open))
        self.assertFalse(is_before_cutoff("15:00", closed))

    def test_weekday_before_cutoff_is_same_evening(self):
        before = datetime(2026, 12, 8, 14, 59, tzinfo=CPH)
        self.assertEqual(delivery_day("15:00", before).date().isoformat(), "2026-12-08")
        self.assertEqual(checkout_label("15:00", before), "EMA Kurer – levering i aften")
        self.assertIn("18:15–22:30", delivery_sentence("15:00", before))

    def test_after_cutoff_rolls_to_next_weekday(self):
        after = datetime(2026, 12, 8, 15, 1, tzinfo=CPH)
        self.assertEqual(delivery_day("15:00", after).date().isoformat(), "2026-12-09")
        self.assertEqual(checkout_label("15:00", after), "EMA Kurer – levering onsdag aften")

    def test_friday_after_cutoff_and_weekend_roll_to_monday(self):
        friday_late = datetime(2026, 12, 11, 16, 0, tzinfo=CPH)
        saturday = datetime(2026, 12, 12, 10, 0, tzinfo=CPH)
        sunday = datetime(2026, 12, 13, 10, 0, tzinfo=CPH)
        self.assertEqual(delivery_day("15:00", friday_late).date().isoformat(), "2026-12-14")
        self.assertEqual(delivery_day("15:00", saturday).date().isoformat(), "2026-12-14")
        self.assertEqual(delivery_day("15:00", sunday).date().isoformat(), "2026-12-14")
        self.assertEqual(checkout_label("15:00", saturday), "EMA Kurer – levering mandag aften")


if __name__ == "__main__":
    unittest.main()
