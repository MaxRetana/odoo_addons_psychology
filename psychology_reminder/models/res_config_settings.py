from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    reminder_hours = fields.Integer(
        related="company_id.reminder_hours", readonly=False
    )
    whatsapp_phone_number_id = fields.Char(
        related="company_id.whatsapp_phone_number_id", readonly=False
    )
    whatsapp_token = fields.Char(
        related="company_id.whatsapp_token", readonly=False
    )
    whatsapp_template = fields.Char(
        related="company_id.whatsapp_template", readonly=False
    )
    whatsapp_template_lang = fields.Char(
        related="company_id.whatsapp_template_lang", readonly=False
    )
