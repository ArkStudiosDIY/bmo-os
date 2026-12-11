"""Control a running RetroArch process and verify snapshots on disk."""

import re
import time

from PyQt5 import QtCore as C


def snapshots(root, stem):
    matches = {}
    pattern = re.compile(re.escape(stem) + r'\.state(\d*)$')
    for path in (*root.glob('*.state*'), *root.glob('*/*.state*')):
        found = pattern.fullmatch(path.name)
        if not found:
            continue
        try:
            info = path.stat()
        except OSError:
            continue
        if info.st_size:
            matches[path] = (info.st_mtime_ns, info.st_size, int(found[1] or 0))
    return matches


class GameSession(C.QObject):
    def __init__(self, process, log, state_root, rom):
        super().__init__(process)
        self.process, self.log, self.state_root, self.rom = process, log, state_root, rom
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.pending = None

    def command(self, text):
        if self.process.state() == C.QProcess.Running:
            self.process.write((text + '\n').encode('ascii'))

    def offset(self):
        try:
            return self.log.stat().st_size
        except OSError:
            return 0

    def wait(self, probe, complete, timeout=5):
        if self.pending is not None:
            complete(None)
            return
        self.pending = (probe, complete, time.monotonic() + timeout)
        self.timer.start(150)

    def poll(self):
        probe, complete, deadline = self.pending
        result = probe() if self.process.state() == C.QProcess.Running else None
        if result is not None or time.monotonic() >= deadline or self.process.state() != C.QProcess.Running:
            self.pending = None
            self.timer.stop()
            complete(result)

    def status(self, complete):
        offset = self.offset()

        def probe():
            try:
                with self.log.open('rb') as output:
                    output.seek(offset)
                    matches = re.findall(rb'GET_STATUS (PLAYING|PAUSED) ', output.read(131072))
            except OSError:
                matches = ()
            if matches:
                return matches[-1].decode()
            self.command('GET_STATUS')
            return None

        self.wait(probe, complete)

    def set_paused(self, wanted, complete):
        desired = 'PAUSED' if wanted else 'PLAYING'

        def checked(previous):
            if previous is None or previous == desired:
                complete(previous == desired)
                return
            self.command('PAUSE_TOGGLE')
            self.status(lambda state: complete(state == desired))

        self.status(checked)

    def save(self, complete):
        if self.pending is not None:
            complete(None)
            return
        before = snapshots(self.state_root, self.rom.stem)
        observed = {}
        self.command('SAVE_STATE')

        def probe():
            for path, info in snapshots(self.state_root, self.rom.stem).items():
                if before.get(path) == info:
                    continue
                if observed.get(path) == info:
                    return path
                observed[path] = info
            return None

        self.wait(probe, complete, timeout=6)

    def resume_snapshot(self, slot, complete):
        self.status(lambda state: self.load_slot(slot, complete) if state else complete(False))

    def load_slot(self, slot, complete):
        offset = self.offset()
        self.command(f'LOAD_STATE_SLOT {slot}')

        def probe():
            try:
                with self.log.open('rb') as output:
                    output.seek(offset)
                    text = output.read(131072)
            except OSError:
                return None
            if re.search(rb'LOAD_STATE_SLOT ' + str(slot).encode() + rb'(?!\d)', text):
                return True
            return None

        self.wait(probe, complete)
