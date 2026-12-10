# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Survey Sign OCA Address",
    "summary": "A form's street, city, state and ZIP code boxes become one "
    "address question, and each part prints in its own box",
    "version": "20.0.1.0.0",
    "category": "Marketing/Surveys",
    "license": "AGPL-3",
    "author": "Ledo Enterprises,Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/sign",
    "depends": ["survey_sign_oca", "survey_question_type_address"],
    "data": [
        "data/sign_oca_field_data.xml",
        "views/survey_question_views.xml",
    ],
    "auto_install": True,
    "maintainers": ["dnplkndll"],
}
