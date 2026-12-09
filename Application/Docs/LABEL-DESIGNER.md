# Label Designer

Choose Label Designer in the main navigation. Its formats are 2 x 1 in, 3.4 x 2.3 in and 4 x 6 in. Settings remembers the last format. In Settings → Categories & printers → Label Designer, assign a printer for each of the three sizes. Changing size selects its saved installed printer; unset sizes inherit the category default. Choose manually leaves that size unassigned until a first printer selection is saved. Missing saved queues leave printer selection empty. Existing 2×1 Label Editor preferences migrate automatically.

## Create and edit

- **Add text** creates an independent text box. Type in Selected text and set its font, bold and text alignment. Each box keeps its own formatting.
- **Paste** or Ctrl+V on the canvas creates a text or image object. Win+Shift+S captures an image for pasting. Pasting plain text inside the text editor inserts into the selected box.
- **Open image** imports a local PNG, JPG, BMP or GIF. Network/linked file paths are blocked. Images are fitted without distortion and converted to monochrome for thermal output. An exported QR PNG can be used as an image object.
- Select objects on the canvas or in the object list. Drag to move; drag any of eight handles to resize. Selection boxes automatically fit the contents with a small text margin. Text, font, bold and line-break edits refit the box. Text resizing changes its font size; image resizing preserves its aspect ratio. Size −/+ scales the selected content. The on-screen arrow pad and keyboard arrows nudge one label pixel; Shift+arrow moves ten. The square-and-dot center button centers only the selected object in both directions. Six alignment buttons show navy object blocks against blue edge/center guide lines. Delete removes the selected object. The object list can select covered objects.
- Duplicate, Front and Back control overlapping objects. Alignment icons position the selected object on the label. The text-alignment selectors format text inside its own box.
- Undo restores recent document changes; Ctrl+Z works on the canvas. Clear label is undoable. Text-entry controls retain their normal editing shortcuts.

Changing label size preserves relative object positions where possible and refits all objects inside the label. Fonts stay in points; if text exceeds the whole label, its font is reduced down to 6 pt before reporting that a larger label or shorter text is needed. Empty text boxes stay small and selectable but do not print; a completely empty design or text that still cannot fit is blocked. Selection rectangles and handles are preview overlays and are never printed. The design remains after printing.

## Preview controls

Layout / Save / Load is at the top right opposite Label preview. Below the canvas, the arrow pad and alignment grid sit beside Size −/+ with Undo and Clear label underneath. Groups use their measured dimensions, wrap when needed and release unused height when the window widens. Routine preview introduction, size/DPI and review legends are hidden in Label Designer. Invalid content still blocks printing; use the footer's Check required info action for a detailed alert. Other categories retain their relevant preview guidance.

## Saved layouts

Save layout writes the complete design: label size, all text, embedded monochrome images, formatting, object order and geometry. Load layout lists saved designs and supports importing another Label Suite designer JSON. Existing saved designs refit their objects when loaded. Loading a design can be undone. These files are local user documents and may contain private data that you deliberately saved.

Files reside under `%LOCALAPPDATA%\Programs\DKJA\Label Suite\Layouts\Designer`. Repair/Update preserves them. Removal retains copies under `%LOCALAPPDATA%\DKJALabelSuite\RetainedLayouts\Layouts\Designer`, and a later installation restores them. Publisher excludes saved designs from source and release uploads. Unsaved text/images remain in memory and are lost when the suite closes.

Supported limits: 32 objects, 4,000 characters per text box and 16,000 per design, bounded imported image pixels, 50 saved designs up to 8 MB each and 100 MB total. Saved images use a restricted, validated monochrome PNG representation with no external links, scripts or executable objects. Layouts do not embed fonts or access the Internet.

Validate clipboard behavior, window/DPI scaling and physical print legibility on the intended Windows PC and printer before broader deployment.
