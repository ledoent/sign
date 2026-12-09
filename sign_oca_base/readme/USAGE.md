For developers: inherit the mixin and implement the document hash.

```python
class MyDocument(models.Model):
    _name = "my.document"
    _inherit = ["my.document", "sign.oca.evidence.mixin"]

    def _sign_evidence_document_hash(self):
        return sha256_hex(self.body)

    def action_sign(self, signature, name):
        self._sign_record_evidence(
            signer_name=name,
            signature=signature,  # data URL, base64 or raw bytes
            method="draw",
            consent_text=self._sign_evidence_consent_text(),
            consent_accepted=True,
        )
```

`_sign_evidence_document_altered()` tells whether the content changed since it
was last signed, and `action_view_sign_evidence()` opens its evidence.
