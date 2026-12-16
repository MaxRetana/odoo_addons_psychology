from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

LOCKED_FIELDS = {"item_ids", "option_ids", "range_ids"}


class PsychologyScale(models.Model):
    _name = "psychology.scale"
    _description = "Assessment Scale"
    _order = "name"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    instructions = fields.Text()
    license_note = fields.Char(
        string="License or permission",
        help="Why the practice may use this instrument: license, purchase or "
        "written permission of its author.",
    )
    license_confirmed = fields.Boolean(
        string="Use is allowed",
        copy=False,
        help="Only scales whose use is allowed can be applied.",
    )
    item_ids = fields.One2many(
        "psychology.scale.item", "scale_id", string="Items", copy=True
    )
    option_ids = fields.One2many(
        "psychology.scale.option", "scale_id", string="Answer options", copy=True
    )
    range_ids = fields.One2many(
        "psychology.scale.range", "scale_id", string="Score ranges", copy=True
    )
    company_id = fields.Many2one("res.company")

    @api.constrains("license_confirmed", "license_note")
    def _check_license(self):
        if any(s.license_confirmed and not s.license_note for s in self):
            raise ValidationError(
                self.env._("Write the license or permission of the scale.")
            )

    def write(self, vals):
        if LOCKED_FIELDS & set(vals):
            self._check_unused()
        return super().write(vals)

    def _check_unused(self):
        """Changing a used scale would change the meaning of past results."""
        assessments = self.env["psychology.assessment"].sudo()
        if assessments.search_count([("scale_id", "in", self.ids)], limit=1):
            raise UserError(
                self.env._(
                    "This scale is already in use. Duplicate it to make a new "
                    "version and archive this one."
                )
            )


class PsychologyScalePart(models.AbstractModel):
    _name = "psychology.scale.part"
    _description = "Part of an Assessment Scale"

    scale_id = fields.Many2one(
        "psychology.scale", required=True, ondelete="cascade", index=True
    )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.scale_id._check_unused()
        return records

    def write(self, vals):
        self.scale_id._check_unused()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_unused_scale(self):
        self.scale_id._check_unused()


class PsychologyScaleItem(models.Model):
    _name = "psychology.scale.item"
    _inherit = "psychology.scale.part"
    _description = "Scale Item"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    name = fields.Char(string="Item", required=True)
    reverse = fields.Boolean(string="Reverse scored")


class PsychologyScaleOption(models.Model):
    _name = "psychology.scale.option"
    _inherit = "psychology.scale.part"
    _description = "Scale Answer Option"
    _order = "value, id"

    name = fields.Char(string="Answer", required=True)
    value = fields.Integer(required=True)


class PsychologyScaleRange(models.Model):
    _name = "psychology.scale.range"
    _inherit = "psychology.scale.part"
    _description = "Scale Score Range"
    _order = "minimum, id"

    minimum = fields.Integer(required=True)
    maximum = fields.Integer(required=True)
    name = fields.Char(string="Interpretation", required=True)

    @api.constrains("minimum", "maximum", "scale_id")
    def _check_bounds(self):
        for score in self:
            others = score.scale_id.range_ids - score
            if score.minimum > score.maximum or any(
                o.minimum <= score.maximum and score.minimum <= o.maximum
                for o in others
            ):
                raise ValidationError(self.env._("Score ranges cannot overlap."))
