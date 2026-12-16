import pytz
from dateutil.relativedelta import relativedelta

from odoo import fields, models
from odoo.exceptions import UserError

MAX_REPETITIONS = 52


class PsychologyAppointmentRepeat(models.TransientModel):
    _name = "psychology.appointment.repeat"
    _description = "Repeat Appointment"

    appointment_id = fields.Many2one(
        "psychology.appointment", required=True, ondelete="cascade"
    )
    interval = fields.Integer(string="Every (weeks)", required=True, default=1)
    count = fields.Integer(string="Additional appointments", required=True, default=4)

    def action_apply(self):
        self.ensure_one()
        if self.interval < 1 or not 1 <= self.count <= MAX_REPETITIONS:
            raise UserError(
                self.env._(
                    "Use an interval of 1 or more and up to %s appointments.",
                    MAX_REPETITIONS,
                )
            )
        origin = self.appointment_id
        first = origin.series_id or origin
        # Add weeks in local time so the hour survives daylight saving changes.
        tz = pytz.timezone(origin.therapist_id.tz or self.env.user.tz or "UTC")
        local = pytz.utc.localize(origin.start).astimezone(tz).replace(tzinfo=None)
        vals_list = []
        for index in range(1, self.count + 1):
            moment = local + relativedelta(weeks=self.interval * index)
            start = tz.localize(moment).astimezone(pytz.utc).replace(tzinfo=None)
            vals_list.append(
                {
                    "patient_id": origin.patient_id.id,
                    "therapist_id": origin.therapist_id.id,
                    "room_id": origin.room_id.id,
                    "company_id": origin.company_id.id,
                    "duration": origin.duration,
                    "start": start,
                    "series_id": first.id,
                }
            )
        origin.create(vals_list)
