from odoo import fields, models


class PsychologyReminder(models.Model):
    _name = "psychology.reminder"
    _description = "Appointment Reminder"
    _order = "id desc"

    appointment_id = fields.Many2one(
        "psychology.appointment", required=True, ondelete="cascade", index=True
    )
    company_id = fields.Many2one(related="appointment_id.company_id", store=True)
    # A rescheduled appointment gets a new reminder.
    appointment_start = fields.Datetime(string="Appointment date", required=True)
    channel = fields.Selection(
        [("email", "Email"), ("whatsapp", "WhatsApp")], required=True
    )
    state = fields.Selection(
        [("sent", "Sent"), ("failed", "Failed")], required=True
    )
    error = fields.Char()
    date = fields.Datetime(string="Last attempt", required=True)
