#!/usr/bin/env python3
"""Prepare Spotify's official Soloist client for this account. Credential is supplied separately."""
from pathlib import Path
import io
import os
import tarfile
import urllib.request
home=Path.home();binary=home/'.local/bin/soloist';binary.parent.mkdir(parents=True,exist_ok=True)
if not binary.exists():
    raw=urllib.request.urlopen('https://soloist-builds.spotifycdn.com/soloist_release_arm64.tar.gz',timeout=45).read()
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
        binary.write_bytes(archive.extractfile('soloist').read())
    binary.chmod(0o755)
wrapper=home/'.local/bin/bmo-spotify'
wrapper.write_text('#!/bin/bash\nset -eu\nexport XDG_RUNTIME_DIR=/run/user/$(id -u)\napi_key=$(tr -d "\\r\\n" < "$HOME/.config/bmo/spotify.key")\nexec "$HOME/.local/bin/soloist" --device-name BMO --api-key "$api_key" --ws 127.0.0.1:9090\n',encoding='utf-8',newline='\n')
wrapper.chmod(0o755)
units=home/'.config/systemd/user';units.mkdir(parents=True,exist_ok=True)
(units/'bmo-spotify.service').write_text('[Unit]\nDescription=BMO Spotify Connect\nAfter=pipewire.service pipewire-pulse.service\n\n[Service]\nType=simple\nExecStart=%h/.local/bin/bmo-spotify\nRestart=on-failure\nRestartSec=5\n\n[Install]\nWantedBy=default.target\n',encoding='utf-8',newline='\n')
if (home/'.config/bmo/spotify.key').is_file():
    wants=units/'default.target.wants';wants.mkdir(exist_ok=True)
    link=wants/'bmo-spotify.service'
    if not link.exists():link.symlink_to('../bmo-spotify.service')
print('Spotify player prepared. Pair once with your own Soloist credential and Spotify account.')
