# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    sign_oca_consent_text = fields.Text(
        string="E-signature Consent",
        translate=True,
        default=lambda self: self._default_sign_oca_consent_text(),
        help="Shown to every signer, who must accept it before signing. Each "
        "signature keeps a copy of the exact text the signer accepted.",
    )

    def _default_sign_oca_consent_text(self):
        return self.env._(
            "I agree to sign electronically. My electronic signature is the "
            "legal equivalent of my handwritten signature, and I consent to "
            "receive and keep this record in electronic form. I may ask for a "
            "paper copy."
        )
