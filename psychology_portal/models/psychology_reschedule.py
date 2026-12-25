from odoo import fields, models


class PsychologyReschedule(models.Model):
    _inherit = "psychology.reschedule"

    def _reschedule_instructions(self):
        self.ensure_one()
        base = self.env["ir.config_parameter"].sudo().get_param("web.base.url")
        return self.env._(
            "Choose your new time here: %(url)s",
            url=f"{base}/my/psychology/reschedule/{self.id}",
        )

    def _portal_expired(self):
        """The date of the cancelled appointment went by."""
        self.ensure_one()
        return self.sudo().appointment_id.start <= fields.Datetime.now()

    def _portal_offers(self):
        """Starts the patient can take: the free ones among those offered and,
        always, the nearest free ones now. The practice's room is not needed:
        a booking from the portal has none.
        """
        self.ensure_one()
        proposal = self.sudo()
        therapist, company = proposal.therapist_id, proposal.company_id
        free = self._next_free_hours(therapist, company, limit=1000)
        nearest = free[:5]
        if proposal._portal_expired():
            return nearest
        offered = proposal.option_ids.mapped("start")
        return sorted({s for s in offered if s in set(free)} | set(nearest))
