# Build the self-contained Windows bundle

## This release is already bundled

The release ZIP includes the full private Runtime folder, including Tcl/Tk.
End users only extract the whole ZIP and run Label_Suite_Installer.cmd. They do
not install Python or run a builder. The following instructions are for future
maintainers rebuilding a release from a clean runtime on Windows.

The current bundle was assembled offline by decoding the CAB/MSI payloads in the
provided Python installer; no MSI, installer code or custom action was executed.
See RUNTIME-PROVENANCE.json for the trusted input checksum and payload/file checks.

## Trusted runtime

Use a clean official **Windows x64 Python 3.14.10** installation including Tcl/Tk
on your build PC. The target/end-user PC will not need an installed Python.
Use the traditional full Windows installer, not the embeddable ZIP: the official
embeddable ZIP omits Tcl/Tk, which this UI requires.

Official page:
https://www.python.org/downloads/release/python-31410/

Official Windows x64 installer SHA-256:
`92480239264744fe0386a1bd8275786fefa126e3129e56a68e22b52c73329965`

`Tools/verify_python_installer.py PATH` compares a supplied installer with this
published hash without executing it. Use the Python Software Foundation-signed
release. The earlier 3.14.9 release was superseded by 3.14.10 during verification.
Desktop setup and the normal local builder never fetch a runtime. The optional
manual GitHub build workflow downloads and verifies the pinned official installer
on an ephemeral runner; see GITHUB-UPDATES.md.

## Build

1. On a Windows build PC, install the clean official x64 Python 3.14.10 with Tcl/Tk.
2. Extract this source to a local, non-linked folder.
3. Run `Tools/Build_Windows_Bundle.bat`. It uses the 3.14 launcher and defaults to
   that interpreter's base prefix. You may also run:

```text
python Tools/build_bundle.py --runtime C:\TrustedPython314 --output C:\Builds\Label-Suite-3.0.10-Full-Windows-x64.zip
```

4. The builder copies the interpreter, native DLLs, standard library, Tcl/Tk and
   license. It excludes site-packages and bytecode caches, runs no pip/install
   commands and requests no downloads. Start from a clean trusted runtime; the
   file manifest does not independently authenticate a compromised build PC.
5. It writes MANIFEST.json after final bytes are staged and verifies ZIP integrity.
6. Extract the output on a Windows test PC and run Label_Suite_Installer.cmd.
   Verify all tests and physical labels before distributing to other machines.

The source and completed runtime bundle are different artifacts. A successfully
built ZIP is not proof of Windows UI/driver correctness or antivirus clearance.
Neither the source package nor the builder compiles a custom application EXE.

## Native bridges

All suite, setup and uninstall logic is Python. The main BAT starts the bundled
pythonw.exe. During uninstall, a unique temporary native CMD helper removes only
its own copied-runtime cache after Python exits. It does not target a newly
installed app and never invokes PowerShell. Windows system utilities are used by
absolute system paths. No scheduled task, service, hidden downloader, Defender
exception or script-policy bypass is created.

The QR encoder is already vendored with its license under label_suite/vendor and
Docs/ThirdParty. Do not install a second runtime or use pip for QR generation.

## Optional GitHub build/publish

See GITHUB-UPDATES.md and the repository .github/workflows/release.yml. The normal
builder still runs locally without network access. Maintainer-only github_build.py
fetches a SHA-pinned official runtime on the ephemeral GitHub runner; github_publish.py
uses the temporary job token. Neither tool is invoked by the app or desktop installer.
