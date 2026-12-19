from odoo import _, fields, models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    ema_tracking_url = fields.Char(
        string="EMA Kurer Tracking URL",
        copy=False,
        help="Official tracking URL returned by the EMA Kurer API.",
    )

    def action_ema_kurer_download_label(self):
        self.ensure_one()
        if not self.carrier_id or self.carrier_id.delivery_type != "ema_kurer":
            raise UserError(_("This delivery is not shipped with EMA Kurer."))
        tracking = (self.carrier_tracking_ref or "").split(",")[0].strip()
        if not tracking:
            raise UserError(_("This delivery does not have an EMA Kurer tracking number yet."))
        self.carrier_id._ema_attach_label(self, tracking)
        return True
