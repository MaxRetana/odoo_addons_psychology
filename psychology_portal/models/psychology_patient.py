from odoo import api, models


class PsychologyPatient(models.Model):
    _inherit = "psychology.patient"

    @api.model
    def _portal_patients(self, partner):
        """Patients a portal contact acts for: themselves if adult, or the minors
        they are guardian of. Portal users have no access rights on these models,
        so every portal query must start here.
        """
        patients = self.sudo().search(
            ["|", ("partner_id", "=", partner.id), ("guardian_ids", "in", partner.ids)]
        )
        return patients.filtered(
            lambda p: partner in p.guardian_ids
            if p.is_minor
            else p.partner_id == partner
        )
