from datetime import UTC, timedelta

from odoo import api, fields, models
from odoo.tools import format_datetime, html_escape

SLOT = timedelta(hours=1)
HORIZON_DAYS = 30
OPTIONS = 5


class PsychologyReschedule(models.Model):
    """What the practice offers a patient after cancelling their appointment."""

    _name = "psychology.reschedule"
    _description = "Reschedule Proposal"
    _order = "id desc"

    appointment_id = fields.Many2one(
        "psychology.appointment",
        string="Cancelled appointment",
        required=True,
        ondelete="cascade",
        index=True,
    )
    patient_id = fields.Many2one(
        related="appointment_id.patient_id", store=True, index=True
    )
    therapist_id = fields.Many2one(related="appointment_id.therapist_id", store=True)
    company_id = fields.Many2one(related="appointment_id.company_id", store=True)
    state = fields.Selection(
        [("open", "Waiting for the patient"), ("accepted", "Rescheduled")],
        default="open",
        required=True,
    )
    option_ids = fields.One2many("psychology.reschedule.option", "reschedule_id")
    new_appointment_id = fields.Many2one(
        "psychology.appointment", readonly=True, copy=False
    )

    @api.model
    def _next_free_hours(self, therapist, company, room=False, limit=OPTIONS):
        """The nearest free hours (naive UTC) of a therapist within the working
        hours of the company, from the next whole hour on.
        """
        now = fields.Datetime.now()
        first = now.replace(minute=0, second=0, microsecond=0) + SLOT
        last = first + timedelta(days=HORIZON_DAYS)
        calendar = company.sudo().resource_calendar_id
        if not calendar:
            return []
        intervals = calendar._work_intervals_batch(
            first.replace(tzinfo=UTC), last.replace(tzinfo=UTC)
        )[False]
        domain = [
            ("state", "!=", "cancelled"),
            ("start", "<", last),
            ("stop", ">", first),
        ]
        owner = [("therapist_id", "=", therapist.id)]
        if room:
            owner = ["|", *owner, ("room_id", "=", room.id)]
        busy = self.env["psychology.appointment"].sudo().search(domain + owner)
        free = []
        for begin, end, _records in intervals:
            start = begin.astimezone(UTC).replace(tzinfo=None)
            stop = end.astimezone(UTC).replace(tzinfo=None)
            if start.minute or start.second or start.microsecond:
                start = start.replace(minute=0, second=0, microsecond=0) + SLOT
            while start + SLOT <= stop and len(free) < limit:
                if start >= first and not any(
                    a.start < start + SLOT and a.stop > start for a in busy
                ):
                    free.append(start)
                start += SLOT
            if len(free) >= limit:
                break
        return free

    def _format(self, moment):
        calendar = self.company_id.sudo().resource_calendar_id
        return format_datetime(
            self.env, moment, tz=calendar.tz or None, dt_format="medium"
        )

    def _reschedule_instructions(self):
        """Where the patient chooses. The portal module adds the link."""
        self.ensure_one()
        return self.env._("Contact the practice to confirm the time you choose.")

    def _notify_patient(self, subject, lines):
        """Mail to who acts for the patient: nothing clinical, only the times."""
        self.ensure_one()
        body = "".join(f"<p>{html_escape(line)}</p>" for line in lines)
        for partner in self.patient_id.sudo()._get_contact_partners():
            if partner.email:
                self.env["mail.mail"].sudo().create(
                    {
                        "subject": subject,
                        "body_html": body,
                        "email_to": partner.email,
                        "auto_delete": True,
                    }
                ).send()


class PsychologyRescheduleOption(models.Model):
    _name = "psychology.reschedule.option"
    _description = "Reschedule Option"
    _order = "start"

    reschedule_id = fields.Many2one(
        "psychology.reschedule", required=True, ondelete="cascade", index=True
    )
    start = fields.Datetime(required=True)
