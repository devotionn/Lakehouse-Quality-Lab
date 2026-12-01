# Security

Use GitHub's private vulnerability reporting if enabled, or contact the maintainer privately before publishing sensitive details. Include the affected revision and the minimal defensive test or remediation. Do not post credentials or customer data.

The lab binds host service ports to loopback. The generated MySQL and MinIO credentials are scoped to this checkout. Plaintext service traffic and the synthetic lab administrator accounts are suitable only for this isolated environment. Delete volumes with make reset before discarding the associated .env. Only reviewed repository authors should supply SQL rule packs; they execute with the configured database identity. Run make audit to audit the pinned Python dependencies and scan project code. See docs/quality-gates.md for coverage boundaries.
