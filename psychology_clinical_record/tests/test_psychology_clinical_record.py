import base64

from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger


@tagged("post_install", "-at_install")
class TestClinicalRecord(TransactionCase):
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
        cls.manager = new_test_user(
            cls.env, "boss", groups="psychology_base.group_manager"
        )
        cls.patient = cls.env["psychology.patient"].create(
            {"name": "Secret Patient", "therapist_id": cls.therapist.id}
        )
        cls.record = (
            cls.env["psychology.record"]
            .with_user(cls.therapist)
            .create({"patient_id": cls.patient.id, "diagnosis": "Private"})
        )
        cls.note = (
            cls.env["psychology.note"]
            .with_user(cls.therapist)
            .create({"record_id": cls.record.id, "content": "First session"})
        )
        cls.document = (
            cls.env["psychology.document"]
            .with_user(cls.therapist)
            .create(
                {
                    "record_id": cls.record.id,
                    "name": "test.txt",
                    "file": base64.b64encode(b"private"),
                }
            )
        )

    def _attachment(self):
        return (
            self.env["ir.attachment"]
            .sudo()
            .search(
                [
                    ("res_model", "=", "psychology.document"),
                    ("res_field", "=", "file"),
                    ("res_id", "=", self.document.id),
                ]
            )
        )

    def _logs(self, user, operation, record):
        return self.env["psychology.access.log"].search(
            [
                ("user_id", "=", user.id),
                ("operation", "=", operation),
                ("res_model", "=", record._name),
                ("res_id", "=", record.id),
            ]
        )

    def test_only_assigned_therapist_reads(self):
        for record in (self.record, self.note, self.document):
            for user in (self.reception, self.other, self.manager):
                self.env.invalidate_all()
                with self.assertRaises(AccessError):
                    record.with_user(user).read(["display_name"])
        attachment = self._attachment()
        self.assertTrue(attachment)
        for user in (self.reception, self.other):
            with self.assertRaises(AccessError):
                attachment.with_user(user).read(["datas"])

    def test_new_therapist_takes_over(self):
        self.patient.therapist_id = self.other
        self.env.invalidate_all()
        self.assertEqual(self.note.with_user(self.other).content, "First session")
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            self.note.with_user(self.therapist).read(["content"])
        with self.assertRaises(AccessError):
            self.note.with_user(self.other).write({"content": "Not mine"})

    def test_signed_note_is_immutable(self):
        note = self.note.with_user(self.therapist)
        with self.assertRaises(AccessError):
            note.write({"state": "signed"})
        note.action_sign()
        self.assertEqual(note.state, "signed")
        self.assertTrue(note.signed_date)
        with self.assertRaises(UserError):
            note.content = "Changed"
        with self.assertRaises(UserError):
            self.note.sudo().write({"content": "Changed"})
        correction = note.create(
            {"record_id": self.record.id, "content": "Fix", "amends_id": note.id}
        )
        self.assertEqual(correction.state, "draft")

    def test_only_signed_notes_are_corrected(self):
        with self.assertRaises(ValidationError):
            self.env["psychology.note"].with_user(self.therapist).create(
                {
                    "record_id": self.record.id,
                    "content": "Fix",
                    "amends_id": self.note.id,
                }
            )

    def test_cannot_forge_signature(self):
        note = (
            self.env["psychology.note"]
            .with_user(self.therapist)
            .create(
                {
                    "record_id": self.record.id,
                    "content": "x",
                    "state": "signed",
                    "author_id": self.other.id,
                }
            )
        )
        self.assertEqual(note.state, "draft")
        self.assertEqual(note.author_id, self.therapist)

    def test_nothing_is_deleted(self):
        for record in (self.record, self.note, self.document):
            with self.assertRaises(AccessError):
                record.with_user(self.therapist).unlink()
            with self.assertRaises(UserError):
                record.sudo().unlink()
        with self.assertRaises(UserError):
            self._attachment().with_user(self.therapist).unlink()
        with self.assertRaises(UserError):
            self.document.with_user(self.therapist).write(
                {"file": base64.b64encode(b"other")}
            )
        with self.assertRaises(UserError):
            self.record.write({"patient_id": self.patient.id})

    def test_audit_log(self):
        self.assertTrue(self._logs(self.therapist, "create", self.note))
        self.env.invalidate_all()
        self.env.cr.cache.pop("psychology_read", None)
        # Listing does not load clinical content, so it is not logged.
        self.env["psychology.note"].with_user(self.therapist).search_read(
            [("id", "=", self.note.id)], ["date", "state"]
        )
        self.assertFalse(self._logs(self.therapist, "read", self.note))
        self.note.with_user(self.therapist).read(["content"])
        self.assertEqual(len(self._logs(self.therapist, "read", self.note)), 1)
        self.record.with_user(self.therapist).write({"diagnosis": "Other"})
        log = self._logs(self.therapist, "write", self.record)
        self.assertEqual(log.changed_fields, "diagnosis")
        with self.assertRaises(UserError):
            log.sudo().unlink()
        with self.assertRaises(AccessError):
            log.with_user(self.therapist).read(["operation"])

    def test_therapist_change_is_logged(self):
        self.patient.with_user(self.manager).write(
            {"therapist_id": self.other.id}
        )
        self.assertTrue(self._logs(self.manager, "write", self.patient))

    @mute_logger("odoo.sql_db")
    def test_record_is_unique(self):
        with self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.env["psychology.record"].create({"patient_id": self.patient.id})
