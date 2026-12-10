# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import base64
from io import BytesIO

from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tools.pdf import PdfReader

from odoo.addons.survey_sign_oca.tests.test_survey_sign_oca import form_pdf

FIELD = "survey_sign_oca_address.sign_field_address"
HARRISBURG = {
    "street": "100 Market Street",
    "street2": "Suite 4",
    "city": "Harrisburg",
    "zip": "17101",
}
TORONTO = {"street": "1 Front Street West", "city": "Toronto", "zip": "M5J 2X5"}


def item(env, field, placeholder, y, x=10, width=25, **vals):
    return Command.create(
        {
            "field_id": env.ref(field).id,
            "placeholder": placeholder,
            "page": 1,
            "position_x": x,
            "position_y": y,
            "width": width,
            "height": 2,
            **vals,
        }
    )


@tagged("post_install", "-at_install")
class TestSurveySignOcaAddress(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.us = cls.env.ref("base.us")
        cls.ca = cls.env.ref("base.ca")
        cls.pennsylvania = cls.env.ref("base.state_us_39")
        cls.ontario = cls.env.ref("base.state_ca_on")
        cls.env.company.country_id = cls.us
        env = cls.env
        cls.template = cls.env["sign.oca.template"].create(
            {
                "name": "Credit form",
                "data": base64.b64encode(form_pdf()).decode(),
                "filename": "credit-form.pdf",
                "item_ids": [
                    item(
                        env, "sign_oca.sign_field_text", "Business > Company name", 10
                    ),
                    item(env, FIELD, "Business > Billing address", 12),
                    item(env, f"{FIELD}_street", "Business > Registered address", 14),
                    item(env, f"{FIELD}_city", "Business > City", 16),
                    item(env, f"{FIELD}_state", "Business > State", 16, x=40),
                    item(
                        env,
                        f"{FIELD}_zip",
                        "Business > ZIP code",
                        16,
                        x=70,
                        required=True,
                    ),
                    item(env, "sign_oca.sign_field_text", "Business > Phone", 18),
                    item(env, f"{FIELD}_street", "Reference > Address", 30),
                    item(env, f"{FIELD}_city", "Reference > City", 32),
                    item(env, f"{FIELD}_state", "Reference > Province", 32, x=40),
                    item(env, f"{FIELD}_zip", "Reference > Postal code", 32, x=70),
                    item(env, f"{FIELD}_country", "Reference > Country", 34),
                    # No street above it in its section: asked on its own.
                    item(env, f"{FIELD}_city", "Delivery > City", 50),
                ],
            }
        )
        cls.items = {item.placeholder: item for item in cls.template.item_ids}
        cls.survey = cls.env["survey.survey"].create(
            {"title": "Credit application", "sign_template_id": cls.template.id}
        )

    def _questions(self, survey=None):
        return {q.title: q for q in (survey or self.survey).question_ids}

    def _started_by(self, placeholder):
        """The address question started by the street box ``placeholder``."""
        return self.survey.question_ids.filtered(
            lambda q: q.sign_address_street_item_id.placeholder == placeholder
        )

    def _place(self, *commands):
        self.template.item_ids = list(commands)
        self.items = {item.placeholder: item for item in self.template.item_ids}

    def test_create_questions(self):
        self.survey.action_sign_template_create_questions()
        self.assertEqual(
            self.survey.question_and_page_ids.mapped("title"),
            [
                "Business",
                "Company name",
                "Billing address",
                "Registered address",
                "Phone",
                "Reference",
                "Address",
                "Delivery",
                "City",
            ],
        )
        questions = self._questions()
        billing = questions["Billing address"]
        self.assertEqual(billing.question_type, "address")
        self.assertEqual(billing.sign_item_id, self.items["Business > Billing address"])
        self.assertRecordValues(
            questions["Registered address"],
            [
                {
                    "question_type": "address",
                    # its ZIP code box is required
                    "constr_mandatory": True,
                    "sign_item_id": False,
                    "sign_address_street_item_id": self.items[
                        "Business > Registered address"
                    ].id,
                    "sign_address_city_item_id": self.items["Business > City"].id,
                    "sign_address_state_item_id": self.items["Business > State"].id,
                    "sign_address_zip_item_id": self.items["Business > ZIP code"].id,
                    "sign_address_country_item_id": False,
                }
            ],
        )
        self.assertRecordValues(
            questions["Address"],
            [
                {
                    "constr_mandatory": False,
                    "sign_address_city_item_id": self.items["Reference > City"].id,
                    "sign_address_state_item_id": self.items["Reference > Province"].id,
                    "sign_address_country_item_id": self.items[
                        "Reference > Country"
                    ].id,
                }
            ],
        )
        self.assertEqual(questions["City"].question_type, "char_box")

        # Running it again adds nothing; a second line placed since joins the
        # street above it rather than becoming a question.
        before = self.survey.question_ids
        self.survey.action_sign_template_create_questions()
        self.assertEqual(self.survey.question_ids, before)
        self._place(item(self.env, f"{FIELD}_street2", "Business > Suite", 15))
        self.survey.action_sign_template_create_questions()
        self.assertEqual(self.survey.question_ids, before)
        self.assertEqual(
            questions["Registered address"].sign_address_street2_item_id,
            self.items["Business > Suite"],
        )

    def test_street_placed_after_its_parts(self):
        """A city asked on its own joins the street placed above it since."""
        self.survey.action_sign_template_create_questions()
        city = self._questions()["City"]
        self._place(item(self.env, f"{FIELD}_street", "Delivery > Address", 48))
        self.survey.action_sign_template_create_questions()
        self.assertFalse(city.exists())
        delivery = self._started_by("Delivery > Address")
        self.assertEqual(
            delivery.sign_address_city_item_id.placeholder, "Delivery > City"
        )

    def test_side_by_side_and_misaligned_parts(self):
        """Two addresses side by side keep their own parts, and a ZIP code box
        a little higher than its street still joins it."""
        self._place(
            item(self.env, f"{FIELD}_street", "Sites > Plant", 60, x=5, width=40),
            item(self.env, f"{FIELD}_street", "Sites > Warehouse", 60, x=55, width=40),
            item(self.env, f"{FIELD}_city", "Sites > Plant city", 62, x=5, width=20),
            item(
                self.env, f"{FIELD}_city", "Sites > Warehouse city", 62, x=55, width=20
            ),
            item(self.env, f"{FIELD}_street", "Office > Address", 70.6, width=50),
            item(self.env, f"{FIELD}_zip", "Office > ZIP code", 70.4, x=70, width=15),
        )
        self.survey.action_sign_template_create_questions()
        questions = self._questions()
        self.assertEqual(
            questions["Plant"].sign_address_city_item_id.placeholder,
            "Sites > Plant city",
        )
        self.assertEqual(
            questions["Warehouse"].sign_address_city_item_id.placeholder,
            "Sites > Warehouse city",
        )
        office = self._started_by("Office > Address")
        self.assertEqual(
            office.sign_address_zip_item_id.placeholder, "Office > ZIP code"
        )
        self.assertNotIn("ZIP code", questions)

    def _submit(self, answers, survey=None):
        survey = survey or self.survey
        questions = self._questions(survey)
        user_input = survey._create_answer(user=self.env.ref("base.public_user"))
        for title, answer in answers.items():
            user_input._save_lines(questions[title], answer)
        return user_input

    def _harrisburg(self):
        return dict(HARRISBURG, state_id=self.pennsylvania.id, country_id=self.us.id)

    def _toronto(self):
        return dict(TORONTO, state_id=self.ontario.id, country_id=self.ca.id)

    def _values(self, user_input):
        return {
            item.placeholder: value
            for item, value in user_input._sign_oca_form_values().items()
        }

    def test_filled_form(self):
        self.survey.action_sign_template_create_questions()
        questions = self._questions()
        questions["Registered address"].address_same_as_id = questions[
            "Billing address"
        ]
        user_input = self._submit(
            {
                "Company name": "Acme Tools",
                "Billing address": self._harrisburg(),
                "Registered address": {"same_as": True},
                "Address": self._toronto(),
            }
        )
        user_input._mark_done()
        values = self._values(user_input)
        # The whole address on one line, without the survey's own country.
        self.assertEqual(
            values["Business > Billing address"],
            "100 Market Street, Suite 4, Harrisburg PA 17101",
        )
        # Copied by "Same as", in boxes: the street box takes the second line,
        # the form having no box for it, and the state prints as its code.
        self.assertEqual(
            values["Business > Registered address"], "100 Market Street, Suite 4"
        )
        self.assertEqual(values["Business > City"], "Harrisburg")
        self.assertEqual(values["Business > State"], "PA")
        self.assertEqual(values["Business > ZIP code"], "17101")
        self.assertEqual(values["Reference > Address"], "1 Front Street West")
        self.assertEqual(values["Reference > City"], "Toronto")
        self.assertEqual(values["Reference > Province"], "ON")
        self.assertEqual(values["Reference > Postal code"], "M5J 2X5")
        self.assertEqual(values["Reference > Country"], "Canada")

        text = (
            PdfReader(BytesIO(user_input._sign_oca_filled_pdf()))
            .pages[0]
            .extract_text()
        )
        # Once on the billing line, once in the boxes.
        self.assertEqual(text.count("Harrisburg"), 2)
        self.assertEqual(text.count("17101"), 2)
        for printed in ("Toronto", "M5J 2X5", "Canada"):
            self.assertIn(printed, text)

    def test_line_two_box_and_country_without_a_box(self):
        """With a box for the second line the street keeps to its own; an
        address abroad with no box for the country names it after the city."""
        self._place(item(self.env, f"{FIELD}_street2", "Business > Suite", 15))
        self.survey.action_sign_template_create_questions()
        values = self._values(self._submit({"Registered address": self._harrisburg()}))
        self.assertEqual(values["Business > Registered address"], "100 Market Street")
        self.assertEqual(values["Business > Suite"], "Suite 4")
        self.assertEqual(values["Business > City"], "Harrisburg")
        values = self._values(self._submit({"Registered address": self._toronto()}))
        self.assertEqual(values["Business > City"], "Toronto, Canada")
        self.assertEqual(values["Business > State"], "ON")

    def test_one_line_names_a_foreign_country(self):
        self.survey.action_sign_template_create_questions()
        values = self._values(self._submit({"Billing address": self._toronto()}))
        self.assertEqual(
            values["Business > Billing address"],
            "1 Front Street West, Toronto ON M5J 2X5, Canada",
        )

    def test_unanswered_address_prints_nothing(self):
        self.survey.action_sign_template_create_questions()
        # Registered skipped, the others never reached.
        values = self._values(self._submit({"Registered address": {}}))
        for placeholder in (
            "Business > Billing address",
            "Business > Registered address",
            "Business > City",
            "Business > State",
            "Reference > Country",
        ):
            self.assertEqual(values[placeholder], "", placeholder)

    def test_links_of_another_question_type_are_ignored(self):
        """A generated address question changed to another type gives its boxes
        back: they are asked again."""
        self.survey.action_sign_template_create_questions()
        registered = self._questions()["Registered address"]
        registered.question_type = "char_box"
        self.assertNotIn(
            self.items["Business > City"], self.survey._sign_template_linked_items()
        )
