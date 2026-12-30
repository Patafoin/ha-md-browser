"""Filesystem access: confinement to the configured folder (no Home Assistant needed)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from custom_components.md_browser import paths
from custom_components.md_browser.const import ASSET_TYPES, MARKDOWN_EXTENSIONS

MD = MARKDOWN_EXTENSIONS


@pytest.fixture
def tree(tmp_path: Path) -> tuple[str, Path]:
    base = tmp_path / "root"
    (base / "docs" / "sub").mkdir(parents=True)
    (base / "docs" / "guide.md").write_text("# Guide\n")
    (base / "docs" / "sub" / "deep.markdown").write_text("deep\n")
    (base / "docs" / "img.png").write_bytes(b"png")
    (base / "empty").mkdir()
    (base / "only-text").mkdir()
    (base / "only-text" / "a.txt").write_text("x")
    (base / ".obsidian").mkdir()
    (base / ".obsidian" / "hidden.md").write_text("x")
    (base / ".hidden.md").write_text("x")
    (base / "README.md").write_text("# Readme\n")
    (base / "secrets.yaml").write_text("password: x\n")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.md").write_text("# Secret\n")
    (outside / "inner").mkdir()
    (outside / "inner" / "x.md").write_text("x")
    os.symlink(outside / "secret.md", base / "docs" / "evil.md")
    os.symlink(outside / "inner", base / "evil-dir")
    os.symlink(base / "docs", base / "docs-link")  # inside: followed
    os.symlink(base / "secrets.yaml", base / "secrets.md")  # inside, but not Markdown
    os.symlink(base, base / "docs" / "sub" / "loop")  # loop back to the root
    return os.path.realpath(base), tmp_path


@pytest.mark.parametrize(
    "rel",
    [
        "/etc/passwd",
        "../outside/secret.md",
        "docs/../../outside/secret.md",
        "docs/./guide.md",
        "docs//guide.md",
        "docs/",
        "./docs",
        "..",
        ".",
        ".obsidian/hidden.md",
        ".hidden.md",
        "docs\\guide.md",
        "..\\outside\\secret.md",
        "C:/Windows/win.ini",
        "C:",
        "guide.md:stream",
        "docs/guide.md\x00.png",
        "docs/\nguide.md",
        "a" * 5000,
        "x/" + "a" * 300,
    ],
)
def test_malformed_relative_paths_are_refused(tree: tuple[str, Path], rel: str) -> None:
    root, _ = tree
    with pytest.raises(paths.PathRefused):
        paths.resolve(root, rel)


def test_non_string_is_refused(tree: tuple[str, Path]) -> None:
    with pytest.raises(paths.PathRefused):
        paths.split_relative(None)  # type: ignore[arg-type]


def test_resolve_inside(tree: tuple[str, Path]) -> None:
    root, _ = tree
    assert paths.resolve(root, "") == root
    assert paths.resolve(root, "docs/guide.md") == os.path.join(root, "docs", "guide.md")
    # A link that stays inside is followed.
    assert paths.resolve(root, "docs-link/guide.md") == os.path.join(root, "docs", "guide.md")


def test_symlinks_leading_outside_are_refused(tree: tuple[str, Path]) -> None:
    root, _ = tree
    for rel in ("docs/evil.md", "evil-dir/x.md", "evil-dir"):
        with pytest.raises(paths.PathRefused):
            paths.resolve(root, rel)


def test_read_markdown(tree: tuple[str, Path]) -> None:
    root, _ = tree
    assert paths.read_file(root, "docs/guide.md", MD, 1000) == b"# Guide\n"
    assert paths.read_file(root, "docs-link/sub/deep.markdown", MD, 1000) == b"deep\n"


@pytest.mark.parametrize(
    ("rel", "error"),
    [
        ("docs/evil.md", paths.PathRefused),  # outside through a link
        ("secrets.md", paths.PathRefused),  # inside, link named .md towards a .yaml
        ("secrets.yaml", paths.PathRefused),  # not an allowed type
        ("docs/img.png", paths.PathRefused),  # allowed elsewhere, not as a page
        ("", paths.PathRefused),
        ("docs", paths.PathRefused),
        ("missing.md", paths.FileMissing),
    ],
)
def test_read_refusals(tree: tuple[str, Path], rel: str, error: type[Exception]) -> None:
    root, _ = tree
    with pytest.raises(error):
        paths.read_file(root, rel, MD, 1000)


def test_read_directory_named_like_markdown(tree: tuple[str, Path]) -> None:
    root, _ = tree
    os.mkdir(os.path.join(root, "folder.md"))
    with pytest.raises(paths.FileMissing):
        paths.read_file(root, "folder.md", MD, 1000)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no FIFO on this OS")
def test_fifo_is_refused_without_blocking(tree: tuple[str, Path]) -> None:
    root, _ = tree
    os.mkfifo(os.path.join(root, "pipe.md"))
    with pytest.raises(paths.FileMissing):
        paths.read_file(root, "pipe.md", MD, 1000)


def test_size_limit(tree: tuple[str, Path]) -> None:
    root, _ = tree
    with pytest.raises(paths.FileTooLarge):
        paths.read_file(root, "docs/guide.md", MD, 3)
    assert paths.read_file(root, "docs/img.png", frozenset(ASSET_TYPES), 3) == b"png"


def test_kind_of(tree: tuple[str, Path]) -> None:
    root, _ = tree
    assert paths.kind_of(root, "docs") == "dir"
    assert paths.kind_of(root, "docs/guide.md") == ".md"
    assert paths.kind_of(root, "docs/img.png") == ".png"
    assert paths.kind_of(root, "missing.md") is None
    assert paths.kind_of(root, "docs/evil.md") is None
    assert paths.kind_of(root, "../x") is None


def _flatten(nodes: list[dict]) -> list[str]:
    out = []
    for node in nodes:
        out.append(node["path"] + ("/" if "children" in node else ""))
        out.extend(_flatten(node.get("children", [])))
    return out


def test_scan_tree(tree: tuple[str, Path]) -> None:
    root, _ = tree
    result = paths.scan_tree(root)
    assert result["truncated"] is False
    listed = _flatten(result["children"])
    # Folders first, natural order; only Markdown; hidden, empty, outside, loops left out.
    assert listed == [
        "docs/",
        "docs/sub/",
        "docs/sub/deep.markdown",
        "docs/guide.md",
        "README.md",
    ]


def test_scan_tree_follows_inside_links_once(tmp_path: Path) -> None:
    base = tmp_path / "root"
    (base / "real").mkdir(parents=True)
    (base / "real" / "a.md").write_text("a")
    os.symlink(base / "real", base / "alias")
    listed = _flatten(paths.scan_tree(os.path.realpath(base))["children"])
    assert len([p for p in listed if p.endswith("a.md")]) == 1


def test_scan_tree_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(paths, "MAX_TREE_ENTRIES", 3)
    for i in range(10):
        (tmp_path / f"f{i}.md").write_text("x")
    result = paths.scan_tree(os.path.realpath(tmp_path))
    assert result["truncated"] is True
    assert len(result["children"]) == 3


def test_validate_root(tmp_path: Path) -> None:
    config = tmp_path / "config"
    (config / "docs").mkdir(parents=True)
    (tmp_path / "share").mkdir()
    (tmp_path / "file.md").write_text("x")
    assert paths.validate_root(str(tmp_path / "share"), str(config)) == os.path.realpath(
        tmp_path / "share"
    )
    # A subfolder of the configuration is fine...
    assert paths.validate_root(str(config / "docs") + "/", str(config))
    # ...not the configuration itself, nor a folder that contains it, nor the disk.
    for raw, reason in (
        (str(config), "forbidden"),
        (str(tmp_path), "forbidden"),
        (os.path.abspath(os.sep), "forbidden"),
        ("relative/path", "not_absolute"),
        ("", "not_absolute"),
        ("   ", "not_absolute"),
        ("/x\x00y", "not_absolute"),
        (str(tmp_path / "missing"), "not_found"),
        (str(tmp_path / "file.md"), "not_directory"),
    ):
        with pytest.raises(paths.RootInvalid) as err:
            paths.validate_root(raw, str(config))
        assert err.value.reason == reason, raw
