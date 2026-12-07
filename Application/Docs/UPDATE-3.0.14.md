# Label Suite 3.0.14 — Brother printing and debug logs

Print preflight now tries the actual Windows driver configuration before
requesting custom paper. Existing stock ID, orientation, dimensions and private
driver data are preserved. For a driver reporting 3.42 x 2.3 inches with a
3.4 x 2.3 requested label, no custom paper or portrait override is applied.
Stock dimensions are checked in either orientation with 0.15 inch tolerance.
Matching portrait output rotates the rendered label clockwise before printing.
A custom stock request is attempted only when unsaved driver defaults really
differ from the requested size. Explicit Print setup choices are never overridden.
Genuinely mismatched paper still blocks the job before StartDoc.

Failures now show the specific stage and safe failure reason, expected/reported
paper dimensions when available and Windows error number when available.
Uncertain submissions retain the instruction to check queue/output before retry.

Settings > Help & diagnostics > View print debug log shows the latest 200
safe diagnostic events, including stage, reason, expected/actual dimensions in
hundredths of an inch, DPI, numeric paper ID and DEVMODE sizes/orientation,
custom-stock attempt and rotation status. Refresh reloads the stored records.
Export redacted diagnostics includes numeric print measurements. Existing
seven-day retention and file-size bounds remain. Names, addresses, SSIDs,
passwords, printer names, paths, IP addresses and raw exception text are excluded.

80 automated tests pass, including simulated Brother 3.42 x 2.3 landscape,
portrait rotation, saved/unsaved mismatch, driver rejection and safe debug export.
Python syntax, package hashes and ZIP integrity verified. Windows-native GUI,
real Brother driver calls, update execution and physical output are not tested
here. The exact cause on the user's PC remains unconfirmed until this update
is tried. This addresses the custom-paper override and improves diagnosis.

Install: extract ALL files and run Label_Suite_Installer.cmd. Existing defaults,
category settings, Wi-Fi QR functionality and inventory are retained. Open
Print setup, confirm 2.3 x 3.4 stock / Landscape / 300 dpi, click OK and print
one test label. If it fails, capture the new detailed message or export diagnostics.
