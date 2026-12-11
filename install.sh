#!/usr/bin/env bash
# Run as your desktop user, NOT with sudo. Privileged steps are explicit below.
set -Eeuo pipefail
provision_root=0
if [[ $EUID -eq 0 ]]; then
    if [[ $# -ne 2 || $1 != '--user' ]]; then
        echo 'Interactive setup: run without sudo. First-boot provisioning: --user USERNAME.' >&2
        exit 1
    fi
    bmo_user=$2
    bmo_record=$(getent passwd "$bmo_user")
    IFS=: read -r _ _ bmo_uid bmo_gid _ bmo_home _ <<< "$bmo_record"
    if [[ $bmo_uid -lt 1000 || $bmo_home != /home/* || ! -d $bmo_home ]]; then
        echo 'A regular desktop account with an existing /home directory is required.' >&2
        exit 1
    fi
    export HOME="$bmo_home" USER="$bmo_user" LOGNAME="$bmo_user" SUDO_USER="$bmo_user" SUDO_UID="$bmo_uid"
    provision_root=1
    # Provisioning already runs as root; never needs or stores a login password.
    sudo() { if [[ ${1:-} == '-v' ]]; then return 0; fi; command "$@"; }
    runuser -u "$bmo_user" -- mkdir -p "$HOME/.config/bmo" "$HOME/.config/autostart" \
        "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.local/share/bmo-os" "$HOME/BMO"
fi
finish_ownership() {
    if [[ $provision_root == 1 ]]; then
        for path in "$HOME/.config/bmo" "$HOME/.local/share/bmo-os" "$HOME/BMO"; do
            if [[ -e $path ]]; then chown -R "$bmo_uid:$bmo_gid" "$path"; fi
        done
        for path in "$HOME/.local/bin/bmo-home" "$HOME/.config/autostart/bmo-home.desktop" \
                    "$HOME/.local/share/applications/bmo-home.desktop"; do
            if [[ -e $path ]]; then chown "$bmo_uid:$bmo_gid" "$path"; fi
        done
    fi
}
if [[ $(dpkg --print-architecture) != arm64 ]]; then
    echo 'BMO requires Raspberry Pi OS 64-bit Desktop (arm64).' >&2
    exit 1
fi
if ! grep -aq 'Raspberry Pi 4' /proc/device-tree/model; then
    echo 'This installer targets Raspberry Pi 4B. No changes made.' >&2
    exit 1
fi
if ! command -v raspi-config >/dev/null || [[ ! -d /usr/share/wayland-sessions ]]; then
    echo 'Install Raspberry Pi OS Desktop, not Lite. Required desktop tools are missing.' >&2
    exit 1
fi
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
target_dir="$HOME/.local/share/bmo-os"
mkdir -p "$HOME/.config/bmo"
exec > >(tee -a "$HOME/.config/bmo/install.log") 2>&1
trap 'finish_ownership; echo "Installation stopped at line $LINENO. Read ~/.config/bmo/install.log and rerun after fixing the error."' ERR
export DEBIAN_FRONTEND=noninteractive
echo 'Installing BMO OS 2.0.0. Internet access is required.'
echo 'The installer selects X11 so the floating touch Home button works across apps.'
sudo -v
sudo apt-get update
sudo apt-get install -y python3-pyqt5 python3-pygame python3-websockets retroarch retroarch-assets libretro-core-info \
    libretro-nestopia libretro-gambatte libretro-mgba mpv xdotool x11-xserver-utils \
    pipewire-bin wireplumber bluez
# Current Trixie desktop splits the X11 session into rpd-x-core.
if apt-cache show rpd-x-core >/dev/null 2>&1; then sudo apt-get install -y rpd-x-core; fi
if [[ ! -f /usr/share/xsessions/rpd-x.desktop && ! -f /usr/share/xsessions/LXDE-pi-x.desktop ]]; then
    echo 'X11 desktop session is missing. Install the Raspberry Pi OS Desktop X11 session, then rerun.' >&2
    exit 1
fi
optional=(rpicam-apps espeak-ng libretro-snes9x libretro-genesisplusgx libretro-beetle-psx)
missing=()
for pkg in "${optional[@]}"; do
    candidate=$(apt-cache policy "$pkg" | awk '/Candidate:/ {print $2}')
    if [[ -n $candidate && $candidate != '(none)' ]]; then
        if ! sudo apt-get install -y "$pkg"; then missing+=("$pkg"); fi
    else
        missing+=("$pkg")
    fi
done
if [[ $source_dir != "$target_dir" ]]; then
    mkdir -p "$target_dir"
    cp -R "$source_dir/bmo" "$source_dir/scripts" "$target_dir/"
    cp "$source_dir/install.sh" "$target_dir/"
    for item in LICENSE NOTICE.txt README.md docs; do
        if [[ -e $source_dir/$item ]]; then cp -R "$source_dir/$item" "$target_dir/"; fi
    done
fi
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.config/autostart"
cat > "$HOME/.local/bin/bmo-home" <<'BMO'
#!/usr/bin/env bash
set -eu
mkdir -p "$HOME/.config/bmo"
export QT_QPA_PLATFORM=xcb
export QT_AUTO_SCREEN_SCALE_FACTOR=0
export QT_SCALE_FACTOR=1
cd "$HOME/.local/share/bmo-os"
exec /usr/bin/python3 -m bmo.app "$@" >> "$HOME/.config/bmo/launcher.log" 2>&1
BMO
chmod +x "$HOME/.local/bin/bmo-home"
cat > "$HOME/.config/autostart/bmo-home.desktop" <<BMO
[Desktop Entry]
Type=Application
Name=BMO Home
Comment=Games, desktop, face and media
Exec="$HOME/.local/bin/bmo-home"
Terminal=false
StartupNotify=false
X-GNOME-Autostart-enabled=true
BMO
cp "$HOME/.config/autostart/bmo-home.desktop" "$HOME/.local/share/applications/bmo-home.desktop"
mkdir -p "$HOME/BMO/roms" "$HOME/BMO/media" "$HOME/BMO/bios" "$HOME/BMO/saves" "$HOME/BMO/states"
for system in nes snes gb gbc gba nds megadrive psx; do mkdir -p "$HOME/BMO/roms/$system"; done
cd "$target_dir"
python3 -c 'from bmo.library import write_retro_config; from pathlib import Path; write_retro_config(Path.home())'
for setup in setup-game-support.py setup-spotify.py; do
    if [[ $provision_root == 1 ]]; then
        if ! runuser -u "$bmo_user" -- python3 "$target_dir/scripts/$setup"; then missing+=("$setup"); fi
    else
        if ! python3 "$target_dir/scripts/$setup"; then missing+=("$setup"); fi
    fi
done
sudo raspi-config nonint do_wayland W1
sudo raspi-config nonint do_boot_behaviour B4
sudo raspi-config nonint do_blanking 1
printf '%s\n' "${missing[@]}" > "$HOME/.config/bmo/optional-packages-missing.txt"
echo
echo 'BMO installed. Reboot once: sudo reboot'
echo 'Then BMO Home starts automatically. Mode switching never requires a reboot.'
echo 'Optional unavailable packages (if any):'
cat "$HOME/.config/bmo/optional-packages-missing.txt"
finish_ownership
