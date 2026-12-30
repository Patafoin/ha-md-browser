"""Constants for MD Browser."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "md_browser"

# Entry data / options.
CONF_ROOT: Final = "root"  # data: folder as typed by the user
CONF_URL_PATH: Final = "url_path"  # data: sidebar URL, fixed at creation
CONF_TITLE: Final = "title"  # options
CONF_ICON: Final = "icon"  # options
CONF_ADMIN_ONLY: Final = "admin_only"  # options

DEFAULT_ICON: Final = "mdi:language-markdown"
URL_PATH_PREFIX: Final = "md-browser-"

# Frontend.
PANEL_ELEMENT: Final = "md-browser-panel"
PANEL_JS_URL: Final = "/md_browser_static/md-browser-panel.js"

# Authenticated view that serves the images of a folder. Every URL put in a page is signed
# (authSig) for the user who asked for the page: an unsigned or expired URL is a 401, and
# Home Assistant counts each 401 as a failed login (IP ban).
ASSET_URL_PREFIX: Final = "/api/md_browser/asset"
ASSET_SIGNATURE_LIFETIME_S: Final = 3600

# What is shown: Markdown files only, everything else is invisible.
MARKDOWN_EXTENSIONS: Final = frozenset({".md", ".markdown"})
# What a page may embed or link to besides other pages. Fixed list, fixed Content-Type:
# the type of a served file never comes from its content or from a guess.
ASSET_TYPES: Final = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".bmp": "image/bmp",
    ".ico": "image/x-icon",
    ".svg": "image/svg+xml",
}

# Limits: a shared folder is not trusted to be small or well formed.
MAX_MARKDOWN_BYTES: Final = 2 * 1024 * 1024
MAX_ASSET_BYTES: Final = 20 * 1024 * 1024
MAX_TREE_ENTRIES: Final = 10_000
MAX_TREE_DEPTH: Final = 24
MAX_RELATIVE_PATH_LENGTH: Final = 4096
