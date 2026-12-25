import logging
from datetime import timedelta

import requests

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date, format_time

_logger = logging.getLogger(__name__)

OPEN_STATES = ("scheduled", "confirmed")
WHATSAPP_URL = "https://graph.facebook.com/v23.0/%s/messages"
TIMEOUT = 15


class PsychologyAppointment(models.Model):
    _inherit = "psychology.appointment"

    reminder_ids = fields.One2many(
        "psychology.reminder",
        "appointment_id",
        readonly=True,
        groups="psychology_base.group_reception",
    )

    def _reminder_lang(self):
        self.ensure_one()
        return self.patient_id._get_reminder_partner().lang or self.env.lang

    def _reminder_when(self, lang=None):
        """Date and time of the appointment in the therapist's time zone."""
        self.ensure_one()
        appointment = self.sudo()
        tz = appointment.therapist_id.tz or appointment.company_id.partner_id.tz
        start = fields.Datetime.context_timestamp(
            appointment.with_context(tz=tz or "UTC"), appointment.start
        )
        return (
            format_date(self.env, start.date(), lang_code=lang),
            format_time(self.env, start.time(), time_format="short", lang_code=lang),
        )

    def _reminder_channels(self):
        """Channels the patient agreed to and the company has set up."""
        self.ensure_one()
        patient = self.sudo().patient_id
        company = self.sudo().company_id
        channels = []
        if patient.reminder_email:
            channels.append("email")
        if (
            patient.reminder_whatsapp
            and company.whatsapp_phone_number_id
            and company.whatsapp_token
            and company.whatsapp_template
        ):
            channels.append("whatsapp")
        return channels

    def _send_reminder_email(self, partner):
        """Return an error message, or False when the email was queued."""
        if not partner.email:
            return self.env._("The contact has no email address.")
        template = self.env.ref("psychology_reminder.mail_template_reminder")
        template.sudo().send_mail(self.id, email_values={"email_to": partner.email})
        return False

    def _send_reminder_whatsapp(self, partner):
        """Return an error message, or False when WhatsApp accepted it.

        Only the date, the time and the company name leave Odoo.
        """
        number = partner._phone_format(fname="phone", force_format="E164")
        if not number:
            return self.env._("The contact has no valid phone number.")
        company = self.sudo().company_id
        date, time = self._reminder_when(company.whatsapp_template_lang)
        payload = {
            "messaging_product": "whatsapp",
            "to": number.lstrip("+"),
            "type": "template",
            "template": {
                "name": company.whatsapp_template,
                "language": {"code": company.whatsapp_template_lang},
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": value}
                            for value in (date, time, company.name)
                        ],
                    }
                ],
            },
        }
        try:
            response = requests.post(
                WHATSAPP_URL % company.whatsapp_phone_number_id,
                headers={"Authorization": f"Bearer {company.whatsapp_token}"},
                json=payload,
                timeout=TIMEOUT,
            )
        except requests.RequestException as error:
            _logger.warning("WhatsApp reminder failed: %s", type(error).__name__)
            return self.env._("WhatsApp could not be reached.")
        if not response.ok:
            # The response body may repeat the phone number: keep only the code.
            return self.env._(
                "WhatsApp rejected the message (HTTP %s).", response.status_code
            )
        return False

    def _send_reminder(self, channel):
        self.ensure_one()
        appointment = self.sudo()
        partner = appointment.patient_id._get_reminder_partner()
        send = getattr(appointment, f"_send_reminder_{channel}")
        error = send(partner)
        vals = {
            "state": "failed" if error else "sent",
            "error": error,
            "date": fields.Datetime.now(),
        }
        log = appointment.reminder_ids.filtered(
            lambda r: r.channel == channel
            and r.appointment_start == appointment.start
        )[:1]
        if log:
            log.write(vals)
        else:
            self.env["psychology.reminder"].sudo().create(
                dict(
                    vals,
                    appointment_id=appointment.id,
                    appointment_start=appointment.start,
                    channel=channel,
                )
            )
        return not error

    def _pending_reminder_channels(self):
        self.ensure_one()
        appointment = self.sudo()
        sent = appointment.reminder_ids.filtered(
            lambda r: r.state == "sent" and r.appointment_start == appointment.start
        ).mapped("channel")
        return [c for c in self._reminder_channels() if c not in sent]

    def action_send_reminder(self):
        """Send now, also if a reminder was already sent."""
        self.ensure_one()
        self.check_access("write")
        if not self.env.user.has_group("psychology_base.group_reception"):
            raise AccessError(self.env._("Only reception sends reminders."))
        if self.state not in OPEN_STATES or self.start <= fields.Datetime.now():
            raise UserError(
                self.env._("Only upcoming open appointments are reminded.")
            )
        channels = self._reminder_channels()
        if not channels:
            raise UserError(
                self.env._(
                    "The patient did not agree to reminders, or the channel is "
                    "not set up."
                )
            )
        sent = [self._send_reminder(channel) for channel in channels]
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success" if all(sent) else "warning",
                "message": self.env._("Reminder sent.")
                if all(sent)
                else self.env._("Some reminders failed. See the reminder log."),
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    @api.model
    def _cron_send_reminders(self):
        now = fields.Datetime.now()
        for company in self.env["res.company"].sudo().search([]):
            if company.reminder_hours <= 0:
                continue
            appointments = self.sudo().search(
                [
                    ("company_id", "=", company.id),
                    ("state", "in", OPEN_STATES),
                    ("start", ">", now),
                    ("start", "<=", now + timedelta(hours=company.reminder_hours)),
                ],
                order="start",
            )
            for appointment in appointments:
                for channel in appointment._pending_reminder_channels():
                    appointment.with_company(company)._send_reminder(channel)
                    # A sent message cannot be taken back: keep its log.
                    self.env["ir.cron"]._commit_progress(1)
