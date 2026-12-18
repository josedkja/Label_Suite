# Label Suite 3.0.56

Print labels and create QR codes on Windows x64. Label Suite includes Printer Kit and a credential-gated Publisher in Settings.

**[Download the latest Windows release](https://github.com/josedkja/Label_Suite/releases/latest)** · [Application guide](Application/README.md) · [Release history](CHANGELOG.md) · [Privacy and security](SECURITY.md)

## Install or update

1. Under **Assets**, download the file ending in `-Full-Windows-x64.zip`. GitHub’s **Source code** archives omit the Windows runtime.
2. Extract the entire ZIP to a local folder. Run `Label_Suite_Installer.cmd` and choose **Install** or **Repair/Update**. Python and Tk are included.
3. Open **Settings → Categories & printers**, choose the installed printer for each label size and print one sample with fictional data.

Already installed? Save your work, close Printer Kit and open **Settings → Updates**. One update covers both tools. It leaves Windows printer queues unchanged.

## Find a task

| I want to… | Guide |
| --- | --- |
| Print student, visitor, equipment or shipping labels | [Choose a category](Application/README.md#features-implemented) |
| Create a QR code or save a reusable design | [QR and saved content](Application/README.md#saved-content) · [Label Designer](Application/Docs/LABEL-DESIGNER.md) |
| Print a mailing list | [CSV and Excel import](Application/Docs/MAILING-IMPORT.md) |
| Move printers, drivers and label settings to another PC | [Printer Kit](Application/label_suite/printer_kit/Guide.txt) |
| Fix print size or a missing printer | [Troubleshooting](Application/README.md#troubleshooting) |
| Recover from an interrupted update | [Updates and recovery](Application/Docs/GITHUB-UPDATES.md) |

## Maintain a release

1. [Build the Windows ZIP](Application/Docs/BUILD-WINDOWS.md) and review [automated coverage](Application/Docs/VALIDATION.md).
2. [Test on Windows](Application/Docs/WINDOWS-ACCEPTANCE.md) with the intended printers.
3. [Set up Publisher](Application/Maintainer/Docs/README.md) and [publish source and release](Application/Docs/PUBLISHER-SOURCE-UPDATES.md).

Keep printer exports, saved layouts, credentials and real user or device data out of GitHub. Report sensitive issues privately.
