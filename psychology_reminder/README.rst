Psychology Reminders
====================

Reminds patients of their upcoming appointments by email and, optionally, by
WhatsApp (Meta WhatsApp Cloud API). Messages carry no patient name and nothing
clinical: only the date, the time and the company name.

Installation
------------

Add the repository to the addons path and install *Psychology Reminders*. It needs
the ``requests`` and ``phonenumbers`` Python libraries, shipped with Odoo's own
requirements.

Usage
-----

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

Known limitations
-----------------

- "Sent" for email means handed to the Odoo mail queue, not delivered.
- WhatsApp delivery and read receipts are not tracked (no webhook).
- The company name is part of the message and may reveal the kind of practice.
- The WhatsApp integration has only been tested with a simulated API.
- The patient cannot confirm or cancel by replying.

Support
-------

Open an issue at https://github.com/MaxRetana/odoo_addons_psychology/issues

Author
------

MaxRetana. License LGPL-3.
