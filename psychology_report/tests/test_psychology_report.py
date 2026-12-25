from ast import literal_eval
from datetime import datetime, timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPsychologyReport(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.therapist = new_test_user(
            cls.env, "psy_therapist", groups="psychology_base.group_therapist"
        )
        cls.manager = new_test_user(
            cls.env, "psy_manager", groups="psychology_base.group_manager"
        )
        cls.reception = new_test_user(
            cls.env, "psy_reception", groups="psychology_base.group_reception"
        )
        patient = cls.env["psychology.patient"].create(
            {"name": "Test Patient", "therapist_id": cls.therapist.id}
        )
        start = datetime(2030, 3, 4, 16, 0)
        appointments = cls.env["psychology.appointment"].create(
            [
                {"patient_id": patient.id, "start": start + timedelta(days=i)}
                for i in range(5)
            ]
        )
        appointments[:3].action_done()
        appointments[3].action_no_show()
        appointments[4].write(
            {
                "state": "cancelled",
                "cancelled_by": "patient",
                "cancel_date": appointments[4].start - timedelta(hours=1),
            }
        )

    def test_occupancy_and_no_show_rate(self):
        report = self.env["psychology.appointment.report"].with_user(self.manager)
        [row] = report._read_group(
            [("therapist_id", "=", self.therapist.id)],
            ["therapist_id"],
            [
                "occupied_hours:sum",
                "attended:sum",
                "no_shows:sum",
                "late_cancellations:sum",
                "no_show_rate:avg",
            ],
        )
        self.assertEqual(row[1:], (4.0, 3, 1, 1, 25.0))

    def test_only_managers(self):
        for user in (self.therapist, self.reception):
            with self.assertRaises(AccessError):
                self.env["psychology.appointment.report"].with_user(user).search([])

    def test_income_counts_posted_therapy_invoices(self):
        partner = self.env["res.partner"].create({"name": "Payer"})
        product = self.env.ref("psychology_billing.product_session")
        move = self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": partner.id,
                "invoice_date": fields.Date.today(),
                "invoice_line_ids": [
                    fields.Command.create(
                        {"product_id": product.id, "price_unit": 500, "tax_ids": []}
                    )
                ],
            }
        )
        # The domain of the menu itself.
        action = self.env.ref("psychology_report.income_action")
        domain = [*literal_eval(action.domain), ("partner_id", "=", partner.id)]
        report = self.env["account.invoice.report"]
        self.assertFalse(report.search(domain))
        move.action_post()
        self.env.flush_all()
        self.assertEqual(report.search(domain).mapped("price_subtotal"), [500])
