{
    "name": "Psychology Consent",
    "summary": "Privacy notice and informed consent with signature, also for minors",
    "version": "19.0.1.0.0",
    "category": "Services",
    "website": "https://github.com/MaxRetana/odoo_addons_psychology",
    "author": "MaxRetana",
    "maintainers": ["MaxRetana"],
    "license": "LGPL-3",
    "development_status": "Alpha",
    "depends": ["psychology_base"],
    "data": [
        "security/psychology_security.xml",
        "security/ir.model.access.csv",
        "data/psychology_consent_template_data.xml",
        "report/psychology_consent_report.xml",
        "views/psychology_consent_views.xml",
    ],
}
