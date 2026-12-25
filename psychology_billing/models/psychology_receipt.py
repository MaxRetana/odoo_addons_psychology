import base64

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import html_escape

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
    # The activities tell each reviewer; the chatter shows the uploaded file.
    _inherit = ["mail.thread", "mail.activity.mixin"]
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
    reception_user_id = fields.Many2one("res.users", readonly=True, copy=False)
    therapist_user_id = fields.Many2one("res.users", readonly=True, copy=False)
    log_ids = fields.One2many(
        "psychology.receipt.log", "receipt_id", readonly=True, groups=READERS
    )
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

    # ------------------------------------------------------------------
    # Review: reception first, then the therapist of the patient
    # ------------------------------------------------------------------

    _FINAL = ("approved", "rejected")

    @api.model_create_multi
    def create(self, vals_list):
        receipts = super(
            PsychologyReceipt, self.with_context(mail_create_nolog=True)
        ).create(vals_list)
        for receipt in receipts:
            receipt._log("submitted")
            receipt._post_file()
            receipt._notify_reception()
        return receipts

    @api.depends("patient_id", "reference")
    def _compute_display_name(self):
        for receipt in self:
            receipt.display_name = " - ".join(
                filter(None, [receipt.patient_id.name, receipt.reference])
            ) or self.env._("New")

    def _post_file(self):
        """Put the receipt in the chatter as an attachment, so whoever reviews it
        sees the preview there. The chatter is only read by those who can read
        the receipt: the attachment follows the access of the record.
        """
        self.ensure_one()
        receipt = self.sudo()
        # "attachments" and not "attachment_ids": the latter are ignored when the
        # one who posts is a portal user, which is who uploads from the portal.
        receipt.message_post(
            body=self.env._("Payment receipt uploaded."),
            attachments=[
                (
                    receipt.filename or self.env._("Receipt"),
                    base64.b64decode(receipt.file),
                )
            ],
            message_type="comment",
            subtype_xmlid="mail.mt_note",
            author_id=self.env.user.partner_id.id,
        )

    def write(self, vals):
        # Once it has been reviewed, what was reviewed cannot change: corrections
        # are new receipts.
        if not self.env.context.get("receipt_flow") and any(
            receipt.state != "submitted" for receipt in self
        ):
            raise UserError(self.env._("A reviewed receipt cannot be changed."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._("A receipt cannot be deleted."))

    def _log(self, action, reason=False):
        self.ensure_one()
        self.env["psychology.receipt.log"].sudo().create(
            {
                "receipt_id": self.id,
                "user_id": self.env.user.id,
                "action": action,
                "reason": reason,
            }
        )

    def _flow(self, vals):
        return self.sudo().with_context(receipt_flow=True).write(vals)

    def action_reception_approve(self):
        for receipt in self:
            if not self.env.user.has_group("psychology_base.group_reception"):
                raise AccessError(self.env._("Only reception reviews this step."))
            if receipt.state != "submitted":
                raise UserError(self.env._("This receipt is not waiting for reception."))
            receipt._flow(
                {"state": "reception_approved", "reception_user_id": self.env.user.id}
            )
            receipt._log("reception_approved")
            receipt._close_activities()
            receipt._notify_therapist()

    def action_approve(self):
        for receipt in self:
            patient = receipt.sudo().patient_id
            if self.env.user != patient.therapist_id:
                raise AccessError(
                    self.env._("Only the therapist of the patient reviews this step.")
                )
            if receipt.state != "reception_approved":
                raise UserError(
                    self.env._("Reception must approve the receipt first.")
                )
            if receipt.sudo().reception_user_id == self.env.user:
                raise UserError(
                    self.env._("You cannot approve both steps of the same receipt.")
                )
            receipt._flow({"state": "approved", "therapist_user_id": self.env.user.id})
            receipt._log("approved")
            receipt._close_activities()
            # What the patient owed is now paid: they can book again.
            receipt.sudo().appointment_ids.penalty_paid = True
            receipt._notify_patient(
                self.env._("Your payment was accepted"),
                self.env._("Your receipt was approved. You can book appointments again."),
            )

    def action_reject(self, reason):
        for receipt in self:
            user = self.env.user
            if receipt.state == "submitted":
                allowed = user.has_group("psychology_base.group_reception")
            elif receipt.state == "reception_approved":
                allowed = user == receipt.sudo().patient_id.therapist_id
            else:
                raise UserError(self.env._("This receipt was already reviewed."))
            if not allowed:
                raise AccessError(self.env._("You cannot review this step."))
            if not reason:
                raise UserError(self.env._("Say why the receipt is rejected."))
            receipt._flow({"state": "rejected", "reject_reason": reason})
            receipt._log("rejected", reason)
            receipt._close_activities()
            receipt._notify_patient(
                self.env._("Your receipt was rejected"),
                self.env._(
                    "Your receipt was rejected: %s. You can upload another one.", reason
                ),
            )

    def _close_activities(self):
        """What was asked of the reviewers is done once a step is taken."""
        self.ensure_one()
        self.sudo().activity_ids._action_done(
            feedback=self.env._("Reviewed in the receipt flow.")
        )

    def _notify_reception(self):
        self.ensure_one()
        receipt = self.sudo()
        group = self.env.ref("psychology_base.group_reception").sudo()
        users = group.all_user_ids.filtered(
            lambda u: receipt.company_id in u.company_ids and not u.share
        )
        for user in users:
            receipt.activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=user.id,
                summary=self.env._("Review a payment receipt"),
                note=self.env._("%s uploaded a payment receipt.", receipt.patient_id.name),
            )

    def _notify_therapist(self):
        self.ensure_one()
        receipt = self.sudo()
        if receipt.patient_id.therapist_id:
            receipt.activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=receipt.patient_id.therapist_id.id,
                summary=self.env._("Review a payment receipt"),
                note=self.env._(
                    "Reception approved the receipt of %s.", receipt.patient_id.name
                ),
            )

    def _notify_patient(self, subject, body):
        """Mail to who acts for the patient: themselves, or the guardians."""
        self.ensure_one()
        patient = self.sudo().patient_id
        partners = patient.guardian_ids if patient.is_minor else patient.partner_id
        for partner in partners.filtered("email"):
            self.env["mail.mail"].sudo().create(
                {
                    "subject": subject,
                    "body_html": f"<p>{html_escape(body)}</p>",
                    "email_to": partner.email,
                    "auto_delete": True,
                }
            ).send()


class PsychologyReceiptLog(models.Model):
    _name = "psychology.receipt.log"
    _description = "Receipt Review Log"
    _order = "id"

    receipt_id = fields.Many2one(
        "psychology.receipt", required=True, ondelete="restrict", index=True
    )
    user_id = fields.Many2one("res.users", required=True, readonly=True)
    action = fields.Selection(
        [
            ("submitted", "Submitted"),
            ("reception_approved", "Approved by reception"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        ],
        required=True,
        readonly=True,
    )
    reason = fields.Char(readonly=True)

    def write(self, vals):
        raise UserError(self.env._("The log cannot be changed."))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._("The log cannot be deleted."))


class PsychologyReceiptReject(models.TransientModel):
    _name = "psychology.receipt.reject"
    _description = "Reject Receipt"

    receipt_id = fields.Many2one(
        "psychology.receipt", required=True, ondelete="cascade"
    )
    reason = fields.Char(required=True)

    def action_apply(self):
        self.ensure_one()
        self.receipt_id.action_reject(self.reason)
