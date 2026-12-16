{
    "name": "Psychology Base",
    "summary": "Patients, guardians, therapists and roles for a psychology practice",
    "version": "19.0.1.0.0",
    "category": "Services",
    "website": "https://github.com/MaxRetana/odoo_addons_psychology",
    "author": "MaxRetana",
    "maintainers": ["MaxRetana"],
    "license": "LGPL-3",
    "development_status": "Alpha",
    "depends": ["contacts"],
    "data": [
        "security/psychology_security.xml",
        "security/ir.model.access.csv",
        "views/psychology_patient_views.xml",
    ],
    "application": True,
}
