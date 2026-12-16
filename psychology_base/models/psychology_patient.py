from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError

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
