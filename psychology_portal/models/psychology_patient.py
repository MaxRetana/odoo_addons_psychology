from odoo import api, models
from odoo.exceptions import AccessError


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

    def action_invite_portal(self):
        """Open the portal invitation for who acts for the patient: the patient
        if adult, the guardians if a minor. Nobody registers by themselves.
        """
        self.ensure_one()
        if not self.env.user.has_group("psychology_base.group_reception"):
            raise AccessError(
                self.env._("Only reception can give access to the portal.")
            )
        targets = self.guardian_ids if self.is_minor else self.partner_id
        wizard = (
            self.env["portal.wizard"]
            .with_context(default_partner_ids=targets.ids)
            .create({})
        )
        return wizard._action_open_modal()
