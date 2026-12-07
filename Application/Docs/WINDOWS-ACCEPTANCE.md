# Windows acceptance — 3.0.30

Use a test Windows x64 PC with the intended Brother/Zebra drivers before broad deployment.

1. Install/Repair/Update/Remove and Run: confirm per-user installation, no requested UAC, early graceful app closure, visible progress/results and no leftover console. Publisher starts unchecked but an existing installed Publisher is retained by repair.
2. Setup contention: open competing setup windows and verify visible waiting, bounded Needs attention, and no file replacement before obtaining the setup lock. Maintenance must not hold setup while scanning/verifying caches.
3. Startup cleanup: perform an update, confirm the new version and installed-file verification, then verify old owned version caches/recovery copies disappear. Protect active helpers, newer/uncompleted downloads, user settings, printer defaults, inventory, credentials and saved layouts.
4. Failed update: inject file-copy, metadata, restart or verification failure. Keep the error visible and recovery intact. A stale successful-start marker must not authorize deletion of the pending transaction's recovery copy.
5. Settings: Categories & printers → Updates → Help & diagnostics, using large section buttons. Drag/reorder disabled and enabled rows, check green/red statuses, change printers, Save/restart and Cancel. The last category cannot be disabled. Printer and paper-size preferences must persist.
6. Scrollbars/borders: small batches and short text should have no unnecessary scrollbars. Add many rows/long text or shrink the window; scrolling must return. Switching single/batch pages must not show an enclosing notebook rectangle or lose inputs.
7. Labels: multiline Student name/email paste, manual @ typing, scan/Enter navigation, graduation year, Docu Cam barcode and retained inputs, Visitor batches, shipping screenshot/rotation/paper size, Mailing family names and multi-sheet imports. Print representative labels on both printers and confirm no dot background artifacts.
8. QR: independent Website/Wi-Fi inputs, security modes and masked/revealed passwords, free-text Date, drag/selection/box/font controls, overlap protection, template load/save, layout stock restoration and PNG/physical scan. The newer arrow-pad/six-alignment proposal is still preview-only.
9. Diagnostics: legacy Logs/*.log removed; current bounded support export skips malformed/oversized records and contains no pasted label data or credentials. Docu Cam inventory is retained separately.
10. Updates/Publisher: section-open check, up-to-date/newer/error statuses, single Update action, cancellation on closed Settings and verified restart. In a controlled repository test Publisher commits managed source/README/icons without Runtime, preserves workflows/unrelated files, respects protected branches/concurrent edits and verifies uploaded assets. Failures must not report publication success.
11. Native safety: controlled malformed clipboard masks and XML amplification tests must reject input without unsafe reads or unbounded growth. Test uninstall helper paths containing spaces, &, parentheses, percent and exclamation marks without unintended command execution.

Release acceptance is incomplete until these checks are performed on Windows and physical output is reviewed.
