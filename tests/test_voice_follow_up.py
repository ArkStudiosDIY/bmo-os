import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PyQt5 import QtCore as C, QtWidgets as W

from bmo.app import Launcher


class VoiceFollowUpTests(unittest.TestCase):
    def test_voice_reply_listens_again_and_triangle_interrupts(self):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        app = W.QApplication.instance() or W.QApplication([])
        with TemporaryDirectory() as home:
            launcher = Launcher(home, preview=True)
            voice = launcher.companion
            launcher.goto(launcher.stack.indexOf(voice))
            with patch.object(voice, 'mic_available', return_value=True), patch.object(voice, 'sync_wake'):
                with patch.object(voice, 'speak_reply') as speak:
                    voice.prompt.setText('What time is it?')
                    voice.send_button.click()
                    speak.assert_called_once()
                    self.assertFalse(voice.follow_up_reply)
                    voice.prompt.setText('What time is it?')
                    voice.send(from_voice=True)
                    self.assertTrue(voice.follow_up_reply)

                proc = C.QProcess(voice)
                voice.audio, voice.audio_task = proc, 'speak'
                voice.audio_done(proc, 'speak', 0)
                self.assertTrue(voice.follow_up_limit.isActive())
                voice.wake_armed = True
                voice.update_controls()
                self.assertTrue(launcher.full_face.listening)
                voice.expire_follow_up()
                self.assertFalse(launcher.full_face.listening)

                def attach_audio(task, *_):
                    proc = C.QProcess(voice)
                    proc.started.connect(lambda: None)
                    voice.audio, voice.audio_task = proc, task

                attach_audio('speak')
                voice.update_controls()
                with patch.object(voice, 'start_audio', side_effect=attach_audio):
                    launcher.pad_key(C.Qt.Key_F8)
                self.assertEqual(voice.audio_task, 'record')
                self.assertTrue(voice.tap_recording)
                voice.shutdown_audio()
            app.processEvents()
