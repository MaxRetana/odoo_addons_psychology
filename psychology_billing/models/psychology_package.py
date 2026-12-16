from odoo import api, fields, models
from odoo.exceptions import UserError


class PsychologyPackage(models.Model):
    _name = "psychology.package"
    _description = "Session Package"
    _order = "id desc"

    patient_id = fields.Many2one(
        "psychology.patient", required=True, ondelete="restrict", index=True
    )
    company_id = fields.Many2one(related="patient_id.company_id", store=True)
    currency_id = fields.Many2one(related="company_id.currency_id")
    sessions = fields.Integer(required=True, default=4)
    amount = fields.Monetary(string="Package price", required=True)
    appointment_ids = fields.One2many(
        "psychology.appointment", "package_id", readonly=True
    )
    used_sessions = fields.Integer(compute="_compute_sessions", store=True)
    remaining_sessions = fields.Integer(compute="_compute_sessions", store=True)
    invoice_id = fields.Many2one(
        "account.move", readonly=True, copy=False, index="btree_not_null"
    )
    payment_state = fields.Selection(related="invoice_id.payment_state")

    _positive = models.Constraint(
        "CHECK(sessions > 0 AND amount >= 0)",
        "A package needs sessions and a price that is not negative.",
    )

    @api.depends("sessions", "appointment_ids")
    def _compute_sessions(self):
        for package in self:
            package.used_sessions = len(package.appointment_ids)
            package.remaining_sessions = package.sessions - package.used_sessions

    @api.depends("patient_id", "sessions")
    def _compute_display_name(self):
        for package in self:
            package.display_name = (
                f"{package.patient_id.sudo().name} ({package.sessions})"
            )

    def write(self, vals):
        if {"patient_id", "sessions", "amount"} & set(vals) and any(
            p.invoice_id and p.invoice_id.state != "cancel" for p in self
        ):
            raise UserError(self.env._("An invoiced package cannot be changed."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_unused(self):
        if any(p.invoice_id or p.appointment_ids for p in self):
            raise UserError(self.env._("This package is already in use."))

    def action_create_invoice(self):
        product = self.env.ref("psychology_billing.product_package")
        for package in self:
            if package.invoice_id and package.invoice_id.state != "cancel":
                raise UserError(self.env._("This package is already invoiced."))
            partner = package.patient_id._get_billing_partner()
            package.invoice_id = (
                self.env["account.move"]
                .with_company(package.company_id)
                .create(
                    {
                        "move_type": "out_invoice",
                        "partner_id": partner.id,
                        "invoice_line_ids": [
                            fields.Command.create(
                                {
                                    "product_id": product.id,
                                    "name": self.env._(
                                        "Package of %s sessions", package.sessions
                                    ),
                                    "quantity": 1,
                                    "price_unit": package.amount,
                                }
                            )
                        ],
                    }
                )
            )
