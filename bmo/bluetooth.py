from .touch import TouchListWidget
from .touch import TouchComboBox
"""Touch controls for BlueZ pairing and PipeWire audio output."""
import json
import re
import shutil
import subprocess
import threading
import time

from PyQt5 import QtCore as C, QtWidgets as W
from .touch import TouchPushButton, TouchSlider
from .icons import icon

worker_context = threading.local()


def command(*args, timeout=6):
    cancelled = getattr(worker_context, 'cancelled', None)
    if cancelled and cancelled.is_set():
        raise ValueError('Operation cancelled.')
    process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    deadline = time.monotonic() + timeout
    while True:
        if cancelled and cancelled.is_set():
            process.kill();process.communicate()
            raise ValueError('Operation cancelled.')
        try:
            output, error = process.communicate(timeout=.2)
            break
        except subprocess.TimeoutExpired:
            if time.monotonic() >= deadline:
                process.kill();output,error = process.communicate()
                raise ValueError('The device did not respond in time. Try again.')
    if process.returncode:
        raise subprocess.CalledProcessError(process.returncode, args, output=output + error)
    return output


def devices(*filters):
    entries = {}
    for line in command('bluetoothctl', 'devices', *filters).splitlines():
        match = re.fullmatch(r'Device ([\dA-F:]{17})\s+(.+)', line)
        if match:
            address, name = match.groups()
            entries[address] = name
    return entries


def audio_outputs():
    # No selected output is valid while audio devices are appearing/disappearing.
    # Parse the actual header; diagnostic timestamps are not PipeWire node IDs.
    try:
        current = command('wpctl', 'inspect', '@DEFAULT_AUDIO_SINK@')
    except subprocess.CalledProcessError:
        current = ''
    match = re.search(r'^\s*id\s+(\d+),', current, re.MULTILINE)
    current_id = int(match.group(1)) if match else None
    outputs = []
    for obj in json.loads(command('pw-dump')):
        props = (obj.get('info') or {}).get('props') or {}
        if props.get('media.class') != 'Audio/Sink':
            continue
        name = props.get('node.description', props.get('node.name', 'Audio output'))
        if props.get('api.bluez5.address') or props.get('node.name', '').startswith('bluez_output.'):
            name += ' · Bluetooth'
        elif 'hdmi' in props.get('node.name', '').lower():
            name = 'Display speakers · HDMI'
        outputs.append((obj['id'], name))
    return current_id, outputs


class BluetoothDialog(W.QDialog):
    completed = C.pyqtSignal(str, object)

    def __init__(self, parent):
        super().__init__(parent)
        self.closed = threading.Event()
        self.cancelled = threading.Event()
        self.setWindowTitle('Controllers & Bluetooth')
        self.setWindowFlags(C.Qt.Dialog | C.Qt.FramelessWindowHint)
        self.setMinimumSize(800, 450)
        self.resize(940, 530)
        self.setStyleSheet('''
            QDialog { background:#101822; color:#edf0da; }
            QFrame#devicePanel { background:#192531; border:1px solid #415653; border-radius:20px; }
            QLabel { color:#edf0da; background:transparent; }
            QLabel#heading { font-size:32px; font-weight:700; }
            QLabel#panelTitle { color:#f0ebda; font-size:21px; font-weight:700; }
            QListWidget, QComboBox { background:#1e2d38; color:#edf0da; border:1px solid #456458;
                border-radius:12px; padding:6px; font-size:16px; }
            QListWidget::item { min-height:51px; padding-left:12px; border-bottom:1px solid #354b4c; }
            QListWidget::item:selected { background:#3d604f; color:white; border-radius:8px; }
            QPushButton { background:#273d3d; border:1px solid #56706a; border-radius:14px;
                min-height:37px; font-size:15px; padding:6px 12px; text-align:center; }
            QPushButton:focus, QComboBox:focus, QListWidget:focus { border:2px solid #d3e6bd; }
            QPushButton:pressed { background:#466959; }
            QPushButton:disabled { color:#82988c; }
            QSlider::groove:horizontal { height:6px;background:#435959;border-radius:3px; }
            QSlider::sub-page:horizontal { background:#9dcaad;border-radius:3px; }
            QSlider::handle:horizontal { width:20px;margin:-7px 0;background:#d1e7bd;border-radius:10px; }
            QSlider:focus { border:2px solid #a4c4aa;border-radius:8px; }
        ''')
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(21, 17, 21, 16)
        header = W.QHBoxLayout()
        heading = W.QLabel('Bluetooth & audio')
        heading.setObjectName('heading')
        header.addWidget(heading, 1)
        self.done_button = TouchPushButton('Done')
        self.done_button.clicked.connect(self.accept)
        header.addWidget(self.done_button)
        layout.addLayout(header)
        self.status = W.QLabel('Put the device in pairing mode, then select Scan.')
        self.status.setTextFormat(C.Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(34)
        layout.addWidget(self.status)
        columns = W.QHBoxLayout()
        columns.setSpacing(14)
        layout.addLayout(columns, 1)
        device_panel = W.QFrame()
        device_panel.setObjectName('devicePanel')
        device_layout = W.QVBoxLayout(device_panel)
        device_layout.setContentsMargins(13, 13, 13, 13)
        columns.addWidget(device_panel, 3)
        filters = W.QHBoxLayout()
        self.filter = TouchComboBox()
        self.filter.addItems(['All devices', 'Controllers', 'Speakers & headphones'])
        self.filter.currentIndexChanged.connect(self.filter_devices)
        filters.addWidget(self.filter, 1)
        self.scan_button = TouchPushButton('Scan')
        self.scan_button.clicked.connect(self.start_scan)
        filters.addWidget(self.scan_button)
        device_layout.addLayout(filters)
        self.list = TouchListWidget()
        self.list.setVerticalScrollMode(W.QAbstractItemView.ScrollPerPixel)
        self.list.currentItemChanged.connect(self.update_buttons)
        self.list.itemActivated.connect(lambda _: self.connect_device() if self.connect_button.isEnabled() else None)
        device_layout.addWidget(self.list, 1)
        controls = W.QHBoxLayout()
        self.connect_button = TouchPushButton('Pair / connect')
        self.connect_button.clicked.connect(self.connect_device)
        disconnect = TouchPushButton('Disconnect')
        disconnect.clicked.connect(self.disconnect_device)
        self.disconnect_button = disconnect
        self.forget_button = TouchPushButton('Forget device')
        self.forget_button.clicked.connect(self.forget_device)
        for control in (self.connect_button, disconnect, self.forget_button):
            controls.addWidget(control)
        device_layout.addLayout(controls)
        audio_panel = W.QFrame()
        audio_panel.setObjectName('devicePanel')
        audio_layout = W.QVBoxLayout(audio_panel)
        audio_layout.setContentsMargins(15, 14, 15, 14)
        audio_layout.setSpacing(14)
        columns.addWidget(audio_panel, 2)
        audio_title = W.QLabel('Audio output')
        audio_title.setObjectName('panelTitle')
        audio_layout.addWidget(audio_title)
        self.outputs = TouchComboBox()
        self.outputs.setAccessibleName('Audio output')
        self.outputs.activated.connect(self.set_output)
        self.outputs.setMinimumHeight(46)
        self.outputs.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.outputs.setMinimumContentsLength(14)
        audio_layout.addWidget(self.outputs)
        self.volume_label = W.QLabel('Volume')
        audio_layout.addWidget(self.volume_label)
        self.volume = TouchSlider(C.Qt.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setMinimumHeight(32)
        self.volume.setAccessibleName('Speaker volume')
        self.volume.valueChanged.connect(lambda value: self.volume_label.setText(f'Volume  ·  {value}%'))
        self.volume.sliderReleased.connect(self.set_volume)
        audio_layout.addWidget(self.volume)
        self.mute = TouchPushButton('Mute')
        self.mute.clicked.connect(self.toggle_mute)
        audio_layout.addWidget(self.mute)
        audio_layout.addStretch()
        hint = W.QLabel('Xbox: hold Pair until the Xbox light flashes rapidly.')
        hint.setWordWrap(True)
        hint.setStyleSheet('color:#a8bcb6;font-size:14px;')
        audio_layout.addWidget(hint)

        self.busy = False
        self.refreshing = False
        self.scan = C.QProcess(self)
        self.scan.setProcessChannelMode(C.QProcess.MergedChannels)
        self.scan.readyRead.connect(self.scan_output)
        self.scan.finished.connect(self.scan_finished)
        self.scan.stateChanged.connect(self.update_buttons)
        self.scan.errorOccurred.connect(self.scan_error)
        self.scan_timer = C.QTimer(self)
        self.scan_timer.setSingleShot(True)
        self.scan_timer.timeout.connect(lambda: self.stop_scan(finished=True))
        self.scan_started = False
        self.scan_paused = False
        self.completed.connect(self.apply_result)
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1700)
        self.update_buttons()
        self.refresh()

    def run(self, job, operation):
        def worker():
            worker_context.cancelled = self.cancelled
            try:
                result = operation()
                payload = (result, '')
            except (OSError, ValueError, IndexError, TypeError, subprocess.SubprocessError) as error:
                message = getattr(error, 'output', '') or str(error)
                if isinstance(message, bytes):
                    message = message.decode('utf-8', 'replace')
                lines = message.strip().splitlines()
                payload = (None, lines[-1] if lines else 'The system command failed.')
            if not self.closed.is_set():
                try:
                    self.completed.emit(job, payload)
                except RuntimeError:
                    pass  # The user may close a dialog while its command finishes.
        threading.Thread(target=worker, daemon=True).start()

    def refresh(self):
        if self.refreshing or self.busy or not self.timer.isActive():
            return
        self.refreshing = True

        def snapshot():
            paired = devices('Paired')
            connected = devices('Connected')
            found = devices() if self.scan_started else {}
            audio = audio_outputs()
            try:
                level = command('wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@', timeout=2)
            except (OSError, ValueError, subprocess.SubprocessError):
                level = ''
            return paired, connected, found, audio, level

        self.run('refresh', snapshot)

    def start_scan(self):
        if self.busy:return
        if self.scan.state() != C.QProcess.NotRunning:
            self.stop_scan()
            return
        self.busy = True
        self.update_buttons()
        self.status.setText('Turning on Bluetooth…')

        def power():
            rfkill = shutil.which('rfkill') or '/usr/sbin/rfkill'
            command(rfkill, 'unblock', 'bluetooth')
            for _ in range(4):
                if 'Powered: yes' in command('bluetoothctl', 'show'):
                    return
                try:
                    command('bluetoothctl', 'power', 'on')
                    return
                except subprocess.CalledProcessError as error:
                    if 'Error.Busy' not in error.output:
                        raise
                    threading.Event().wait(0.4)
            if 'Powered: yes' not in command('bluetoothctl', 'show'):
                raise ValueError('Bluetooth could not be powered on.')

        self.run('power', power)

    def scan_output(self):
        output = bytes(self.scan.readAll()).decode(errors='replace')
        if 'Failed to start discovery' in output:
            self.status.setText('Bluetooth scan failed. Tap Scan to retry.')
            self.scan_paused = True

    def stop_scan(self, finished=False):
        self.scan_timer.stop()
        self.scan_paused = True
        self.status.setText('Scan finished. Tap Scan to search again.' if finished else
                            'Scan stopped. Tap Scan to search again.')
        if self.scan.state() != C.QProcess.NotRunning:
            self.scan.kill()
        self.update_buttons()

    def scan_error(self, error):
        if error == C.QProcess.FailedToStart:
            self.scan_timer.stop()
            self.scan_paused = True
            self.status.setText('Could not start scanning. Tap Scan to retry.')
        self.update_buttons()

    def scan_finished(self):
        self.scan_timer.stop()
        if not self.busy and not self.scan_paused:
            self.status.setText('Scan finished. Select a device, or tap Scan again.')
        self.update_buttons()
        self.refresh()

    def connect_device(self):
        item = self.list.currentItem()
        address, paired, _ = item.data(C.Qt.UserRole)

        def connect():
            if not paired:
                command('bluetoothctl', '--agent', 'NoInputNoOutput', '--timeout', '22',
                        'pair', address, timeout=25)
            command('bluetoothctl', 'trust', address)
            if address not in devices('Connected'):
                command('bluetoothctl', '--timeout', '12', 'connect', address, timeout=15)
            for _ in range(3):
                threading.Event().wait(1)
                state = command('bluetoothctl', 'info', address)
                if not re.search(r'^\s*Connected: yes$', state, re.M):
                    raise ValueError('The device disconnected again. Turn it fully off, then on, and retry.')

        self.operate('Connecting…', 'Connected. Controllers are ready for games. Speakers use Audio output below.', connect)

    def disconnect_device(self):
        address, _, _ = self.list.currentItem().data(C.Qt.UserRole)
        self.operate('Disconnecting…', 'Device disconnected.',
                     lambda: command('bluetoothctl', 'disconnect', address))

    def forget_device(self):
        item = self.list.currentItem()
        if item is None or self.busy:return
        address, paired, connected = item.data(C.Qt.UserRole)
        name = item.text().rsplit('   ·   ', 1)[0]
        dialog = W.QDialog(self)
        dialog.setWindowFlags(C.Qt.Dialog | C.Qt.FramelessWindowHint)
        dialog.setFixedWidth(480)
        layout = W.QVBoxLayout(dialog)
        layout.setContentsMargins(24,24,24,24)
        title = W.QLabel('Forget ' + name + '?')
        title.setTextFormat(C.Qt.PlainText)
        title.setWordWrap(True)
        title.setStyleSheet('font-size:23px;font-weight:bold;')
        layout.addWidget(title)
        note = W.QLabel('This clears its saved pairing from BMO. You will need to put the device in pairing mode and pair it again.')
        note.setWordWrap(True)
        layout.addWidget(note)
        row = W.QHBoxLayout()
        cancel = TouchPushButton('Cancel')
        cancel.clicked.connect(dialog.reject)
        cancel.setDefault(True)
        forget = TouchPushButton('Forget device')
        forget.clicked.connect(dialog.accept)
        row.addWidget(cancel);row.addWidget(forget);layout.addLayout(row)
        if dialog.exec_() != W.QDialog.Accepted:return
        self.operate('Forgetting device…', 'Device forgotten. Put it in pairing mode, tap Scan, then Pair / connect.',
                     lambda: command('bluetoothctl', 'remove', address))

    def set_output(self):
        output_id = self.outputs.currentData()
        if not self.busy and output_id is not None:
            self.operate('Switching audio…', 'Audio output selected.',
                         lambda: command('wpctl', 'set-default', str(output_id)))

    def set_volume(self):
        if not self.busy:
            value = str(self.volume.value()) + '%'
            self.operate('Adjusting volume…', 'Speaker volume updated.',
                         lambda: command('wpctl', 'set-volume', '-l', '1.0', '@DEFAULT_AUDIO_SINK@', value))

    def toggle_mute(self):
        if not self.busy:
            self.operate('Adjusting audio…', 'Speaker mute updated.',
                         lambda: command('wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', 'toggle'))

    def operate(self, progress, success, action):
        self.busy = True
        self.status.setText(progress)
        self.update_buttons()
        self.run(success, action)

    def apply_result(self, job, payload):
        if self.closed.is_set():
            return
        result, error = payload
        if job == 'refresh':
            self.refreshing = False
            if error:
                if not self.busy:
                    self.status.setText('Could not load Bluetooth or audio devices. ' + error)
                return
            self.show_devices(*result)
        else:
            if not self.timer.isActive():
                return
            self.busy = False
            if error:
                if 'br-connection-refused' in error or 'Connection refused' in error:
                    error = ('The device refused the connection. Put it in pairing mode and disconnect it from other devices. '
                             'If it still fails, use Forget device and pair again.')
                elif 'Host is down' in error:
                    error = 'The device is not responding. Turn it on and enable pairing mode, then retry.'
                self.status.setText('Could not complete the action. ' + error)
                self.scan_paused = True
            elif job == 'power':
                self.scan_started = True
                self.scan_paused = False
                self.status.setText('Scanning for nearby devices…')
                self.scan.start('bluetoothctl', ['--timeout', '30', 'scan', 'on'])
                self.scan_timer.start(30000)
            else:
                self.status.setText(job)
                self.scan_paused = True
            self.refresh()
        self.update_buttons()

    def show_devices(self, paired, connected, found, audio, level=''):
        scroll = self.list.verticalScrollBar().value()
        self.list.blockSignals(True)
        entries = {**found, **paired, **connected}
        rows = {self.list.item(i).data(C.Qt.UserRole)[0]: self.list.item(i) for i in range(self.list.count())}
        for address, item in list(rows.items()):
            if address not in entries:
                self.list.takeItem(self.list.row(item))
        for address, name in sorted(entries.items(), key=lambda pair: (
                self.device_kind(pair[1]) != 'controller', pair[0] not in connected,
                pair[0] not in paired, pair[1].lower())):
            if address not in paired and name.replace('-', ':') == address:
                continue
            status = 'Connected' if address in connected else 'Paired' if address in paired else 'Nearby'
            item = rows.get(address)
            if item is None:
                item = W.QListWidgetItem()
                if self.device_kind(name) == 'controller':
                    self.list.insertItem(0, item)
                else:
                    self.list.addItem(item)
            item.setText(f'{name}   ·   {status}')
            kind = self.device_kind(name)
            item.setIcon(icon({'controller': 'games', 'audio': 'music'}.get(kind, 'settings'),
                              '#c9e3ab' if address in connected else '#a7bbc4'))
            item.setData(C.Qt.UserRole, (address, address in paired, address in connected))
            item.setData(C.Qt.UserRole + 1, self.device_kind(name))
            item.setHidden(not self.visible_kind(self.device_kind(name)))
        self.list.blockSignals(False)
        if self.list.currentRow() < 0:
            first = next((self.list.item(i) for i in range(self.list.count())
                          if not self.list.item(i).isHidden()), None)
            if first is not None:
                self.list.setCurrentItem(first)
        self.list.verticalScrollBar().setValue(scroll)
        current_id, outputs = audio
        if not self.outputs.view().isVisible() and not self.busy:
            self.outputs.clear()
            for output_id, name in outputs:
                self.outputs.addItem(name, output_id)
            self.outputs.setCurrentIndex(self.outputs.findData(current_id))
        match = re.search(r'Volume:\s*([0-9.]+)', level)
        if match and not self.volume.isSliderDown() and not self.busy:
            self.volume.setValue(round(float(match[1]) * 100))
            self.mute.setText('Unmute' if '[MUTED]' in level else 'Mute')
        self.update_buttons()

    @staticmethod
    def device_kind(name):
        if re.search(r'xbox|controller|gamepad|dualshock|dualsense|8bitdo|joy.con|pro controller', name, re.I):
            return 'controller'
        if re.search(r'speaker|headphone|headset|audio|sound|bose|jbl|buds|airpods', name, re.I):
            return 'audio'
        return 'other'

    def visible_kind(self, kind):
        return self.filter.currentIndex() == 0 or kind == ('controller' if self.filter.currentIndex() == 1 else 'audio')

    def filter_devices(self):
        for index in range(self.list.count()):
            item = self.list.item(index)
            item.setHidden(not self.visible_kind(item.data(C.Qt.UserRole + 1)))
        self.list.verticalScrollBar().setValue(0)
        current = self.list.currentItem()
        if current is None or current.isHidden():
            first = next((self.list.item(i) for i in range(self.list.count())
                          if not self.list.item(i).isHidden()), None)
            if first is not None:
                self.list.setCurrentItem(first)
        self.update_buttons()

    def update_buttons(self):
        item = self.list.currentItem()
        if item and item.isHidden():
            item = None
        connected = bool(item and item.data(C.Qt.UserRole)[2])
        scanning = self.scan.state() != C.QProcess.NotRunning
        self.scan_button.setText('Stop scan' if scanning else 'Scan')
        self.scan_button.setEnabled(not self.busy)
        self.connect_button.setEnabled(not self.busy and item is not None and not connected)
        self.disconnect_button.setEnabled(not self.busy and connected)
        self.forget_button.setEnabled(not self.busy and item is not None)
        self.outputs.setEnabled(not self.busy and bool(self.outputs.count()))
        self.volume.setEnabled(self.outputs.isEnabled())
        self.mute.setEnabled(self.outputs.isEnabled())
        self.done_button.setEnabled(True)
        self.done_button.setText('Cancel & close' if self.busy else 'Done')

    def done(self, result):
        self.cancelled.set()
        self.timer.stop()
        self.scan_timer.stop()
        self.closed.set()
        if self.scan.state() != C.QProcess.NotRunning:
            self.scan.kill()
            self.scan.waitForFinished(1000)
        super().done(result)
