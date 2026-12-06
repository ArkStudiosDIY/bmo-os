#!/usr/bin/env bash
# Removes only launcher registration; libraries and installed packages stay available.
set -Eeuo pipefail
rm -f -- "$HOME/.config/autostart/bmo-home.desktop" "$HOME/.local/share/applications/bmo-home.desktop"
echo 'Automatic BMO startup disabled. Your games, media and saves are still in ~/BMO.'
echo 'Log out and back in for a normal desktop.'
echo 'To restore the default Wayland session: sudo raspi-config nonint do_wayland W2'
