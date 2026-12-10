# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import api, fields, models
from odoo.exceptions import UserError

# A field labelled "Section > Field" goes on the survey page "Section".
SECTION_SEPARATOR = ">"
# A checkbox labelled "Group: Option" becomes the option "Option" of a
# single-choice question "Group"; any other checkbox is a question of its own.
GROUP_SEPARATOR = ":"


def _split(label, separator):
    head, found, tail = label.partition(separator)
    if found and head.strip() and tail.strip():
        return head.strip(), tail.strip()
    return None, label.strip()


class SurveySurvey(models.Model):
    _inherit = "survey.survey"

    sign_template_id = fields.Many2one(
        "sign.oca.template",
        string="Printed Form",
        help="A PDF form whose fields this survey fills in. The signed copy is "
        "then the form itself, with every answer and signature in place.",
    )

    def action_sign_template_create_questions(self):
        for survey in self:
            survey._sign_template_create_questions()
        return True

    def _sign_template_linked_items(self):
        questions = self.question_ids
        return (
            questions.sign_item_id
            | questions.sign_name_item_id
            | questions.sign_date_item_id
            | questions.suggested_answer_ids.sign_item_id
        )

    def _sign_template_create_questions(self):
        """Add a question for every field of the form not linked to one yet.

        Fields are taken in reading order: page, then top to bottom, then left
        to right. Running it again only adds the fields placed since, each at
        the end of its section's page. A signer name or signing date field is
        filled from the signature in its section instead of being asked.
        """
        self.ensure_one()
        template = self.sign_template_id
        if not template:
            raise UserError(self.env._("Choose the printed form first."))
        items = (template.item_ids - self._sign_template_linked_items()).sorted(
            lambda item: (item.page, round(item.position_y), item.position_x)
        )
        if not items:
            return
        signer_fields = {
            self.env.ref("survey_sign_oca.sign_field_signer_name"): "sign_name_item_id",
            self.env.ref(
                "survey_sign_oca.sign_field_signing_date"
            ): "sign_date_item_id",
        }
        Question = self.env["survey.question"]
        order = list(self.question_and_page_ids.sorted(lambda q: (q.sequence, q.id)))
        groups = {}
        for answer in self.question_ids.suggested_answer_ids.filtered("sign_item_id"):
            section, label = _split(
                self._sign_template_label(answer.sign_item_id), SECTION_SEPARATOR
            )
            group = _split(label, GROUP_SEPARATOR)[0]
            if group:
                groups.setdefault((section, group), answer.question_id)

        def place(item):
            section, label = _split(self._sign_template_label(item), SECTION_SEPARATOR)
            page = None
            if section:
                page = next(
                    (q for q in order if q.is_page and q.title == section), None
                )
                if not page:
                    page = Question.create(
                        {"survey_id": self.id, "is_page": True, "title": section}
                    )
                    order.append(page)
            question = self._sign_template_add_item(item, label, section, groups)
            if question:
                order.insert(self._sign_template_page_end(order, page), question)

        signer_items = items.filtered(lambda item: item.field_id in signer_fields)
        for item in items - signer_items:
            place(item)
        for item in signer_items:
            link = signer_fields[item.field_id]
            question = self._sign_template_signature_for(item, link)
            if question:
                question[link] = item
            else:
                # No signature to take it from: ask for it like any field.
                place(item)
        for sequence, question in enumerate(order, start=1):
            if question.sequence != sequence:
                question.sequence = sequence

    def _sign_template_signature_for(self, item, link):
        """The signature question a signer name or date field belongs to.

        The one in the field's section, else the only one; ``None`` if that
        question already has a field of this kind.
        """
        signatures = self.question_ids.filtered(
            lambda q: q.question_type == "signature" and q.sign_item_id
        )
        section = _split(self._sign_template_label(item), SECTION_SEPARATOR)[0]
        same = signatures.filtered(
            lambda q: (
                _split(self._sign_template_label(q.sign_item_id), SECTION_SEPARATOR)[0]
                == section
            )
        )
        if not same and len(signatures) == 1:
            same = signatures
        question = same[:1]
        return question if question and not question[link] else None

    @api.model
    def _sign_template_page_end(self, order, page):
        """Where a question added to ``page`` goes in ``order``."""
        if not page:
            return len(order)
        index = order.index(page) + 1
        while index < len(order) and not order[index].is_page:
            index += 1
        return index

    def _sign_template_add_item(self, item, label, section, groups):
        """Link one field of the form, and return the question it creates."""
        field_type = item.field_id.field_type or "text"
        base = {"survey_id": self.id, "constr_mandatory": item.required}
        if field_type == "check":
            group, option = _split(label, GROUP_SEPARATOR)
            question = groups.get((section, group)) if group else None
            if question:
                question.suggested_answer_ids = [
                    fields.Command.create({"value": option, "sign_item_id": item.id})
                ]
                return None
            question = self.env["survey.question"].create(
                {
                    **base,
                    "title": group or label,
                    "question_type": "simple_choice" if group else "multiple_choice",
                    "suggested_answer_ids": [
                        fields.Command.create(
                            {
                                "value": option if group else self.env._("Yes"),
                                "sign_item_id": item.id,
                            }
                        )
                    ],
                }
            )
            if group:
                groups[(section, group)] = question
            return question
        return self.env["survey.question"].create(
            {
                **base,
                "title": label,
                "question_type": "signature"
                if field_type == "signature"
                else "char_box",
                "sign_item_id": item.id,
            }
        )

    def _sign_template_label(self, item):
        return (
            (item.placeholder or "").strip()
            or (item.field_id.name or "").strip()
            or self.env._("Field %(id)s", id=item.id)
        )
