# Home Assistant Telegram Alerts

Your house sends you a photo when something moves. You tap a button to turn on the light.

![A yard photo in a chat with two buttons, then the same yard with the light on](images/alert.png)

Two blueprints for [Home Assistant](https://www.home-assistant.io/). Fill in a form, no code to write.

- **Photo and buttons** in Telegram when a motion sensor goes off
- **Tap or type** a command to run any Home Assistant action
- **Optional AI line** such as "A cat on the lawn. No person."
- **Optional text copy** to WhatsApp or Zalo

Your home network stays closed: Home Assistant asks Telegram for new messages, so nothing has to be open to the internet.

## Install

You need a camera and a motion sensor in Home Assistant, and a Telegram account. **Update Home Assistant to 2026.12.2 or later first.** It fixes a [critical security problem](https://www.home-assistant.io/blog/2026/12/11/critical-security-update-in-home-assistant-2026-12-2/).

### 1. Connect Telegram

1. In Telegram, open **@BotFather**, send `/newbot` and pick a name. Keep the token private, like a password.
2. Open **@id_bot** and send `/start` to get your chat ID.
3. Open your new bot and send `/start`.
4. In Home Assistant, go to **Settings > Devices & services > Add integration > Telegram bot**. Choose **Polling** and paste the token.
5. On the new entry, open **⋮ > Add allowed chat ID** and paste your chat ID. Messages from anyone else are ignored.

### 2. Add the photo alert

[![Import the photo blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fnhutqui23091%2Fhome-assistant-telegram-alerts%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftelegram_alerts%2Fmotion_photo.yaml)

Create an automation from it. Pick your motion sensor and camera, then save.

### 3. Make the button work

[![Import the button blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fnhutqui23091%2Fhome-assistant-telegram-alerts%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftelegram_alerts%2Frun_button.yaml)

Create an automation from it. Pick your bot's update event, then choose what the button does, for example **Light: Turn on**.

Walk past the camera to test it.

**"No access to path"?** Add this to `configuration.yaml` and restart:

```yaml
homeassistant:
  allowlist_external_dirs:
    - "/media"
```

## Let AI look first

Set up an AI integration (OpenAI, Google Gemini, Ollama and others), choose your data generation task under **Settings > System > AI**, then turn on **Let AI describe the photo** in the photo alert.

If the AI returns an error, you still get the photo. AI can be wrong, so it only adds a line. It never hides an alert.

## Copy to WhatsApp or Zalo

![What Telegram, WhatsApp and Zalo each get](images/compare.png)

1. Copy [`packages/chat_backup.yaml`](packages/chat_backup.yaml) to `config/packages/` and delete the part you don't need.
2. Copy the matching lines from [`packages/secrets.example.yaml`](packages/secrets.example.yaml) into your own `secrets.yaml` and fill them in.
3. Load packages in `configuration.yaml`, then restart:

    ```yaml
    homeassistant:
      packages: !include_dir_named packages
    ```

4. In the photo alert, open **More options > Also do this**, switch to YAML and add:

    ```yaml
    - action: rest_command.whatsapp_text # or rest_command.zalo_text
      data:
        message: "{{ message }}"
    ```

- **WhatsApp** uses [CallMeBot](https://www.callmebot.com/blog/free-api-whatsapp-messages/), a third-party service for personal use. It sees your message text, and it sometimes has no room for new users.
- **Zalo** uses the [Zalo Bot Platform](https://bot.zaloplatforms.com/docs/). Send your bot a message, then find `chat.id` in the answer from `getUpdates`.

If one of these requests fails, Home Assistant's log can contain the full address, including your key. Remove it before you share a log.

## Good to know

- Photos pass through Telegram's servers. A cloud AI receives them too; Ollama can run at home.
- Photos are saved in `/media/telegram_alerts` for about a month, then replaced. Don't use the `www` folder, because files there open without a login.
- A button that opens a door works for anyone holding your unlocked phone.
- Alerts need your internet connection. Don't make this your only alarm.
- Point cameras at your own property and tell people they are there.

## Tests

The tests run real Home Assistant with its real Telegram integration, against a fake Telegram server and a fake camera. They cover the photo, the buttons, typed commands, strangers, a camera that is down, AI errors, the quiet time and the WhatsApp and Zalo requests.

| Home Assistant | Check |
| --- | --- |
| 2026.2.3 and 2026.10.4 | All tests pass |
| 2026.12.3 | Config check passes |

It has not been tested with the live Telegram, WhatsApp or Zalo services.

```sh
pip install -r tests/requirements.txt # Python 3.14
pytest
```

## License

[MIT](LICENSE)
