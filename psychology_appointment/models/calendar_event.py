from odoo import models
from odoo.exceptions import UserError


class CalendarEvent(models.Model):
    _inherit = "calendar.event"

    def _check_not_appointment(self):
        if self.env.su:
            return
        appointments = self.env["psychology.appointment"].sudo()
        if appointments.search_count([("event_id", "in", self.ids)], limit=1):
            raise UserError(
                self.env._("Change this event from the psychology appointment.")
            )

    def write(self, vals):
        if {"start", "stop", "duration", "user_id", "active", "recurrency"} & set(vals):
            self._check_not_appointment()
        return super().write(vals)

    def unlink(self):
        self._check_not_appointment()
        return super().unlink()
