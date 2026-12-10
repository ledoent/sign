# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import fields, models


class SurveyQuestionAnswer(models.Model):
    _inherit = "survey.question.answer"

    sign_template_id = fields.Many2one(related="question_id.survey_id.sign_template_id")
    sign_item_id = fields.Many2one(
        "sign.oca.template.item",
        string="Form Checkbox",
        domain="[('template_id', '=', sign_template_id)]",
        ondelete="set null",
        help="Checkbox of the printed form that is ticked when this choice is "
        "selected.",
    )
