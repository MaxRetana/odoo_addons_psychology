from odoo import api, fields, models


class PsychologyPatient(models.Model):
    _inherit = "psychology.patient"

    currency_id = fields.Many2one(related="company_id.currency_id")
    session_price = fields.Monetary(
        groups="psychology_base.group_reception",
        help="Leave empty to use the price of the session product.",
    )
    payer_id = fields.Many2one(
        "res.partner",
        string="Bill to",
        groups="psychology_base.group_reception",
        help="Leave empty to bill the patient, or the first guardian of a minor.",
    )
    payer_balance = fields.Monetary(
        compute="_compute_payer_balance",
        groups="psychology_base.group_reception",
        help="Positive: owed by the payer. Negative: advance payments.",
    )
    package_ids = fields.One2many(
        "psychology.package",
        "patient_id",
        groups="psychology_base.group_reception",
    )

    penalty_pending_count = fields.Integer(
        compute="_compute_penalty_pending_count",
        groups="psychology_base.group_reception",
    )

    def _get_pending_penalties(self):
        """No-shows and late cancellations still owed, oldest first."""
        return (
            self.env["psychology.appointment"]
            .sudo()
            .search(
                [("patient_id", "in", self.ids), ("penalty_pending", "=", True)],
                order="start",
            )
        )

    def _compute_penalty_pending_count(self):
        counts = self._get_pending_penalties().grouped("patient_id")
        for patient in self:
            patient.penalty_pending_count = len(counts.get(patient, []))

    def _get_billing_partner(self):
        self.ensure_one()
        patient = self.sudo()
        if patient.payer_id:
            return patient.payer_id
        if patient.is_minor:
            return patient.guardian_ids[:1]
        return patient.partner_id

    def _get_session_price(self):
        self.ensure_one()
        product = self.env.ref("psychology_billing.product_session").sudo()
        return (
            self.sudo().session_price
            or product.with_company(self.company_id).lst_price
        )

    @api.depends("payer_id", "partner_id", "guardian_ids", "birthdate")
    def _compute_payer_balance(self):
        for patient in self:
            partner = patient._get_billing_partner().sudo()
            partner = partner.with_company(patient.company_id)
            patient.payer_balance = partner.credit - partner.debit
