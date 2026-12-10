# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models

from .survey_question import part_field


class SurveyUserInput(models.Model):
    _inherit = "survey.user_input"

    def _sign_oca_form_values(self):
        values = super()._sign_oca_form_values()
        lines = self.user_input_line_ids.filtered(
            lambda line: line.answer_type == "address" and not line.skipped
        )
        for question in self.survey_id.question_ids.filtered(
            lambda q: q.question_type == "address"
        ):
            line = lines.filtered(lambda line, q=question: line.question_id == q)[:1]
            for part, text in self._sign_address_parts(question, line).items():
                item = question[part_field(part)]
                if item:
                    values[item] = text
        return values

    def _sign_address_parts(self, question, line):
        """What each part box of ``question`` prints for the answer ``line``,
        empty when there is none."""
        street = line.value_address_street or ""
        street2 = line.value_address_street2 or ""
        if not question.sign_address_street2_item_id:
            street = ", ".join(filter(None, (street, street2)))
        city = line.value_address_city or ""
        country = line.value_address_country_id
        if (
            country
            and not question.sign_address_country_item_id
            and country != question._address_fixed_country()
        ):
            # No box for the country: name it after the city, as by hand.
            city = ", ".join(filter(None, (city, country.name)))
        state = line.value_address_state_id
        return {
            "street": street,
            "street2": street2,
            "city": city,
            "state": self._sign_oca_record_text(state) if state else "",
            "zip": line.value_address_zip or "",
            "country": country.name or "",
        }

    def _sign_oca_text(self, line):
        if line.answer_type == "address":
            return self._sign_address_one_line(line)
        return super()._sign_oca_text(line)

    def _sign_address_one_line(self, line):
        """The address on one line, without the country the survey is set in:
        a form filled in at home does not name its own country."""
        own = line.value_address_country_id == line.question_id._address_fixed_country()
        return ", ".join(line._address_lines(without_country=own))
