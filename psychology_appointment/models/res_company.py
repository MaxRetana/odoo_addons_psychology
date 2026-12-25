from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = "res.company"

    cancel_tolerance_hours = fields.Integer(
        string="Cancellation tolerance (hours)",
        default=24,
        help="A patient who cancels with less notice than this pays the session. "
        "Hours, so that less than a day can be set.",
    )

    @api.constrains("cancel_tolerance_hours")
    def _check_cancel_tolerance_hours(self):
        if any(company.cancel_tolerance_hours < 0 for company in self):
            raise ValidationError(
                self.env._("The cancellation tolerance cannot be negative.")
            )
