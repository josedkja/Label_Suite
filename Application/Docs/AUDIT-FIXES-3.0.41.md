# Label Suite 3.0.41 — audit remediation candidate

> Historical audit record. For current release checks, see [Validation](VALIDATION.md).

Status: these source fixes passed regression tests and are included in later source candidates. Full installer pending the official Python 3.14.11 Windows x64 runtime. Do not publish a full release containing the historical 3.14.10 runtime.

- F01: reviewed source allowlist, trusted runtime hashes, complete inventory, matching launcher, source-export revalidation, identical CI/desktop publication checks.
- F03: transaction-owned failure reconciliation under the setup mutex, conservative recovery after uncertain rollback, standalone Publisher startup verification and cleanup, visible shortcut warnings.
- F04: transactional visible text/format validation with visible restoration of rejected edits; save, print and selection consume pending edits.
- F05: bounded JSON nesting, safe settings backup/default recovery with a visible notice, original corrupt file retained, valid backup preserved when saving.
- Related: updated Help navigation and removed obsolete QR button references.

F02 remains open until verified Python 3.14.11 bytes replace the historical runtime and the full installer is rebuilt and checked. Windows-native and physical-printer acceptance remain required.


---

[Application guide](../README.md)
