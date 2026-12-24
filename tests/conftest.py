"""Real Home Assistant + its real Telegram integration, against a fake Telegram server."""

import asyncio
import shutil
from pathlib import Path

import pytest
from aiohttp import web
from homeassistant.components.camera import Camera
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    setup_test_component_platform,
)

ROOT = Path(__file__).parent.parent
CHAT, STRANGER, TOKEN = 1111, 9999, "42:TEST"


class FakeTelegram:
    def __init__(self):
        self.sent, self.updates, self.n = [], asyncio.Queue(), 0
        self.photos_fail = False

    def of(self, method):
        return [d for m, d in self.sent if m == method]

    def tap(self, command, user=CHAT):
        self._push(user, callback_query={
            "id": str(7000 + self.n), "chat_instance": "1", "data": command,
            "from": self._user(user), "message": self._msg(user)})

    def type(self, text, user=CHAT):
        self._push(user, message={**self._msg(user), "text": text, "entities": [
            {"type": "bot_command", "offset": 0, "length": len(text)}]})

    def _push(self, user, **body):
        self.n += 1
        self.updates.put_nowait({"update_id": self.n, **body})

    def _user(self, i):
        return {"id": i, "is_bot": False, "first_name": "T"}

    def _msg(self, i):
        return {"message_id": 5, "date": 1700000000, "from": self._user(i),
                "chat": {"id": i, "type": "private", "first_name": "T"}}

    async def handle(self, request):
        method = request.match_info["method"]
        data = {}
        for k, v in (await request.post()).items():
            data[k] = v.file.read() if isinstance(v, web.FileField) else v
        if method == "getUpdates":
            try:
                return self._ok([await asyncio.wait_for(self.updates.get(), 0.2)])
            except TimeoutError:
                return self._ok([])
        self.sent.append((method, data))
        if method == "getMe":
            return self._ok({"id": 42, "is_bot": True, "first_name": "bot", "username": "bot"})
        if method == "sendPhoto" and self.photos_fail:
            return web.json_response(
                {"ok": False, "error_code": 400, "description": "Bad Request"}, status=400)
        if method in ("sendPhoto", "sendMessage"):
            return self._ok(self._msg(CHAT))
        return self._ok(True)

    def _ok(self, result):
        return web.json_response({"ok": True, "result": result})


class YardCamera(Camera):
    _attr_name = "Yard"
    image, up = b"\xff\xd8photo-1", True

    @property
    def available(self):
        return self.up

    async def async_camera_image(self, width=None, height=None):
        return self.image


@pytest.fixture
async def telegram(socket_enabled):
    fake = FakeTelegram()
    app = web.Application()
    app.router.add_route("*", "/bot{token}/{method}", fake.handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    fake.url = f"http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}"
    yield fake
    await runner.cleanup()


@pytest.fixture
async def house(hass, telegram, tmp_path):
    hass.config.config_dir = str(tmp_path)
    hass.config.allowlist_external_dirs = {str(tmp_path / "media")}
    shutil.copytree(ROOT / "blueprints", tmp_path / "blueprints")
    hass.camera = YardCamera()
    setup_test_component_platform(hass, "camera", [hass.camera])
    assert await async_setup_component(hass, "camera", {"camera": {"platform": "test"}})
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"yard_light": None}})
    entry = MockConfigEntry(
        domain="telegram_bot", title="bot", minor_version=2,
        data={"platform": "polling", "api_key": TOKEN, "api_endpoint": telegram.url},
        options={"parse_mode": "markdown"},
        subentries_data=[ConfigSubentryData(
            data={"chat_id": CHAT}, subentry_type="allowed_chat_ids", title="me",
            unique_id=str(CHAT))])
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    hass.states.async_set("binary_sensor.motion", "off")
    await hass.async_block_till_done()
    hass.bot_event = next(e for e in hass.states.async_entity_ids("event"))
    yield hass
    await hass.config_entries.async_unload(entry.entry_id)
