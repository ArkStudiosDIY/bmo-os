"""Open named Windows apps for BMO without a network listener on Windows."""
import ctypes
import hmac
import json
import logging
import os
from pathlib import Path
import subprocess
import time

import paramiko

ROOT = Path(__file__).resolve().parent
PORT = 8766
REQUEST_LIMIT = 4096
APP_IDS = {
    'discord': 'com.squirrel.Discord.Discord',
    'chatgpt': 'OpenAI.Codex_2p2nqsd0c76g0!App',
    'chrome': 'Chrome',
    'spotify': 'SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify',
    'explorer': None,
    'calculator': 'Microsoft.WindowsCalculator_8wekyb3d8bbwe!App',
}
SITE_URLS = {
    'crunchyroll': 'https://www.crunchyroll.com/',
    'fmhy': 'https://fmhy.net/',
}
MEDIA_KEYS = {'media_play': 0xB3, 'media_next': 0xB0, 'media_previous': 0xB1,
              'pc_mute': 0xAD, 'volume_up': 0xAF, 'volume_down': 0xAE}
def open_app(action):
    if action in MEDIA_KEYS:
        key = MEDIA_KEYS[action]
        ctypes.windll.user32.keybd_event(key, 0, 0, 0)
        ctypes.windll.user32.keybd_event(key, 0, 2, 0)
        return
    if action in SITE_URLS:
        chrome = Path(os.environ['ProgramFiles']) / 'Google/Chrome/Application/chrome.exe'
        subprocess.Popen([str(chrome), SITE_URLS[action]], close_fds=True)
        return
    app_id = APP_IDS[action]
    explorer = str(Path(os.environ['WINDIR']) / 'explorer.exe')
    args = [explorer, f'shell:AppsFolder\\{app_id}'] if app_id else [explorer]
    subprocess.Popen(args, close_fds=True)


def handle(channel, token):
    with channel:
        channel.settimeout(3)
        reply = {'ok': False}
        try:
            with channel.makefile('rb') as incoming:
                data = incoming.readline(REQUEST_LIMIT)
            request = json.loads(data)
            supplied = request.get('token', '')
            action = request.get('action')
            if (isinstance(supplied, str) and supplied.isascii() and hmac.compare_digest(token, supplied)
                    and isinstance(action, str)):
                if action == 'status':
                    reply['ok'] = True
                elif action in APP_IDS or action in SITE_URLS or action in MEDIA_KEYS:
                    open_app(action)
                    logging.info('Windows received %s launch request', action)
                    reply['ok'] = True
        except (OSError, AttributeError, ValueError, KeyError, paramiko.SSHException):
            pass
        try:
            channel.sendall(json.dumps(reply).encode() + b'\n')
        except (OSError, paramiko.SSHException):
            pass


def main():
    kernel = ctypes.windll.kernel32
    kernel.CreateMutexW.restype = ctypes.c_void_p
    mutex = kernel.CreateMutexW(None, False, 'Local\\BMO-PC-Controls')
    if not mutex or kernel.GetLastError() == 183:
        return
    logging.basicConfig(filename=ROOT / 'bmo-pc-agent.log', level=logging.INFO,
                        format='%(asctime)s %(message)s', encoding='utf-8')
    settings = json.loads((ROOT / 'bmo-connection.json').read_text(encoding='utf-8'))
    token = json.loads((ROOT / 'bmo-pc-token.json').read_text(encoding='utf-8'))['token']
    while True:
        try:
            with paramiko.SSHClient() as client:
                client.load_host_keys(str(ROOT / 'bmo-known-hosts'))
                client.connect(settings['host'], username=settings['user'], key_filename=settings['key'],
                               look_for_keys=False, allow_agent=False, timeout=8, auth_timeout=8)
                transport = client.get_transport()
                transport.set_keepalive(15)
                transport.request_port_forward('127.0.0.1', PORT)
                logging.info('Connected to BMO')
                while transport.is_active():
                    channel = transport.accept(timeout=5)
                    if channel is not None:
                        handle(channel, token)
        except (OSError, EOFError, paramiko.SSHException):
            logging.info('BMO is unavailable; reconnecting')
        time.sleep(8)


if __name__ == '__main__':
    main()
