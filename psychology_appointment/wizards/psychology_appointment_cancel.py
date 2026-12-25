from odoo import fields, models

from ..models.psychology_appointment import OPEN_STATES


class PsychologyAppointmentCancel(models.TransientModel):
    _name = "psychology.appointment.cancel"
    _description = "Cancel Appointment"

    appointment_id = fields.Many2one(
        "psychology.appointment", required=True, ondelete="cascade"
    )
    cancelled_by = fields.Selection(
        [("patient", "The patient"), ("practice", "The practice")],
        string="Cancelled by",
        required=True,
        help="A cancellation by the patient with less notice than the tolerance "
        "is charged and blocks new appointments until it is paid.",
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
                "cancelled_by": self.cancelled_by,
                "cancel_date": fields.Datetime.now(),
            }
        )
