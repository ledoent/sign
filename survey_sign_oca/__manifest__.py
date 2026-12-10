# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Survey Sign OCA",
    "summary": "Fill in a PDF form from a survey: the signed copy is the form "
    "itself, with every answer and signature in place",
    "version": "20.0.1.0.0",
    "category": "Marketing/Surveys",
    "license": "AGPL-3",
    "author": "Ledo Enterprises,Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/sign",
    "depends": ["sign_oca", "survey_signature"],
    "data": [
        "data/sign_oca_field_data.xml",
        "views/survey_question_views.xml",
        "views/survey_survey_views.xml",
    ],
    "maintainers": ["dnplkndll"],
}
