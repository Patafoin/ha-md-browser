"""Markdown to safe HTML, on the server.

Two steps, both strict:

1. markdown-it (CommonMark + tables, strikethrough, task lists, footnotes, heading anchors;
   YAML front matter is dropped) turns the text into HTML. Raw HTML in the Markdown is
   allowed at this stage only because step 2 decides what survives.
2. nh3 (the Rust "ammonia" sanitizer) keeps a fixed allowlist of tags and attributes and
   drops everything else: scripts, event handlers, styles (except table alignment), forms,
   iframes, objects, SVG/MathML, `javascript:` and `data:` URLs...

Every URL left in the page goes through `_LinkRewriter`, which decides what it becomes:

* `#heading` → `#md-heading` (all ids are prefixed, so a document cannot clash with the
  panel's own elements);
* `http(s)://` and `mailto:` → kept, opened by the panel in a new tab;
* a relative link (`../guide/setup.md`, `/index.md`, `images/a.png`) is resolved against
  the current file with the same checks as any request (`paths.resolve`): a page or a
  folder becomes a link to the panel itself, an image becomes a numbered placeholder that
  the caller replaces with a URL signed for the current user, and anything else — outside
  the folder, hidden, missing, another file type — loses its URL.

Blocking (filesystem checks): run in an executor job.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import posixpath
import re
from urllib.parse import quote, unquote

from markdown_it import MarkdownIt
from mdit_py_plugins.anchors import anchors_plugin
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.front_matter import front_matter_plugin
from mdit_py_plugins.tasklists import tasklists_plugin
import nh3

from . import paths
from .const import ASSET_TYPES, MARKDOWN_EXTENSIONS

ID_PREFIX = "md-"
ASSET_PLACEHOLDER = "/__md_browser_asset__/"
ASSET_PLACEHOLDER_RE = re.compile(r'(src|href)="/__md_browser_asset__/(\d+)"')

_SCHEME = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.\-]*):")
_EXTERNAL_SCHEMES = frozenset({"http", "https", "mailto"})

_TAGS = frozenset(
    {
        "a", "abbr", "b", "bdi", "bdo", "blockquote", "br", "caption", "cite", "code", "col",
        "colgroup", "dd", "del", "details", "dfn", "div", "dl", "dt", "em", "figcaption",
        "figure", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "i", "img", "input", "ins", "kbd",
        "li", "mark", "ol", "p", "pre", "q", "rp", "rt", "ruby", "s", "samp", "section",
        "small", "span", "strike", "strong", "sub", "summary", "sup", "table", "tbody", "td",
        "tfoot", "th", "thead", "time", "tr", "tt", "u", "ul", "var", "wbr",
    }
)  # fmt: skip
# Removed with their content (not just the tag).
_CLEAN_CONTENT_TAGS = frozenset({"script", "style", "template", "noscript", "iframe", "object"})
_ATTRIBUTES = {
    "*": {"id", "title", "lang", "dir"},
    "a": {"href"},
    "img": {"src", "alt", "width", "height"},
    "ol": {"start"},
    "td": {"colspan", "rowspan", "style"},
    "th": {"colspan", "rowspan", "scope", "style"},
    "details": {"open"},
    "input": {"checked", "disabled"},
}
_TAG_ATTRIBUTE_VALUES = {"input": {"type": {"checkbox"}}}
_FORCED_ATTRIBUTES = {"input": {"disabled": "disabled"}}  # read-only viewer
_CLASSES = {
    "ul": {"contains-task-list"},
    "li": {"task-list-item", "footnote-item"},
    "input": {"task-list-item-checkbox"},
    "section": {"footnotes"},
    "ol": {"footnotes-list"},
    "hr": {"footnotes-sep"},
    "sup": {"footnote-ref"},
    "a": {"footnote-backref"},
}


def _markdown() -> MarkdownIt:
    return (
        MarkdownIt("commonmark", {"html": True, "linkify": False, "typographer": False})
        .enable(["table", "strikethrough"])
        .use(front_matter_plugin)
        .use(tasklists_plugin)
        .use(footnote_plugin)
        .use(anchors_plugin, min_level=1, max_level=6)
    )


_MD = _markdown()


@dataclass
class RenderedPage:
    html: str
    assets: list[str] = field(default_factory=list)  # relative paths, index = placeholder number


@dataclass
class _LinkRewriter:
    root: str
    current_dir: str  # relative ("" = the folder itself)
    panel_url: str  # "/md-browser-docs"
    assets: list[str] = field(default_factory=list)

    def __call__(self, tag: str, attr: str, value: str) -> str | None:
        if attr == "id":
            return ID_PREFIX + value if value else None
        if tag == "a" and attr == "href":
            return self._href(value)
        if tag == "img" and attr == "src":
            return self._src(value)
        return value

    def _href(self, value: str) -> str | None:
        value = value.strip()
        if value.startswith("#"):
            return "#" + ID_PREFIX + value[1:] if len(value) > 1 else None
        if (scheme := _SCHEME.match(value)) is not None:
            return value if scheme.group(1).lower() in _EXTERNAL_SCHEMES else None
        target = self._target(value)
        if target is None:
            return None
        rel, fragment = target
        kind = paths.kind_of(self.root, rel)
        if kind == "dir" or kind in MARKDOWN_EXTENSIONS:
            url = self.panel_url + ("/" + quote(rel) if rel else "")
            return url + ("#" + ID_PREFIX + fragment if fragment else "")
        if kind in ASSET_TYPES:
            return self._placeholder(rel)
        return None

    def _src(self, value: str) -> str | None:
        value = value.strip()
        if (scheme := _SCHEME.match(value)) is not None:
            return value if scheme.group(1).lower() in ("http", "https") else None
        target = self._target(value)
        if target is None:
            return None
        rel, _ = target
        if paths.kind_of(self.root, rel) not in ASSET_TYPES:
            return None
        return self._placeholder(rel)

    def _target(self, value: str) -> tuple[str, str] | None:
        """Relative path (checked, inside the folder) and fragment of a link, or None."""
        if not value or value.startswith("//"):  # protocol-relative = another host
            return None
        value, _, fragment = value.partition("#")
        value = value.partition("?")[0]
        try:
            value = unquote(value, errors="strict")
            fragment = unquote(fragment, errors="strict")
        except UnicodeDecodeError:
            return None
        if not value:
            return None
        # "/x" is relative to the configured folder, anything else to the current file.
        joined = value[1:] if value.startswith("/") else posixpath.join(self.current_dir, value)
        rel = posixpath.normpath(joined) if joined else "."
        if rel == ".":
            rel = ""
        if rel == ".." or rel.startswith(("../", "/")):
            return None
        try:
            paths.split_relative(rel)
        except paths.PathRefused:
            return None
        return rel, fragment

    def _placeholder(self, rel: str) -> str:
        if rel not in self.assets:
            self.assets.append(rel)
        return f"{ASSET_PLACEHOLDER}{self.assets.index(rel)}"


def to_html(text: str, *, root: str, rel_path: str, panel_url: str) -> RenderedPage:
    """Safe HTML for the Markdown `text` of the file `rel_path` below `root`."""
    rewriter = _LinkRewriter(
        root=root, current_dir=posixpath.dirname(rel_path), panel_url=panel_url
    )
    raw = _MD.render(text)
    html = nh3.clean(
        raw,
        tags=set(_TAGS),
        clean_content_tags=set(_CLEAN_CONTENT_TAGS),
        attributes={tag: set(attrs) for tag, attrs in _ATTRIBUTES.items()},
        attribute_filter=rewriter,
        strip_comments=True,
        link_rel="noopener noreferrer",
        tag_attribute_values=_TAG_ATTRIBUTE_VALUES,
        set_tag_attribute_values=_FORCED_ATTRIBUTES,
        url_schemes=set(_EXTERNAL_SCHEMES),
        allowed_classes=_CLASSES,
        filter_style_properties={"text-align"},
    )
    return RenderedPage(html=html, assets=rewriter.assets)


def decode(data: bytes) -> str:
    """UTF-8 (with or without BOM); invalid bytes are replaced, never an error."""
    return data.decode("utf-8-sig", errors="replace")
