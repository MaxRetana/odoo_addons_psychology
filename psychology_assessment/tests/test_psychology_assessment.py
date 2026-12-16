from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPsychologyAssessment(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for name in ("reception", "therapist", "other", "manager"):
            group = "therapist" if name == "other" else name
            user = new_test_user(
                cls.env, f"psy_{name}", groups=f"psychology_base.group_{group}"
            )
            setattr(cls, name, user)
        cls.patient = cls.env["psychology.patient"].create(
            {"name": "Test Patient", "therapist_id": cls.therapist.id}
        )
        # Invented instrument: real ones have their own licenses.
        cls.scale = cls.env["psychology.scale"].create(
            {
                "name": "Invented scale",
                "license_note": "Written for the tests",
                "license_confirmed": True,
                "item_ids": [
                    Command.create({"name": "Direct item"}),
                    Command.create({"name": "Reverse item", "reverse": True}),
                ],
                "option_ids": [
                    Command.create({"name": str(v), "value": v}) for v in range(4)
                ],
                "range_ids": [
                    Command.create({"minimum": 0, "maximum": 2, "name": "Low"}),
                    Command.create({"minimum": 3, "maximum": 6, "name": "High"}),
                ],
            }
        )

    def _apply(self, user=None, **vals):
        return (
            self.env["psychology.assessment"]
            .with_user(user or self.therapist)
            .create(
                {"patient_id": self.patient.id, "scale_id": self.scale.id, **vals}
            )
        )

    def _answer(self, assessment, *values):
        options = {o.value: o for o in self.scale.option_ids}
        for answer, value in zip(assessment.answer_ids, values, strict=True):
            answer.option_id = options[value]

    def test_score_with_reverse_item(self):
        assessment = self._apply(score=99, state="done")
        self.assertEqual(assessment.state, "draft")
        with self.assertRaises(ValidationError):
            assessment.action_finish()
        self._answer(assessment, 3, 0)
        assessment.action_finish()
        self.assertEqual(assessment.score, 6)
        self.assertEqual(assessment.interpretation, "High")

    def test_finished_is_frozen(self):
        assessment = self._apply()
        self._answer(assessment, 0, 3)
        assessment.action_finish()
        with self.assertRaises(UserError):
            assessment.observations = "Later"
        with self.assertRaises(UserError):
            assessment.answer_ids[0].option_id = False
        with self.assertRaises(UserError):
            assessment.action_finish()
        with self.assertRaises(UserError):
            assessment.unlink()
        with self.assertRaises(UserError):
            assessment.sudo().answer_ids.unlink()

    def test_cannot_forge_the_score(self):
        assessment = self._apply()
        with self.assertRaises(AccessError):
            assessment.score = 1

    def test_license_required(self):
        self.scale.license_confirmed = False
        with self.assertRaises(ValidationError):
            self._apply()
        with self.assertRaises(ValidationError):
            self.scale.write({"license_note": False, "license_confirmed": True})

    def test_used_scale_is_locked(self):
        self._apply()
        with self.assertRaises(UserError):
            self.scale.item_ids[0].name = "Changed"
        with self.assertRaises(UserError):
            self.scale.write({"option_ids": [Command.create({"name": "9", "value": 9})]})
        self.scale.active = False

    def test_overlapping_ranges(self):
        with self.assertRaises(ValidationError):
            self.env["psychology.scale.range"].create(
                {"scale_id": self.scale.id, "minimum": 2, "maximum": 4, "name": "x"}
            )

    def test_only_assigned_therapist(self):
        assessment = self._apply()
        for user in (self.other, self.reception, self.manager):
            with self.assertRaises(AccessError):
                assessment.with_user(user).read(["score"])
            with self.assertRaises(AccessError):
                assessment.answer_ids.with_user(user).read(["option_id"])
        with self.assertRaises(AccessError):
            self._apply(user=self.other)

    def test_reading_answers_is_logged_once(self):
        assessment = self._apply()
        log = self.env["psychology.access.log"]
        domain = [("res_model", "=", assessment._name), ("operation", "=", "read")]
        self.env.invalidate_all()
        self.env.cr.cache.pop("psychology_read", None)
        before = log.search_count(domain)
        assessment.answer_ids.read(["option_id"])
        self.assertEqual(log.search_count(domain), before + 1)
