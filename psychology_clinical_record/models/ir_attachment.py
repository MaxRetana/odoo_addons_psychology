from odoo import models
from odoo.exceptions import UserError


class IrAttachment(models.Model):
    _inherit = "ir.attachment"

    def _check_clinical_document(self):
        if not self.env.su and any(
            a.res_model == "psychology.document" for a in self.sudo()
        ):
            raise UserError(self.env._("Clinical information cannot be deleted."))

    def write(self, vals):
        self._check_clinical_document()
        return super().write(vals)

    def unlink(self):
        self._check_clinical_document()
        return super().unlink()
