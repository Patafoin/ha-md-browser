"""Image view: signed URLs, access rights, inert responses."""

from __future__ import annotations

from datetime import timedelta
import re

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def _signed_image_url(hass, hass_ws_client, entry, token=None) -> str:
    client = await hass_ws_client(hass, token) if token else await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "md_browser/page", "entry_id": entry.entry_id, "path": "guide/setup.md"}
    )
    msg = await client.receive_json()
    return re.search(r'src="([^"]+)"', msg["result"]["html"]).group(1).replace("&amp;", "&")


async def test_signed_image(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, hass_client_no_auth
) -> None:
    url = await _signed_image_url(hass, hass_ws_client, entry)
    client = await hass_client_no_auth()
    resp = await client.get(url)
    assert resp.status == 200
    assert await resp.read() == b"\x89PNG fake"
    assert resp.headers["Content-Type"] == "image/png"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert "sandbox" in resp.headers["Content-Security-Policy"]
    assert "default-src 'none'" in resp.headers["Content-Security-Policy"]


async def test_signature_bound_to_path(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, hass_client_no_auth
) -> None:
    """A signature for one image does not open another file."""
    url = await _signed_image_url(hass, hass_ws_client, entry)
    other = url.replace("guide/img/logo.png", "guide/img/draw.svg")
    client = await hass_client_no_auth()
    assert (await client.get(other)).status == 401


@pytest.mark.parametrize(
    "path",
    [
        "guide/setup.md",  # a page is not an image
        "guide/link.md",
        "../secret.md",
        "guide/%2e%2e/%2e%2e/secret.md",
        "missing.png",
        ".hidden.png",
    ],
)
async def test_refused_paths_are_404(
    hass: HomeAssistant, entry: MockConfigEntry, hass_client, path: str
) -> None:
    client = await hass_client()
    resp = await client.get(f"/api/md_browser/asset/{entry.entry_id}/{path}")
    assert resp.status == 404


async def test_svg_is_sandboxed(hass: HomeAssistant, entry: MockConfigEntry, hass_client) -> None:
    client = await hass_client()
    resp = await client.get(f"/api/md_browser/asset/{entry.entry_id}/guide/img/draw.svg")
    assert resp.status == 200
    assert resp.headers["Content-Type"] == "image/svg+xml"
    assert "sandbox" in resp.headers["Content-Security-Policy"]


async def test_non_admin_gets_404(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client_no_auth,
    hass_read_only_access_token,
) -> None:
    token = hass.auth.async_validate_access_token(hass_read_only_access_token)
    url = async_sign_path(
        hass,
        f"/api/md_browser/asset/{entry.entry_id}/guide/img/logo.png",
        timedelta(minutes=1),
        refresh_token_id=token.id,
    )
    client = await hass_client_no_auth()
    assert (await client.get(url)).status == 404


async def test_non_admin_allowed_when_opened(
    hass: HomeAssistant,
    open_entry: MockConfigEntry,
    hass_ws_client,
    hass_client_no_auth,
    hass_read_only_access_token,
) -> None:
    url = await _signed_image_url(hass, hass_ws_client, open_entry, hass_read_only_access_token)
    client = await hass_client_no_auth()
    assert (await client.get(url)).status == 200


async def test_unknown_entry_is_404(
    hass: HomeAssistant, entry: MockConfigEntry, hass_client
) -> None:
    client = await hass_client()
    resp = await client.get("/api/md_browser/asset/nope/guide/img/logo.png")
    assert resp.status == 404
