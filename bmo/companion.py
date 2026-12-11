from .touch import TouchComboBox
"""Ask BMO: text over ChatGPT plan usage, speech handled on the Pi."""
from pathlib import Path
from datetime import datetime
import time
import json
import hashlib
import re
import shutil
import threading
import wave

from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W

from .companion_client import ChatGPTPlan, CompanionError, DeviceCommand, atomic_private_json
from .companion_format import reply_document, spoken_reply
from .companion_weather import ATTRIBUTION, forecast, weather_question
from .companion_actions import action_request, command_candidate, normalize
from .speech_motion import FRAME_SECONDS, speech_levels
from .voice_audio import VOICE_NODE
from .touch import TouchPushButton


class CompanionPage(W.QWidget):
    browser_url = C.pyqtSignal(str)
    finished = C.pyqtSignal(str, object)
    failed = C.pyqtSignal(str)
    source = C.pyqtSignal(str, str)
    voice_state = C.pyqtSignal(str, bool)
    audio_focus = C.pyqtSignal(bool)
    feedback = C.pyqtSignal(str, str)
    account_changed = C.pyqtSignal(str)

    def __init__(self, home, back, face, resolve_action=None, bluetooth=None):
        super().__init__()
        self.client = ChatGPTPlan(home)
        self.voice = Path(home) / '.local/share/bmo-voice'
        self.preferences_path = Path(home) / '.config/bmo/companion/preferences.json'
        try:
            self.preferences = json.loads(self.preferences_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            self.preferences = {}
        self.temp = C.QTemporaryDir(str(Path(C.QDir.tempPath()) / 'ask-bmo-XXXXXX'))
        self.face = face
        self.resolve_action = resolve_action
        self.open_bluetooth = bluetooth
        self.after_reply = None
        self.background_talk = False
        self.wake_process = None
        self.wake_retry_at = 0.0
        self.follow_up = False
        self.voice_suspended = False
        self.follow_up_reply = False
        self.follow_up_limit = C.QTimer(self)
        self.follow_up_limit.setSingleShot(True)
        self.follow_up_limit.timeout.connect(self.expire_follow_up)
        self.wake_buffer = b''
        self.wake_armed = False
        self.last_reply = ''
        self.profile_key = ''
        self.reply_sources = []
        self.last_weather = None
        self.setObjectName('companionPage')
        self.setAttribute(C.Qt.WA_StyledBackground)
        self.history = []
        self.busy = False
        self.cancelled = threading.Event()
        self.audio = None
        self.audio_task = ''
        self.reply_levels = ()
        self.reply_started = None
        self.widget_pressed_at = None
        self.tap_recording = False
        self.piper = None
        self.piper_pending = None
        self.record_limit = C.QTimer(self)
        self.record_limit.setSingleShot(True)
        self.record_limit.timeout.connect(self.finish_recording)
        self.transcribe_limit = C.QTimer(self)
        self.transcribe_limit.setSingleShot(True)
        self.transcribe_limit.timeout.connect(self.transcription_timed_out)
        self.piper_limit = C.QTimer(self)
        self.piper_limit.setSingleShot(True)
        self.piper_limit.timeout.connect(self.piper_failed)
        self.setStyleSheet('''
            #companionPage { background:#141b27; color:#edf0da; }
            QLabel, QCheckBox { background:transparent; color:#edf0da; }
            QLabel#companionTitle { font-size:30px; font-weight:bold; }
            QLabel#companionStatus { color:#aaccb9; font-size:14px; }
            QTextEdit, QLineEdit, QComboBox {
                background:#202b3a; border:1px solid #466359; border-radius:10px;
                font-size:16px; padding:7px;
            }
            QPushButton { text-align:center; font-size:16px; padding:6px 12px; min-height:32px; }
            QPushButton:disabled { color:#8ba398; background:#1a322d; }
        ''')
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(8)
        top = W.QHBoxLayout()
        close = TouchPushButton('‹')
        close.setAccessibleName('Back to BMO')
        close.clicked.connect(back)
        top.addWidget(close)
        title = W.QLabel('Ask BMO')
        title.setObjectName('companionTitle')
        top.addWidget(title, 1)
        self.connect = TouchPushButton('Continue with ChatGPT')
        self.connect.clicked.connect(self.sign_in)
        top.addWidget(self.connect)
        self.accounts = TouchPushButton('Account')
        self.accounts.clicked.connect(self.show_accounts)
        top.addWidget(self.accounts)
        if bluetooth:
            bluetooth_button = TouchPushButton('Bluetooth')
            bluetooth_button.clicked.connect(bluetooth)
            bluetooth_button.hide()
        settings = TouchPushButton('Settings')
        settings.clicked.connect(self.show_settings)
        top.addWidget(settings)
        self.status = W.QLabel()
        self.status.setWordWrap(True)
        self.status.setObjectName('companionStatus')
        layout.addLayout(top)
        layout.addWidget(self.status)
        self.model = TouchComboBox()
        self.model.setAccessibleName('ChatGPT model')
        self.model.hide()
        model_row = W.QHBoxLayout()
        model_row.addWidget(self.model, 1)
        self.active_account = W.QLabel()
        self.active_account.setTextFormat(C.Qt.PlainText)
        self.active_account.setStyleSheet('color:#bce8ba;font-size:14px;font-weight:700;padding:0 7px;')
        self.active_account.hide()
        # Active account is visible in the header.
        self.style_mode = TouchComboBox()
        self.style_mode.setAccessibleName('Assistant mode')
        self.style_mode.addItem('General chat', 'general')
        self.style_mode.addItem('Work help', 'work')
        self.style_mode.setCurrentIndex(1 if self.preferences.get('style_mode') == 'work' else 0)
        self.style_mode.currentIndexChanged.connect(self.change_style_mode)
        model_row.addWidget(self.style_mode)
        model_tools = W.QWidget()
        model_tools.setLayout(model_row)
        layout.addWidget(model_tools)
        model_tools.hide()
        self.transcript = W.QTextBrowser()
        self.transcript.setReadOnly(True)
        self.transcript.setOpenLinks(False)
        self.transcript.anchorClicked.connect(self.open_source)
        self.transcript.setPlaceholderText('Ask a question, check the weather, or search the web.')
        body = W.QHBoxLayout()
        body.setSpacing(13)
        face.setFixedSize(330, 218)
        side = W.QVBoxLayout()
        side.setSpacing(8)
        side.addWidget(face, 0, C.Qt.AlignTop)
        self.replay = TouchPushButton('Replay reply')
        self.replay.clicked.connect(self.replay_reply)
        self.replay.setEnabled(False)
        side.addWidget(self.replay, 0, C.Qt.AlignHCenter)
        side.addStretch(1)
        body.addLayout(side)
        body.addWidget(self.transcript, 1)
        layout.addLayout(body, 1)
        compose = W.QHBoxLayout()
        self.prompt = W.QLineEdit()
        self.prompt.setMaxLength(2000)
        self.prompt.setPlaceholderText('Type a message…')
        self.prompt.returnPressed.connect(self.send)
        self.send_button = TouchPushButton('Send')
        self.send_button.clicked.connect(self.send)
        compose.addWidget(self.prompt, 1)
        keyboard = TouchPushButton('Keyboard')
        keyboard.clicked.connect(self.show_keyboard)
        compose.addWidget(keyboard)
        compose.addWidget(self.send_button)
        layout.addLayout(compose)
        voice_row = W.QHBoxLayout()
        self.mic = TouchPushButton('Hold to talk')
        self.mic.pressed.connect(self.record)
        self.mic.released.connect(self.finish_recording)
        self.response_mode = TouchComboBox()
        self.response_mode.setAccessibleName('Response mode')
        self.response_mode.addItem('Voice + text', 'voice')
        self.response_mode.addItem('Text only', 'text')
        self.response_mode.setCurrentIndex(1 if self.preferences.get('response_mode') == 'text' else 0)
        self.response_mode.currentIndexChanged.connect(self.change_response_mode)
        self.search = TouchPushButton('Live search')
        self.search.setCheckable(True)
        self.search.setToolTip('Search the web for the next message.')
        self.search.setStyleSheet('QPushButton:checked { background:#486957; border-color:#a6c99a; }')
        self.hands_free = W.QCheckBox('Hey BMO')
        self.hands_free.setChecked(bool(self.preferences.get('hands_free')))
        self.hands_free.toggled.connect(self.change_hands_free)
        self.stop = TouchPushButton('Stop audio')
        self.stop.clicked.connect(self.stop_audio)
        self.stop.clicked.connect(self.update_controls)
        self.stop.hide()
        voice_row.addWidget(self.mic)
        voice_row.addWidget(self.response_mode)
        voice_row.addWidget(self.search)
        voice_row.addWidget(self.hands_free)
        voice_row.addStretch(1)
        voice_row.addWidget(self.stop)
        layout.addLayout(voice_row)
        self.browser_url.connect(lambda url: G.QDesktopServices.openUrl(C.QUrl(url)))
        self.finished.connect(self.complete)
        self.failed.connect(self.error)
        self.source.connect(self.collect_source)
        W.QApplication.instance().aboutToQuit.connect(self.shutdown_audio)
        self.connect.setFixedWidth(170)
        self.accounts.setFixedWidth(155)
        settings.setFixedWidth(96)
        close.setFixedWidth(48)
        self.mic.setFixedWidth(160)
        self.search.setFixedWidth(125)
        self.response_mode.setFixedWidth(160)
        self.update_controls()
        timer = C.QTimer(self)
        timer.timeout.connect(self.update_controls)
        timer.start(2000)
        self.load_personal_history()
        C.QTimer.singleShot(1000, self.sync_wake)

    def change_hands_free(self):
        self.preferences['hands_free'] = self.hands_free.isChecked()
        atomic_private_json(self.preferences_path, self.preferences)
        self.wake_retry_at = 0.0
        self.sync_wake()

    def sync_wake(self):
        wanted = (not self.voice_suspended and (self.follow_up or self.hands_free.isChecked()) and self.mic_available() and
                  not self.busy and not self.audio and self.piper_pending is None)
        if not wanted and self.wake_process is not None:
            proc, self.wake_process = self.wake_process, None
            self.dispose_process(proc, graceful=True)
            self.wake_armed = False
        if not wanted or self.wake_process is not None or time.monotonic() < self.wake_retry_at:
            return
        root = self.voice / 'wake'
        binary = root / '.venv/bin/python'
        model = root / 'vosk-model-small-en-us-0.15'
        if not binary.is_file() or not model.is_dir():
            self.hands_free.setToolTip('The local wake-word model needs installation.')
            return
        proc = C.QProcess(self)
        self.wake_process = proc
        self.wake_buffer = b''
        proc.setStandardErrorFile(C.QProcess.nullDevice())
        proc.readyReadStandardOutput.connect(lambda: self.wake_output(proc))
        proc.finished.connect(lambda code, _: self.wake_stopped(proc, code))
        proc.errorOccurred.connect(lambda code: self.wake_stopped(proc)
                                   if code == C.QProcess.FailedToStart else None)
        args = [str(Path(__file__).with_name('wake_worker.py')), str(model)]
        if self.follow_up:
            args.append('--follow-up')
        proc.start(str(binary), args)

    def wake_stopped(self, proc, code=-1):
        if self.wake_process is proc:
            self.wake_process = None
            self.wake_armed = False
            self.follow_up = False
            self.follow_up_limit.stop()
            self.background_talk = False
            if code:
                self.wake_retry_at = time.monotonic() + 10
                self.status.setText('Voice listener paused. Try the talk button again.')
            self.update_controls()
        proc.deleteLater()

    def expire_follow_up(self):
        if self.follow_up:
            self.stop_audio()
            self.status.setText('Ready.')
            self.update_controls()

    def wake_output(self, proc):
        if proc is not self.wake_process:
            return
        self.wake_buffer += bytes(proc.readAllStandardOutput())
        while b'\n' in self.wake_buffer:
            line, self.wake_buffer = self.wake_buffer.split(b'\n', 1)
            try:
                event = json.loads(line)
            except ValueError:
                continue
            self.wake_armed = event.get('state') == 'listening'
            if self.wake_armed:
                self.status.setText('Your turn… say a follow-up.' if self.follow_up else
                                    'Listening… say your request.')
                self.background_talk = True
            elif event.get('state') == 'expired':
                self.status.setText('Ready.')
            elif event.get('state') == 'command':
                self.background_talk = True
                self.prompt.setText(event['text'])
                self.send(from_voice=True)
                return
            elif event.get('state') == 'ready':
                self.status.setText('Ready for “Hey BMO”.')
            self.update_controls()

    def showEvent(self, event):
        super().showEvent(event)
        if self.prefers_voice():
            self.prepare_piper()
        self.load_models()

    def load_models(self):
        if self.client.account().get('access_token') and not self.model.count() and not self.busy:
            self.run('models', self.client.models)

    def hideEvent(self, event):
        if not self.background_talk:
            self.stop_audio()
            self.close_piper()
        super().hideEvent(event)

    def update_controls(self):
        ready = not self.busy
        self.send_button.setEnabled(ready)
        self.search.setEnabled(bool(self.model.count()) and ready)
        self.replay.setEnabled(ready and self.prefers_voice() and bool(self.last_reply))
        slot = self.client.active_slot()
        profile = self.client.account(slot)
        connected = bool(profile.get('access_token'))
        label = self.client.account_label(slot, profile)
        self.active_account.setText(f'Active: {label}' if connected else 'No account signed in')
        self.accounts.setText('● ' + label + ' ▾' if connected else 'Accounts')
        signing_in = self.busy and self.job == 'sign-in'
        self.connect.setText('Cancel sign-in' if signing_in else
                             'Sign in again' if connected else 'Sign in to ChatGPT')
        self.connect.setToolTip('Sign in to the selected ChatGPT account.')
        self.connect.setEnabled(signing_in or not self.busy)
        self.connect.setVisible(signing_in or not connected)
        self.accounts.setEnabled(not self.busy)
        available = self.mic_available()
        self.mic.setEnabled((ready and available and not self.audio and self.piper_pending is None)
                            or self.audio_task in ('record', 'speak'))
        labels = {'record': 'Release to send', 'transcribe': 'Transcribing…', 'speak': 'Interrupt'}
        self.mic.setText(labels.get(self.audio_task, 'Hold to talk' if available else 'Mic unavailable'))
        self.mic.setToolTip('Connect a USB microphone to use push-to-talk.' if not available else '')
        self.hands_free.setToolTip('Say “Hey BMO” for the menu, or keep speaking to ask a question.'
                                   if available else 'Connect a USB microphone to use “Hey BMO”.')
        state = ('tap' if self.audio_task == 'record' and self.tap_recording else self.audio_task) or (
                                    'follow-up' if self.follow_up and self.wake_armed else
                                    'wake' if self.wake_armed else
                                    'synthesize' if self.piper_pending is not None else
                                    'thinking' if self.busy else '')
        self.voice_state.emit(state, self.mic.isEnabled())
        self.audio_focus.emit(bool(self.audio or self.piper_pending is not None or self.wake_armed
                                   or self.follow_up or (self.busy and self.follow_up_reply)))
        if not self.status.text():
            self.status.setText('Connect ChatGPT for conversation or ask for the weather or time.')
        self.sync_wake()

    def run(self, job, function):
        self.busy = True
        self.job = job
        self.update_controls()

        def worker():
            try:
                self.finished.emit(job, function())
            except CompanionError as exc:
                self.failed.emit(str(exc))
            except Exception:
                self.failed.emit('Ask BMO could not finish. Check your connection and try again.')

        threading.Thread(target=worker, daemon=True).start()

    def sign_in(self):
        if self.busy:
            if self.job == 'sign-in':
                self.cancelled.set()
            return
        self.authorize_account(self.client.active_slot())

    def authorize_account(self, slot):
        label = self.client.account_label(slot, self.client.account(slot))
        self.status.setText(f'Complete sign-in for {label} in the browser, then return here.')
        self.cancelled.clear()
        self.run('sign-in', lambda: self.client.authorize(self.browser_url.emit, self.cancelled, slot))

    def show_accounts(self):
        dialog = W.QDialog(self)
        dialog.setWindowTitle('ChatGPT accounts')
        dialog.setMinimumWidth(520)
        layout = W.QVBoxLayout(dialog)
        active = self.client.active_slot()
        for slot in range(len(self.client.profiles)):
            profile = self.client.account(slot)
            label = self.client.account_label(slot, profile)
            if not profile.get('client_id'):
                label = f'Add ChatGPT account {slot + 1}'
            elif not profile.get('access_token'):
                label = f'Sign in as {label}'
            elif slot != active:
                label = f'Switch to {label}'
            else:
                active_label = W.QLabel(f'✓  {label} is active')
                active_label.setTextFormat(C.Qt.PlainText)
                active_label.setStyleSheet('color:#bce8ba;font-weight:700;padding:12px 16px;')
                layout.addWidget(active_label)
                continue
            button = TouchPushButton(label)
            button.clicked.connect(lambda checked=False, index=slot: dialog.done(index + 1))
            layout.addWidget(button)
        if self.client.account().get('access_token'):
            reconnect = TouchPushButton('Sign in again to the active account')
            reconnect.clicked.connect(lambda: dialog.done(4))
            layout.addWidget(reconnect)
            sign_out = TouchPushButton('Sign out of active account')
            sign_out.clicked.connect(lambda: dialog.done(3))
            layout.addWidget(sign_out)
        done = TouchPushButton('Done')
        done.clicked.connect(dialog.reject)
        layout.addWidget(done)
        selection = dialog.exec_()
        if selection in (1, 2):
            slot = selection - 1
            if self.client.account(slot).get('access_token'):
                self.client.select_account(slot)
                self.complete('sign-in', None)
            else:
                self.authorize_account(slot)
        elif selection == 3:
            self.sign_out()
        elif selection == 4:
            self.sign_in()

    def sign_out(self):
        self.stop_audio()
        self.model.clear()
        self.model.hide()
        self.history.clear()
        self.last_weather = None
        self.last_reply = ''
        self.transcript.clear()
        self.status.setText('Signing out…')
        self.run('sign-out', self.client.sign_out)

    def complete(self, job, result):
        self.busy = False
        if job == 'reply' and isinstance(result, DeviceCommand):
            self.complete_action((result.action, result.argument))
            return
        if job == 'sign-in':
            self.stop_audio()
            self.history.clear()
            self.last_weather = None
            self.last_reply = ''
            self.transcript.clear()
            self.load_personal_history()
            self.model.clear()
            self.run('models', self.client.models)
            return
        if job == 'models':
            self.model.clear()
            for label, slug in result:
                self.model.addItem(label, slug)
            preferred = self.model.findData(self.preferences.get('model'))
            if preferred >= 0:
                self.model.setCurrentIndex(preferred)
            self.model.setVisible(bool(result))
            self.status.setText('Ready' if result else
                                'No eligible models were returned for this account.')
        elif job == 'sign-out':
            self.status.setText('Signed out. Connect your ChatGPT plan to start again.')
        elif job in ('reply', 'weather', 'local'):
            if job == 'reply':
                document = reply_document(result)
                cursor = self.transcript.textCursor()
                cursor.movePosition(G.QTextCursor.End)
                cursor.insertFragment(G.QTextDocumentFragment(document))
                self.transcript.setTextCursor(cursor)
                if self.reply_sources:
                    self.append('\nSources')
                    for title, url in self.reply_sources:
                        self.append_source(title, url)
                result = document.toPlainText()
            else:
                self.append(result)
            self.history = (self.pending + [{'role': 'assistant', 'content': result}])[-12:]
            if job == 'weather':
                self.last_weather = self.pending_weather
                self.append_source('Open-Meteo forecast', ATTRIBUTION)
            else:
                self.last_weather = None
            self.append('\n\n')
            self.status.setText('Ready')
            self.last_reply = result
            if self.profile_key:
                atomic_private_json(self.preferences_path.parent / 'profiles' / (self.profile_key + '.json'),
                                    {'history': self.history, 'preferences': self.preferences})
            if self.prefers_voice() and (self.isVisible() or self.background_talk):
                self.speak_reply(result)
            else:
                self.background_talk = False
                self.finish_action()
        self.update_controls()

    def load_personal_history(self):
        profile = self.client.account()
        identity = profile.get('client_id', '') if profile.get('access_token') else ''
        self.profile_key = hashlib.sha256(identity.encode()).hexdigest()[:24] if identity else ''
        self.history = []
        self.transcript.clear()
        if self.profile_key:
            path = self.preferences_path.parent / 'profiles' / (self.profile_key + '.json')
            try:
                stored = json.loads(path.read_text(encoding='utf-8'))
                self.history = stored.get('history', [])[-12:]
                preferences = stored.get('preferences', {})
                self.preferences.update(preferences)
                for control, key in [(self.response_mode, 'response_mode'), (self.style_mode, 'style_mode')]:
                    index = control.findData(self.preferences.get(key))
                    if index >= 0:
                        control.setCurrentIndex(index)
                for turn in self.history:
                    if turn['role'] == 'user':
                        self.append('You: ' + turn['content'] + '\n\n')
                    else:
                        self.append('BMO: ')
                        document = reply_document(turn['content'])
                        cursor = self.transcript.textCursor()
                        cursor.movePosition(G.QTextCursor.End)
                        cursor.insertFragment(G.QTextDocumentFragment(document))
                        self.transcript.setTextCursor(cursor)
                        self.append('\n\n')
            except (OSError, ValueError, KeyError, TypeError):
                self.history = []
        self.account_changed.emit(self.profile_key)

    def error(self, message):
        self.busy = False
        self.background_talk = False
        if self.job in ('reply', 'weather'):
            self.append('\n\n')
            if 'did not authorize' in message or 'cannot use ChatGPT plan' in message:
                self.model.clear()
                self.model.hide()
        self.status.setText(message)
        self.update_controls()

    def append(self, text):
        cursor = self.transcript.textCursor()
        cursor.movePosition(G.QTextCursor.End)
        cursor.insertText(text, G.QTextCharFormat())
        self.transcript.setTextCursor(cursor)
        self.transcript.ensureCursorVisible()

    def collect_source(self, title, url):
        self.reply_sources.append((title, url))

    def append_source(self, title, url):
        cursor = self.transcript.textCursor()
        cursor.movePosition(G.QTextCursor.End)
        cursor.insertText('\n', G.QTextCharFormat())
        link = G.QTextCharFormat()
        link.setAnchor(True)
        link.setAnchorHref(url)
        link.setFontUnderline(True)
        link.setForeground(G.QColor('#bce8ba'))
        cursor.insertText(title, link)
        self.transcript.setTextCursor(cursor)
        self.transcript.ensureCursorVisible()

    @staticmethod
    def open_source(url):
        if url.scheme() in ('http', 'https') and url.host():
            G.QDesktopServices.openUrl(url)

    def send(self, *, from_voice=False):
        text = self.prompt.text().strip()
        model = self.model.currentData()
        if not text or self.busy:
            return
        if from_voice:
            self.feedback.emit(text, 'heard')
        weather = weather_question(text)
        if not weather and self.last_weather and re.fullmatch(
                r'(?:and |what about |how about )?tomorrow[?.!]*', text, re.IGNORECASE):
            weather = self.last_weather, 'tomorrow'
        action = action_request(text) if self.resolve_action else None
        if not action and self.resolve_action and self.last_reply.startswith('Which game did you mean?'):
            candidate = normalize(text)
            if candidate and candidate in normalize(self.last_reply.split('I found ', 1)[-1]):
                action = 'game', candidate
        time_request = re.fullmatch(r"(?:hey bmo[ ,]+)?(?:what(?:'s| is) the time|what time is it|tell me the time|time)[?.!]*",
                                   text.replace('’', "'"), re.IGNORECASE)
        search_prefix = re.match(r'^(?:(?:hey bmo[ ,]+)?(?:search(?: the web)?(?: for)?|look up|google)\s*:?\s+)', text, re.IGNORECASE)
        live = bool(self.search.isChecked() or search_prefix)
        if not (weather or time_request or action or model):
            self.status.setText('Connect ChatGPT first for conversation and live search.')
            return
        if weather and not (weather[0] or self.preferences.get('weather_city')):
            self.status.setText('Which city? Try “Weather in Atlanta” or set a city in Assistant settings.')
            return
        self.stop_audio()
        self.follow_up_reply = from_voice
        self.prompt.clear()
        self.search.setChecked(False)
        self.reply_sources.clear()
        self.append('You: ' + text + '\nBMO: ')
        self.pending = self.history + [{'role': 'user', 'content': text}]
        if action and not search_prefix:
            self.complete_action(action)
            return
        if time_request:
            now = datetime.now().astimezone()
            self.complete('local', f'It’s {now.strftime("%I:%M %p").lstrip("0")} {now.tzname()}.')
            return
        if weather:
            city = weather[0] or self.preferences.get('weather_city', '')
            self.pending_weather = city
            unit = self.preferences.get('temperature_unit', 'fahrenheit')
            self.status.setText('Checking the latest forecast…')
            self.run('weather', lambda: forecast(city, weather[1], unit))
            return
        self.status.setText('Searching the web…' if live else 'Thinking…')
        work_help = self.style_mode.currentData() == 'work'
        search_city = ''
        if any(re.search(r'\b(?:near(?:by| me)|around (?:me|here)|in my area|local)\b',
                         turn['content'], re.IGNORECASE) for turn in self.pending if turn['role'] == 'user'):
            search_city = self.preferences.get('weather_city', '')
        self.run('reply', lambda: self.client.respond(model, self.pending, lambda _: None,
                                                     live=live, auto_search=True, source=self.source.emit,
                                                     work_help=work_help, search_city=search_city,
                                                     device_commands=bool(self.resolve_action and not live
                                                                          and command_candidate(text))))

    def complete_action(self, action):
        reply, self.after_reply = self.resolve_action(*action)
        self.complete('local', reply)
        if action[0] in ('light_on', 'light_off', 'light_brightness', 'lights_all_on', 'lights_all_off', 'find_phone'):
            # Speaker playback is optional; it must never gate a light command.
            self.finish_action()

    def change_style_mode(self):
        self.preferences['style_mode'] = self.style_mode.currentData()
        atomic_private_json(self.preferences_path, self.preferences)
        if self.style_mode.currentData() == 'work':
            self.status.setText('Work help is ready for planning, drafting, and research.')
        else:
            self.status.setText('General chat is ready.')

    def replay_reply(self):
        if self.last_reply and not self.busy:
            self.stop_audio()
            self.speak_reply(self.last_reply)

    def announce(self, text):
        self.append('BMO: ' + text + '\n\n')
        self.last_reply = text
        self.history = (self.history + [{'role': 'assistant', 'content': text}])[-12:]
        if self.profile_key:
            atomic_private_json(self.preferences_path.parent / 'profiles' / (self.profile_key + '.json'),
                                {'history': self.history, 'preferences': self.preferences})
        if self.prefers_voice() and not self.busy and not self.voice_suspended:
            self.background_talk = True
            self.stop_audio()
            self.speak_reply(text)
        self.update_controls()

    def finish_action(self):
        callback, self.after_reply = self.after_reply, None
        if callback:
            C.QTimer.singleShot(0, callback)

    def prefers_voice(self):
        return self.response_mode.currentData() == 'voice'

    def change_response_mode(self):
        self.preferences['response_mode'] = self.response_mode.currentData()
        atomic_private_json(self.preferences_path, self.preferences)
        if self.prefers_voice():
            self.prepare_piper()
        else:
            if self.audio_task in ('speak', 'synthesize') or self.piper_pending is not None:
                self.stop_audio()
            self.close_piper()

    def show_settings(self):
        dialog = W.QDialog(self)
        dialog.setWindowTitle('Assistant settings')
        form = W.QFormLayout(dialog)
        models = TouchComboBox()
        for index in range(self.model.count()):
            models.addItem(self.model.itemText(index), self.model.itemData(index))
        models.setCurrentIndex(self.model.currentIndex())
        models.setEnabled(not self.busy)
        form.addRow('Model', models)
        mode = TouchComboBox()
        for index in range(self.style_mode.count()):
            mode.addItem(self.style_mode.itemText(index), self.style_mode.itemData(index))
        mode.setCurrentIndex(self.style_mode.currentIndex())
        form.addRow('Conversation', mode)
        follow_up = W.QCheckBox('Listen briefly after a spoken reply')
        follow_up.setChecked(self.preferences.get('voice_follow_up', True))
        form.addRow('Voice follow-up', follow_up)
        if self.open_bluetooth:
            devices = TouchPushButton('Speakers & Bluetooth')
            devices.clicked.connect(self.open_bluetooth)
            form.addRow(devices)
        city = W.QLineEdit(self.preferences.get('weather_city', ''))
        city.setPlaceholderText('City, state or ZIP code')
        city.setMaxLength(100)
        city_row = W.QHBoxLayout()
        city_row.addWidget(city, 1)
        keyboard = TouchPushButton('Keyboard')
        keyboard.clicked.connect(lambda: self.edit_with_keyboard(city))
        city_row.addWidget(keyboard)
        unit = TouchComboBox()
        unit.addItem('Fahrenheit', 'fahrenheit')
        unit.addItem('Celsius', 'celsius')
        unit.setCurrentIndex(1 if self.preferences.get('temperature_unit') == 'celsius' else 0)
        form.addRow('Weather and local search', city_row)
        form.addRow('Temperature', unit)
        buttons = W.QDialogButtonBox(W.QDialogButtonBox.Save | W.QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec_() == W.QDialog.Accepted:
            self.model.setCurrentIndex(models.currentIndex())
            self.style_mode.setCurrentIndex(mode.currentIndex())
            self.preferences.update(weather_city=city.text().strip(), temperature_unit=unit.currentData(),
                                    model=models.currentData(), voice_follow_up=follow_up.isChecked())
            atomic_private_json(self.preferences_path, self.preferences)
            self.status.setText('Assistant settings saved.')

    def show_keyboard(self):
        self.edit_with_keyboard(self.prompt)

    def edit_with_keyboard(self, target):
        dialog = W.QDialog(self)
        dialog.setWindowTitle('BMO keyboard')
        layout = W.QVBoxLayout(dialog)
        edit = W.QLineEdit(target.text())
        edit.setEchoMode(target.echoMode())
        edit.setMaxLength(target.maxLength())
        layout.addWidget(edit)
        shift = W.QCheckBox('Uppercase')
        for letters in ('1234567890', 'qwertyuiop', 'asdfghjkl', 'zxcvbnm,.?', '@-_+!#$%&*', '()[]{}:;=/'):
            row = W.QHBoxLayout()
            for key in letters:
                tile = TouchPushButton(key)
                tile.setFixedWidth(54)
                tile.clicked.connect(lambda checked=False, char=key:
                                     edit.insert(char.upper() if shift.isChecked() else char))
                row.addWidget(tile)
            layout.addLayout(row)
        row = W.QHBoxLayout()
        row.addWidget(shift)
        for name, action in [('Space', lambda: edit.insert(' ')),
                             ('Backspace', edit.backspace), ('Done', dialog.accept)]:
            tile = TouchPushButton(name)
            tile.clicked.connect(action)
            row.addWidget(tile)
        layout.addLayout(row)
        edit.returnPressed.connect(dialog.accept)
        if dialog.exec_() == W.QDialog.Accepted:
            target.setText(edit.text())

    def mic_available(self):
        try:
            alsa = Path('/proc/asound/pcm').read_text()
        except OSError:
            return False
        return ('capture' in alsa and shutil.which('pw-record') and self.whisper_binary.is_file()
                and self.whisper_model.is_file())

    @property
    def whisper_binary(self):
        return self.voice / 'whisper/build/bin/whisper-cli'

    @property
    def whisper_model(self):
        return self.voice / 'whisper/models/ggml-tiny.en.bin'

    def record(self):
        if self.audio_task == 'speak' or self.follow_up:
            self.stop_audio()
            self.status.setText('Ready.')
        if not self.mic_available():
            self.status.setText('Microphone disconnected.')
            self.feedback.emit('Mic disconnected', 'puzzled')
            self.update_controls()
            return
        if self.busy or self.audio:
            self.update_controls()
            return
        wav = str(Path(self.temp.path()) / 'question.wav')
        Path(wav).unlink(missing_ok=True)
        self.start_audio('record', 'pw-record', ['--rate', '16000', '--channels', '1', wav])
        self.status.setText('Listening… release to send.')
        self.record_limit.start(30000)
        self.update_controls()

    def record_from_widget(self):
        if not self.busy and self.piper_pending is None and (not self.audio or self.audio_task == 'speak'):
            self.background_talk = True
            self.record()
            if self.audio_task == 'record':
                self.widget_pressed_at = time.monotonic()

    def release_widget_mic(self):
        pressed_at, self.widget_pressed_at = self.widget_pressed_at, None
        if self.audio_task != 'record':
            return
        if self.tap_recording or pressed_at is None or time.monotonic() - pressed_at >= .35:
            self.finish_recording()
        else:
            self.open_tap_window()

    def tap_to_talk(self):
        if self.tap_recording:
            self.finish_recording()
        elif not self.audio or self.audio_task == 'speak':
            self.record_from_widget()
            self.widget_pressed_at = None
            if self.audio_task == 'record':
                self.open_tap_window()

    def open_tap_window(self):
        self.tap_recording = True
        self.status.setText('Listening… speak now. Tap the mic again to send sooner.')
        self.record_limit.start(5500)
        self.update_controls()

    def finish_recording(self):
        self.record_limit.stop()
        self.tap_recording = False
        self.widget_pressed_at = None
        if self.audio_task == 'record' and self.audio:
            self.audio.terminate()

    def start_audio(self, task, binary, args, env=None):
        proc = C.QProcess(self)
        self.audio, self.audio_task = proc, task
        proc.setStandardErrorFile(C.QProcess.nullDevice())
        proc.setStandardOutputFile(C.QProcess.nullDevice())
        if env is not None:
            proc.setProcessEnvironment(env)
        proc.finished.connect(lambda code, _: self.audio_done(proc, task, code))
        proc.errorOccurred.connect(lambda error: self.audio_done(proc, task, -1)
                                   if error == C.QProcess.FailedToStart else None)
        if task == 'speak':
            proc.started.connect(self.reply_playback_started)
        proc.start(str(binary), args)
        self.stop.show()

    def audio_done(self, proc, task, code):
        proc.deleteLater()
        if proc is not self.audio:
            return
        self.audio, self.audio_task = None, ''
        if task == 'speak':
            self.reply_started = None
            self.reply_levels = ()
        self.stop.hide()
        root = Path(self.temp.path())
        if task == 'synthesize' and code == 0:
            self.play_reply(root / 'reply.wav')
        elif task == 'speak':
            self.status.setText('Finished speaking.' if code == 0 else
                                'Speaker playback failed. Check Bluetooth audio output or try Replay reply.')
            self.follow_up = (code == 0 and self.follow_up_reply and self.after_reply is None
                              and self.preferences.get('voice_follow_up', True)
                              and self.mic_available())
            self.follow_up_reply = False
            if self.follow_up:
                self.follow_up_limit.start(16000)
            self.finish_action()
        elif task == 'record':
            self.tap_recording = False
            self.widget_pressed_at = None
            self.transcribe_recording(root)
        elif task == 'transcribe':
            self.transcribe_limit.stop()
            transcript = root / 'transcript.txt'
            text = transcript.read_text(encoding='utf-8').strip() if code == 0 and transcript.is_file() else ''
            self.clear_recording(root)
            if code != 0:
                self.status.setText('Transcription failed. Try again or type a message.')
            elif not text or not any(char.isalnum() for char in text) or (
                    text.startswith(('[', '(')) and text.endswith((']', ')'))):
                self.status.setText('I couldn’t make out any words. Hold to talk and speak closer to the mic.')
                self.feedback.emit('Could you say that again?', 'puzzled')
            else:
                self.prompt.setText(text)
                self.send(from_voice=True)
        elif code:
            self.status.setText('Audio could not finish. You can still use text.')
            self.finish_action()
        if not self.audio and not self.busy and self.piper_pending is None:
            self.background_talk = False
        self.update_controls()

    def transcribe_recording(self, root):
        wav = root / 'question.wav'
        try:
            with wave.open(str(wav), 'rb') as recording:
                duration = recording.getnframes() / recording.getframerate()
        except (OSError, EOFError, wave.Error):
            self.clear_recording(root)
            self.status.setText('Couldn’t record from the mic. Check its USB connection or mute button.')
            return
        if duration < .35:
            self.clear_recording(root)
            self.status.setText('Hold the button until you finish speaking, then release.')
            return
        self.status.setText('Recognizing speech on the Pi…')
        args = ['-m', str(self.whisper_model), '-f', str(wav), '-otxt',
                '-of', str(root / 'transcript'), '-t', '3', '-nt', '-nf', '-bs', '1', '-bo', '1']
        if duration < 10:
            args += ['-ac', '768']
        self.start_audio('transcribe', self.whisper_binary, args)
        self.transcribe_limit.start(35000)

    @staticmethod
    def clear_recording(root):
        for filename in ('question.wav', 'transcript.txt'):
            (root / filename).unlink(missing_ok=True)

    def transcription_timed_out(self):
        self.stop_audio()
        self.status.setText('Transcription took too long. Try a shorter phrase.')
        self.update_controls()

    def stop_audio(self):
        self.after_reply = None
        self.follow_up_reply = False
        self.follow_up_limit.stop()
        if self.follow_up:
            self.follow_up = False
            self.wake_armed = False
            if self.wake_process is not None:
                proc, self.wake_process = self.wake_process, None
                self.dispose_process(proc, graceful=True)
        self.record_limit.stop()
        self.tap_recording = False
        self.widget_pressed_at = None
        self.transcribe_limit.stop()
        if self.piper_pending is not None:
            self.close_piper()
        if self.audio:
            proc = self.audio
            self.audio, self.audio_task = None, ''
            self.dispose_process(proc)
        self.stop.hide()
        for name in ('question.wav', 'transcript.txt', 'reply.txt', 'reply.wav'):
            (Path(self.temp.path()) / name).unlink(missing_ok=True)
        self.reply_started = None
        self.reply_levels = ()

    def shutdown_audio(self):
        if self.wake_process is not None:
            proc, self.wake_process = self.wake_process, None
            self.dispose_process(proc, graceful=True)
        self.stop_audio()
        self.close_piper()

    @staticmethod
    def dispose_process(proc, graceful=False):
        proc.disconnect()
        if graceful and proc.state() != C.QProcess.NotRunning:
            proc.terminate()
            proc.waitForFinished(300)
        if proc.state() != C.QProcess.NotRunning:
            proc.kill()
            proc.waitForFinished(200)
        proc.deleteLater()

    def prepare_piper(self):
        if self.piper is not None:
            return True
        folder = self.voice / 'piper'
        python = folder / '.venv/bin/python'
        model = folder / 'bmo.onnx'
        if not python.is_file() or not model.is_file() or not model.with_suffix('.onnx.json').is_file():
            return False
        proc = C.QProcess(self)
        proc.setStandardErrorFile(C.QProcess.nullDevice())
        proc.readyReadStandardOutput.connect(lambda: self.piper_output(proc))
        proc.finished.connect(lambda *_: self.piper_exited(proc))
        proc.errorOccurred.connect(lambda code: self.piper_exited(proc)
                                   if code == C.QProcess.FailedToStart else None)
        self.piper = proc
        proc.start(str(python), [str(Path(__file__).with_name('piper_worker.py')), str(model),
                                 str(Path(self.temp.path()) / 'reply.wav')])
        return True

    def piper_output(self, proc):
        while proc.canReadLine():
            result = bytes(proc.readLine()).strip()
            if proc is not self.piper or self.piper_pending is None:
                continue
            if result == b'ok':
                self.piper_limit.stop()
                self.piper_pending = None
                self.play_reply(Path(self.temp.path()) / 'reply.wav')
                self.update_controls()
            elif result == b'error':
                self.piper_failed()

    def piper_exited(self, proc):
        if proc is self.piper:
            self.piper = None
            self.piper_failed()
        proc.deleteLater()

    def close_piper(self):
        self.piper_limit.stop()
        self.piper_pending = None
        if self.piper is not None:
            proc, self.piper = self.piper, None
            self.dispose_process(proc)

    def piper_failed(self):
        text = self.piper_pending
        self.close_piper()
        if text and self.prefers_voice() and (self.isVisible() or self.background_talk):
            self.status.setText('BMO voice unavailable. Playing the fallback voice.')
            self.speak_fallback(text)

    def speak_reply(self, text):
        text = spoken_reply(text)
        if not text.strip():
            return
        if self.prepare_piper():
            self.piper_pending = text
            self.status.setText('Preparing spoken reply…')
            self.stop.show()
            self.piper_limit.start(25_000)
            self.piper.write((json.dumps({'text': text}) + '\n').encode())
            self.update_controls()
            return
        self.speak_fallback(text)

    def play_reply(self, wav):
        self.reply_levels = speech_levels(wav)
        self.reply_started = None
        self.start_audio('speak', 'pw-play', ['--properties', json.dumps({'node.name': VOICE_NODE}), str(wav)])
        self.update_controls()

    def reply_playback_started(self):
        self.reply_started = time.monotonic()
        self.status.setText('Speaking…')

    def mouth_level(self, now):
        if self.reply_started is None:
            return 0.0
        index = int((now - self.reply_started) / FRAME_SECONDS)
        return self.reply_levels[index] if 0 <= index < len(self.reply_levels) else 0.0

    def speak_fallback(self, text):
        system = shutil.which('espeak-ng')
        binary = system or self.voice / 'usr/bin/espeak-ng'
        if not system and not binary.is_file():
            self.status.setText('Local voice is unavailable. Your reply is shown above.')
            self.finish_action()
            return
        env = C.QProcessEnvironment.systemEnvironment()
        if not system:
            env.insert('LD_LIBRARY_PATH', str(self.voice / 'usr/lib/aarch64-linux-gnu'))
            env.insert('ESPEAK_DATA_PATH', str(self.voice / 'usr/lib/aarch64-linux-gnu'))
        root = Path(self.temp.path())
        path = root / 'reply.txt'
        path.write_text(text[:4000], encoding='utf-8')
        self.start_audio('synthesize', binary,
                         ['-v', 'en-us', '-s', '155', '-p', '62', '-f', str(path),
                          '-w', str(root / 'reply.wav')], env)
