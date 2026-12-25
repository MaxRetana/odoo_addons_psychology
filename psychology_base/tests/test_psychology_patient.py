from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPsychologyPatient(TransactionCase):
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
        cls.patient = (
            cls.env["psychology.patient"]
            .with_user(cls.reception)
            .create({"name": "Test Patient", "therapist_id": cls.therapist.id})
        )

    def _search_as(self, user):
        return (
            self.env["psychology.patient"]
            .with_user(user)
            .search([("id", "=", self.patient.id)])
        )

    def test_visibility(self):
        self.assertTrue(self._search_as(self.reception))
        self.assertTrue(self._search_as(self.therapist))
        self.assertFalse(self._search_as(self.other))
        with self.assertRaises(AccessError):
            self._search_as(self.employee)

    def test_therapist_cannot_modify(self):
        with self.assertRaises(AccessError):
            self.patient.with_user(self.therapist).write({"therapist_id": False})

    def test_minor_needs_guardian(self):
        birthdate = fields.Date.today() - relativedelta(years=10)
        with self.assertRaises(ValidationError):
            self.patient.birthdate = birthdate

    def test_minor_with_guardian(self):
        guardian = self.env["res.partner"].create({"name": "Test Guardian"})
        self.patient.write(
            {
                "birthdate": fields.Date.today() - relativedelta(years=10),
                "guardian_ids": [fields.Command.link(guardian.id)],
            }
        )
        self.assertTrue(self.patient.is_minor)
        self.assertEqual(self.patient.age, 10)

    def test_own_guardian(self):
        with self.assertRaises(ValidationError):
            self.patient.guardian_ids = self.patient.partner_id

    def test_future_birthdate(self):
        with self.assertRaises(ValidationError):
            self.patient.birthdate = fields.Date.today() + relativedelta(days=1)

    def test_therapist_registers_own_patient(self):
        patient = (
            self.env["psychology.patient"]
            .with_user(self.therapist)
            .create({"name": "Own Patient"})
        )
        self.assertEqual(patient.therapist_id, self.therapist)
        self.assertEqual(patient.create_uid, self.therapist)

    def test_therapist_cannot_register_for_another(self):
        with self.assertRaises(AccessError):
            self.env["psychology.patient"].with_user(self.therapist).create(
                {"name": "Other Patient", "therapist_id": self.other.id}
            )

    def test_reception_must_choose_therapist(self):
        with self.assertRaises(ValidationError):
            self.env["psychology.patient"].with_user(self.reception).create(
                {"name": "No Therapist"}
            )

    def test_reception_changes_therapist(self):
        self.patient.with_user(self.reception).therapist_id = self.other
        self.assertEqual(self.patient.therapist_id, self.other)
        with self.assertRaises(ValidationError):
            self.patient.with_user(self.reception).therapist_id = False

    def test_therapist_cannot_hand_over_patient(self):
        with self.assertRaises(AccessError):
            self.patient.with_user(self.therapist).therapist_id = self.other

    def test_employee_cannot_register(self):
        with self.assertRaises(AccessError):
            self.env["psychology.patient"].with_user(self.employee).create(
                {"name": "Nobody", "therapist_id": self.therapist.id}
            )
