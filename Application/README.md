# Label Suite — Python 3.0.49

**Complete offline Windows x64 bundle: Python 3.14.11 and Tcl/Tk are included.**
Extract the entire ZIP to a local drive and run Label_Suite_Installer.cmd.
Target PCs do not need a separate Python installation. Windows native tests
and physical printer acceptance remain required.

## Features implemented

**Privacy**. Keep real student names, student email addresses, serials,
workstation names, IP addresses and printer ZIPs out of source and releases.
Use synthetic tests only. School branding and the public release destination
are intentional. Printer Kit does not write activity logs. Windows itself
manages print queues and spool jobs. Explicit printer exports contain network
configuration and driver-private settings. Keep them private. The automatic
source scan is an additional check, not a guarantee against arbitrary names
or identifiers. Always review release contents before publishing.

**3.0.49** adds Settings > Publisher on computers with both components
selected in the installer. The same publishing password, ZIP validation
and final confirmation apply in Settings and in the standalone Publisher.
Selecting Save settings never publishes a release.

**3.0.48** adds Printer Kit under Settings. Export selected printer settings
and drivers, or import a trusted ZIP. Windows prompts for elevation for
driver export and installation. Close Printer Kit before updating. The
Label Suite updater covers both tools. See label_suite/printer_kit/Guide.txt.

- Student Device: separate/scanned fields, combined name/email paste, synchronized text and print preview.
- Docu Cam: serial barcode and location, local inventory of serials, timestamps and copy counts only.
- Mailing Address: single labels or local CSV/XLSX batches, automatic recognized-column matching, worksheet choice, family names, editable addresses and batch printing.
- Visitor: individual/batch names and label preview.
- Shipping Label: paste a screenshot or open a local image; rotation and remembered paper size.
- QR Generator: one/two independent Website, Wi-Fi or Text codes, purpose/free-text Date, show/hide password, draggable layout, explicit item selection, box/font controls, group movement and saved geometry templates. QR size is remembered.
- Label Designer: independent text/image objects, multiple common label formats, canvas resizing, layering, Undo, complete saved layouts and live preview.

QR URLs are never fetched. Wi-Fi credentials are encoded into exported/printed QR codes and remain readable by anyone with those codes. They are not stored in geometry templates or diagnostics. Layout templates save only geometry, fonts, paper size and QR count.

## Settings

**Categories & printers** combines category order, visibility and printer defaults. Drag rows to reorder, select a row to toggle Enabled/Disabled and choose its printer. Enabled rows are green; disabled rows red. Save applies the draft, Cancel discards it. At least one category stays enabled. Default label size is saved per category; Label Designer supports 2×1, 3.4×2.3 and 4×6 inches. Select Label Designer to set a printer independently for 2×1, 3.4×2.3 and 4×6. Each size can use its own installed queue, inherit the category default, or start with manual selection. Changing size—including loading a differently sized layout or undoing a size change—selects that size's saved printer. The first printer chosen for an unset size is saved; later temporary choices do not overwrite an existing default. An unavailable saved queue leaves the selector empty so you can choose an installed printer.

Shipping Label, QR Generator and Label Designer also keep their in-category size selectors synchronized with Settings. Supported standard label stocks are 2 x 1 in, 3.4 x 2.3 in, 4 x 6 in and Printer default; Shipping Label offers 4 x 6 in, Letter, A4 and Printer default.

**Updates** checks when opened and offers one Update action when a newer published stable release is available. It downloads/verifies, closes the suite, shows installation progress and reopens. Unsaved label entries are cleared.

**Help & diagnostics** is the last section. It provides FAQ, current print-debug logs, redacted support export and uninstall. Modern diagnostics are bounded and retained for up to seven days; old legacy logs are removed automatically.

## Version-file cleanup

Recovery files are temporary protection during installation, not a permanent version archive. Once the new installed application starts and passes full file verification, managed old recovery copies, completed update packages and verified previous-version folders are removed. In-use runtimes and newer/uncompleted downloads are protected. Failed/unverified installations retain recovery. Locked cleanup targets are retried later. User-downloaded ZIPs outside managed application folders are not deleted.

Saved designs are stored in %LOCALAPPDATA%\DKJALabelSuite\UserFiles\Layouts outside the installed software. Existing same-name files take precedence during migration. Uninstall does not revoke publishing tokens or erase historical inventory.

## Publishing

Update/install Publisher, select the full release ZIP and use Upload source & publish. It updates managed repository source/icons/documentation on the default branch and publishes a matching installer release. Runtime is excluded from repository source. Workflows and unrelated files are preserved. Branch protection and non-forced commits are respected. A later release failure can leave a source commit or draft; review the log before retrying.

## Documentation

- [Label Designer](Docs/LABEL-DESIGNER.md)
- [Mailing import](Docs/MAILING-IMPORT.md)
- [Updates and cleanup](Docs/GITHUB-UPDATES.md)
- [Publisher](Docs/PUBLISHER-SOURCE-UPDATES.md)
- [Build instructions](Docs/BUILD-WINDOWS.md)
- [Validation](Docs/VALIDATION.md)
- [Windows acceptance](Docs/WINDOWS-ACCEPTANCE.md)
- [Audit remediation](Docs/AUDIT-FIXES-3.0.27.md)

Official runtime provenance and third-party licenses are retained under Docs. Automated tests do not replace Windows GUI, installation, credential, update and physical printer acceptance.
