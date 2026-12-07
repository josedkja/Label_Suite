# Label Suite Maintainer Publisher — 3.0.17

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

## Publish a normal release

1. Select the complete Label-Suite-X.Y.Z-Full-Windows-x64.zip. The full archive,
   manifest, version, runtime files and digests are checked before publishing.
2. Enter your publishing password and select Unlock & publish to GitHub.
3. Review the confirmation. The tool checks the configured repository is public
   and active, creates a draft, uploads the complete installer, verifies GitHub's
   reported SHA-256 and size, then publishes the stable release.
4. Other PCs use Settings → Updates to check for the newer release.

Existing releases or drafts are never overwritten. Increment the software version
for new bytes. If a connection fails after the draft is created, inspect that
GitHub draft before retrying. You may delete an incomplete draft yourself after
review; the tool will not delete/rewrite remote content automatically.

The tool uploads a release asset; it does not replace repository source commits.
Keep the matching GitHub source up to date separately, or use the existing GitHub
Actions source build/publish workflow. The full Windows asset includes readable
Application source; GitHub's automatically generated source ZIP follows the tag's
repository commit and is not the Windows installer.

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
