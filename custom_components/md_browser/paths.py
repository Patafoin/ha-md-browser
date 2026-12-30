"""Everything that touches the filesystem, and the only place that does.

Security model: the browser never sends a filesystem path, only a path *relative to the
configured folder*, written with "/" whatever the operating system. Every request goes
through `resolve()`, which:

1. refuses anything that is not a plain relative path made of ordinary names: absolute
   paths, drive letters, "..", ".", empty segments, backslashes, colons (Windows drives and
   NTFS streams), control characters, hidden names (".git", ".obsidian", ".env"...);
2. resolves symbolic links (`realpath`) and checks that the result is still inside the
   real path of the configured folder. A link that points outside is refused, a link that
   stays inside is followed.

`read_file()` then opens the result without following a last-minute link (O_NOFOLLOW),
refuses anything that is not a regular file (FIFO, device: a read would block or never
end), checks the size, and — on Linux and macOS — asks the kernel which file was really
opened and checks it again. That closes the window between the check and the open, should
someone be able to swap a folder for a link in the meantime.

Only Markdown files and a fixed list of image types are ever read. Error messages never
contain an absolute path.

All functions here are blocking: call them from an executor job.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
import re
import stat
import sys
from typing import Any

from .const import MARKDOWN_EXTENSIONS, MAX_RELATIVE_PATH_LENGTH, MAX_TREE_DEPTH, MAX_TREE_ENTRIES


class PathRefused(Exception):
    """The relative path is not acceptable (malformed, hidden, or outside the folder)."""


class FileMissing(Exception):
    """Nothing readable at this path."""


class FileTooLarge(Exception):
    """The file is larger than the limit for its type."""


class RootInvalid(Exception):
    """The configured folder cannot be used. `reason` is a translation key."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


_FORBIDDEN_CHARS = re.compile(r'[\x00-\x1f\x7f\\:*?"<>|]')
_MAX_NAME = 255


def _is_acceptable_name(name: str) -> bool:
    return (
        bool(name)
        and name not in (".", "..")
        and not name.startswith(".")
        and len(name) <= _MAX_NAME
        and _FORBIDDEN_CHARS.search(name) is None
    )


def split_relative(rel: str) -> list[str]:
    """Check a relative path sent by the browser and return its segments ("" = the folder)."""
    if not isinstance(rel, str) or len(rel) > MAX_RELATIVE_PATH_LENGTH:
        raise PathRefused
    if rel == "":
        return []
    parts = rel.split("/")
    if not all(_is_acceptable_name(part) for part in parts):
        raise PathRefused
    return parts


def _norm(path: str) -> str:
    return os.path.normcase(path)


def is_within(root: str, path: str) -> bool:
    """True if `path` is `root` or below it. Both must be real (resolved) absolute paths."""
    try:
        return _norm(os.path.commonpath([root, path])) == _norm(root)
    except ValueError:  # different drives on Windows, or relative/absolute mix
        return False


def resolve(root: str, rel: str) -> str:
    """Real absolute path for `rel`, guaranteed inside `root` (which must already be real)."""
    parts = split_relative(rel)
    real = os.path.realpath(os.path.join(root, *parts))
    if not is_within(root, real):
        raise PathRefused
    return real


def extension(name: str) -> str:
    return os.path.splitext(name)[1].lower()


def validate_root(raw: str, config_dir: str) -> str:
    """Check the folder typed in the config flow and return its real path."""
    if not isinstance(raw, str) or not raw.strip() or "\x00" in raw:
        raise RootInvalid("not_absolute")
    path = os.path.expanduser(raw.strip())
    if not os.path.isabs(path):
        raise RootInvalid("not_absolute")
    real = os.path.realpath(path)
    if not os.path.exists(real):
        raise RootInvalid("not_found")
    if not os.path.isdir(real):
        raise RootInvalid("not_directory")
    if not os.access(real, os.R_OK | os.X_OK):
        raise RootInvalid("not_readable")
    # The whole disk, or the Home Assistant configuration (or a folder that contains it):
    # far too broad, whatever is inside. A subfolder of the configuration is accepted.
    if os.path.dirname(real) == real:
        raise RootInvalid("forbidden")
    config_real = os.path.realpath(config_dir)
    if is_within(real, config_real):
        raise RootInvalid("forbidden")
    return real


# --- Reading ----------------------------------------------------------------------------------

_OPEN_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_NONBLOCK", 0)
    | getattr(os, "O_BINARY", 0)
    | getattr(os, "O_CLOEXEC", 0)
)


def _opened_path(fd: int) -> str | None:
    """Path of the file the kernel actually opened, when the OS can tell."""
    if sys.platform.startswith("linux"):
        try:
            return os.readlink(f"/proc/self/fd/{fd}")
        except OSError:
            return None
    if sys.platform == "darwin":
        import fcntl

        try:
            raw = fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024))  # type: ignore[attr-defined]
        except (OSError, AttributeError):
            return None
        return os.fsdecode(raw.split(b"\0", 1)[0])
    return None


def read_file(root: str, rel: str, extensions: frozenset[str] | set[str], max_bytes: int) -> bytes:
    """Read a file of one of the allowed types below the folder, with every check above."""
    parts = split_relative(rel)
    if not parts or extension(parts[-1]) not in extensions:
        raise PathRefused
    real = resolve(root, rel)
    # A link inside the folder named "a.md" towards "secrets.yaml": refused, the real name counts.
    if extension(real) not in extensions:
        raise PathRefused
    try:
        fd = os.open(real, _OPEN_FLAGS)
    except FileNotFoundError as err:
        raise FileMissing from err
    except OSError as err:  # ELOOP (swapped for a link), EACCES, EISDIR...
        raise FileMissing from err
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise FileMissing
        opened = _opened_path(fd)
        if opened is not None and not is_within(root, os.path.realpath(opened)):
            raise PathRefused
        if info.st_size > max_bytes:
            raise FileTooLarge
        if hasattr(os, "set_blocking"):
            os.set_blocking(fd, True)
        chunks: list[bytes] = []
        remaining = max_bytes + 1
        while remaining > 0:
            chunk = os.read(fd, min(remaining, 1024 * 1024))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
        if len(data) > max_bytes:  # grew since fstat
            raise FileTooLarge
        return data
    finally:
        os.close(fd)


def kind_of(root: str, rel: str) -> str | None:
    """'markdown', 'asset', 'dir' or None (missing / not shown), for a path already allowed."""
    try:
        real = resolve(root, rel)
    except PathRefused:
        return None
    if os.path.isdir(real):
        return "dir"
    if not os.path.isfile(real):
        return None
    return extension(real)


# --- Tree -------------------------------------------------------------------------------------

_DIGITS = re.compile(r"(\d+)")


def _natural_key(name: str) -> list[Any]:
    return [int(p) if p.isdigit() else p.casefold() for p in _DIGITS.split(name)]


@dataclass
class _Scan:
    root: str
    entries: int = 0
    truncated: bool = False
    visited: set[str] = field(default_factory=set)


def _scan_dir(scan: _Scan, real_dir: str, rel_dir: str, depth: int) -> list[dict[str, Any]]:
    if depth > MAX_TREE_DEPTH:
        scan.truncated = True
        return []
    try:
        with os.scandir(real_dir) as iterator:
            entries = sorted(iterator, key=lambda e: _natural_key(e.name))
    except OSError:
        return []

    dirs: list[dict[str, Any]] = []
    files: list[dict[str, Any]] = []
    for entry in entries:
        if scan.entries >= MAX_TREE_ENTRIES:
            scan.truncated = True
            break
        scan.entries += 1
        if not _is_acceptable_name(entry.name):
            continue
        rel = f"{rel_dir}/{entry.name}" if rel_dir else entry.name
        try:
            real = os.path.realpath(entry.path) if entry.is_symlink() else entry.path
            if not is_within(scan.root, real):
                continue
            if entry.is_dir(follow_symlinks=True):
                key = _norm(os.path.realpath(real))
                if key in scan.visited:  # link loop, or the same folder twice
                    continue
                scan.visited.add(key)
                children = _scan_dir(scan, real, rel, depth + 1)
                if children:  # folders without any Markdown file are not shown
                    dirs.append({"name": entry.name, "path": rel, "children": children})
            elif (
                entry.is_file(follow_symlinks=True)
                and extension(entry.name) in MARKDOWN_EXTENSIONS
                and extension(real) in MARKDOWN_EXTENSIONS
            ):
                files.append({"name": entry.name, "path": rel})
        except OSError:
            continue
    return dirs + files


def scan_tree(root: str) -> dict[str, Any]:
    """Folders and Markdown files below `root`, as nested dicts with relative paths."""
    scan = _Scan(root=root, visited={_norm(root)})
    children = _scan_dir(scan, root, "", 0)
    return {"children": children, "truncated": scan.truncated}
