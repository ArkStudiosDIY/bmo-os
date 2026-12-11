"""Local wake phrase and speech endpoint detection. No cloud audio."""
import json
from pathlib import Path
import re
import subprocess
import signal
import sys
import time
from vosk import KaldiRecognizer, Model, SetLogLevel


GREETING_DELAY = 3.0


def emit(**fields):
    print(json.dumps(fields), flush=True)


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    SetLogLevel(-1)
    model = Model(sys.argv[1])
    def wake():
        return KaldiRecognizer(model, 16000, json.dumps(['hey bmo', 'hey be mo', 'hey be more', 'hey bemo', '[unk]']))
    follow_up = '--follow-up' in sys.argv[2:]
    recognizer = KaldiRecognizer(model, 16000) if follow_up else wake()
    armed = follow_up
    deadline = time.monotonic() + 12 if follow_up else 0
    greeting_at = time.monotonic() + 6 if follow_up else 0
    heard_words = False
    audio = subprocess.Popen(['pw-record', '--raw', '--rate', '16000', '--channels', '1',
                              '--format', 's16', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    emit(state='listening' if follow_up else 'ready')
    try:
        while True:
            data = audio.stdout.read(3200)
            if not data:
                raise RuntimeError('Microphone capture ended.')
            done = recognizer.AcceptWaveform(data)
            result = json.loads(recognizer.Result() if done else recognizer.PartialResult())
            text = result.get('text', '') if done else result.get('partial', '')
            now = time.monotonic()
            if not armed:
                if re.search(r'\bhey (?:bmo|be mo|be more|bemo)\b', text):
                    armed = True
                    deadline = now + 15
                    greeting_at = now + GREETING_DELAY
                    heard_words = False
                    recognizer = KaldiRecognizer(model, 16000)
                    emit(state='listening')
            else:
                heard_words = heard_words or bool(text.strip())
                if follow_up:
                    if done and text.strip():
                        emit(state='command', text=text.strip())
                        return
                    if now >= deadline or (not heard_words and now >= greeting_at):
                        emit(state='expired')
                        return
                    continue
                if (done and text.strip()) or (not heard_words and now >= greeting_at):
                    emit(state='command', text=text.strip() or 'Hey BMO')
                    recognizer = wake()
                    armed = False
                elif now >= deadline:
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
