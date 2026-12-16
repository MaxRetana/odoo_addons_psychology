from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

# Set only when the assessment is created or finished.
PROTECTED_FIELDS = {"state", "score", "interpretation", "done_date"}


class PsychologyAssessment(models.Model):
    _name = "psychology.assessment"
    _inherit = "psychology.audit.mixin"
    _description = "Assessment"
    _order = "date desc, id desc"
    _audited_fields = ("score", "interpretation", "observations")

    patient_id = fields.Many2one(
        "psychology.patient", required=True, ondelete="restrict", index=True
    )
    scale_id = fields.Many2one(
        "psychology.scale", required=True, ondelete="restrict"
    )
    instructions = fields.Text(related="scale_id.instructions")
    date = fields.Date(required=True, default=fields.Date.context_today)
    answer_ids = fields.One2many(
        "psychology.assessment.answer", "assessment_id", string="Answers"
    )
    observations = fields.Text(prefetch=False)
    state = fields.Selection(
        [("draft", "Draft"), ("done", "Done")],
        required=True,
        readonly=True,
        default="draft",
        copy=False,
    )
    score = fields.Integer(readonly=True, copy=False, prefetch=False)
    interpretation = fields.Char(readonly=True, copy=False, prefetch=False)
    done_date = fields.Datetime(string="Finished on", readonly=True, copy=False)

    @api.depends("patient_id", "scale_id")
    def _compute_display_name(self):
        for assessment in self:
            assessment.display_name = (
                f"{assessment.patient_id.name} - {assessment.scale_id.name}"
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            scale = self.env["psychology.scale"].browse(vals.get("scale_id"))
            if not scale.license_confirmed:
                raise ValidationError(
                    self.env._("The use of this scale has not been confirmed.")
                )
            if not (scale.item_ids and scale.option_ids):
                raise ValidationError(
                    self.env._("The scale needs items and answer options.")
                )
            if not self.env.su:
                for name in PROTECTED_FIELDS | {"answer_ids"}:
                    vals.pop(name, None)
        assessments = super().create(vals_list)
        # sudo(): therapists answer the items, they cannot add or remove them.
        self.env["psychology.assessment.answer"].sudo().create(
            [
                {"assessment_id": assessment.id, "item_id": item.id}
                for assessment in assessments
                for item in assessment.scale_id.item_ids
            ]
        )
        return assessments

    def write(self, vals):
        if {"patient_id", "scale_id"} & set(vals):
            raise UserError(
                self.env._("The patient and the scale cannot be changed.")
            )
        if not self.env.su:
            if PROTECTED_FIELDS & set(vals):
                raise AccessError(self.env._("Use the Finish button."))
            self._check_draft()
        return super().write(vals)

    def _check_draft(self):
        if any(a.sudo().state == "done" for a in self):
            raise UserError(self.env._("A finished assessment cannot be changed."))

    def action_finish(self):
        self.check_access("write")
        self._check_draft()
        for assessment in self:
            answers = assessment.answer_ids
            if not answers or any(not a.option_id for a in answers):
                raise ValidationError(self.env._("Answer every item first."))
            scale = assessment.scale_id
            values = scale.option_ids.mapped("value")
            score = sum(
                max(values) + min(values) - a.option_id.value
                if a.item_id.reverse
                else a.option_id.value
                for a in answers
            )
            found = scale.range_ids.filtered(
                lambda r, score=score: r.minimum <= score <= r.maximum
            )[:1]
            # sudo() only to set the protected fields, checked above.
            super(PsychologyAssessment, assessment.sudo()).write(
                {
                    "state": "done",
                    "score": score,
                    "interpretation": found.name,
                    "done_date": fields.Datetime.now(),
                }
            )


class PsychologyAssessmentAnswer(models.Model):
    _name = "psychology.assessment.answer"
    _description = "Assessment Answer"
    _order = "id"

    assessment_id = fields.Many2one(
        "psychology.assessment", required=True, ondelete="restrict", index=True
    )
    patient_id = fields.Many2one(related="assessment_id.patient_id", store=True)
    scale_id = fields.Many2one(related="assessment_id.scale_id")
    item_id = fields.Many2one(
        "psychology.scale.item", required=True, readonly=True, ondelete="restrict"
    )
    option_id = fields.Many2one(
        "psychology.scale.option",
        string="Answer",
        ondelete="restrict",
        domain="[('scale_id', '=', scale_id)]",
        prefetch=False,
    )

    def _fetch_query(self, query, fields):
        records = super()._fetch_query(query, fields)
        if not self.env.su and any(f.name == "option_id" for f in fields):
            # One log entry per assessment, not one per answer.
            seen = self.env.cr.cache.setdefault("psychology_read", set())
            assessments = records.sudo().assessment_id
            new = assessments.filtered(
                lambda a: (self.env.uid, a._name, a.id) not in seen
            )
            if new:
                seen.update((self.env.uid, new._name, i) for i in new.ids)
                self.env["psychology.access.log"]._add(new, "read")
        return records

    @api.constrains("option_id")
    def _check_option(self):
        for answer in self.filtered("option_id"):
            if answer.option_id.scale_id != answer.item_id.scale_id:
                raise ValidationError(
                    self.env._("That answer belongs to another scale.")
                )

    def write(self, vals):
        if not self.env.su:
            if set(vals) - {"option_id"}:
                raise AccessError(self.env._("Only the answer can be changed."))
            self.assessment_id._check_draft()
        result = super().write(vals)
        self.env["psychology.access.log"]._add(
            self.sudo().assessment_id, "write", list(vals)
        )
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._("Clinical information cannot be deleted."))
