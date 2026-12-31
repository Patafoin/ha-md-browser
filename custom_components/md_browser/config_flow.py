"""Config flow: one entry per folder, each with its own sidebar entry."""

from __future__ import annotations

import os
from typing import Any

import voluptuous as vol

from homeassistant.components.frontend import DATA_PANELS
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import BooleanSelector, IconSelector, TextSelector
from homeassistant.util import slugify

from . import paths
from .const import (
    CONF_ADMIN_ONLY,
    CONF_ICON,
    CONF_ROOT,
    CONF_TITLE,
    CONF_URL_PATH,
    DEFAULT_ICON,
    DOMAIN,
    URL_PATH_PREFIX,
)

_MAX_TITLE = 64


async def _async_check_root(hass: HomeAssistant, raw: str) -> tuple[str | None, str | None]:
    """(unique id, None) if the folder is usable, else (None, translation key of the error)."""
    try:
        real = await hass.async_add_executor_job(paths.validate_root, raw, hass.config.config_dir)
    except paths.RootInvalid as err:
        return None, err.reason
    return os.path.normcase(real), None


def _clean_title(raw: str) -> str:
    return " ".join(str(raw).split())[:_MAX_TITLE]


def _settings_schema(defaults: dict[str, Any]) -> dict:
    return {
        vol.Required(CONF_TITLE, default=defaults.get(CONF_TITLE, "")): TextSelector(),
        vol.Required(CONF_ICON, default=defaults.get(CONF_ICON, DEFAULT_ICON)): IconSelector(),
        vol.Required(CONF_ADMIN_ONLY, default=defaults.get(CONF_ADMIN_ONLY, True)): (
            BooleanSelector()
        ),
    }


class MdBrowserConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a folder."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> MdBrowserOptionsFlow:
        return MdBrowserOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            title = _clean_title(user_input[CONF_TITLE])
            unique_id, error = await _async_check_root(self.hass, user_input[CONF_ROOT])
            if error:
                errors[CONF_ROOT] = error
            elif not title:
                errors[CONF_TITLE] = "title_required"
            else:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_ROOT: user_input[CONF_ROOT].strip(),
                        CONF_URL_PATH: self._free_url_path(title),
                    },
                    options={
                        CONF_TITLE: title,
                        CONF_ICON: user_input[CONF_ICON],
                        CONF_ADMIN_ONLY: user_input[CONF_ADMIN_ONLY],
                    },
                )
        defaults = user_input or {CONF_TITLE: "Documentation"}
        schema = vol.Schema(
            {
                vol.Required(CONF_ROOT, default=defaults.get(CONF_ROOT, "")): TextSelector(),
                **_settings_schema(defaults),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Point an existing entry at another folder (its sidebar URL stays)."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            unique_id, error = await _async_check_root(self.hass, user_input[CONF_ROOT])
            if error:
                errors[CONF_ROOT] = error
            elif any(
                other.unique_id == unique_id and other.entry_id != entry.entry_id
                for other in self._async_current_entries(include_ignore=False)
            ):
                return self.async_abort(reason="already_configured")
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=unique_id,
                    data_updates={CONF_ROOT: user_input[CONF_ROOT].strip()},
                )
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_ROOT, default=(user_input or entry.data).get(CONF_ROOT, "")
                ): TextSelector()
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)

    def _free_url_path(self, title: str) -> str:
        """Sidebar URL from the title, made unique; fixed for the life of the entry."""
        base = URL_PATH_PREFIX + (slugify(title, separator="-") or "docs")
        taken = set(self.hass.data.get(DATA_PANELS, {})) | {
            entry.data.get(CONF_URL_PATH) for entry in self._async_current_entries()
        }
        candidate, number = base, 2
        while candidate in taken:
            candidate, number = f"{base}-{number}", number + 1
        return candidate


class MdBrowserOptionsFlow(OptionsFlowWithReload):
    """Sidebar title, icon and who may read the folder (saving reloads the entry)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            title = _clean_title(user_input[CONF_TITLE])
            if not title:
                errors[CONF_TITLE] = "title_required"
            else:
                return self.async_create_entry(data={**user_input, CONF_TITLE: title})
        defaults = user_input or {
            CONF_TITLE: self.config_entry.options.get(CONF_TITLE, self.config_entry.title),
            CONF_ICON: self.config_entry.options.get(CONF_ICON, DEFAULT_ICON),
            CONF_ADMIN_ONLY: self.config_entry.options.get(CONF_ADMIN_ONLY, True),
        }
        return self.async_show_form(
            step_id="init", data_schema=vol.Schema(_settings_schema(defaults)), errors=errors
        )
