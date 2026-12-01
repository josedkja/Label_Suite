# Label Suite 3.0.8 — application source

This repository folder contains source, assets, tests and build tools. It does
not include Runtime or an installable manifest. For the complete offline Windows
installer, use the separately attached full ZIP in GitHub Releases.
See the repository README and Docs/BUILD-WINDOWS.md for build instructions.

## Updated in 3.0.8

Removed the default-printer text row. Student Device uses a fixed workspace
without an outer scrollbar: original and replacement SN/TAG pairs sit side by
side, with a flexible copy/paste area below and the label preview on the right.
The text editor keeps its own scrollbar for long pasted records.

## Previous 3.0.7 changes

Repair/Update requests closure through native Windows messages as well as the
existing application event. It confirms process exit before copying/replacing
files and holds the app lock throughout. It targets only this installed private
runtime; no broad Python termination or administrator approval is used.

## Previous 3.0.6 changes

Subtle one-pixel light-gray borders around all application and installer buttons. The selected
category remains navy. The version is now visible beside the main title and
matches Settings, setup, Installed Apps and the package manifest.

## Package layout

The root contains only Label_Suite_Installer.cmd and the Application folder.
Keep them together. Application contains the Python entry points, label_suite
source, Runtime, Media, Docs, Tests, Tools and Prerequisites. The installer still
uses the same per-user destination and preserves existing settings.
This 3.0.6 release retains the organized installer and adds light borders on all
buttons and a visible version. No updater or network client is included.

The root CMD exits after launching graphical setup. Setup offers Install |
Repair/Update | Remove, with a live log, a right-side result panel, and green
Successful / yellow Needs attention / red Failed status. It requests app closure
and waits up to 30 seconds before replacing files; if still in use, setup stops
and asks you to close Label Suite and retry. Retry remains available after failure.

## Updated in 3.0.5

All five category buttons are visible at the top right beside the logo/title.
Button order follows Settings and the selected category is highlighted.
Buttons wrap within the header on smaller windows; there is no category dropdown.

## Previous 3.0.4 changes

Device labels now print as true 1-bit black/white bitmaps without halftone scaling.
The header text border is removed. Missing/invalid fields appear in a checklist;
Check required info opens an alert. Existing graduation-year rules are retained.
Confirm the dotted-background correction on the physical printer.

## Previous 3.0.3 changes

Setup now offers Install/Update, Repair and Remove with a progress bar and a
timestamped activity log. Use Save log to export a local setup report. Repair
restores bundled files and shortcuts while retaining settings and inventory.
The setup window stays open after completion so you can review the result.

## Previous 3.0.2 changes

Email typing no longer erases partial addresses. The interface uses white cards,
a compact preview, responsive columns and fixed print and Settings controls.
Complete name/email pastes still split automatically.

## Package layout

The root contains only Label_Suite_Installer.cmd and the Application folder.
Keep them together. Application contains the Python entry points, label_suite
source, Runtime, Media, Docs, Tests, Tools and Prerequisites. The installer still
uses the same per-user destination and preserves existing settings.
This 3.0.6 release retains the organized installer and adds light borders on all
buttons and a visible version. No updater or network client is included.

The root CMD exits after launching graphical setup. Setup offers Install |
Repair/Update | Remove, with a live log, a right-side result panel, and green
Successful / yellow Needs attention / red Failed status. It requests app closure
and waits up to 30 seconds before replacing files; if still in use, setup stops
and asks you to close Label Suite and retry. Retry remains available after failure.

## Updated in 3.0.5

All five category buttons are visible at the top right beside the logo/title.
Button order follows Settings and the selected category is highlighted.
Buttons wrap within the header on smaller windows; there is no category dropdown.

## Previous 3.0.4 changes

Device labels now print as true 1-bit black/white bitmaps without halftone scaling.
The header text border is removed. Missing/invalid fields appear in a checklist;
Check required info opens an alert. Existing graduation-year rules are retained.
Confirm the dotted-background correction on the physical printer.

## Previous 3.0.3 changes

Setup now offers Install/Update, Repair and Remove with a progress bar and a
timestamped activity log. Use Save log to export a local setup report. Repair
restores bundled files and shortcuts while retaining settings and inventory.
The setup window stays open after completion so you can review the result.

## Previous 3.0.2 changes

Email typing no longer erases partial addresses. The interface uses white cards,
a compact preview, responsive columns and fixed print and Settings controls.
Complete name/email pastes still split automatically.

## Features implemented

- Student Device: single-student name/email splitting, synchronized field/paste
  editors, broken/missing original device and replacement SN/TAG, grade, live
  label bitmap, two-copy default, leading zeroes, scanner Enter navigation.
- Docu Cam: Code 128 serial, location text, 2 x 1 inch label, retained input,
  local JSONL inventory and read-only viewer.
- Visitor: multiple names, selected preview, school logo/date/footer and copies
  per name. Mailing: address paste and editable 2–7 line label.
- Shipping: explicit screenshot clipboard paste, validated local PNG/JPG/BMP/GIF
  image, rotation, preview and 4 x 6/Letter/A4/printer-default paper.
- Per-category installed printer defaults, category order, native print setup,
  resizable scrollable UI, labeled Settings button and approved transparent icon.
- Current-user install at `%LOCALAPPDATA%\Programs\DKJA\Label Suite`, desktop and
  Start menu shortcuts, Installed Apps registration and Settings uninstall.
- Previous 2.x printer/category settings migrate. Old operational CSVs stay local;
  new inventory uses JSONL. Old detailed diagnostic logs are not exported and can
  be deleted explicitly from Settings.

## Security changes

See [SECURITY-FIXES.md](Docs/SECURITY-FIXES.md). Diagnostics persist event codes
rather than account paths or raw exception/input text. Ambiguous identities block
printing. CSV exports were removed. Setup locks cover staging, file replacement,
shortcuts and registry changes; metadata rollback and unique installation IDs
protect update/uninstall handoffs. A final-byte manifest avoids checkout
line-ending checksum drift. Only reserved example email domains appear in tests.

The app has no Internet client. File paths must stay local, without UNC/mapped
network drives or reparse points. Installed network printer queues remain allowed.
Windows, printer drivers, spool storage and clipboard retention are separate
system boundaries. Approved organizational branding remains intentional.

## Validation status

Core/security tests run on Linux; see Docs/VALIDATION.md for the exact results.
Windows rendering, clipboard, printer drivers, shortcut COM calls, complete
installer/uninstaller and physical stock have **not** been tested here.
No antivirus approval or false-positive clearance is promised. The code is not
obfuscated and does not disable, bypass or alter antivirus controls.

Use a controlled Windows test machine before school deployment. No open-source
license for the application artwork/source has been selected; Python and Tcl/Tk
retain their vendor licenses in a built runtime bundle.
