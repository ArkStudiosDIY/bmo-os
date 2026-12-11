# Install or upgrade BMO OS v2

## Fresh Raspberry Pi setup

1. Bench-test the screen and button controller using the [hardware guide](HARDWARE.md). Connect the 52Pi screen’s HDMI and separate USB touch data connection.
2. Use [Raspberry Pi Imager](https://www.raspberrypi.com/software/) to write **Raspberry Pi OS 64-bit Desktop** to the correct microSD card. Imager erases its selected card, so back up existing data first.
3. Boot, finish desktop setup and connect the Pi to the internet. Download and extract the repository’s v2 source archive or clone the repository. Open Terminal in the folder containing **install.sh**.
4. Run as your usual desktop user.

   ~~~bash
   bash install.sh
   sudo reboot
   ~~~

The installer uses sudo for packages and selects X11, desktop autologin, and BMO startup. Start on the desktop with **~/.local/bin/bmo-home** if needed. BMO's Desktop tile reveals the Pi desktop in the same session.

## Upgrade a running BMO

1. Save and close any running game and back up **~/BMO** and **~/.config/bmo** privately.
2. Get the v2 source and run the same installer. Existing game files and RetroArch configuration stay in the user folder.
3. Reboot and verify that **Home → Lights**, audio output, the triangle button, and a game launch work. For camera hardware, follow [Camera Module 3 setup](CAMERA.md).

## First checks and optional setup

- Check picture and touch before closing the enclosure. If HDMI works and touch does not, check the display’s USB data connection independently.
- Check the seven inputs in the launcher, then follow [Games](GAMES.md).
- Follow [Voice and music](VOICE.md) for the separately installed speech models and account integrations.
- Installation logs live at **~/.config/bmo/install.log**. Launcher logs live at **~/.config/bmo/launcher.log**. **scripts/diagnostics.sh** shows system checks.
- **bash scripts/uninstall.sh** removes launcher registration and leaves the game library in place.
