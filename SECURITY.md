# Security and privacy

## Intended boundaries

- Windows 10/11 x64; current-user install and HKCU uninstall registration.
- No requested elevation, PowerShell, VBS, scheduled task or service.
- No internet/update client, telemetry, credentials or API integrations.
- Network file paths, mapped network drives and linked/reparse paths are blocked.
- Installed network printer queues are permitted through Windows printing APIs.
- SHA-256 manifests detect changed package bytes; they are not digital signatures.
- Updates are manual full-package installations. Deployment retains a transactional
  previous folder during file/metadata replacement and attempts rollback on failure.
- Graceful app closure targets the installed private runtime and named app event.
  Busy/blocked applications cause setup to stop, not broad process termination.

## Local data

Settings: `%LOCALAPPDATA%\DKJALabelSuite\PrinterDefaults.json`.
Diagnostics: `Diagnostics` below the same folder, with event codes and bounded
retention, not raw label text or exception strings. Operational Docu Cam inventory
is JSONL and can contain device serials, locations and queue names. It is excluded
from safe diagnostic exports. Uninstall deliberately retains settings/inventory.
Printer drivers, spool files, clipboard history, screenshots and OS backups can
retain label content outside the application's own diagnostic policy.

## Reporting

Contact the repository owner privately through your established channel before
posting an exploitable security issue. No reporting email or private advisory
service is assumed configured. Reports should include version, general failure
stage and redacted event codes, with synthetic examples only. Do not post student
names/emails, real device identifiers, local account paths, credentials or raw logs.

## Validation limits

See Application/Docs/SECURITY-FIXES.md and VALIDATION.md. Automated tests cover core
logic and modeled failure cases, not every Windows/driver interaction. No blanket
security, runtime-correctness or antivirus guarantee is made. School policy and
endpoint protection may restrict execution independently of application elevation.
This source delivery does not audit or rewrite existing GitHub commit history.
Organizational logos are intentional branding and not evidence of anonymization.
