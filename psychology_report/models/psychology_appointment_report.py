from odoo import fields, models
from odoo.tools import SQL


class PsychologyAppointmentReport(models.Model):
    """One row per appointment, without any patient data."""

    _name = "psychology.appointment.report"
    _description = "Appointment Analysis"
    _auto = False
    _order = "date desc"

    date = fields.Datetime(readonly=True)
    therapist_id = fields.Many2one("res.users", string="Therapist", readonly=True)
    room_id = fields.Many2one("psychology.room", string="Room", readonly=True)
    company_id = fields.Many2one("res.company", readonly=True)
    state = fields.Selection(
        selection=lambda self: self.env["psychology.appointment"]._fields[
            "state"
        ]._description_selection(self.env),
        readonly=True,
    )
    appointments = fields.Integer(readonly=True)
    occupied_hours = fields.Float(readonly=True)
    attended = fields.Integer(readonly=True)
    no_shows = fields.Integer(string="No-shows", readonly=True)
    cancellations = fields.Integer(readonly=True)
    late_cancellations = fields.Integer(readonly=True)
    # Empty unless the patient was expected, so the average is a true rate.
    no_show_rate = fields.Float(
        string="No-show rate (%)", readonly=True, aggregator="avg"
    )

    @property
    def _table_query(self):
        return SQL(
            """
            SELECT id,
                   start AS date,
                   therapist_id,
                   room_id,
                   company_id,
                   state,
                   1 AS appointments,
                   CASE WHEN state != 'cancelled' THEN duration ELSE 0 END
                       AS occupied_hours,
                   (state = 'done')::int AS attended,
                   (state = 'no_show')::int AS no_shows,
                   (state = 'cancelled')::int AS cancellations,
                   (state = 'cancelled' AND COALESCE(late_cancel, FALSE))::int
                       AS late_cancellations,
                   CASE state
                       WHEN 'no_show' THEN 100.0
                       WHEN 'done' THEN 0.0
                   END AS no_show_rate
              FROM psychology_appointment
            """
        )
