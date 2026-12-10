# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models

from odoo.addons.survey_sign_oca.models.survey_survey import SECTION_SEPARATOR, _split

from .survey_question import PART_FIELDS

MODULE = "survey_sign_oca_address"
ONE_LINE_FIELD = f"{MODULE}.sign_field_address"
PART_SIGN_FIELDS = {
    "street": f"{MODULE}.sign_field_address_street",
    "street2": f"{MODULE}.sign_field_address_street2",
    "city": f"{MODULE}.sign_field_address_city",
    "state_id": f"{MODULE}.sign_field_address_state",
    "zip": f"{MODULE}.sign_field_address_zip",
    "country_id": f"{MODULE}.sign_field_address_country",
}


def _reading_order(item):
    return (item.page, round(item.position_y), item.position_x)


class SurveySurvey(models.Model):
    _inherit = "survey.survey"

    def _sign_template_linked_items(self):
        items = super()._sign_template_linked_items()
        for field in PART_FIELDS.values():
            items |= self.question_ids[field]
        return items

    def _sign_template_add_item(self, item, label, section, groups):
        """An address box becomes an address question.

        A whole-address box is a question of its own. A street box starts one,
        and a city, state, ZIP code, second line or country box joins the
        nearest street above it in the same section, as the form lays them
        out. A part with no street to join is asked as a text of its own.
        """
        if item.field_id == self.env.ref(ONE_LINE_FIELD):
            return self._sign_address_question(item, label, sign_item_id=item.id)
        part = next(
            (
                part
                for part, xmlid in PART_SIGN_FIELDS.items()
                if item.field_id == self.env.ref(xmlid)
            ),
            None,
        )
        if part == "street":
            return self._sign_address_question(
                item, label, **{PART_FIELDS["street"]: item.id}
            )
        if part:
            question = self._sign_address_street_above(item, section)
            if question and not question[PART_FIELDS[part]]:
                question[PART_FIELDS[part]] = item
                if item.required:
                    question.constr_mandatory = True
                return None
        return super()._sign_template_add_item(item, label, section, groups)

    def _sign_address_question(self, item, label, **links):
        return self.env["survey.question"].create(
            {
                "survey_id": self.id,
                "title": label,
                "question_type": "address",
                "constr_mandatory": item.required,
                **links,
            }
        )

    def _sign_address_street_above(self, item, section):
        """The address question whose street box is nearest above ``item``,
        in its section, or an empty recordset."""
        field = PART_FIELDS["street"]
        above = self.question_ids.filtered(
            lambda q: (
                q[field]
                and _reading_order(q[field]) < _reading_order(item)
                and _split(self._sign_template_label(q[field]), SECTION_SEPARATOR)[0]
                == section
            )
        )
        return above.sorted(lambda q: _reading_order(q[field]))[-1:]
