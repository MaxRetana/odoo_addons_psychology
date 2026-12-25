Psychology Billing
==================

Charging for psychology sessions: price per patient, session packages, grouped
invoices and payer balance with advance payments.

Installation
------------

Add the repository to the addons path and install *Psychology Billing*.

Usage
-----

1. Set the price of *Therapy session*, or a price per patient in the *Billing*
   tab. Set *Bill to* if someone else pays.
2. Sessions marked *Done*, *No-show* or cancelled late become *To invoice*.
   Tick *Do not charge* to skip one; for a no-show or a late cancellation say why.
   A no-show or late cancellation that is not covered by a package and not paid
   is a pending payment: the patient cannot be given new appointments (by
   reception, the therapist, a series or the portal) until it is paid or forgiven.
   Appointments already booked are not touched.
3. In the agenda list, select appointments and use *Actions > Create invoices*.
   Review and post the drafts.
4. A payment of a no-show or late cancellation is proven with a receipt (photo,
   screenshot or PDF of the transfer, up to 5 MB) in *Psychology > Receipts*:
   the patient sends it from the portal, or reception loads it for them.
   Only reception and the patient's therapist can see it, and the file also
   shows in the chatter of the receipt, with its preview. It is reviewed in two
   steps, in order: reception approves, then the patient's therapist approves
   (nobody can approve both). Each step is told by an activity, which is closed when that step is taken. When both
   approve, the payment counts as paid and the patient can book again; if one
   rejects, with a reason, the patient is told and can upload another. The log
   of who did what cannot be changed, and a reviewed receipt cannot be edited or
   deleted.
5. Sell packages in *Psychology > Packages*: the next sessions use them.
6. Advance payments are payments without an invoice; see *Payer balance*.

Month end: filter *To invoice* and *Date* in the agenda until nothing is left.

This module gives the Reception role the *Invoicing* access of Odoo.

Known limitations
-----------------

- No CFDI stamping.
- The products have no taxes: set them as your accountant says.
- A package only covers sessions closed after it is created.
- Packages do not expire.
- The payer balance is the whole balance of that contact, not only of one patient.

Support
-------

Open an issue at https://github.com/MaxRetana/odoo_addons_psychology/issues

Author
------

MaxRetana. License LGPL-3.
