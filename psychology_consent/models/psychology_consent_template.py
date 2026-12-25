from odoo import fields, models
from odoo.exceptions import UserError

CONSENT_KINDS = [
    ("privacy", "Privacy Notice"),
    ("treatment", "Informed Consent"),
]
LOCKED_FIELDS = {"body", "kind"}


class PsychologyConsentTemplate(models.Model):
    _name = "psychology.consent.template"
    _description = "Consent Template"
    _order = "kind, id desc"

    name = fields.Char(required=True)
    kind = fields.Selection(CONSENT_KINDS, required=True, string="Type")
    body = fields.Html(required=True)
    approved = fields.Boolean(
        string="Legally reviewed",
        copy=False,
        help="Only reviewed templates can be signed.",
    )
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company")

    def write(self, vals):
        if LOCKED_FIELDS & set(vals):
            consents = self.env["psychology.consent"].sudo()
            if consents.search_count([("template_id", "in", self.ids)], limit=1):
                raise UserError(
                    self.env._(
                        "This template is already in use. Duplicate it to make a "
                        "new version and archive this one."
                    )
                )
        return super().write(vals)
