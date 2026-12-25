from datetime import timedelta
from unittest.mock import patch

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

POST = "odoo.addons.psychology_reminder.models.psychology_appointment.requests.post"
COMMIT = "odoo.addons.base.models.ir_cron.IrCron._commit_progress"


@tagged("post_install", "-at_install")
class TestPsychologyReminder(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.reception = new_test_user(
            cls.env, "reception", groups="psychology_base.group_reception"
        )
        cls.therapist = new_test_user(
            cls.env,
            "therapist",
            groups="psychology_base.group_therapist",
            tz="America/Mexico_City",
        )
        cls.env.company.country_id = cls.env.ref("base.mx")
        cls.patient = cls.env["psychology.patient"].create(
            {
                "name": "Secret Patient",
                "therapist_id": cls.therapist.id,
                "email": "patient@example.com",
                "phone": "+52 55 5555 0001",
                "reminder_email": True,
            }
        )
        cls.start = fields.Datetime.now() + timedelta(hours=5)
        cls.appointment = cls._book(cls.patient, cls.start)

    @classmethod
    def _book(cls, patient, start):
        return cls.env["psychology.appointment"].create(
            {"patient_id": patient.id, "start": start}
        )

    def _run_cron(self):
        with patch(COMMIT):
            self.env["psychology.appointment"]._cron_send_reminders()

    def _mails(self, appointment):
        return self.env["mail.mail"].search(
            [("model", "=", appointment._name), ("res_id", "=", appointment.id)]
        )

    def _setup_whatsapp(self):
        self.env.company.write(
            {
                "whatsapp_phone_number_id": "123",
                "whatsapp_token": "secret-token",
                "whatsapp_template": "appointment_reminder",
            }
        )
        self.patient.reminder_whatsapp = True

    def test_email_once_and_without_patient_data(self):
        self._run_cron()
        self._run_cron()
        mail = self._mails(self.appointment)
        self.assertEqual(len(mail), 1)
        self.assertEqual(mail.email_to, "patient@example.com")
        self.assertNotIn("Secret Patient", mail.body_html + mail.subject)
        self.assertEqual(self.appointment.reminder_ids.state, "sent")

    def test_rescheduled_is_reminded_again(self):
        self._run_cron()
        self.appointment.start = self.start + timedelta(hours=2)
        self._run_cron()
        self.assertEqual(len(self.appointment.reminder_ids), 2)

    def test_not_due_closed_or_without_consent(self):
        later = self._book(self.patient, self.start + timedelta(days=3))
        self.appointment.write({"state": "cancelled"})
        other = self.env["psychology.patient"].create(
            {
                "name": "No Consent",
                "therapist_id": self.therapist.id,
                "email": "other@example.com",
            }
        )
        unwanted = self._book(other, self.start + timedelta(hours=2))
        self._run_cron()
        self.assertFalse((later | self.appointment | unwanted).reminder_ids)

    def test_disabled_company(self):
        self.env.company.reminder_hours = 0
        self._run_cron()
        self.assertFalse(self.appointment.reminder_ids)

    def test_minor_reminds_the_guardian(self):
        guardian = self.env["res.partner"].create(
            {"name": "Guardian", "email": "guardian@example.com"}
        )
        minor = self.env["psychology.patient"].create(
            {
                "name": "Minor",
                "therapist_id": self.therapist.id,
                "birthdate": fields.Date.today() - relativedelta(years=9),
                "guardian_ids": [Command.link(guardian.id)],
                "reminder_email": True,
            }
        )
        appointment = self._book(minor, self.start + timedelta(hours=2))
        self._run_cron()
        self.assertEqual(self._mails(appointment).email_to, "guardian@example.com")

    def test_whatsapp(self):
        self._setup_whatsapp()
        with patch(POST) as post:
            post.return_value.ok = True
            self._run_cron()
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["to"], "525555550001")
        self.assertNotIn("Secret Patient", str(payload))
        self.assertEqual(len(payload["template"]["components"][0]["parameters"]), 3)
        self.assertEqual(
            set(self.appointment.reminder_ids.mapped("channel")),
            {"email", "whatsapp"},
        )

    def test_whatsapp_failure_is_retried(self):
        self._setup_whatsapp()
        self.patient.reminder_email = False
        with patch(POST) as post:
            post.return_value.ok = False
            post.return_value.status_code = 401
            self._run_cron()
            self.assertEqual(self.appointment.reminder_ids.state, "failed")
            self.assertIn("401", self.appointment.reminder_ids.error)
            post.return_value.ok = True
            self._run_cron()
        self.assertEqual(self.appointment.reminder_ids.state, "sent")

    def test_manual_send(self):
        appointment = self.appointment.with_user(self.reception)
        appointment.action_send_reminder()
        self.assertEqual(len(self._mails(self.appointment)), 1)
        self.patient.reminder_email = False
        with self.assertRaises(UserError):
            appointment.action_send_reminder()
        with self.assertRaises(AccessError):
            self.appointment.with_user(self.therapist).action_send_reminder()

    def test_token_is_only_for_administrators(self):
        with self.assertRaises(AccessError):
            self.env.company.with_user(self.reception).read(["whatsapp_token"])
