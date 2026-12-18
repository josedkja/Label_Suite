# Build the Windows x64 release

For an existing release, download the full Windows ZIP from [Releases](https://github.com/josedkja/Label_Suite/releases/latest). To create a new release, start with clean source and verify the runtime below.

## Local release builder

If you have a version-matched Windows builder, extract it to a fresh local folder and run `BUILD-RELEASE.bat`. The builder uses its embedded source archive. Editing a separate checkout has no effect on that build.

1. Wait for the runtime startup, tests, packaging and Publisher validation to finish.
2. Find the validated `Label-Suite-X.Y.Z-Full-Windows-x64.zip` at the printed output path. Keep the builder and printer exports private.
3. If the ZIP passed validation but Explorer failed to open, run `OPEN-PUBLISHER.bat` inside the newly created `Tools/Publisher-…` folder.
4. Complete [Windows acceptance](WINDOWS-ACCEPTANCE.md) and [review the upload](PUBLISHER-SOURCE-UPDATES.md).

## Trusted runtime input

Official release: https://www.python.org/downloads/release/python-31411/

Installer: https://www.python.org/ftp/python/3.14.11/python-3.14.11-amd64.exe

SHA-256: `6151191bc5710e215e92edd214056313415330105e563c8028b78054539dabae`

Verify the installer with Tools/verify_python_installer.py. Do not substitute
a mirror, an embeddable runtime without Tk, or individual replacement DLLs.

## Maintainer Windows build

Tools/github_build.py is restricted to a Windows GitHub Actions runner. The
repository workflow must invoke that helper; no workflow is uploaded or changed
by the desktop Publisher.
It downloads only the pinned official installer, verifies its digest, installs
into a fresh temporary per-user directory without pip, tests, shortcuts or
PATH changes, materializes Tcl/Tk library files, checks Tk startup, records an
accurate runtime inventory, runs both test suites, and builds the full ZIP.


For a local build, use a clean Windows build folder and the same verified
official installer and options shown in Tools/github_build.py. Confirm
Python is 3.14.11 x64 with working Tk; then use the builder's
record_official_runtime(runtime, installer) step before calling build(runtime, output).
That provenance-generation step is trusted maintainer work; never run it
against an installed client directory, an arbitrary runtime or user data.

The explicit SOURCE_FILES list in label_suite/release_policy.py is the
reviewed source inventory. New source files require a deliberate policy
review. Unknown files, runtime hash changes, saved layouts, exports, logs
and credentials fail release validation. Use a clean tree without caches.
Publisher must be updated to the reviewed policy/runtime before publishing
a release that changes that inventory. Desktop and CI publishing use the
same full-package checks. Checksums do not provide independent signing.


---

[Application guide](../README.md)
