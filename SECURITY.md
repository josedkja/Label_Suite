# Privacy and security

## Report a concern

Contact the repository owner privately. Include the suite version, the action that failed and steps using fictional data. Leave credentials, student records, computer names, network addresses, printer exports and unredacted screenshots out of issues and attachments.

## What stays on the PC

| Feature | Handling |
| --- | --- |
| Mailing import | Records and edits stay in memory. Clear the batch when finished. Original files remain on disk. |
| QR Generator | Templates retain layout settings. Anyone with the printed or exported code can read the encoded content, including Wi-Fi credentials. |
| Label Designer | Saved designs contain text and embedded images. Use generic templates and keep private designs out of releases. |
| Docu Cam | Serial numbers, timestamps and copy counts are stored locally. |
| Printer Kit | Explicit exports can contain IP addresses, driver settings and driver files. Transfer privately and install only trusted exports. |

Windows and printer drivers can retain spool jobs independently. Review diagnostic exports before sharing them. Per-user setup does not request elevation. Only selected printer installation prompts for administrator approval; exports and personal preferences use the signed-in operator.

## Release controls

Use an expiring token scoped to this repository with Contents read/write. Protect the maintainer account with MFA. [Publisher](Application/Maintainer/Docs/README.md) respects branch protection and leaves workflows alone. Review the source inventory before confirming. Checksums verify integrity but cannot independently establish who published a release.

[Windows acceptance](Application/Docs/WINDOWS-ACCEPTANCE.md) · [Audit record for 3.0.41](Application/Docs/AUDIT-FIXES-3.0.41.md) · [Audit record for 3.0.27](Application/Docs/AUDIT-FIXES-3.0.27.md)
