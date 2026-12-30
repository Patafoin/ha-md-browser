"""Fixtures for MD Browser tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.md_browser.const import (
    CONF_ADMIN_ONLY,
    CONF_ICON,
    CONF_ROOT,
    CONF_TITLE,
    CONF_URL_PATH,
    DOMAIN,
)
from homeassistant.core import HomeAssistant


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A folder of notes, a secret next to it and a link that tries to reach it."""
    root = tmp_path / "notes"
    (root / "guide" / "img").mkdir(parents=True)
    (root / "README.md").write_text("# Home\n\nSee [the guide](guide/setup.md).\n")
    (root / "guide" / "setup.md").write_text(
        "# Setup\n\n![logo](img/logo.png) [up](../README.md) [escape](../../secret.md)\n"
    )
    (root / "guide" / "img" / "logo.png").write_bytes(b"\x89PNG fake")
    (root / "guide" / "img" / "draw.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    )
    (root / "big.md").write_text("x" * 10)
    (tmp_path / "secret.md").write_text("# Secret\n")
    os.symlink(tmp_path / "secret.md", root / "guide" / "link.md")
    return root


def make_entry(folder: Path, *, admin_only: bool = True) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Notes",
        unique_id=os.path.normcase(os.path.realpath(folder)),
        data={CONF_ROOT: str(folder), CONF_URL_PATH: "md-browser-notes"},
        options={CONF_TITLE: "Notes", CONF_ICON: "mdi:notebook", CONF_ADMIN_ONLY: admin_only},
    )


@pytest.fixture
async def entry(hass: HomeAssistant, folder: Path) -> MockConfigEntry:
    entry = make_entry(folder)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
async def open_entry(hass: HomeAssistant, folder: Path) -> MockConfigEntry:
    """Same folder, opened to every user."""
    entry = make_entry(folder, admin_only=False)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
