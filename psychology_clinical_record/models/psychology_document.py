from odoo import api, fields, models
from odoo.exceptions import UserError


class PsychologyDocument(models.Model):
    _name = "psychology.document"
    _inherit = "psychology.audit.mixin"
    _description = "Clinical Document"
    _order = "id desc"
    _audited_fields = ("file",)

    record_id = fields.Many2one(
        "psychology.record", required=True, ondelete="restrict", index=True
    )
    patient_id = fields.Many2one(related="record_id.patient_id", store=True)
    name = fields.Char(required=True)
    file = fields.Binary(required=True, attachment=True)

    def write(self, vals):
        if {"file", "record_id"} & set(vals):
            raise UserError(
                self.env._("A document cannot be replaced. Add a new one.")
            )
        return super().write(vals)

    @api.depends("name")
    def _compute_display_name(self):
        for document in self:
            document.display_name = document.name
