from odoo import fields, models


class PsychologyPatient(models.Model):
    _inherit = "psychology.patient"

    reminder_email = fields.Boolean(
        string="Email reminders",
        groups="psychology_base.group_reception",
        help="Check only if the patient, or the guardian of a minor, agreed.",
    )
    reminder_whatsapp = fields.Boolean(
        string="WhatsApp reminders",
        groups="psychology_base.group_reception",
        help="Check only if the patient, or the guardian of a minor, agreed.",
    )

    def _get_reminder_partner(self):
        """Who receives the reminders: the first guardian of a minor."""
        self.ensure_one()
        patient = self.sudo()
        if patient.is_minor:
            return patient.guardian_ids[:1]
        return patient.partner_id
