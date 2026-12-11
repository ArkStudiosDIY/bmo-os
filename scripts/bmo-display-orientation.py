#!/usr/bin/env python3
"""Keep the enclosure display and hot-plugged direct touch input upright."""
import os
import re
import subprocess
import time

os.environ.setdefault('DISPLAY', ':0')
os.environ.setdefault('XAUTHORITY', os.path.expanduser('~/.Xauthority'))
MATRIX = ['1', '0', '0', '0', '1', '0', '0', '0', '1']


def run(*args):
    return subprocess.run(args, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, timeout=5).stdout


def apply():
    connected = [line for line in run('xrandr', '--query').splitlines()
                 if re.match(r'HDMI-\d+ connected', line)]
    if not connected:
        return
    display = next((line for line in connected if ' primary ' in line), connected[0])
    if re.search(r'\b(?:inverted|left|right)\b', display.split('(', 1)[0]):
        run('xrandr', '--output', display.split()[0], '--rotate', 'normal')
    for device in re.findall(r'id=(\d+)', run('xinput', '--list', '--short')):
        details = run('xinput', '--list', '--long', device)
        if 'ILITEK' not in details or 'Touch mode: direct' not in details:
            continue
        props = run('xinput', '--list-props', device)
        match = re.search(r'Coordinate Transformation Matrix \(\d+\):\s*([^\n]+)', props)
        if match:
            actual = [float(value.strip()) for value in match[1].split(',')]
            if actual != [float(value) for value in MATRIX]:
                run('xinput', '--set-prop', device, 'Coordinate Transformation Matrix', *MATRIX)


if __name__ == '__main__':
    while True:
        try:
            apply()
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        time.sleep(5)
