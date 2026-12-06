#!/usr/bin/env bash
# Cloud-init calls --register; the resulting service installs after cloud-final exits.
set -Eeuo pipefail
if [[ $EUID -ne 0 ]]; then echo 'First-boot setup must run as root.' >&2; exit 1; fi
state_dir=/var/lib/bmo
mkdir -p "$state_dir"
if [[ ${1:-} == '--register' ]]; then
    cat > /etc/systemd/system/bmo-firstboot.service <<'UNIT'
[Unit]
Description=Install BMO on first boot
Wants=network-online.target
After=network-online.target cloud-final.service
ConditionPathExists=!/var/lib/bmo/installed
StartLimitIntervalSec=0

[Service]
Type=oneshot
ExecStart=/bin/bash /boot/firmware/bmo-os/scripts/firstboot.sh --install
TimeoutStartSec=0
Restart=on-failure
RestartSec=60

[Install]
WantedBy=multi-user.target
UNIT
    systemctl daemon-reload
    systemctl enable bmo-firstboot.service
    # Do not block cloud-final: the queued service waits for it to finish.
    systemctl start --no-block bmo-firstboot.service
    exit 0
fi
if [[ ${1:-} != '--install' ]]; then echo 'Use --register or --install'; exit 1; fi
if [[ -f $state_dir/installed ]]; then exit 0; fi
exec > >(tee -a /var/log/bmo-firstboot.log /boot/firmware/bmo-setup.log) 2>&1
trap 'echo "BMO setup failed at line $LINENO. It will retry in one minute. No success reboot was requested."' ERR
echo "BMO first-boot setup starting: $(date -Iseconds)"
echo 'Keep power connected. Internet is needed to download the software.'
# Cloud-init has created Imager's selected user by this point. Avoid a hard-coded name.
if [[ -f /boot/firmware/bmo-firstboot-user ]]; then
    bmo_user=$(tr -d '\r\n' < /boot/firmware/bmo-firstboot-user)
else
    bmo_user=$(getent passwd 1000 | cut -d: -f1)
fi
getent passwd "$bmo_user" >/dev/null
if [[ -z $bmo_user ]]; then echo 'Waiting for the initial desktop account.'; exit 1; fi
echo "Installing for desktop account: $bmo_user"
ready=0
for (( attempt=0; attempt<60; attempt++ )); do
    if getent ahostsv4 deb.debian.org >/dev/null 2>&1 && ip route show default | grep -q '^default'; then
        ready=1
        break
    fi
    sleep 5
done
if [[ $ready != 1 ]]; then echo 'Network is not ready; reconnect Wi-Fi or Ethernet. Setup will retry.'; exit 1; fi
# Wait briefly for the Pi clock to synchronize before apt validates repository dates.
for (( attempt=0; attempt<36; attempt++ )); do
    if [[ $(timedatectl show -p NTPSynchronized --value 2>/dev/null) == yes ]]; then break; fi
    sleep 5
done
# Apt retries and lock waits cover first-boot background package maintenance.
cat > /run/bmo-apt.conf <<'APT'
Acquire::Retries "5";
DPkg::Lock::Timeout "600";
APT
APT_CONFIG=/run/bmo-apt.conf bash /boot/firmware/bmo-os/install.sh --user "$bmo_user"
touch "$state_dir/installed"
systemctl disable bmo-firstboot.service
echo 'BMO installation completed. Rebooting into BMO Home.'
sync
systemctl reboot --no-block
