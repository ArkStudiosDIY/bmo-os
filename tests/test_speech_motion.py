import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

from bmo.speech_motion import speech_levels


class SpeechMotionTests(unittest.TestCase):
    def test_mouth_opens_with_speech_and_closes_in_pauses(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'reply.wav'
            with wave.open(str(path), 'wb') as wav:
                wav.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
                for amplitude in (0, 1500, 4000, 4000, 12):
                    wav.writeframes(struct.pack('<hh', amplitude, -amplitude) * 320)
            silent, quiet, loud, _, tail = speech_levels(path)
            self.assertEqual((silent, tail), (0, 0))
            self.assertGreater(quiet, 0)
            self.assertGreater(loud, quiet)

    def test_missing_audio_keeps_mouth_closed(self):
        with TemporaryDirectory() as folder:
            self.assertEqual(speech_levels(Path(folder) / 'absent.wav'), ())
