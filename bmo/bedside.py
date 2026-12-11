"""Dim clock, persistent daily alarm, and an elapsed-time countdown."""
from datetime import datetime
import json
import time
import math
from PyQt5 import QtCore as C, QtWidgets as W
from .touch import TouchPushButton
from .companion_client import atomic_private_json
from .navigation import scroll_panel


class BedsidePage(W.QWidget):
    def __init__(self, home, back, speak, face):
        super().__init__()
        self.speak = speak
        self.file = home / '.config/bmo/bedside.json'
        try:
            preferences = json.loads(self.file.read_text())
        except (OSError, ValueError):
            preferences = {}
        self.deadline = 0
        self.last_alarm = ''
        self.ringing = False
        self.next_ring = 0
        self.setObjectName('bedsidePage')
        self.setStyleSheet('#bedsidePage{background:#0c1519;} QLabel,QCheckBox{background:transparent;color:#829f9e;} QPushButton{font-size:16px;}')
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(28, 20, 28, 22)
        top = W.QHBoxLayout()
        close = TouchPushButton('‹')
        close.clicked.connect(back)
        top.addWidget(close)
        title = W.QLabel('Bedside')
        title.setStyleSheet('color:#f2eee1;font-size:30px;font-weight:bold;')
        top.addWidget(title, 1)
        layout.addLayout(top)
        body = W.QVBoxLayout()
        face.sleepy = True
        face.setFixedSize(220, 130)
        body.addWidget(face, 0, C.Qt.AlignHCenter)
        self.clock = W.QLabel()
        self.clock.setAlignment(C.Qt.AlignCenter)
        self.clock.setStyleSheet('background:transparent;font-size:100px;font-weight:600;color:#a7c2b8;')
        body.addWidget(self.clock, 1)
        self.date = W.QLabel()
        self.date.setAlignment(C.Qt.AlignCenter)
        body.addWidget(self.date)
        alarm = W.QHBoxLayout()
        self.enabled = W.QCheckBox('Daily alarm')
        self.enabled.setChecked(bool(preferences.get('enabled')))
        self.alarm = W.QTimeEdit()
        self.alarm.setDisplayFormat('h:mm AP')
        self.alarm.setTime(C.QTime.fromString(preferences.get('alarm', '07:00'), 'HH:mm'))
        self.alarm.timeChanged.connect(self.save)
        self.enabled.toggled.connect(self.save)
        alarm.addWidget(self.enabled)
        alarm.addWidget(self.alarm)
        alarm.addStretch()
        self.minutes = W.QSpinBox()
        self.minutes.setRange(1, 180)
        self.minutes.setValue(5)
        self.minutes.setSuffix(' min')
        alarm.addWidget(self.minutes)
        start = TouchPushButton('Start timer')
        start.clicked.connect(self.start_timer)
        alarm.addWidget(start)
        cancel = TouchPushButton('Cancel timer')
        cancel.clicked.connect(self.cancel_timer)
        alarm.addWidget(cancel)
        body.addLayout(alarm)
        self.timer_text = W.QLabel('Alarms and timers need BMO powered on.')
        self.timer_text.setAlignment(C.Qt.AlignCenter)
        body.addWidget(self.timer_text)
        self.dismiss = TouchPushButton('Dismiss alarm')
        self.dismiss.clicked.connect(self.dismiss_alarm)
        self.dismiss.hide()
        body.addWidget(self.dismiss)
        layout.addWidget(scroll_panel(body), 1)
        self.ticker = C.QTimer(self)
        self.ticker.timeout.connect(self.tick)
        self.ticker.start(1000)
        self.tick()

    def save(self):
        atomic_private_json(self.file, {'enabled': self.enabled.isChecked(),
                                       'alarm': self.alarm.time().toString('HH:mm')})

    def start_timer(self):
        self.deadline = time.monotonic() + self.minutes.value() * 60
        self.tick()

    def cancel_timer(self):
        self.deadline = 0
        self.timer_text.setText('Timer cancelled.')

    def dismiss_alarm(self):
        self.ringing = False
        self.dismiss.hide()
        self.timer_text.setText('Alarm dismissed.')

    def tick(self):
        now = datetime.now()
        self.clock.setText(now.strftime('%I:%M').lstrip('0'))
        self.date.setText(now.strftime('%A, %B %d · %p'))
        minute = now.strftime('%Y-%m-%d %H:%M')
        if (self.enabled.isChecked() and now.strftime('%H:%M') == self.alarm.time().toString('HH:mm')
                and self.last_alarm != minute):
            self.last_alarm = minute
            self.ringing = True
            self.next_ring = 0
            self.dismiss.show()
        if self.ringing and time.monotonic() >= self.next_ring:
            self.next_ring = time.monotonic() + 20
            W.QApplication.beep()
            self.speak('Your BMO alarm is ringing. Tap Dismiss alarm in Bedside when you are ready.')
        if self.deadline:
            remaining = max(0, math.ceil(self.deadline - time.monotonic()))
            self.timer_text.setText(f'Timer    {remaining // 60:02}:{remaining % 60:02}')
            if not remaining:
                self.deadline = 0
                W.QApplication.beep()
                self.speak('Your timer is finished!')
