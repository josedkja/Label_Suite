# Label Suite 3.0.11

Wi-Fi QR codes and Settings FAQ. No extra runtime, package installation,
network request or credentials storage added. Original bundled Windows x64
Python/Tcl/Tk runtime and media are preserved byte-for-byte from 3.0.10.

Validation: 65 unittest tests passed on Linux, including independent libzbar
QR decoding of Wi-Fi payloads (Unicode, hidden network and escaped punctuation),
URL regression, PNG/thermal labels, persistence, deployment and manifest logic.
All application Python source parsed successfully. Manifest regenerated and all
hashes checked; ZIP integrity checked. Windows-native GUI, update execution,
phone joining and physical printing were not tested in this environment.

Acceptance: switch Website/Wi-Fi, test hidden/open/protected test networks,
change a field after generation and confirm stale code is disabled, Clear,
Show password, save/scan PNG and print a sample. Open Settings FAQ, scroll and
close; verify Settings remains usable. Check existing categories and defaults.
