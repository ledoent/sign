# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import base64
from collections import defaultdict
from io import BytesIO

from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from odoo import fields, models
from odoo.tools import format_date, format_datetime
from odoo.tools.pdf import PdfReader, PdfWriter

TEXT_FONT = "Helvetica"
TEXT_SIZE = 10
MIN_TEXT_SIZE = 6


class SurveyUserInput(models.Model):
    _inherit = "survey.user_input"

    def _sign_oca_form_values(self):
        """What this participation prints on each field of the printed form.

        :returns: ``{sign.oca.template.item: value}``, a text, a base64 image
            for a signature, or a boolean for a checkbox.
        """
        self.ensure_one()
        values = {}
        lines = self.user_input_line_ids.filtered(lambda line: not line.skipped)
        for question in self.survey_id.question_ids:
            answers = lines.filtered(lambda line, q=question: line.question_id == q)
            if question.sign_item_id:
                values[question.sign_item_id] = self._sign_oca_value(
                    question.sign_item_id, answers
                )
            for choice in question.suggested_answer_ids.filtered("sign_item_id"):
                values[choice.sign_item_id] = bool(
                    answers.filtered(
                        lambda line, c=choice: line.suggested_answer_id == c
                    )
                )
            signature = answers.filtered(lambda line: line.answer_type == "signature")[
                :1
            ]
            if signature and question.sign_name_item_id:
                values[question.sign_name_item_id] = signature.value_signature_name
            if signature and question.sign_date_item_id:
                signed_on = (
                    signature.sign_evidence_id.signed_on
                    or self.end_datetime
                    or fields.Datetime.now()
                )
                values[question.sign_date_item_id] = format_date(
                    self.env, fields.Datetime.context_timestamp(self, signed_on)
                )
        return values

    def _sign_oca_value(self, item, answers):
        field_type = item.field_id.field_type or "text"
        if field_type == "check":
            return bool(answers)
        if field_type == "signature":
            signature = answers.filtered(lambda line: line.answer_type == "signature")[
                :1
            ]
            if not signature.value_signature:
                return False
            return base64.b64encode(signature.value_signature.content).decode()
        return ", ".join(filter(None, (self._sign_oca_text(line) for line in answers)))

    def _sign_oca_text(self, line):
        if line.answer_type == "text_box":
            return line.value_text_box
        if line.answer_type == "date" and line.value_date:
            return format_date(self.env, line.value_date)
        if line.answer_type == "datetime" and line.value_datetime:
            return format_datetime(self.env, line.value_datetime)
        if line.answer_type == "signature":
            return line.value_signature_name
        # A record answer, such as survey_question_type_model_selection's
        record = getattr(line, "value_model", False)
        if record:
            return self._sign_oca_record_text(record)
        return line.display_name

    def _sign_oca_record_text(self, record):
        """How a record answer prints on a form.

        A state by its code, as forms ask for it ("PA"); any other record by its
        name, without the qualifiers its display name may add.
        """
        if record._name == "res.country.state":
            return record.code
        rec_name = record._rec_name
        return record[rec_name] if rec_name else record.display_name

    def _sign_oca_filled_pdf(self):
        """The printed form with this participation's answers in place."""
        self.ensure_one()
        template = self.survey_id.sign_template_id
        by_page = defaultdict(list)
        for item, value in self._sign_oca_form_values().items():
            # An unticked checkbox is still drawn, as an empty box.
            if item.template_id == template and (
                value or item.field_id.field_type == "check"
            ):
                by_page[item.page].append((item, value))
        reader = PdfReader(BytesIO(template.data.content))
        writer = PdfWriter()
        for number, page in enumerate(reader.pages, start=1):
            if by_page.get(number):
                page.merge_page(self._sign_oca_overlay(page, by_page[number]))
            writer.add_page(page)
        output = BytesIO()
        writer.write(output)
        return output.getvalue()

    def _sign_oca_overlay(self, page, items):
        """One transparent page carrying every value drawn on ``page``."""
        box = page.mediabox
        left, bottom = float(box.left), float(box.bottom)
        width, height = float(box.width), float(box.height)
        buffer = BytesIO()
        # Drawn in the page's own coordinates, so that it lands in place
        # when merged even on a page whose box does not start at 0, 0.
        overlay = canvas.Canvas(buffer, pagesize=(left + width, bottom + height))
        for item, value in items:
            # Item positions are percentages of the page, measured from the top.
            frame = (
                left + item.position_x / 100 * width,
                bottom + (100 - item.position_y - item.height) / 100 * height,
                item.width / 100 * width,
                item.height / 100 * height,
            )
            draw = getattr(self, f"_sign_oca_draw_{item.field_id.field_type or 'text'}")
            draw(overlay, frame, value)
        overlay.save()
        buffer.seek(0)
        return PdfReader(buffer).pages[0]

    def _sign_oca_draw_text(self, overlay, frame, value):
        """Write a text on its field's line, in the largest size that fits."""
        x, y, width, height = frame
        size = min(TEXT_SIZE, height * 0.8)
        fitting = size * width / max(stringWidth(value, TEXT_FONT, size), 1)
        if fitting >= MIN_TEXT_SIZE:
            size = min(size, fitting)
            overlay.setFont(TEXT_FONT, size)
            overlay.drawString(x + 1, y + height * 0.08, value)
            return
        # Too long for one line: wrap it inside the field, top down.
        size = MIN_TEXT_SIZE
        lines = simpleSplit(value, TEXT_FONT, size, width - 2)
        overlay.setFont(TEXT_FONT, size)
        top = y + height - size
        for number, line in enumerate(lines):
            line_y = top - number * size * 1.1
            if line_y < y - size:
                break
            overlay.drawString(x + 1, line_y, line)

    def _sign_oca_draw_check(self, overlay, frame, value):
        """A box, ticked when the answer chose it."""
        x, y, width, height = frame
        side = min(width, height)
        overlay.setLineWidth(0.6)
        overlay.rect(x, y, side, side)
        if value:
            overlay.setLineWidth(1.2)
            overlay.lines(
                [
                    (x + side * 0.2, y + side * 0.5, x + side * 0.42, y + side * 0.2),
                    (x + side * 0.42, y + side * 0.2, x + side * 0.85, y + side * 0.85),
                ]
            )

    def _sign_oca_draw_signature(self, overlay, frame, value):
        """The signature image, scaled to fit and never stretched."""
        x, y, width, height = frame
        image = ImageReader(BytesIO(base64.b64decode(value)))
        overlay.drawImage(
            image,
            x,
            y,
            width,
            height,
            preserveAspectRatio=True,
            anchor="sw",
            mask="auto",
        )
