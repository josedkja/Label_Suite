# Build the self-contained Windows bundle

## Source versus installer

This Git repository contains source only. Runtime and MANIFEST.json are excluded.
The separately attached full Windows release ZIP includes the runtime and licenses;
end users do not need Python or a build step. GitHub's automatic Source code ZIP
is not the Windows installer.

Run commands below from the repository's Application directory. Source launchers
cannot install until a full runtime bundle has been built.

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
No runtime installer is automatically downloaded or run by this project.

## Build

1. On a Windows build PC, install the clean official x64 Python 3.14.10 with Tcl/Tk.
2. Extract this source to a local, non-linked folder.
3. Run `Tools/Build_Windows_Bundle.bat`. It uses the 3.14 launcher and defaults to
   that interpreter's base prefix. You may also run:

```text
python Tools/build_bundle.py --runtime C:\TrustedPython314 --output C:\Builds\Label-Suite-3.0.8-Full-Windows-x64.zip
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

All suite, setup and uninstall logic is Python. The main CMD starts the bundled
pythonw.exe. During uninstall, a unique temporary native CMD helper removes only
its own copied-runtime cache after Python exits. It does not target a newly
installed app and never invokes PowerShell. Windows system utilities are used by
absolute system paths. No scheduled task, service, hidden downloader, Defender
exception or script-policy bypass is created.

The default builder output is ../Releases/Label-Suite-3.0.8-Full-Windows-x64.zip.
Run tests with `python -B -m unittest discover -s Tests -v`. Before each software
change, increment label_suite/__init__.py VERSION and Tools/build_bundle.py VERSION
and update release documentation; then rebuild the final manifest and ZIP.
