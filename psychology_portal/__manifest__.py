{
    "name": "Psychology Portal",
    "summary": "Patients book appointments, sign consents and find their receipts",
    "version": "19.0.1.0.0",
    "category": "Services",
    "website": "https://github.com/MaxRetana/odoo_addons_psychology",
    "author": "MaxRetana",
    "maintainers": ["MaxRetana"],
    "license": "LGPL-3",
    "development_status": "Alpha",
    "depends": [
        "portal",
        "resource",
        "psychology_appointment",
        "psychology_billing",
        "psychology_consent",
    ],
    "data": [
        "data/res_config_data.xml",
        "views/portal_templates.xml",
        "views/psychology_patient_views.xml",
    ],
}
