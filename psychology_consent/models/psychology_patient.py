from odoo import api, fields, models


class PsychologyPatient(models.Model):
    _inherit = "psychology.patient"

    consent_ids = fields.One2many("psychology.consent", "patient_id")
    missing_consent = fields.Boolean(compute="_compute_missing_consent")

    @api.depends("consent_ids.state", "consent_ids.kind")
    def _compute_missing_consent(self):
        for patient in self:
            signed = patient.consent_ids.filtered(lambda c: c.state == "signed")
            patient.missing_consent = not {"privacy", "treatment"} <= set(
                signed.mapped("kind")
            )
