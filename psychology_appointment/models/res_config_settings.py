from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    cancel_tolerance_hours = fields.Integer(
        related="company_id.cancel_tolerance_hours", readonly=False
    )
