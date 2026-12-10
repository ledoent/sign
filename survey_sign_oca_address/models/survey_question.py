# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import fields, models

from odoo.addons.survey_sign_oca.models.survey_question import FORM_FIELD_DOMAIN

# The parts of an address a form may print in boxes of their own, and the
# question field linking each to its box.
PART_FIELDS = {
    "street": "sign_address_street_item_id",
    "street2": "sign_address_street2_item_id",
    "city": "sign_address_city_item_id",
    "state_id": "sign_address_state_item_id",
    "zip": "sign_address_zip_item_id",
    "country_id": "sign_address_country_item_id",
}


def _part_field(string, help_text):
    return fields.Many2one(
        "sign.oca.template.item",
        string=string,
        domain=FORM_FIELD_DOMAIN,
        ondelete="set null",
        help=help_text,
    )


class SurveyQuestion(models.Model):
    _inherit = "survey.question"

    sign_address_street_item_id = _part_field(
        "Street Field",
        "Where the street is printed, with the second line too when the form "
        "has no box of its own for it.",
    )
    sign_address_street2_item_id = _part_field(
        "Line 2 Field", "Where the second address line is printed."
    )
    sign_address_city_item_id = _part_field("City Field", "Where the city is printed.")
    sign_address_state_item_id = _part_field(
        "State Field", "Where the state is printed, by its code."
    )
    sign_address_zip_item_id = _part_field(
        "ZIP Code Field", "Where the ZIP or postal code is printed."
    )
    sign_address_country_item_id = _part_field(
        "Country Field", "Where the country is printed."
    )
