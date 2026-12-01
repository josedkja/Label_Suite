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
