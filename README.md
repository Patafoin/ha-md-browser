# MD Browser for Home Assistant

🇫🇷 [Lire en français](https://github.com/Patafoin/ha-md-browser/blob/main/README.fr.md) · 🇩🇪 [Auf Deutsch lesen](https://github.com/Patafoin/ha-md-browser/blob/main/README.de.md)

[![Marketplace (HACS)](https://img.shields.io/badge/Marketplace%20%28HACS%29-default-41BDF5.svg)](https://hacs.xyz/)
[![GitHub release](https://img.shields.io/github/v/release/Patafoin/ha-md-browser)](https://github.com/Patafoin/ha-md-browser/releases)
[![Validate](https://github.com/Patafoin/ha-md-browser/actions/workflows/validate.yml/badge.svg)](https://github.com/Patafoin/ha-md-browser/actions/workflows/validate.yml)
[![Tests](https://github.com/Patafoin/ha-md-browser/actions/workflows/tests.yml/badge.svg)](https://github.com/Patafoin/ha-md-browser/actions/workflows/tests.yml)

Read a folder of **Markdown** notes from the Home Assistant sidebar: the folder tree on the left, the selected page in the middle, rendered with your theme. Read-only.

![A page](https://raw.githubusercontent.com/Patafoin/ha-md-browser/main/docs/images/en/page.png)

## Features

- One **sidebar entry per folder** (add the integration several times for several folders), with its own title and icon.
- **Tree** of folders and Markdown files (`.md`, `.markdown`), with a filter. Folders without any Markdown file are not shown.
- A folder with a `README.md` or `index.md` shows it; otherwise its content is listed.
- **Rendering**: CommonMark, tables, task lists, strikethrough, footnotes, heading anchors. YAML front matter (Obsidian, static sites) is hidden.
- **Relative links** between pages (`../guide/setup.md`, `setup.md#install`, `/index.md` from the folder root) open inside the panel; the back button and bookmarks work. External links open in a new tab.
- **Images** of the folder (`png`, `jpg`, `gif`, `webp`, `avif`, `svg`…) are displayed.
- Works on a phone: the tree becomes a drawer.

## Security

The integration was designed to show *only* what you chose, *only* to who you chose.

- **Confined to the folder.** The browser only ever sends a path relative to the folder. `..`, absolute paths, drive letters, backslashes, hidden files and folders (`.git`, `.obsidian`, `.env`…) are refused. Symbolic links are resolved, and refused if they lead outside the folder. On Linux and macOS, the file actually opened is checked again after opening.
- **Only Markdown and images.** Nothing else is ever read, even inside the folder — a link named `notes.md` pointing to `secrets.yaml` is refused.
- **No script.** Pages are rendered on the server and sanitized with an allowlist ([nh3](https://github.com/messense/nh3), the Rust *ammonia* sanitizer): no `<script>`, event handler, `javascript:` link, iframe, form, SVG or inline style survives. Links to files outside the folder lose their URL.
- **Images** are served by an authenticated view, through URLs signed for the current user and valid one hour, with `X-Content-Type-Options: nosniff` and a sandboxing `Content-Security-Policy` (an SVG opened on its own runs no script).
- **Administrators only by default.** The option *Administrators only* hides the sidebar entry from other users **and** refuses their requests on the server. Turn it off to open a folder to every user.
- The Home Assistant configuration folder (or a folder containing it) and the whole disk cannot be chosen.
- Refused requests are logged as warnings, with the user's name.

## Installation

[![HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Patafoin&repository=ha-md-browser&category=integration)

1. Settings → **Marketplace** → search for **MD Browser**, then install it. Before Home Assistant 2026.11, do the same in **HACS**.
2. Restart Home Assistant if it asks you to.
3. **Settings → Devices & services → Add integration → MD Browser**.

[![Config flow](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=md_browser)

## Configuration

| Field | |
|---|---|
| Folder | Absolute path **as Home Assistant sees it**. Docker: the path inside the container (mount a volume). Home Assistant OS: `/share/…`, `/media/…` or a network storage. Windows/macOS (Core): a full path such as `C:\Docs` or `/Users/me/Docs`. |
| Sidebar title, icon | Can be changed later in the options. The address of the page (`/md-browser-<title>`) is fixed at creation. |
| Administrators only | On by default. |

To point an entry at another folder: ⋮ → *Reconfigure*.

## Limits

- Read-only: no editing.
- Files above 2 MB (pages) or 20 MB (images) are not shown; very large folders (over 10,000 entries) are listed partly.
- Image URLs expire after one hour: reopen the page to refresh them.
- External images (`https://…`) are loaded by your browser from their site.

## License

MIT
