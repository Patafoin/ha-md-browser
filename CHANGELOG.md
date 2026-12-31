# Changelog

## 1.0.0

MD Browser is now in the default HACS store: search for it in the Marketplace.

- Changing the folder (Reconfigure) reloads the entry once instead of twice, without the warning Home Assistant logged; the options flow reloads the entry itself (no more update listener).
- Reconfiguring an entry whose folder had gone away sets it up again.

## 0.1.0

First version.

- One sidebar entry per configured folder: folder tree on the left, the selected Markdown page in the middle.
- Rendering on the server (CommonMark, tables, task lists, footnotes, heading anchors; YAML front matter hidden), sanitized with an allowlist.
- Relative links between pages and to folders open inside the panel; images of the folder are shown through short-lived signed URLs.
- Nothing outside the configured folder can be reached: `..`, absolute paths, hidden files and symbolic links leading outside are refused.
- Administrators only by default; can be opened to every user in the options.
- Brand icon.
