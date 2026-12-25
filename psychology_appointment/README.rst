Psychology Appointments
=======================

Agenda of the psychology practice: appointments with therapist and consulting
room, weekly repetitions, cancellations and no-shows, without double booking.

Installation
------------

Add the repository to the addons path and install *Psychology Appointments*.

Usage
-----

1. An Administrator creates the rooms in *Psychology > Consulting Rooms*.
2. Book in *Psychology > Agenda*. The therapist defaults to the patient's one.
3. Use *Repeat* to book the following weeks.
4. Close each appointment with *Done*, *No-show* or *Cancel Appointment*.
   A cancellation with less notice than the company's tolerance (*Settings >
   Psychology > Cancellations*, in hours, 24 by default) is flagged as late, but
   only if the patient cancelled: when cancelling, say who cancels. A
   cancellation by the practice is never late.
   When the practice cancels, the wizard asks how to offer another day: either
   *already agreed* with the patient (day and time, which must be free: the new
   appointment is made), or *send the patient the nearest free times* (the next 5
   free hours of the therapist and room, shown in the wizard). In both cases the
   patient, or the guardians of a minor, get an email. Proposals are listed in
   *Psychology > Reschedule Proposals*.

Reception manages every appointment. A therapist sees their own agenda and can
only change the status.

Known limitations
-----------------

- Calendar events only say "Appointment": patient data stays in this module.
- Changes to the event must be made from the appointment.
- Repetitions are created up front (up to 52), there is no open-ended series.
- Changing a whole series to another time is not supported: cancel and book again.

Support
-------

Open an issue at https://github.com/MaxRetana/odoo_addons_psychology/issues

Author
------

MaxRetana. License LGPL-3.
