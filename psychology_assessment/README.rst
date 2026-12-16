Psychology Assessments
======================

Apply and score assessment scales. Results are clinical content: only the
therapist assigned to the patient reads them, and every access is logged.

No instrument is included: most have copyright. The practice loads only the
scales it is allowed to use.

Installation
------------

Add the repository to the addons path and install *Psychology Assessments*.

Usage
-----

1. An Administrator creates the scale in **Psychology > Scales**: items, answer
   options with their value and, optionally, score ranges. Write the license or
   permission and check **Use is allowed**.
2. The assigned therapist creates an assessment in **Psychology > Assessments**,
   answers every item and clicks **Finish**.
3. The score is the sum of the answers. A reverse item counts as
   *highest + lowest - value*.

A finished assessment cannot be changed or deleted. A scale in use cannot be
changed: duplicate it and archive the old one.

Known limitations
-----------------

- Only a total sum: no subscales, weights, norms or percentiles.
- The therapist fills in the answers: the patient cannot answer online.
- It does not use the Surveys app, whose answers are open to every survey user.
- No result charts over time and no PDF report.

Support
-------

Open an issue at https://github.com/MaxRetana/odoo_addons_psychology/issues

Author
------

MaxRetana. License LGPL-3.
