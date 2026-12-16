{
    "name": "Psychology Billing",
    "summary": "Session prices, packages, invoices and payer balance",
    "version": "19.0.1.0.0",
    "category": "Services",
    "website": "https://github.com/MaxRetana/odoo_addons_psychology",
    "author": "MaxRetana",
    "maintainers": ["MaxRetana"],
    "license": "LGPL-3",
    "development_status": "Alpha",
    "depends": ["psychology_appointment", "account"],
    "data": [
        "security/psychology_security.xml",
        "security/ir.model.access.csv",
        "data/product_data.xml",
        "views/psychology_billing_views.xml",
    ],
}
