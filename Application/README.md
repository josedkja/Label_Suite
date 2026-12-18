# Label Suite user guide

Download the full Windows x64 asset from [Releases](https://github.com/josedkja/Label_Suite/releases/latest), extract all files and run `Label_Suite_Installer.cmd`. The repository source archive omits the runtime.

## Features implemented

Choose a category, select the matching stock and printer, then check the preview before printing.

- Student Device: separate/scanned fields, combined name/email paste, synchronized text and print preview.
- Docu Cam: serial barcode and location, local inventory of serials, timestamps and copy counts only.
- Mailing Address: single labels or local CSV/XLSX batches, automatic recognized-column matching, worksheet choice, family names, editable addresses and batch printing.
- Visitor: individual/batch names and label preview.
- Shipping Label: paste a screenshot or open a local image; rotation and remembered paper size.
- QR Generator: one/two independent Website, Wi-Fi or Text codes, purpose/free-text Date, show/hide password, draggable layout, explicit item selection, box/font controls, group movement and saved geometry templates. QR size is remembered.
- Label Designer: independent text/image objects, multiple common label formats, canvas resizing, layering, Undo, complete saved layouts and live preview.

## Saved content

Label Designer saves the complete design, including text and images. QR templates save geometry, fonts, stock and code count. Use generic designs for everyday tasks. Keep personal information out of reusable files.

QR URLs are never fetched. Wi-Fi credentials are encoded into exported/printed QR codes and remain readable by anyone with those codes. They are not stored in geometry templates or diagnostics. Layout templates save only geometry, fonts, paper size and QR count.

## Settings

**Categories & printers** combines category order, visibility and printer defaults. Drag rows to reorder, select a row to toggle Enabled/Disabled and choose its printer. Enabled rows are green; disabled rows red. Save applies the draft, Cancel discards it. At least one category stays enabled. Default label size is saved per category; Label Designer supports 2×1, 3.4×2.3 and 4×6 inches. Select Label Designer to set a printer independently for 2×1, 3.4×2.3 and 4×6. Each size can use its own installed queue, inherit the category default, or start with manual selection. Changing size—including loading a differently sized layout or undoing a size change—selects that size's saved printer. The first printer chosen for an unset size is saved; later temporary choices do not overwrite an existing default. An unavailable saved queue leaves the selector empty so you can choose an installed printer.

Shipping Label, QR Generator and Label Designer also keep their in-category size selectors synchronized with Settings. Supported standard label stocks are 2 x 1 in, 3.4 x 2.3 in, 4 x 6 in and Printer default; Shipping Label offers 4 x 6 in, Letter, A4 and Printer default.

**Updates** checks when opened and offers one Update action when a newer published stable release is available. It downloads/verifies, closes the suite, shows installation progress and reopens. Unsaved label entries are cleared.

**Help & diagnostics** is the last section. It provides FAQ, current print-debug logs, redacted support export and uninstall. Modern diagnostics are bounded and retained for up to seven days; old legacy logs are removed automatically.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Printer list is empty | Confirm that Windows has the queue installed. Recheck the saved printer for this size under **Categories & printers**. |
| Brother reports a media mismatch | Match the loaded roll and driver stock. For 2.3 × 3.4 inch media, check the landscape 3.4 × 2.3 inch layout and the selected Windows port. |
| Design prints sideways | **Rotate preview** changes the view only. Rotate the selected object to change the printed design. |
| A 2 × 1 label is clipped | Check the driver size, resolution and hardware margins. Move content away from the edges and print one sample. |
| Update fails | Close Printer Kit, reopen **Updates** and check the [recovery guide](Docs/GITHUB-UPDATES.md) before removing files. |

## Printer Kit and Publisher

Open **Settings → Printer Kit** to export checked queues or install from a trusted private export. Exports are saved under your own Windows account. Only installing checked printers requests elevation and needs the matching [IT-provisioned Program Files helper](label_suite/printer_kit/Guide.txt). An export summary describes the files bundled on the source PC. Check the destination PC during installation.

**Settings → Publisher** is installed with Label Suite. Only maintainers who set up a repository-scoped token and publishing password can publish. Setup and saving settings never publish a release.

## Version-file cleanup

Recovery files are temporary protection during installation, not a permanent version archive. Once the new installed application starts and passes full file verification, managed old recovery copies, completed update packages and verified previous-version folders are removed. In-use runtimes and newer/uncompleted downloads are protected. Failed/unverified installations retain recovery. Locked cleanup targets are retried later. User-downloaded ZIPs outside managed application folders are not deleted.

Saved designs are stored in %LOCALAPPDATA%\DKJALabelSuite\UserFiles\Layouts outside the installed software. Existing same-name files take precedence during migration. Uninstall does not revoke publishing tokens or erase historical inventory.

## Guides

- [Printer Kit](label_suite/printer_kit/Guide.txt) · [Designer](Docs/LABEL-DESIGNER.md) · [Mailing lists](Docs/MAILING-IMPORT.md)
- [Updates](Docs/GITHUB-UPDATES.md) · [Publisher setup](Maintainer/Docs/README.md) · [Publishing](Docs/PUBLISHER-SOURCE-UPDATES.md)
- [Windows builds](Docs/BUILD-WINDOWS.md) · [Validation](Docs/VALIDATION.md) · [Windows acceptance](Docs/WINDOWS-ACCEPTANCE.md)
- [Runtime inventory](Docs/RUNTIME-PROVENANCE.json) · [QR encoder license](Docs/ThirdParty/QR-ENCODER-LICENSE.txt)
