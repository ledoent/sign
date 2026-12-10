# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import base64
from io import BytesIO

from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tools.pdf import PdfReader

from odoo.addons.survey_sign_oca.tests.test_survey_sign_oca import form_pdf

FIELD = "survey_sign_oca_address.sign_field_address"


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

        def item(field, placeholder, y, x=10, **vals):
            return Command.create(
                {
                    "field_id": cls.env.ref(field).id,
                    "placeholder": placeholder,
                    "page": 1,
                    "position_x": x,
                    "position_y": y,
                    "width": 25,
                    "height": 2,
                    **vals,
                }
            )

        cls.template = cls.env["sign.oca.template"].create(
            {
                "name": "Credit form",
                "data": base64.b64encode(form_pdf()).decode(),
                "filename": "credit-form.pdf",
                "item_ids": [
                    item("sign_oca.sign_field_text", "Business > Company name", 10),
                    item(FIELD, "Business > Billing address", 12),
                    item(f"{FIELD}_street", "Business > Registered address", 14),
                    item(f"{FIELD}_city", "Business > City", 16),
                    item(f"{FIELD}_state", "Business > State", 16, x=40),
                    item(f"{FIELD}_zip", "Business > ZIP code", 16, x=70),
                    item("sign_oca.sign_field_text", "Business > Phone", 18),
                    item(f"{FIELD}_street", "Reference > Address", 30, required=True),
                    item(f"{FIELD}_city", "Reference > City", 32),
                    item(f"{FIELD}_state", "Reference > Province", 32, x=40),
                    item(f"{FIELD}_zip", "Reference > Postal code", 32, x=70),
                    item(f"{FIELD}_country", "Reference > Country", 34),
                    # No street above it in its section: asked on its own.
                    item(f"{FIELD}_city", "Delivery > City", 50),
                ],
            }
        )
        cls.items = {item.placeholder: item for item in cls.template.item_ids}
        cls.survey = cls.env["survey.survey"].create(
            {"title": "Credit application", "sign_template_id": cls.template.id}
        )

    def _questions(self):
        return {q.title: q for q in self.survey.question_ids}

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
        registered = questions["Registered address"]
        self.assertRecordValues(
            registered,
            [
                {
                    "question_type": "address",
                    "constr_mandatory": False,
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
        reference = questions["Address"]
        self.assertTrue(reference.constr_mandatory)
        self.assertEqual(
            reference.sign_address_country_item_id, self.items["Reference > Country"]
        )
        self.assertEqual(
            reference.sign_address_state_item_id, self.items["Reference > Province"]
        )
        self.assertEqual(questions["City"].question_type, "char_box")

        # Running it again adds nothing; a second line placed since joins the
        # street above it rather than becoming a question.
        before = self.survey.question_ids
        self.survey.action_sign_template_create_questions()
        self.assertEqual(self.survey.question_ids, before)
        self.template.item_ids = [
            Command.create(
                {
                    "field_id": self.env.ref(f"{FIELD}_street2").id,
                    "placeholder": "Business > Suite",
                    "page": 1,
                    "position_x": 10,
                    "position_y": 15,
                }
            )
        ]
        self.survey.action_sign_template_create_questions()
        self.assertEqual(self.survey.question_ids, before)
        self.assertEqual(
            registered.sign_address_street2_item_id.placeholder, "Business > Suite"
        )

    def _answer(self):
        self.survey.action_sign_template_create_questions()
        questions = self._questions()
        questions["Registered address"].address_same_as_id = questions[
            "Billing address"
        ]
        user_input = self.survey._create_answer(user=self.env.ref("base.public_user"))
        user_input._save_lines(questions["Company name"], "Acme Tools")
        user_input._save_lines(
            questions["Billing address"],
            {
                "street": "100 Market Street",
                "street2": "Suite 4",
                "city": "Harrisburg",
                "state_id": self.pennsylvania.id,
                "zip": "17101",
                "country_id": self.us.id,
            },
        )
        user_input._save_lines(questions["Registered address"], {"same_as": True})
        user_input._save_lines(
            questions["Address"],
            {
                "street": "1 Front Street West",
                "city": "Toronto",
                "state_id": self.ontario.id,
                "zip": "M5J 2X5",
                "country_id": self.ca.id,
            },
        )
        user_input._mark_done()
        return user_input

    def test_filled_form(self):
        user_input = self._answer()
        values = {
            item.placeholder: value
            for item, value in user_input._sign_oca_form_values().items()
        }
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
        self.assertEqual(values["Reference > Province"], "ON")
        self.assertEqual(values["Reference > Postal code"], "M5J 2X5")
        self.assertEqual(values["Reference > Country"], "Canada")

        text = (
            PdfReader(BytesIO(user_input._sign_oca_filled_pdf()))
            .pages[0]
            .extract_text()
        )
        for printed in ("Harrisburg PA 17101", "Toronto", "M5J 2X5", "Canada"):
            self.assertIn(printed, text)

    def test_one_line_names_a_foreign_country(self):
        self.survey.action_sign_template_create_questions()
        billing = self._questions()["Billing address"]
        user_input = self.survey._create_answer(user=self.env.ref("base.public_user"))
        user_input._save_lines(
            billing,
            {
                "street": "1 Front Street West",
                "city": "Toronto",
                "state_id": self.ontario.id,
                "zip": "M5J 2X5",
                "country_id": self.ca.id,
            },
        )
        self.assertEqual(
            user_input._sign_oca_form_values()[billing.sign_item_id],
            "1 Front Street West, Toronto ON M5J 2X5, Canada",
        )

    def test_unanswered_address_prints_nothing(self):
        self.survey.action_sign_template_create_questions()
        user_input = self.survey._create_answer(user=self.env.ref("base.public_user"))
        values = user_input._sign_oca_form_values()
        self.assertFalse(any(values.values()))
