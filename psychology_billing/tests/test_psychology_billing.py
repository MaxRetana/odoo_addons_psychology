from datetime import datetime, timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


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
