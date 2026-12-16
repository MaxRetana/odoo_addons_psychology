from odoo import fields, models


class PsychologyRoom(models.Model):
    _name = "psychology.room"
    _description = "Consulting Room"
    _order = "name"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )
