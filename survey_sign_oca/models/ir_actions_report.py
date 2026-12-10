# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models
from odoo.tools.pdf import merge_pdf

SIGNED_COPY = "survey_signature.report_signed_copy"


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def _render_qweb_pdf(self, report_ref, res_ids=None, data=None):
        # A participation in a survey with a printed form gets the form itself
        # as its signed copy, printed or emailed.
        report = self._get_report(report_ref)
        if report.report_name == SIGNED_COPY and res_ids:
            user_inputs = self.env["survey.user_input"].browse(res_ids)
            if all(user_input.survey_id.sign_template_id for user_input in user_inputs):
                pdfs = [ui._sign_oca_filled_pdf() for ui in user_inputs]
                return (pdfs[0] if len(pdfs) == 1 else merge_pdf(pdfs)), "pdf"
        return super()._render_qweb_pdf(report_ref, res_ids=res_ids, data=data)
