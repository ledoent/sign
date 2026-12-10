# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import fields, models

from odoo.addons.survey_sign_oca.models.survey_question import FORM_FIELD_DOMAIN

# The parts of an address a form may print in boxes of their own. Each has a
# Sign OCA field type, ``sign_field_address_<part>``, and a question field
# linking its box, ``sign_address_<part>_item_id``.
PARTS = ("street", "street2", "city", "state", "zip", "country")


def part_field(part):
    return f"sign_address_{part}_item_id"


def _part_item(string, help_text):
    return fields.Many2one(
        "sign.oca.template.item",
        string=string,
        domain=FORM_FIELD_DOMAIN,
        ondelete="set null",
        help=help_text,
    )


class SurveyQuestion(models.Model):
    _inherit = "survey.question"

    sign_address_street_item_id = _part_item(
        "Street Field",
        "Where the street is printed, with the second line too when the form "
        "has no box of its own for it.",
    )
    sign_address_street2_item_id = _part_item(
        "Line 2 Field", "Where the second address line is printed."
    )
    sign_address_city_item_id = _part_item(
        "City Field",
        "Where the city is printed, followed by the country when the address "
        "is abroad and the form has no box for the country.",
    )
    sign_address_state_item_id = _part_item(
        "State Field", "Where the state is printed, by its code."
    )
    sign_address_zip_item_id = _part_item(
        "ZIP Code Field", "Where the ZIP or postal code is printed."
    )
    sign_address_country_item_id = _part_item(
        "Country Field", "Where the country is printed."
    )

    def _sign_address_items(self):
        """The part boxes linked to these address questions."""
        items = self.env["sign.oca.template.item"]
        for question in self.filtered(lambda q: q.question_type == "address"):
            for part in PARTS:
                items |= question[part_field(part)]
        return items
