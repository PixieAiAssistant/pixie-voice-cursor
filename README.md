<div align="center">

<img src="docs/images/logo.png" width="120" alt="Pixie Free logo: a fairy holding a cursor" />

# Pixie Free

### Your voice. Her cursor. $0.

**The free OpenAI Skydive alternative for Windows.** Tell your PC what to do, and Pixie clicks it for you.<br>
No RTX 4090. No server to rent. No subscription.

[**⬇ Download for Windows**](https://github.com/dmanucharyan-del/pixie-voice-cursor/releases/latest/download/PixieFreeSetup.exe) · [Set up in 3 steps](#a-child-could-set-it-up) · [What leaves your PC](#what-leaves-your-pc)

[![Release](https://img.shields.io/github/v/release/dmanucharyan-del/pixie-voice-cursor?label=release&color=7b61ff)](https://github.com/dmanucharyan-del/pixie-voice-cursor/releases/latest)
![Price](https://img.shields.io/badge/price-%240-22c08a)
![Video memory](https://img.shields.io/badge/video%20memory-under%201%20GB-22c08a)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4)

<a href="docs/images/demo.mp4"><img src="docs/images/demo.gif" width="860" alt="Pixie plays music, sets the volume, drags cards and sends a message by voice command" /></a>

<sub>Pixie's cursor recorded in real time on a demo page. Commands are shown as captions; the timer counts from the moment she has understood you. Click for the full-size video.</sub>

</div>

## Why people switch

| | |
|---|---|
| 💸 **Completely free** | No paid tier, no trial, no account with us. Skydive needs [a paid ChatGPT plan, from $100 a month](https://www.digitalapplied.com/blog/openai-skydive-mac-computer-control-plans-limits). |
| 🪶 **Under 1 GB of video memory** | 749 MB at peak, measured on a Radeon RX 580 from 2017. No graphics card? She uses the processor. |
| 🧒 **A child could set it up** | One installer and a short wizard. No Python, no Docker, no config files. |
| 🖱 **Your mouse stays yours** | Pixie has a cursor of her own. Yours stays where you left it. |

<img src="docs/images/1-cursor.png" alt="Say it. It's clicked." />

<img src="docs/images/2-specs.png" alt="Under 1 GB of video memory, $0, one to two seconds per action" />

## A child could set it up

<img src="docs/images/3-setup.png" alt="Run the installer, paste a free key, talk" />

1. Run **[PixieFreeSetup.exe](https://github.com/dmanucharyan-del/pixie-voice-cursor/releases/latest/download/PixieFreeSetup.exe)** and pick your language.
2. Press **Open Google AI Studio**, copy the free key, paste it. No bank card.
3. Switch on **Cursor control** (about 150 MB, downloaded once) and press **Start**.

If Windows shows a blue SmartScreen window, press **More info → Run anyway**: the installer has no paid certificate yet.

## Things to say

> "Open YouTube and find lo-fi music."<br>
> "Set the volume to 40 percent."<br>
> "Drag the report into the Archive folder."<br>
> "Type *see you at eight* and send it."<br>
> "What is on my screen?"<br>
> "Close everything we opened."

She clicks, double-clicks, types, scrolls, moves sliders and drags files between windows. She also opens programs and websites, works with files and switches windows. The app speaks English, Русский, Українська, Español, 中文, हिन्दी, Français and Deutsch.

## She asks before it matters

<img src="docs/images/4-safe.png" alt="Pixie asks before sending, buying or deleting" />

## Big job? Hand it over

<img src="docs/images/5-brain.png" alt="The second-brain window" />

Building a site, sorting a thousand files, writing a script: Pixie passes it to **Claude Code, Codex, Gemini CLI, OpenCode** or **OpenRouter** and keeps talking to you. It runs on your own account there, with that service's own prices and limits.

## Make games? Meet the full Pixie

Pixie Free is the Windows half of a bigger project. **[Pixie for Unreal Engine 5](https://github.com/PixieAiAssistant/Pixie-voice-assistant-for-ue5)** also builds levels, wires Blueprints and makes materials by voice, right inside the editor.

[![Pixie for Unreal Engine 5](docs/images/unreal.png)](https://github.com/PixieAiAssistant/Pixie-voice-assistant-for-ue5)

## What leaves your PC

Pixie runs on your PC, but she is not an offline program:

* **To Google:** your voice and, while Pixie is running, a picture of the screen every 3 seconds. They go to Gemini Live with your own key. On the free key Google [may use them to improve its products](https://ai.google.dev/gemini-api/terms).
* **To the second brain:** only the tasks you hand over, if you connect one.
* **To us:** nothing. There is no Pixie server and no analytics.
* **On your PC:** finding buttons on the screen, your settings, memory and the encrypted key.

## Good to know

* Windows 10 or 11 (64-bit), a microphone and the internet. The free Gemini key has daily limits.
* **Esc twice** stops the cursor. **Ctrl+Alt+M** mutes the microphone, **Ctrl+Alt+P** hides the panel.
* Pixie cannot click in windows run as administrator, and she can make mistakes: keep an eye on her.
* Pictures from a description are off by default, because Google charges for them.

<details>
<summary><b>How does she find the button?</b></summary>

First she asks Windows itself (UI Automation), then reads the text on the screen with the recognition built into Windows. Only an icon without a name goes to a small detector, [Microsoft OmniParser](https://huggingface.co/microsoft/OmniParser-v2.0) (MIT). It runs on any DirectX 12 card and leaves the video memory after 90 seconds without work.
</details>

<details>
<summary><b>Run from source</b></summary>

```
git clone https://github.com/dmanucharyan-del/pixie-voice-cursor
cd pixie-voice-cursor/agent
pip install -r requirements.txt
python main.py
```

Python 3.11, Windows. Tests: `python -m unittest discover -s tests`.
</details>

---

<sub>Free to use at home and at work; the code is open to read under the [Pixie Free License](LICENSE). Pixie is an independent project and is not affiliated with OpenAI, Google, Microsoft or Epic Games. Skydive and ChatGPT are names of OpenAI.</sub>
