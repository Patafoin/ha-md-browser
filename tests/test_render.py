"""Markdown rendering: sanitizing and link rewriting (no Home Assistant needed)."""

from __future__ import annotations

import os
from pathlib import Path
import re

import pytest

from custom_components.md_browser import render

PANEL = "/md-browser-docs"


@pytest.fixture
def root(tmp_path: Path) -> str:
    base = tmp_path / "root"
    (base / "docs" / "img").mkdir(parents=True)
    (base / "docs" / "guide.md").write_text("# Guide\n")
    (base / "docs" / "notes.txt").write_text("txt\n")
    (base / "docs" / "img" / "a b.png").write_bytes(b"png")
    (base / "index.md").write_text("# Index\n")
    (base / ".git").mkdir()
    (base / ".git" / "config.md").write_text("secret\n")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.md").write_text("# Secret\n")
    (outside / "pic.png").write_bytes(b"png")
    os.symlink(outside / "secret.md", base / "docs" / "evil.md")
    os.symlink(outside / "pic.png", base / "docs" / "evil.png")
    return os.path.realpath(base)


def html(root: str, text: str, rel_path: str = "docs/page.md") -> render.RenderedPage:
    return render.to_html(text, root=root, rel_path=rel_path, panel_url=PANEL)


def hrefs(page: render.RenderedPage) -> list[str]:
    return re.findall(r'href="([^"]*)"', page.html)


@pytest.mark.parametrize(
    "markdown",
    [
        "<script>alert(1)</script>",
        "<img src=x onerror=alert(1)>",
        '<a href="guide.md" onclick="alert(1)">x</a>',
        "<svg onload=alert(1)><circle/></svg>",
        "<math><mi xlink:href='javascript:alert(1)'>x</mi></math>",
        '<iframe src="https://example.com"></iframe>',
        "<object data='x'></object><embed src='x'>",
        "<style>body{display:none}</style>",
        '<div style="position:fixed;inset:0">overlay</div>',
        '<form action="https://evil"><input type="text" name="x"><button>go</button></form>',
        '<meta http-equiv="refresh" content="0;url=https://evil">',
        '<base href="https://evil/">',
        '<link rel="stylesheet" href="https://evil/x.css">',
        "[x](javascript:alert(1))",
        "[x](JaVaScRiPt:alert(1))",
        "[x](jav&#x09;ascript:alert(1))",
        "[x](vbscript:msgbox(1))",
        "[x](data:text/html,<script>alert(1)</script>)",
        "![x](data:image/svg+xml;base64,PHN2Zz4=)",
        '<a href="javascript&colon;alert(1)">x</a>',
        "<details open ontoggle=alert(1)><summary>s</summary></details>",
        "<template><img src=x onerror=alert(1)></template>",
        '<noscript><p title="</noscript><img src=x onerror=alert(1)>"></noscript>',
    ],
)
def test_nothing_executable_survives(root: str, markdown: str) -> None:
    # Only markup counts: refused Markdown links stay as harmless text.
    out = " ".join(re.findall(r"<[^>]*>", html(root, markdown).html.lower()))
    for needle in (
        "<script",
        "onerror",
        "onclick",
        "onload",
        "ontoggle",
        "javascript",
        "vbscript",
        "data:",
        "<svg",
        "<math",
        "<iframe",
        "<object",
        "<embed",
        "<style",
        'style="position',
        "<form",
        "<button",
        "<meta",
        "<base",
        "<link",
        "<template",
    ):
        assert needle not in out, (markdown, out)


def test_markdown_features(root: str) -> None:
    text = (
        "---\ntitle: front matter\n---\n# Titre\n\n- [x] done\n- [ ] todo\n\n"
        "| a | b |\n|--:|---|\n| 1 | 2 |\n\n~~old~~ text[^1]\n\n[^1]: note\n"
    )
    out = html(root, text).html
    assert "front matter" not in out
    assert '<h1 id="md-titre">Titre</h1>' in out
    assert 'type="checkbox"' in out
    assert 'disabled="disabled"' in out
    assert '<th style="text-align:right">a</th>' in out
    assert "<s>old</s>" in out
    assert 'class="footnotes"' in out


def test_inputs_are_read_only_checkboxes(root: str) -> None:
    out = html(root, '<input type="checkbox"> <input type="text" value="x">').html
    assert out.count("<input") == 2
    assert 'type="text"' not in out
    assert out.count('disabled="disabled"') == 2


def test_ids_are_prefixed(root: str) -> None:
    out = html(root, '<p id="main">x</p>\n\n[top](#main)').html
    assert 'id="md-main"' in out
    assert 'href="#md-main"' in out
    assert 'id="main"' not in out


def test_relative_page_links_point_to_the_panel(root: str) -> None:
    page = html(
        root,
        "[a](guide.md) [b](./guide.md#Intro) [c](../index.md) [d](/index.md) "
        "[e](img) [f](/) [g](../docs/guide.md?x=1)",
    )
    assert hrefs(page) == [
        f"{PANEL}/docs/guide.md",
        f"{PANEL}/docs/guide.md#md-Intro",
        f"{PANEL}/index.md",
        f"{PANEL}/index.md",
        f"{PANEL}/docs/img",
        PANEL,
        f"{PANEL}/docs/guide.md",
    ]


@pytest.mark.parametrize(
    "link",
    [
        "../../outside/secret.md",
        "../../../../../../etc/passwd",
        "%2e%2e/%2e%2e/outside/secret.md",
        "..%2f..%2foutside%2fsecret.md",
        "evil.md",  # symlink leading outside
        "../.git/config.md",  # hidden folder
        "notes.txt",  # not a page nor an image
        "missing.md",
        "//evil.example/x.md",
        "C:/Windows/win.ini",
        "file:///etc/passwd",
        "%00.md",
        "%ff.md",
        "guide.md%00.png",
        "..\\..\\outside\\secret.md",
    ],
)
def test_refused_links_lose_their_url(root: str, link: str) -> None:
    page = html(root, f"[x]({link})")
    assert hrefs(page) == [], page.html
    assert page.assets == []


def test_external_links_are_kept(root: str) -> None:
    page = html(root, "[a](https://example.com/x) [b](http://example.com) [c](mailto:a@b.c)")
    assert hrefs(page) == ["https://example.com/x", "http://example.com", "mailto:a@b.c"]
    assert 'rel="noopener noreferrer"' in page.html


def test_images_become_placeholders(root: str) -> None:
    page = html(
        root,
        "![a](img/a%20b.png) ![again](./img/a%20b.png) ![ext](https://example.com/x.png)"
        ' <img src="img/a b.png"> [link](img/a%20b.png)',
    )
    assert page.assets == ["docs/img/a b.png"]
    srcs = re.findall(r'src="([^"]*)"', page.html)
    assert srcs == [
        "/__md_browser_asset__/0",
        "/__md_browser_asset__/0",
        "https://example.com/x.png",
        "/__md_browser_asset__/0",
    ]
    assert hrefs(page) == ["/__md_browser_asset__/0"]


@pytest.mark.parametrize(
    "src", ["../../outside/pic.png", "evil.png", "guide.md", "notes.txt", "missing.png"]
)
def test_refused_images_lose_their_src(root: str, src: str) -> None:
    page = html(root, f"![x]({src})")
    assert "src=" not in page.html
    assert page.assets == []


def test_placeholder_typed_by_hand_is_not_trusted(root: str) -> None:
    """A document cannot forge a placeholder: every src goes through the rewriter."""
    page = html(root, '<img src="/__md_browser_asset__/0"> ![x](/__md_browser_asset__/0)')
    assert "__md_browser_asset__" not in page.html
    assert page.assets == []


def test_decode() -> None:
    assert render.decode("\ufeff# é".encode()) == "# é"
    assert render.decode(b"\xff# x") == "\ufffd# x"
