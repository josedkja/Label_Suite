# Label Designer

Choose Label Designer in the main navigation. Its formats are 2 x 1 in, 3.4 x 2.3 in and 4 x 6 in. Settings remembers the last format and the category's own printer. Existing 2×1 Label Editor preferences migrate automatically.

## Create and edit

- **Add text** creates an independent text box. Type in Selected text and set its font, bold, Auto fit and text alignment. Each box keeps its own formatting.
- **Paste** or Ctrl+V on the canvas creates a text or image object. Win+Shift+S captures an image for pasting. Pasting plain text inside the text editor inserts into the selected box.
- **Open image** imports a local PNG, JPG, BMP or GIF. Network/linked file paths are blocked. Images are fitted without distortion and converted to monochrome for thermal output. An exported QR PNG can be used as an image object.
- Select objects on the canvas or in the object list. Drag to move; drag any of eight handles to resize. Arrow keys nudge; Shift+arrow moves ten label pixels. Delete removes the selected object. The object list can select covered objects.
- Duplicate, Front and Back control overlapping objects. Alignment icons position the selected object on the label. The text-alignment selectors format text inside its own box.
- Undo restores recent document changes; Ctrl+Z works on the canvas. Clear label is undoable. Text-entry controls retain their normal editing shortcuts.

Changing label size preserves relative object positions. Font sizes stay in points. Empty text boxes do not print; a completely empty design or text that cannot fit is blocked. Resize the box, reduce the font or enable Auto fit. Selection rectangles and handles are preview overlays and are never printed. The design remains after printing.

## Saved layouts

Save layout writes the complete design: label size, all text, embedded monochrome images, formatting, object order and geometry. Load layout lists saved designs and supports importing another Label Suite designer JSON. Loading a design can be undone. These files are local user documents and may contain private data that you deliberately saved.

Files reside under `%LOCALAPPDATA%\Programs\DKJA\Label Suite\Layouts\Designer`. Repair/Update preserves them. Removal retains copies under `%LOCALAPPDATA%\DKJALabelSuite\RetainedLayouts\Layouts\Designer`, and a later installation restores them. Publisher excludes saved designs from source and release uploads. Unsaved text/images remain in memory and are lost when the suite closes.

Supported limits: 32 objects, 4,000 characters per text box and 16,000 per design, bounded imported image pixels, 50 saved designs up to 8 MB each and 100 MB total. Saved images use a restricted, validated monochrome PNG representation with no external links, scripts or executable objects. Layouts do not embed fonts or access the Internet.

Validate clipboard behavior, window/DPI scaling and physical print legibility on the intended Windows PC and printer before broader deployment.
