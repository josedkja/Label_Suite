# Release 3.0.29 validation — December 7, 2026

The complete private Windows x64 Python 3.14.10 runtime and Tcl/Tk are included.
There is no separate Python installation or runtime download on the target PC.

## Validation scope

Current release: 98 automated tests pass, including mocked updater and publishing
guards. The historical checks below describe the retained runtime and earlier
releases. No live GitHub workflow or native Windows update was executed here.

## Completed here

- Uploaded official installer SHA-256 matched the pinned Python.org checksum.
- Embedded CAB payloads decoded; extracted MSI payload hashes matched the trusted
  installer's manifest. No installer/MSI/custom action was executed.
- MSI directory/file mapping, file sizes and available MSI file hashes checked.
- Included only core, executable, standard-library and Tcl/Tk file payloads;
  no pip, launcher registration, OS path changes or Python system installation.
- All 42 included native Python binaries are AMD64. Their direct imports resolve
  to bundled files or expected Windows system DLLs. No unexpected missing direct
  native dependency was found by the static check.
- Vendor Tcl/Tk ZIP integrity checked; original libraries and licenses retained.
  Portable Tcl/Tk source directories materialized directly from those ZIPs.
- All suite Python source parses/compiles in the available interpreter.
- 62 core/security/UI-controller/QR tests passed; see Tests/test_security.py.
- Final manifest, ZIP integrity, exact archived file hashes and required runtime
  files checked. No PowerShell/VBS scripts or custom application EXE included.

## 3.0.5 layout

- Right-aligned category buttons in the header replace the dropdown.
- Selected category is highlighted; saved ordering controls button order. Buttons wrap in smaller windows.

## Previous 3.0.4 label fixes

- Remove the nested header border beside the logo.
- Both 2 x 1 device labels use non-antialiased text and pure black/white pixels.
- Printer transfer uses a true 1-bit DIB, explicit black/white palette, white row padding
  and COLORONCOLOR scaling instead of HALFTONE. Color/screenshot paths are unchanged.
- Missing-info checklist and alert cover identity, replacement fields, Docu Cam fields,
  installed printer and copies. Graduation-year rules are retained.
- Physical dotted-background correction requires Windows printer verification.

## Previous 3.0.3 installer changes

- Responsive worker-based setup with Install/Update, Repair, and Remove actions.
- Determinate file verification/copy progress, timestamped activity log, local log export.
- Removal preparation and cleanup progress windows; settings and inventory retained.
- Repair replaces application/runtime files using the existing transactional installer.
- Live setup log omits raw exceptions, personal paths and label data.

## Previous 3.0.2 changes

- Preserve incomplete email text while typing, including @ and trailing dots.
- Keep combined name/email paste splitting and reject incomplete emails at print time.
- White editor cards, compact preview, responsive stacking and fixed print/Settings controls.
- Settings supports manual printer choice and refreshing installed queues.

## 3.0.5 layout

- Right-aligned category buttons in the header replace the dropdown.
- Selected category is highlighted; saved ordering controls button order. Buttons wrap in smaller windows.

## Previous 3.0.4 label fixes

- Remove the nested header border beside the logo.
- Both 2 x 1 device labels use non-antialiased text and pure black/white pixels.
- Printer transfer uses a true 1-bit DIB, explicit black/white palette, white row padding
  and COLORONCOLOR scaling instead of HALFTONE. Color/screenshot paths are unchanged.
- Missing-info checklist and alert cover identity, replacement fields, Docu Cam fields,
  installed printer and copies. Graduation-year rules are retained.
- Physical dotted-background correction requires Windows printer verification.

## Previous 3.0.3 installer changes

- Responsive worker-based setup with Install/Update, Repair, and Remove actions.
- Determinate file verification/copy progress, timestamped activity log, local log export.
- Removal preparation and cleanup progress windows; settings and inventory retained.
- Repair replaces application/runtime files using the existing transactional installer.
- Live setup log omits raw exceptions, personal paths and label data.

## Previous 3.0.2 changes

- Preserve incomplete email text while typing, including @ and trailing dots.
- Keep combined name/email paste splitting and reject incomplete emails at print time.
- White editor cards, compact preview, responsive stacking and fixed print/Settings controls.
- Settings supports manual printer choice and refreshing installed queues.

## Not executed here

No Windows executor or Wine is available. The Windows interpreter, native UI,
clipboard, printing, COM shortcuts, install/uninstall coordination and actual
printer stock have NOT been executed or tested here. Static dependency checks
are not a runtime or antivirus certification. Run WINDOWS-ACCEPTANCE.md on a
Windows test PC before deployment. Report any actual error/detection rather than
disabling antivirus. The source and runtime bytes remain readable/unobfuscated.

## Installer diagnostic phase codes

Only numeric phases and event categories are persisted, with no account paths
or label contents. Phases: 1 package verification, 2 runtime prerequisites,
3 shortcut/registry snapshot, 4 staging copy, 5 staged-byte verification,
6 close request, 7 app-lock acquisition, 8 file swap, 9 metadata transaction.
Event-specific phase 10 denotes a skipped non-local shortcut folder; phase 30
denotes a shortcut that could not be cleaned up during uninstall.

The unused standard-library venv PowerShell activation template was excluded;
no suite functionality uses it. All native executable/DLL bytes are unchanged.

## Organized 3.0.5 installer revision

Only Label_Suite_Installer.cmd is a root file. Its quoted, relative paths target
Application; it starts pythonw and exits, leaving no background CMD process.
Setup and cleanup request app closure and acquire the app lock before file
replacement/removal. A 30-second timeout produces Needs attention and preserves
program files. Install | Repair/Update | Remove actions refresh after completion.
The right-side result panel uses text plus green/yellow/red status. Physical
Windows launcher lifetime, close behavior and layout still need acceptance testing.

## 3.0.6

All application and installer action buttons use one-pixel light-gray borders,
including subtle hover/selected border colors.
The main title shows 3.0.6. Application, setup, Windows registration and manifest
use the same VERSION constant. Bundled runtime and image assets are unchanged.
Windows visual acceptance remains required. No updater/network client is present.

## 3.0.7 shutdown

Close requests now run before staging copy. Native WM_CLOSE requests target
windows owned by the exact installed Runtime/python[w].exe path, excluding
the installer process. The named close event remains as a second channel.
Setup holds the app lock and waits for retained process handles to signal exit
before replacing files. Errors/timeouts produce Needs attention. No process is
forcibly terminated. Native Windows behavior still requires a Windows test.

## 3.0.8 layout

Removed default printer banner. Student Device has a viewport-sized body,
paired SN/TAG inputs, a flexible copy/paste panel and a right-hand preview.
Outer wheel/scroll are disabled for Student Device; other category scrolling
is retained. Long pasted text can still scroll inside its own editor. Native
Windows DPI/window-size acceptance remains required.

## 3.0.9 category visibility

Enable/disable preferences persist in existing per-user settings. Navigation and
startup filter the ordered categories; hidden defaults are retained. UI rejects
all-disabled settings; malformed stored all-disabled preferences recover to the
first ordered category. Native Windows checkbox/layout acceptance remains required.

## 3.0.10 QR integration

- Original QR encoder retained byte-for-byte from QR Code Maker 1.1. Imports and
  call sites inspected: no file/network/process operations; MIT notice preserved.
- Wrapper adds bounded HTTP/HTTPS parsing, no credentials/control characters,
  four-module quiet zone, explicit UTF-8 ECI and corrected ECI capacity selection.
- Generation occurs in a worker; stale results cannot re-enable old exports/prints.
- PNG output is lossless, without URL text metadata. Save uses local() and atomic_bytes().
- QR labels use the existing true 1-bit printer path; dense small-stock jobs are blocked.
- Legacy category ordering, disabled states and all existing printer defaults migrate;
  QR default is independent and can be disabled from Settings.
- All 62 tests pass in the available environment, including independent libzbar
  decoding of ASCII, international URLs and print-sized images. Optional system
  libzbar is used by development tests only; it is not required or bundled.
- Runtime and branding files are byte-identical to the prior full suite release.

Windows Tk/clipboard/dialog behavior, native installer/process handling and physical
QR output were not executed here. Four-module quiet zones and nominal two-pixel
minimum modules do not guarantee physical readability after printer-driver scaling.

## 3.0.15 GitHub updates

The prior 3.0.14 package was recovered and its 80-test baseline passed. Brother
printer output, QR/Wi-Fi generation and existing rendering modules are unchanged.
New tests cover release filtering, no-downgrade behavior, digest/size validation,
unsafe paths/redirects/ZIP members, cancellation, verified recovery and redacted
update errors. Live requests and Windows process calls are mocked in these tests.

The delivered runtime/media bytes match 3.0.14. Final source syntax, manifest,
launcher paths, ZIP integrity and archived file hashes are checked. The GitHub
connector is administratively disabled and direct access is blocked, so no live
repository inspection, remote write, release publication, Actions run or real
update download was performed. Windows setup/recovery and physical printing
remain acceptance tasks. GitHub checksums are integrity checks, not code signing.

## 3.0.16 maintainer release

The end-user app retains the 3.0.15 behavior with a new release version. The separate
maintainer GUI uses current-user Windows Credential Manager, password-derived
DPAPI entropy and GitHub HTTPS. Publisher credentials/code are excluded from the
normal full installer. Native Credential Manager/DPAPI and live publishing require
Windows/GitHub verification; no live token was requested or used in preparation.

The normal suite passes 98 automated tests. The separately packaged maintainer
passes 10 additional mocked/logic tests. Windows credential APIs and actual
GitHub upload/publish were not executed. Full package digests and isolation of
maintainer code from the ordinary installer were checked.

## 3.0.17 combined setup

One package contains Suite and Publisher payloads with one private runtime. A
fresh install defaults to Suite only; existing component flags survive repair.
Selected component staging regenerates an exact manifest after filtering a
previously verified source tree. Publisher payload/entry point is removed from
Suite-only stages; its saved credential is never part of staging or archives.
Desktop/Start menu shortcut entries are generated independently. Metadata rollback
includes both applications' links. Uninstall removes both owned links; component
removal can retain the other app. 105 suite/setup tests and 10 publisher tests pass.
Native Windows shortcut registration, shared-runtime process closure, optional
component UI/install/remove and credential API behavior remain unverified here.

## 3.0.18 family mailing batches

A supplied CSV was examined locally without retaining its data in test fixtures
or release files. Its four rows parse without validation issues; blank second
lines are omitted and its one nonblank second line is preserved. The candidate's
surname is used, as selected by the owner. Only counts/mapping were emitted.

Tests cover CSV quoting/multiline addresses, dedicated columns, optional Line 2,
leading-zero ZIP and ZIP+4, full-name inference/review, inline/shared Excel strings,
Excel postal formats, ignored formulas, blocked macros/DTD/external sheets, local
path guards, excluded invalid rows, and lazy/rotated print streams. The parser uses
standard-library ZIP/XML/csv only. Data and source paths are never added to diagnostic
records. Existing Brother driver stock/orientation logic is retained; rotation now
streams a page at a time. All batch layouts are checked before starting the print job.

122 suite/setup/import tests and 10 Publisher tests pass. Windows Tk mapping/edit
flows, native font fitting and physical batch labels still require acceptance.

## 3.0.19 QR purpose and date
Optional purpose (80 characters) and ISO calendar date are rendered on the same bitmap used by preview and printing. Blank fields omit their captions. Four-module quiet zones and integer module scale are preserved; too-dense codes and illegible captions block printing. Text is monochrome without font antialiasing. PNG export remains QR-only. Captions are never added to the QR payload, settings or diagnostics. Automated tests cover caption validation, all stock layouts and exact QR/quiet-zone pixels, and dense-code rejection. Native Windows text fit, GUI and physical scanning still require Windows acceptance testing.

## 3.0.20 automatic update handoff
The verified download launches a headless helper from the extracted package, then closes the client. The helper uses existing setup verification, graceful closure/wait, recovery snapshot, component preservation and transactional rollback. It reopens the installed suite only after setup returns and releases its locks. Errors show an alert and attempt to reopen the retained installation. Real GitHub download, Windows process handoff and physical client restart require Windows acceptance testing.

## 3.0.21 installer default
Publisher selection initializes to False, including on PCs with Publisher installed. The existing component-preservation and explicit removal logic is unchanged. Verify the unchecked checkbox on Windows.

## 3.0.22 installer Run button
Run Label Suite checks the installed marker, Suite component, runtime and launcher. The button is refreshed at startup and operation completion, and disabled while setup runs. Actual launch requires Windows acceptance testing.

## 3.0.23 validation
Tests cover strict bounded geometry-only templates; numeric/NaN/infinite/huge coordinate rejection; movement clamping, resize/square invariants and alignment; two independent QR payloads with exact raster placement including quiet zones; overlap/density rejection; automatic known-column mailing import and candidate first-name display; missing-printer selection without submitting a job; update progress callbacks before restart, and failure state retention. Existing security/path, importer, print pipeline, rollback, publisher, update transport and PNG/QR independent-decode tests remain.
Native Tk designer interaction, font fit, Windows printer selection, update process handoff and physical scanning are not executable in this environment and must pass Windows acceptance before deployment. No uploaded source CSV or screenshots are included in the package.

## 3.0.24 inline editor validation
Automated checks cover Website/Wi-Fi field visibility, Open-password hiding, construction inside the main window with no Toplevel, automatic generation of two independent payloads, debounced input invalidation, stale result rejection, and partial rendering with one missing code. Partial preview can show overlaps while strict printing still rejects them. All layout output uses integer QR modules and non-antialiased black text on white, marked monochrome. Bitmap caching avoids repeat rendering on unchanged coordinates/input.
Headless widget tests do not replace Windows GUI acceptance. Native drag responsiveness, DPI layout, actual type switching and physical print/scan still need Windows testing.

## 3.0.25 validation
Regression checks cover custom Date text, independent partial caption rendering, Show password and remasking without changing the secret, inline field visibility and automatic code generation. Existing geometry validation, printer selection, importer, update, rollback and publisher tests remain. Tk button styling, green selections, responsive Settings navigation and native password visibility require Windows acceptance.

## 3.0.26 layout verification
Regression checks cover enlarged preview rendering, exact fitted module boundaries and quiet zones at nonmultiple box sizes, independent libzbar decoding of fitted Website/Wi-Fi codes, font persistence and old layout migration, strict font validation, group movement preserving relative positions and other groups, and Undo restoring geometry/typography. Native preview alignment, fixed font fit and pointer interactions still require Windows acceptance. Editing guide colors do not enter exported or printed bitmaps.

## 3.0.27 audit regression validation
See AUDIT-FIXES-3.0.27.md for the finding-to-fix mapping. Added targeted coverage for all nine audit findings. Original application, printing, layout, privacy, importer, installer, rollback and Publisher tests remain. Native Windows and physical printer validation are outstanding.

## 3.0.28 checks
Added automatic section-opening/retry/up-to-date/update-available/error/cancellation and handoff tests. Added source commit/README extraction, concurrent commit protection, restricted manifest pruning and non-forced reference update tests. Setup lock contention now has visible wait and timeout regression tests; maintenance no longer acquires the setup lock. No real Windows or authenticated GitHub integration was executed. See PUBLISHER-SOURCE-UPDATES.md and WINDOWS-ACCEPTANCE.md before deployment.

3.0.28 final automated run: 166 application/setup tests and 15 Publisher/source-sync tests (181 total). These include archive-content freezing before source extraction, so source preparation cannot silently use a changed ZIP. Native Windows and authenticated GitHub validation remain outstanding.

## 3.0.29 settings checks
Added regressions for reordering a hidden category without losing visibility/printer defaults, preventing all-disabled state, draft isolation before Save, per-category stock persistence and retained values after later settings saves, safe defaults for malformed/legacy stock settings, and save-failure reporting without false persistence. Native Treeview dragging, keyboard shortcuts and restoration on Windows remain acceptance checks.
