#!/usr/bin/env bash
set -u
echo '=== BMO device report (no Wi-Fi passwords collected) ==='
date -Iseconds
cat /proc/device-tree/model 2>/dev/null; echo
cat /etc/os-release
uname -m
printf 'Desktop session: %s\n' "${XDG_SESSION_TYPE:-unknown}"
printf 'Display: %s\n' "${DISPLAY:-unknown}"
command -v xrandr >/dev/null && xrandr --current
command -v xinput >/dev/null && xinput list --short
command -v wpctl >/dev/null && wpctl status
command -v vcgencmd >/dev/null && vcgencmd get_throttled
command -v vcgencmd >/dev/null && vcgencmd measure_temp
df -h "$HOME" /boot/firmware
find /usr/lib/aarch64-linux-gnu/libretro /usr/lib/libretro -name '*_libretro.so' 2>/dev/null
echo 'Optional packages unavailable at install:'
cat "$HOME/.config/bmo/optional-packages-missing.txt" 2>/dev/null
echo 'Recent launcher messages:'
tail -n 40 "$HOME/.config/bmo/launcher.log" 2>/dev/null
exit 0
