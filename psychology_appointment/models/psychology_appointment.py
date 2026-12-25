from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

OPEN_STATES = ("scheduled", "confirmed")
THERAPIST_FIELDS = {"state", "cancel_reason", "cancel_date", "cancelled_by"}
EVENT_FIELDS = {"start", "duration", "therapist_id", "state"}


class PsychologyAppointment(models.Model):
    _name = "psychology.appointment"
    _description = "Appointment"
    _order = "start desc, id desc"

    patient_id = fields.Many2one(
        "psychology.patient", required=True, ondelete="restrict", index=True
    )
    therapist_id = fields.Many2one(
        "res.users",
        string="Therapist",
        compute="_compute_therapist_id",
        store=True,
        readonly=False,
        precompute=True,
        required=True,
        index=True,
        domain=lambda self: [
            (
                "all_group_ids",
                "in",
                self.env.ref("psychology_base.group_therapist").ids,
            )
        ],
    )
    room_id = fields.Many2one("psychology.room", string="Room", index=True)
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )
    start = fields.Datetime(required=True, index=True)
    duration = fields.Float(string="Duration (hours)", required=True, default=1.0)
    stop = fields.Datetime(string="End", compute="_compute_stop", store=True)
    state = fields.Selection(
        [
            ("scheduled", "Scheduled"),
            ("confirmed", "Confirmed"),
            ("done", "Done"),
            ("no_show", "No-show"),
            ("cancelled", "Cancelled"),
        ],
        required=True,
        default="scheduled",
        copy=False,
        index=True,
    )
    cancel_reason = fields.Char(copy=False)
    cancel_date = fields.Datetime(string="Cancelled on", copy=False)
    cancelled_by = fields.Selection(
        [("patient", "Patient"), ("practice", "Practice")], copy=False
    )
    late_cancel = fields.Boolean(
        string="Late cancellation",
        compute="_compute_late_cancel",
        store=True,
        help="The patient cancelled with less notice than the tolerance. A "
        "cancellation made by the practice is never late.",
    )
    series_id = fields.Many2one(
        "psychology.appointment",
        string="First of the series",
        copy=False,
        index="btree_not_null",
    )
    event_id = fields.Many2one(
        "calendar.event", copy=False, readonly=True, index="btree_not_null"
    )

    _positive_duration = models.Constraint(
        "CHECK(duration > 0)", "The duration must be positive."
    )

    @api.depends("patient_id")
    def _compute_therapist_id(self):
        for appointment in self:
            appointment.therapist_id = (
                appointment.patient_id.sudo().therapist_id
                or appointment.therapist_id
            )

    @api.depends("start", "duration")
    def _compute_stop(self):
        for appointment in self:
            appointment.stop = appointment.start and appointment.start + timedelta(
                hours=appointment.duration
            )

    @api.depends("cancel_date", "cancelled_by", "start")
    def _compute_late_cancel(self):
        # The tolerance of the company when it is cancelled: changing the setting
        # later does not rewrite past cancellations (it is not a dependency).
        for appointment in self:
            notice = timedelta(
                hours=appointment.company_id.sudo().cancel_tolerance_hours
            )
            appointment.late_cancel = (
                bool(appointment.cancel_date)
                and appointment.cancelled_by == "patient"
                and appointment.start - appointment.cancel_date < notice
            )

    # A therapist may cover a patient that is not assigned to them: they see the
    # name in the agenda without getting access to the patient record.
    @api.depends("patient_id")
    def _compute_display_name(self):
        for appointment in self:
            appointment.display_name = appointment.patient_id.sudo().name

    @api.constrains("start", "duration", "therapist_id", "room_id", "state")
    def _check_overlap(self):
        for appointment in self.filtered(lambda a: a.state != "cancelled"):
            domain = [
                ("id", "!=", appointment.id),
                ("state", "!=", "cancelled"),
                ("start", "<", appointment.stop),
                ("stop", ">", appointment.start),
            ]
            busy = [("therapist_id", "=", appointment.therapist_id.id)]
            if appointment.room_id:
                busy = ["|", *busy, ("room_id", "=", appointment.room_id.id)]
            if self.sudo().search_count(domain + busy, limit=1):
                raise ValidationError(
                    self.env._("The therapist or the room is already booked.")
                )

    @api.model_create_multi
    def create(self, vals_list):
        appointments = super().create(vals_list)
        appointments._sync_event()
        return appointments

    def write(self, vals):
        user = self.env.user
        if not self.env.su and not user.has_group("psychology_base.group_reception"):
            if set(vals) - THERAPIST_FIELDS:
                raise AccessError(
                    self.env._("Therapists can only change the appointment status.")
                )
        if "state" in vals and not (
            self.env.su or user.has_group("psychology_base.group_manager")
        ):
            if any(a.state not in OPEN_STATES for a in self):
                raise UserError(self.env._("This appointment is already closed."))
        result = super().write(vals)
        if EVENT_FIELDS & set(vals):
            self._sync_event()
        return result

    def unlink(self):
        events = self.sudo().event_id
        result = super().unlink()
        events.unlink()
        return result

    def _sync_event(self):
        """Keep the calendar event, which never holds patient data."""
        for appointment in self.sudo():
            vals = {
                "start": appointment.start,
                "stop": appointment.stop,
                "user_id": appointment.therapist_id.id,
                "partner_ids": [
                    fields.Command.set(appointment.therapist_id.partner_id.ids)
                ],
                "active": appointment.state != "cancelled",
            }
            Event = self.env["calendar.event"].sudo().with_context(
                no_mail_to_attendees=True, dont_notify=True
            )
            if appointment.event_id:
                Event.browse(appointment.event_id.id).write(vals)
            else:
                vals["name"] = self.env._("Appointment")
                appointment.event_id = Event.create(vals)

    def action_confirm(self):
        self.write({"state": "confirmed"})

    def action_done(self):
        self.write({"state": "done"})

    def action_no_show(self):
        self.write({"state": "no_show"})
