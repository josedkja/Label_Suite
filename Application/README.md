# Label Suite — Python 3.0.29

**Complete offline Windows x64 bundle: Python 3.14.10 and Tcl/Tk are included.**

1. Extract the **entire ZIP** to a local folder.
2. Run **Label_Suite_Installer.cmd**.
3. Open **Label Suite** from the desktop or Windows Search.

No separate Python installation, pip, Internet download or administrator request
is required by the suite. Windows 10/11 x64 and already-installed printer drivers
are required. Do not run files from inside the ZIP or from a network share.

The runtime was extracted from the verified official installer without executing
it. Windows UI, native installation/uninstallation and physical printing have not
been executed in this Linux environment. Follow Docs/WINDOWS-ACCEPTANCE.md on a
test PC before wider deployment. Antivirus clearance is not guaranteed.

Label Suite now uses Python's standard library, Tkinter and native Windows APIs.
There are no pip downloads or separately installed Python dependencies. The QR
encoder is vendored from the user's QR Code Maker 1.1 project with its MIT license.
There are no PowerShell scripts,
PowerShell calls, VBS launcher, custom compiled EXE, or antivirus exclusions.
A complete bundle necessarily contains the official Python executables/DLLs,
Tcl/Tk and licenses. Target PCs need no separate Python installation once that
complete bundle has been built.

## Updated in 3.0.20

Mailing Address adds Single label and Import / batch tabs. Import a local CSV or
Excel .xlsx file, choose a worksheet when needed and match columns. The provided
export layout is supported: Candidate summary supplies the candidate's surname;
multiline Home address supplies Address, optional Line 2, City, state and ZIP.
Dedicated Last_Name/Address/Line 2/City/State/ZipCode columns also map automatically.

Each row becomes:

    The Last_Name Family
    Address
    Line 2 (omitted when blank)
    City, ST ZipCode

The family heading is visually separated from the address. Review inferred
surnames, especially compound names. Edit each row, use Previous/Next to preview,
and uncheck Include this label to exclude it. Invalid included rows must be fixed
or excluded. The Print button submits ALL included labels, with the shared copies
setting applying to each label; a count confirmation appears before any job.
Duplicate source rows remain separate labels unless excluded manually.

Limits: 20 MB input, 2,000 data rows, 64 columns, bounded XML and decoded text.
Excel formulas are ignored, macros/external worksheet links are blocked, and no
Excel automation or new Python package is needed. Legacy .xls/.xlsm are not supported.
Excel text/00000 ZIP formats preserve leading zeros; four-digit US ZIP values are
padded to five digits. Source records are held in memory and never copied into
settings, inventory or diagnostics. All imported labels are preflighted before
submission and rendered one at a time to avoid storing a bitmap for every row.

The previous manual mailing editor, combined Suite/Publisher installer, shortcuts,
credentials, category defaults and Brother portrait/landscape handling are retained.
See Docs/MAILING-IMPORT.md for mapping and privacy details.

## Previous 3.0.17 changes

One installer now offers two components: Label Suite and Maintainer Publisher.
Label Suite is selected by default for a fresh PC; select Publisher on the
maintainer's PC. Install either or both. Each installed app gets its own Desktop
and Start menu shortcut; Windows Search can find each by name. One private Python
runtime is shared. No administrator elevation is requested.

Existing installed components are retained during Install/Repair/Update. To remove
one application, check it and choose Remove; the other stays installed. Removing
the last application uses the normal full uninstaller. Component selection is a
packaging preference, not an authorization boundary: GitHub publishing still needs
the Windows account's saved credential and the publishing password.

Publisher payload is excluded from Suite-only installations. No token/password
is stored in the package or copied by setup. Credentials stay in Windows
Credential Manager across repair/removal and can be deleted using Publisher's
Forget credential command. A source/recovery package without Publisher payload
cannot add that component; use this complete all-in-one release.

## Previous 3.0.16 changes

Normal full Windows release. Install directly; no intermediate version is required.
The maintainer Publisher component accepts a complete release ZIP and uploads it
to GitHub after local password unlock. Publisher is optional; Suite-only installation excludes its code. Saved credentials
are never included in installer packages. Manual Updates/recovery remain available.

## Previous 3.0.15 changes

Settings → Updates adds manual GitHub release checks, verified full-package downloads,
and previous-version recovery. Existing 3.0.14 Brother stock/orientation logic,
numeric private print diagnostics, Wi-Fi QR support, automatic QR generation,
first-selection printer defaults and category visibility are preserved.

First install 3.0.15 using the full ZIP. Future newer published full releases can
be downloaded inside Settings. Source ZIPs, drafts and prereleases are rejected.
Setup uses the current user's folder, saves a verified previous-version copy,
and requests no administrator elevation. Checks are never performed at startup.
See [GitHub updates and publishing](Docs/GITHUB-UPDATES.md) for setup, workflow,
asset naming, trust limits and offline recovery instructions.

## Updated in 3.0.14

QR Generator is a sixth category integrated from QR Code Maker 1.1. Enter a URL,
Generate QR, review it, and Save PNG or print using a per-category default queue.
It shares the suite runtime, local-file guards, header buttons, Settings order and
enable/disable controls. Old saved orders/defaults/disabled flags are preserved;
QR is appended and enabled on first upgrade.

URLs are limited to 2,048 UTF-8 bytes. HTTP/HTTPS only; missing schemes become
HTTPS. Credentials, controls, whitespace inside URLs and backslashes are rejected.
URLs are encoded locally; no network request, browser launch, telemetry or URL log
is created. PNG export is explicit and limited to writable local non-linked paths.
A four-module quiet zone and integer scaling are retained. The QR preview/export
remain available if the code is too dense for a small stock; select larger stock
to print. Nominal stock sizes: 2 x 1, 3.4 x 2.3, 4 x 6 inches, or printer default.
Scan a physical sample before batch printing; driver scaling can affect readability.
URL input, encoded data and QR images remain in memory until explicit PNG save,
clipboard retention from user paste, or submission to Windows printing.

The original encoder is under label_suite/vendor/, with its license and byte
provenance under Docs/ThirdParty/. No second app, launcher, runtime or dependency
installer is included.

## Previous 3.0.9 changes

Settings includes Enabled categories checkboxes. Uncheck a category and Save
settings to hide its header button immediately. Re-enable it later without losing
its saved printer or category order. At least one category must remain enabled.
The first enabled category opens on startup; disabling the current category
switches to the next visible category in saved order. Existing settings migrate
with all categories enabled. Hiding a category is a UI preference, not access control.

## Previous 3.0.8 changes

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
buttons and a visible version. Offline printing is retained; optional manual GitHub updates were added in 3.0.15.

The root CMD exits after launching graphical setup. Setup offers Install |
Repair/Update | Remove, with a live log, a right-side result panel, and green
Successful / yellow Needs attention / red Failed status. It requests app closure
and waits up to 30 seconds before replacing files; if still in use, setup stops
and asks you to close Label Suite and retry. Retry remains available after failure.

## Updated in 3.0.5

All enabled category buttons are visible at the top right beside the logo/title.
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
buttons and a visible version. Offline printing is retained; optional manual GitHub updates were added in 3.0.15.

The root CMD exits after launching graphical setup. Setup offers Install |
Repair/Update | Remove, with a live log, a right-side result panel, and green
Successful / yellow Needs attention / red Failed status. It requests app closure
and waits up to 30 seconds before replacing files; if still in use, setup stops
and asks you to close Label Suite and retry. Retry remains available after failure.

## Updated in 3.0.5

All enabled category buttons are visible at the top right beside the logo/title.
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
- QR Generator: locally generated HTTP/HTTPS QR codes, UTF-8/ECI, PNG export,
  four-module quiet zone, binary thermal print output and stock-density checks.
- Per-category installed printer defaults, category order, enable/disable controls, native print setup,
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

Label printing stays offline. The optional manual updater contacts the configured
GitHub repository over HTTPS; no credentials or label contents are uploaded. File paths must stay local, without UNC/mapped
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


## Update 3.0.14 — Wi-Fi QR and printer FAQ
QR Generator now has Website / Wi-Fi modes. Wi-Fi accepts exact SSID,
masked password with Show checkbox, WPA/WPA2, WEP or Open, and Hidden network.
Generate, preview, save PNG and print use the same QR engine and stock checks.
Changing input or QR type invalidates the previous code. Clear clears URL,
Wi-Fi fields, hidden flag and generated QR; passwords are masked again.
Credentials stay in memory and are excluded from settings and diagnostic logs.
Exported/printed QR codes contain credentials. Enterprise Wi-Fi is not supported.

Settings > FAQ / Printer help explains Brother roll/driver/application size
matching, orientation, and choosing the correct USB, network or Bluetooth port.
This adds guidance; it does not change printer ports, drivers or print preflight.

Extract the complete ZIP and run Label_Suite_Installer.cmd to update.
Existing settings, enabled categories, printer defaults and inventory are retained.


## Update 3.0.14
Wi-Fi security now includes WPA2/WPA3 and WPA3 (SAE). Both website and Wi-Fi
QR codes generate automatically after typing pauses. Incomplete input shows
a hint without pop-ups; printing and PNG saving remain manual.
See Docs/UPDATE-3.0.14.md for validation and compatibility notes.


## Update 3.0.14
First printer selection saves automatically when a category has no default.
Settings now has resizable, scrollable tabs and fixed Save/Cancel controls.
Bare website addresses gain https:// internally during QR auto-generation.
See Docs/UPDATE-3.0.14.md.


## Update 3.0.14
Brother printing preserves matching driver stock/orientation and supports
matching portrait stock by rotating the label. Specific print failure reasons
and a Settings > Help & diagnostics > View print debug log are included.
See Docs/UPDATE-3.0.14.md for validation and test instructions.

## QR label and date
QR Generator includes an optional Label / purpose and editable Date, initially today. Both print on the label and appear in the preview. Leave either blank to omit it. Captions do not change the encoded URL or Wi-Fi credentials. Save PNG exports the complete label layout. If a caption or dense QR cannot fit, shorten the text or select larger stock. Captions remain in memory and are not saved in settings or diagnostics.

## Automatic update handoff (3.0.20)
Settings updates download and verify a release, close the suite, apply the normal per-user transactional repair without installer prompts, and reopen it. No elevation is requested. Current printer settings, inventory and selected components are retained; unsaved label entries are discarded. Active print submissions must finish first. Failures show an alert and attempt to reopen the retained installation. Install 3.0.20 once using Repair/Update to enable this new client behavior; older clients keep their previous update flow. Downloaded releases must include silent_update.pyw. Recovery remains an explicit interactive action.

## Installer selection (3.0.21)
Maintainer Publisher starts unchecked whenever the installer opens. Select it explicitly to install or remove it. Repair/Update retains an already-installed Publisher even when unchecked. Silent client updates preserve installed components.

## Run from setup (3.0.22)
Run Label Suite is enabled when the suite is installed and its runtime and launcher exist, including after Install or Repair/Update. It is disabled during installer operations and when the suite is absent. Publisher-only installations do not enable it.

## 3.0.23 — QR designer and mailing workflow
- QR Generator: one or two independent Website/Wi-Fi QR codes, each with optional purpose and date. Drag boxes, resize, align and reset. Overlaps, out-of-bounds items and unreadably dense codes block use/printing.
- The main label preview is the editor. Save PNG exports the complete layout. Select one or two QR codes in the same screen.
- Save layout / Load layout uses local JSON geometry templates: stock, QR count, positions and sizes only. URLs, SSIDs, passwords, labels and dates are not saved. Enter contents again when reusing a layout. Network paths and linked folders are blocked. Nothing is fetched when generating a QR.
- Recognized mailing columns import automatically. Column options opens manual matching and worksheet selection. Candidate first name, Family Name and the address appear in the table. Only genuinely missing information needs correction; inferred surnames no longer receive a warning. Printed family headings are unchanged.
- Mailing fields are compact, with City / State / ZIP together; the explanatory footer is removed.
- A ready label without a selected printer offers Select printer… to open a picker. Use printer selects the queue; press Print labels separately to submit. The existing first-selection default behavior is retained.
- Automatic updates now show progress, activity log and colored results while applying the update. Successful updates reopen the suite and close the progress window; failed updates retain a visible result and log.

All GUI interaction, actual Windows restart and physical print/scan acceptance still require a Windows test PC.

## 3.0.24 — QR editor in the main window
Select 1 QR code or 2 QR codes at the top of QR Generator. QR 1 and QR 2 have independent Website/Wi-Fi inputs, purpose and date. Website displays only its URL input; Wi-Fi displays SSID, security and password, with the password hidden for Open networks. Both codes generate automatically after typing pauses; a valid code remains visible when the other is incomplete. Missing input, overlap and density errors block printing, not the partial editing preview.

Drag the outlined code, purpose or date directly in the main label preview. Resize, align, reset, Load layout and Save layout controls sit underneath it. There is no separate designer window or Apply step. The complete preview layout prints and exports as PNG. Outlines do not print. Templates from 3.0.23 remain compatible and still contain only geometry and stock, never URLs or Wi-Fi passwords. Explanatory QR legends and the redundant header subtitle are removed.

## 3.0.25 — selection buttons, password visibility and free Date text
The Date field accepts custom printable text (up to 80 characters), including 1010, a date format of your choice or a reminder; leave it blank to omit it. It is not interpreted as a calendar date. Purpose and Date validate independently, so one malformed caption does not hide the other in the partial preview. Long text must still fit its printed box.

Wi-Fi includes Show password. Passwords remask when switching QR, type or security, leaving the QR category, or clearing. Password visibility is not saved. Single QR / Two QR codes, QR 1 / QR 2, and Code / Purpose / Date use bordered selection buttons, with the current selection green. Empty optional boxes are hidden unless selected for editing.

Mailing Single label and Import / batch are buttons beside the heading. Green active selections are consistent throughout category navigation, Student Device incident selection, QR controls and Settings sections. Saved layouts, per-category printers, QR contents and batch data are preserved when switching views.

## 3.0.26 — QR layout controls and theme correction
Category navigation uses the normal navy theme again. Active sub-options (QR count, QR group/item, mailing mode and Settings sections) use white backgrounds with green text and outlines. Hidden network sits on the right of the SSID heading; Show password sits beside the Password heading.

The preview now enlarges the bitmap and editing guides together, fixing the offset seen when the editing canvas was larger than the source label. QR codes fill their boxes with crisp black/white module boundaries and a four-module quiet zone; outlines use blue for QR 1 and amber for QR 2 and never print. Codes remain black for thermal printing.

Use the item picker to select covered objects, Code/Purpose/Date buttons for the current group, and arrows for one-pixel movement. Move QR group moves its code and both captions together within label bounds. Font (pt), A− and A+ change text size independently from Box −/+. Explicit fonts do not silently shrink: reduce Font, enlarge Box or shorten text if it does not fit. Auto arrange restores non-overlapping positions while retaining font sizes. Undo restores recent geometry and typography. Layout version 2 saves font sizes; version 1 layouts remain readable. Layout files still contain no QR contents, names, dates or credentials.

## 3.0.27 — audit fixes
All nine 3.0.26 audit findings have code fixes and regression coverage. See Docs/AUDIT-FIXES-3.0.27.md for scope and remaining Windows checks.
- Clipboard headers and masks are bounds-checked before native reads.
- Uninstall helper cleanup passes its path as quoted environment data, with CMD AutoRun and delayed expansion disabled.
- Excel XML is streamed with element/depth/text limits. Multiple worksheets are selected before reading rows.
- Restart failures stay visible even if diagnostics fail; corrupted logs are skipped with bounded reads.
- Extracted update files are reverified immediately before launch, using the expected release version.
- Managed caches are pruned after startup under setup/cache locks, preserving active/recent caches and verified rollback. Recognizable legacy packages are adopted only after full verification; unknown old helpers are retained rather than guessed safe to remove.
- Publisher window geometry applies regardless of icon loading.
No PowerShell, administrator request or printer-default reset was added. Existing QR layouts and local user data remain compatible.

## 3.0.28 — simpler updates and automatic repository source publishing
Settings → Updates automatically checks when selected. It reports up to date, a newer version, or a check failure. This section has one Update action, enabled only when a newer stable release is available. Update downloads, verifies and restarts as before, with installation progress. Selecting Updates again retries a failed check. There is no startup network check. Recovery moved to Help & diagnostics → Restore previous version.

The optional Publisher's Upload source & publish action now commits the source, icons, README, CHANGELOG and SECURITY documentation to the configured repository's default branch before creating a release targeting that commit. Runtime binaries and private installation/user data are excluded from source commits. A managed-source manifest controls pruning of previously managed obsolete files; unrelated files and GitHub workflows are retained. It does not force-push or bypass branch protection. A later release upload failure can leave a source commit or draft; check the log and remote state before retrying. GitHub's built-in source archive then corresponds to the release commit. Install/update this Publisher version before using the new behavior.

Background cache maintenance now uses a separate lock from setup. Install/repair/removal displays a waiting message for setup contention and an actionable Needs attention result after a bounded wait. It no longer silently fails at the old fifteen-second lock timeout. Numeric Windows error codes are included for other setup failures, without raw private paths. Close older installer/update windows before retrying if an old process still holds the setup lock.

All 3.0.27 audit fixes, green-outline sub-options, navy category colors, printer defaults and QR layout compatibility are retained.

## 3.0.29 — combined category list and remembered stock
Settings → Categories now has one list for order and visibility. Drag a category row by its handle to reorder it. Select a row and use Enable / Disable; the last enabled category cannot be disabled. Move up / Move down and Alt+Up / Alt+Down are available without dragging. Space toggles the selected category. Save settings applies the draft; Cancel leaves the saved category list unchanged. Hidden categories retain their printer defaults and can be reordered before re-enabling.

Shipping Label and QR Generator remember their last label-size selection independently, including after app restart. Loading a QR layout also remembers its stock. Stock values are restricted to supported sizes, and older settings files use the previous defaults. Saving category/printer settings preserves remembered sizes. No QR payload, password or label text is added to saved settings.

This release updates Settings and stock persistence. The newer arrow-pad/six-alignment-button proposal remains a preview pending review and has not replaced the existing native QR controls.
