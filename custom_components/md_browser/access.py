"""Who may read a folder. Checked on every request, WebSocket and HTTP alike."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.auth.models import User
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .const import DOMAIN

if TYPE_CHECKING:
    from . import MdBrowserData


def readable_folder(hass: HomeAssistant, entry_id: Any, user: User | None) -> MdBrowserData | None:
    """The folder of a loaded entry if `user` may read it, else None (same answer for both).

    "Admin only" is the default: a folder is opened to every user only on request, in the
    options. Hiding the sidebar entry is not enough, so the check lives here.
    """
    if user is None or not isinstance(entry_id, str):
        return None
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        return None
    data: MdBrowserData = entry.runtime_data
    if data.admin_only and not user.is_admin:
        return None
    return data
