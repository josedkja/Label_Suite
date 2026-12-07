# Label Suite 3.0.30 — validation

The full Windows ZIP is checked for CRC errors, exact manifest hashes and local launcher/documentation paths. Runtime/icons are compared byte-for-byte with the previously verified bundle. Publisher validates the final full ZIP, and source generation excludes Runtime and installation state while retaining icons, code and current documentation.

Automated coverage includes local path/reparse guards, redacted diagnostics, malformed clipboard allocation reads, XML complexity/depth/entity controls, CSV/XLSX mapping, two independent QR codes and independent decoding, geometry/font templates, printing preflight, deployment rollback, setup wait behavior, per-category preferences, category drafts, updater state transitions and source publishing safeguards.

Current additions check scrollbar hide/show for grid/pack layouts, pending-install protection, startup success acknowledgement, completed-versus-newer update filtering, removal of owned inactive caches after success and removal of legacy logs without deleting modern diagnostics. The obsolete update window and legacy-log menu were removed; settings combine category/printer controls.

Native Windows GUI/DPI behavior, Treeview drag/drop, printer drivers, CMD special-character paths, Credential Manager, authenticated GitHub writes, process locking and physical print/scan remain acceptance requirements. No live repository publication was performed while creating this release. See [Windows acceptance](WINDOWS-ACCEPTANCE.md) and [audit remediation](AUDIT-FIXES-3.0.27.md).
