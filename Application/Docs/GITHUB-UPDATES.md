# GitHub publishing, installed updates and recovery — 3.0.15

Repository: https://github.com/josedkja/Label_Suite

## First setup

1. Install the current full 3.0.16 ZIP directly using the existing root
   CMD → Repair/Update. Version 3.0.14 has no updater button and cannot bootstrap
   this feature automatically. No intermediate release is needed.
2. Upload the supplied GitHub source contents to the repository root on a review
   branch. Include `.github/workflows/release.yml`, Application, root README,
   `.gitignore` and `.gitattributes`. Do not upload only the source ZIP.
3. Review and merge. On GitHub open Actions → Build and publish Label Suite →
   Run workflow. The workflow must exist on the default branch for the manual
   action to be listed. Source publication is performed by the repository owner.
4. Leave Publish unchecked for the first run. GitHub builds/tests the Windows
   package and creates a draft release with the full ZIP and SHA256SUMS.txt.
5. Test the full Windows ZIP, review the draft, then publish it as a stable release.
   Drafts/prereleases are deliberately invisible to the installed updater.

The workflow requests `contents: write` only for its manual release job. It uses
GitHub's temporary job token; do not paste personal tokens into source, Label Suite,
workflow files, diagnostics or screenshots. Organization Actions policies may
require owner/admin configuration on GitHub. This does not introduce administrator
elevation into Windows setup. No remote change was made in the preparation session.

## Build and publish future versions

Increment VERSION in Application/label_suite/__init__.py, update the change docs,
commit/push the intended code, and run the same workflow. The builder, publisher,
manifest, UI and Installed Apps registration read that version. Existing release
assets are not overwritten. A conflicting version tag or existing release stops
publication; use a fresh version number.

The workflow uses a Windows runner, SHA-pinned checkout, verified official Python
3.14.10 installer, no pip, a per-user temporary runtime and the complete source.
It materializes Tcl/Tk libraries, runs a Tk smoke check and automated tests, builds
the ZIP, and uses GitHub CLI to attach the ZIP and checksum. Shell steps use CMD;
no PowerShell/VBS script is added. This GitHub build route has not run in the
preparation environment. BUILD-PROVENANCE.json records a fresh CI runtime; the
existing RUNTIME-PROVENANCE.json is the historical offline extraction record.
The delivered offline 3.0.15 package reuses the unchanged known 3.0.14 runtime.

A published release must have a stable tag such as `v3.0.16` and exactly one asset:
`Label-Suite-3.0.16-Full-Windows-x64.zip`. GitHub's automatic Source code ZIP is
not an installer. Published releases must be readable publicly for this first
updater implementation. Private repositories are intentionally unsupported rather
than embedding access credentials on every PC.

## Updating a PC

Settings → Updates → Check for updates / Recovery → Check for updates.
For a newer stable release, choose Download update, then Install downloaded update.
The ordinary setup opens; choose Repair/Update. Printing must finish before setup
starts. Setup closes the app, verifies and saves the installed version locally,
then uses the existing transactional copy/metadata/rollback behavior. Current
printer defaults, category order/visibility, inventory and diagnostics are retained.
No label content or Wi-Fi password is transmitted to GitHub.

Checks are manual: no startup poll, service, scheduled task, background upgrade or
forced restart. No administrator elevation is requested. Downloads need Internet
access; offline printing and offline installation remain available.
GitHub sees the network request/IP and an app-version User-Agent; no user or label
payload is sent. Corporate proxies are not automatically used by this updater.
TLS uses Python/Windows trust verification. Never bypass TLS or disable antivirus
to make an update work.

## Recovery and rollback

Before replacing a verified installation, setup saves a full copy under:
`%LOCALAPPDATA%\DKJALabelSuite\Recovery\<unique-id>\Application`.
Its parent contains `Restore_Label_Suite.cmd`. Recovery uses the previous app's
own bundled runtime and installer, with manifest verification before opening it.

From the new app use Settings → Updates → Restore previous installed version.
If the app cannot start, open that local Recovery folder and run the restore CMD.
Choose Repair/Update in the previous installer. You may instead use a saved full
3.0.14 ZIP; keep that original installer during testing.

Recovery restores application files, not user data/config snapshots. Current user
settings and inventory remain; version compatibility needs checking when moving
backward. Corrupt/unverifiable installed files are not treated as a trusted recovery
copy: setup retains any earlier valid snapshot, displays Needs attention, and allows
repair. Recovery may consume space for multiple versions; folders are deliberately
not deleted automatically while an installer/runtime could still be using them.

## Validation and trust limits

Update acceptance requires HTTPS, the configured repository/tag/asset name, GitHub's
SHA-256 asset digest, exact size, bounded safe ZIP extraction, a matching final-file
manifest and a complete runtime. Downgrades and prereleases are not offered.
Checksums protect transport/integrity; they are not a separate publisher signature
and do not protect against compromise of the trusted GitHub owner/release account.
Protect that account, review source and retain known-good installers.

Mocked transport, corrupt downloads, path/ZIP attacks, recovery and process-launch
checks pass locally. Live GitHub access, the Actions build/publish run, native
Windows setup/recovery and physical printing remain unverified. Test on a controlled
Windows PC before school-wide rollout.

To test a full upgrade after manually installing 3.0.15, publish a newer version
(such as 3.0.16). Checking a published 3.0.15 from installed 3.0.15 correctly reports
no newer release. Do not change an installed version string to fake a downgrade.

References:
https://docs.github.com/en/rest/releases/assets
https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
https://cli.github.com/manual/gh_release_create
https://www.python.org/downloads/release/python-31410/

## Current UI and source publishing (3.0.28)
Open Settings → Updates to check automatically. Only Update is shown as an action in that section; reselect the Updates section to retry a check. Restore previous version is under Help & diagnostics. Up-to-date and network-error states are distinct. No network check runs merely from app startup.

Publisher can now update repository source as well as publish assets. See [Publisher source updates](PUBLISHER-SOURCE-UPDATES.md) for scope, permissions, branch-protection and partial-failure behavior. Older statements describing release-assets-only publishing apply to older Publisher versions.
