{
    "name": "Psychology Appointments",
    "summary": "Agenda with rooms, repetitions, cancellations and no-shows",
    "version": "19.0.1.0.0",
    "category": "Services",
    "website": "https://github.com/MaxRetana/odoo_addons_psychology",
    "author": "MaxRetana",
    "maintainers": ["MaxRetana"],
    "license": "LGPL-3",
    "development_status": "Alpha",
    "depends": ["psychology_base", "calendar"],
    "data": [
        "security/psychology_security.xml",
        "security/ir.model.access.csv",
        "wizards/psychology_appointment_wizard_views.xml",
        "views/psychology_appointment_views.xml",
        "views/res_config_settings_views.xml",
    ],
}
