"""Game handoff screen, drawn while the emulator creates its window."""

import time

from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W

from .icons import icon
from .touch import TouchPushButton


class LaunchScreen(W.QWidget):
    def __init__(self, cancel):
        super().__init__()
        self.title = ''
        self.cover = G.QPixmap()
        self.since = 0.0
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.addStretch()
        self.cancel = TouchPushButton('Cancel launch')
        self.cancel.clicked.connect(cancel)
        self.cancel.setStyleSheet('text-align:center;background:#233a38;border:1px solid #668d79;')
        layout.addWidget(self.cancel, 0, C.Qt.AlignRight)
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.update)

    def begin(self, title, cover):
        self.title, self.cover = title, cover
        self.since = time.monotonic()
        self.cancel.setEnabled(True)
        self.timer.start(45)
        self.update()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.setRenderHints(G.QPainter.Antialiasing | G.QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        color = G.QRadialGradient(C.QPointF(w * .29, h * .45), w * .75)
        color.setColorAt(0, G.QColor('#304b46'))
        color.setColorAt(.55, G.QColor('#192932'))
        color.setColorAt(1, G.QColor('#111522'))
        p.fillRect(self.rect(), color)
        elapsed = time.monotonic() - self.since
        cover = C.QRectF(w * .11, h * .16, w * .27, h * .66)
        p.setPen(G.QPen(G.QColor('#698d7a'), 1))
        p.setBrush(G.QColor('#17242b'))
        p.drawRoundedRect(cover, 23, 23)
        if self.cover.isNull():
            size = min(int(cover.width() * .55), 144)
            icon('games', '#c3dfab', size).paint(
                p, int(cover.center().x() - size / 2), int(cover.center().y() - size / 2), size, size)
        else:
            image = self.cover.scaled(int(cover.width()) - 18, int(cover.height()) - 18, C.Qt.KeepAspectRatio,
                                      C.Qt.SmoothTransformation)
            p.drawPixmap(int(cover.center().x() - image.width() / 2),
                         int(cover.center().y() - image.height() / 2), image)
        x = w * .44
        p.setFont(G.QFont('DejaVu Sans', 27, G.QFont.Bold))
        p.setPen(G.QColor('#f5f0e5'))
        p.drawText(C.QRectF(x, h * .31, w * .48, h * .28),
                   C.Qt.AlignLeft | C.Qt.AlignVCenter | C.Qt.TextWordWrap, self.title)
        p.setFont(G.QFont('DejaVu Sans', 13))
        y = h * .64
        p.setPen(G.QColor('#b7cbbc'))
        status = 'Still waiting for the game window…' if elapsed > 8 else 'Starting game…'
        p.drawText(C.QRectF(x + 45, y, w * .45, 30), C.Qt.AlignVCenter, status)
        p.setPen(G.QPen(G.QColor('#58756a'), 3))
        ring = C.QRectF(x + 3, y + 3, 24, 24)
        p.drawEllipse(ring)
        p.setPen(G.QPen(G.QColor('#d4e7b6'), 3, C.Qt.SolidLine, C.Qt.RoundCap))
        p.drawArc(ring, round(-elapsed * 320 * 16) % 5760, 105 * 16)
