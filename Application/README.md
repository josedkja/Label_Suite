# Label Suite — Python 3.0.40

Complete Windows x64 package with Python 3.14.10, Tcl/Tk, icons, source and optional Maintainer Publisher.

## Install or update

Extract the entire ZIP to a local folder and run **Label_Suite_Installer.cmd**. Choose **Install**, **Repair/Update**, or **Remove**. Maintainer Publisher starts unchecked; existing installed components are retained during repair/update. Run Label Suite is available when installed. Setup is per-user and requests no administrator elevation. Printer drivers must already be installed.

Do not run from inside the ZIP. GitHub's generated source archive does not include Runtime and cannot install the suite.

## This release

**3.0.40:** Label Designer puts Layout / Save / Load at the top right of the preview. Size −/+ and Undo / Clear label sit together at the lower right. Measured control groups stay in one row when they fit and wrap compactly in smaller windows, without changing the preview card width. The Designer preview hides routine review and size/DPI legends; validation still blocks incomplete prints and Check required info explains what is missing.

Restored the Label Designer arrow pad and center button. Movement and alignment controls use equal-size icon buttons; navy blocks and blue guide lines identify each alignment action in both Label Designer and QR Generator. Label Designer now saves a separate printer for each label size in Settings → Categories & printers.

Designer selection boxes automatically fit text and image content. Text/font/bold edits refit immediately; size handles and Size −/+ scale the content. Existing saved designs refit on load.

**Label Designer** replaces the single-block 2×1 editor with a slide-style canvas. Add separate text boxes, paste text or screenshots, open local images, select objects from the canvas or list, drag and resize using handles, adjust each text box independently, duplicate/delete, change front/back order and Undo. Arrow keys move the selected object; Shift+arrow moves ten pixels. Print uses the same monochrome design frame shown in preview, without selection guides.

Formats: **2×1**, **3.4×2.3** and **4×6 inches**. Changing size preserves relative object positions where possible and refits objects within the new label. The old editor's category order, enabled state and printer default migrate to Label Designer.

Save layout stores the complete design—including text, embedded monochrome images, formatting, geometry and label size—locally under Layouts/Designer. Load layout shows named saved designs. Repair/update retains them; removal copies them to retained user data for later installation. Saved design files are excluded from Publisher source/release uploads. Unsaved designs stay only in memory.

## Features implemented

- Student Device: separate/scanned fields, combined name/email paste, synchronized text and print preview.
- Docu Cam: serial barcode and location, retained inputs and local operational inventory.
- Mailing Address: single labels or local CSV/XLSX batches, automatic recognized-column matching, worksheet choice, family names, editable addresses and batch printing.
- Visitor: individual/batch names and label preview.
- Shipping Label: paste a screenshot or open a local image; rotation and remembered paper size.
- QR Generator: one/two independent Website or Wi-Fi codes, purpose/free-text Date, show/hide password, draggable layout, explicit item selection, box/font controls, group movement and saved geometry templates. QR size is remembered.
- Label Designer: independent text/image objects, multiple common label formats, canvas resizing, layering, Undo, complete saved layouts and live preview.

QR URLs are never fetched. Wi-Fi credentials are encoded into exported/printed QR codes and remain readable by anyone with those codes. They are not stored in geometry templates or diagnostics. Layout templates save only geometry, fonts, paper size and QR count.

## Settings

**Categories & printers** combines category order, visibility and printer defaults. Drag rows to reorder, select a row to toggle Enabled/Disabled and choose its printer. Enabled rows are green; disabled rows red. Save applies the draft, Cancel discards it. At least one category stays enabled. Default label size is saved per category; Label Designer supports 2×1, 3.4×2.3 and 4×6 inches. Select Label Designer to set a printer independently for 2×1, 3.4×2.3 and 4×6. Each size can use its own installed queue, inherit the category default, or start with manual selection. Changing size—including loading a differently sized layout or undoing a size change—selects that size's saved printer. The first printer chosen for an unset size is saved; later temporary choices do not overwrite an existing default. An unavailable saved queue leaves the selector empty so you can choose an installed printer.

Shipping Label, QR Generator and Label Designer also keep their in-category size selectors synchronized with Settings. Supported standard label stocks are 2 x 1 in, 3.4 x 2.3 in, 4 x 6 in and Printer default; Shipping Label offers 4 x 6 in, Letter, A4 and Printer default.

**Updates** checks when opened and offers one Update action when a newer published stable release is available. It downloads/verifies, closes the suite, shows installation progress and reopens. Unsaved label entries are cleared.

**Help & diagnostics** is the last section. It provides FAQ, current print-debug logs, redacted support export and uninstall. Modern diagnostics are bounded and retained for up to seven days; old legacy logs are removed automatically.

## Version-file cleanup

Recovery files are temporary protection during installation, not a permanent version archive. Once the new installed application starts and passes full file verification, managed old recovery copies, completed update packages and verified previous-version folders are removed. In-use runtimes and newer/uncompleted downloads are protected. Failed/unverified installations retain recovery. Locked cleanup targets are retried later. User-downloaded ZIPs outside managed application folders are not deleted.

Settings, print inventory, publishing credentials, exported labels and saved layouts are never cleanup targets. Uninstall retains user data and does not revoke the saved GitHub token. Before deleting the installation it copies saved layouts into the per-user RetainedLayouts folder; a later installation restores them. Installed layouts are under `%LOCALAPPDATA%\Programs\DKJA\Label Suite\Layouts` in QR and Designer subfolders. Retained copies are under `%LOCALAPPDATA%\DKJALabelSuite\RetainedLayouts\Layouts`. Designer layouts contain their saved text and images; QR templates remain geometry-only.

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
