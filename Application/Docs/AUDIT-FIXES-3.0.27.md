# Audit fixes — Label Suite 3.0.27

Date: December 7, 2026. Addresses the nine findings in the 3.0.26 audit. This is a remediation record, not a replacement for native Windows acceptance or an independent security certification.

| Finding | Implementation | Regression evidence |
|---|---|---|
| A01 Clipboard bounds | Known DIB header sizes, allocation/header/mask/palette checks before native reads | 40–51-byte malformed allocations cannot trigger an out-of-allocation mask read |
| A02 Cleanup quoting | Fixed command tail uses a quoted environment variable for the script path; /d /s /v:off; explicit system cmd.exe executable | Special-character profile paths are absent from executable command text; native Windows shell cases remain required |
| A03 XML amplification | Chunked XMLPullParser, at most 200,000 elements, depth 48, 32 attributes per element, bounded text/bytes; DTD/entity detection across chunk boundaries | Excessive element/depth inputs and split DTD declarations rejected; ordinary importer tests retained |
| A04 Restart status | Registered restart diagnostic event; unknown events do not throw; status updates survive logging failure | Forced failed restart with failing logger still shows Needs attention |
| A05 First worksheet | Multi-sheet workbook chooser opens before reading any worksheet rows | Empty Intro + Addresses can be selected without an eager first-sheet read |
| A06 Handoff integrity | Full package/manifest re-verification directly before subprocess launch, expected release version provided by client | Changed launcher is blocked and Popen is never called |
| A07 Cache lifecycle | Startup maintenance serialized with setup; per-cache leases held by cached entry points, read-only runtime inspection, age/ownership/UUID guards; verified legacy package adoption | Eligible caches pruned; active/leased, recent, explicitly retained, unknown folders preserved |
| A08 Publisher window | Geometry/minimum sizing outside the icon exception handler | AST regression checks both calls are outside exception handlers |
| A09 Damaged diagnostics | Bounded JSONL tail reader, object/type checks, bad/oversize records skipped; reused for inventory | Malformed, scalar, array and oversized rows do not break a valid support export |

## Cache policy
Maintenance runs after startup and every fifteen minutes while the suite remains open. Two newest managed update packages and at least one recent verified recovery package are retained, plus the recovery marker's exact previous installation and any in-use cache. Folders less than ten minutes old are not pruned. A named cache lock is held through cached installer/update/removal-helper execution; deletion holds that same lock and checks for visible native processes using the runtime. Failed locked deletions are retried on later maintenance. This is a lifecycle bound for eligible inactive caches, not permission to delete an active rollback/runtime.

Successful legacy update/recovery directories are recognized by full manifest verification before adopting them into cleanup. Unknown, modified or incomplete legacy folders and unmarked older uninstall helpers are intentionally retained. User settings, operational print logs, credentials, imported source files and exported labels are never cache cleanup targets.

## Privacy and compatibility
No actual student/address file, screenshot, publishing token or private key is included in the release. Printer defaults, category visibility/order, existing QR layout formats, inventory and saved Publisher credentials remain in their existing per-user locations. Uninstall continues to retain user data and does not revoke GitHub credentials automatically.

## Automated result

All 158 application/setup/layout/import tests and 10 Publisher tests passed (168 total). The isolated XML amplification probe that previously exhausted its additional 96 MiB headroom now stops with the bounded XML-complexity error. Package CRC, file manifest, runtime/icon consistency and Publisher package validation also pass.

## Validation limits and remaining work
Automated regressions run on Linux, including headless control simulations and native API interception; they do not prove real Windows clipboard, CMD, Credential Manager, filesystem locking, GUI sizing or physical printing behavior. Run the Windows acceptance checklist before wider deployment. No live repository permission/branch-protection changes or release publication were performed.

Immediate rehashing narrows the update handoff gap; it does not eliminate all concurrent same-user file races and is not independent release signing. GitHub account protection, limited/expiring tokens, independent signing with a trusted key/certificate and current dependency advisory checks remain deployment responsibilities. This release does not invent a signing certificate or claim third-party components were exhaustively audited.
