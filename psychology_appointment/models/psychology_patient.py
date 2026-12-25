from odoo import models


class PsychologyPatient(models.Model):
    _inherit = "psychology.patient"

    def _get_contact_partners(self):
        """Who is told about the patient's appointments: the patient, or the
        guardians when a minor.
        """
        self.ensure_one()
        patient = self.sudo()
        return patient.guardian_ids if patient.is_minor else patient.partner_id
