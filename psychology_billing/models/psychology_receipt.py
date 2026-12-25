import base64

from odoo import api, fields, models
from odoo.exceptions import ValidationError

MAX_SIZE = 5 * 1024 * 1024
# Magic bytes of the accepted files: the name is not trusted.
SIGNATURES = {
    b"\x89PNG\r\n\x1a\n": "png",
    b"\xff\xd8\xff": "jpg",
    b"%PDF-": "pdf",
}
READERS = "psychology_base.group_reception,psychology_base.group_therapist"


class PsychologyReceipt(models.Model):
    _name = "psychology.receipt"
    _description = "Payment Receipt"
    _order = "id desc"

    patient_id = fields.Many2one(
        "psychology.patient", required=True, ondelete="restrict", index=True
    )
    company_id = fields.Many2one(related="patient_id.company_id", store=True)
    currency_id = fields.Many2one(related="company_id.currency_id")
    appointment_ids = fields.Many2many(
        "psychology.appointment",
        "psychology_receipt_appointment_rel",
        "receipt_id",
        "appointment_id",
        string="Paid appointments",
        required=True,
        help="The no-shows and late cancellations this payment covers.",
    )
    amount = fields.Monetary(
        compute="_compute_amount", store=True, readonly=False
    )
    reference = fields.Char(help="Reference or tracking key of the transfer.")
    file = fields.Binary(
        string="Receipt", attachment=True, required=True, groups=READERS
    )
    filename = fields.Char(groups=READERS)
    state = fields.Selection(
        [
            ("submitted", "Submitted"),
            ("reception_approved", "Approved by reception"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        ],
        default="submitted",
        required=True,
        readonly=True,
        copy=False,
        index=True,
    )
    reject_reason = fields.Char(readonly=True, copy=False)
    uploaded_by_id = fields.Many2one(
        "res.users", default=lambda self: self.env.user, readonly=True, copy=False
    )

    @api.depends("appointment_ids")
    def _compute_amount(self):
        for receipt in self:
            receipt.amount = sum(receipt.appointment_ids.sudo().mapped("price"))

    @api.constrains("file", "filename")
    def _check_file(self):
        for receipt in self.sudo():
            content = base64.b64decode(receipt.file or b"")
            if len(content) > MAX_SIZE:
                raise ValidationError(
                    self.env._("The receipt cannot be larger than 5 MB.")
                )
            if not any(content.startswith(magic) for magic in SIGNATURES):
                raise ValidationError(
                    self.env._("The receipt must be an image (JPG, PNG) or a PDF.")
                )

    @api.constrains("appointment_ids", "patient_id")
    def _check_appointments(self):
        for receipt in self.sudo():
            if not receipt.appointment_ids:
                raise ValidationError(
                    self.env._("Choose what the payment is for.")
                )
            if receipt.state != "submitted":
                continue
            if any(
                a.patient_id != receipt.patient_id or not a.penalty_pending
                for a in receipt.appointment_ids
            ):
                raise ValidationError(
                    self.env._(
                        "A receipt only covers pending payments of its patient."
                    )
                )
