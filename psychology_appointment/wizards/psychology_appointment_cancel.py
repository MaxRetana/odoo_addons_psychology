from odoo import fields, models

from ..models.psychology_appointment import OPEN_STATES


class PsychologyAppointmentCancel(models.TransientModel):
    _name = "psychology.appointment.cancel"
    _description = "Cancel Appointment"

    appointment_id = fields.Many2one(
        "psychology.appointment", required=True, ondelete="cascade"
    )
    reason = fields.Char(required=True)
    following = fields.Boolean(string="Also cancel the following of the series")

    def action_apply(self):
        self.ensure_one()
        appointment = self.appointment_id
        targets = appointment
        if self.following:
            first = appointment.series_id or appointment
            targets |= appointment.search(
                [
                    "|",
                    ("id", "=", first.id),
                    ("series_id", "=", first.id),
                    ("start", ">", appointment.start),
                    ("state", "in", OPEN_STATES),
                ]
            )
        targets.write(
            {
                "state": "cancelled",
                "cancel_reason": self.reason,
                "cancel_date": fields.Datetime.now(),
            }
        )
