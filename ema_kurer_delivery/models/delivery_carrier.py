import base64
import logging
from datetime import datetime

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from odoo.addons.ema_kurer_delivery.lib.api_client import EmaApiClient, EmaApiError
from odoo.addons.ema_kurer_delivery.lib.cutoff import DEFAULT_CUTOFF, normalize_cutoff
from odoo.addons.ema_kurer_delivery.lib.payload import (
    MAX_WEIGHT_KG,
    build_parcel_payload,
    payload_is_complete,
    weight_is_allowed,
)
from odoo.addons.ema_kurer_delivery.lib.price import DEFAULT_PRICE_DKK
from odoo.addons.ema_kurer_delivery.lib.rating import rate_destination

_logger = logging.getLogger(__name__)


class DeliveryCarrier(models.Model):
    _inherit = "delivery.carrier"

    delivery_type = fields.Selection(
        selection_add=[("ema_kurer", "EMA Kurer")],
        ondelete={"ema_kurer": "set default"},
    )
    ema_api_key = fields.Char(
        string="EMA Kurer API Key",
        copy=False,
        groups="base.group_system",
        help="Webshop API key from portal.emakurer.dk. The key is stored on the server and is never shown to customers.",
    )
    ema_api_url = fields.Char(
        string="EMA Kurer API URL",
        default="https://api.emakurer.dk",
        help="Leave the default unless EMA Kurer has given you another host.",
    )
    ema_rate_price = fields.Float(
        string="EMA Kurer Price (DKK)",
        default=DEFAULT_PRICE_DKK,
        help="Amount charged at checkout, in DKK. Default 49.00.",
    )
    ema_cutoff_time = fields.Char(
        string="Cut-off (Europe/Copenhagen)",
        default=DEFAULT_CUTOFF,
        help="Danish local time. After this time, and on Saturday or Sunday, checkout promises the next weekday evening.",
    )

    @api.depends("delivery_type")
    def _compute_can_generate_return(self):
        super()._compute_can_generate_return()
        for carrier in self:
            if carrier.delivery_type == "ema_kurer":
                carrier.can_generate_return = False

    @api.constrains("ema_rate_price")
    def _check_ema_rate_price(self):
        for carrier in self:
            if carrier.delivery_type == "ema_kurer" and carrier.ema_rate_price < 0:
                raise UserError(_("The EMA Kurer price cannot be negative."))

    @api.onchange("ema_cutoff_time")
    def _onchange_ema_cutoff_time(self):
        for carrier in self:
            if carrier.ema_cutoff_time:
                carrier.ema_cutoff_time = normalize_cutoff(carrier.ema_cutoff_time)

    def _ema_lang(self):
        lang = (self.env.lang or self.env.context.get("lang") or "da_DK").lower()
        return "en" if lang.startswith("en") else "da"

    def _ema_client(self):
        self.ensure_one()
        key = (self.sudo().ema_api_key or "").strip()
        if not key:
            raise UserError(_("Enter the EMA Kurer API key from portal.emakurer.dk."))
        return EmaApiClient(api_key=key, base_url=self.ema_api_url or "https://api.emakurer.dk")

    def _ema_safe_error(self, err):
        message = err.message if isinstance(err, EmaApiError) else str(err)
        key = (self.sudo().ema_api_key or "").strip()
        if key:
            message = message.replace(key, "***")
        return message

    def action_ema_kurer_test_connection(self):
        self.ensure_one()
        if self.delivery_type != "ema_kurer":
            raise UserError(_("This action is only available on an EMA Kurer delivery method."))
        try:
            health = self._ema_client().health()
        except (EmaApiError, UserError) as err:
            message = self._ema_safe_error(err) if isinstance(err, EmaApiError) else str(err)
            _logger.warning("EMA Kurer connection test failed with HTTP %s", getattr(err, "status", 0))
            raise UserError(message) from None
        except Exception:
            _logger.exception("EMA Kurer connection test failed")
            raise UserError(_("EMA Kurer could not be reached. Check the API URL and try again.")) from None

        mode = _("test") if health.get("test") else _("live")
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("EMA Kurer"),
                "message": _("Connection succeeded. The API key is a %s key.") % mode,
                "type": "success",
                "sticky": False,
            },
        }

    def ema_kurer_rate_shipment(self, order):
        self.ensure_one()
        partner = order.partner_shipping_id
        country = partner.country_id.code if partner and partner.country_id else ""
        postcode = partner.zip if partner else ""
        currency = order.currency_id.name if order.currency_id else "DKK"
        weight = 0.0
        if hasattr(order, "_get_estimated_weight"):
            weight = order._get_estimated_weight() or 0.0
        result = rate_destination(
            country=country,
            postcode=postcode,
            price=self.ema_rate_price,
            cutoff=self.ema_cutoff_time or DEFAULT_CUTOFF,
            now=datetime.now(),
            weight_kg=weight,
            currency=currency,
            lang=self._ema_lang(),
        )
        if result["success"] and not (self.sudo().ema_api_key or "").strip():
            return {
                "success": False,
                "price": 0.0,
                "error_message": _("EMA Kurer is not configured. Enter the API key on the delivery method."),
                "warning_message": False,
            }
        return result

    def ema_kurer_send_shipping(self, pickings):
        self.ensure_one()
        results = []
        for picking in pickings:
            results.append(self._ema_kurer_send_one(picking))
        return results

    def _ema_kurer_send_one(self, picking):
        picking.ensure_one()
        if picking.carrier_tracking_ref:
            tracking = picking.carrier_tracking_ref.split(",")[0].strip()
            self._ema_attach_label(picking, tracking)
            return {
                "exact_price": picking.carrier_price or self.ema_rate_price,
                "tracking_number": tracking,
            }

        payload = build_parcel_payload(self._ema_fields_from_picking(picking))
        if not payload_is_complete(payload):
            raise UserError(_("The delivery address is missing a name, street or postcode."))
        weight = payload.get("weightKg") or self._ema_picking_weight(picking)
        if not weight_is_allowed(weight):
            raise UserError(
                _("EMA Kurer accepts dry parcels of at most %s kg.") % int(MAX_WEIGHT_KG)
            )

        try:
            created = self._ema_client().create_shipment(payload)
        except EmaApiError as err:
            _logger.warning(
                "EMA Kurer parcel create failed for picking %s (HTTP %s, code %s)",
                picking.name,
                err.status,
                err.code,
            )
            raise UserError(self._ema_safe_error(err)) from None

        parcel = created["parcel"]
        tracking = parcel["trackingNumber"]
        tracking_url = parcel.get("trackingUrl") or ""
        picking.write(
            {
                "carrier_tracking_ref": tracking,
                "ema_tracking_url": tracking_url,
            }
        )
        self._ema_attach_label(picking, tracking)
        warning = created.get("warning")
        if isinstance(warning, dict) and warning.get("code"):
            picking.message_post(
                body=_("EMA Kurer created parcel %s with warning %s.")
                % (tracking, warning.get("code"))
            )
        else:
            picking.message_post(body=_("EMA Kurer parcel %s created.") % tracking)
        return {
            "exact_price": self.ema_rate_price,
            "tracking_number": tracking,
        }

    def ema_kurer_get_tracking_link(self, picking):
        self.ensure_one()
        if picking.ema_tracking_url:
            return picking.ema_tracking_url
        tracking = (picking.carrier_tracking_ref or "").split(",")[0].strip()
        if not tracking:
            return False
        try:
            parcel = self._ema_client().get_parcel(tracking)
        except (EmaApiError, UserError):
            return False
        url = parcel.get("trackingUrl") or False
        if url:
            picking.ema_tracking_url = url
        return url

    def ema_kurer_cancel_shipment(self, pickings):
        self.ensure_one()
        for picking in pickings:
            tracking = (picking.carrier_tracking_ref or "").split(",")[0].strip()
            if not tracking:
                picking.message_post(body=_("EMA Kurer: no tracking number to cancel."))
                continue
            try:
                self._ema_client().cancel_shipment(tracking, reason="Cancelled from Odoo")
            except EmaApiError as err:
                _logger.warning(
                    "EMA Kurer cancel failed for picking %s (HTTP %s, code %s)",
                    picking.name,
                    err.status,
                    err.code,
                )
                raise UserError(self._ema_safe_error(err)) from None
            picking.message_post(body=_("EMA Kurer parcel %s cancelled.") % tracking)
            picking.write({"carrier_tracking_ref": False, "ema_tracking_url": False})

    def _ema_fields_from_picking(self, picking):
        partner = picking.partner_id
        sale = picking.sale_id
        name = (partner.name or "").strip()
        company = ""
        if partner.commercial_company_name and partner.commercial_company_name != partner.name:
            company = partner.commercial_company_name
        elif partner.is_company:
            company = partner.name
        phone = partner.phone or getattr(partner, "mobile", "") or ""
        email = partner.email or (sale.partner_id.email if sale else "") or ""
        reference = ""
        if sale:
            reference = sale.name
        if not reference:
            reference = picking.origin or picking.name
        return {
            "orderReference": reference,
            "recipientName": name,
            "recipientPhone": phone,
            "recipientEmail": email,
            "recipientCompany": company,
            "deliveryAddress": partner.street or "",
            "deliveryAddress2": partner.street2 or "",
            "deliveryCity": partner.city or "",
            "deliveryPostal": partner.zip or "",
            "weightKg": self._ema_picking_weight(picking),
        }

    def _ema_picking_weight(self, picking):
        weight = picking.shipping_weight or picking.weight or 0.0
        return float(weight or 0.0)

    def _ema_attach_label(self, picking, tracking):
        try:
            label = self._ema_client().label(tracking, "pdf")
        except EmaApiError as err:
            _logger.warning(
                "EMA Kurer label download failed for picking %s (HTTP %s)",
                picking.name,
                err.status,
            )
            picking.message_post(
                body=_("EMA Kurer parcel %s was created, but the label PDF could not be downloaded: %s")
                % (tracking, self._ema_safe_error(err))
            )
            return
        filename = f"EMA-{tracking}.pdf"
        attachment = self.env["ir.attachment"].create(
            {
                "name": filename,
                "type": "binary",
                "datas": base64.b64encode(label["body"]),
                "res_model": "stock.picking",
                "res_id": picking.id,
                "mimetype": "application/pdf",
            }
        )
        picking.message_post(
            body=_("EMA Kurer shipping label %s") % filename,
            attachment_ids=[attachment.id],
        )
