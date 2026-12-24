import asyncio
import json

from conftest import CHAT, STRANGER
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

MOTION = "telegram_alerts/motion_photo.yaml"
BUTTON = "telegram_alerts/run_button.yaml"


async def until(check, seconds=5):
    for _ in range(int(seconds / 0.05)):
        if check():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("timed out")


async def setup(hass, **motion):
    base = {"motion_sensor": "binary_sensor.motion", "camera": "camera.yard",
            "photo_folder": f"{hass.config.config_dir}/media/yard", "cooldown": 0}
    assert await async_setup_component(hass, "automation", {"automation": [
        {"use_blueprint": {"path": MOTION, "input": base | motion}},
        {"use_blueprint": {"path": BUTTON, "input": {
            "bot_event": hass.bot_event,
            "actions": [{"action": "input_boolean.turn_on",
                         "target": {"entity_id": "input_boolean.yard_light"}}]}}},
    ]})
    await hass.async_block_till_done()
    assert len(hass.states.async_entity_ids("automation")) == 2
    assert all(hass.states.get(e).state == "on" for e in hass.states.async_entity_ids("automation"))


async def move(hass):
    hass.states.async_set("binary_sensor.motion", "off")
    await asyncio.sleep(0.05)
    hass.states.async_set("binary_sensor.motion", "on")


async def test_photo_with_buttons(house, telegram):
    await setup(house)
    await move(house)
    await until(lambda: telegram.of("sendPhoto"))
    sent = telegram.of("sendPhoto")[0]
    assert sent["chat_id"] == str(CHAT)
    assert sent["caption"].startswith("Motion in the yard at ")
    assert b"\xff\xd8photo-1" in sent.values()
    row = json.loads(sent["reply_markup"])["inline_keyboard"][0]
    assert [(b["text"], b["callback_data"]) for b in row] == [
        ("Turn on the light", "/yard_light"), ("Ignore", "/ignore")]
    assert not telegram.of("sendMessage")


async def test_tap_turns_on_the_light(house, telegram):
    await setup(house)
    telegram.tap("/yard_light")
    await until(lambda: telegram.of("answerCallbackQuery"))
    assert house.states.get("input_boolean.yard_light").state == "on"
    assert telegram.of("answerCallbackQuery")[0]["text"] == "Light is on"


async def test_typed_command_works(house, telegram):
    await setup(house)
    telegram.type("/yard_light")
    await until(lambda: telegram.of("sendMessage"))
    assert house.states.get("input_boolean.yard_light").state == "on"


async def test_other_commands_and_strangers_do_nothing(house, telegram):
    await setup(house)
    telegram.tap("/ignore")
    telegram.tap("/yard_light", user=STRANGER)
    telegram.type("/yard_light", user=STRANGER)
    await until(lambda: telegram.updates.empty())
    await asyncio.sleep(0.6)
    assert house.states.get("input_boolean.yard_light").state == "off"
    assert not telegram.of("answerCallbackQuery")


async def test_camera_down_sends_text(house, telegram):
    await setup(house)
    house.camera.up = False
    house.camera.async_write_ha_state()
    await move(house)
    await until(lambda: telegram.of("sendMessage"))
    assert "could not be sent" in telegram.of("sendMessage")[0]["text"]
    assert not telegram.of("sendPhoto")


async def test_ai_line_is_added(house, telegram):
    asked = []

    async def answer(call):
        asked.append(call.data)
        return {"data": "A cat on the lawn. No person.", "conversation_id": "x"}

    house.services.async_register("ai_task", "generate_data", answer,
                                  supports_response=SupportsResponse.OPTIONAL)
    await setup(house, use_ai=True)
    await move(house)
    await until(lambda: telegram.of("sendPhoto"))
    assert telegram.of("sendPhoto")[0]["caption"].endswith(". A cat on the lawn. No person.")
    assert asked[0]["attachments"][0]["media_content_id"] == "media-source://camera/camera.yard"


async def test_ai_failure_still_sends_the_photo(house, telegram):
    async def broken(call):
        raise HomeAssistantError("AI is offline")

    house.services.async_register("ai_task", "generate_data", broken,
                                  supports_response=SupportsResponse.OPTIONAL)
    await setup(house, use_ai=True)
    await move(house)
    await until(lambda: telegram.of("sendPhoto"))


async def test_backup_runs_even_if_telegram_fails(house, telegram):
    got = []
    house.services.async_register("rest_command", "zalo_text", lambda c: got.append(c.data["message"]))
    telegram.photos_fail = True
    await setup(house, also_do=[{"action": "rest_command.zalo_text",
                                 "data": {"message": "{{ message }}"}}])
    await move(house)
    await until(lambda: got)
    assert got[0].startswith("Motion in the yard at ")


async def test_cooldown(house, telegram):
    await setup(house, cooldown=60)
    await move(house)
    await until(lambda: telegram.of("sendPhoto"))
    await move(house)
    await asyncio.sleep(0.5)
    assert len(telegram.of("sendPhoto")) == 1
