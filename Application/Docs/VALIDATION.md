# Release 3.0.8 validation — December 1, 2026

The complete private Windows x64 Python 3.14.10 runtime and Tcl/Tk are included.
There is no separate Python installation or runtime download on the target PC.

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
- 43 core/security/UI-controller tests passed; see Tests/test_security.py.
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
