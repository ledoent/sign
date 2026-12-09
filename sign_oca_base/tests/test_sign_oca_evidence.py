# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import base64

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.sign_oca_base.models.sign_oca_evidence import sha256_hex

# A 1x1 transparent PNG.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8A"
    "AAAASUVORK5CYII="
)


@tagged("post_install", "-at_install")
class TestSignOcaEvidence(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Evidence = cls.env["sign.oca.evidence"]
        cls.partner = cls.env["res.partner"].create(
            {"name": "Ada Signer", "email": "ada@example.com"}
        )
        cls.consent = cls.env.company.sign_oca_consent_text

    def _record(self, **kwargs):
        values = {
            "signer_name": "Ada Signer",
            "partner": self.partner,
            "document_hash": sha256_hex("the signed content"),
            "signature": "data:image/png;base64," + base64.b64encode(PNG).decode(),
            "method": "draw",
            "consent_text": self.consent,
            "consent_accepted": True,
        }
        values.update(kwargs)
        return self.Evidence._record(self.partner, **values)

    def test_record(self):
        evidence = self._record()
        self.assertEqual(evidence.res_model, "res.partner")
        self.assertEqual(evidence.res_id, self.partner.id)
        self.assertEqual(evidence.signer_email, "ada@example.com")
        self.assertEqual(evidence.signature.content, PNG)
        self.assertEqual(evidence.signature_hash, sha256_hex(PNG))
        self.assertEqual(evidence.company_id, self.env.company)
        self.assertEqual(evidence.integrity_state, "intact")
        self.assertTrue(self.consent)
        self.assertEqual(evidence.consent_text, self.consent)

    def test_chain(self):
        first = self._record()
        second = self._record(signer_name="  Bob Signer  ")
        self.assertEqual(second.sequence_number, first.sequence_number + 1)
        self.assertEqual(second.previous_hash, first.evidence_hash)
        # stored trimmed, and the hash was computed on the trimmed value
        self.assertEqual(second.signer_name, "Bob Signer")
        self.assertFalse((first | second)._check_integrity())

    def test_consent_is_a_snapshot(self):
        evidence = self._record()
        self.env.company.sign_oca_consent_text = "Something else entirely."
        self.assertEqual(evidence.consent_text, self.consent)
        self.assertEqual(evidence.integrity_state, "intact")

    def test_changed_value_is_detected(self):
        evidence = self._record()
        self.env.cr.execute(
            "UPDATE sign_oca_evidence SET signer_name = 'Mallory' WHERE id = %s",
            [evidence.id],
        )
        evidence.invalidate_recordset()
        self.assertEqual(evidence.integrity_state, "altered")

    def test_swapped_signature_is_detected(self):
        evidence = self._record()
        attachment = (
            self.env["ir.attachment"]
            .sudo()
            .search(
                [
                    ("res_model", "=", "sign.oca.evidence"),
                    ("res_field", "=", "signature"),
                    ("res_id", "=", evidence.id),
                ]
            )
        )
        self.assertEqual(len(attachment), 1)
        attachment.raw = PNG + b"\x00"
        evidence.invalidate_recordset()
        self.assertEqual(evidence.integrity_state, "altered")

    def test_removed_record_breaks_the_next(self):
        first = self._record()
        second = self._record()
        self.env.cr.execute("DELETE FROM sign_oca_evidence WHERE id = %s", [first.id])
        second.invalidate_recordset()
        self.assertEqual(second.integrity_state, "altered")

    def test_evidence_cannot_be_changed_or_deleted(self):
        evidence = self._record()
        with self.assertRaises(UserError):
            evidence.write({"signer_name": "Mallory"})
        with self.assertRaises(UserError):
            evidence.unlink()

    def test_signer_name_is_required(self):
        with self.assertRaises(UserError):
            self._record(signer_name="  ")

    def test_sequence_constraint_exists(self):
        self.env.cr.execute(
            """
            SELECT 1 FROM pg_constraint
             WHERE conrelid = 'sign_oca_evidence'::regclass AND contype = 'u'
            """
        )
        self.assertTrue(self.env.cr.fetchone())

    def test_no_request_metadata_outside_http(self):
        evidence = self._record()
        self.assertFalse(evidence.ip_address)
        self.assertFalse(evidence.user_agent)

    def test_certificate(self):
        evidence = self._record()
        html = (
            self.env["ir.actions.report"]
            ._render_qweb_html(
                "sign_oca_base.action_report_sign_oca_evidence", evidence.ids
            )[0]
            .decode()
        )
        self.assertIn(evidence.evidence_hash, html)
        self.assertIn(evidence.document_hash, html)
        self.assertIn("Ada Signer", html)
