from odoo import fields, models


class PsychologyPatient(models.Model):
    _inherit = "psychology.patient"

    record_ids = fields.One2many("psychology.record", "patient_id")

    # Changing the therapist changes who can read the clinical record.
    def write(self, vals):
        result = super().write(vals)
        if "therapist_id" in vals:
            self.env["psychology.access.log"]._add(self, "write", ["therapist_id"])
        return result
