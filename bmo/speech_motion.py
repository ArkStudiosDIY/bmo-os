"""Generate a small mouth-motion envelope from the audio scheduled for playback."""

from array import array
from math import sqrt
import sys
import wave


FRAME_SECONDS = 0.04


def speech_levels(path):
    """Return one opening value per 40 ms of mono or stereo PCM speech."""
    levels = []
    try:
        with wave.open(str(path), 'rb') as audio:
            if audio.getsampwidth() != 2:
                return ()
            frames = max(1, round(audio.getframerate() * FRAME_SECONDS))
            while chunk := audio.readframes(frames):
                samples = array('h', chunk)
                if sys.byteorder == 'big':
                    samples.byteswap()
                levels.append(sqrt(sum(sample * sample for sample in samples) / len(samples)))
    except (OSError, EOFError, ValueError, wave.Error):
        return ()
    if not levels:
        return ()
    reference = max(1800, sorted(levels)[int(0.92 * (len(levels) - 1))])
    return tuple(min(1.0, max(0.0, (level - 120) / reference)) for level in levels)
