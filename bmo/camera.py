"""Local CSI camera view. Frames are displayed in memory while the page is open."""

from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W

from .touch import TouchPushButton


START, END = b'\xff\xd8', b'\xff\xd9'
MAX_FRAME = 2 * 1024 * 1024


def latest_frame(data):
    """Return the newest complete JPEG and preserve the unfinished frame."""
    frame = None
    while True:
        start = data.find(START)
        if start < 0:
            return frame, data[-1:] if data.endswith(b'\xff') else b''
        end = data.find(END, start + 2)
        if end < 0:
            remaining = data[start:]
            return frame, remaining if len(remaining) <= MAX_FRAME else b''
        if end + 2 - start <= MAX_FRAME:
            frame = data[start:end + 2]
        data = data[end + 2:]


class CameraView(W.QWidget):
    def __init__(self):
        super().__init__()
        self.frame = G.QImage()
        self.message = ''
        self.setMinimumHeight(220)

    def paintEvent(self, _):
        painter = G.QPainter(self)
        painter.setRenderHints(G.QPainter.Antialiasing | G.QPainter.SmoothPixmapTransform)
        rect = C.QRectF(self.rect())
        outline = G.QPainterPath()
        outline.addRoundedRect(rect, 22, 22)
        painter.setClipPath(outline)
        painter.fillRect(rect, G.QColor('#0a1019'))
        if not self.frame.isNull():
            size = self.frame.size().scaled(self.size(), C.Qt.KeepAspectRatio)
            area = C.QRect(C.QPoint(), size)
            area.moveCenter(self.rect().center())
            painter.drawImage(area, self.frame)
        else:
            painter.setPen(G.QColor('#e4e8d8'))
            painter.setFont(G.QFont('DejaVu Sans', 19, G.QFont.DemiBold))
            painter.drawText(rect.adjusted(35, 20, -35, -20),
                             C.Qt.AlignCenter | C.Qt.TextWordWrap, self.message)


class CameraPage(W.QWidget):
    def __init__(self, back, *, preview=False):
        super().__init__()
        self.preview = preview
        self.active = False
        self.restart_pending = False
        self.buffer = b''
        self.errors = b''
        self.process = C.QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read_frames)
        self.process.readyReadStandardError.connect(self.read_errors)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        self.watchdog = C.QTimer(self)
        self.watchdog.setSingleShot(True)
        self.watchdog.timeout.connect(self.frame_timeout)
        self.stop_timer = C.QTimer(self)
        self.stop_timer.setSingleShot(True)
        self.stop_timer.timeout.connect(self.process.kill)

        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(30, 18, 30, 23)
        layout.setSpacing(14)
        header = W.QHBoxLayout()
        close = TouchPushButton('‹')
        close.setAccessibleName('Back to Home')
        close.clicked.connect(back)
        header.addWidget(close)
        title = W.QLabel('Camera')
        title.setObjectName('title')
        header.addWidget(title, 1)
        self.status = W.QLabel()
        self.status.setStyleSheet('color:#acc9b7;')
        header.addWidget(self.status)
        self.retry = TouchPushButton('Retry')
        self.retry.clicked.connect(self.restart)
        header.addWidget(self.retry)
        layout.addLayout(header)
        self.view = CameraView()
        layout.addWidget(self.view, 1)
        W.QApplication.instance().aboutToQuit.connect(self.shutdown)

    def showEvent(self, event):
        super().showEvent(event)
        self.active = True
        self.restart()

    def hideEvent(self, event):
        self.active = False
        self.restart_pending = False
        self.stop()
        self.view.frame = G.QImage()
        super().hideEvent(event)

    def message(self, status, message):
        self.status.setText(status)
        self.view.message = message
        self.view.update()

    def restart(self):
        if self.process.state() != C.QProcess.NotRunning:
            self.restart_pending = self.active
            self.stop()
        elif self.active:
            self.start()

    def start(self):
        self.buffer = self.errors = b''
        self.view.frame = G.QImage()
        self.message('Connecting…', 'Starting the camera…')
        if self.preview:
            self.message('Local preview', 'The camera feed runs on the Raspberry Pi.')
            return
        self.watchdog.start(9000)
        self.process.start('rpicam-vid', [
            '--nopreview', '--timeout', '0', '--width', '960', '--height', '540',
            '--framerate', '15', '--codec', 'mjpeg', '--quality', '80', '--flush', '--output', '-',
        ])

    def stop(self):
        self.watchdog.stop()
        if self.process.state() != C.QProcess.NotRunning:
            self.process.terminate()
            self.stop_timer.start(1000)

    def shutdown(self):
        self.active = self.restart_pending = False
        self.stop()
        if self.process.state() != C.QProcess.NotRunning and not self.process.waitForFinished(1050):
            self.process.kill()
            self.process.waitForFinished(200)

    def read_frames(self):
        data = bytes(self.process.readAllStandardOutput())
        if not self.active or self.stop_timer.isActive():
            return
        frame, self.buffer = latest_frame(self.buffer + data)
        if frame:
            image = G.QImage.fromData(frame, 'JPEG')
            if not image.isNull():
                self.view.frame = image
                self.watchdog.start(5000)
                self.message('● Live', '')

    def read_errors(self):
        self.errors = (self.errors + bytes(self.process.readAllStandardError()))[-5000:]

    def frame_timeout(self):
        self.stop()
        self.view.frame = G.QImage()
        self.message('Camera unavailable', 'No picture arrived. Check the camera connection, then select Retry.')

    def finished(self, *_):
        stopping = self.stop_timer.isActive()
        self.stop_timer.stop()
        self.watchdog.stop()
        if self.restart_pending and self.active:
            self.restart_pending = False
            self.start()
        elif self.active and not stopping:
            self.view.frame = G.QImage()
            self.read_errors()
            details = self.errors.lower()
            if b'no cameras available' in details:
                self.message('Camera not detected', 'Shut down the Pi before checking the camera ribbon. Then restart BMO and open Camera.')
            elif b'busy' in details or b'already in use' in details:
                self.message('Camera is busy', 'Close the other camera app, then select Retry.')
            else:
                self.message('Camera stopped', 'Select Retry to start the preview again.')

    def process_error(self, error):
        if error == C.QProcess.FailedToStart and self.active:
            self.watchdog.stop()
            self.message('Camera tools unavailable', 'Install rpicam-apps on the Pi to use Camera mode.')
