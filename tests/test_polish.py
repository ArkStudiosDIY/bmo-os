import ast
import asyncio
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PyQt5 import QtCore as C,QtGui as G,QtWidgets as W,QtTest as T
from bmo.app import Launcher,STYLE
from bmo.catalog import clean_title,details
from bmo.companion_actions import action_request
from bmo.gameroom import GameRoom

class LayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=W.QApplication.instance() or W.QApplication([])
        cls.app.setStyleSheet(STYLE)

    def test_main_pages_fit_touchscreen_and_home_has_six_destinations(self):
        with tempfile.TemporaryDirectory() as folder:
            window=Launcher(Path(folder),True)
            for width,height in [(1024,600),(1024,768)]:
                window.resize(width,height);window.show();self.app.processEvents()
                self.assertEqual(window.size(),C.QSize(width,height))
                for page in [window.home_controls,window.music,window.companion,window.settings]:
                    with self.subTest(page=type(page).__name__,height=height):
                        self.assertLessEqual(page.minimumSizeHint().width(),width)
                        self.assertLessEqual(page.minimumSizeHint().height(),height)
            self.assertEqual([b.text() for b in window.home_buttons],['Games','Music','Ask BMO','Home','Desktop','Settings'])
            home=window.home_controls
            home.request=Mock()
            home.finish({'ok':True,'devices':[{'id':'one','name':'Tinylampp','state':'on','brightness':30}]})
            self.assertEqual(home.list.currentRow(),0)
            home.bulk_on.click();home.request.assert_called_with('home_all_on')
            home.bulk_off.click();home.request.assert_called_with('home_all_off')
            window.hide();window.deleteLater()

    def test_native_touch_swipes_move_game_selection(self):
        room=GameRoom(Path(tempfile.gettempdir()))
        room.set_entries([('One','GBA',None),('Two','GBA',None)])
        room.resize(900,380)
        class Event(C.QEvent):
            def __init__(self,kind,pos):super().__init__(kind);self.pos=pos
            def touchPoints(self):return [SimpleNamespace(pos=lambda:self.pos)]
        room.event(Event(C.QEvent.TouchBegin,C.QPointF(500,100)))
        room.event(Event(C.QEvent.TouchEnd,C.QPointF(300,100)))
        self.assertEqual(room.index,1)
        room.deleteLater()

    def test_game_names_and_group_voice_commands(self):
        self.assertEqual(clean_title('Example (USA) (Rev 1)'),'Example')
        self.assertEqual(details('LEGO Star Wars - The Complete Saga (USA)')['name'],'LEGO Star Wars')
        self.assertEqual(action_request('Hey BMO turn all lights off'),('lights_all_off',''))
        self.assertEqual(action_request('Turn on all the lights'),('lights_all_on',''))
        self.assertIsNone(action_request('Do not turn all lights off'))

class GroupPowerTests(unittest.IsolatedAsyncioTestCase):
    async def test_partial_failure_does_not_hide_success_or_block_other_bulbs(self):
        path=Path(__file__).resolve().parents[1]/'bmo/aidot_worker.py'
        tree=ast.parse(path.read_text(encoding='utf-8'))
        method=next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='set_group_power')
        scope={'asyncio':asyncio,'CONF_NAME':'name'}
        exec(compile(ast.Module(body=[method],type_ignores=[]),str(path),'exec'),scope)
        class Device:
            connect_and_login=True
            connecting=False
            def __init__(self,fail=False):self.fail=fail;self.status=SimpleNamespace(online=True,on=False)
            async def async_turn_on(self):
                if self.fail:raise ConnectionError()
                self.status.on=True
            async def async_turn_off(self):self.status.on=False
        devices={'a':({'name':'A'},Device()),'b':({'name':'B'},Device(True))}
        results=await scope['set_group_power'](devices,True)
        self.assertEqual(results,[{'name':'A','confirmed':True},{'name':'B','confirmed':False}])
        results=await scope['set_group_power'](devices,False)
        self.assertTrue(all(r['confirmed'] for r in results))

if __name__=='__main__':unittest.main()
