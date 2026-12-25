Psychology Portal
=================

Lets patients use the Odoo portal to book appointments, read and sign their
consents and find their receipts. An adult acts for themselves; the guardians
act for a minor. Portal users get no access rights on the practice models: each
page shows only the records of the people they act for.

Installation
------------

Add the repository to the addons path and install *Psychology Portal*.

Usage
-----

1. Reception opens the patient and presses *Invite to Portal*: the invitation goes
   to the patient, or to the guardians if a minor. Patients never register by
   themselves nor choose their therapist.
2. Set the therapist of the patient, the company working hours and their time
   zone. Holidays are the global time off of those working hours.
3. In **My account** the patient can:
   - **Appointments**: see them and book one hour with their therapist, from 24
     hours to 14 days ahead, with at most 4 upcoming ones. The booking page shows
     the therapist's whole schedule: free hours in green, taken hours in grey.
     Taken hours show only the time, never who or why. Booking tells reception
     and the patient's therapist (inbox and email, according to each user's
     preference), with who, when and with whom, nothing clinical.
     When the practice cancels and lets the patient choose, the email has a link
     to the nearest free times; if none suits, any other free time of the
     therapist can be taken. A proposal is taken once, shows only what is free
     now and, once the cancelled date went by, offers fresh times.
     A patient with a pending payment sees it and cannot book until it is paid;
     there they upload the receipt of the transfer (JPG, PNG or PDF, up to 5 MB)
     and follow its status.
   - **Consents**: read, sign and download them. Only legally reviewed templates
     can be signed.
   - **Invoices**: Odoo's standard page, for whoever is billed.

Known limitations
-----------------

- Patients cannot cancel or reschedule.
- All therapists share the company working hours; personal time off and calendar
  events are not considered. No room is assigned.
- Two bookings sent at the very same instant could take the same time.
- The limits (1 hour, 24 hours, 14 days, 4 appointments) are not configurable.

Support
-------

Open an issue at https://github.com/MaxRetana/odoo_addons_psychology/issues

Author
------

MaxRetana. License LGPL-3.
