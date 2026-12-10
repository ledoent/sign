# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import fields, models

FORM_FIELD_DOMAIN = "[('template_id', '=', sign_template_id)]"


class SurveyQuestion(models.Model):
    _inherit = "survey.question"

    sign_template_id = fields.Many2one(related="survey_id.sign_template_id")
    sign_item_id = fields.Many2one(
        "sign.oca.template.item",
        string="Form Field",
        domain=FORM_FIELD_DOMAIN,
        ondelete="set null",
        help="Where this answer is printed on the survey's printed form.",
    )
    sign_name_item_id = fields.Many2one(
        "sign.oca.template.item",
        string="Signer Name Field",
        domain=FORM_FIELD_DOMAIN,
        ondelete="set null",
        help="Where the name the signer typed is printed.",
    )
    sign_date_item_id = fields.Many2one(
        "sign.oca.template.item",
        string="Signing Date Field",
        domain=FORM_FIELD_DOMAIN,
        ondelete="set null",
        help="Where the date of signing is printed.",
    )
