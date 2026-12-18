"""Offline help. No credentials, device discovery or system changes."""
FAQ = '''BROTHER PRINTER: LABEL SIZE MUST MATCH
Installing the driver alone does not configure the label stock. The label size selected in the application, the Brother driver's Printing Preferences, and the physical roll must agree. Check the roll's DK number, width and length, and the orientation. Use Label Suite > Print setup to review the driver settings.

Visitor and Mailing Address use a 3.4 x 2.3 inch landscape label layout. The driver may list this stock as 2.3 x 3.4 inches. Matching stock is accepted in either orientation; the label is rotated for portrait output. A different physical roll may require a different app layout; changing a driver setting cannot make the roll the correct size. A preflight error means the app did not submit a job. The app checks actual driver page dimensions, allowing small rounding differences.

BROTHER PRINTER: SELECT THE CORRECT PORT
In Windows Settings > Bluetooth & devices > Printers & scanners, select the Brother queue, open Printer properties, then Ports. The checked port must match how this printer is connected:

• USB cable: the USB virtual printer port assigned to this printer (often USB001 or USB002). Do not choose a port number blindly; it must belong to this device.
• Ethernet or Wi-Fi: the network port configured for this printer. For a Standard TCP/IP Port, verify the address is the printer's current IP address. A stale IP or a USB port will not reach the network printer.
• Bluetooth: the port/queue created for the paired Bluetooth printer, rather than a USB or unrelated network port.

Choose the same correct queue inside Label Suite, especially if Windows lists duplicate Brother queues. Port changes may require administrator rights. Label Suite does not change ports automatically.

PRINTING STILL FAILS?
Confirm the printer is online and the roll is loaded, then test from Brother software using the same queue and stock. Review Print setup in Label Suite. Check queue/output before retrying after an uncertain submission. Settings > Help & diagnostics > View print debug log shows stage, reason, requested/reported size, DPI and numeric driver values. Export redacted diagnostics includes those records. No label text, Wi-Fi credentials, queue names or IP addresses are included.

2 X 1 LABEL SIZE OR POSITION
After replacing a printer, fully close and reopen Label Suite, select its current installed queue, and use Print setup to match the physical 2 x 1 inch roll and the printer model/resolution. A 1 x 2 portrait driver layout is accepted and the image is rotated for that page. The app cannot correct a queue/driver configured for a different physical printer resolution.

Explicit 2 x 1 jobs print at the requested physical size and 100% Windows scaling. Hardware margins are accounted for; the app does not shrink the whole label to fill the printable area. Small placement adjustments keep content inside those margins. If the content is too large for the printable area, the job is blocked before submission. Review the label stock and driver settings; in Label Designer, move/reduce the text or image if necessary. Settings > Help & diagnostics > View print debug log reports numerical DPI, paper/printable sizes, hard margins, source/destination size, scale and placement shifts. It does not include label contents or printer names.

DEFAULT PRINTERS
When a category has no default, its first manually selected installed printer is saved automatically. Later selections do not replace the saved default. Change or clear defaults in Settings > Categories & printers. A saved unavailable queue is not replaced automatically.

WEBSITE QR CODES
Enter example.com without a prefix and https:// is added internally before encoding. An explicit http:// or https:// address is preserved.

TEXT QR CODES
Choose Text and type or paste the content into the Text field. Spaces, tabs and line breaks are preserved; nothing is added or fetched. Text supports Unicode up to 2,048 UTF-8 bytes. Each of two QR codes can use a different type and independent content. Text stays in memory; QR layout templates save positions and formatting only.

WI-FI QR CODES
In QR Generator choose Wi-Fi. QR codes generate automatically after a short pause in typing. Enter the exact network name and password, choose WPA/WPA2, WPA2/WPA3, WPA3 (SAE), WEP or Open, and check Hidden network if applicable. Spaces and capitalization are preserved. Open networks do not encode a password. WPA2/WPA3 is for mixed/transition networks and uses the compatible WPA QR type; the phone and access point negotiate security. It does not force WPA3. WPA3 (SAE) is for WPA3-only personal networks; scanner support varies, so test on the intended phones. Enterprise sign-in networks are not supported by this form. Scan a sample on the intended phone before making a batch; joining depends on phone support and network policy.

Passwords are masked unless Show password is selected. Clear removes the entered fields and generated code from the app view. Credentials are not saved to settings or diagnostics. Saved PNGs and printed QR codes contain the credentials and can be read by anyone with access to them.

References:
https://github.com/zxing/zxing/wiki/Barcode-Contents#wi-fi-network-config-android-ios-11
https://support.brother.com/g/b/faqend.aspx?c=us&faqid=faqp00001067_002&lang=en&prod=lpql820nwbeus
https://support.brother.com/g/b/faqend.aspx?c=us&faqid=faqp00100316_000%2F1000&lang=en&prod=lpql820nwbeus
'''
