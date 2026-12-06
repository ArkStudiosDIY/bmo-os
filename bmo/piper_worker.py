"""Keep the BMO voice loaded and synthesize requests from a private stdin pipe."""
import json
from pathlib import Path
import sys
import wave

from piper import PiperVoice


def main():
    voice = PiperVoice.load(sys.argv[1])
    output = Path(sys.argv[2])
    for line in sys.stdin:
        try:
            text = json.loads(line)['text']
            with wave.open(str(output), 'wb') as wav:
                voice.synthesize_wav(text, wav)
            print('ok', flush=True)
        except Exception:
            output.unlink(missing_ok=True)
            print('error', flush=True)


if __name__ == '__main__':
    main()
