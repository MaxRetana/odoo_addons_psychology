Psychology Clinical Record
==========================

Restricted clinical record: history, treatment plan, session notes that can be
signed, documents and an audit log of reads and changes.

Installation
------------

Add the repository to the addons path and install *Psychology Clinical Record*.

Usage
-----

1. The assigned therapist creates the record in *Psychology > Clinical Records*.
2. Write session notes and *Sign* them. A signed note cannot be changed: use
   *Add Correction*.
3. Attach documents in the *Documents* tab.
4. An Administrator reviews *Psychology > Access Log*.

Only the therapist assigned to the patient reads the clinical content.
Reception has no access, and neither do administrators unless the patient is
assigned to them.

Known limitations
-----------------

- Not certified against NOM-004 or NOM-024: get legal advice before real use.
- Signing is a locked state with date and author, not an electronic signature.
- History and treatment plan can be edited; the log keeps which fields changed,
  not their previous values.
- Database and server administrators can still access the data.
- No encryption at rest and no retention policy.
- A therapist covering someone else's patient cannot write notes.

Support
-------

Open an issue at https://github.com/MaxRetana/odoo_addons_psychology/issues

Author
------

MaxRetana. License LGPL-3.
