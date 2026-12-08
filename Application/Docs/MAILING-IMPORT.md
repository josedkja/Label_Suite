# Family mailing labels — CSV / Excel

Mailing Address → Import / batch → Import CSV / Excel. Use a local CSV or .xlsx,
with a single header row and one record per data row. Excel can contain multiple
sheets; choose the sheet in the column-matching dialog before creating labels.

## Matching columns

The recommended columns are Last_Name, Address, Line 2, City, State, ZipCode.
Case/spacing alternatives are detected. The supplied export is also supported:
Candidate summary is treated as a full candidate name, and Home address is split
into street/optional second line/City, ST ZIP. A trailing United States/USA country
in the combined locality line is omitted from this US mailing layout. Dedicated
city/state/ZIP columns override values split from Home address.

When inferring a surname from a full name, the last word is used, recognized Jr/Sr
and Roman numeral suffixes are removed, and Last, First format uses the left side.
Compound surnames cannot be inferred reliably from arbitrary full names: review
and edit Family last name before printing. Parent names, emails, phones and other
unmapped columns are not copied into generated label records.

## Review and print

Each row is shown in a table with source row, include state, family surname and
review status. Select a row or use Previous/Next, edit the fields, and verify the
preview on the right. Empty Line 2 is omitted. All included rows must have family
name, address, city, two-letter state and a five-digit ZIP or ZIP+4. Four-digit US
ZIPs are padded with a leading zero; Excel text and supported zero-number formats
are retained. Invalid rows must be edited or excluded, not silently skipped.

Print labels prints all included records, not only the selected preview. Copies
applies to each record. A total-count confirmation precedes preflight; no label
prints on import. Each layout is preflighted before the Windows job starts, then
images and any portrait rotation are streamed instead of accumulated in memory.
Duplicate source rows intentionally remain separate labels; exclude duplicates
manually if only one household label is wanted.

## Privacy and safety

Imports are local-only and use the suite's drive/reparse path guards. Maximum
20 MB input, 2,000 records and 64 columns; ZIP/XML/string limits bound workbooks.
Formula cells are blanked, never evaluated. Required formula results must first
be replaced with plain values in Excel. Macro-bearing, legacy .xls/.xlsm, DTD/entity
XML and external worksheet targets are blocked. No Excel/COM automation, browser,
HTTP request or extra Python dependency is used by this importer.

Imported records remain in memory. Clear batch or close the app to discard edits;
there is no automatic address-history file. Source files remain untouched. Name,
address, phone, email and source file paths are not sent to diagnostics or print
inventory. Printed label data is necessarily sent to the selected installed queue;
Windows spool/driver retention is outside the application's diagnostic policy.

The uploaded sample is not included in the installer or test suite. Tests use
synthetic family names and addresses. Native Windows UI/font fitting and actual
printer output still require a test on the intended roll/driver configuration.

## Column matching and exclusions

The optional Match columns button edits the field mapping of the table already in memory. It becomes available after import and reuses the current mapping; no file selection is required. Applying a new mapping replaces the derived labels only after confirmation. Cancel leaves the batch and edits intact. Clear batch releases both derived labels and cached source data. Excluded rows are red and show Excluded; they stay out of the print job and do not block valid included rows.

The category default label size in Settings applies to single-label and imported-batch previews, preflight and the full print job. The original mailing template is centered and fitted without cropping on alternate stocks; review the preview and physical legibility when using smaller labels.
