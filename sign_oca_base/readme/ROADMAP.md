- `sign_oca` keeps its own request log and hashes. Moving them onto this
  module would give both one evidence model and one certificate.
- The chain can be verified per record. A scheduled check of a whole chain,
  and a way to export it for a third party, would help an audit.
