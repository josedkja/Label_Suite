# Label Suite — Python 3.0.36

Complete Windows x64 package with Python 3.14.10, Tcl/Tk, icons, source and optional Maintainer Publisher.

## Install or update

Extract the entire ZIP to a local folder and run **Label_Suite_Installer.cmd**. Choose **Install**, **Repair/Update**, or **Remove**. Maintainer Publisher starts unchecked; existing installed components are retained during repair/update. Run Label Suite is available when installed. Setup is per-user and requests no administrator elevation. Printer drivers must already be installed.

Do not run from inside the ZIP. GitHub's generated source archive does not include Runtime and cannot install the suite.

## This release

The **2×1 Label Editor** now has a draggable text block directly in the label preview. Click the outlined text, then drag it or use arrow keys for one-label-pixel movement; Shift+arrow moves ten pixels. Text-entry arrow keys continue to edit the text normally. Dragging is clamped to the label's safe margins without cropping or resizing the text. Reset position restores centered placement. Font, bold, Auto fit and alignment controls remain available; choosing an alignment clears the manual offset.

The preview and print job use the same positioned monochrome bitmap. The blue selection guide is a canvas overlay and is never printed. Movement reuses the existing glyph rendering for responsiveness. Position stays with the open label after printing and category switches; label text and position are not written to diagnostics or persistent files.

## Features implemented

- Student Device: separate/scanned fields, combined name/email paste, synchronized text and print preview.
- Docu Cam: serial barcode and location, retained inputs and local operational inventory.
- Mailing Address: single labels or local CSV/XLSX batches, automatic recognized-column matching, worksheet choice, family names, editable addresses and batch printing.
- Visitor: individual/batch names and label preview.
- Shipping Label: paste a screenshot or open a local image; rotation and remembered paper size.
- QR Generator: one/two independent Website or Wi-Fi codes, purpose/free-text Date, show/hide password, draggable layout, explicit item selection, box/font controls, group movement and saved geometry templates. QR size is remembered.
- 2×1 Label Editor: free-form multiline text, draggable live preview, keyboard nudging, reset position, font size/bold, horizontal/vertical alignment and readable auto fit on fixed 2×1 stock.

QR URLs are never fetched. Wi-Fi credentials are encoded into exported/printed QR codes and remain readable by anyone with those codes. They are not stored in geometry templates or diagnostics. Layout templates save only geometry, fonts, paper size and QR count.

## Settings

**Categories & printers** combines category order, visibility and printer defaults. Drag rows to reorder, select a row to toggle Enabled/Disabled and choose its printer. Enabled rows are green; disabled rows red. Save applies the draft, Cancel discards it. At least one category stays enabled. Default label size is saved per category; the 2×1 Label Editor is fixed at 2×1 inches. Shipping Label and QR Generator also keep their in-category size selectors synchronized with Settings. Supported standard label stocks are 2 x 1 in, 3.4 x 2.3 in, 4 x 6 in and Printer default; Shipping Label offers 4 x 6 in, Letter, A4 and Printer default.

**Updates** checks when opened and offers one Update action when a newer published stable release is available. It downloads/verifies, closes the suite, shows installation progress and reopens. Unsaved label entries are cleared.

**Help & diagnostics** is the last section. It provides FAQ, current print-debug logs, redacted support export and uninstall. Modern diagnostics are bounded and retained for up to seven days; old legacy logs are removed automatically.

## Version-file cleanup

Recovery files are temporary protection during installation, not a permanent version archive. Once the new installed application starts and passes full file verification, managed old recovery copies, completed update packages and verified previous-version folders are removed. In-use runtimes and newer/uncompleted downloads are protected. Failed/unverified installations retain recovery. Locked cleanup targets are retried later. User-downloaded ZIPs outside managed application folders are not deleted.

Settings, print inventory, publishing credentials, exported labels and saved layouts are never cleanup targets. Uninstall retains user data and does not revoke the saved GitHub token. Before deleting the installation it copies saved layouts into the per-user RetainedLayouts folder; a later installation restores them. The installed layout folder is `%LOCALAPPDATA%\Programs\DKJA\Label Suite\Layouts\QR`. Retained copies are under `%LOCALAPPDATA%\DKJALabelSuite\RetainedLayouts\Layouts\QR`.

## Publishing

Update/install Publisher, select the full release ZIP and use Upload source & publish. It updates managed repository source/icons/documentation on the default branch and publishes a matching installer release. Runtime is excluded from repository source. Workflows and unrelated files are preserved. Branch protection and non-forced commits are respected. A later release failure can leave a source commit or draft; review the log before retrying.

## Documentation

- [Mailing import](Docs/MAILING-IMPORT.md)
- [Updates and cleanup](Docs/GITHUB-UPDATES.md)
- [Publisher](Docs/PUBLISHER-SOURCE-UPDATES.md)
- [Build instructions](Docs/BUILD-WINDOWS.md)
- [Validation](Docs/VALIDATION.md)
- [Windows acceptance](Docs/WINDOWS-ACCEPTANCE.md)
- [Audit remediation](Docs/AUDIT-FIXES-3.0.27.md)

Official runtime provenance and third-party licenses are retained under Docs. Automated tests do not replace Windows GUI, installation, credential, update and physical printer acceptance.
