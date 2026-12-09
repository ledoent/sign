# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Sign OCA Base",
    "summary": "E-signature evidence: consent, audit trail and a tamper-evident "
    "hash chain, shared by signing modules",
    "version": "20.0.1.0.0",
    "category": "Productivity",
    "license": "AGPL-3",
    "author": "Ledo Enterprises,Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/sign",
    "depends": ["web"],
    "data": [
        "security/ir.access.csv",
        "reports/sign_oca_evidence_certificate.xml",
        "views/sign_oca_evidence_views.xml",
        "views/res_company_views.xml",
    ],
    "maintainers": ["dnplkndll"],
}
