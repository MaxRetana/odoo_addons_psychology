from datetime import datetime, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPsychologyAppointment(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.reception = new_test_user(
            cls.env, "reception", groups="psychology_base.group_reception"
        )
        cls.therapist = new_test_user(
            cls.env, "therapist", groups="psychology_base.group_therapist"
        )
        cls.other = new_test_user(
            cls.env, "other", groups="psychology_base.group_therapist"
        )
        cls.employee = new_test_user(cls.env, "employee", groups="base.group_user")
        cls.patient = cls.env["psychology.patient"].create(
            {"name": "Secret Patient", "therapist_id": cls.therapist.id}
        )
        cls.room = cls.env["psychology.room"].create({"name": "Room 1"})
        cls.start = datetime(2030, 3, 4, 16, 0)
        cls.appointment = cls._book(cls.start)

    @classmethod
    def _book(cls, start, **vals):
        return (
            cls.env["psychology.appointment"]
            .with_user(cls.reception)
            .create(
                {
                    "patient_id": cls.patient.id,
                    "room_id": cls.room.id,
                    "start": start,
                    **vals,
                }
            )
        )

    def _wizard(self, model, user=None, **vals):
        return (
            self.env[model]
            .with_user(user or self.reception)
            .create({"appointment_id": self.appointment.id, **vals})
        )

    def test_default_therapist_and_event_without_patient_data(self):
        self.assertEqual(self.appointment.therapist_id, self.therapist)
        event = self.appointment.sudo().event_id
        self.assertEqual(event.name, "Appointment")
        self.assertEqual(event.partner_ids, self.therapist.partner_id)
        self.assertEqual(event.stop, self.start + timedelta(hours=1))

    def test_visibility(self):
        def search(user):
            model = self.env["psychology.appointment"].with_user(user)
            return model.search([("id", "=", self.appointment.id)])

        self.assertTrue(search(self.therapist))
        self.assertFalse(search(self.other))
        with self.assertRaises(AccessError):
            search(self.employee)

    def test_no_double_booking(self):
        with self.assertRaises(ValidationError):
            self._book(self.start + timedelta(minutes=30))
        # Same room, another therapist
        with self.assertRaises(ValidationError):
            self._book(self.start, therapist_id=self.other.id)
        # Back to back is fine
        self._book(self.start + timedelta(hours=1))

    def test_therapist_only_changes_status(self):
        appointment = self.appointment.with_user(self.therapist)
        with self.assertRaises(AccessError):
            appointment.start = self.start + timedelta(days=1)
        appointment.action_done()
        self.assertEqual(appointment.state, "done")
        with self.assertRaises(UserError):
            appointment.action_no_show()

    def test_cancel_frees_the_slot(self):
        event = self.appointment.sudo().event_id
        self._wizard(
            "psychology.appointment.cancel",
            self.therapist,
            reason="Sick",
            cancelled_by="practice",
        ).action_apply()
        self.assertEqual(self.appointment.state, "cancelled")
        self.assertFalse(self.appointment.late_cancel)
        self.assertFalse(event.active)
        self._book(self.start)

    def test_late_cancellation(self):
        now = fields.Datetime.now()
        self.appointment.start = now + timedelta(hours=2)
        self._wizard(
            "psychology.appointment.cancel", reason="Late", cancelled_by="patient"
        ).action_apply()
        self.assertTrue(self.appointment.late_cancel)

    def test_cancellation_tolerance_default_is_one_day(self):
        self.assertEqual(self.env.company.cancel_tolerance_hours, 24)

    def _cancel_in(self, hours_ahead, by="patient"):
        # A new patient each time: a late cancellation blocks the same patient.
        patient = self.env["psychology.patient"].create(
            {"name": "Tolerance Patient", "therapist_id": self.therapist.id}
        )
        appointment = self.env["psychology.appointment"].create(
            {"patient_id": patient.id, "start": self.start + timedelta(days=30)}
        )
        appointment.start = fields.Datetime.now() + timedelta(hours=hours_ahead)
        wizard = self.env["psychology.appointment.cancel"].create(
            {"appointment_id": appointment.id, "reason": "x", "cancelled_by": by}
        )
        wizard.action_apply()
        return appointment

    def test_tolerance_in_hours_shorter_than_a_day(self):
        self.env.company.cancel_tolerance_hours = 2
        self.assertFalse(self._cancel_in(3).late_cancel)
        self.assertTrue(self._cancel_in(1).late_cancel)

    def test_tolerance_longer_than_a_day(self):
        self.env.company.cancel_tolerance_hours = 72
        self.assertTrue(self._cancel_in(48).late_cancel)
        self.assertFalse(self._cancel_in(80).late_cancel)

    def test_tolerance_zero_never_late(self):
        self.env.company.cancel_tolerance_hours = 0
        self.assertFalse(self._cancel_in(1).late_cancel)

    def test_tolerance_cannot_be_negative(self):
        with self.assertRaises(ValidationError):
            self.env.company.cancel_tolerance_hours = -1

    def test_changing_tolerance_keeps_past_cancellations(self):
        cancelled = self._cancel_in(12)
        self.assertTrue(cancelled.late_cancel)
        self.env.company.cancel_tolerance_hours = 1
        self.assertTrue(cancelled.late_cancel)

    def test_tolerance_in_settings(self):
        settings = self.env["res.config.settings"].create(
            {"cancel_tolerance_hours": 6}
        )
        settings.execute()
        self.assertEqual(self.env.company.cancel_tolerance_hours, 6)

    def test_practice_cancellation_is_never_late(self):
        self.assertFalse(self._cancel_in(1, by="practice").late_cancel)

    def test_repeat_and_cancel_series(self):
        self._wizard("psychology.appointment.repeat", count=3).action_apply()
        series = self.env["psychology.appointment"].search(
            [("series_id", "=", self.appointment.id)], order="start"
        )
        self.assertEqual(
            series.mapped("start"),
            [self.start + timedelta(weeks=i) for i in (1, 2, 3)],
        )
        self._wizard(
            "psychology.appointment.cancel",
            reason="Ends",
            following=True,
            cancelled_by="practice",
        ).action_apply()
        self.assertEqual(set(series.mapped("state")), {"cancelled"})

    def test_calendar_event_is_locked(self):
        event = self.appointment.sudo().event_id
        with self.assertRaises(UserError):
            event.with_user(self.therapist).write(
                {"start": self.start + timedelta(days=1)}
            )
        with self.assertRaises(UserError):
            event.with_user(self.therapist).unlink()

    def test_form(self):
        model = self.env["psychology.appointment"].with_user(self.reception)
        with Form(model) as form:
            form.patient_id = self.patient
            form.start = self.start + timedelta(days=2)
        self.assertEqual(form.record.therapist_id, self.therapist)
