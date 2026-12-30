"""Setup, sidebar panel, unload."""

from __future__ import annotations

from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.md_browser.const import CONF_ROOT, CONF_URL_PATH, DOMAIN
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .conftest import make_entry

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_setup_registers_panel(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert entry.state is ConfigEntryState.LOADED
    panel = hass.data[DATA_PANELS]["md-browser-notes"]
    assert panel.sidebar_title == "Notes"
    assert panel.sidebar_icon == "mdi:notebook"
    assert panel.require_admin is True
    assert panel.config["_panel_custom"]["name"] == "md-browser-panel"
    assert panel.config["entry_id"] == entry.entry_id


async def test_open_entry_panel_visible_to_all(
    hass: HomeAssistant, open_entry: MockConfigEntry
) -> None:
    assert hass.data[DATA_PANELS]["md-browser-notes"].require_admin is False


async def test_unload_removes_panel(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert "md-browser-notes" not in hass.data[DATA_PANELS]


async def test_missing_folder_retries(hass: HomeAssistant, tmp_path: Path) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_ROOT: str(tmp_path / "not-mounted"), CONF_URL_PATH: "md-browser-x"},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "md-browser-x" not in hass.data.get(DATA_PANELS, {})


async def test_forbidden_folder_fails(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_ROOT: hass.config.config_dir, CONF_URL_PATH: "md-browser-x"}
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR


async def test_url_conflict_fails(hass: HomeAssistant, folder: Path) -> None:
    first = make_entry(folder)
    first.add_to_hass(hass)
    assert await hass.config_entries.async_setup(first.entry_id)
    second = make_entry(folder)
    second.add_to_hass(hass)
    await hass.config_entries.async_setup(second.entry_id)
    assert second.state is ConfigEntryState.SETUP_ERROR
    # The first entry keeps its panel.
    assert hass.data[DATA_PANELS]["md-browser-notes"].config["entry_id"] == first.entry_id
