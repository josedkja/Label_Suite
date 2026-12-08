# Label Suite — Python 3.0.33

Complete Windows x64 package with Python 3.14.10, Tcl/Tk, icons, source and optional Maintainer Publisher.

## Install or update

Extract the entire ZIP to a local folder and run **Label_Suite_Installer.cmd**. Choose **Install**, **Repair/Update**, or **Remove**. Maintainer Publisher starts unchecked; existing installed components are retained during repair/update. Run Label Suite is available when installed. Setup is per-user and requests no administrator elevation. Printer drivers must already be installed.

Do not run from inside the ZIP. GitHub's generated source archive does not include Runtime and cannot install the suite.

## This release

- QR controls use an arrow pad with a center-dot button and six editor alignment icons in two rows. Click the preview item, then use arrow keys for one-pixel movement; Shift+arrow moves ten pixels. Text inputs retain their own arrow-key behavior. Group alignment translates the QR, purpose and date together within that QR's area, preserving spacing.
- Excluded mailing rows are red, including the selected row and after editing. Match columns reuses the current imported table and selected mapping; it does not ask for the source file again. It becomes available after importing and stays optional when columns match automatically.
- Named QR layouts save in the installation folder under Layouts/QR. Load layout shows the saved layouts with their sizes and QR counts, with an option to import an older local JSON layout. Repair/Update preserves saved layouts.

## Features implemented

- Student Device: separate/scanned fields, combined name/email paste, synchronized text and print preview.
- Docu Cam: serial barcode and location, retained inputs and local operational inventory.
- Mailing Address: single labels or local CSV/XLSX batches, automatic recognized-column matching, worksheet choice, family names, editable addresses and batch printing.
- Visitor: individual/batch names and label preview.
- Shipping Label: paste a screenshot or open a local image; rotation and remembered paper size.
- QR Generator: one/two independent Website or Wi-Fi codes, purpose/free-text Date, show/hide password, draggable layout, explicit item selection, box/font controls, group movement and saved geometry templates. QR size is remembered.

QR URLs are never fetched. Wi-Fi credentials are encoded into exported/printed QR codes and remain readable by anyone with those codes. They are not stored in geometry templates or diagnostics. Layout templates save only geometry, fonts, paper size and QR count.

## Settings

**Categories & printers** combines category order, visibility and printer defaults. Drag rows to reorder, select a row to toggle Enabled/Disabled and choose its printer. Enabled rows are green; disabled rows red. Save applies the draft, Cancel discards it. At least one category stays enabled. Paper-size choices are saved separately for Shipping Label and QR Generator.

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
