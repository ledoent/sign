# Copyright 2026 Ledo Enterprises
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import base64
import binascii
import hashlib
import json

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools import SQL
from odoo.tools.binary import BinaryBytes, BinaryValue

# What an evidence record's hash covers. Bump HASH_VERSION whenever this
# changes: a record is verified with the version it was written under.
HASH_VERSION = "1"
HASHED_FIELDS = (
    "hash_version",
    "company_id",
    "sequence_number",
    "previous_hash",
    "res_model",
    "res_id",
    "signer_name",
    "signer_email",
    "signed_on",
    "method",
    "signature_hash",
    "ip_address",
    "user_agent",
    "consent_text",
    "consent_accepted",
    "document_hash",
)
INTEGER_FIELDS = frozenset({"company_id", "sequence_number", "res_id"})
# Char fields are trimmed when stored; trim them before hashing too.
CHAR_FIELDS = (
    "res_model",
    "signer_name",
    "signer_email",
    "ip_address",
    "user_agent",
    "document_hash",
)
# First key of the advisory lock that serialises one company's chain.
CHAIN_LOCK_KEY = 0x5164E5


def sha256_hex(data):
    """SHA-256 of bytes, text (as UTF-8) or a binary field value, in hex."""
    if not data:
        data = b""
    elif isinstance(data, str):
        data = data.encode()
    return hashlib.sha256(bytes(data)).hexdigest()


def signature_bytes(value):
    """The raw image bytes of a signature.

    ``value`` may be a binary field value, raw bytes, base64 text or a
    ``data:`` URL as produced by a canvas.
    """
    if not value:
        return b""
    if isinstance(value, BinaryValue):
        return value.content
    if isinstance(value, bytes | bytearray | memoryview):
        return bytes(value)
    if value.startswith("data:"):
        value = value.partition(",")[2]
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError("The signature is not valid base64.") from error


class SignOcaEvidence(models.Model):
    _name = "sign.oca.evidence"
    _description = "E-signature Evidence"
    _order = "signed_on desc, id desc"
    _rec_name = "signer_name"

    _company_sequence_uniq = models.Constraint(
        "UNIQUE (company_id, sequence_number)",
        "Each e-signature evidence record holds its own place in its company's chain.",
    )

    company_id = fields.Many2one(
        "res.company", required=True, readonly=True, index=True
    )
    res_model = fields.Char(
        string="Signed Model", required=True, readonly=True, index=True
    )
    res_id = fields.Many2oneReference(
        string="Signed Record",
        model_field="res_model",
        required=True,
        readonly=True,
        index=True,
    )
    signer_name = fields.Char(required=True, readonly=True)
    signer_email = fields.Char(readonly=True)
    partner_id = fields.Many2one(
        "res.partner",
        readonly=True,
        help="Contact of the signer, if known. Not part of the hash: the "
        "signer's name and email are.",
    )
    user_id = fields.Many2one(
        "res.users",
        readonly=True,
        help="User session the signature was given in (the public user for "
        "an anonymous link). Not part of the hash.",
    )
    signed_on = fields.Datetime(required=True, readonly=True)
    method = fields.Selection(
        [("draw", "Drawn"), ("auto", "Typed"), ("load", "Uploaded image")],
        readonly=True,
    )
    signature = fields.Binary(attachment=True, readonly=True)
    signature_hash = fields.Char(readonly=True, help="SHA-256 of the signature image.")
    ip_address = fields.Char(string="IP Address", readonly=True)
    user_agent = fields.Char(string="Browser", readonly=True)
    consent_text = fields.Text(
        readonly=True, help="The exact consent text the signer was shown."
    )
    consent_accepted = fields.Boolean(readonly=True)
    document_hash = fields.Char(
        required=True,
        readonly=True,
        help="SHA-256 of the content the signer signed, as computed by the "
        "signed document's module.",
    )
    sequence_number = fields.Integer(readonly=True, index=True)
    previous_hash = fields.Char(readonly=True)
    evidence_hash = fields.Char(readonly=True, index=True)
    hash_version = fields.Char(readonly=True)
    integrity_state = fields.Selection(
        [("intact", "Intact"), ("altered", "Altered")],
        compute="_compute_integrity_state",
        help="Altered: this record, its signature image or its link to the "
        "previous record in the chain no longer matches what was hashed.",
    )

    # ------------------------------------------------------------------
    # Recording
    # ------------------------------------------------------------------

    @api.model
    def _record(
        self,
        record,
        *,
        signer_name,
        document_hash,
        signature=None,
        method=None,
        signer_email=None,
        partner=None,
        consent_text=None,
        consent_accepted=False,
        signed_on=None,
    ):
        """Record that someone signed ``record`` and return the evidence.

        ``document_hash`` is the SHA-256 of what was signed; the calling
        module decides what that covers. The IP address and browser are
        taken from the current HTTP request, if there is one.
        """
        record.ensure_one()
        if not (signer_name or "").strip():
            raise UserError(self.env._("A signature needs the signer's name."))
        if "company_id" in record._fields and record.company_id:
            company = record.company_id
        else:
            company = self.env.company
        vals = {
            "company_id": company.id,
            "res_model": record._name,
            "res_id": record.id,
            "signer_name": signer_name,
            "signer_email": signer_email or (partner.email if partner else False),
            "partner_id": partner.id if partner else False,
            "user_id": self.env.user.id,
            "signed_on": signed_on,
            "method": method or False,
            "signature": signature,
            "consent_text": consent_text or False,
            "consent_accepted": bool(consent_accepted),
            "document_hash": document_hash,
            **self._request_metadata(),
        }
        return self.sudo().create(vals)

    @api.model
    def _request_metadata(self):
        if not request:
            return {}
        httprequest = request.httprequest
        return {
            "ip_address": httprequest.remote_addr or False,
            "user_agent": httprequest.user_agent.string or False,
        }

    @api.model_create_multi
    def create(self, vals_list):
        records = self.browse()
        # One at a time: each record's hash covers the previous one's.
        for vals in vals_list:
            records |= super().create([self._chain_values(vals)])
        return records

    def _chain_values(self, vals):
        vals = dict(vals)
        company_id = vals.get("company_id") or self.env.company.id
        self._lock_chain(company_id)
        last = self.sudo().search(
            [("company_id", "=", company_id)],
            order="sequence_number desc",
            limit=1,
        )
        raw = signature_bytes(vals.get("signature"))
        for name in CHAR_FIELDS:
            if isinstance(vals.get(name), str):
                vals[name] = vals[name].strip()
        signed_on = fields.Datetime.to_datetime(
            vals.get("signed_on") or fields.Datetime.now()
        )
        vals.update(
            company_id=company_id,
            sequence_number=last.sequence_number + 1,
            previous_hash=last.evidence_hash or False,
            hash_version=HASH_VERSION,
            signed_on=signed_on.replace(microsecond=0),
            signature=BinaryBytes(raw) if raw else False,
            signature_hash=sha256_hex(raw) if raw else False,
        )
        vals["evidence_hash"] = self._hash_values(vals)
        return vals

    def _lock_chain(self, company_id):
        # Two signatures at once must not take the same place in the chain.
        self.env.cr.execute(
            SQL("SELECT pg_advisory_xact_lock(%s, %s)", CHAIN_LOCK_KEY, company_id)
        )

    @api.model
    def _hash_values(self, values):
        payload = {}
        for name in HASHED_FIELDS:
            value = values.get(name)
            if name in INTEGER_FIELDS:
                value = int(value or 0)
            elif name == "consent_accepted":
                value = bool(value)
            elif name == "signed_on":
                value = fields.Datetime.to_string(value) if value else ""
            else:
                value = value or ""
            payload[name] = value
        return sha256_hex(json.dumps(payload, sort_keys=True, separators=(",", ":")))

    def _stored_values(self):
        self.ensure_one()
        values = {name: self[name] for name in HASHED_FIELDS}
        values["company_id"] = self.company_id.id
        return values

    # ------------------------------------------------------------------
    # Evidence is never changed or deleted
    # ------------------------------------------------------------------

    def write(self, vals):
        if vals:
            raise UserError(self.env._("E-signature evidence cannot be changed."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._("E-signature evidence cannot be deleted."))

    # ------------------------------------------------------------------
    # Verification
    # ------------------------------------------------------------------

    def _compute_integrity_state(self):
        altered = self._check_integrity()
        for record in self:
            record.integrity_state = "altered" if record in altered else "intact"

    def _check_integrity(self):
        """Return the records of ``self`` that no longer match their hash.

        A record fails if any hashed value changed, if its signature image is
        not the one hashed, or if the record before it in its company's chain
        is missing or no longer carries the hash this one points back to.
        """
        records = self.sudo().filtered("id")
        previous_numbers = {r.sequence_number - 1 for r in records} - {0}
        previous = {}
        if previous_numbers:
            for record in self.sudo().search(
                [
                    ("company_id", "in", records.company_id.ids),
                    ("sequence_number", "in", list(previous_numbers)),
                ]
            ):
                previous[(record.company_id.id, record.sequence_number)] = record
        altered = self.browse()
        for record in records:
            if record.sequence_number > 1:
                before = previous.get(
                    (record.company_id.id, record.sequence_number - 1)
                )
                expected_previous = before.evidence_hash if before else None
            else:
                expected_previous = ""
            raw = signature_bytes(record.signature)
            if (
                record.hash_version != HASH_VERSION
                or expected_previous is None
                or (record.previous_hash or "") != (expected_previous or "")
                or (sha256_hex(raw) if raw else "") != (record.signature_hash or "")
                or self._hash_values(record._stored_values()) != record.evidence_hash
            ):
                altered |= self.browse(record.id)
        return altered

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def action_print_certificate(self):
        return self.env.ref(
            "sign_oca_base.action_report_sign_oca_evidence"
        ).report_action(self)

    def action_open_record(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": self.res_model,
            "res_id": self.res_id,
            "view_mode": "form",
        }
