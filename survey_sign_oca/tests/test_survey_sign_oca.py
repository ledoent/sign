# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import base64
from io import BytesIO
from types import SimpleNamespace

from reportlab.pdfgen import canvas

from odoo import Command
from odoo.tests import tagged
from odoo.tools.pdf import PdfReader

from odoo.addons.survey_signature.tests.test_survey_signature import (
    PNG,
    SurveySignatureCase,
)


def form_pdf():
    """A one-page form, made here so that no binary file is committed."""
    buffer = BytesIO()
    page = canvas.Canvas(buffer, pagesize=(612, 792))
    page.drawString(72, 720, "CREDIT APPLICATION")
    page.showPage()
    page.save()
    return buffer.getvalue()


def image_subtypes(page):
    """Subtypes of the objects drawn on a page, nested forms included."""
    subtypes = []
    pending = [page.get("/Resources", {}).get("/XObject", {})]
    while pending:
        for ref in pending.pop().values():
            xobject = ref.get_object()
            subtypes.append(xobject.get("/Subtype"))
            pending.append(xobject.get("/Resources", {}).get("/XObject", {}))
    return subtypes


@tagged("post_install", "-at_install")
class TestSurveySignOca(SurveySignatureCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        text = cls.env.ref("sign_oca.sign_field_text")
        check = cls.env.ref("sign_oca.sign_field_check")
        signature = cls.env.ref("sign_oca.sign_field_signature")
        signer_name = cls.env.ref("survey_sign_oca.sign_field_signer_name")
        signing_date = cls.env.ref("survey_sign_oca.sign_field_signing_date")

        def item(field, placeholder, y, x=10, **vals):
            return Command.create(
                {
                    "field_id": field.id,
                    "placeholder": placeholder,
                    "page": 1,
                    "position_x": x,
                    "position_y": y,
                    "width": 30,
                    "height": 3,
                    **vals,
                }
            )

        cls.template = cls.env["sign.oca.template"].create(
            {
                "name": "Credit form",
                "data": base64.b64encode(form_pdf()).decode(),
                "filename": "credit-form.pdf",
                "item_ids": [
                    item(text, "Business > Company name", 10, required=True),
                    item(check, "Business > Type of entity: Corporation", 20, x=10),
                    item(check, "Business > Type of entity: LLC", 20, x=40),
                    item(check, "Tax exempt", 30),
                    item(signature, "Signatures > Signature", 80, height=8),
                    item(signer_name, "Signatures > Printed name", 90),
                    item(signing_date, "Signatures > Date", 90, x=60),
                    item(text, "Signatures > Title", 95),
                ],
            }
        )
        # Keyed by the field's own label, without its section.
        cls.items = {
            item.placeholder.rpartition(">")[2].strip(): item
            for item in cls.template.item_ids
        }

    def test_create_questions(self):
        survey = self.env["survey.survey"].create(
            {"title": "Generated", "sign_template_id": self.template.id}
        )
        survey.action_sign_template_create_questions()
        self.assertEqual(
            survey.question_and_page_ids.mapped("title"),
            [
                "Business",
                "Company name",
                "Type of entity",
                "Tax exempt",
                "Signatures",
                "Signature",
                "Title",
            ],
        )
        self.assertEqual(survey.page_ids.mapped("title"), ["Business", "Signatures"])
        questions = survey.question_ids
        company = questions[0]
        self.assertEqual(company.page_id.title, "Business")
        self.assertEqual(company.question_type, "char_box")
        self.assertTrue(company.constr_mandatory)
        self.assertEqual(company.sign_item_id, self.items["Company name"])
        entity = questions[1]
        self.assertEqual(entity.question_type, "simple_choice")
        self.assertEqual(
            [(a.value, a.sign_item_id) for a in entity.suggested_answer_ids],
            [
                ("Corporation", self.items["Type of entity: Corporation"]),
                ("LLC", self.items["Type of entity: LLC"]),
            ],
        )
        exempt = questions[2]
        self.assertEqual(exempt.question_type, "multiple_choice")
        self.assertEqual(
            exempt.suggested_answer_ids.sign_item_id, self.items["Tax exempt"]
        )
        signature = questions[3]
        self.assertEqual(signature.page_id.title, "Signatures")
        self.assertEqual(signature.question_type, "signature")
        self.assertEqual(signature.sign_item_id, self.items["Signature"])
        # The printed name and the date come from the signature, not a question.
        self.assertEqual(signature.sign_name_item_id, self.items["Printed name"])
        self.assertEqual(signature.sign_date_item_id, self.items["Date"])

        # Running it again adds nothing. A field placed since joins the end of
        # its section's page, and a checkbox of an existing group its question.
        survey.action_sign_template_create_questions()
        self.assertEqual(survey.question_ids, questions)

        def placed(field, placeholder, x):
            return Command.create(
                {
                    "field_id": self.env.ref(field).id,
                    "placeholder": placeholder,
                    "page": 1,
                    "position_x": x,
                    "position_y": 20,
                }
            )

        self.template.item_ids = [
            placed(
                "sign_oca.sign_field_check",
                "Business > Type of entity: Partnership",
                70,
            ),
            placed("sign_oca.sign_field_text", "Business > Website", 80),
        ]
        survey.action_sign_template_create_questions()
        self.assertEqual(
            entity.suggested_answer_ids.mapped("value"),
            ["Corporation", "LLC", "Partnership"],
        )
        website = survey.question_ids - questions
        self.assertEqual(website.title, "Website")
        self.assertEqual(website.page_id.title, "Business")
        # Resequenced in this transaction: read the order from the database.
        survey.invalidate_recordset(["question_and_page_ids"])
        self.assertEqual(
            survey.question_and_page_ids.mapped("title")[4:6],
            ["Website", "Signatures"],
        )

    def _linked_survey(self):
        """The test survey's questions, linked to the form by hand."""
        survey = self.survey
        survey.sign_template_id = self.template
        self.q_company.sign_item_id = self.items["Company name"]
        self.q_entity = self.env["survey.question"].create(
            {
                "survey_id": survey.id,
                "title": "Type of entity",
                "question_type": "simple_choice",
                "sequence": 3,
                "suggested_answer_ids": [
                    Command.create(
                        {
                            "value": "Corporation",
                            "sign_item_id": self.items[
                                "Type of entity: Corporation"
                            ].id,
                        }
                    ),
                    Command.create(
                        {
                            "value": "LLC",
                            "sign_item_id": self.items["Type of entity: LLC"].id,
                        }
                    ),
                ],
            }
        )
        self.q_signature.write(
            {
                "sign_item_id": self.items["Signature"].id,
                "sign_name_item_id": self.items["Printed name"].id,
                "sign_date_item_id": self.items["Date"].id,
            }
        )
        return survey

    def _complete(self, survey, **kwargs):
        user_input = survey._create_answer(**kwargs)
        user_input._save_lines(self.q_company, "Acme Tools")
        user_input._save_lines(self.q_entity, self.q_entity.suggested_answer_ids[0].id)
        user_input._save_lines(self.q_signature, self._answer())
        user_input._mark_done()
        return user_input

    def test_filled_form(self):
        user_input = self._complete(self._linked_survey())
        values = user_input._sign_oca_form_values()
        self.assertEqual(values[self.items["Company name"]], "Acme Tools")
        self.assertIs(values[self.items["Type of entity: Corporation"]], True)
        self.assertIs(values[self.items["Type of entity: LLC"]], False)
        self.assertEqual(
            values[self.items["Signature"]], base64.b64encode(PNG).decode()
        )
        self.assertEqual(values[self.items["Printed name"]], "Ada Signer")
        self.assertTrue(values[self.items["Date"]])
        self.assertNotIn(self.items["Tax exempt"], values)

        pdf = PdfReader(BytesIO(user_input._sign_oca_filled_pdf()))
        self.assertEqual(len(pdf.pages), 1)
        text = pdf.pages[0].extract_text()
        self.assertIn("CREDIT APPLICATION", text)
        self.assertIn("Acme Tools", text)
        self.assertIn("Ada Signer", text)
        self.assertIn("/Image", image_subtypes(pdf.pages[0]))

    def test_signed_copy_is_the_form(self):
        survey = self._linked_survey()
        survey.signed_copy_mail_template_id = self.env.ref(
            "survey_signature.mail_template_signed_copy"
        )
        user_input = self._complete(survey, email="ada@example.com")
        content, report_format = self.env["ir.actions.report"]._render_qweb_pdf(
            "survey_signature.action_report_signed_copy", user_input.ids
        )
        self.assertEqual(report_format, "pdf")
        self.assertIn("Acme Tools", PdfReader(BytesIO(content)).pages[0].extract_text())

        mail = self.env["mail.mail"].search(
            [("model", "=", "survey.user_input"), ("res_id", "=", user_input.id)]
        )
        self.assertEqual(mail.attachment_ids.mimetype, "application/pdf")
        emailed = PdfReader(BytesIO(mail.attachment_ids.raw.content))
        self.assertEqual(len(emailed.pages), 1)
        self.assertIn("Acme Tools", emailed.pages[0].extract_text())

    def test_without_form_the_report_lists_answers(self):
        user_input = self.survey._create_answer(email="ada@example.com")
        user_input._save_lines(self.q_company, "Acme Tools")
        user_input._mark_done()
        html = (
            self.env["ir.actions.report"]
            ._render_qweb_html(
                "survey_signature.action_report_signed_copy", user_input.ids
            )[0]
            .decode()
        )
        self.assertIn("Company name", html)

    def test_record_answer_prints_by_name(self):
        """A state prints as its code, a country by its bare name."""
        user_input = self.env["survey.user_input"]
        for record, printed in (
            (self.env.ref("base.state_us_39"), "PA"),
            (self.env.ref("base.us"), "United States"),
        ):
            line = SimpleNamespace(answer_type="model", value_model=record)
            self.assertEqual(user_input._sign_oca_text(line), printed)
