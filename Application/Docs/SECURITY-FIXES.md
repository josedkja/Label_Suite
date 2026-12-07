# Audit remediation — Python migration

| Finding | Implementation | Verification / remaining work |
| --- | --- | --- |
| LS-01 identifying diagnostic logs | New diagnostics store allowlisted events, UTC time, version, phase and numeric error category only. No raw exception/source/path/printer/input transcript. Shared exports reconstruct safe fields. Seven-day/size-bounded diagnostics. | Tests confirm private path, contact and printer fragments do not appear; unrecognized error strings are excluded. Legacy detailed logs are retained separately and can be explicitly deleted in Settings. |
| LS-02 conflicting student identities | Distinct emails, conflicting names, multiple possible names and duplicate device fields fail closed. Printing remains blocked after an ambiguous identity paste until identity is resolved. | Model tests cover LF/CRLF/tabs/reversed order, repeats, multiple students, headings, grade boundaries and leading zeroes. Native UI paste still needs Windows testing. |
| LS-03 spreadsheet formulas | Raw operational inventory is JSONL, displayed in a native read-only tree; no spreadsheet CSV export is provided. | Formula-like identifiers round-trip literally. Old CSVs are not automatically opened, migrated or included in diagnostic exports. |
| LS-04 setup race / partial rollback | Setup and app locks span the complete update, including metadata. Program folder and owned shortcut/registry snapshots roll back on failure. Uninstall runs outside the target runtime and rechecks unique INSTALL-ID under the same setup lock. A newer install is preserved if it wins the handoff. | Pure filesystem/metadata transaction failure and success tests pass. Windows concurrency, locked files and registry/COM failure injection remain required. |
| LS-05 line-ending hashes | Repository attributes preserve bytes; final MANIFEST.json is generated after staging, including runtime bytes in a completed bundle. Installer verifies it before mutation and verifies staged bytes again. No embedded duplicate source snapshot. | Source package manifest byte tests run here. Complete runtime artifact is now bundled; exact-byte checks were run. Manifest is an integrity check, not a signature. |
| LS-06 example email | Synthetic names and example.com fixtures only. Previous test-address payload and old PowerShell restore archive are absent. | Release source scan verifies no old contact string or PS1/VBS artifact. |

## Preserved boundaries

No application networking or credential storage was added. Installed network
printers remain supported; Windows handles that traffic. Local file checks reject
network paths and existing reparse points. Ordinary same-user path validation is
not an adversarial filesystem sandbox or an OS firewall.

Operational inventory still intentionally contains serial, location, time and
printer. It is not a support report, is retained across uninstall, and should not
be uploaded to GitHub. Clipboard and Windows spool/driver retention cannot be
securely wiped by clearing a form. Label Suite does not claim to erase those.

The school artwork/identifiers are intentionally retained. Renaming or migrating
languages does not anonymize organizational branding. No administrator elevation,
service, autorun registration, PowerShell command or antivirus change is requested.
No application credentials were supplied or embedded.

Launch only after local extraction. The BAT blocks UNC package roots and Python
checks drive type before project module loading. As with any interpreter, Windows
loads the interpreter/entry file before Python code runs; application checks do
not sandbox the operating-system loader or arbitrary user-invoked launch paths.

## QR Generator 3.0.10

QR generation never connects to, opens or validates reachability of entered URLs.
It uses a bounded local-only encoder. Only HTTP/HTTPS URLs without credentials
are accepted; image export uses the existing local-path/reparse guards and atomic
writes. URLs and generated PNG data are not written to diagnostic events or inventory.
Clipboard history, explicit exports and Windows spool storage are separate boundaries.
The original MIT encoder and license/provenance are retained. Independent decoding
and parser/export/controller tests pass; physical Windows QR acceptance is pending.

## 3.0.15 updater exception to offline policy

Only explicit Settings update checks/downloads contact GitHub. The repository is
fixed; HTTPS, host/redirect restrictions, size/SHA-256 verification, safe ZIP paths
and exact manifests are required. No tokens or user/QR/label content are uploaded.
Local file guards, per-user setup, print-spool privacy boundaries and numeric
print-debug restrictions remain. No startup updater/service/elevation is added.
See GITHUB-UPDATES.md for trust assumptions, recovery and test limits.
