Psychology Reports
==================

Occupancy, income and no-show analysis of the practice, for its administrators.
The analysis of appointments holds no patient data.

Installation
------------

Add the repository to the addons path and install *Psychology Reports*.

Usage
-----

In **Psychology > Reports** (Administrators only):

- **Occupancy**: booked hours and appointments by therapist, room and period.
  Cancelled appointments add no hours.
- **Income**: posted invoices and credit notes of therapy sessions and packages.
  It is Odoo's invoice analysis, without taxes.
- **No-shows**: attended, no-shows, cancellations and late cancellations. The
  rate is no-shows over the appointments where the patient was expected.

Known limitations
-----------------

- Occupancy is shown in hours, not as a percentage: there is no schedule of
  available hours.
- Income is what was invoiced, not what was collected.
- A package counts as income when invoiced, not as its sessions are used.

Support
-------

Open an issue at https://github.com/MaxRetana/odoo_addons_psychology/issues

Author
------

MaxRetana. License LGPL-3.
