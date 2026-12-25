{
    "name": "Psychology Reminders",
    "summary": "Appointment reminders by email and WhatsApp, without clinical data",
    "version": "19.0.1.0.0",
    "category": "Services",
    "website": "https://github.com/MaxRetana/odoo_addons_psychology",
    "author": "MaxRetana",
    "maintainers": ["MaxRetana"],
    "license": "LGPL-3",
    "development_status": "Alpha",
    "depends": ["psychology_appointment", "mail", "phone_validation"],
    "data": [
        "security/psychology_security.xml",
        "security/ir.model.access.csv",
        "data/reminder_data.xml",
        "views/psychology_reminder_views.xml",
    ],
}
