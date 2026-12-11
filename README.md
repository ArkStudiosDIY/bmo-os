# BMO OS v2

Build a touchscreen arcade and voice companion around a **Raspberry Pi 4B**, a **52Pi EP-0186 touchscreen**, and a **seven-button Pico controller**. The v2 launcher adds a roomier Home dashboard, a dedicated Lights page, Camera mode, and a loading screen that stays up while the emulator opens.

## Build walkthrough

| Step | Guide |
| ---: | --- |
| 1 | [Gather the electronics, tools, print material, and fasteners](docs/HARDWARE.md) |
| 2 | [Print, dry-fit, and assemble the enclosure](docs/HARDWARE.md#build-in-this-order) |
| 3 | [Understand the tactile switches and the Perma-Proto copper, then wire and test the controller](docs/CONTROLLER.md) |
| 4 | [Install Raspberry Pi OS and the BMO launcher](docs/SETUP.md) |
| 5 | [Add the optional camera](docs/CAMERA.md), [voice and music](docs/VOICE.md), and [your own games](docs/GAMES.md) |

![The BMO enclosure, showing where the removable covers and body sections fit](docs/images/enclosure-access.png)

**Enclosure files and matching print plates** are available by messaging [@IVENEVER3DPRINTED](https://www.instagram.com/ivenever3dprinted/). Ask for the Pi 4B / EP-0186 revision with the two-board controller carrier. The parts list and photo walkthrough document that build.

## What v2 does

- **Controls** — D-pad to navigate, big red circle to select, small green circle to go back, and blue triangle to talk or open the RetroArch game menu.
- **Arcade** — Console shelves, touch controls, controller pairing, verified snapshot writes and a continue prompt. See [game setup](docs/GAMES.md).
- **Home** — Separate blocks for lights, camera, Find iPhone, Bedside and PC shortcuts. Device and account integrations are optional.
- **Voice and audio** — Local speech recognition and synthesis, on-screen listening and thinking feedback, follow-up listening, Spotify pause during voice and local volume commands. General ChatGPT conversation requires a compatible account and internet.
- **Camera** — A local preview from Camera Module 3 once Raspberry Pi OS detects the sensor.

The game library starts empty. Supply your own permitted game and BIOS files. Installations keep personal credentials, conversation history and game saves on the device.

## Credits

BMO is a character from Adventure Time. This independent fan project adapts KatzCreates’ Life-Sized Talking BMO and BMOctoprint enclosure work under CC BY-NC-SA 4.0. [Original Printables model](https://www.printables.com/model/274987-life-sized-talking-bmo-from-adventure-time-thats-a) · [BMOctoprint source and license](https://github.com/KatzCreates/BMOctoprint)

The launcher source is [GPL-3.0-or-later](LICENSE). Raspberry Pi OS, emulator cores, and controller firmware retain their own licenses.
