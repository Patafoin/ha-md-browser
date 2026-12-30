"""Config, options and reconfigure flows."""

from __future__ import annotations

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
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def _input(root: str, title: str = "Mes notes") -> dict:
    return {CONF_ROOT: root, CONF_TITLE: title, CONF_ICON: "mdi:notebook", CONF_ADMIN_ONLY: True}


async def _start(hass: HomeAssistant, user_input: dict):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


async def test_create_entry(hass: HomeAssistant, folder: Path) -> None:
    result = await _start(hass, _input(f"  {folder}  "))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Mes notes"
    assert result["data"] == {CONF_ROOT: str(folder), CONF_URL_PATH: "md-browser-mes-notes"}
    assert result["options"] == {
        CONF_TITLE: "Mes notes",
        CONF_ICON: "mdi:notebook",
        CONF_ADMIN_ONLY: True,
    }


@pytest.mark.parametrize(
    ("root", "error"),
    [
        ("relative/notes", "not_absolute"),
        ("/does/not/exist", "not_found"),
        ("CONFIG", "forbidden"),
        ("/", "forbidden"),
    ],
)
async def test_invalid_folder(hass: HomeAssistant, root: str, error: str) -> None:
    if root == "CONFIG":
        root = hass.config.config_dir
    result = await _start(hass, _input(root))
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_ROOT: error}


async def test_file_is_not_a_folder(hass: HomeAssistant, folder: Path) -> None:
    result = await _start(hass, _input(str(folder / "README.md")))
    assert result["errors"] == {CONF_ROOT: "not_directory"}


async def test_empty_title(hass: HomeAssistant, folder: Path) -> None:
    result = await _start(hass, _input(str(folder), "   "))
    assert result["errors"] == {CONF_TITLE: "title_required"}


async def test_same_folder_twice(hass: HomeAssistant, folder: Path) -> None:
    await _start(hass, _input(str(folder)))
    result = await _start(hass, _input(str(folder) + "/", "Other"))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_url_path_made_unique(hass: HomeAssistant, folder: Path, tmp_path: Path) -> None:
    other = tmp_path / "other"
    other.mkdir()
    await _start(hass, _input(str(folder), "Docs"))
    result = await _start(hass, _input(str(other), "Docs"))
    assert result["data"][CONF_URL_PATH] == "md-browser-docs-2"


async def test_options(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TITLE: "  Wiki  ", CONF_ICON: "mdi:book", CONF_ADMIN_ONLY: False},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {CONF_TITLE: "Wiki", CONF_ICON: "mdi:book", CONF_ADMIN_ONLY: False}
    assert entry.runtime_data.admin_only is False
    # The sidebar address does not move.
    assert entry.data[CONF_URL_PATH] == "md-browser-notes"


async def test_reconfigure(hass: HomeAssistant, entry: MockConfigEntry, tmp_path: Path) -> None:
    new = tmp_path / "new"
    new.mkdir()
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ROOT: "relative"}
    )
    assert result["errors"] == {CONF_ROOT: "not_absolute"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ROOT: str(new)}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data[CONF_ROOT] == str(new)
    assert entry.runtime_data.root == str(new.resolve())
