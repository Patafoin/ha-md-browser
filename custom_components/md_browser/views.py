"""HTTP view serving the images of a folder (the only file content not sent over WebSocket).

Reached through URLs signed by `websocket.sign_assets` (an <img> cannot send the bearer
token). The view checks the user again, reads through `paths.read_file` with the image
allowlist, and answers with headers that keep the file inert even if opened on its own:
fixed Content-Type, `nosniff`, and a sandboxing Content-Security-Policy (an SVG opened in a
tab runs no script on the Home Assistant origin). Every refusal is a 404 — never a 401,
which Home Assistant would count towards an IP ban.
"""

from __future__ import annotations

from aiohttp import web

from homeassistant.components.http import KEY_HASS_USER, HomeAssistantView
from homeassistant.helpers.http import KEY_HASS

from . import paths
from .access import readable_folder
from .const import ASSET_SIGNATURE_LIFETIME_S, ASSET_TYPES, ASSET_URL_PREFIX, MAX_ASSET_BYTES
from .websocket import log_refused

_ASSET_EXTENSIONS = frozenset(ASSET_TYPES)
_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": f"private, max-age={ASSET_SIGNATURE_LIFETIME_S}",
}


class AssetView(HomeAssistantView):
    url = ASSET_URL_PREFIX + "/{entry_id}/{path:.+}"
    name = "api:md_browser:asset"
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str, path: str) -> web.Response:
        hass = request.app[KEY_HASS]
        user = request.get(KEY_HASS_USER)
        if (data := readable_folder(hass, entry_id, user)) is None:
            raise web.HTTPNotFound
        try:
            content = await hass.async_add_executor_job(
                paths.read_file, data.root, path, _ASSET_EXTENSIONS, MAX_ASSET_BYTES
            )
        except paths.PathRefused:
            log_refused(user, path)
            raise web.HTTPNotFound from None
        except paths.FileMissing:
            raise web.HTTPNotFound from None
        except paths.FileTooLarge:
            raise web.HTTPRequestEntityTooLarge(
                max_size=MAX_ASSET_BYTES, actual_size=MAX_ASSET_BYTES + 1
            ) from None
        return web.Response(
            body=content,
            content_type=ASSET_TYPES[paths.extension(path)],
            headers=_HEADERS,
        )
