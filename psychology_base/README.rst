Psychology Base
===============

Base of the psychology practice apps: patients linked to contacts, guardians for
minors, assigned therapist and three roles (Reception, Therapist, Administrator).

Installation
------------

Add the repository to the addons path and install *Psychology Base*.

Usage
-----

1. Give each user a role in *Settings > Users*, field *Psychology*.
2. Open *Psychology > Patients* and create a patient.
3. Set the therapist. For patients under 18 add at least one guardian.

Every patient has exactly one therapist, required. Reception and the
Administrator register patients choosing the therapist and are the only ones
who can change it. A therapist can register patients, who are assigned to them,
and sees only their own patients, read only.

Known limitations
-----------------

- The patient's contact data (name, phone, email) is still visible to internal
  users in the Contacts app. Patient records are only visible to psychology roles.
- The legal age is fixed at 18.
- No clinical data: see the planned clinical record module.

Support
-------

Open an issue at https://github.com/MaxRetana/odoo_addons_psychology/issues

Author
------

MaxRetana. License LGPL-3.
