The consent text signers must accept is set per company: *Settings >
Companies > (company) > E-signature*. Each signature keeps a copy of the text
the signer accepted, so changing it later does not change past evidence.

Administrators find every signature under *Settings > Technical > Security >
E-signature Evidence* (developer mode). Modules that use this one can grant
their own users read access to the evidence for their own records.

Behind a reverse proxy (nginx, a Kubernetes ingress), run Odoo with
`proxy_mode = True`. Without it every signature records the proxy's address
instead of the signer's.
