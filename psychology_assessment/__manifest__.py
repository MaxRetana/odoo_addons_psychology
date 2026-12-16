{
    "name": "Psychology Assessments",
    "summary": "Apply and score licensed scales, restricted to the assigned therapist",
    "version": "19.0.1.0.0",
    "category": "Services",
    "website": "https://github.com/MaxRetana/odoo_addons_psychology",
    "author": "MaxRetana",
    "maintainers": ["MaxRetana"],
    "license": "LGPL-3",
    "development_status": "Alpha",
    "depends": ["psychology_clinical_record"],
    "data": [
        "security/psychology_security.xml",
        "security/ir.model.access.csv",
        "views/psychology_assessment_views.xml",
    ],
}
