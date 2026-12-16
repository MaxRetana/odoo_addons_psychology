from odoo import api, fields, models
from odoo.exceptions import UserError


class PsychologyRecord(models.Model):
    _name = "psychology.record"
    _inherit = "psychology.audit.mixin"
    _description = "Clinical Record"
    _order = "id desc"
    _audited_fields = (
        "consultation_reason",
        "history",
        "diagnosis",
        "treatment_goals",
        "treatment_plan",
    )

    patient_id = fields.Many2one(
        "psychology.patient", required=True, ondelete="restrict", index=True
    )
    consultation_reason = fields.Text(prefetch=False)
    history = fields.Text(string="Background", prefetch=False)
    diagnosis = fields.Text(prefetch=False)
    treatment_goals = fields.Text(prefetch=False)
    treatment_plan = fields.Text(prefetch=False)
    note_ids = fields.One2many("psychology.note", "record_id", string="Notes")
    document_ids = fields.One2many(
        "psychology.document", "record_id", string="Documents"
    )

    _patient_unique = models.Constraint(
        "UNIQUE(patient_id)", "This patient already has a clinical record."
    )

    @api.depends("patient_id")
    def _compute_display_name(self):
        for record in self:
            record.display_name = record.patient_id.name

    def write(self, vals):
        if "patient_id" in vals:
            raise UserError(self.env._("A record cannot be moved to another patient."))
        return super().write(vals)
