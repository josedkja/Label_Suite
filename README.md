# Label Suite 3.0.50

Windows label printing and offline Website/Wi-Fi/Text QR generation. Includes Student Device, Docu Cam, Visitor, Mailing Address, Shipping Label, QR Generator and a slide-style Label Designer with text/image objects and saved layouts.

## Install

Download **Label-Suite-3.0.50-Full-Windows-x64.zip** from [Releases](https://github.com/josedkja/Label_Suite/releases/latest), extract the entire ZIP and run Label_Suite_Installer.cmd. Use Install or Repair/Update. The full ZIP includes Python 3.14.11 x64, icons and source; no separate Python installation or administrator elevation is requested. Settings > Printer Kit manages printer exports and installs with elevation when needed. Settings > Updates updates both tools in one release.

GitHub's Source code ZIP is the source repository, not a complete installer. Runtime files are excluded from repository commits.

## Updates and Publisher

Opening Settings → Updates checks for the latest stable release. The single Update button downloads/verifies it, restarts the suite and shows installation progress. Managed old versions are removed after the installed app starts and verifies successfully; failed or unfinished updates retain recovery.

The optional Label Suite Publisher is available from Settings > Publisher on maintainer installations. It updates this repository's project source and documentation through a normal commit on its default branch, then publishes a matching stable installer release. Branch protections are respected. Source and release publication are separate remote transactions: if a later upload fails, the source commit may remain and the release may remain a draft. Review the Publisher activity log before retrying.

## Source and documentation

- [Application guide](Application/README.md)
- [Security policy](SECURITY.md)
- [Windows acceptance](Application/Docs/WINDOWS-ACCEPTANCE.md)
- [Audit fixes](Application/Docs/AUDIT-FIXES-3.0.27.md)
- [Build instructions](Application/Docs/BUILD-WINDOWS.md)

GitHub workflow files and unrelated repository files are preserved. Previously Publisher-managed source files that no longer ship are removed; unknown older files are retained. Version and managed source hashes are recorded in label-suite-source.json.

Native Windows installation, credentials, updates and physical printer acceptance remain required before wider deployment. Automated tests are not a security certification.
