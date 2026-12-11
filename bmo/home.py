from .touch import TouchListWidget
from .touch import TouchSlider
"""Independent AiDot lights and Apple Find My entry point."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W
from .touch import TouchPushButton
from .icons import icon


class LightTileDelegate(W.QStyledItemDelegate):
    def sizeHint(self, option, index):
        return self.parent().gridSize()

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(G.QPainter.Antialiasing)
        rect = C.QRectF(option.rect).adjusted(4, 4, -4, -4)
        state = index.data(C.Qt.UserRole + 1)
        selected = bool(option.state & W.QStyle.State_Selected)
        focused = selected and self.parent().hasFocus()
        accent = G.QColor({'on': '#f2cf87', 'off': '#a4bdbb'}.get(state, '#8190a1'))
        gradient = G.QLinearGradient(rect.topLeft(), rect.bottomRight())
        gradient.setColorAt(0, G.QColor('#38382e' if state == 'on' else '#263440'))
        gradient.setColorAt(1, G.QColor('#171e2b'))
        painter.setBrush(gradient)
        painter.setPen(G.QPen(accent if focused else G.QColor('#76988b' if selected else '#3b4654'),
                              3 if focused else 1))
        painter.drawRoundedRect(rect, 19, 19)
        icon('light', accent.name()).paint(painter, int(rect.left()) + 16, int(rect.top()) + 14, 35, 35)
        painter.setPen(accent)
        font = G.QFont('DejaVu Sans', 11, G.QFont.DemiBold)
        painter.setFont(font)
        state_text = {'on': 'On', 'off': 'Off'}.get(state, 'Unavailable')
        percent = index.data(C.Qt.UserRole + 2)
        status = f'{state_text}  Â·  {percent}%' if state == 'on' else state_text
        painter.drawText(C.QRectF(rect.left() + 60, rect.top() + 12, rect.width() - 75, 38),
                         C.Qt.AlignVCenter, status)
        font.setPointSize(16)
        painter.setFont(font)
        painter.setPen(G.QColor('#f5f0e5'))
        name = G.QFontMetrics(font).elidedText(index.data(C.Qt.DisplayRole), C.Qt.ElideRight,
                                               max(1, int(rect.width()) - 36))
        painter.drawText(rect.adjusted(18, 54, -18, -16), C.Qt.AlignVCenter, name)
        painter.restore()


class LightGrid(TouchListWidget):
    def __init__(self):
        super().__init__()
        self.setViewMode(W.QListView.IconMode)
        self.setMovement(W.QListView.Static)
        self.setResizeMode(W.QListView.Adjust)
        self.setWrapping(True)
        self.setVerticalScrollMode(W.QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff)
        self.setItemDelegate(LightTileDelegate(self))
        self.setStyleSheet('background:transparent;border:0;padding:0;')

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = self.contentsRect().width() - self.verticalScrollBar().sizeHint().width() - 12
        columns = 2 if width >= 600 else 1
        self.setGridSize(C.QSize(max(1, width // columns), 148))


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
            QPushButton#homeTile { background:#24313e;border:1px solid #455664;border-radius:16px;
                min-height:51px;font-size:17px;font-weight:600; }
            QPushButton#homeTile:focus { background:#334c44;border:3px solid #d3e6bd; }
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
        close = TouchPushButton('â€¹'); close.setFixedWidth(52); close.clicked.connect(back)
        top.addWidget(close)
        title = W.QLabel('Lights'); title.setStyleSheet('color:#f5f0e5;font-size:34px;font-weight:bold;')
        top.addWidget(title,1)
        self.refresh_button = TouchPushButton('Refresh')
        self.refresh_button.clicked.connect(lambda:self.request('home_status'))
        top.addWidget(self.refresh_button)
        self.pair_button = TouchPushButton('Connect lights'); self.pair_button.clicked.connect(self.pair)
        top.addWidget(self.pair_button)
        layout.addLayout(top)
        lights = W.QHBoxLayout()
        self.status = W.QLabel('Connecting to your lightsâ€¦')
        self.status.setWordWrap(True)
        self.status.setStyleSheet('font-size:15px;color:#a9c1b8;')
        lights.addWidget(self.status, 1)
        self.bulk_on=TouchPushButton('All on');self.bulk_off=TouchPushButton('All off')
        self.bulk_on.setAccessibleName('All lights on');self.bulk_off.setAccessibleName('All lights off')
        self.bulk_on.clicked.connect(lambda:self.all_lights('home_all_on'))
        self.bulk_off.clicked.connect(lambda:self.all_lights('home_all_off'))
        for tile in (self.bulk_on,self.bulk_off):
            tile.setObjectName('homeTile')
            tile.setMinimumWidth(112)
            lights.addWidget(tile)
        layout.addLayout(lights)
        self.list = LightGrid()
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
        self.list.currentItemChanged.connect(self.select_light)
        self.list.itemActivated.connect(lambda _: self.activate_light())
        self.received.connect(self.finish)
        W.QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.timer = C.QTimer(self)
        self.timer.setInterval(10000)
        self.timer.timeout.connect(lambda: self.request('home_status'))
        self.update_controls()

    def all_lights(self, action):
        if self.busy:return
        self.log_light_event('all_lights', action=action)
        self.voice_pending=True
        self.request(action)

    def ring_phone(self):
        runtime = self.home / '.local/share/bmo-find-iphone/.venv/bin/python'
        if not runtime.is_file():
            W.QMessageBox.information(self, 'Find iPhone', 'Set up the optional Find iPhone integration first. See the BMO guide.')
            return
        source = Path(__file__).resolve().parents[1]
        C.QProcess.startDetached(sys.executable, ['-m', 'bmo.find_iphone', '--ring'], str(source))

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

    def select_light(self, item, previous):
        if item is not None and item.data(C.Qt.UserRole + 1) == 'on':
            self.brightness.setValue(max(1, item.data(C.Qt.UserRole + 2)))
        self.update_controls()

    def activate_light(self):
        item = self.list.currentItem()
        if item is not None and self.actions[0].isEnabled():
            self.selected('home_off' if item.data(C.Qt.UserRole + 1) == 'on' else 'home_on')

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
        previous_scroll = self.list.verticalScrollBar().value()
        self.list.clear()
        devices = reply.get('devices', [])
        for device in devices:
            percent = round((device.get('brightness') or 0) * 100 / 255)
            name={'Talllamp':'Tall lamp','Tinylampp':'Tiny lamp','LIVINGSIDE':'Living side','DOORSIDE':'Door side'}.get(device['name'],device['name'])
            item = W.QListWidgetItem(name, self.list)
            item.setData(C.Qt.UserRole, device['id'])
            item.setData(C.Qt.UserRole + 1, device['state'])
            item.setData(C.Qt.UserRole + 2, percent)
            item.setData(C.Qt.AccessibleDescriptionRole, f'{device["state"]}, {percent}%')
            if device['id'] == selected:
                self.list.setCurrentItem(item)
        online=sum(device['state']!='unavailable' for device in devices)
        self.status.setText(reply.get('message') or (f'{online} of {len(devices)} lights connected' if devices else 'No lights found. Tap Connect lights.'))
        if self.list.currentRow()<0 and self.list.count():self.list.setCurrentRow(0)
        self.list.doItemsLayout()
        self.list.verticalScrollBar().setValue(previous_scroll)
        self.update_controls()

    def update_controls(self):
        self.refresh_button.setEnabled(not self.busy)
        self.pair_button.setEnabled(not self.busy)
        self.bulk_on.setEnabled(not self.busy and self.list.count()>0)
        self.bulk_off.setEnabled(not self.busy and self.list.count()>0)
        item = self.list.currentItem()
        entity = item.data(C.Qt.UserRole) if item else ''
        light = bool(entity and item and item.data(C.Qt.UserRole + 1) != 'unavailable')
        for i, button in enumerate(self.actions):
            button.setEnabled(not self.busy and light)
