import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from helpers import MODULE_ROOT  # noqa: F401
from lib.payload import SOURCE, build_parcel_payload, payload_is_complete, weight_is_allowed
from lib.price import parse_price_dkk
from lib.rating import rate_destination

CPH = ZoneInfo("Europe/Copenhagen")
BEFORE = datetime(2026, 12, 8, 14, 0, tzinfo=CPH)


class PayloadTests(unittest.TestCase):
    def test_payload_matches_live_api_fields(self):
        payload = build_parcel_payload(
            {
                "orderReference": "S00042",
                "recipientName": "Anna Jensen",
                "recipientPhone": "+4522334455",
                "recipientEmail": "anna@example.com",
                "recipientCompany": "Butik ApS",
                "deliveryAddress": "Diget 5",
                "deliveryAddress2": "2. tv",
                "deliveryCity": "Køge",
                "deliveryPostal": "4600",
                "weightKg": 1.2345,
            }
        )
        self.assertEqual(payload["serviceType"], "SAME_DAY_EVENING")
        self.assertEqual(payload["source"], SOURCE)
        self.assertEqual(payload["source"], "api_v1")
        self.assertEqual(payload["weightKg"], 1.234)
        self.assertEqual(payload["deliveryAddress2"], "2. tv")
        self.assertTrue(payload_is_complete(payload))

    def test_optional_fields_are_omitted(self):
        payload = build_parcel_payload(
            {
                "orderReference": "S1",
                "recipientName": "A",
                "deliveryAddress": "Gade 1",
                "deliveryPostal": "2100",
            }
        )
        self.assertNotIn("recipientPhone", payload)
        self.assertNotIn("weightKg", payload)

    def test_weight_limit(self):
        self.assertTrue(weight_is_allowed(None))
        self.assertTrue(weight_is_allowed(0))
        self.assertTrue(weight_is_allowed(11))
        self.assertFalse(weight_is_allowed(11.01))


class PriceAndRatingTests(unittest.TestCase):
    def test_price_parse(self):
        self.assertEqual(parse_price_dkk("49,00 kr"), "49.00")
        self.assertEqual(parse_price_dkk(49), "49.00")
        self.assertIsNone(parse_price_dkk("abc"))
        self.assertIsNone(parse_price_dkk(-1))

    def test_rate_success_for_zealand(self):
        result = rate_destination(
            country="DK",
            postcode="4600",
            price=49.0,
            cutoff="15:00",
            now=BEFORE,
            weight_kg=2.0,
            currency="DKK",
            lang="da",
        )
        self.assertTrue(result["success"])
        self.assertEqual(result["price"], 49.0)
        self.assertIn("18:15–22:30", result["warning_message"])

    def test_rate_fails_outside_zealand_and_denmark(self):
        aarhus = rate_destination(
            country="DK",
            postcode="8000",
            price=49.0,
            cutoff="15:00",
            now=BEFORE,
            lang="en",
        )
        self.assertFalse(aarhus["success"])
        self.assertIn("Zealand", aarhus["error_message"])

        sweden = rate_destination(
            country="SE",
            postcode="2100",
            price=49.0,
            cutoff="15:00",
            now=BEFORE,
            lang="da",
        )
        self.assertFalse(sweden["success"])
        self.assertIn("Danmark", sweden["error_message"])

    def test_rate_fails_overweight_and_foreign_currency(self):
        heavy = rate_destination(
            country="DK",
            postcode="2100",
            price=49.0,
            cutoff="15:00",
            now=BEFORE,
            weight_kg=12,
            lang="en",
        )
        self.assertFalse(heavy["success"])
        euro = rate_destination(
            country="DK",
            postcode="2100",
            price=49.0,
            cutoff="15:00",
            now=BEFORE,
            currency="EUR",
            lang="en",
        )
        self.assertFalse(euro["success"])


if __name__ == "__main__":
    unittest.main()
