from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    reminder_hours = fields.Integer(string="Remind (hours before)", default=24)
    whatsapp_phone_number_id = fields.Char(
        string="WhatsApp phone number ID", groups="base.group_system"
    )
    whatsapp_token = fields.Char(
        string="WhatsApp access token", groups="base.group_system"
    )
    whatsapp_template = fields.Char(
        string="WhatsApp template name", groups="base.group_system"
    )
    whatsapp_template_lang = fields.Char(
        string="WhatsApp template language",
        default="es_MX",
        groups="base.group_system",
    )
