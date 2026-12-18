# Publisher setup and credentials

This optional Windows x64 component publishes full installer ZIPs to
josedkja/Label_Suite. Select it only on the maintainer's PC. It shares Label Suite's private Python/Tcl/Tk runtime; no administrator elevation is requested.

## One-time setup on your PC

1. Extract the complete all-in-one ZIP, run Label_Suite_Installer.cmd, select Maintainer Publisher and choose Install or Repair/Update. Then open Label Suite Publisher from its Desktop/Start menu shortcut.
2. In GitHub Settings → Developer settings → Personal access tokens → Fine-grained
   tokens, create an expiring token restricted to ONLY josedkja/Label_Suite.
   Grant repository Contents: Read and write. Organization policies may require
   approval. Do not enter your GitHub account password into this tool.
3. Select Set up publishing. Paste the token locally, choose a publishing password
   of at least 12 characters, confirm it and save. Never send either secret in chat.

The token is sealed with Windows current-user DPAPI plus entropy derived from
that publishing password (PBKDF2-HMAC-SHA256, random salt, 600,000 rounds), and
stored in the current account's Windows Credential Manager. The password is not
stored or sent to GitHub. Another Windows account cannot simply use that record.
This does not defend against malware controlling your session or inspecting
process memory during an unlocked publish. Close the tool after use.

## Publish a release

Open **Settings → Publisher** or use the Publisher shortcut. Follow the [release checklist](../../Docs/PUBLISHER-SOURCE-UPDATES.md) to review the full ZIP, commit managed source and publish the installer. If an upload fails, inspect both the source commit and the draft before retrying.

## Credentials and recovery

Forget credential removes the local Windows credential; revoke its token on
GitHub separately. Forgotten publishing passwords cannot be recovered; replace
the saved credential using a new token/password. Token expiry or missing repository
permission produces a fixed error, never a printed token/HTTP response body.
There is no plaintext credential file, credential export, embedded account key,
telemetry, PowerShell/VBS or certificate-verification bypass.

Authenticated HTTPS requests are restricted to api.github.com and uploads.github.com,
with the configured repository path, and authenticated redirects are blocked.
Package paths use the suite's local drive/reparse guards. Publication logs stay
in the UI and omit passwords, tokens and local account paths.

Native Credential Manager/DPAPI, Windows GUI and live GitHub publication have not
been executed in the preparation environment. Tests use mocked native/network
boundaries. No credential was supplied and no repository/release was changed.


---

[Application guide](../../README.md)
