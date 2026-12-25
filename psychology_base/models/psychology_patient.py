from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

ADULT_AGE = 18


class PsychologyPatient(models.Model):
    _name = "psychology.patient"
    _description = "Patient"
    _inherits = {"res.partner": "partner_id"}
    _order = "id desc"

    partner_id = fields.Many2one(
        "res.partner",
        string="Related Contact",
        required=True,
        ondelete="restrict",
        index=True,
    )
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )
    birthdate = fields.Date()
    age = fields.Integer(compute="_compute_age")
    is_minor = fields.Boolean(string="Minor", compute="_compute_age")
    therapist_id = fields.Many2one(
        "res.users",
        string="Therapist",
        index=True,
        default=lambda self: self._default_therapist(),
        domain=lambda self: [
            (
                "all_group_ids",
                "in",
                self.env.ref("psychology_base.group_therapist").ids,
            )
        ],
    )
    guardian_ids = fields.Many2many(
        "res.partner",
        "psychology_patient_guardian_rel",
        "patient_id",
        "partner_id",
        string="Guardians",
    )

    _partner_company_unique = models.Constraint(
        "UNIQUE(partner_id, company_id)",
        "This contact is already a patient.",
    )

    @api.model
    def _default_therapist(self):
        """A therapist who registers a patient is, by default, their therapist."""
        return self.env.user if self._is_therapist_only() else self.env["res.users"]

    @api.model
    def _is_therapist_only(self):
        user = self.env.user
        return user.has_group("psychology_base.group_therapist") and not (
            user.has_group("psychology_base.group_reception")
        )

    @api.model_create_multi
    def create(self, vals_list):
        if not self._is_therapist_only():
            return super().create(vals_list)
        # A therapist only registers patients for themselves. They cannot create
        # contacts, so the record is created with elevated rights once checked.
        user = self.env.user
        for vals in vals_list:
            if vals.get("therapist_id", user.id) != user.id:
                raise AccessError(
                    self.env._("A therapist can only register their own patients.")
                )
            vals["therapist_id"] = user.id
        return (
            super(PsychologyPatient, self.sudo()).create(vals_list).with_env(self.env)
        )

    @api.constrains("therapist_id", "partner_id")
    def _check_therapist(self):
        for patient in self:
            if not patient.therapist_id:
                raise ValidationError(
                    self.env._("Every patient needs an assigned therapist.")
                )

    @api.depends("birthdate")
    def _compute_age(self):
        today = fields.Date.context_today(self)
        for patient in self:
            born = patient.birthdate
            patient.age = relativedelta(today, born).years if born else 0
            patient.is_minor = bool(born) and patient.age < ADULT_AGE

    @api.constrains("birthdate", "guardian_ids", "partner_id")
    def _check_guardians(self):
        today = fields.Date.context_today(self)
        for patient in self:
            if patient.birthdate and patient.birthdate > today:
                raise ValidationError(
                    self.env._("The birthdate cannot be in the future.")
                )
            if patient.partner_id in patient.guardian_ids:
                raise ValidationError(
                    self.env._("A patient cannot be their own guardian.")
                )
            if patient.is_minor and not patient.guardian_ids:
                raise ValidationError(self.env._("A minor patient needs a guardian."))
