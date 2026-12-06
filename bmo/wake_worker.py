"""Local wake phrase and speech endpoint detection. No cloud audio."""
import json
from pathlib import Path
import re
import subprocess
import signal
import sys
import time
from vosk import KaldiRecognizer, Model, SetLogLevel


def emit(**fields):
    print(json.dumps(fields), flush=True)


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    SetLogLevel(-1)
    model = Model(sys.argv[1])
    def wake():
        return KaldiRecognizer(model, 16000, json.dumps(['hey bmo', 'hey be mo', 'hey be more', 'hey bemo', '[unk]']))
    recognizer = wake()
    armed = False
    deadline = 0
    audio = subprocess.Popen(['pw-record', '--raw', '--rate', '16000', '--channels', '1',
                              '--format', 's16', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    emit(state='ready')
    try:
        while True:
            data = audio.stdout.read(3200)
            if not data:
                raise RuntimeError('Microphone capture ended.')
            done = recognizer.AcceptWaveform(data)
            result = json.loads(recognizer.Result() if done else recognizer.PartialResult())
            text = result.get('text', '') if done else result.get('partial', '')
            if not armed:
                if re.search(r'\bhey (?:bmo|be mo|be more|bemo)\b', text):
                    armed = True
                    deadline = time.monotonic() + 15
                    recognizer = KaldiRecognizer(model, 16000)
                    emit(state='listening')
            elif done and text.strip():
                emit(state='command', text=text.strip())
                recognizer = wake()
                armed = False
            elif time.monotonic() > deadline:
                recognizer = wake()
                armed = False
                emit(state='ready')
    finally:
        audio.terminate()
        audio.wait(timeout=3)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        emit(state='error')
        sys.exit(1)
