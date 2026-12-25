from odoo import models
from odoo.exceptions import UserError


class IrAttachment(models.Model):
    _inherit = "ir.attachment"

    def _check_signed_consent(self):
        if self.env.su:
            return
        ids = [
            a.res_id for a in self.sudo() if a.res_model == "psychology.consent"
        ]
        consents = self.env["psychology.consent"].sudo().browse(ids).exists()
        if any(consent.state != "draft" for consent in consents):
            raise UserError(self.env._("A signed consent cannot be changed."))

    def write(self, vals):
        self._check_signed_consent()
        return super().write(vals)

    def unlink(self):
        self._check_signed_consent()
        return super().unlink()
