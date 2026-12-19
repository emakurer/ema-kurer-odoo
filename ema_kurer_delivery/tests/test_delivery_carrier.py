"""Odoo TransactionCase tests.

These tests run under ``odoo-bin --test-enable``. They are skipped when Odoo is
not importable, so the same tests directory can be executed with unittest.
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

try:
    from odoo.exceptions import UserError
    from odoo.tests import TransactionCase, tagged
except ImportError:  # pragma: no cover - local unit-test path without Odoo
    TransactionCase = unittest.TestCase
    tagged = lambda *args, **kwargs: (lambda cls: cls)  # noqa: E731
    UserError = Exception
    ODOO_AVAILABLE = False
else:
    ODOO_AVAILABLE = True


@tagged("post_install", "-at_install")
@unittest.skipUnless(ODOO_AVAILABLE, "Odoo is not installed")
class TestEmaKurerDeliveryCarrier(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.country_dk = cls.env.ref("base.dk")
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "Anna Jensen",
                "street": "Diget 5",
                "city": "Køge",
                "zip": "4600",
                "country_id": cls.country_dk.id,
                "phone": "+4522334455",
                "email": "anna@example.com",
            }
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "EMA Test Parcel",
                "type": "consu",
                "weight": 1.2,
                "list_price": 100.0,
            }
        )
        cls.carrier = cls.env.ref("ema_kurer_delivery.delivery_carrier_ema_kurer")
        cls.carrier.sudo().ema_api_key = "ema_test_odoo_key"

    def _order(self, partner=None):
        partner = partner or self.partner
        return self.env["sale.order"].create(
            {
                "partner_id": partner.id,
                "partner_shipping_id": partner.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": self.product.id,
                            "product_uom_qty": 1,
                        },
                    )
                ],
            }
        )

    def test_rate_zealand_address(self):
        order = self._order()
        result = self.carrier.ema_kurer_rate_shipment(order)
        self.assertTrue(result["success"])
        self.assertEqual(result["price"], 49.0)

    def test_rate_rejects_jutland(self):
        partner = self.partner.copy({"zip": "8000", "city": "Aarhus"})
        result = self.carrier.ema_kurer_rate_shipment(self._order(partner))
        self.assertFalse(result["success"])
        self.assertTrue(result["error_message"])

    def test_send_shipping_stores_tracking_and_label(self):
        order = self._order()
        order.action_confirm()
        picking = order.picking_ids[:1]
        self.assertTrue(picking)
        picking.carrier_id = self.carrier

        parcel = {
            "id": "p1",
            "trackingNumber": "EMA261208A1B2C3",
            "status": "CREATED",
            "trackingUrl": "https://portal.emakurer.dk/track/tok",
        }

        with patch(
            "odoo.addons.ema_kurer_delivery.lib.api_client.EmaApiClient.create_shipment",
            return_value={"ok": True, "status": 201, "duplicate": False, "parcel": parcel, "warning": None},
        ), patch(
            "odoo.addons.ema_kurer_delivery.lib.api_client.EmaApiClient.label",
            return_value={"ok": True, "status": 200, "body": b"%PDF-ema", "content_type": "application/pdf"},
        ):
            result = self.carrier.ema_kurer_send_shipping(picking)

        self.assertEqual(result[0]["tracking_number"], "EMA261208A1B2C3")
        self.assertEqual(picking.carrier_tracking_ref, "EMA261208A1B2C3")
        self.assertEqual(picking.ema_tracking_url, "https://portal.emakurer.dk/track/tok")
        self.assertEqual(
            self.carrier.ema_kurer_get_tracking_link(picking),
            "https://portal.emakurer.dk/track/tok",
        )
        labels = self.env["ir.attachment"].search(
            [("res_model", "=", "stock.picking"), ("res_id", "=", picking.id), ("name", "=", "EMA-EMA261208A1B2C3.pdf")]
        )
        self.assertTrue(labels)

    def test_cancel_shipment(self):
        order = self._order()
        order.action_confirm()
        picking = order.picking_ids[:1]
        picking.write(
            {
                "carrier_id": self.carrier.id,
                "carrier_tracking_ref": "EMA261208A1B2C3",
                "ema_tracking_url": "https://portal.emakurer.dk/track/tok",
            }
        )
        with patch(
            "odoo.addons.ema_kurer_delivery.lib.api_client.EmaApiClient.cancel_shipment",
            return_value={"cancelled": True, "alreadyCancelled": False},
        ):
            self.carrier.ema_kurer_cancel_shipment(picking)
        self.assertFalse(picking.carrier_tracking_ref)

    def test_missing_api_key_raises_without_leaking(self):
        self.carrier.sudo().ema_api_key = False
        with self.assertRaises(UserError) as ctx:
            self.carrier.action_ema_kurer_test_connection()
        self.assertNotIn("ema_test_odoo_key", str(ctx.exception))
