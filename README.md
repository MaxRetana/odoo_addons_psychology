# odoo_addons_psychology

Odoo 19.0 (Community) addons to manage a psychology practice.

## Modules

| Module | Description |
| --- | --- |
| [psychology_base](psychology_base) | Patients, guardians, therapists and roles |
| [psychology_billing](psychology_billing) | Session prices, packages, invoices and balance |
| [psychology_portal](psychology_portal) | Portal to book, sign consents and see receipts |
| [psychology_report](psychology_report) | Occupancy, income and no-show analysis |
| [psychology_appointment](psychology_appointment) | Agenda, rooms, repetitions, cancellations |
| [psychology_reminder](psychology_reminder) | Appointment reminders by email and WhatsApp |
| [psychology_clinical_record](psychology_clinical_record) | Restricted clinical history, signed notes, audit log |
| [psychology_assessment](psychology_assessment) | Licensed scales, scored and restricted |
| [psychology_consent](psychology_consent) | Privacy notice and informed consent with signature |

## Branches

- `main`: stable code. `develop`: integration. Both only change through pull requests.
- Work branches start from `develop`, named after the Jira card:
  `feature/OCP-<number>-<description>` or `fix/OCP-<number>-<description>`.

## Data privacy

This repository is public. Never commit real patient or client data.

## License

LGPL-3
