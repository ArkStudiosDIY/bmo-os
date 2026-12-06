#!/usr/bin/env bash
# Only if automatic HDMI detection fails. Retains all other kernel parameters.
set -Eeuo pipefail
port=${1:-HDMI-A-1}
case "$port" in HDMI-A-1|HDMI-A-2) ;; *) echo 'Use HDMI-A-1 or HDMI-A-2'; exit 1;; esac
sudo python3 - "$port" <<'PY'
from pathlib import Path
import sys, time
p = Path('/boot/firmware/cmdline.txt')
text = p.read_text().strip()
tokens = text.split()
if len(text.splitlines()) != 1 or not any(t.startswith('root=') for t in tokens):
    raise SystemExit('Unexpected cmdline.txt. No changes made.')
port = sys.argv[1]
backup = p.with_name('cmdline.txt.bmo-backup-' + str(time.time_ns()))
backup.write_text(text + '\n')
tokens = [t for t in tokens if not t.startswith('video=' + port + ':')]
tokens.append('video=' + port + ':1024x600M@60D')
p.write_text(' '.join(tokens) + '\n')
print('Saved backup:', backup)
print('Reboot to try 1024x600. Restore the backup from Windows if the display stays blank.')
PY
