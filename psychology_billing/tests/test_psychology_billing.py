import base64
from datetime import datetime, timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
PDF = b"%PDF-1.4\n" + b"0" * 32


def b64(content):
    return base64.b64encode(content)


@tagged("post_install", "-at_install")
class TestPsychologyBilling(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        groups = {
            "reception": "psychology_base.group_reception",
            "therapist": "psychology_base.group_therapist",
        }
        for name, group in groups.items():
            user = new_test_user(
                cls.env,
                f"psy_{name}",
                groups=group,
                company_id=company.id,
                company_ids=[Command.set(company.ids)],
            )
            setattr(cls, name, user)
        cls.patient = cls.env["psychology.patient"].sudo().create(
            {
                "name": "Test Patient",
                "therapist_id": cls.therapist.id,
                "session_price": 500,
            }
        )

    def _book(self, days, patient=None):
        start = datetime(2030, 3, 4, 16, 0) + timedelta(days=days)
        return (
            self.env["psychology.appointment"]
            .with_user(self.reception)
            .create({"patient_id": (patient or self.patient).id, "start": start})
        )

    def _done(self, appointment):
        appointment.with_user(self.therapist).action_done()
        return appointment

    def test_price_and_grouped_invoice(self):
        first, second = self._done(self._book(0)), self._done(self._book(1))
        self.assertEqual(first.price, 500)
        self.assertEqual(first.billing_state, "to_invoice")
        (first | second).action_create_invoices()
        invoice = first.invoice_id
        self.assertEqual(second.invoice_id, invoice)
        self.assertEqual(invoice.partner_id, self.patient.partner_id)
        self.assertEqual(invoice.amount_total, 1000)
        self.assertEqual(first.billing_state, "invoiced")
        with self.assertRaises(UserError):
            first.action_create_invoices()

        invoice.with_user(self.reception).action_post()
        self.env.invalidate_all()
        self.assertEqual(self.patient.with_user(self.reception).payer_balance, 1000)
        self.env["account.payment.register"].with_user(self.reception).with_context(
            active_model="account.move", active_ids=invoice.ids
        ).create({})._create_payments()
        self.assertEqual(first.billing_state, "paid")

    def test_cancelled_invoice_can_be_redone(self):
        appointment = self._done(self._book(0))
        appointment.action_create_invoices()
        appointment.invoice_id.button_cancel()
        self.assertEqual(appointment.billing_state, "to_invoice")

    def test_waived_and_scheduled_are_not_charged(self):
        appointment = self._book(0)
        self.assertEqual(appointment.billing_state, "none")
        self._done(appointment).waived = True
        self.assertEqual(appointment.billing_state, "none")

    def test_minor_bills_the_guardian(self):
        guardian = self.env["res.partner"].sudo().create({"name": "Test Guardian"})
        minor = self.env["psychology.patient"].sudo().create(
            {
                "name": "Test Minor",
                "therapist_id": self.therapist.id,
                "session_price": 300,
                "birthdate": fields.Date.today() - relativedelta(years=10),
                "guardian_ids": [Command.link(guardian.id)],
            }
        )
        appointment = self._done(self._book(2, minor))
        appointment.action_create_invoices()
        self.assertEqual(appointment.invoice_id.partner_id, guardian)

    def test_package(self):
        package = (
            self.env["psychology.package"]
            .with_user(self.reception)
            .create({"patient_id": self.patient.id, "sessions": 2, "amount": 900})
        )
        package.action_create_invoice()
        self.assertEqual(package.invoice_id.amount_total, 900)
        first, second, third = [self._done(self._book(i)) for i in range(3)]
        self.assertEqual((first | second).mapped("billing_state"), ["package"] * 2)
        self.assertEqual(third.billing_state, "to_invoice")
        self.assertEqual(package.remaining_sessions, 0)
        first.waived = True
        self.assertFalse(first.package_id)
        self.assertEqual(package.remaining_sessions, 1)
        with self.assertRaises(UserError):
            package.amount = 1

    def test_therapist_sees_no_amounts(self):
        appointment = self._book(0).with_user(self.therapist)
        with self.assertRaises(AccessError):
            appointment.read(["price"])
        with self.assertRaises(AccessError):
            self.env["psychology.package"].with_user(self.therapist).search([])

    def _cancel(self, appointment, by="patient", hours_ahead=1):
        appointment.sudo().start = fields.Datetime.now() + timedelta(hours=hours_ahead)
        self.env["psychology.appointment.cancel"].with_user(self.reception).create(
            {
                "appointment_id": appointment.id,
                "reason": "x",
                "cancelled_by": by,
                "reschedule": "choose" if by == "practice" else False,
            }
        ).action_apply()
        return appointment

    def _no_show(self, appointment):
        appointment.with_user(self.therapist).action_no_show()
        return appointment

    def test_late_cancel_by_patient_blocks_new_appointments(self):
        owed = self._cancel(self._book(0))
        self.assertTrue(owed.late_cancel)
        self.assertTrue(owed.sudo().penalty_pending)
        self.assertEqual(self.patient.sudo()._get_pending_penalties(), owed.sudo())
        for user in (self.reception, self.therapist):
            with self.assertRaises(ValidationError):
                self.env["psychology.appointment"].with_user(user).create(
                    {"patient_id": self.patient.id, "start": datetime(2031, 1, 6, 9)}
                )

    def test_no_show_blocks_new_appointments(self):
        self._no_show(self._book(0))
        with self.assertRaises(ValidationError):
            self._book(7)

    def test_series_is_blocked_too(self):
        appointment = self._book(0)
        self._no_show(self._book(1))
        with self.assertRaises(ValidationError):
            self.env["psychology.appointment.repeat"].with_user(
                self.reception
            ).create({"appointment_id": appointment.id, "count": 2}).action_apply()

    def test_cancellations_that_do_not_block(self):
        # With enough notice, or made by the practice: nothing is owed.
        self._cancel(self._book(0), hours_ahead=72)
        self._cancel(self._book(1), by="practice", hours_ahead=1)
        self.assertFalse(self.patient.sudo()._get_pending_penalties())
        self._book(2)

    def test_forgiving_with_a_reason_unblocks(self):
        owed = self._cancel(self._book(0))
        with self.assertRaises(ValidationError):
            owed.with_user(self.reception).waived = True
        owed.with_user(self.reception).write(
            {"waived": True, "waive_reason": "Emergency"}
        )
        self.assertFalse(owed.sudo().penalty_pending)
        self._book(3)

    def test_only_reception_forgives(self):
        owed = self._cancel(self._book(0))
        with self.assertRaises(AccessError):
            owed.with_user(self.therapist).write({"waived": True})

    def test_paying_unblocks(self):
        owed = self._cancel(self._book(0))
        owed.action_create_invoices()
        self.assertTrue(owed.sudo().penalty_pending)
        owed.invoice_id.with_user(self.reception).action_post()
        self.env["account.payment.register"].with_user(self.reception).with_context(
            active_model="account.move", active_ids=owed.invoice_id.ids
        ).create({})._create_payments()
        self.assertFalse(owed.sudo().penalty_pending)
        self._book(3)

    def test_authorized_payment_unblocks(self):
        owed = self._cancel(self._book(0))
        owed.sudo().penalty_paid = True
        self.assertFalse(owed.sudo().penalty_pending)
        self._book(3)

    def test_booked_appointments_are_not_touched(self):
        later = self._book(5)
        self._no_show(self._book(0))
        later.with_user(self.reception).action_confirm()
        self.assertEqual(later.state, "confirmed")

    def test_session_in_a_package_is_not_owed(self):
        self.env["psychology.package"].with_user(self.reception).create(
            {"patient_id": self.patient.id, "sessions": 4, "amount": 1600}
        )
        covered = self._no_show(self._book(0))
        self.assertEqual(covered.sudo().billing_state, "package")
        self.assertFalse(covered.sudo().penalty_pending)
        self._book(3)

    def _receipt(self, appointments, user=None, **vals):
        return (
            self.env["psychology.receipt"]
            .with_user(user or self.reception)
            .create(
                {
                    "patient_id": appointments.patient_id.id,
                    "appointment_ids": [Command.set(appointments.ids)],
                    "file": b64(PNG),
                    "filename": "transfer.png",
                    **vals,
                }
            )
        )

    def test_receipt_covers_pending_payments(self):
        owed = self._cancel(self._book(0))
        receipt = self._receipt(owed)
        self.assertEqual(receipt.state, "submitted")
        self.assertEqual(receipt.uploaded_by_id, self.reception)
        self.assertEqual(receipt.amount, 500)
        self.assertEqual(receipt.sudo().patient_id, self.patient)

    def test_receipt_amount_can_be_changed(self):
        owed = self._cancel(self._book(0))
        self.assertEqual(self._receipt(owed, amount=450).amount, 450)

    def test_receipt_accepts_images_and_pdf_only(self):
        owed = self._cancel(self._book(0))
        self._receipt(owed, file=b64(PDF), filename="transfer.pdf")
        self._receipt(owed, file=b64(b"\xff\xd8\xff\xe0" + b"0" * 8))
        for content in (b"#!/bin/sh\nrm -rf /", b"<html></html>", b"GIF89a....."):
            with self.assertRaises(ValidationError):
                self._receipt(owed, file=b64(content), filename="transfer.png")

    def test_receipt_size_limit(self):
        owed = self._cancel(self._book(0))
        with self.assertRaises(ValidationError):
            self._receipt(owed, file=b64(PNG + b"0" * (5 * 1024 * 1024)))

    def test_receipt_needs_a_pending_payment_of_the_patient(self):
        owed = self._cancel(self._book(0))
        other = self.env["psychology.patient"].sudo().create(
            {"name": "Other Patient", "therapist_id": self.therapist.id}
        )
        with self.assertRaises(ValidationError):
            self.env["psychology.receipt"].with_user(self.reception).create(
                {
                    "patient_id": other.id,
                    "appointment_ids": [Command.set(owed.ids)],
                    "file": b64(PNG),
                }
            )
        with self.assertRaises(ValidationError):
            self._receipt(self._book(2))
        with self.assertRaises(ValidationError):
            self.env["psychology.receipt"].with_user(self.reception).create(
                {"patient_id": self.patient.id, "file": b64(PNG)}
            )

    def test_the_file_is_in_the_chatter_with_its_preview(self):
        owed = self._cancel(self._book(0))
        receipt = self._receipt(owed, reference="TRF-1")
        [message] = receipt.message_ids.filtered(
            lambda m: m.message_type == "comment"
        )
        [attachment] = message.attachment_ids
        self.assertEqual(attachment.name, "transfer.png")
        self.assertEqual(attachment.mimetype, "image/png")
        self.assertEqual(attachment.res_model, "psychology.receipt")
        self.assertEqual(attachment.res_id, receipt.id)
        self.assertEqual(receipt.display_name, "%s - TRF-1" % self.patient.name)
        # Whoever cannot read the receipt cannot read its attachment either.
        other = new_test_user(
            self.env,
            "psy_other_chat",
            groups="psychology_base.group_therapist",
            company_id=self.env.company.id,
        )
        self.assertTrue(attachment.with_user(self.therapist).datas)
        with self.assertRaises(AccessError):
            attachment.with_user(other).datas  # noqa: B018

    def test_receipt_is_restricted(self):
        owed = self._cancel(self._book(0))
        receipt = self._receipt(owed)
        other_therapist = new_test_user(
            self.env,
            "psy_other",
            groups="psychology_base.group_therapist",
            company_id=self.env.company.id,
        )
        employee = new_test_user(self.env, "psy_employee", groups="base.group_user")
        self.assertEqual(receipt.with_user(self.therapist).file, b64(PNG))
        search = [("id", "=", receipt.id)]
        for user, found in (
            (self.reception, True),
            (self.therapist, True),
            (other_therapist, False),
        ):
            result = self.env["psychology.receipt"].with_user(user).search(search)
            self.assertEqual(bool(result), found, user.login)
        with self.assertRaises(AccessError):
            self.env["psychology.receipt"].with_user(employee).search(search)
        with self.assertRaises(AccessError):
            receipt.with_user(self.therapist).write({"amount": 1})
        attachment = self.env["ir.attachment"].sudo().search(
            [
                ("res_model", "=", "psychology.receipt"),
                ("res_id", "=", receipt.id),
                ("res_field", "=", "file"),
            ]
        )
        self.assertTrue(attachment)
        with self.assertRaises(AccessError):
            attachment.with_user(other_therapist).datas

    def _owed_receipt(self, email="patient@example.com"):
        self.patient.sudo().email = email
        return self._receipt(self._cancel(self._book(0)))

    def _approve_fully(self, receipt):
        receipt.with_user(self.reception).action_reception_approve()
        receipt.with_user(self.therapist).action_approve()

    def test_two_step_approval_unblocks_the_patient(self):
        receipt = self._owed_receipt()
        owed = receipt.appointment_ids
        # Uploading tells reception, and only reception.
        activities = receipt.sudo().activity_ids
        self.assertEqual(activities.user_id, self.reception)
        with self.assertRaises(ValidationError):
            self._book(5)

        receipt.with_user(self.reception).action_reception_approve()
        self.assertEqual(receipt.state, "reception_approved")
        self.assertIn(self.therapist, receipt.sudo().activity_ids.user_id)
        with self.assertRaises(ValidationError):
            self._book(5)  # still blocked: the therapist has not reviewed it

        receipt.with_user(self.therapist).action_approve()
        self.assertEqual(receipt.state, "approved")
        self.assertTrue(owed.sudo().penalty_paid)
        self.assertFalse(owed.sudo().penalty_pending)
        self._book(5)
        mail = self.env["mail.mail"].sudo().search([("email_to", "=", "patient@example.com")])
        self.assertTrue(mail)
        self.assertEqual(
            receipt.sudo().log_ids.mapped("action"),
            ["submitted", "reception_approved", "approved"],
        )
        self.assertEqual(
            receipt.sudo().log_ids.user_id, self.reception | self.therapist
        )

    def test_the_order_and_the_roles_are_enforced(self):
        receipt = self._owed_receipt()
        other = new_test_user(
            self.env,
            "psy_other",
            groups="psychology_base.group_therapist",
            company_id=self.env.company.id,
        )
        with self.assertRaises(UserError):
            receipt.with_user(self.therapist).action_approve()  # reception first
        with self.assertRaises(AccessError):
            receipt.with_user(self.therapist).action_reception_approve()
        receipt.with_user(self.reception).action_reception_approve()
        with self.assertRaises(UserError):
            receipt.with_user(self.reception).action_reception_approve()
        for user in (self.reception, other):
            with self.assertRaises(AccessError):
                receipt.with_user(user).action_approve()
        receipt.with_user(self.therapist).action_approve()

    def test_nobody_approves_both_steps(self):
        boss = new_test_user(
            self.env,
            "psy_boss",
            groups="psychology_base.group_manager",
            company_id=self.env.company.id,
        )
        self.patient.sudo().therapist_id = boss
        receipt = self._owed_receipt()
        receipt.with_user(boss).action_reception_approve()
        with self.assertRaises(UserError):
            receipt.with_user(boss).action_approve()
        self.assertEqual(receipt.state, "reception_approved")

    def test_rejection_by_reception_keeps_the_block(self):
        receipt = self._owed_receipt()
        with self.assertRaises(UserError):
            receipt.with_user(self.reception).action_reject("")
        self.env["psychology.receipt.reject"].with_user(self.reception).create(
            {"receipt_id": receipt.id, "reason": "Blurry"}
        ).action_apply()
        self.assertEqual(receipt.state, "rejected")
        self.assertEqual(receipt.reject_reason, "Blurry")
        self.assertTrue(receipt.appointment_ids.sudo().penalty_pending)
        with self.assertRaises(ValidationError):
            self._book(5)
        mail = self.env["mail.mail"].sudo().search([("email_to", "=", "patient@example.com")])
        self.assertIn("Blurry", mail[0].body_html)
        # They can try again.
        again = self._receipt(receipt.appointment_ids)
        self._approve_fully(again)
        self._book(5)

    def test_rejection_by_the_therapist(self):
        receipt = self._owed_receipt()
        with self.assertRaises(AccessError):
            receipt.with_user(self.therapist).action_reject("Not mine")
        receipt.with_user(self.reception).action_reception_approve()
        with self.assertRaises(AccessError):
            receipt.with_user(self.reception).action_reject("Not yours")
        receipt.with_user(self.therapist).action_reject("Wrong amount")
        self.assertEqual(receipt.state, "rejected")
        self.assertEqual(receipt.sudo().log_ids[-1].reason, "Wrong amount")

    def test_each_step_closes_the_activities_it_answers(self):
        def open_for(receipt):
            return receipt.sudo().activity_ids.user_id

        receipt = self._owed_receipt()
        self.assertIn(self.reception, open_for(receipt))
        receipt.with_user(self.reception).action_reception_approve()
        self.assertEqual(open_for(receipt), self.therapist)
        receipt.with_user(self.therapist).action_approve()
        self.assertFalse(open_for(receipt))
        rejected = self._owed_receipt()
        rejected.with_user(self.reception).action_reject("Blurry")
        self.assertFalse(open_for(rejected))

    def test_reviewed_receipts_and_the_log_are_final(self):
        receipt = self._owed_receipt()
        self._approve_fully(receipt)
        for vals in ({"amount": 1}, {"reference": "x"}, {"file": b64(PDF)}):
            with self.assertRaises(UserError):
                receipt.with_user(self.reception).write(vals)
        with self.assertRaises(AccessError):
            receipt.with_user(self.reception).unlink()
        with self.assertRaises(UserError):
            receipt.sudo().unlink()
        log = receipt.sudo().log_ids[0]
        with self.assertRaises(UserError):
            log.write({"reason": "edited"})
        with self.assertRaises(UserError):
            log.unlink()
        with self.assertRaises(AccessError):
            self.env["psychology.receipt.log"].with_user(self.reception).create(
                {"receipt_id": receipt.id, "action": "approved", "user_id": 1}
            )

    def test_a_guardian_is_notified_for_a_minor(self):
        guardian = self.env["res.partner"].create(
            {"name": "Test Guardian", "email": "guardian@example.com"}
        )
        minor = self.env["psychology.patient"].sudo().create(
            {
                "name": "Test Minor Two",
                "therapist_id": self.therapist.id,
                "birthdate": fields.Date.today() - relativedelta(years=9),
                "guardian_ids": [Command.link(guardian.id)],
                "email": "minor@example.com",
            }
        )
        receipt = self._receipt(self._cancel(self._book(0, patient=minor)))
        self._approve_fully(receipt)
        mails = self.env["mail.mail"].sudo().search(
            [("email_to", "in", ["guardian@example.com", "minor@example.com"])]
        )
        self.assertEqual(mails.mapped("email_to"), ["guardian@example.com"])
