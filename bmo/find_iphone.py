"""Small private setup / ring panel, also usable over the existing SSH connection."""
from pathlib import Path
import json
import subprocess
import sys
import threading
from PyQt5 import QtCore as C, QtWidgets as W

class PhonePanel(W.QWidget):
    received = C.pyqtSignal(object)

    def __init__(self, send, ring_mode=False):
        super().__init__()
        self.send_request = send
        self.busy = False
        self.ring_mode = ring_mode
        self.last_action = None
        self.choosing = False
        self.setWindowTitle('BMO • Find your iPhone')
        self.resize(540, 230)
        self.setStyleSheet('QWidget{background:#142824;color:#edf0da;font-size:17px;} '
                           'QLineEdit,QComboBox{background:#243e36;padding:9px;} '
                           'QPushButton{background:#36554a;padding:10px;border-radius:9px;} '
                           'QPushButton:disabled{color:#7d8c81;}')
        layout = W.QVBoxLayout(self)
        self.title = W.QLabel('Find your iPhone')
        self.title.setStyleSheet('font-size:28px;font-weight:bold;')
        layout.addWidget(self.title)
        self.status = W.QLabel('Connecting to your saved iPhone…')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.auth = W.QWidget()
        auth_layout = W.QVBoxLayout(self.auth)
        form = W.QFormLayout()
        self.email = W.QLineEdit(); self.email.setPlaceholderText('Apple account email')
        self.password = W.QLineEdit(); self.password.setEchoMode(W.QLineEdit.Password)
        self.code = W.QLineEdit(); self.code.setPlaceholderText('Apple verification code')
        form.addRow('Apple account', self.email); form.addRow('Password', self.password)
        auth_layout.addLayout(form)
        self.buttons = []
        row = W.QHBoxLayout()
        for text, callback in [('Connect Apple account', self.login)]:
            button = W.QPushButton(text); button.clicked.connect(callback); row.addWidget(button); self.buttons.append(button)
        auth_layout.addLayout(row)
        layout.addWidget(self.auth)
        self.verification = W.QWidget()
        verify_layout = W.QHBoxLayout(self.verification)
        verify_layout.addWidget(self.code)
        verify = W.QPushButton('Verify code')
        verify.clicked.connect(lambda: self.request('verify', code=self.code.text()))
        verify_layout.addWidget(verify); self.buttons.append(verify)
        layout.addWidget(self.verification)
        self.picker = W.QWidget()
        picker_layout = W.QVBoxLayout(self.picker)
        self.phones = W.QComboBox(); picker_layout.addWidget(self.phones)
        row = W.QHBoxLayout()
        for text, callback in [('Save phone', lambda: self.request('select', device_id=self.phones.currentData())),
                               ('Refresh', lambda: self.request('status'))]:
            button = W.QPushButton(text); button.clicked.connect(callback); row.addWidget(button); self.buttons.append(button)
        picker_layout.addLayout(row)
        layout.addWidget(self.picker)
        self.connected = W.QWidget()
        ready = W.QHBoxLayout(self.connected)
        self.ring_button = W.QPushButton('Ring iPhone')
        self.ring_button.clicked.connect(lambda: self.request('ring'))
        ready.addWidget(self.ring_button);self.buttons.append(self.ring_button)
        change = W.QPushButton('Change phone')
        change.clicked.connect(self.choose_phone)
        ready.addWidget(change);self.buttons.append(change)
        close = W.QPushButton('Done');close.clicked.connect(self.close);ready.addWidget(close)
        layout.addWidget(self.connected)
        footer = W.QLabel('Ctrl + Alt + I  •  Find My sound')
        footer.setStyleSheet('color:#a9c1b8;font-size:14px;')
        layout.addWidget(footer)
        self.set_page('loading')
        self.received.connect(self.finish)

    def set_page(self, page):
        self.auth.setVisible(page == 'auth')
        self.verification.setVisible(page == 'verify')
        self.picker.setVisible(page == 'picker')
        self.connected.setVisible(page == 'connected')
        self.resize(540, 410 if page == 'auth' else 260)

    def choose_phone(self):
        self.choosing = True
        self.set_page('picker')
        self.request('status')

    def login(self):
        self.request('login', email=self.email.text(), password=self.password.text())
        self.password.clear()

    def request(self, action, **fields):
        if self.busy: return
        self.busy = True
        self.last_action = action
        self.status.setText('Contacting Apple…')
        for button in self.buttons: button.setEnabled(False)
        def run():
            try: reply = self.send_request({'action': action, **fields})
            except Exception: reply = {'ok': False, 'message': 'The connection failed. Close this window and try again.'}
            self.received.emit(reply)
        threading.Thread(target=run, daemon=True).start()

    def finish(self, reply):
        self.busy = False
        self.status.setText(reply.get('message', 'Ready'))
        self.code.clear()
        for button in self.buttons: button.setEnabled(True)
        if reply.get('verify'):
            self.title.setText('Verify Apple sign-in')
            self.set_page('verify')
            return
        if reply.get('setup'):
            self.title.setText('Connect your iPhone')
            self.set_page('auth')
            return
        if not reply.get('ok'):
            self.title.setText('Couldn’t send the sound')
            self.set_page('connected')
            self.ring_button.setText('Try again')
            return
        if 'devices' in reply:
            self.phones.clear()
            for phone in reply['devices']:
                self.phones.addItem(phone['name'] + ' — ' + phone['model'], phone['id'])
            index = self.phones.findData(reply.get('selected'))
            if index >= 0: self.phones.setCurrentIndex(index)
            if self.last_action == 'select': self.choosing = False
            if reply.get('selected') and not self.choosing:
                self.title.setText('Your iPhone is connected')
                self.set_page('connected')
            else:
                self.title.setText('Choose your iPhone')
                self.set_page('picker')
        if self.last_action == 'ring':
            self.title.setText('Sound requested')
            self.set_page('connected')
            self.ring_button.setText('Ring again')
            if self.ring_mode:
                C.QTimer.singleShot(4500, self.close)

def main():
    binary = Path.home()/'.local/share/bmo-find-iphone/.venv/bin/python'
    worker = Path(__file__).with_name('find_iphone_worker.py')
    process = subprocess.Popen([str(binary), str(worker)], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    def send(value):
        process.stdin.write(json.dumps(value)+'\n');process.stdin.flush()
        line = process.stdout.readline()
        return json.loads(line) if line else {'ok': False, 'message': 'Phone connection ended. Close and reopen this window.'}
    app = W.QApplication(sys.argv[:1])
    panel = PhonePanel(send, ring_mode='--ring' in sys.argv)
    panel.show()
    C.QTimer.singleShot(0, lambda: panel.request('ring' if '--ring' in sys.argv else 'status'))
    try: app.exec_()
    finally:
        process.terminate()

if __name__ == '__main__': main()
