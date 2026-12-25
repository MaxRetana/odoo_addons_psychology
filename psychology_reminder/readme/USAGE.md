1. In the patient form, check **Email reminders** or **WhatsApp reminders**, only
   if the patient (or the guardian of a minor) agreed. Both are off by default.
2. A scheduled action runs every hour and reminds the open appointments that
   start within the next 24 hours, once per channel. A rescheduled appointment
   is reminded again.
3. Reception can also use **Send Reminder** on an appointment.
4. **Psychology > Reminders** lists what was sent and what failed.

Administrators set the notice and WhatsApp in **Settings > Psychology**:

- Configure an outgoing mail server in Odoo for the emails.
- For WhatsApp, fill in the phone number ID, the access token and the name and
  language of an approved template whose body has three parameters, in this
  order: date, time, company name.
