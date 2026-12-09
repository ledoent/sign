# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import fields, models


class SignOcaEvidenceMixin(models.AbstractModel):
    """E-signature evidence for a record people sign.

    A signing module inherits this, implements
    ``_sign_evidence_document_hash`` and calls ``_sign_record_evidence`` when
    someone signs.
    """

    _name = "sign.oca.evidence.mixin"
    _description = "E-signature Evidence Mixin"

    sign_evidence_count = fields.Integer(
        string="Signature Evidence", compute="_compute_sign_evidence_count"
    )

    def _sign_evidence_domain(self):
        return [("res_model", "=", self._name), ("res_id", "in", self.ids)]

    def _compute_sign_evidence_count(self):
        counts = dict(
            self.env["sign.oca.evidence"]
            .sudo()
            ._read_group(self._sign_evidence_domain(), ["res_id"], ["__count"])
        )
        for record in self:
            record.sign_evidence_count = counts.get(record.id, 0)

    def _sign_evidence_document_hash(self):
        """Return the SHA-256 (hex) of the content a signer signs.

        It must be computable again later from the record alone, so that
        ``_sign_evidence_document_altered`` can tell whether the content
        changed after it was signed.
        """
        raise NotImplementedError()

    def _sign_evidence_consent_text(self):
        """The consent text a signer of this record must accept."""
        self.ensure_one()
        if "company_id" in self._fields and self.company_id:
            company = self.company_id
        else:
            company = self.env.company
        return company.sign_oca_consent_text or ""

    def _sign_record_evidence(self, **kwargs):
        """Record a signature of this record; see ``sign.oca.evidence._record``."""
        self.ensure_one()
        kwargs.setdefault("document_hash", self._sign_evidence_document_hash())
        return self.env["sign.oca.evidence"]._record(self, **kwargs)

    def _sign_evidence_document_altered(self):
        """Whether the content changed since it was last signed."""
        self.ensure_one()
        last = (
            self.env["sign.oca.evidence"]
            .sudo()
            .search(self._sign_evidence_domain(), order="id desc", limit=1)
        )
        return bool(last) and last.document_hash != self._sign_evidence_document_hash()

    def action_view_sign_evidence(self):
        action = self.env["ir.actions.actions"]._for_xml_id(
            "sign_oca_base.sign_oca_evidence_action"
        )
        action["domain"] = self._sign_evidence_domain()
        return action
