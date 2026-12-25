from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

# Set only by the buttons.
PROTECTED_FIELDS = {"state", "signed_date", "recorded_by_id", "revoked_date", "body"}


class PsychologyConsent(models.Model):
    _name = "psychology.consent"
    _description = "Consent"
    _order = "id desc"

    patient_id = fields.Many2one(
        "psychology.patient", required=True, ondelete="restrict", index=True
    )
    template_id = fields.Many2one(
        "psychology.consent.template", required=True, ondelete="restrict"
    )
    kind = fields.Selection(related="template_id.kind", store=True, string="Type")
    body = fields.Html(
        compute="_compute_body", store=True, precompute=True, readonly=True
    )
    allowed_signer_ids = fields.Many2many(
        "res.partner", compute="_compute_allowed_signer_ids"
    )
    signer_id = fields.Many2one(
        "res.partner",
        string="Signed by",
        compute="_compute_signer_id",
        store=True,
        readonly=False,
        precompute=True,
    )
    signature = fields.Binary(attachment=True, copy=False)
    scanned_file = fields.Binary(
        string="Signed paper copy", attachment=True, copy=False
    )
    state = fields.Selection(
        [("draft", "Draft"), ("signed", "Signed"), ("revoked", "Revoked")],
        required=True,
        readonly=True,
        default="draft",
        copy=False,
    )
    signed_date = fields.Datetime(string="Signed on", readonly=True, copy=False)
    recorded_by_id = fields.Many2one(
        "res.users", string="Recorded by", readonly=True, copy=False
    )
    revoke_reason = fields.Char(copy=False)
    revoked_date = fields.Datetime(string="Revoked on", readonly=True, copy=False)

    @api.depends("template_id")
    def _compute_body(self):
        for consent in self:
            consent.body = consent.template_id.body

    @api.depends("patient_id")
    def _compute_allowed_signer_ids(self):
        for consent in self:
            patient = consent.patient_id
            consent.allowed_signer_ids = (
                patient.guardian_ids if patient.is_minor else patient.partner_id
            )

    @api.depends("patient_id")
    def _compute_signer_id(self):
        for consent in self:
            allowed = consent.allowed_signer_ids
            consent.signer_id = allowed._origin if len(allowed) == 1 else False

    @api.depends("patient_id", "template_id")
    def _compute_display_name(self):
        for consent in self:
            consent.display_name = (
                f"{consent.patient_id.name} - {consent.template_id.name}"
            )

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                for name in PROTECTED_FIELDS:
                    vals.pop(name, None)
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if PROTECTED_FIELDS & set(vals):
                raise AccessError(self.env._("Use the buttons to change the status."))
            if any(c.state == "revoked" for c in self):
                raise UserError(self.env._("A revoked consent cannot be changed."))
            signed = any(c.state == "signed" for c in self)
            if signed and set(vals) - {"revoke_reason"}:
                raise UserError(self.env._("A signed consent cannot be changed."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        if any(consent.state != "draft" for consent in self):
            raise UserError(self.env._("A signed consent cannot be deleted."))

    def action_sign(self):
        self.check_access("write")
        for consent in self:
            if consent.state != "draft":
                raise UserError(self.env._("This consent is already signed."))
            if not consent.template_id.approved:
                raise ValidationError(
                    self.env._("The template has not been legally reviewed.")
                )
            if consent.signer_id not in consent.allowed_signer_ids:
                raise ValidationError(
                    self.env._(
                        "An adult patient signs for themselves. For a minor, one "
                        "of the guardians signs."
                    )
                )
            if not (consent.signature or consent.scanned_file):
                raise ValidationError(
                    self.env._("Capture the signature or attach the signed copy.")
                )
        # sudo() only to set the protected fields, checked above.
        self.sudo().write(
            {
                "state": "signed",
                "signed_date": fields.Datetime.now(),
                "recorded_by_id": self.env.uid,
            }
        )

    def action_revoke(self):
        self.check_access("write")
        for consent in self:
            if consent.state != "signed" or not consent.revoke_reason:
                raise ValidationError(
                    self.env._("Write the reason to revoke a signed consent.")
                )
        self.sudo().write({"state": "revoked", "revoked_date": fields.Datetime.now()})
