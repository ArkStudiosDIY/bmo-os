"""BMO touchscreen shortcuts carried over the paired Windows PC's SSH tunnel."""
import json
import socket
import threading

from PyQt5 import QtCore as C, QtWidgets as W
from .touch import TouchPushButton

from .icons import icon
from .navigation import scroll_panel

PORT = 8766
REQUEST_LIMIT = 4096
APPS = {
    'discord': ('Discord', 'chat', '#b9b5fb'),
    'chatgpt': ('ChatGPT / Codex', 'assistant', '#bbe8cc'),
    'chrome': ('Chrome', 'web', '#f4d288'),
    'spotify': ('Spotify', 'music', '#8cdd9f'),
    'crunchyroll': ('Crunchyroll', 'play', '#ffac78'),
    'fmhy': ('FMHY.net', 'web', '#c2b9fc'),
    'explorer': ('File Explorer', 'folder', '#edc88f'),
    'calculator': ('Calculator', 'calculator', '#b4d9f2'),
}


def pc_request(token, action, *, details=False, **fields):
    payload = json.dumps({'token': token, 'action': action, **fields}).encode() + b'\n'
    with socket.create_connection(('127.0.0.1', PORT), timeout=12 if action.startswith(('home_', 'find_')) else 3) as conn:
        conn.sendall(payload)
        with conn.makefile('rb') as incoming:
            reply = json.loads(incoming.readline(REQUEST_LIMIT))
    return reply if details else reply['ok']


class PCControls(W.QWidget):
    finished = C.pyqtSignal(str, str)
    voice_reply = C.pyqtSignal(str)

    def __init__(self, home, back):
        super().__init__()
        self.settings = home / '.config/bmo/pc-controls.json'
        self.busy = False
        self.voice_pending = False
        self.connected = False
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(34, 22, 34, 27)
        layout.setSpacing(17)
        header = W.QHBoxLayout()
        return_button = TouchPushButton('‹')
        return_button.setAccessibleName('Back to BMO')
        return_button.clicked.connect(back)
        header.addWidget(return_button)
        title = W.QLabel('PC Controls')
        title.setStyleSheet('font-size:34px;font-weight:700;color:#edf3e4;')
        header.addWidget(title, 1)
        self.connection = W.QLabel('Connecting…')
        self.connection.setAlignment(C.Qt.AlignCenter)
        header.addWidget(self.connection)
        layout.addLayout(header)
        grid = W.QGridLayout()
        grid.setSpacing(14)
        self.tiles = []
        for i, (action, (name, mark, color)) in enumerate(APPS.items()):
            tile = TouchPushButton(name)
            tile.setIcon(icon(mark, color))
            tile.setIconSize(C.QSize(34, 34))
            tile.setAccessibleName(f'Open {name} on your Windows PC')
            tile.setCursor(C.Qt.PointingHandCursor)
            tile.setMinimumHeight(118)
            tile.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Expanding)
            tile.setStyleSheet(f'''
                QPushButton {{ background:#182c32; color:{color}; border:1px solid #416063;
                    border-radius:18px; padding:10px; font-size:18px; font-weight:600; text-align:center; }}
                QPushButton:hover, QPushButton:focus {{ background:#25434a; border:2px solid {color}; }}
                QPushButton:pressed {{ background:#35545a; }}
                QPushButton:disabled {{ color:#85989a; border-color:#334a50; }}
            ''')
            tile.clicked.connect(lambda checked=False, target=action: self.send(target))
            grid.addWidget(tile, i // 4, i % 4)
            self.tiles.append(tile)
        layout.addWidget(scroll_panel(grid), 1)
        media = W.QHBoxLayout()
        for action, label in [('media_previous', 'Previous'), ('media_play', 'Play / pause'),
                              ('media_next', 'Next'), ('volume_down', 'Volume −'),
                              ('volume_up', 'Volume +'), ('pc_mute', 'Mute PC')]:
            control = TouchPushButton(label)
            control.setStyleSheet('font-size:15px;padding:6px 10px;min-height:32px;')
            control.clicked.connect(lambda checked=False, target=action: self.send(target))
            media.addWidget(control)
            self.tiles.append(control)
        layout.addLayout(media)
        self.status = W.QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet('color:#bdd3ca;font-size:16px;')
        layout.addWidget(self.status)
        self.poll = C.QTimer(self)
        self.poll.setInterval(4000)
        self.poll.timeout.connect(lambda: self.send('status'))
        self.finished.connect(self.complete)
        self.update_controls()

    def showEvent(self, event):
        super().showEvent(event)
        self.send('status')
        self.poll.start()

    def hideEvent(self, event):
        self.poll.stop()
        super().hideEvent(event)

    def voice_command(self, action):
        if self.busy:
            self.voice_reply.emit('The PC controls are busy. Try again in a moment.')
            return
        if action not in APPS:
            self.voice_reply.emit('That PC app is not configured.')
            return
        self.voice_pending = True
        self.send(action)

    def send(self, action):
        if self.busy:
            return
        self.busy = True
        if action != 'status':
            self.status.setText(f'Opening {APPS[action][0]} on your PC…' if action in APPS else 'Sending media control…')
            self.update_controls()

        def worker():
            try:
                token = json.loads(self.settings.read_text(encoding='utf-8'))['token']
                result = 'ok' if pc_request(token, action) else 'rejected'
            except FileNotFoundError:
                result = 'unpaired'
            except (OSError, ValueError, TypeError, KeyError):
                result = 'offline'
            self.finished.emit(action, result)

        threading.Thread(target=worker, daemon=True).start()

    def update_controls(self):
        self.connection.setText('PC connected' if self.connected else 'PC offline')
        color = '#9eddb3' if self.connected else '#e5c093'
        self.connection.setStyleSheet(f'color:{color};font-size:15px;padding:8px 12px;')
        for tile in self.tiles:
            tile.setEnabled(self.connected and not self.busy)

    def complete(self, action, result):
        was_connected = self.connected
        self.busy = False
        self.connected = result == 'ok' or (action != 'status' and result == 'rejected')
        self.update_controls()
        if result == 'unpaired':
            self.status.setText('Pair this Pi with the Windows PC to use these shortcuts.')
        elif result == 'offline':
            self.status.setText('Wake your PC, sign into Windows, and connect it to your home network.')
        elif action == 'status' and result == 'rejected':
            self.status.setText('The Windows helper did not recognize this pairing.')
        elif action != 'status':
            name = APPS[action][0] if action in APPS else 'media control'
            self.status.setText(f'Windows accepted {name}.' if result == 'ok'
                                else f'Windows could not complete {name}.')
        elif not was_connected:
            self.status.setText('Tap an app to open it on your Windows PC.')
        if self.voice_pending:
            self.voice_pending = False
            self.voice_reply.emit(self.status.text())
