"""MD Browser: browse and read the Markdown files of a folder from the sidebar."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path

from homeassistant.components import panel_custom
from homeassistant.components.frontend import async_remove_panel
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from . import paths
from .const import (
    CONF_ADMIN_ONLY,
    CONF_ICON,
    CONF_ROOT,
    CONF_TITLE,
    CONF_URL_PATH,
    DEFAULT_ICON,
    DOMAIN,
    PANEL_ELEMENT,
    PANEL_JS_URL,
)
from .views import AssetView
from .websocket import async_register_commands

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_STATIC_REGISTERED = f"{DOMAIN}_static_registered"


@dataclass(frozen=True)
class MdBrowserData:
    """What a loaded entry serves: the real path of its folder and who may read it."""

    root: str
    url_path: str
    admin_only: bool


type MdBrowserConfigEntry = ConfigEntry[MdBrowserData]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async_register_commands(hass)
    hass.http.register_view(AssetView())
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MdBrowserConfigEntry) -> bool:
    try:
        root = await hass.async_add_executor_job(
            paths.validate_root, entry.data[CONF_ROOT], hass.config.config_dir
        )
    except paths.RootInvalid as err:
        if err.reason in ("not_found", "not_readable"):
            # A network share or a disk not mounted yet: try again later.
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN, translation_key="root_unavailable"
            ) from err
        raise ConfigEntryError(translation_domain=DOMAIN, translation_key="root_invalid") from err

    admin_only = entry.options.get(CONF_ADMIN_ONLY, True)
    entry.runtime_data = MdBrowserData(
        root=root, url_path=entry.data[CONF_URL_PATH], admin_only=admin_only
    )

    await _async_register_static(hass)
    version = (await async_get_integration(hass, DOMAIN)).version
    try:
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=entry.data[CONF_URL_PATH],
            webcomponent_name=PANEL_ELEMENT,
            sidebar_title=entry.options.get(CONF_TITLE, entry.title),
            sidebar_icon=entry.options.get(CONF_ICON, DEFAULT_ICON),
            module_url=f"{PANEL_JS_URL}?v={version}",
            config={"entry_id": entry.entry_id},
            # Hides the entry from the sidebar of non-admins; the WebSocket commands and the
            # image view check it again on every request (a hidden page is still reachable).
            require_admin=admin_only,
        )
    except ValueError as err:  # another panel already uses this URL
        raise ConfigEntryError(translation_domain=DOMAIN, translation_key="url_conflict") from err

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MdBrowserConfigEntry) -> bool:
    async_remove_panel(hass, entry.data[CONF_URL_PATH], warn_if_unknown=False)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: MdBrowserConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_register_static(hass: HomeAssistant) -> None:
    if hass.data.get(_STATIC_REGISTERED):
        # Static paths cannot be unregistered: once per Home Assistant process.
        return
    www = Path(__file__).parent / "www"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(PANEL_JS_URL, str(www / "md-browser-panel.js"), False)]
    )
    hass.data[_STATIC_REGISTERED] = True
