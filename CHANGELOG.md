# Changelog

## 1.1.2

* **When Google's limit for a voice model is used up, Pixie goes on at once with the other one** instead of trying the same model three times first. She keeps the end of the conversation, and returns to the model you chose by herself later.
* If both models are used up, a message says so and when the daily limit starts anew; Pixie tries again every minute.

## 1.1.1

- Finished steps are no longer done again. When one of several actions did not work, the ones after it used to run anyway, and then the whole plan was repeated: a message could be sent twice and a program opened three times. Now the rest waits for the failed step, and Pixie always sees what is already done.
  - «Typed» is said only when the text has really appeared in the field.
- Sending asks for your yes on websites too: Telegram, WhatsApp, Discord and other messengers in the browser, and comment fields. Before, only the separate programs asked. Enter in a search does not ask.
- Icons without a name are found in about 2-6 seconds instead of hanging for 13 and giving up: light Google models are asked first, the big ones answered in 12-45 seconds. If the icon is not there, Pixie says so and does not press the one next to it.

## 1.1.0

- Several cursor actions in one request. «Открой настройки, найди звук и выключи его» is carried out to the end: Pixie plans all the steps at once and does them one after another, waiting for pages and dialogs that open in between.
  - She stops at the first step that fails or is not clear, and knows what is done and what is left. Sending, buying and deleting still need your spoken yes, each time.
  - «Стоп» or Esc twice ends the chain; any other words pause it.
  - If a request had several parts and she stopped early, she is reminded once to finish.
- Icons without a name: when Google's vision model is silent for 4 seconds, a second one is asked too, instead of waiting up to 25 seconds.
- A picture and its own caption (a contact, a tile) are one thing, not a choice between two.

## 1.0.1

- Pixie Free has moved to github.com/PixieAiAssistant/pixie-voice-cursor. The app looks for updates at the new address.

## 1.0.0

The first release of Pixie Free: the voice assistant for Windows without paid tiers, accounts or a licence key.

- Pixie finds buttons, fields, icons and links on the screen by voice and clicks them with a cursor of her own.
- Clicks, double clicks, scrolling, sliders, drag-and-drop inside a window, between windows and with the desktop.
- Programs, websites, files, windows, volume, typing by voice.
- A second brain for long tasks: Claude, Codex, Gemini CLI, OpenCode or OpenRouter, whichever you already have.
- Pictures, textures, sounds and 3D models in Blender by request.
- 8 languages of the interface.
