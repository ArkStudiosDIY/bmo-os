import os
from pathlib import Path
import sys
import tempfile
import unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PyQt5 import QtCore as C,QtGui as G,QtWidgets as W,QtTest as T
from bmo.app import Launcher,STYLE
from bmo.consoles import ConsoleShelf,SYSTEMS
from bmo.gameroom import GameRoom

class RedesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=W.QApplication.instance() or W.QApplication([])
        cls.app.setStyleSheet(STYLE)

    def render_widget(self,widget):
        widget.show();self.app.processEvents()
        canvas=G.QPixmap(widget.size());canvas.fill(C.Qt.transparent)
        widget.render(canvas)

    def test_each_console_hardware_renders_and_center_tap_opens_it(self):
        shelf=ConsoleShelf();shelf.resize(960,380)
        shelf.set_counts({key:3 for key,*_ in SYSTEMS})
        opened=[];shelf.activated.connect(opened.append)
        for index,item in enumerate(shelf.systems):
            shelf.animation.stop();shelf.index=index;shelf.position=float(index)
            self.render_widget(shelf)
            center=next(rect for rect,i in shelf.hitboxes if i==index)
            self.assertGreater(center.width(),shelf.width()*.7)
            T.QTest.mouseClick(shelf,C.Qt.LeftButton,pos=center.center().toPoint())
            self.assertEqual(opened[-1],item[0])
        shelf.hide()

    def test_cover_flow_focus_selection_and_activation(self):
        room=GameRoom(Path(tempfile.gettempdir()));room.resize(960,360)
        room.set_entries([('One','GBA',None),('Two','GBA',None),('Three','GBA',None)])
        room.index=1;room.position=1.
        self.render_widget(room)
        self.assertEqual(room.hitboxes[-1][1],1)
        selected=room.hitboxes[-1][0]
        self.assertAlmostEqual(selected.center().x(),480)
        opened=[];room.activated.connect(opened.append)
        T.QTest.mouseClick(room,C.Qt.LeftButton,pos=selected.center().toPoint())
        self.assertEqual(opened,[1]);room.hide()

    def test_navigation_cards_fit_small_display(self):
        with tempfile.TemporaryDirectory() as folder:
            window=Launcher(Path(folder),True);window.resize(1024,600);window.show()
            window.toggle_dock();window.dock_animation.stop();self.app.processEvents()
            self.assertLess(window.dock.sizeHint().width(),1024)
            self.assertLess(window.dock.sizeHint().height(),550)
            self.assertTrue(all(b.width()>=230 and b.height()>=135 for b in window.home_buttons))
            for button in window.home_buttons:self.render_widget(button)
            window.hide()

if __name__=='__main__':unittest.main()
