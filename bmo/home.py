from .touch import TouchListWidget
from .touch import TouchSlider
"""Independent AiDot lights and Apple Find My entry point."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W
from .touch import TouchPushButton


class HomePage(W.QWidget):
    received = C.pyqtSignal(object)
    voice_reply = C.pyqtSignal(str)

    def log_light_event(self, event, **fields):
        """Log control outcomes only, never login data or full transcripts."""
        try:
            path = self.home / '.config/bmo/light-events.jsonl'
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and path.stat().st_size > 256 * 1024:
                path.replace(path.with_suffix('.previous.jsonl'))
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, 'a') as stream:
                stream.write(json.dumps({'time': datetime.now(timezone.utc).isoformat(),
                                         'event': event, **fields}) + '\n')
        except OSError:
            pass

    def __init__(self, home, back, keyboard=None):
        super().__init__()
        self.setObjectName('homeControls')
        self.setStyleSheet('''
            #homeControls { background:#10131d; }
            QLabel { background:transparent; color:#a9c1b8; }
            QPushButton { text-align:center; }
            QListWidget { background:transparent; border:0; padding:0; }
            QListWidget::item { background:#192f32; border:1px solid #324f4c;
                border-radius:13px; padding:16px; margin-bottom:8px; color:#ecf0e4; }
            QListWidget::item:selected { background:#254940; border:2px solid #b9dcb0; }
            QSlider::groove:horizontal { height:5px; background:#3a5350; }
            QSlider::sub-page:horizontal { background:#b9dcb0; }
            QSlider::handle:horizontal { background:#e4ecd6; width:20px; margin:-8px 0; border-radius:10px; }
        ''')
        self.home = home
        self.keyboard = keyboard
        self.busy = False
        self.worker = None
        self.buffer = b''
        self.voice_pending = False
        self.timeout = C.QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.request_timed_out)
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(26, 18, 26, 20)
        layout.setSpacing(12)
        top = W.QHBoxLayout()
        close = TouchPushButton('‹'); close.setFixedWidth(52); close.clicked.connect(back)
        top.addWidget(close)
        title = W.QLabel('Home'); title.setStyleSheet('font-size:28px;font-weight:bold;')
        top.addWidget(title,1)
        self.refresh_button = TouchPushButton('Refresh')
        self.refresh_button.clicked.connect(lambda:self.request('home_status'))
        top.addWidget(self.refresh_button)
        self.pair_button = TouchPushButton('Connect lights'); self.pair_button.clicked.connect(self.pair)
        top.addWidget(self.pair_button)
        layout.addLayout(top)
        quick = W.QHBoxLayout(); quick.setSpacing(12)
        phone = TouchPushButton('Ring iPhone'); phone.clicked.connect(self.ring_phone)
        self.bedside_button = TouchPushButton('Bedside')
        self.pc_button = TouchPushButton('PC shortcuts')
        for tile in (phone,self.bedside_button,self.pc_button):
            tile.setMinimumHeight(46)
            tile.setStyleSheet('background:#1c2736;border:1px solid #3a5149;border-radius:14px;text-align:center;font-size:17px;')
            quick.addWidget(tile)
        layout.addLayout(quick)
        lights = W.QHBoxLayout()
        label=W.QLabel('LIGHTS');label.setStyleSheet('color:#acbeb0;font-size:13px;font-weight:bold;letter-spacing:2px;')
        lights.addWidget(label);lights.addStretch()
        self.bulk_on=TouchPushButton('All on');self.bulk_off=TouchPushButton('All off')
        self.bulk_on.setAccessibleName('All lights on');self.bulk_off.setAccessibleName('All lights off')
        self.bulk_on.clicked.connect(lambda:self.all_lights('home_all_on'))
        self.bulk_off.clicked.connect(lambda:self.all_lights('home_all_off'))
        for tile in (self.bulk_on,self.bulk_off):
            tile.setStyleSheet('background:#29463b;border:1px solid #52705b;border-radius:13px;text-align:center;font-size:16px;min-width:95px;')
            lights.addWidget(tile)
        layout.addLayout(lights)
        self.status = W.QLabel('Connecting to your lights…'); self.status.setWordWrap(True)
        self.status.setStyleSheet('font-size:14px;color:#a9c1b8;')
        self.list = TouchListWidget();self.list.setVerticalScrollMode(W.QAbstractItemView.ScrollPerPixel)
        self.list.setStyleSheet('QListWidget{background:transparent;border:0;padding:0;} '
                               'QListWidget::item{background:#1c2635;border:1px solid #304941;border-radius:12px;padding:13px;margin-bottom:7px;}'
                               'QListWidget::item:selected{background:#2b4a3e;border:1px solid #bbcfaa;}')
        layout.addWidget(self.list,1)
        controls=W.QHBoxLayout();self.actions=[]
        for label,action in [('On','home_on'),('Off','home_off')]:
            tile=TouchPushButton(label)
            tile.clicked.connect(lambda checked=False,task=action:self.selected(task))
            tile.setFixedWidth(86);controls.addWidget(tile);self.actions.append(tile)
        controls.addSpacing(10);controls.addWidget(W.QLabel('Brightness'))
        self.brightness=TouchSlider(C.Qt.Horizontal);self.brightness.setRange(1,100);self.brightness.setValue(50)
        controls.addWidget(self.brightness,1)
        self.level=W.QLabel('50%');self.level.setFixedWidth(50)
        self.brightness.valueChanged.connect(lambda value:self.level.setText(f'{value}%'))
        controls.addWidget(self.level)
        set_level=TouchPushButton('Set');set_level.setFixedWidth(76)
        set_level.clicked.connect(lambda:self.selected('home_brightness',brightness=self.brightness.value()))
        controls.addWidget(set_level);self.actions.append(set_level)
        layout.addLayout(controls)
        layout.addWidget(self.status)
        self.list.currentItemChanged.connect(self.update_controls)
        self.received.connect(self.finish)
        W.QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.timer = C.QTimer(self)
        self.timer.setInterval(10000)
        self.timer.timeout.connect(lambda: self.request('home_status'))
        self.update_controls()

    def set_shortcuts(self, bedside, pc):
        self.bedside_button.clicked.connect(bedside)
        self.pc_button.clicked.connect(pc)

    def all_lights(self, action):
        if self.busy:return
        self.log_light_event('all_lights', action=action)
        self.voice_pending=True
        self.request(action)

    def ring_phone(self):
        C.QProcess.startDetached(str(Path.home() / '.local/bin/bmo-find-iphone'), ['--ring'])

    def showEvent(self, event):
        super().showEvent(event)
        self.request('home_status')
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def selected(self, action, **fields):
        item = self.list.currentItem()
        if item:
            self.request(action, entity=item.data(C.Qt.UserRole), **fields)

    def request(self, action, **fields):
        if self.busy:
            return
        self.busy = True
        self.timeout.start(30000)
        self.update_controls()
        binary = self.home / '.local/share/bmo-voice/wake/.venv/bin/python'
        if not binary.exists():
            self.finish({'ok': False, 'setup': True})
            return
        if self.worker is None:
            self.worker = C.QProcess(self)
            self.worker.setStandardErrorFile(C.QProcess.nullDevice())
            self.worker.readyReadStandardOutput.connect(self.read_output)
            self.worker.finished.connect(self.worker_finished)
            self.worker.errorOccurred.connect(lambda error: self.worker_finished()
                                              if error == C.QProcess.FailedToStart else None)
            self.worker.start(str(binary), [str(Path(__file__).with_name('aidot_worker.py'))])
        self.worker.write((json.dumps({'action': action, **fields}) + '\n').encode())

    def voice_command(self, action, name, brightness=None):
        self.log_light_event('voice_command', action=action, name=name, busy=self.busy)
        if self.busy:
            self.voice_reply.emit('The home controls are busy. Try again in a moment.')
            return
        self.voice_pending = True
        fields = {'name': name}
        if brightness is not None:
            fields['brightness'] = brightness
        self.request(action, **fields)

    def pair(self):
        if self.busy:
            return
        dialog = W.QDialog(self)
        dialog.setWindowTitle('Connect BMO to AiDot')
        form = W.QFormLayout(dialog)
        username = W.QLineEdit()
        password = W.QLineEdit()
        password.setEchoMode(W.QLineEdit.Password)
        for label, field in [('AiDot email', username), ('Password', password)]:
            row = W.QHBoxLayout()
            row.addWidget(field)
            if self.keyboard:
                keyboard = TouchPushButton('Keyboard')
                keyboard.clicked.connect(lambda checked=False, target=field: self.keyboard(target))
                row.addWidget(keyboard)
            form.addRow(label, row)
        form.addRow(W.QLabel('US region. BMO stores the session privately on this Pi.'))
        buttons = W.QDialogButtonBox(W.QDialogButtonBox.Ok | W.QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec_() == W.QDialog.Accepted and username.text() and password.text():
            self.request('login', username=username.text().strip(), password=password.text())
        password.clear()

    def read_output(self):
        self.buffer += bytes(self.worker.readAllStandardOutput())
        while b'\n' in self.buffer:
            line, self.buffer = self.buffer.split(b'\n', 1)
            try:
                self.finish(json.loads(line))
            except ValueError:
                pass

    def worker_finished(self):
        if self.worker is None:
            return
        self.worker.deleteLater()
        self.worker = None
        self.finish({'ok': False})

    def request_timed_out(self):
        if self.worker is not None:
            self.worker.kill()
        self.finish({'ok': False, 'message': 'AiDot timed out. Check your Wi-Fi, then tap Refresh.'})

    def shutdown(self):
        if self.worker is not None:
            self.worker.closeWriteChannel()
            if not self.worker.waitForFinished(1500):
                self.worker.kill()

    def finish(self, reply):
        self.timeout.stop()
        self.busy = False
        if self.voice_pending:
            self.log_light_event('voice_result', ok=bool(reply.get('ok')),
                                 message=reply.get('message', 'No confirmation returned.'))
            self.voice_pending = False
            self.voice_reply.emit(reply.get('message') or
                                  ('Connect AiDot in Home first.' if reply.get('setup') else
                                   'I could not confirm a change to that light.'))
        if not reply.get('ok'):
            self.list.clear()
            self.status.setText('Tap Connect AiDot to sign in.' if reply.get('setup') else
                                reply.get('message', 'AiDot is unavailable. Check Wi-Fi and try Connect AiDot.'))
            self.update_controls()
            return
        current = self.list.currentItem()
        selected = current.data(C.Qt.UserRole) if current else None
        self.list.clear()
        devices = reply.get('devices', [])
        for device in devices:
            percent = round((device.get('brightness') or 0) * 100 / 255)
            name = device['name']
            text = f'{name}    ·    {device["state"]}' + (f'    ·    {percent}%' if device['state']=='on' else '')
            item = W.QListWidgetItem(text, self.list)
            item.setData(C.Qt.UserRole, device['id'])
            if device['id'] == selected:
                self.list.setCurrentItem(item)
        online=sum(device['state']!='unavailable' for device in devices)
        self.status.setText(reply.get('message') or (f'{online} of {len(devices)} lights connected' if devices else 'No lights found. Tap Connect lights.'))
        if self.list.currentRow()<0 and self.list.count():self.list.setCurrentRow(0)
        self.update_controls()

    def update_controls(self):
        self.refresh_button.setEnabled(not self.busy)
        self.pair_button.setEnabled(not self.busy)
        self.bulk_on.setEnabled(not self.busy and self.list.count()>0)
        self.bulk_off.setEnabled(not self.busy and self.list.count()>0)
        item = self.list.currentItem()
        entity = item.data(C.Qt.UserRole) if item else ''
        light = bool(entity and item and 'unavailable' not in item.text())
        for i, button in enumerate(self.actions):
            button.setEnabled(not self.busy and light)
