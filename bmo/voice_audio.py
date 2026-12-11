"""Mute other PipeWire playback streams for the duration of a voice turn."""

import json
import shutil
import subprocess
import threading


VOICE_NODE = 'bmo-voice-reply'


class VoiceAudio:
    def __init__(self):
        self.changed = threading.Event()
        self.active = False
        self.closed = False
        self.worker = None
        self.muted = {}

    @staticmethod
    def tool(*args):
        try:
            return subprocess.check_output(args, text=True, timeout=1,
                                           stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.SubprocessError):
            return None

    def set_active(self, active):
        if self.closed or active == self.active:
            return
        self.active = active
        if self.worker is None and shutil.which('pw-dump') and shutil.which('wpctl'):
            self.worker = threading.Thread(target=self.run, daemon=True)
            self.worker.start()
        self.changed.set()

    def streams(self):
        raw = self.tool('pw-dump')
        if raw is None:
            return None
        try:
            nodes = json.loads(raw)
        except ValueError:
            return None
        streams = {}
        for node in nodes:
            props = (node.get('info') or {}).get('props') or {}
            serial = props.get('object.serial')
            if (serial is not None and props.get('media.class') == 'Stream/Output/Audio'
                    and props.get('node.name') != VOICE_NODE):
                streams[str(serial)] = str(node['id'])
        return streams

    def reconcile(self):
        streams = self.streams()
        if streams is None:
            return
        if self.active and not self.closed:
            for serial, node in streams.items():
                if not self.active or self.closed:
                    break
                volume = self.tool('wpctl', 'get-volume', node)
                if volume is not None and '[MUTED]' not in volume.upper():
                    if self.tool('wpctl', 'set-mute', node, '1') is not None:
                        self.muted[serial] = node
        else:
            for serial, node in list(self.muted.items()):
                if self.active and not self.closed:
                    break
                if streams.get(serial) != node or self.tool('wpctl', 'set-mute', node, '0') is not None:
                    self.muted.pop(serial, None)

    def run(self):
        while True:
            self.changed.wait(.3 if self.active or self.muted else None)
            self.changed.clear()
            self.reconcile()
            if self.closed:
                return

    def close(self):
        self.closed = True
        self.changed.set()
        if self.worker:
            self.worker.join(2.5)
