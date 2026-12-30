"""WebSocket API used by the panel.

`md_browser/tree` lists the folders and Markdown files; `md_browser/page` returns one page
as sanitized HTML. Both check, on every call, that the user may read the folder; paths are
relative to the folder and checked by `paths`. Errors never reveal a filesystem path.
"""

from __future__ import annotations

from datetime import timedelta
from html import escape
import logging
import re
from typing import Any
from urllib.parse import quote

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant, callback

from . import paths, render
from .access import readable_folder
from .const import (
    ASSET_SIGNATURE_LIFETIME_S,
    ASSET_URL_PREFIX,
    DOMAIN,
    MARKDOWN_EXTENSIONS,
    MAX_MARKDOWN_BYTES,
    MAX_RELATIVE_PATH_LENGTH,
)

_LOGGER = logging.getLogger(__name__)

ERR_NOT_FOUND = "not_found"
ERR_TOO_LARGE = "too_large"

_ENTRY_ID = vol.All(str, vol.Length(min=1, max=64))
_REL_PATH = vol.All(str, vol.Length(max=MAX_RELATIVE_PATH_LENGTH))


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_tree)
    websocket_api.async_register_command(hass, ws_page)


def _folder(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict):
    if (data := readable_folder(hass, msg["entry_id"], connection.user)) is None:
        # Unknown entry and forbidden entry look the same from outside.
        connection.send_error(msg["id"], ERR_NOT_FOUND, "Folder not found")
    return data


def log_refused(user: Any, rel: str) -> None:
    _LOGGER.warning(
        "Refused path %r requested by user %s",
        rel[:200],
        getattr(user, "name", None) or getattr(user, "id", "?"),
    )


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/tree", vol.Required("entry_id"): _ENTRY_ID}
)
@websocket_api.async_response
async def ws_tree(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    if (data := _folder(hass, connection, msg)) is None:
        return
    tree = await hass.async_add_executor_job(paths.scan_tree, data.root)
    connection.send_result(msg["id"], tree)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/page",
        vol.Required("entry_id"): _ENTRY_ID,
        vol.Required("path"): _REL_PATH,
    }
)
@websocket_api.async_response
async def ws_page(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    if (data := _folder(hass, connection, msg)) is None:
        return
    rel: str = msg["path"]
    try:
        page = await hass.async_add_executor_job(_load_page, data.root, rel, data.url_path)
    except paths.PathRefused:
        log_refused(connection.user, rel)
        connection.send_error(msg["id"], ERR_NOT_FOUND, "File not found")
        return
    except paths.FileMissing:
        connection.send_error(msg["id"], ERR_NOT_FOUND, "File not found")
        return
    except paths.FileTooLarge:
        connection.send_error(msg["id"], ERR_TOO_LARGE, "File too large")
        return

    html = sign_assets(
        hass, page, entry_id=msg["entry_id"], refresh_token_id=connection.refresh_token_id
    )
    connection.send_result(msg["id"], {"path": rel, "html": html})


def _load_page(root: str, rel: str, url_path: str) -> render.RenderedPage:
    data = paths.read_file(root, rel, MARKDOWN_EXTENSIONS, MAX_MARKDOWN_BYTES)
    return render.to_html(render.decode(data), root=root, rel_path=rel, panel_url=f"/{url_path}")


@callback
def sign_assets(
    hass: HomeAssistant,
    page: render.RenderedPage,
    *,
    entry_id: str,
    refresh_token_id: str | None,
) -> str:
    """Replace the image placeholders with URLs signed for the user who asked for the page.

    Every image URL is signed: an unsigned request to /api would be a 401, and Home Assistant
    counts 401s towards banning the client's IP address.
    """
    lifetime = timedelta(seconds=ASSET_SIGNATURE_LIFETIME_S)
    # Without a token of its own, Home Assistant would sign for a shared system user:
    # rather no image than a URL that is not tied to the reader.
    signed = (
        []
        if not refresh_token_id
        else [
            async_sign_path(
                hass,
                f"{ASSET_URL_PREFIX}/{entry_id}/{quote(rel)}",
                lifetime,
                refresh_token_id=refresh_token_id,
            )
            for rel in page.assets
        ]
    )

    def _replace(match: re.Match[str]) -> str:
        index = int(match.group(2))
        url = signed[index] if index < len(signed) else ""
        return f'{match.group(1)}="{escape(url)}"'

    return render.ASSET_PLACEHOLDER_RE.sub(_replace, page.html)
