# Windows acceptance checks — required before deployment

1. Build with a verified clean x64 3.14.10 runtime and Tcl/Tk; verify MANIFEST and
   ZIP hash. Confirm a target without a separately installed Python can start it.
2. Install as a standard user. Check shortcuts, Windows Search, icon and Installed
   Apps entry. A redirected Desktop/Start menu path must be skipped without file
   share access. Existing printer defaults/order must migrate without fallback.
3. Resize/maximize at 100%, 125%, 150% and 200% scaling. Reach every field and the
   print bar through scrolling; check Settings sizing and owner behavior.
4. Paste single name/email LF/CRLF/tab/reversed; scan original/replacement fields,
   preserve zeroes, and ensure Enter never prints. Conflicting identities must
   remain blocked even when another device field changes.
5. Print one 2 x 1 Student and Docu Cam label; confirm fonts, full text, quiet
   zones, physical barcode scanning, copies and retained inputs.
6. Check actual Brother stock and driver properties. Print a Visitor with logo,
   current date and footer; batch several names; verify each copy. Print one
   2–7 line mailing address. Unsupported paper must stop before submission.
7. Paste a Win+Shift+S image, open a local file, rotate, clear, test each paper,
   confirm aspect ratio/no cropping/printable area. UNC, mapped network and linked
   paths must be refused. Network printer queues remain usable.
8. Disconnect a saved printer. No alternate queue may be selected silently.
   Simulate an uncertain queue submission; no automatic retry is allowed.
9. Verify JSONL inventory, read-only viewer, diagnostic export, retention and
   deletion of legacy diagnostic logs. No raw names, contacts or paths may appear
   in a generated support report. Do not upload inventory to public services.
10. Run a second installer/uninstaller during setup. Test ordinary app close and
    a hung print. Updates must not kill unrelated processes or mutate an active
    app. Inject shortcut/registry errors and confirm rollback.
11. Uninstall while the app is open; verify program files/shortcuts/registration
    are removed after interpreter exit, the unique helper cache is cleaned, and
    user settings/inventory remain. Test reinstall/uninstall handoff with the
    INSTALL-ID marker; a replacement install must never be removed by old cleanup.
12. Scan the finished bundle using normal antivirus policy. Record real detection
    names/paths if any. No exclusions, security-policy bypass or false-positive
    clearance was configured or guaranteed by this migration.

## QR Generator

- Repair/Update from 3.0.9; confirm saved category order, disabled categories and
  printer defaults remain. QR Generator should append to the header and Settings.
- Enter example.com; Generate QR should normalize to https://example.com.
- Export PNG to a local path, scan the image and verify its exact URL.
- Edit the URL while generation is running; old results must not become printable.
- Reject credentialed/unsupported URLs and oversized input without persisting input.
- Reject UNC, mapped/network or linked export folders without writing files.
- Print one QR on the intended installed queue and stock; confirm orientation,
  square geometry, white quiet zone and scanning before any batch.
- Long codes must remain exportable while dense small-stock printing is blocked.
- Set a QR printer default, hide QR in Settings, reopen and re-enable it. The QR
  printer default and other category preferences must be retained.

## CSV/Excel family mailing batches (3.0.18)

- Open Mailing Address → Import / batch and load a local CSV or .xlsx.
- Check column mapping: Candidate summary uses the candidate surname; Home address
  splits multiline address, city/state/ZIP and omits empty Line 2.
- Import a workbook with multiple sheets and select the desired sheet.
- Verify The Last_Name Family, Address, optional Line 2, and City, ST ZIP in preview.
- Verify compound surnames manually and correct them in Family last name as needed.
- Check ZIP codes beginning with zero and a ZIP+4.
- Exclude a row, correct an incomplete row, and navigate previews without losing edits.
- Print a small included batch once; verify copies count, order, roll and portrait
  rotation. Do not retry an uncertain job until checking the Windows queue/output.
- Confirm that address/name data is absent from diagnostics and cleared on app exit.
- Confirm macros, formulas and external file/worksheet links are never executed.

## QR purpose and date (3.0.19)
Test Website and Wi-Fi QR labels on all available stock sizes. Enter a purpose and edit the date; confirm both appear in preview and print, and scan the printed code. Blank either field and verify omission. Invalid dates, control characters and overlong text must block printing with an explanation. Check long captions request shorter text when necessary. Save PNG should remain QR-only. Confirm captions are absent from settings and exported diagnostics.

## Automatic updater (3.0.20)
Install 3.0.20, publish a newer full release, and select Update and restart. Verify download/verification while open, closure before replacement, no UAC or installer window, and reopening with the new version. Check Suite+Publisher component preservation and printer settings. Test download failure, active printing, a locked target file and failed restart; confirm actionable errors and recovery/rollback. An older client requires a one-time manual repair to gain this flow.

## 3.0.23 acceptance
1. Open QR Generator → Layout editor. Use one Website QR; enter purpose/date, drag code and text, resize, align, reset. Check the final preview matches printed output without editing outlines.
2. Enable two QR codes; use different URLs or Website + Wi-Fi. Scan both printed codes, including Unicode and escaped Wi-Fi values. Check small-stock density errors and larger stock. Overlap text with a QR and confirm Use this label is blocked until corrected.
3. Save a layout; inspect that JSON contains only geometry, stock and count. Reload with empty content and re-enter details. Test invalid/oversize JSON, UNC/mapped drives and symlink targets. Save PNG should contain the complete designer label. Standard fields should return to single-code mode.
4. Import a known Candidate summary / Home address CSV/XLSX. Verify direct import without matching prompts, correct first and family names, full table addresses and no bottom instructions. Use Column options for manual mapping and alternate worksheets. Review missing rows and edit City/State/ZIP.
5. With a ready label and empty printer queue, click Select printer…. Refresh, select a queue and Use printer. Confirm nothing prints until Print labels is clicked. Verify missing/invalid label fields still prevent submission. Test first-selection default persistence and existing defaults.
6. From a client at 3.0.20 or newer, download this or a newer full release. Verify progress/log window appears during applying, success reopens the suite and failure remains visible. No UAC or interactive component prompts should appear. Test rollback, locked files and failed restart.

## 3.0.24 inline QR acceptance (supersedes modal QR steps)
1. Open QR Generator; confirm all editing is in the main window, with no designer dialog or Apply step. Switch Website/Wi-Fi in both tabs and verify only relevant inputs show. Open networks hide Password; secured modes restore it.
2. Type a URL; confirm a code appears automatically. Select two QR codes, leave QR 2 blank, and verify QR 1 remains visible while printing is blocked. Complete QR 2 with independent Wi-Fi details; confirm automatic live preview, print and scan both.
3. Edit QR 1 again while QR 2 is complete. Confirm QR 2 remains visible, QR 1 refreshes, and stale code cannot print while generation is pending. Test invalid dates, long titles and dense inputs.
4. Move codes, purpose and dates inside the main preview; resize, align and reset. Check invalid overlaps remain visible for editing but cannot print. Verify final preview/PNG/physical output match and outlines do not print.
5. Save/load layouts underneath the preview, including a 3.0.23 template. Confirm no QR content, purpose, dates or Wi-Fi credentials are stored in JSON. Test category switching, small screens and high DPI. QR legends should be absent; required-input errors should remain.

## 3.0.25 acceptance
- Reveal and hide Wi-Fi passwords on each QR. Switch QR, type, security and category; verify remasking. Open networks must still hide Password controls. Clear must remask. No credentials may appear in saved layout JSON or diagnostics.
- Enter Date values 1010, Fall semester, 12/07/2026 and blank. Confirm the input is preserved and the preview/PNG/print show it if present. Overlong/control text should be rejected for printing; the other valid caption and QR must remain visible in partial preview.
- Switch all category and mode selection buttons. Confirm selected green / unselected white, correct content, keyboard activation, and saved inputs retained. Mailing modes must be buttons beside its heading; Settings sections must wrap cleanly on small windows.
- Confirm blank optional caption guides stay hidden unless selected. Select Code / Purpose / Date, drag and resize in preview, then print and scan on Windows. Layout compatibility with 3.0.23/24 must remain.

## 3.0.26 layout acceptance
- Check navy category navigation; active sub-option text and borders green on white. Verify SSID/Hidden network and Password/Show password share heading rows.
- On 2 x 1 stock, enlarge and shrink the window and check guide corners align with the bitmap. Move both codes and captions; pointer positions must match the item positions. Export and print must match the content inside the guides.
- Create different Website/Wi-Fi codes. Verify both fill their squares and scan successfully on each stock. Blue/amber guides must not print. Test long payloads and minimum density errors.
- Intentionally overlap captions; select the hidden item via the item picker, use arrow nudges to separate, and confirm strict printing remains blocked until overlap is resolved. Move QR group should preserve relative positions, stop at bounds and leave the other group alone.
- Change Purpose/Date Font (pt), A−/A+, and Box sizes independently. Too-large text must show an error instead of silently shrinking. Save/load font sizes, load an old layout, Auto arrange and Undo geometry/typography. Verify no credentials are included in template JSON.

## 3.0.27 audit remediation acceptance
1. Install and Repair/Update with Publisher unchecked, preserve per-user settings and existing components, then use Run Label Suite. Verify no UAC request and correct window sizing.
2. Paste normal Win+Shift+S shipping images; test malformed CF_DIB allocations in a controlled test process. Confirm rejection without native crashes or out-of-bounds reads.
3. Remove from profile paths containing spaces, &, parentheses, percent and exclamation marks; confirm no unintended command execution and helper cleanup. Check update/removal/cached process locking and recovery under concurrent launches.
4. Import a workbook with an empty first sheet and valid later data. Choose the later sheet and print valid labels. Excessive XML depth/elements must yield a fixed import-limit message, preserving the running app and prior batch.
5. Update using a valid GitHub release; confirm visible progress and restart. Tamper with an extracted package before handoff and confirm launch is blocked. Inject restart and logging failures; the Needs attention result must remain visible.
6. Create aged managed caches plus a retained recovery copy, recent cache, leased helper and unknown folders. Confirm only eligible inactive owned caches are removed. Confirm settings, inventory, credentials and the current runtime are untouched.
7. Corrupt one diagnostic/inventory JSONL record and include an oversized line; valid entries and support export must still work. Verify redaction and absence of raw credentials/label text.
8. Launch Publisher with and without an available icon; both paths must have the intended geometry/minimum size. Windows Credential Manager and actual publish permissions still require local validation.

## 3.0.28 checks
- Select Updates in Settings: check starts automatically, the status distinguishes current/newer/error, and exactly one Update action appears. Reselect to retry; switching sections/closing Settings during a request must not cause a stale dialog or install. Verify download/progress/verified handoff/restart and recovery under Help & diagnostics.
- Test Install, Repair/Update and Remove while another setup owns the lock. Waiting must be visible, timeout must say Needs attention, and no files may be replaced. Test an older 3.0.27 app holding its maintenance lock; close it before retrying. New maintenance must not block setup through the global setup lock.
- Update Publisher, publish a new version to a controlled repository, and verify default-branch source files/README and release tag target. Verify full installer checksum/download, no runtime in repository source, icons present, no token in source and no workflow changes. Test protected branches, concurrent commits, existing tag/draft and failed asset upload. Confirm no force-push or false success.

## 3.0.29 settings acceptance
1. Drag category rows up and down, including disabled rows. Verify displayed order and navigation match after Save/restart; Cancel must discard pending changes. Test Move up/down and Alt+Up/Down. Space and Enable/Disable must operate on the selected row; the last enabled row must remain enabled.
2. Disable Docu Cam, reorder it, save and restart; its default printer must remain. Re-enable it and confirm its new position. Verify hiding the current category selects the first enabled category.
3. Change QR stock and Shipping paper independently, restart, and verify both last selections. Load a QR layout with different stock and verify that size is remembered. Save Categories/Default printers afterward and confirm neither stock resets.
4. With a read-only settings location, changing a stock must affect the session and warn that it could not be saved. Existing persisted values must remain intact.
5. Confirm no URLs, SSIDs, Wi-Fi passwords or mailing contents appear in the stocks settings map. The separate preview-only QR control proposal must not be confused with this release's native controls.
