import logging
from datetime import UTC, timedelta

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import format_datetime

from odoo.addons.psychology_appointment.models.psychology_appointment import (
    OPEN_STATES,
)

_logger = logging.getLogger(__name__)

BOOKING_DAYS = 14
NOTICE_HOURS = 24
MAX_OPEN_BOOKINGS = 4
SLOT = timedelta(hours=1)


class PsychologyAppointment(models.Model):
    _inherit = "psychology.appointment"

    @api.model
    def _portal_slots(self, patient):
        """Free starts (naive UTC) of the patient's therapist, within the working
        hours of the company, holidays excluded.
        """
        return [start for start, free in self._portal_schedule(patient) if free]

    @api.model
    def _portal_schedule(self, patient):
        """Every hour of the patient's therapist within the working hours as
        (start, free), start being naive UTC. Only whether the hour is taken is
        known to the caller: never whose appointment it is.
        """
        patient = patient.sudo()
        therapist = patient.therapist_id
        calendar = patient.company_id.resource_calendar_id
        if not therapist or not calendar:
            return []
        now = fields.Datetime.now()
        first = now + timedelta(hours=NOTICE_HOURS)
        last = now + timedelta(days=BOOKING_DAYS)
        intervals = calendar._work_intervals_batch(
            first.replace(tzinfo=UTC), last.replace(tzinfo=UTC)
        )[False]
        busy = self.sudo().search(
            [
                ("therapist_id", "=", therapist.id),
                ("state", "!=", "cancelled"),
                ("start", "<", last),
                ("stop", ">", first),
            ]
        )
        slots = []
        for begin, end, _records in intervals:
            start = begin.astimezone(UTC).replace(tzinfo=None)
            stop = end.astimezone(UTC).replace(tzinfo=None)
            # The first interval is cut at the notice time: round up to the hour.
            if start.minute or start.second or start.microsecond:
                start = start.replace(minute=0, second=0, microsecond=0) + SLOT
            while start + SLOT <= stop:
                free = not any(a.start < start + SLOT and a.stop > start for a in busy)
                slots.append((start, free))
                start += SLOT
        return slots

    @api.model
    def _portal_book(self, patient, start, proposal=None):
        patient = patient.sudo()
        open_count = self.sudo().search_count(
            [
                ("patient_id", "=", patient.id),
                ("state", "in", OPEN_STATES),
                ("start", ">", fields.Datetime.now()),
            ]
        )
        if open_count >= MAX_OPEN_BOOKINGS:
            raise ValidationError(
                self.env._(
                    "You already have %s upcoming appointments. Contact the "
                    "practice to book more.",
                    open_count,
                )
            )
        allowed = set(self._portal_slots(patient))
        if proposal:
            allowed |= set(proposal._portal_offers())
        if start not in allowed:
            raise ValidationError(self.env._("That time is no longer available."))
        appointment = (
            self.sudo()
            .with_company(patient.company_id)
            .create(
                {
                    "patient_id": patient.id,
                    "company_id": patient.company_id.id,
                    "start": start,
                }
            )
        )
        if proposal:
            proposal.sudo().write(
                {"state": "accepted", "new_appointment_id": appointment.id}
            )
        appointment._portal_notify_booking()
        return appointment

    def _portal_notify_booking(self):
        """Tell reception and the therapist about a booking made by the patient.
        Only who, when and with whom: nothing clinical. A failing notification
        must never undo the booking.
        """
        self.ensure_one()
        appointment = self.sudo()
        calendar = appointment.company_id.resource_calendar_id
        when = format_datetime(
            self.env, appointment.start, tz=calendar.tz or None, dt_format="medium"
        )
        reception = (
            self.env.ref("psychology_base.group_reception")
            .sudo()
            .all_user_ids.filtered(
                lambda u: appointment.company_id in u.company_ids and not u.share
            )
        )
        recipients = (reception | appointment.therapist_id).partner_id
        body = self.env._(
            "%(patient)s booked an appointment with %(therapist)s for %(when)s.",
            patient=appointment.patient_id.name,
            therapist=appointment.therapist_id.name,
            when=when,
        )
        try:
            with self.env.cr.savepoint():
                self.env["mail.thread"].sudo().message_notify(
                    partner_ids=recipients.ids,
                    subject=self.env._("New appointment booked"),
                    body=Markup("<p>%s</p>") % body,
                )
        except Exception:  # noqa: BLE001
            _logger.exception("Could not notify the booking %s", appointment.id)
