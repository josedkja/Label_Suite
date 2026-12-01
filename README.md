# Label Suite

**Version 3.0.8 · Windows 10/11 x64 · Python/Tkinter · Offline label printing**

Label Suite brings Student Device, Docu Cam, Shipping Label, Visitor and Mailing
Address printing into one application. DKJA is an internal organization identifier;
the displayed product name is Label Suite.

## Complete delivery contents

This download includes the complete project source and the full offline Windows
installer at `Releases/Label-Suite-3.0.8-Full-Windows-x64.zip`. Copy the contents
of Label_Suite into your repository folder. Source files are ready to commit.
Releases is deliberately ignored by Git; attach its full installer ZIP to the
GitHub release v3.0.8 instead. Keep that ZIP intact when uploading the release.
To install locally, extract the inner full installer ZIP and run its root CMD.
The source repository CMD alone cannot install without a bundled Runtime.

## Install the application

Get **Label-Suite-3.0.8-Full-Windows-x64.zip** from this repository's
[Releases](https://github.com/josedkja/Label_Suite/releases). The maintainer must
attach that full installer ZIP; GitHub's automatic Source code download is not
an installer. Release availability is not verified by this source package.

1. Extract the entire full installer ZIP to a local drive.
2. Keep `Label_Suite_Installer.cmd` beside its `Application` folder.
3. Run `Label_Suite_Installer.cmd` and choose **Install**, **Repair/Update**, or **Remove**.
4. Open **Label Suite** from the desktop or Windows Search.

The full package includes a private Python 3.14.10 runtime and Tcl/Tk. End-user PCs
need no separate Python installation, pip, network download or administrator
approval requested by this installer. Printer drivers must already be installed.
Installation uses `%LOCALAPPDATA%\Programs\DKJA\Label Suite` and current-user
shortcuts/Installed Apps registration. School policy may independently restrict
execution. Do not disable security controls to run the application.

Setup has a progress bar, live log, local Save log export, and a result panel:
**green Successful**, **yellow Needs attention**, **red Failed**. Repair/Update
closes the installed application before staging and replacing files. It waits for
a graceful exit; it does not forcibly terminate unrelated Python applications.
The CMD launcher exits after starting the graphical installer.

## Features

| Label | Input and behavior |
| --- | --- |
| Student Device | Separate or combined name/email paste, scanner navigation, broken/missing original SN/TAG, replacement SN/TAG, inferred grade, synchronized copy/paste editor, preview and copies. |
| Docu Cam | Serial Code 128 barcode and location text, retained inputs, local JSONL print inventory and viewer. |
| Shipping Label | Explicit clipboard screenshot paste or local image import, rotation, preview, paper size and per-category printer selection. |
| Visitor | Multiple names, selected preview, school branding/date/footer, copies per name. |
| Mailing Address | Address paste and an editable label with two to seven lines. |

All five category buttons sit at the top right, with light borders and selected
highlight. Settings controls category order and installed printer defaults.
The Student Device page uses paired SN/TAG fields, a flexible paste editor and a
right-hand preview without an outer page scrollbar. Long text can scroll inside
its own editor. Other pages retain scrolling where required.

Student emails must contain one supported graduation year to infer grade. The
printed Student label uses replacement SN/TAG; original broken/missing details
remain in editable text. The UI lists missing/invalid information and includes
**Check required info**. Student/Docu Cam labels use true 1-bit black/white output
to avoid gray-background halftoning. Physical output must still be checked.

## Complete source and project organization

| Path | Contents |
| --- | --- |
| `Label_Suite_Installer.cmd` | Full-release launcher; requires the bundled runtime. |
| `Application/label_suite/app.py` | Main UI, category navigation, input synchronization, preview/print controller and Settings. |
| `Application/label_suite/model.py` | Identity/address parsing and Student label validation. |
| `Application/label_suite/render.py` | Fixed-size labels and Code 128 barcode generation. |
| `Application/label_suite/windows.py` | Native Windows clipboard, image, GDI and installed printer interfaces. |
| `Application/label_suite/security.py` | Local path policy, settings, redacted diagnostics and JSONL inventory. |
| `Application/label_suite/setup.py`, `deployment.py` | Per-user setup, uninstall, file transaction and rollback. |
| `Application/label_suite/app_shutdown.py` | Targeted graceful Windows close requests and exit verification. |
| `Application/label_suite/installer_ui.py` | Setup actions, progress/log and colored result panel. |
| `Application/*.pyw` | Application, setup, uninstall and cleanup entry points. |
| `Application/Media/` | Intentional organizational artwork and application icons. |
| `Application/Tools/` | Bundle builder, launcher template and runtime verification tools. |
| `Application/Tests/` | 43 automated core, controller, integrity and setup tests. |
| `Application/Docs/` | Build, validation, Windows acceptance, security fixes and runtime provenance. |
| `CHANGELOG.md`, `SECURITY.md` | Version history and security/privacy boundaries. |

The application's own source is complete and readable. The vendor Runtime is
intentionally excluded from Git; build instructions and provenance are included.
There are no third-party Python dependencies. No PowerShell or VBS is used.
No GitHub updater, telemetry, API keys or internet client is included.

## Development and builds

Run core tests from the repository root:

```text
python -B -m unittest discover -s Application/Tests -v
```

On a Windows build PC with a clean official x64 Python 3.14.10 and Tcl/Tk:

```text
python Application/Tools/build_bundle.py --runtime C:\TrustedPython314 --output C:\Builds\Label-Suite-3.0.8-Full-Windows-x64.zip
```

See [build instructions](Application/Docs/BUILD-WINDOWS.md),
[runtime provenance](Application/Docs/RUNTIME-PROVENANCE.json),
[validation](Application/Docs/VALIDATION.md) and
[Windows acceptance checklist](Application/Docs/WINDOWS-ACCEPTANCE.md).
Increment the version for software changes, update documentation and build a new
full ZIP; do not reuse a published installer filename for different bytes.
Manifests are generated from final staged bytes, not checked into this repository.

## Data, privacy and security

Settings and inventory stay under `%LOCALAPPDATA%\DKJALabelSuite`. Diagnostics
use redacted event codes; operational inventory can contain device serials,
locations and printer queue names. Uninstall retains settings and print inventory.
Clipboard and Windows print spool retention are Windows/driver boundaries.
Network file paths are blocked; installed network printer queues are allowed.
See [SECURITY.md](SECURITY.md). Do not publish real label samples, logs or student
information in issues. Existing repository history was not inspected by this
package preparation; replacing current files does not remove past disclosures.

## Validation and licensing

43 automated tests pass in the available Linux environment. Windows native UI,
installer/process coordination, clipboard, printer drivers and physical stock
require acceptance on Windows. No antivirus certification is claimed.

No open-source license for the application source/artwork has been selected.
Public hosting alone does not select a license. Confirm distribution rights for
organizational artwork before sharing it outside its intended context. Full
runtime releases retain Python and Tcl/Tk vendor licenses. This repository does
not redistribute their runtime binaries.
