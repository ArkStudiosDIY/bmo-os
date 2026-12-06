"""Display-only rest mode: keeps USB touch, audio and background services alive."""
from PyQt5 import QtCore as C, QtWidgets as W
from .touch import TouchPushButton


class SleepPage(W.QWidget):
    woke = C.pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setStyleSheet('background:#000;')
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.wake_button = TouchPushButton('Tap anywhere to wake BMO')
        self.wake_button.setAccessibleName('Wake BMO')
        self.wake_button.setCursor(C.Qt.BlankCursor)
        self.wake_button.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Expanding)
        self.wake_button.setStyleSheet('QPushButton{background:#000;color:#35413b;'
                                      'border:0;border-radius:0;font-size:18px;}'
                                      'QPushButton:pressed,QPushButton:focus{background:#000;border:0;}')
        self.wake_button.clicked.connect(lambda: self.woke.emit())
        layout.addWidget(self.wake_button)

    def keyPressEvent(self, event):
        event.accept()

    def keyReleaseEvent(self, event):
        self.woke.emit()
        event.accept()
