# Validation and test coverage

## Windows build record for 3.0.49

The local Windows x64 builder reported Python 3.14.11 and Tcl/Tk 9.0.5. Runtime startup passed. The application suite ran 359 tests with four skips and no failures. All 18 Publisher tests passed. Publisher validated the finished ZIP before the Explorer launch failed. This check made no GitHub request.

Run the tests again for each changed build. Record any skips and complete the [Windows checklist](WINDOWS-ACCEPTANCE.md) before deployment.

## Regression coverage

2 x 1 print regressions reproduce the old printable-area shrink/offset behavior
and verify requested-size placement at 203, 300, 600 and asymmetric DPI;
physical/hardware margins; minimal whole-content translation without resizing;
nonwhite and oversized ink bounds; rejection before StartDoc; portrait rotation;
standards-compliant custom paper fields; accepted/rejected/unsupported public
scaling; batch preflight; all three Student Device/Docu Cam/Label Designer frame
sources; and numeric-only diagnostics. These use simulated Windows drivers;
replacement-printer model, configured resolution and physical output still
need confirmation. No successful printer-specific test is claimed.

Text alignment regressions cover all six buttons replacing both dropdowns,
selection highlighting, independent formatting per text box, stable object
geometry, selection and Undo, saved-layout round trips, invalid draft rejection,
busy/image guards and the same alignment values reaching preview/print rendering.

Text QR regressions cover literal Unicode and multiline content, exact
whitespace, the 2,048-byte UTF-8 limit, invalid controls/surrogates, no fetching
or process execution, independent types in each QR, mode-specific fields,
text-widget/model synchronization, live-generation invalidation, stale-result
protection, Clear/undo-buffer behavior, shared thermal rendering/PNG export,
and exclusion from settings, diagnostics and geometry-only templates.
The independent system QR reader decodes the generated text correctly; it is
used only for verification and is not a new runtime dependency.


The full Windows ZIP is checked for CRC errors, exact manifest hashes and local launcher/documentation paths. Runtime/icons are compared byte-for-byte with the previously verified bundle. Publisher validates the final full ZIP, and source generation excludes Runtime and installation state while retaining icons, code and current documentation.

Automated coverage includes local path/reparse guards, redacted diagnostics, malformed clipboard allocation reads, XML complexity/depth/entity controls, CSV/XLSX mapping, two independent QR codes and independent decoding, geometry/font templates, printing preflight, deployment rollback, setup wait behavior, per-category preferences, category drafts, updater state transitions and source publishing safeguards.

Regression coverage includes nineteen application cases and a Publisher privacy case for group alignment in landscape/portrait stocks, centering and keyboard focus isolation, named geometry-only catalogs, safe file names/size/count/link bounds, update and removal retention, recovery-package privacy, rollback, strict release manifest checks, matching the current in-memory import and red excluded rows. Widget construction checks verify the directional-pad positions and six alignment buttons. In this release the existing QR construction check also runs with layout actions grouped to the right in two rows; narrow previews wrap those actions below. Earlier coverage remains in place alongside the designer tests.

Eight new default-size checks cover legacy defaults, persistence for all categories, invalid saved sizes, independent Settings drafts, original-bitmap preservation, fitted aspect/padding and monochrome mode, identical mailing preview/preflight/lazy-batch size choices and accurate size hints.

The single-block editor tests were replaced with document and widget tests for the new multi-object designer. Coverage includes independent text formatting, normalized geometry, resizing/movement/alignment bounds, layer order, Undo and image-memory limits, complete saved-design roundtrips, PNG CRC/format/decompression bounds, rejection of external image references, local filename/link guards, legacy editor settings migration, clipboard allocation checks before reads, selected-format print submission and native text alignment flags. Headless widget tests cover Add/Paste, text insertion, image objects, drag/resize/keyboard/delete/Undo, stock changes, saved-layout actions and bounded render caching.

Content-fitting regressions cover expansion/contraction while typing, font/bold/multiline metrics, natural word wrapping, bounds on each stock, proportional image bounds, Size controls, Undo, native GDI flags/font resource release, legacy saved-layout refitting and failed-stock-change recovery.

Movement regressions check the restored arrow-pad positions and executable commands, selected-object centering without moving other objects, edge clamping, busy-state guards and Undo. Shared raster icon checks verify reference edges/centers, arrow rotations and square/dot geometry. Printer-route tests cover independent size defaults, legacy fallback, explicit manual selection, missing queues, first-selection persistence, failed writes, invalid settings, independent Settings drafts, size changes, loaded layouts and Undo without resetting temporary printer choices during unrelated edits.

Preview regressions check header Save/Load placement and removal of duplicate lower actions, lower-right Size/Undo/Clear grouping, measured row layouts at screenshot/narrow widths and scaled control sizes, late font measurements, height release after resizing, compact Designer legend visibility, restoration of other categories and safe QR transitions when the size hint is hidden. Check required info remains available when routine legends are hidden. These are headless geometry/widget checks; native Windows DPI/window rendering still needs acceptance.


The student paste tests continue to cover browser file-input placeholders without storing real student data in fixtures.

Installer regressions cover inherited installed working directories, unsafe self-replacement, transient/persistent Windows folder locks, stage-activation rollback, access-denied handling and redacted final reports. Sharing-lock behavior is simulated; native Windows execution is still required.

Existing checks cover scrollbar hide/show for grid/pack layouts, pending-install protection, startup success acknowledgement, completed-versus-newer update filtering, removal of owned inactive caches after success and removal of legacy logs without deleting modern diagnostics. The obsolete update window and legacy-log menu were removed; settings combine category/printer controls.

Native Windows GUI/DPI behavior, Treeview drag/drop, printer drivers, CMD special-character paths, Credential Manager, authenticated GitHub writes, process locking and physical print/scan remain acceptance requirements. No live repository publication was performed while creating this release. See [Windows acceptance](WINDOWS-ACCEPTANCE.md) and [audit remediation](AUDIT-FIXES-3.0.27.md).


---

[Application guide](../README.md)
