# Update 3.0.12

Added explicit WPA2/WPA3 transition-mode and WPA3 (SAE) choices to Wi-Fi QR.
Transition mode uses T:WPA; WPA3-only uses T:SAE. Phone compatibility varies.
This does not change the network security policy or force a WPA3 connection.
Reference: Android Settings WifiDppUtils.java and WifiQrCode.java:
https://android.googlesource.com/platform/packages/apps/Settings/+/refs/heads/main/src/com/android/settings/wifi/dpp/

Website and Wi-Fi QR codes now generate automatically 450 ms after editing.
Incomplete input shows a passive hint; old QR codes immediately become invalid.
The Generate QR button remains available. Clear invalidates the code and input.
No print jobs or PNG files are created automatically.

69 automated tests passed, including independent decoding of transition and SAE
QR payloads, debouncing, incomplete input and busy generation handling.
Python syntax, package manifest hashes and ZIP integrity validated.
Windows UI, phone joining and physical printing have not been tested here.
Bundled Windows runtime and icons/logo are unchanged from 3.0.11.
Extract all files and run Label_Suite_Installer.cmd. Existing settings retained.
