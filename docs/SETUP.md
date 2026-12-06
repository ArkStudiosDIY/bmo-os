# Install BMO OS

1. Use Raspberry Pi Imager to write **Raspberry Pi OS 64-bit Desktop** to the microSD card. Boot your Pi 4B and connect it to the internet. [Raspberry Pi Imager](https://www.raspberrypi.com/software/)
2. Download the source ZIP from GitHub and extract it on the Pi, or clone this repository. Open a terminal in the folder containing `install.sh`.
3. As your usual desktop user, run:

   ```bash
   bash install.sh
   sudo reboot
   ```

The installer uses sudo for system packages and selects X11, desktop autologin and the launcher at startup. Install it on the Pi you intend to dedicate to BMO. It installs emulator software and controller profiles. Game files are added separately using [the game library guide](GAMES.md).

The launcher logs to `~/.config/bmo/launcher.log`. Installation logs are in `~/.config/bmo/install.log`. From the desktop, run `~/.local/bin/bmo-home` to reopen the launcher. To reverse the launcher setup, run `bash scripts/uninstall.sh` from the source directory. This removes launcher registration and preserves your library.

Optional Spotify, voice, display and Bluetooth help is in the text files in the repository root. Configure any integrations with your own accounts and credentials.
