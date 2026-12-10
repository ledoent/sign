# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models

from odoo.addons.survey_sign_oca.models.survey_survey import SECTION_SEPARATOR, _split

from .survey_question import PARTS, part_field

MODULE = "survey_sign_oca_address"


def _overlap(item, other):
    """Whether two boxes share some width: they are in the same column."""
    return max(item.position_x, other.position_x) < min(
        item.position_x + item.width, other.position_x + other.width
    )


class SurveySurvey(models.Model):
    _inherit = "survey.survey"

    def _sign_template_linked_items(self):
        return (
            super()._sign_template_linked_items()
            | self.question_ids._sign_address_items()
        )

    def _sign_template_create_questions(self):
        res = super()._sign_template_create_questions()
        self._sign_address_join_parts()
        return res

    def _sign_template_add_item(self, item, label, section, groups):
        """An address box becomes an address question.

        A whole-address box is a question of its own, and a street box starts
        one. The other part boxes join the address their street box started
        (see ``_sign_address_street_for``). A part whose street has no question
        yet, or already has a box for that part, is asked as a text of its own
        for now: ``_sign_address_join_parts`` merges it once its street exists.
        """
        if item.field_id == self.env.ref(
            f"{MODULE}.sign_field_address", raise_if_not_found=False
        ):
            return self._sign_address_question(item, label, sign_item_id=item.id)
        part = self._sign_address_field_parts().get(item.field_id)
        if part == "street":
            return self._sign_address_question(
                item, label, **{part_field("street"): item.id}
            )
        if part and self._sign_address_join(item, part):
            return None
        return super()._sign_template_add_item(item, label, section, groups)

    def _sign_address_field_parts(self):
        """``{sign.oca.field: part}`` for the address part field types."""
        field_parts = {}
        for part in PARTS:
            field = self.env.ref(
                f"{MODULE}.sign_field_address_{part}", raise_if_not_found=False
            )
            if field:
                field_parts[field] = part
        return field_parts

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

    def _sign_address_section(self, item):
        return _split(self._sign_template_label(item), SECTION_SEPARATOR)[0]

    def _sign_address_street_for(self, item):
        """The street box a part box belongs to, or an empty recordset.

        The nearest street box above the part, or on its row, on the same page
        and in the same section; one in the same column first, so that two
        addresses side by side each keep their own parts.
        """
        street_field = self.env.ref(
            f"{MODULE}.sign_field_address_street", raise_if_not_found=False
        )
        section = self._sign_address_section(item)
        streets = item.template_id.item_ids.filtered(
            lambda street: (
                street.field_id == street_field
                and street.page == item.page
                # A part a little higher than its street is still on its row.
                and street.position_y <= item.position_y + street.height / 2
                and self._sign_address_section(street) == section
            )
        )
        same_column = streets.filtered(lambda street: _overlap(street, item))
        return (same_column or streets).sorted(
            lambda street: (
                item.position_y - street.position_y,
                abs(item.position_x - street.position_x),
            )
        )[:1]

    def _sign_address_join(self, item, part):
        """Link a part box to the address question of its street, if that
        question has no box for the part yet."""
        street = self._sign_address_street_for(item)
        question = (
            street
            and self.question_ids.filtered(
                lambda q: (
                    q.question_type == "address"
                    and q.sign_address_street_item_id == street
                )
            )[:1]
        )
        if not question or question[part_field(part)]:
            return False
        question[part_field(part)] = item
        if item.required:
            question.constr_mandatory = True
        return True

    def _sign_address_join_parts(self):
        """Merge the part boxes asked as texts into their address question: a
        part placed before its street, or a street added since. A question
        someone has answered is kept."""
        field_parts = self._sign_address_field_parts()
        for question in self.question_ids.filtered(
            lambda q: (
                q.question_type == "char_box"
                and q.sign_item_id.field_id in field_parts
                and not q.user_input_line_ids
            )
        ):
            item = question.sign_item_id
            if self._sign_address_join(item, field_parts[item.field_id]):
                question.unlink()
