from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

SIGNATURE_FIELDS = {"state", "signed_date", "author_id"}


class PsychologyNote(models.Model):
    _name = "psychology.note"
    _inherit = "psychology.audit.mixin"
    _description = "Session Note"
    _order = "date desc, id desc"
    _audited_fields = ("content",)

    record_id = fields.Many2one(
        "psychology.record", required=True, ondelete="restrict", index=True
    )
    patient_id = fields.Many2one(related="record_id.patient_id", store=True)
    date = fields.Datetime(required=True, default=fields.Datetime.now)
    author_id = fields.Many2one(
        "res.users",
        string="Author",
        required=True,
        readonly=True,
        default=lambda self: self.env.user,
    )
    content = fields.Text(required=True, prefetch=False)
    state = fields.Selection(
        [("draft", "Draft"), ("signed", "Signed")],
        required=True,
        readonly=True,
        default="draft",
        copy=False,
    )
    signed_date = fields.Datetime(string="Signed on", readonly=True, copy=False)
    amends_id = fields.Many2one(
        "psychology.note", string="Corrects", ondelete="restrict", copy=False
    )

    @api.depends("patient_id", "date")
    def _compute_display_name(self):
        for note in self:
            day = fields.Date.to_string(note.date)
            note.display_name = f"{note.patient_id.name} - {day}"

    @api.constrains("amends_id", "record_id")
    def _check_amends(self):
        for note in self.filtered("amends_id"):
            original = note.amends_id
            if original.state != "signed" or original.record_id != note.record_id:
                raise ValidationError(
                    self.env._("Only a signed note of this record can be corrected.")
                )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not self.env.su:
                # Nobody can create a note already signed or as someone else.
                vals.update(state="draft", signed_date=False, author_id=self.env.uid)
        return super().create(vals_list)

    def _check_editable(self):
        if any(note.state == "signed" for note in self):
            raise UserError(
                self.env._("A signed note cannot be changed. Add a correction.")
            )
        if not self.env.su and any(n.author_id != self.env.user for n in self):
            raise AccessError(self.env._("Only the author can change this note."))

    def write(self, vals):
        self._check_editable()
        if not self.env.su and SIGNATURE_FIELDS & set(vals):
            raise AccessError(self.env._("Use the Sign button to sign a note."))
        return super().write(vals)

    def action_sign(self):
        self.check_access("write")
        self._check_editable()
        # sudo() only to set the protected signature fields, checked above.
        super(PsychologyNote, self.sudo()).write(
            {"state": "signed", "signed_date": fields.Datetime.now()}
        )
        self.env["psychology.access.log"]._add(self, "sign")

    def action_amend(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "view_mode": "form",
            "context": {
                "default_record_id": self.record_id.id,
                "default_amends_id": self.id,
            },
        }
