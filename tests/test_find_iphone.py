import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

path=Path(__file__).resolve().parents[1]/'bmo/find_iphone_worker.py'
spec=importlib.util.spec_from_file_location('phone_worker',path)
worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)

class PhoneTests(unittest.TestCase):
    def test_connected_and_ring_results_hide_sign_in_fields(self):
        import os
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        import sys
        sys.path.insert(0,str(path.parent))
        from PyQt5 import QtWidgets as W
        from find_iphone import PhonePanel
        app=W.QApplication.instance() or W.QApplication([])
        panel=PhonePanel(lambda value: {})
        panel.show()
        panel.last_action='status'
        panel.finish({'ok':True,'selected':'one','message':'Saved: Phone',
                      'devices':[{'id':'one','name':'Phone','model':'iPhone'}]})
        self.assertTrue(panel.auth.isHidden())
        self.assertTrue(panel.verification.isHidden())
        self.assertFalse(panel.connected.isHidden())
        panel.last_action='ring'
        panel.finish({'ok':True,'message':'Apple accepted the sound request.'})
        self.assertTrue(panel.auth.isHidden())
        self.assertEqual(panel.title.text(),'Sound requested')
        panel.finish({'ok':False,'verify':True,'message':'Code needed'})
        self.assertFalse(panel.verification.isHidden())
        self.assertTrue(panel.auth.isHidden())
        panel.finish({'ok':False,'setup':True,'message':'Reconnect'})
        self.assertFalse(panel.auth.isHidden())
        panel.close()

    def test_rings_only_saved_specific_phone(self):
        first=SimpleNamespace(device_type='iPhone',name='My phone',play_sound=Mock())
        second=SimpleNamespace(device_type='iPhone',name='Other phone',play_sound=Mock())
        result=worker.ring_selected({'one':first,'two':second},{'device_id':'two'})
        self.assertTrue(result['ok'])
        second.play_sound.assert_called_once()
        first.play_sound.assert_not_called()
        self.assertIn('accepted',result['message'])

    def test_missing_phone_never_falls_back_to_first_device(self):
        phone=SimpleNamespace(device_type='iPhone',name='Other phone',play_sound=Mock())
        self.assertTrue(worker.ring_selected({'other':phone},{'device_id':'missing'})['setup'])
        phone.play_sound.assert_not_called()

    def test_non_iphone_is_rejected(self):
        ipad=SimpleNamespace(device_type='iPad',name='Tablet',play_sound=Mock())
        self.assertFalse(worker.ring_selected({'tablet':ipad},{'device_id':'tablet'})['ok'])
        ipad.play_sound.assert_not_called()

if __name__=='__main__':unittest.main()
