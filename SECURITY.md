# Security

Do not post tokens, passwords, student names, addresses or screenshots containing private data in public issues. Report security findings privately to the repository owner. No dedicated external security contact is configured by this package.

Per-user setup does not request elevation. File operations reject network/linked paths; installed network printers are allowed. GitHub access is limited to explicit updater/Publisher actions. QR contents are not fetched. Docu Cam serials, copy counts and timestamps remain local. Printer Kit activity is not logged to disk. Printer exports contain private configuration and must stay outside source and releases.

Use expiring fine-grained tokens limited to this repository with Contents read/write. Protect the maintainer account with MFA and follow repository branch protections. The Publisher does not change GitHub Actions workflows or bypass protection. Checksums provide integrity, not independent publisher signing. Complete Windows validation and dependency/security review before deployment.

See [audit remediation](Application/Docs/AUDIT-FIXES-3.0.27.md).
