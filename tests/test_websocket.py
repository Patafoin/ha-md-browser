"""WebSocket API: tree, pages, access rights."""

from __future__ import annotations

import re

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def _call(client, **msg):
    await client.send_json_auto_id(msg)
    return await client.receive_json()


async def test_tree(hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client) -> None:
    client = await hass_ws_client(hass)
    msg = await _call(client, type="md_browser/tree", entry_id=entry.entry_id)
    assert msg["success"]
    tree = msg["result"]
    assert tree["truncated"] is False
    names = [n["name"] for n in tree["children"]]
    assert names == ["guide", "big.md", "README.md"]
    guide = tree["children"][0]
    # The link towards the secret outside the folder is not listed.
    assert [n["path"] for n in guide["children"]] == ["guide/setup.md"]


async def test_page(hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client) -> None:
    client = await hass_ws_client(hass)
    msg = await _call(
        client, type="md_browser/page", entry_id=entry.entry_id, path="guide/setup.md"
    )
    assert msg["success"], msg
    html = msg["result"]["html"]
    assert '<h1 id="md-setup">Setup</h1>' in html
    assert 'href="/md-browser-notes/README.md"' in html
    # The escaping link has lost its URL.
    assert re.search(r"<a[^>]*>escape</a>", html)
    assert "secret" not in html.lower().replace(">escape<", "")
    src = re.search(r'src="([^"]+)"', html).group(1)
    assert src.startswith(f"/api/md_browser/asset/{entry.entry_id}/guide/img/logo.png?authSig=")


@pytest.mark.parametrize(
    "path",
    [
        "../secret.md",
        "guide/../../secret.md",
        "guide/link.md",
        "/etc/passwd",
        "guide/img/logo.png",
        "missing.md",
        "guide",
        "",
        "guide\\setup.md",
    ],
)
async def test_page_refused(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, path: str
) -> None:
    client = await hass_ws_client(hass)
    msg = await _call(client, type="md_browser/page", entry_id=entry.entry_id, path=path)
    assert not msg["success"]
    assert msg["error"]["code"] == "not_found"
    assert "/" not in msg["error"]["message"]  # never a filesystem path


async def test_page_too_large(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, monkeypatch
) -> None:
    monkeypatch.setattr("custom_components.md_browser.websocket.MAX_MARKDOWN_BYTES", 5)
    client = await hass_ws_client(hass)
    msg = await _call(client, type="md_browser/page", entry_id=entry.entry_id, path="big.md")
    assert msg["error"]["code"] == "too_large"


async def test_non_admin_refused_by_default(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client, hass_read_only_access_token
) -> None:
    client = await hass_ws_client(hass, hass_read_only_access_token)
    for msg in (
        {"type": "md_browser/tree", "entry_id": entry.entry_id},
        {"type": "md_browser/page", "entry_id": entry.entry_id, "path": "README.md"},
    ):
        result = await _call(client, **msg)
        assert not result["success"]
        assert result["error"]["code"] == "not_found"


async def test_non_admin_allowed_when_opened(
    hass: HomeAssistant, open_entry: MockConfigEntry, hass_ws_client, hass_read_only_access_token
) -> None:
    client = await hass_ws_client(hass, hass_read_only_access_token)
    msg = await _call(
        client, type="md_browser/page", entry_id=open_entry.entry_id, path="README.md"
    )
    assert msg["success"]


async def test_unknown_entry(hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client) -> None:
    client = await hass_ws_client(hass)
    msg = await _call(client, type="md_browser/tree", entry_id="nope")
    assert msg["error"]["code"] == "not_found"


async def test_unloaded_entry(hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client) -> None:
    await hass.config_entries.async_unload(entry.entry_id)
    client = await hass_ws_client(hass)
    msg = await _call(client, type="md_browser/tree", entry_id=entry.entry_id)
    assert msg["error"]["code"] == "not_found"


async def test_invalid_payload(hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client) -> None:
    client = await hass_ws_client(hass)
    msg = await _call(client, type="md_browser/page", entry_id=entry.entry_id, path=["a"])
    assert msg["error"]["code"] == "invalid_format"
