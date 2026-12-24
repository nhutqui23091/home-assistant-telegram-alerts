import json
from pathlib import Path

from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import Secrets, load_yaml

PACKAGES = Path(__file__).parent.parent / "packages"
TEXT = 'Có người & "mèo" ngoài sân #1'


async def test_whatsapp_and_zalo_requests(hass, aioclient_mock, tmp_path):
    (tmp_path / "secrets.yaml").write_text((PACKAGES / "secrets.example.yaml").read_text())
    (tmp_path / "p.yaml").write_text((PACKAGES / "chat_backup.yaml").read_text())
    config = load_yaml(str(tmp_path / "p.yaml"), Secrets(tmp_path))
    assert await async_setup_component(hass, "rest_command", config)

    aioclient_mock.get("https://api.callmebot.com/whatsapp.php", text="ok")
    aioclient_mock.post("https://bot-api.zaloplatforms.com/botYOUR_BOT_TOKEN/sendMessage", json={"ok": True})
    for name in ("whatsapp_text", "zalo_text"):
        await hass.services.async_call("rest_command", name, {"message": TEXT}, blocking=True)

    (_, whatsapp, *_), (_, _, body, _) = aioclient_mock.mock_calls
    assert whatsapp.query["text"] == TEXT
    assert json.loads(body) == {"chat_id": "YOUR_CHAT_ID", "text": TEXT}
