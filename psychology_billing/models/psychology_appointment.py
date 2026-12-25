from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.psychology_appointment.models.psychology_appointment import (
    OPEN_STATES,
)

RECEPTION = "psychology_base.group_reception"
# Changes that can move a session in or out of a package.
PACKAGE_TRIGGERS = {"state", "waived"}


class PsychologyAppointment(models.Model):
    _inherit = "psychology.appointment"

    currency_id = fields.Many2one(related="company_id.currency_id")
    price = fields.Monetary(
        compute="_compute_price",
        store=True,
        readonly=False,
        precompute=True,
        groups=RECEPTION,
    )
    waived = fields.Boolean(string="Do not charge", copy=False, groups=RECEPTION)
    waive_reason = fields.Char(copy=False, groups=RECEPTION)
    penalty_paid = fields.Boolean(
        copy=False,
        readonly=True,
        groups=RECEPTION,
        help="The payment of a no-show or late cancellation was authorized.",
    )
    penalty_pending = fields.Boolean(
        compute="_compute_penalty_pending",
        store=True,
        groups=RECEPTION,
        help="A no-show or late cancellation that is still owed. The patient "
        "cannot be given new appointments until it is paid or forgiven.",
    )
    package_id = fields.Many2one(
        "psychology.package",
        readonly=True,
        copy=False,
        index="btree_not_null",
        groups=RECEPTION,
    )
    invoice_id = fields.Many2one(
        "account.move",
        readonly=True,
        copy=False,
        index="btree_not_null",
        groups=RECEPTION,
    )
    billing_state = fields.Selection(
        [
            ("none", "Nothing to charge"),
            ("to_invoice", "To invoice"),
            ("package", "In a package"),
            ("invoiced", "Invoiced"),
            ("paid", "Paid"),
        ],
        compute="_compute_billing_state",
        store=True,
        groups=RECEPTION,
    )

    @api.depends("patient_id")
    def _compute_price(self):
        for appointment in self:
            patient = appointment.patient_id
            appointment.price = patient._get_session_price() if patient else 0

    def _is_penalty(self):
        """Owed because of the patient: no-show or late cancellation."""
        self.ensure_one()
        appointment = self.sudo()
        return appointment.state == "no_show" or (
            appointment.state == "cancelled" and appointment.late_cancel
        )

    @api.depends("state", "late_cancel", "penalty_paid", "billing_state")
    def _compute_penalty_pending(self):
        for appointment in self:
            appointment.penalty_pending = (
                appointment._is_penalty()
                and not appointment.sudo().penalty_paid
                and appointment.sudo().billing_state in ("to_invoice", "invoiced")
            )

    @api.constrains("waived", "waive_reason", "state", "late_cancel")
    def _check_waive_reason(self):
        for appointment in self.sudo():
            if (
                appointment.waived
                and appointment._is_penalty()
                and not appointment.waive_reason
            ):
                raise ValidationError(
                    self.env._("Say why a no-show or late cancellation is forgiven.")
                )

    @api.model
    def _check_not_blocked(self, patients):
        """A patient who owes a no-show or late cancellation gets no new one."""
        for patient in patients.sudo():
            owed = self.sudo().search(
                [("patient_id", "=", patient.id), ("penalty_pending", "=", True)],
                order="start",
                limit=1,
            )
            if owed:
                day = fields.Datetime.context_timestamp(patient, owed.start)
                raise ValidationError(
                    self.env._(
                        "There is a pending payment for the appointment of %s. "
                        "No new appointment can be made until it is paid.",
                        day.strftime("%Y-%m-%d"),
                    )
                )

    @api.model_create_multi
    def create(self, vals_list):
        opening = [
            vals["patient_id"]
            for vals in vals_list
            if vals.get("patient_id") and vals.get("state", "scheduled") in OPEN_STATES
        ]
        self._check_not_blocked(self.env["psychology.patient"].browse(opening))
        return super().create(vals_list)

    def _is_chargeable(self):
        """Held sessions, no-shows and late cancellations are charged."""
        self.ensure_one()
        appointment = self.sudo()
        return not appointment.waived and (
            appointment.state in ("done", "no_show")
            or (appointment.state == "cancelled" and appointment.late_cancel)
        )

    @api.depends(
        "state",
        "late_cancel",
        "waived",
        "package_id",
        "invoice_id.state",
        "invoice_id.payment_state",
    )
    def _compute_billing_state(self):
        for appointment in self:
            invoice = appointment.invoice_id
            if invoice and invoice.state != "cancel":
                paid = invoice.payment_state in ("paid", "in_payment")
                appointment.billing_state = "paid" if paid else "invoiced"
            elif appointment.package_id:
                appointment.billing_state = "package"
            elif appointment._is_chargeable():
                appointment.billing_state = "to_invoice"
            else:
                appointment.billing_state = "none"

    def write(self, vals):
        if vals.get("patient_id"):
            moved = self.filtered(
                lambda a: a.state in OPEN_STATES and a.patient_id.id != vals["patient_id"]
            )
            if moved:
                self._check_not_blocked(
                    self.env["psychology.patient"].browse(vals["patient_id"])
                )
        result = super().write(vals)
        if PACKAGE_TRIGGERS & set(vals):
            self._apply_packages()
        return result

    def _apply_packages(self):
        # sudo(): a therapist closing a session has no access to billing data.
        for appointment in self.sudo().sorted("start"):
            billed = (
                appointment.invoice_id and appointment.invoice_id.state != "cancel"
            )
            if not appointment._is_chargeable():
                appointment.package_id = False
            elif not appointment.package_id and not billed:
                appointment.package_id = appointment.env["psychology.package"].search(
                    [
                        ("patient_id", "=", appointment.patient_id.id),
                        ("remaining_sessions", ">", 0),
                    ],
                    order="id",
                    limit=1,
                )

    @api.ondelete(at_uninstall=False)
    def _unlink_not_billed(self):
        if any(a.invoice_id or a.package_id for a in self.sudo()):
            raise UserError(self.env._("A billed appointment cannot be deleted."))

    def action_create_invoices(self):
        """One draft invoice per payer and company."""
        pending = self.filtered(lambda a: a.billing_state == "to_invoice")
        if not pending:
            raise UserError(self.env._("There is nothing to invoice."))
        product = self.env.ref("psychology_billing.product_session")
        groups = pending.sorted("start").grouped(
            lambda a: (a.patient_id._get_billing_partner(), a.company_id)
        )
        moves = self.env["account.move"]
        for (partner, company), appointments in groups.items():
            lines = []
            for appointment in appointments:
                day = fields.Datetime.context_timestamp(appointment, appointment.start)
                lines.append(
                    fields.Command.create(
                        {
                            "product_id": product.id,
                            "name": self.env._(
                                "Session of %s", day.strftime("%Y-%m-%d")
                            ),
                            "quantity": 1,
                            "price_unit": appointment.price,
                        }
                    )
                )
            move = moves.with_company(company).create(
                {
                    "move_type": "out_invoice",
                    "partner_id": partner.id,
                    "invoice_line_ids": lines,
                }
            )
            appointments.invoice_id = move
            moves |= move
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Invoices"),
            "res_model": "account.move",
            "view_mode": "list,form",
            "domain": [("id", "in", moves.ids)],
        }
