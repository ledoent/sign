Records the evidence behind an electronic signature, for any module that
collects one. Each signature keeps:

- who signed (name and email), when, and the IP address and browser used;
- the exact consent text the signer was shown, and whether they accepted it;
- the signature image and a SHA-256 hash of it;
- a SHA-256 hash of the content that was signed, computed by the signing
  module;
- its place in a per-company hash chain: each record's hash covers the one
  before it.

Evidence cannot be changed or deleted through Odoo. Each record shows whether
it still matches its hash, so a changed value, a swapped signature image or a
removed record shows as *Altered*. A certificate can be printed for each
signature.

This module has no signing interface of its own. A module that collects
signatures inherits `sign.oca.evidence.mixin` and records evidence through
it.
