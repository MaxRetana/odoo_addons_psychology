import base64
from datetime import date, timedelta
from unittest.mock import patch

from odoo import fields, http
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import HttpCase, new_test_user, tagged

from odoo.addons.mail.models.mail_thread import MailThread

PNG = base64.b64encode(
    base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGBgAAAA"
        "BQABh6FO1AAAAABJRU5ErkJggg=="
    )
).decode()


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 32


@tagged("post_install", "-at_install")
class TestPsychologyPortal(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.therapist = new_test_user(
            cls.env, "psy_therapist", groups="psychology_base.group_therapist"
        )
        cls.adult, cls.parent, cls.stranger = (
            new_test_user(cls.env, login, groups="base.group_portal")
            for login in ("portal_adult", "portal_parent", "portal_stranger")
        )
        cls.env.company.resource_calendar_id.tz = "America/Mexico_City"
        patients = cls.env["psychology.patient"]
        cls.patient = patients.create(
            {"partner_id": cls.adult.partner_id.id, "therapist_id": cls.therapist.id}
        )
        today = date.today()
        cls.child = patients.create(
            {
                "name": "Test Child",
                "birthdate": today.replace(year=today.year - 8, day=1),
                "guardian_ids": cls.parent.partner_id.ids,
                "therapist_id": cls.therapist.id,
            }
        )
        template = cls.env["psychology.consent.template"].create(
            {"name": "Privacy", "kind": "privacy", "body": "<p>x</p>", "approved": True}
        )
        cls.consent = cls.env["psychology.consent"].create(
            {"patient_id": cls.patient.id, "template_id": template.id}
        )

    def _slots(self, patient=None):
        return self.env["psychology.appointment"]._portal_slots(patient or self.patient)

    def test_who_acts_for_whom(self):
        patients = self.env["psychology.patient"]
        self.assertEqual(patients._portal_patients(self.adult.partner_id), self.patient)
        self.assertEqual(patients._portal_patients(self.parent.partner_id), self.child)
        self.assertFalse(patients._portal_patients(self.stranger.partner_id))

    def test_no_direct_access_for_portal(self):
        for model in ("psychology.patient", "psychology.appointment"):
            with self.assertRaises(AccessError):
                self.env[model].with_user(self.adult).search([])

    def test_book_a_free_slot_once(self):
        slot = self._slots()[0]
        appointments = self.env["psychology.appointment"]
        appointment = appointments._portal_book(self.patient, slot)
        self.assertEqual(appointment.therapist_id, self.therapist)
        self.assertEqual(appointment.state, "scheduled")
        self.assertNotIn(slot, self._slots(self.child))
        with self.assertRaises(ValidationError):
            appointments._portal_book(self.child, slot)

    def test_booking_limit(self):
        appointments = self.env["psychology.appointment"]
        for slot in self._slots()[:4]:
            appointments._portal_book(self.patient, slot)
        with self.assertRaises(ValidationError):
            appointments._portal_book(self.patient, self._slots()[0])

    def test_book_from_the_page(self):
        self.authenticate("portal_adult", "portal_adult")
        slot = self._slots()[0]
        data = {"start": str(slot), "csrf_token": http.Request.csrf_token(self)}
        response = self.url_open(
            "/my/psychology/book", data={**data, "patient_id": self.patient.id}
        )
        self.assertIn("booked=1", response.url)
        self.assertEqual(
            self.env["psychology.appointment"]
            .search([("patient_id", "=", self.patient.id)])
            .start,
            slot,
        )
        # Another person's patient cannot be booked.
        response = self.url_open(
            "/my/psychology/book", data={**data, "patient_id": self.child.id}
        )
        self.assertEqual(response.status_code, 404)

    def test_sign_from_the_portal(self):
        url = f"/my/psychology/documents/{self.consent.id}"
        self.authenticate("portal_stranger", "portal_stranger")
        for path in (url, f"{url}/pdf"):
            self.assertEqual(self.url_open(path).status_code, 404)
        self.authenticate("portal_adult", "portal_adult")
        self.assertEqual(self.url_open(url).status_code, 200)
        self.assertIn(
            "error", self.make_jsonrpc_request(f"{url}/sign", {"signature": ""})
        )
        self.make_jsonrpc_request(f"{url}/sign", {"signature": PNG, "name": "x"})
        self.assertEqual(self.consent.state, "signed")
        self.assertEqual(self.consent.signer_id, self.adult.partner_id)
        self.assertEqual(self.consent.recorded_by_id, self.adult)
        self.assertIn(
            "error", self.make_jsonrpc_request(f"{url}/sign", {"signature": PNG})
        )

    def test_pages_render(self):
        self.authenticate("portal_parent", "portal_parent")
        for path in ("/my", "/my/psychology/appointments", "/my/psychology/book"):
            response = self.url_open(path)
            self.assertEqual(response.status_code, 200, path)
        self.assertNotIn(
            self.patient.name, self.url_open("/my/psychology/documents").text
        )

    def _wizard_partners(self, patient, user):
        action = patient.with_user(user).action_invite_portal()
        wizard = self.env["portal.wizard"].browse(action["res_id"])
        return wizard.partner_ids

    def test_reception_invites_the_adult(self):
        reception = new_test_user(
            self.env, "psy_reception", groups="psychology_base.group_reception"
        )
        partners = self._wizard_partners(self.patient, reception)
        self.assertEqual(partners, self.adult.partner_id)

    def test_reception_invites_the_guardian_of_a_minor(self):
        reception = new_test_user(
            self.env, "psy_reception", groups="psychology_base.group_reception"
        )
        partners = self._wizard_partners(self.child, reception)
        self.assertEqual(partners, self.parent.partner_id)
        self.assertNotIn(self.child.partner_id, partners)

    def test_only_reception_invites(self):
        with self.assertRaises(AccessError):
            self.patient.with_user(self.therapist).action_invite_portal()
        with self.assertRaises(AccessError):
            self.patient.with_user(self.adult).action_invite_portal()

    def test_nobody_signs_up_alone(self):
        scope = self.env["ir.config_parameter"].sudo().get_param(
            "auth_signup.invitation_scope"
        )
        self.assertEqual(scope, "b2b")

    def test_portal_cannot_choose_or_change_the_therapist(self):
        other = new_test_user(
            self.env, "psy_other", groups="psychology_base.group_therapist"
        )
        with self.assertRaises(AccessError):
            self.patient.with_user(self.adult).write({"therapist_id": other.id})
        # Booking always uses the assigned therapist.
        slots = self._slots()
        self.assertTrue(slots)
        booked = self.env["psychology.appointment"]._portal_book(
            self.patient, slots[0]
        )
        self.assertEqual(booked.therapist_id, self.therapist)

    def test_legacy_patient_without_therapist_sees_no_times(self):
        self.env.cr.execute(
            "UPDATE psychology_patient SET therapist_id = NULL WHERE id = %s",
            [self.patient.id],
        )
        self.patient.invalidate_recordset()
        self.assertFalse(self._slots())

    def _book_for_child(self, start):
        return self.env["psychology.appointment"]._portal_book(self.child, start)

    def test_schedule_marks_taken_hours(self):
        first, second = self._slots()[:2]
        self._book_for_child(first)
        schedule = dict(
            self.env["psychology.appointment"]._portal_schedule(self.patient)
        )
        self.assertIs(schedule[first], False)
        self.assertIs(schedule[second], True)
        self.assertNotIn(first, self._slots())
        self.assertIn(second, self._slots())

    def test_schedule_ignores_other_therapists(self):
        other = new_test_user(
            self.env, "psy_other", groups="psychology_base.group_therapist"
        )
        other_patient = self.env["psychology.patient"].create(
            {"name": "Other Therapist Patient", "therapist_id": other.id}
        )
        start = self._slots()[0]
        self.env["psychology.appointment"]._portal_book(other_patient, start)
        schedule = dict(
            self.env["psychology.appointment"]._portal_schedule(self.patient)
        )
        self.assertIs(schedule[start], True)

    def test_page_shows_taken_hours_without_who_or_why(self):
        taken = self._slots()[0]
        self._book_for_child(taken)
        self.authenticate("portal_adult", "portal_adult")
        html = self.url_open("/my/psychology/book").text
        self.assertIn("o_psychology_busy", html)
        self.assertIn("btn-success", html)
        self.assertNotIn("Test Child", html)
        self.assertNotIn(self.therapist.name, html)
        self.assertNotIn(fields.Datetime.to_string(taken), html)

    def test_page_all_taken_says_so(self):
        for start in self._slots():
            self.env["psychology.appointment"].sudo().create(
                {
                    "patient_id": self.child.id,
                    "therapist_id": self.therapist.id,
                    "start": start,
                }
            )
        self.authenticate("portal_adult", "portal_adult")
        html = self.url_open("/my/psychology/book").text
        self.assertIn("There are no free times", html)
        self.assertNotIn("btn-success", html)

    def _owe(self, patient, days=2):
        appointment = self.env["psychology.appointment"].create(
            {
                "patient_id": patient.id,
                "start": fields.Datetime.now() - timedelta(days=days),
            }
        )
        appointment.action_no_show()
        return appointment

    def test_patient_with_a_pending_payment_cannot_book(self):
        self._owe(self.patient)
        start = self._slots()[0]
        with self.assertRaises(ValidationError):
            self.env["psychology.appointment"]._portal_book(self.patient, start)

    def test_pages_tell_about_the_pending_payment(self):
        self.authenticate("portal_adult", "portal_adult")
        for path in ("/my/psychology/appointments", "/my/psychology/book"):
            self.assertNotIn("pending payment", self.url_open(path).text)
        self._owe(self.patient)
        for path in ("/my/psychology/appointments", "/my/psychology/book"):
            self.assertIn("pending payment", self.url_open(path).text, path)
        self.assertNotIn("btn-success", self.url_open("/my/psychology/book").text)

    def _upload(self, data, content=PNG_BYTES, name="transfer.png", **extra):
        return self.url_open(
            "/my/psychology/receipts",
            data={
                "csrf_token": http.Request.csrf_token(self),
                "patient_id": self.patient.id,
                **data,
            },
            files={"file": (name, content, "application/octet-stream")},
        )

    def test_patient_uploads_a_receipt(self):
        owed = self._owe(self.patient)
        self.authenticate("portal_adult", "portal_adult")
        html = self.url_open("/my/psychology/receipts").text
        self.assertIn("Upload the screenshot or PDF", html)
        response = self._upload({"appointment_ids": owed.id, "reference": "ABC123"})
        self.assertIn("sent=1", response.url)
        receipt = self.env["psychology.receipt"].search(
            [("patient_id", "=", self.patient.id)]
        )
        self.assertEqual(receipt.state, "submitted")
        self.assertEqual(receipt.appointment_ids, owed)
        self.assertEqual(receipt.uploaded_by_id, self.adult)
        self.assertEqual(receipt.reference, "ABC123")
        self.assertIn("Submitted", self.url_open("/my/psychology/receipts").text)

    def test_the_uploaded_file_reaches_the_chatter(self):
        owed = self._owe(self.patient)
        self.authenticate("portal_adult", "portal_adult")
        self._upload({"appointment_ids": owed.id})
        receipt = self.env["psychology.receipt"].search(
            [("patient_id", "=", self.patient.id)]
        )
        [message] = receipt.message_ids.filtered(
            lambda m: m.message_type == "comment"
        )
        # Even though a portal user is the one who uploads.
        self.assertEqual(len(message.attachment_ids), 1)
        self.assertEqual(message.attachment_ids.mimetype, "image/png")

    def test_wrong_files_are_refused(self):
        owed = self._owe(self.patient)
        self.authenticate("portal_adult", "portal_adult")
        for content in (b"#!/bin/sh\nrm -rf /", b"x" * 10):
            response = self._upload({"appointment_ids": owed.id}, content=content)
            self.assertIn("must be an image", response.text)
        response = self._upload(
            {"appointment_ids": owed.id}, content=PNG_BYTES + b"0" * (5 * 1024 * 1024)
        )
        self.assertIn("larger than 5 MB", response.text)
        self.assertFalse(self.env["psychology.receipt"].search([]))

    def test_receipt_needs_a_choice_and_only_own_debts(self):
        owed = self._owe(self.patient)
        self.authenticate("portal_adult", "portal_adult")
        response = self._upload({})
        self.assertIn("Choose what the payment is for", response.text)
        # Somebody else's debt is not accepted: it is simply not in their list.
        other = self.env["psychology.patient"].create(
            {"name": "Someone Else", "therapist_id": self.therapist.id}
        )
        theirs = self._owe(other, days=3)
        response = self._upload({"appointment_ids": theirs.id})
        self.assertIn("Choose what the payment is for", response.text)
        self.assertFalse(self.env["psychology.receipt"].search([]))
        self.assertTrue(owed)

    def test_nobody_uploads_for_another_patient(self):
        self._owe(self.child)
        self.authenticate("portal_stranger", "portal_stranger")
        for method in (self.url_open("/my/psychology/receipts?patient_id=%s" % self.child.id),):
            self.assertEqual(method.status_code, 404)

    def _booking_messages(self):
        return self.env["mail.message"].search(
            [("subject", "=", "New appointment booked")]
        )

    def test_booking_tells_reception_and_the_therapist(self):
        reception = new_test_user(
            self.env, "psy_reception", groups="psychology_base.group_reception"
        )
        other = new_test_user(
            self.env, "psy_other", groups="psychology_base.group_therapist"
        )
        before = self._booking_messages()
        appointment = self.env["psychology.appointment"]._portal_book(
            self.patient, self._slots()[0]
        )
        [message] = self._booking_messages() - before
        recipients = message.partner_ids
        self.assertIn(reception.partner_id, recipients)
        self.assertIn(self.therapist.partner_id, recipients)
        # The therapist of somebody else is not told, and neither is the patient.
        self.assertNotIn(other.partner_id, recipients)
        self.assertNotIn(self.adult.partner_id, recipients)
        self.assertIn(self.patient.name, message.body)
        self.assertEqual(appointment.therapist_id, self.therapist)

    def test_a_failing_notification_keeps_the_booking(self):
        logger = "odoo.addons.psychology_portal.models.psychology_appointment"
        with self.assertLogs(logger, "ERROR"), patch.object(
            MailThread, "message_notify", side_effect=RuntimeError("no mail")
        ):
            appointment = self.env["psychology.appointment"]._portal_book(
                self.patient, self._slots()[0]
            )
        self.assertTrue(appointment.exists())
        self.assertEqual(appointment.state, "scheduled")

    def _propose(self):
        """The practice cancels an appointment of the patient: they choose."""
        appointment = self.env["psychology.appointment"]._portal_book(
            self.patient, self._slots()[0]
        )
        self.env["psychology.appointment.cancel"].with_user(self.therapist).create(
            {
                "appointment_id": appointment.id,
                "cancelled_by": "practice",
                "reason": "Ill",
                "reschedule": "choose",
            }
        ).action_apply()
        [proposal] = self.env["psychology.reschedule"].search(
            [("appointment_id", "=", appointment.id)]
        )
        return proposal

    def _choose(self, proposal, start, **extra):
        return self.url_open(
            f"/my/psychology/reschedule/{proposal.id}",
            data={
                "csrf_token": http.Request.csrf_token(self),
                "patient_id": self.patient.id,
                "start": fields.Datetime.to_string(start),
                **extra,
            },
        )

    def test_patient_chooses_among_the_nearest_times(self):
        self.patient.sudo().email = "patient@example.com"
        proposal = self._propose()
        before = self._booking_messages()
        [mail] = self.env["mail.mail"].sudo().search(
            [("email_to", "=", "patient@example.com")]
        )
        self.assertIn(f"/my/psychology/reschedule/{proposal.id}", mail.body_html)
        self.authenticate("portal_adult", "portal_adult")
        html = self.url_open(f"/my/psychology/reschedule/{proposal.id}").text
        self.assertIn("The nearest free times", html)
        self.assertIn("btn-primary", html)
        chosen = proposal.option_ids.mapped("start")[1]
        response = self._choose(proposal, chosen)
        self.assertIn("booked=1", response.url)
        new = self.env["psychology.appointment"].search(
            [("patient_id", "=", self.patient.id), ("state", "=", "scheduled")]
        )
        self.assertEqual(new.start, chosen)
        self.assertEqual(new.therapist_id, self.therapist)
        self.assertEqual(proposal.state, "accepted")
        self.assertEqual(proposal.new_appointment_id, new)
        # The booking tells reception and the therapist like any other.
        self.assertEqual(len(self._booking_messages() - before), 1)
        html = self.url_open(f"/my/psychology/reschedule/{proposal.id}").text
        self.assertIn("You already have a new appointment", html)

    def test_patient_can_choose_any_other_free_time(self):
        proposal = self._propose()
        offered = proposal.option_ids.mapped("start")
        other = next(s for s in self._slots() if s not in offered)
        self.authenticate("portal_adult", "portal_adult")
        html = self.url_open(f"/my/psychology/reschedule/{proposal.id}").text
        self.assertIn("None suits you?", html)
        self.assertIn("btn-success", html)
        self.assertIn("booked=1", self._choose(proposal, other).url)
        self.assertEqual(proposal.new_appointment_id.start, other)

    def test_a_taken_time_shows_the_updated_options(self):
        proposal = self._propose()
        taken = proposal.option_ids.mapped("start")[0]
        self.env["psychology.appointment"].create(
            {"patient_id": self.child.id, "start": taken}
        )
        self.authenticate("portal_adult", "portal_adult")
        response = self._choose(proposal, taken)
        self.assertIn("no longer available", response.text)
        self.assertEqual(proposal.state, "open")
        self.assertNotIn(fields.Datetime.to_string(taken), response.text.split("None suits")[0])

    def test_an_expired_proposal_shows_fresh_options(self):
        proposal = self._propose()
        proposal.appointment_id.sudo().start = fields.Datetime.now() - timedelta(hours=1)
        self.authenticate("portal_adult", "portal_adult")
        html = self.url_open(f"/my/psychology/reschedule/{proposal.id}").text
        self.assertIn("This proposal has expired", html)
        fresh = proposal.sudo()._portal_offers()[0]
        self.assertIn(fields.Datetime.to_string(fresh), html)
        self.assertIn("booked=1", self._choose(proposal, fresh).url)

    def test_nobody_else_sees_a_proposal_and_it_is_taken_once(self):
        proposal = self._propose()
        url = f"/my/psychology/reschedule/{proposal.id}"
        self.authenticate("portal_stranger", "portal_stranger")
        self.assertEqual(self.url_open(url).status_code, 404)
        self.authenticate("portal_parent", "portal_parent")
        self.assertEqual(self.url_open(url).status_code, 404)
        self.authenticate("portal_adult", "portal_adult")
        first, second = proposal.option_ids.mapped("start")[:2]
        self._choose(proposal, first)
        self._choose(proposal, second)
        self.assertEqual(
            self.env["psychology.appointment"].search_count(
                [("patient_id", "=", self.patient.id), ("state", "=", "scheduled")]
            ),
            1,
        )
