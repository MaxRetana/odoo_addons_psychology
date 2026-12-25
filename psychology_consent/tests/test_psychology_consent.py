import base64

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged

# 1x1 transparent PNG
PNG = base64.b64encode(
    base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChw"
        "GA60e6kgAAAABJRU5ErkJggg=="
    )
)


@tagged("post_install", "-at_install")
class TestPsychologyConsent(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.reception = new_test_user(
            cls.env, "reception", groups="psychology_base.group_reception"
        )
        cls.other = new_test_user(
            cls.env, "other", groups="psychology_base.group_therapist"
        )
        cls.owner = new_test_user(
            cls.env, "owner", groups="psychology_base.group_therapist"
        )
        cls.patient = cls.env["psychology.patient"].create(
            {"name": "Test Adult", "therapist_id": cls.owner.id}
        )
        cls.template = cls.env.ref("psychology_consent.template_privacy")
        cls.template.approved = True

    def _consent(self, patient=None, **vals):
        return (
            self.env["psychology.consent"]
            .with_user(self.reception)
            .create(
                {
                    "patient_id": (patient or self.patient).id,
                    "template_id": self.template.id,
                    **vals,
                }
            )
        )

    def test_adult_signs(self):
        self.assertTrue(self.patient.missing_consent)
        consent = self._consent(signature=PNG)
        self.assertEqual(consent.signer_id, self.patient.partner_id)
        consent.action_sign()
        self.assertEqual(consent.state, "signed")
        self.assertEqual(consent.recorded_by_id, self.reception)
        # The informed consent is still missing.
        self.assertTrue(self.patient.missing_consent)
        treatment = self.env.ref("psychology_consent.template_treatment")
        treatment.approved = True
        self._consent(template_id=treatment.id, signature=PNG).action_sign()
        self.assertFalse(self.patient.missing_consent)

    def test_guardian_signs_for_minor(self):
        guardian = self.env["res.partner"].create({"name": "Test Guardian"})
        minor = self.env["psychology.patient"].create(
            {
                "name": "Test Minor",
                "therapist_id": self.owner.id,
                "birthdate": fields.Date.today() - relativedelta(years=10),
                "guardian_ids": [Command.link(guardian.id)],
            }
        )
        consent = self._consent(minor, signature=PNG)
        self.assertEqual(consent.signer_id, guardian)
        consent.signer_id = minor.partner_id
        with self.assertRaises(ValidationError):
            consent.action_sign()
        consent.signer_id = guardian
        consent.action_sign()

    def test_requirements_to_sign(self):
        with self.assertRaises(ValidationError):
            self._consent().action_sign()
        self.template.approved = False
        with self.assertRaises(ValidationError):
            self._consent(signature=PNG).action_sign()

    def test_signed_is_frozen(self):
        consent = self._consent(signature=PNG, state="signed", body="<p>Fake</p>")
        self.assertEqual(consent.state, "draft")
        self.assertEqual(consent.body, self.template.body)
        with self.assertRaises(AccessError):
            consent.write({"state": "signed"})
        consent.action_sign()
        with self.assertRaises(UserError):
            consent.signature = False
        with self.assertRaises(UserError):
            consent.sudo().unlink()
        attachment = (
            self.env["ir.attachment"]
            .sudo()
            .search(
                [
                    ("res_model", "=", consent._name),
                    ("res_field", "=", "signature"),
                    ("res_id", "=", consent.id),
                ]
            )
        )
        with self.assertRaises(UserError):
            attachment.with_user(self.reception).unlink()
        with self.assertRaises(UserError):
            self.template.body = "<p>Changed</p>"

    def test_revoke(self):
        consent = self._consent(signature=PNG)
        consent.action_sign()
        with self.assertRaises(ValidationError):
            consent.action_revoke()
        consent.revoke_reason = "Asked by the patient"
        consent.action_revoke()
        self.assertEqual(consent.state, "revoked")
        with self.assertRaises(UserError):
            consent.revoke_reason = "Other"

    def test_other_therapist_has_no_access(self):
        consent = self._consent()
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            consent.with_user(self.other).read(["state"])

    def test_report(self):
        consent = self._consent(signature=PNG)
        consent.action_sign()
        html = self.env["ir.actions.report"]._render_qweb_html(
            "psychology_consent.report_consent", consent.ids
        )[0]
        self.assertIn(b"Test Adult", html)
