from odoo import api, fields, models
from odoo.exceptions import UserError


class PsychologyAccessLog(models.Model):
    _name = "psychology.access.log"
    _description = "Clinical Access Log"
    _order = "id desc"

    user_id = fields.Many2one("res.users", string="User", required=True)
    patient_id = fields.Many2one("psychology.patient", required=True, index=True)
    res_model = fields.Char(string="Model", required=True)
    res_id = fields.Integer(string="Record ID", required=True)
    operation = fields.Selection(
        [
            ("read", "Read"),
            ("create", "Create"),
            ("write", "Change"),
            ("sign", "Signature"),
        ],
        required=True,
    )
    changed_fields = fields.Char()

    @api.model
    def _add(self, records, operation, changed=None):
        """Log one entry per record. Only field names are kept, never values."""
        vals_list = []
        for record in records.sudo():
            patient = (
                record
                if record._name == "psychology.patient"
                else record.patient_id
            )
            vals_list.append(
                {
                    "user_id": self.env.uid,
                    "patient_id": patient.id,
                    "res_model": record._name,
                    "res_id": record.id,
                    "operation": operation,
                    "changed_fields": ", ".join(sorted(changed or [])),
                }
            )
        self.sudo().create(vals_list)

    def write(self, vals):
        raise UserError(self.env._("The access log cannot be changed."))

    def unlink(self):
        raise UserError(self.env._("The access log cannot be deleted."))
