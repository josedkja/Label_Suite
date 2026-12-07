# Label Suite 3.0.13

When a category has no saved default, the first explicitly selected installed
printer becomes its persistent default. Later selections are temporary; change
or clear the saved value in Settings > Default printers. An unavailable saved
queue is retained rather than silently replaced. Save failures are shown and
do not claim that the new default was stored. Applies to every category.

Settings now uses Categories, Default printers, and Help & diagnostics tabs.
Each tab resizes with the window and scrolls independently. Save/Cancel stay
outside the scroll area. Initial size 820 x 640, minimum 560 x 440.
FAQ / Printer help is under Help & diagnostics.

Website auto-generation adds https:// internally to a bare domain/path,
without rewriting the input field. Explicit HTTP/HTTPS URLs remain unchanged.
Automatic QR generation, WPA2/WPA3 and WPA3 (SAE), Wi-Fi password masking,
printer FAQ, category visibility and existing label features are retained.

Validation: 73 automated tests passed. Covers first selection persistence,
nonreplacement, unavailable queue, write failure, URL normalization, Wi-Fi QR
payloads/independent decoding and existing security/deployment checks.
Application source parses; package hashes and ZIP integrity checked.
Windows GUI resizing, installed update and physical printing not tested here.
Bundled Windows runtime and media remain unchanged from 3.0.12.
Extract all files and run Label_Suite_Installer.cmd to update.
