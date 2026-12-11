from .touch import TouchListWidget
from .touch import TouchComboBox
from .touch import TouchSlider
"""Touch-first 1024×600 BMO launcher. SPDX-License-Identifier: GPL-3.0-or-later."""
import argparse
import json
import math
import os
from pathlib import Path
import random
import signal
import shutil
import sys
import time
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W, QtNetwork as N
from .touch import TouchPushButton
from .gameroom import GameRoom as ArcadeCarousel
from .consoles import ConsoleShelf,SYSTEMS as CONSOLE_CATALOG
from .music import MusicPage
from .home import HomePage
from .sleep import SleepPage
from .bedside import BedsidePage
from .pc_controls import PCControls
from .bluetooth import BluetoothDialog
from .touch import DirectTouchActivation, TouchToolButton, TouchPushButton
from .companion import CompanionPage
from .companion_actions import matching_games
from .icons import icon
from .controls import create_controls
from .artwork import ensure_artwork
from .voice_audio import VoiceAudio
from .game_session import GameSession, snapshots
from .navigation import move_focus, scroll_panel
from .launch_screen import LaunchScreen
from .camera import CameraPage
from .library import SYSTEMS, MEDIA, games, safe_files, retro_command, dolphin_command, media_command, write_retro_config, installed_native

STYLE = '''
QWidget { background: #10131d; color: #f3f0e5; font-family: DejaVu Sans; font-size: 16px; }
QLabel#eyebrow { color: #85c4b7; font-size: 15px; font-weight: bold; }
QLabel#title { font-size: 28px; font-weight: bold; }
QPushButton { background: #1e3839; border: 1px solid #3a5654; border-radius: 13px;
 padding: 10px 20px; min-height: 30px; text-align: left; }
QPushButton:focus { border: 2px solid #c4e5be; background: #2b4b45; }
QPushButton:pressed { background: #477b75; }
QPushButton#yellow { background: #c7e3b8; color: #142c28; border: none; font-weight: bold; }
QPushButton#red { background: #a04453; border-color: #d4777f; }
QListWidget { background: #142426; border: 1px solid #304543; border-radius: 16px; padding: 8px; }
QListWidget::item { padding: 16px; border-bottom: 1px solid #285658; }
QListWidget::item:selected { background: #2c4941; color: #f2e4b8; border-radius: 10px; }
QComboBox { padding: 8px; background: #1e3839; border:1px solid #3a5654; border-radius: 10px; }
QLineEdit, QSpinBox, QTimeEdit { padding:8px; background:#1b3134; border:1px solid #3a5654; border-radius:9px; min-height:28px; }
QCheckBox { spacing:10px; }
QCheckBox::indicator { width:24px; height:24px; }
QScrollBar:vertical { width: 22px; background: #143b3d; }
QScrollBar::handle:vertical { background: #659b8c; min-height: 40px; border-radius: 10px; }
QMessageBox QPushButton { min-width: 110px; }
'''

class TouchButton(TouchPushButton):
    def keyPressEvent(self, event):
        if event.key() in (C.Qt.Key_Return, C.Qt.Key_Enter):
            self.click()
            event.accept()
        else:
            super().keyPressEvent(event)

def button(text, callback, name=None):
    b = TouchButton(text)
    if name:
        b.setObjectName(name)
    b.clicked.connect(callback)
    b.setCursor(C.Qt.PointingHandCursor)
    return b

class ModeTile(TouchButton):
    """Large console destination card, matching the arcade's visual language."""
    def __init__(self,text,mark,accent,callback):
        super().__init__(text)
        self.mark=mark;self.accent=accent;self.clicked.connect(callback)
        self.setFixedSize(234,140);self.setAccessibleName(text);self.setCursor(C.Qt.PointingHandCursor)
        self.setStyleSheet('padding:0;border:0;min-height:140px;max-height:140px;min-width:234px;max-width:234px;background:transparent;')
    def paintEvent(self,event):
        from .arcade_design import text
        p=G.QPainter(self);p.setRenderHints(G.QPainter.Antialiasing|G.QPainter.SmoothPixmapTransform)
        rect=C.QRectF(3,3,self.width()-6,self.height()-6)
        gradient=G.QLinearGradient(rect.topLeft(),rect.bottomRight())
        gradient.setColorAt(0,G.QColor(self.accent).darker(420))
        gradient.setColorAt(1,G.QColor('#202536' if self.isDown() else '#171e2c'))
        p.setBrush(gradient);p.setPen(G.QPen(G.QColor(self.accent if self.hasFocus() else '#394355'),2 if self.hasFocus() else 1))
        p.drawRoundedRect(rect,16,16)
        p.setPen(C.Qt.NoPen);p.setBrush(G.QColor(self.accent));p.drawRoundedRect(C.QRectF(19,22,4,31),2,2)
        icon(self.mark,self.accent,48).paint(p,self.width()-72,20,42,42)
        text(p,C.QRectF(20,71,self.width()-40,32),self.text(),24,'#f5f0e5',True)
        subtitles={'Games':'Your retro arcade','Music':'Play something good','Ask BMO':'Your little companion',
                   'Home':'Lights, phone & shortcuts','Desktop':'Raspberry Pi workspace','Settings':'Make yourself at home'}
        text(p,C.QRectF(20,108,self.width()-40,18),subtitles.get(self.text(),''),12,'#a1b0bc')

class SettingsCard(TouchButton):
    def __init__(self,title,subtitle,mark,accent,callback):
        super().__init__(title)
        self.subtitle=subtitle;self.mark=mark;self.accent=accent
        self.clicked.connect(callback);self.setMinimumHeight(132);self.setCursor(C.Qt.PointingHandCursor)
        self.setStyleSheet('min-height:132px;max-height:132px;padding:0;border:0;background:transparent;')
    def paintEvent(self,event):
        p=G.QPainter(self);p.setRenderHint(G.QPainter.Antialiasing)
        r=C.QRectF(3,3,self.width()-6,self.height()-6)
        p.setPen(G.QPen(G.QColor(self.accent if self.hasFocus() else '#3e5856'),2 if self.hasFocus() else 1));p.setBrush(G.QColor('#33504a' if self.isDown() else '#203a3c'));p.drawRoundedRect(r,22,22)
        icon(self.mark,self.accent).paint(p,25,25,30,30)
        p.setPen(G.QColor('#f0ecd9'));p.setFont(G.QFont('DejaVu Sans',17,G.QFont.Bold));p.drawText(C.QRectF(72,22,self.width()-92,34),C.Qt.AlignVCenter,self.text())
        p.setPen(G.QColor('#aec2b8'));p.setFont(G.QFont('DejaVu Sans',12));p.drawText(C.QRectF(26,77,self.width()-52,30),C.Qt.AlignVCenter,self.subtitle)

class Face(W.QWidget):
    tapped = C.pyqtSignal()
    def __init__(self, interactive=True, edge_to_edge=False):
        super().__init__()
        self.setMinimumSize(220, 130)
        self.interactive = interactive
        self.edge_to_edge = edge_to_edge
        self.happy_until = 0
        self.listening = False
        self.thinking = False
        self.speaking = False
        self.mouth_level = 0.0
        self.speech_level = None
        self.sleepy = False
        self.voice_caption = ''
        self.feedback_text = ''
        self.feedback_kind = ''
        self.feedback_until = 0.0
        self.resting_since = time.monotonic()
        self.next_blink = time.monotonic() + 2
        self.blink_until = 0
        self.gaze=C.QPointF(0,0)
        self.target_gaze=C.QPointF(0,0)
        self.next_look=time.monotonic()+4
        self.setMouseTracking(True)
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(50)

    def animate(self):
        if not self.isVisible():
            return
        now = time.monotonic()
        if self.speaking and self.speech_level is not None:
            level = self.speech_level(now)
            self.mouth_level += (level - self.mouth_level) * (.85 if level > self.mouth_level else .7)
        else:
            self.mouth_level = 0.0
        if self.listening or self.speaking:
            self.target_gaze = C.QPointF(0, 0)
        elif now>self.next_look:
            self.target_gaze=C.QPointF(random.uniform(-8,8),random.uniform(-3,3))
            self.next_look=now+random.uniform(3,7)
        self.gaze+=(self.target_gaze-self.gaze)*.12
        if now >= self.next_blink:
            self.blink_until = now + .16
            self.next_blink = now + random.uniform(2.5, 6)
        self.update()

    def set_voice_state(self, state):
        if state:
            self.resting_since = time.monotonic()
        self.listening = state in ('record', 'tap', 'wake', 'follow-up')
        self.thinking = state in ('transcribe', 'thinking', 'synthesize')
        self.speaking = state == 'speak'
        self.voice_caption = {'record': 'Listening', 'tap': 'Listening', 'wake': 'Listening',
                              'follow-up': 'Your turn', 'transcribe': 'Thinking',
                              'thinking': 'Thinking', 'synthesize': 'Thinking',
                              'speak': 'Speaking'}.get(state, '')
        if not self.speaking:
            self.mouth_level = 0.0
        self.update()

    def show_feedback(self, text, kind):
        self.feedback_text, self.feedback_kind = text, kind
        self.feedback_until = time.monotonic() + 2.8
        if kind == 'happy':
            self.happy_until = self.feedback_until
        self.update()

    def mousePressEvent(self, event):
        if self.interactive:
            self.resting_since = time.monotonic()
            self.happy_until = time.monotonic() + 2
            self.update()
            self.tapped.emit()

    def mouseMoveEvent(self,event):
        self.target_gaze=C.QPointF((event.x()/max(1,self.width())-.5)*18,(event.y()/max(1,self.height())-.5)*8)
        self.next_look=time.monotonic()+4

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        p.setWindow(0, 0, 600, 320)
        p.setPen(C.Qt.NoPen)
        face_color = '#cde6b2' if self.listening else '#a9cdb9' if self.thinking else '#b8dfb2'
        p.setBrush(G.QColor(face_color))
        if self.edge_to_edge:
            p.drawRect(0, 0, 600, 320)
        else:
            p.drawRoundedRect(4, 4, 592, 312, 30, 30)
        p.setPen(G.QPen(G.QColor('#173d3d'), 13, C.Qt.SolidLine, C.Qt.RoundCap))
        now = time.monotonic()
        happy = now < self.happy_until
        p.save();p.translate(self.gaze.x(),self.gaze.y()+math.sin(now*.85)*1.4)
        for x in (175, 425):
            if self.sleepy or (self.edge_to_edge and not self.voice_caption and not happy
                               and now - self.resting_since > 120):
                p.drawArc(x-23, 112, 46, 20, 180*16, 180*16)
            elif self.thinking:
                offset = math.sin(now * 2) * 14
                p.drawLine(C.QPointF(x + offset, 109), C.QPointF(x + offset, 134))
            elif happy:
                p.drawArc(x-20, 104, 40, 35, 0, 180*16)
            elif now < self.blink_until:
                p.drawLine(x-13, 125, x+13, 125)
            else:
                p.drawLine(x, 110, x, 143)
        path = G.QPainterPath(C.QPointF(245, 195))
        path.quadTo(300, 247 if happy else 232, 355, 195)
        if self.speaking and self.mouth_level > .07:
            height = 16 + 52 * self.mouth_level
            p.setPen(C.Qt.NoPen)
            p.setBrush(G.QColor('#173d3d'))
            p.drawRoundedRect(C.QRectF(257, 207 - height / 2, 86, height), 24, 24)
            if height > 33:
                p.setBrush(G.QColor('#da9e92'))
                p.drawEllipse(C.QRectF(282, 209 + height / 5, 36, height / 6))
        elif self.listening:
            p.drawLine(C.QPointF(282, 207), C.QPointF(318, 207))
        elif self.thinking or (now < self.feedback_until and self.feedback_kind == 'puzzled'):
            p.drawArc(276, 194, 48, 27, 220*16, 90*16)
        else:
            p.drawPath(path)
        if self.listening:
            p.setPen(G.QPen(G.QColor('#5b8777'), 5))
            p.drawArc(26, 75, 42, 110, 100*16, 160*16)
            p.drawArc(532, 75, 42, 110, -80*16, 160*16)
        if happy:
            p.setPen(C.Qt.NoPen)
            p.setBrush(G.QColor('#da9e92'))
            p.drawEllipse(125, 169, 40, 18)
            p.drawEllipse(435, 169, 40, 18)
        p.restore()
        caption = self.voice_caption
        if now < self.feedback_until:
            caption = self.feedback_text
            if self.feedback_kind == 'heard' and self.thinking:
                caption = 'Thinking · ' + caption
        elif self.thinking:
            caption += '.' * (1 + int(now * 3) % 3)
        if caption:
            font = G.QFont('DejaVu Sans', 15)
            font.setBold(True)
            p.setFont(font)
            p.setPen(G.QColor('#173d3d'))
            p.drawText(C.QRectF(40, 252, 520, 40), C.Qt.AlignCenter,
                       G.QFontMetrics(font).elidedText(caption, C.Qt.ElideRight, 520))

class PadPoller(C.QObject):
    key = C.pyqtSignal(int)
    directions = (C.Qt.Key_Left, C.Qt.Key_Right, C.Qt.Key_Up, C.Qt.Key_Down)

    def __init__(self, parent):
        super().__init__(parent)
        self.pg = None
        self.controller = None
        self.pads = []
        self.last = {}
        self.counter = 0
        self.enabled = True
        self.game_shortcut = False
        try:
            os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
            import pygame
            pygame.display.init()
            pygame.joystick.init()
            self.pg = pygame
            try:
                from pygame._sdl2 import controller
                controller.init()
                self.controller = controller
            except (ImportError, pygame.error):
                pass
        except Exception:
            pass
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(50)

    def poll(self):
        if self.pg is None:
            return
        try:
            self.pg.event.pump()
            changed = self.pg.event.get([self.pg.JOYDEVICEADDED, self.pg.JOYDEVICEREMOVED])
            self.counter += 1
            if changed or self.counter % 40 == 1:
                self.refresh_pads()
            pressed = set()
            for pad, mapped in self.pads:
                pressed.update(self.read_pad(pad, mapped))
            now = time.monotonic()
            for key in sorted(pressed):
                previous = self.last.get(key)
                if (self.enabled or (self.game_shortcut and key == C.Qt.Key_F8)) and (previous is None or
                        (key in self.directions and now - previous > .22)):
                    self.key.emit(key)
                    self.last[key] = now
                elif not self.enabled:
                    self.last[key] = now
            self.last = {k: v for k, v in self.last.items() if k in pressed}
            # Qt owns the window and does not consume SDL input events.
            self.pg.event.clear()
        except (self.pg.error, SystemError, KeyError):
            self.pads = []
            self.counter = 0

    def refresh_pads(self):
        pads = []
        for index in range(self.pg.joystick.get_count()):
            try:
                if self.controller is not None and self.controller.is_controller(index):
                    pads.append((self.controller.Controller(index), True))
                else:
                    pads.append((self.pg.joystick.Joystick(index), False))
            except self.pg.error:
                continue
        self.pads = pads

    def read_pad(self, pad, mapped):
        pg = self.pg
        pressed = set()
        if mapped:
            x = pad.get_axis(pg.CONTROLLER_AXIS_LEFTX) / 32768
            y = pad.get_axis(pg.CONTROLLER_AXIS_LEFTY) / -32768
            buttons = (
                (pg.CONTROLLER_BUTTON_DPAD_LEFT, C.Qt.Key_Left),
                (pg.CONTROLLER_BUTTON_DPAD_RIGHT, C.Qt.Key_Right),
                (pg.CONTROLLER_BUTTON_DPAD_UP, C.Qt.Key_Up),
                (pg.CONTROLLER_BUTTON_DPAD_DOWN, C.Qt.Key_Down),
                (pg.CONTROLLER_BUTTON_A, C.Qt.Key_Return),
                (pg.CONTROLLER_BUTTON_B, C.Qt.Key_Escape),
                (pg.CONTROLLER_BUTTON_X, C.Qt.Key_F8),
                (pg.CONTROLLER_BUTTON_Y, C.Qt.Key_F8),
            )
            pressed.update(key for button, key in buttons if pad.get_button(button))
        else:
            x, y = (pad.get_axis(0), -pad.get_axis(1)) if pad.get_numaxes() >= 2 else (0, 0)
            hx, hy = pad.get_hat(0) if pad.get_numhats() else (0, 0)
            pressed.update(key for active, key in zip((hx<0,hx>0,hy>0,hy<0),self.directions) if active)
            for index, key in enumerate((C.Qt.Key_Return, C.Qt.Key_Escape)):
                if pad.get_numbuttons() > index and pad.get_button(index):
                    pressed.add(key)
        pressed.update(key for active, key in zip((x<-.5,x>.5,y>.5,y<-.5),self.directions) if active)
        return pressed

class Launcher(W.QMainWindow):
    def __init__(self, home=None, preview=False):
        super().__init__()
        self.home = Path(home or Path.home())
        self.data = self.home / 'BMO'
        for folder in ['roms', 'media', 'bios', 'saves', 'states', 'screenshots']:
            (self.data / folder).mkdir(parents=True, exist_ok=True)
        for system in SYSTEMS:
            (self.data / 'roms' / system).mkdir(exist_ok=True)
        (self.data / 'roms' / 'wii').mkdir(exist_ok=True)
        self.retro_config = write_retro_config(self.home)
        self.touch_controls = create_controls(self.home)
        ensure_artwork(self.home)
        self.preview = preview
        self.proc = None
        self.closing = False
        self.external_kind = None
        self.assistant_return = 0
        self.console_mode=False
        self.controls_hidden=False
        self.controls_pref=self.home/'.config/bmo/touch-controls.json'
        try:self.controls_hidden=bool(json.loads(self.controls_pref.read_text()).get('hidden',False))
        except (OSError,ValueError,AttributeError):pass
        self.entries = []
        self.favorite_file = self.home / '.config/bmo/favorites.json'
        self.history_file=self.home/'.config/bmo/play-history.json'
        try:
            self.history=json.loads(self.history_file.read_text(encoding='utf-8'))
            if not isinstance(self.history,dict):self.history={}
        except (OSError,ValueError):self.history={}
        self.pending_game=None
        self.launch_title = ''
        self.launch_origin = None
        self.launch_probe = None
        self.pending_resume = None
        self.game_session = None
        self.game_dialog = None
        self.connected_pads = 0
        try:
            self.favorites = set(json.loads(self.favorite_file.read_text()))
        except (OSError, ValueError, TypeError):
            self.favorites = set()
        self.setWindowTitle('BMO Home')
        self.resize(1024, 600)
        self.setMinimumSize(800, 480)
        self.stack = W.QStackedWidget()
        self.setCentralWidget(self.stack)
        self.overlay = W.QWidget(None, C.Qt.Tool | C.Qt.FramelessWindowHint | C.Qt.WindowStaysOnTopHint | C.Qt.WindowDoesNotAcceptFocus | C.Qt.X11BypassWindowManagerHint)
        self.overlay.setAttribute(C.Qt.WA_ShowWithoutActivating,True)
        self.overlay.setWindowTitle('BMO Return Home')
        row = W.QHBoxLayout(self.overlay)
        row.setContentsMargins(3, 3, 3, 3)
        self.overlay_collapsed = False
        self.overlay_toggle = TouchToolButton()
        self.overlay_toggle.setMinimumSize(44, 44)
        self.overlay_toggle.setArrowType(C.Qt.RightArrow)
        self.overlay_toggle.setToolTip('Collapse toolbar')
        self.overlay_toggle.setAccessibleName('Collapse toolbar')
        self.overlay_toggle.clicked.connect(self.toggle_overlay)
        row.addWidget(self.overlay_toggle)
        self.overlay_actions = W.QWidget()
        actions = W.QHBoxLayout(self.overlay_actions)
        actions.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.overlay_actions)
        home_button=button('',self.request_home,'yellow')
        home_button.setAccessibleName('Home')
        home_button.setIcon(icon('home','#153b3b'))
        home_button.setIconSize(C.QSize(27,27))
        actions.addWidget(home_button)
        self.controls_button=button('Hide buttons',self.toggle_touch_controls)
        self.controls_button.setIcon(icon('games'))
        self.controls_button.setIconSize(C.QSize(22,22))
        self.controls_button.setStyleSheet('font-size:13px;padding:4px 8px;min-width:112px;min-height:38px;')
        actions.addWidget(self.controls_button)
        self.menu_button = button('Ⅱ Menu', self.external_menu)
        self.menu_button.setAccessibleName('Pause / game menu')
        actions.addWidget(self.menu_button)
        self.game_bluetooth = button('Bluetooth', self.show_bluetooth)
        actions.addWidget(self.game_bluetooth)
        self.overlay.setFixedHeight(58)
        self.overlay.setStyleSheet('QPushButton{padding:4px 10px;min-width:32px;min-height:38px;text-align:center;}')
        self.overlay_timer = C.QTimer(self)
        self.overlay_timer.timeout.connect(self.raise_overlay)
        self.overlay_timer.start(1500)
        self.pad = PadPoller(self)
        self.pad.key.connect(self.pad_key)
        self.build_home()
        self.build_browser()
        self.build_face()
        self.build_settings()
        self.music = MusicPage(self)
        self.voice_audio = VoiceAudio()
        self.voice_focus_active = False
        self.voice_release = C.QTimer(self)
        self.voice_release.setSingleShot(True)
        self.voice_release.timeout.connect(lambda: self.set_voice_focus(False))
        W.QApplication.instance().aboutToQuit.connect(self.voice_audio.close)
        self.stack.addWidget(self.music)
        self.companion = CompanionPage(self.home, self.close_assistant, Face(interactive=False),
                                       self.resolve_assistant_action, self.show_bluetooth)
        self.stack.addWidget(self.companion)
        self.companion.account_changed.connect(self.select_personal_library)
        self.select_personal_library(self.companion.profile_key)
        self.pc_controls = PCControls(self.home, self.open_home_hub)
        self.pc_controls.voice_reply.connect(self.companion.announce)
        self.stack.addWidget(self.pc_controls)
        self.home_controls = HomePage(self.home, self.open_home_hub, self.companion.edit_with_keyboard)
        self.home_controls.voice_reply.connect(self.companion.announce)
        self.stack.addWidget(self.home_controls)
        bedside_face = Face(interactive=False)
        self.bedside = BedsidePage(self.home, self.open_home_hub, self.companion.speak_reply,
                                   bedside_face)
        self.stack.addWidget(self.bedside)
        self.voice_faces = (self.small_face, self.full_face, self.companion.face, bedside_face)
        for face in self.voice_faces:
            face.speech_level = self.companion.mouth_level
        self.camera = CameraPage(self.open_home_hub, preview=self.preview)
        self.stack.addWidget(self.camera)
        self.build_home_hub()
        self.sleep_page = SleepPage()
        self.sleep_page.woke.connect(self.wake_from_sleep)
        self.stack.addWidget(self.sleep_page)
        self.launch_screen = LaunchScreen(self.cancel_launch)
        self.stack.addWidget(self.launch_screen)
        self.build_voice_widget()
        self.clock_timer = C.QTimer(self)
        self.clock_timer.timeout.connect(self.tick)
        self.clock_timer.start(1000)
        self.tick()
        self.goto(0)
        if not self.preview:
            C.QTimer.singleShot(0, self.companion.load_models)
            C.QTimer.singleShot(500, self.music.start)

    def build_voice_widget(self):
        flags = (C.Qt.Tool | C.Qt.FramelessWindowHint | C.Qt.WindowStaysOnTopHint |
                 C.Qt.WindowDoesNotAcceptFocus | C.Qt.X11BypassWindowManagerHint)
        self.voice_widget = W.QWidget(None, flags)
        self.voice_widget.setWindowTitle('BMO voice widget')
        self.voice_widget.setAttribute(C.Qt.WA_ShowWithoutActivating)
        self.voice_widget.setAttribute(C.Qt.WA_TranslucentBackground)
        row = W.QHBoxLayout(self.voice_widget)
        row.setContentsMargins(1, 1, 1, 1)
        row.setSpacing(3)
        self.voice_mic = TouchPushButton()
        self.voice_mic.setAccessibleName('Tap or hold to talk to BMO')
        self.voice_mic.setFixedSize(46, 43)
        self.voice_mic.pressed.connect(self.companion.record_from_widget)
        self.voice_mic.released.connect(self.companion.release_widget_mic)
        expand = button('', self.toggle_assistant)
        expand.setAccessibleName('Expand or close Ask BMO')
        expand.setToolTip('Expand or close Ask BMO')
        expand.setFixedSize(43, 43)
        expand.setIcon(icon('expand', '#e4ebd7'))
        expand.setIconSize(C.QSize(24,24))
        self.voice_widget.setStyleSheet('QPushButton{padding:0;min-height:0;border-radius:13px;'
                                       'background:#163a37;border:2px solid #54877a;}')
        row.addWidget(self.voice_mic)
        row.addWidget(expand)
        self.voice_notice = self.voice_caption = ''
        self.voice_label = W.QLabel('')
        self.voice_label.setTextFormat(C.Qt.PlainText)
        self.voice_label.setStyleSheet('background:#163a37;color:#e4ebd7;border-radius:12px;padding:7px 10px;')
        row.addWidget(self.voice_label)
        self.voice_label.hide()
        self.voice_notice_timer = C.QTimer(self)
        self.voice_notice_timer.setSingleShot(True)
        self.voice_notice_timer.timeout.connect(self.clear_voice_notice)
        self.companion.voice_state.connect(self.update_voice_widget)
        self.companion.audio_focus.connect(self.update_voice_focus)
        self.companion.feedback.connect(self.show_voice_feedback)
        self.companion.update_controls()

    def update_voice_focus(self, active):
        if active:
            self.voice_release.stop()
            self.set_voice_focus(True)
        elif self.voice_focus_active and not self.voice_release.isActive():
            self.voice_release.start(450)

    def set_voice_focus(self, active):
        if self.voice_focus_active == active or self.preview:
            return
        self.voice_focus_active = active
        self.voice_audio.set_active(active)
        self.music.voice_focus(active)

    def show_voice_feedback(self, text, kind):
        for face in self.voice_faces:
            face.show_feedback(text, kind)
        self.voice_notice = text if kind != 'heard' else f'Heard: {text}'
        self.update_voice_caption()
        self.voice_notice_timer.start(2800)

    def update_voice_caption(self):
        text = self.voice_notice or self.voice_caption
        self.voice_label.setText(G.QFontMetrics(self.voice_label.font()).elidedText(text, C.Qt.ElideRight, 220))
        self.voice_label.setVisible(bool(text))
        if self.voice_widget.isVisible():
            self.voice_widget.adjustSize()
            area = W.QApplication.primaryScreen().geometry()
            self.voice_widget.move(area.center().x() - self.voice_widget.width() // 2, area.top() + 5)

    def clear_voice_notice(self):
        self.voice_notice = ''
        self.update_voice_caption()

    def select_personal_library(self, key):
        folder = self.home / '.config/bmo'
        if key:
            folder = folder / 'profiles' / key
            folder.mkdir(parents=True, exist_ok=True)
        self.favorite_file = folder / 'favorites.json'
        self.history_file = folder / 'play-history.json'
        try:
            self.favorites = set(json.loads(self.favorite_file.read_text()))
        except (OSError, ValueError, TypeError):
            self.favorites = set()
        try:
            self.history = json.loads(self.history_file.read_text())
        except (OSError, ValueError):
            self.history = {}

    def update_voice_widget(self, state, enabled):
        for face in self.voice_faces:
            face.set_voice_state(state)
        color, label = {
            'record': ('#ff9a99', 'Listening. Release to send.'),
            'tap': ('#ff9a99', 'Listening. Tap again to send now.'),
            'wake': ('#ff9a99', 'Listening for your request…'),
            'follow-up': ('#b4ef9b', 'Your turn. Say a follow-up.'),
            'transcribe': ('#edcf7b', 'Transcribing…'),
            'thinking': ('#edcf7b', 'Thinking…'),
            'synthesize': ('#a7cedf', 'Preparing voice…'),
            'speak': ('#a7cedf', 'Speaking. Tap to interrupt.'),
        }.get(state, ('#daedd2', 'Tap or hold to talk to BMO' if enabled else 'Microphone unavailable'))
        self.voice_mic.setIcon(icon('mic', color))
        self.voice_mic.setIconSize(C.QSize(25,25))
        self.voice_mic.setToolTip(label)
        self.voice_mic.setEnabled(enabled or not state)
        self.voice_caption = {
            'record': 'Listening', 'tap': 'Listening', 'wake': 'Listening', 'follow-up': 'Your turn',
            'transcribe': 'Thinking…', 'thinking': 'Thinking…', 'synthesize': 'Thinking…',
            'speak': 'Speaking',
        }.get(state, '')
        if state in ('thinking', 'transcribe', 'synthesize') and self.voice_notice.startswith('Heard: '):
            self.voice_notice = 'Thinking · ' + self.voice_notice[7:]
        self.update_voice_caption()

    def show_voice_widget(self):
        if self.stack.currentWidget() is self.launch_screen:
            self.voice_widget.hide()
            return
        if hasattr(self, 'sleep_page') and self.stack.currentWidget() is self.sleep_page:
            self.voice_widget.hide()
            return
        if self.preview:
            return
        if self.isVisible() and self.stack.currentWidget() is self.companion:
            self.voice_widget.hide()
            return
        area = W.QApplication.primaryScreen().geometry()
        self.voice_widget.adjustSize()
        self.voice_widget.move(area.center().x() - self.voice_widget.width() // 2, area.top() + 5)
        self.voice_widget.show()
        self.voice_widget.raise_()

    def toggle_assistant(self):
        if self.isVisible() and self.stack.currentWidget() is self.companion:
            self.close_assistant()
            return
        self.assistant_return = self.stack.currentIndex() if self.isVisible() else None
        self.goto(self.stack.indexOf(self.companion))

    def close_assistant(self):
        previous, self.assistant_return = self.assistant_return, 0
        if previous is not None:
            self.goto(previous)
        elif self.proc is not None:
            self.external_started()
        else:
            self.desktop()

    def show_bluetooth(self):
        existing = getattr(self, 'bluetooth_dialog', None)
        if existing is not None:
            existing.show();existing.raise_();return
        dialog = BluetoothDialog(self)
        self.bluetooth_dialog = dialog
        dialog.setWindowFlag(C.Qt.WindowStaysOnTopHint, True)
        def closed():
            self.bluetooth_dialog = None
            dialog.deleteLater()
            if self.proc is not None or not self.isVisible():
                self.overlay.show()
                self.overlay.raise_()
            self.show_voice_widget()
        dialog.finished.connect(closed)
        dialog.show()

    def page(self, title, back=None):
        page = W.QWidget()
        layout = W.QVBoxLayout(page)
        layout.setContentsMargins(32, 20, 32, 24)
        layout.setSpacing(16)
        top = W.QHBoxLayout()
        top.addWidget(button('<', back or (lambda: self.goto(0))))
        label = W.QLabel(title)
        label.setObjectName('title')
        top.addWidget(label, 1)
        layout.addLayout(top)
        self.stack.addWidget(page)
        return page, layout

    def build_home(self):
        self.home_page = W.QWidget()
        layout = W.QVBoxLayout(self.home_page)
        layout.setContentsMargins(0,0,0,0)
        self.small_face = Face(edge_to_edge=True)
        self.small_face.tapped.connect(self.toggle_dock)
        layout.addWidget(self.small_face)
        self.stack.addWidget(self.home_page)
        self.dock = W.QFrame(self.home_page)
        self.dock.setObjectName('bmoNavigation')
        self.dock.setStyleSheet('QFrame#bmoNavigation{background:#10131d;border:1px solid #4a5664;border-radius:24px;} QLabel{background:transparent;}')
        row = W.QGridLayout(self.dock)
        row.setContentsMargins(20,18,20,20)
        row.setSpacing(14)
        heading=W.QLabel('B M O');heading.setStyleSheet('font-size:15px;color:#b5c7c4;font-weight:bold;letter-spacing:4px;')
        row.addWidget(heading,0,0,1,2)
        rest=button('Sleep',self.sleep_now);rest.setStyleSheet('background:transparent;border:0;font-size:14px;color:#9dadb8;padding:0;min-height:20px;text-align:right;');row.addWidget(rest,0,2)
        choices = [
            ('Games', 'games', '#e6ce97', lambda:self.browse('games')),
            ('Music', 'music', '#a8d8b2', lambda:self.goto(4)),
            ('Ask BMO', 'chat', '#c6bae6', lambda:self.goto(5)),
            ('Home', 'home', '#d5c69a', self.open_home_hub),
            ('Desktop', 'desktop', '#adc8db', self.desktop),
            ('Settings', 'settings', '#c7cbbf', lambda:self.goto(3)),
        ]
        self.home_buttons=[]
        for n,(text,mark,color,callback) in enumerate(choices):
            tile=ModeTile(text,mark,color,callback)
            row.addWidget(tile,1+n//3,n%3)
            self.home_buttons.append(tile)
        self.dock.adjustSize()
        self.dock.hide()
        self.dock_timeout=C.QTimer(self)
        self.dock_timeout.setSingleShot(True)
        self.dock_timeout.timeout.connect(self.hide_dock)
        self.dock_animation=C.QPropertyAnimation(self.dock,b'pos',self)
        self.dock_animation.setDuration(190)
        self.dock_animation.setEasingCurve(C.QEasingCurve.OutCubic)

    def toggle_dock(self):
        if self.dock.isVisible():
            self.hide_dock()
        else:
            self.show_dock()

    def show_dock(self):
        if self.dock.isVisible():
            self.dock_timeout.start(20000)
            return
        self.dock.adjustSize()
        x=(self.home_page.width()-self.dock.width())//2
        y=self.home_page.height()-self.dock.height()-24
        self.dock.move(x,self.home_page.height())
        self.dock.show()
        self.dock.raise_()
        self.dock_animation.stop()
        self.dock_animation.setStartValue(C.QPoint(x,self.home_page.height()))
        self.dock_animation.setEndValue(C.QPoint(x,y))
        self.dock_animation.start()
        self.dock_timeout.start(20000)
        self.home_buttons[0].setFocus()

    def hide_dock(self):
        self.dock_animation.stop()
        self.dock.hide()
        self.dock_timeout.stop()
        self.small_face.setFocus()

    def build_browser(self):
        self.browser,layout=self.page('Games',self.browser_back)
        self.browser_title=self.browser.findChild(W.QLabel,'title')
        self.browser.setStyleSheet('QWidget{background:#10131d;} QPushButton{background:#1c2c2e;border:1px solid #3c5350;border-radius:13px;} QPushButton:pressed{background:#36594e;} QPushButton:focus{border:2px solid #c7e3b8;} QComboBox{background:#1c2c2e;}')
        self.arcade_bluetooth = button('Bluetooth', self.show_bluetooth)
        layout.itemAt(0).layout().addWidget(self.arcade_bluetooth)
        self.arcade_bluetooth.setText('Controllers & audio')
        tools=W.QHBoxLayout()
        self.filter=TouchComboBox()
        self.filter.currentIndexChanged.connect(self.fill_browser)
        self.filter.setFixedWidth(170)
        tools.addWidget(self.filter)
        self.quick_filters=[]
        for label,choice in [('Recent','Recently played'),('Favorites','Favorites')]:
            chip=button(label,lambda checked=False,value=choice:self.filter.setCurrentText(value))
            chip.setStyleSheet('font-size:14px;padding:5px 13px;min-height:32px;')
            tools.addWidget(chip);self.quick_filters.append(chip)
        tools.addStretch(1)
        self.collection_count=W.QLabel('');self.collection_count.setStyleSheet('font-size:13px;color:#98b4b5;');tools.addWidget(self.collection_count)
        refresh=button('',self.refresh_browser)
        refresh.setIcon(icon('refresh'))
        refresh.setIconSize(C.QSize(25,25))
        refresh.setFixedWidth(62)
        tools.addWidget(refresh)
        self.browser_tools=W.QWidget();self.browser_tools.setLayout(tools);layout.addWidget(self.browser_tools)
        self.browser_content=W.QStackedWidget()
        self.arcade=ArcadeCarousel(self.data/'artwork')
        self.arcade.selected.connect(self.arcade_selected)
        self.arcade.activated.connect(self.arcade_activated)
        self.browser_content.addWidget(self.arcade)
        self.list=TouchListWidget()
        self.list.itemActivated.connect(lambda _:self.launch_selected())
        W.QScroller.grabGesture(self.list.viewport(),W.QScroller.LeftMouseButtonGesture)
        self.browser_content.addWidget(self.list)
        empty=W.QWidget();empty_layout=W.QVBoxLayout(empty);empty_layout.addStretch(1)
        empty_title=W.QLabel('Your own little cinema');empty_title.setAlignment(C.Qt.AlignCenter);empty_title.setStyleSheet('font-size:28px;font-weight:bold;color:#ecdba5;');empty_layout.addWidget(empty_title)
        empty_note=W.QLabel('Add music or videos to BMO/media');empty_note.setAlignment(C.Qt.AlignCenter);empty_layout.addWidget(empty_note)
        open_media=button('Open media folder',lambda:self.open_path(self.data/'media'));empty_layout.addWidget(open_media,0,C.Qt.AlignHCenter);empty_layout.addStretch(1)
        self.browser_content.addWidget(empty)
        self.consoles=ConsoleShelf()
        self.consoles.activated.connect(self.open_console)
        self.browser_content.addWidget(self.consoles)
        layout.addWidget(self.browser_content,1)
        bottom=W.QHBoxLayout()
        self.library_hint=W.QLabel()
        self.library_hint.hide()
        self.previous=button('‹',lambda:(self.consoles if self.console_mode else self.arcade).move(-1))
        self.next=button('›',lambda:(self.consoles if self.console_mode else self.arcade).move(1))
        self.favorite_button=button('',self.toggle_favorite)
        self.favorite_button.setIcon(icon('star'))
        self.favorite_button.setAccessibleName('Add or remove favorite')
        self.favorite_button.setToolTip('Favorite game')
        self.favorite_button.setIconSize(C.QSize(24,24))
        self.play_button=button('Play',self.launch_selected,'yellow')
        self.play_button.setStyleSheet('background:#c7e3b8;color:#142c28;border:0;border-radius:16px;text-align:center;font-size:18px;font-weight:bold;min-height:34px;')
        self.play_button.setMinimumWidth(230)
        bottom.addWidget(self.previous)
        bottom.addStretch(1)
        bottom.addWidget(self.favorite_button)
        bottom.addWidget(self.play_button)
        bottom.addStretch(1)
        bottom.addWidget(self.next)
        layout.addLayout(bottom)

    def arcade_selected(self,index):
        self.list.setCurrentRow(index)
        item=self.list.currentItem()
        favorite=item and self.entry_key(item.data(C.Qt.UserRole)) in self.favorites
        self.favorite_button.setIcon(icon('star','#f1d071' if favorite else '#c3d7d9'))

    def arcade_activated(self,index):
        self.list.setCurrentRow(index)
        self.launch_selected()

    def browser_back(self):
        if getattr(self,'mode','')=='games' and not self.console_mode:self.show_consoles()
        else:self.goto(0)

    def show_consoles(self):
        counts={key:sum(e[1].lower()==key for e in self.entries) for key,*_ in CONSOLE_CATALOG}
        counts['all']=len(self.entries)
        counts['favorites']=sum(self.entry_key(e) in self.favorites for e in self.entries)
        counts['recent']=sum(self.entry_key(e) in self.history for e in self.entries)
        covers={key:[] for key,*_ in CONSOLE_CATALOG}
        for title,system,_ in self.entries:
            cover=self.arcade.box_art(title)
            if cover.isNull():continue
            for key in (system.lower(),'all'):
                if len(covers[key])<3:covers[key].append(cover)
        self.consoles.set_counts(counts,covers);self.console_mode=True
        self.browser_content.setCurrentIndex(3);self.browser_title.setText('Games')
        self.browser_tools.hide();self.favorite_button.hide();self.play_button.setText('Open collection');self.play_button.setEnabled(True)
        self.previous.show();self.next.show();self.consoles.setFocus()

    def open_console(self,key):
        self.console_mode=False
        choice={'all':'All games','recent':'Recently played','favorites':'Favorites'}.get(key,key.upper())
        self.filter.setCurrentText(choice);self.arcade.index=0;self.fill_browser()
        self.browser_content.setCurrentIndex(0)
        self.browser_title.setText(next(name for console,name,*_ in CONSOLE_CATALOG if console==key))
        self.browser_tools.show();self.filter.hide()
        for chip in self.quick_filters:chip.hide()
        self.favorite_button.show();self.play_button.setText('Play');self.arcade.setFocus()

    def build_face(self):
        self.face_page=W.QWidget()
        layout=W.QVBoxLayout(self.face_page)
        layout.setContentsMargins(0,0,0,0)
        self.full_face = Face(edge_to_edge=True)
        self.full_face.tapped.connect(lambda:self.goto(0))
        layout.addWidget(self.full_face)
        self.stack.addWidget(self.face_page)

    def build_home_hub(self):
        self.home_hub, layout = self.page('Home')
        grid = W.QGridLayout()
        grid.setSpacing(16)
        sections = [
            (0, 0, 2, 'Lights', 'Control the lamps and brightness', 'light', '#edcd8d',
             lambda: self.goto(self.stack.indexOf(self.home_controls))),
            (1, 0, 1, 'Camera', 'View the live camera feed', 'camera', '#9ed9bb',
             lambda: self.goto(self.stack.indexOf(self.camera))),
            (1, 1, 1, 'Find iPhone', 'Play a sound on your saved phone', 'phone', '#b4ccdf',
             self.home_controls.ring_phone),
            (2, 0, 1, 'Bedside', 'Clock, alarm and timer', 'moon', '#d0c2ea',
             lambda: self.goto(self.stack.indexOf(self.bedside))),
            (2, 1, 1, 'PC shortcuts', 'Open apps on your Windows PC', 'desktop', '#a9cdbb',
             lambda: self.goto(self.stack.indexOf(self.pc_controls))),
        ]
        for row, column, span, title, subtitle, mark, color, action in sections:
            grid.addWidget(SettingsCard(title, subtitle, mark, color, action), row, column, 1, span)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        layout.addWidget(scroll_panel(grid), 1)

    def open_home_hub(self):
        self.goto(self.stack.indexOf(self.home_hub))

    def build_settings(self):
        self.settings, layout = self.page('Settings')
        grid = W.QGridLayout()
        grid.setSpacing(18)
        for row,col,title,subtitle,mark,color,callback in [
            (0,0,'Controllers & audio','Bluetooth controllers, speakers, and headphones','games','#e6ce92',self.show_bluetooth),
            (0,1,'Library & files','Your games, media, and saved adventures','desktop','#b1d0e0',lambda:self.open_path(self.data)),
            (1,0,'System check','Display, sound, and connection details','settings','#9ed1b1',self.diagnostics),
            (1,1,'Power','Restart or shut down safely','home','#e2b1a2',self.power),
            (2,0,'Sleep','Tap the screen to wake BMO','moon','#c8bce7',self.sleep_now),
            (2,1,'Emulator controls','Button mappings and RetroArch settings','games','#e6ce92',self.retro_settings)]:
            grid.addWidget(SettingsCard(title,subtitle,mark,color,callback),row,col)
        layout.addWidget(scroll_panel(grid), 1)
        self.system_status=W.QLabel('');self.system_status.setStyleSheet('font-size:14px;color:#a9c4b6;padding:12px;');layout.addWidget(self.system_status)

    def tick(self):
        try:free=shutil.disk_usage(self.home).free//(1024**3)
        except OSError:free='—'
        pads=len(self.pad.pads)
        if pads > self.connected_pads and hasattr(self, 'voice_notice_timer') and self.proc is None:
            self.show_voice_feedback('Controller connected', 'happy')
        self.connected_pads = pads
        self.system_status.setText(f'{free} GB free   ·   {pads} controller'+('s' if pads!=1 else '')+' connected')

    def sleep_now(self):
        if self.proc is not None:
            W.QMessageBox.information(self, 'Sleep BMO', 'Save and exit your game or media player before putting BMO to sleep.')
            return
        self.companion.stop_audio()
        self.companion.voice_suspended = True
        self.companion.update_controls()
        self.sleep_faces = [face for face in self.findChildren(Face) if face.timer.isActive()]
        for face in self.sleep_faces:
            face.timer.stop()
        self.hide_dock()
        self.goto(self.stack.indexOf(self.sleep_page))
        self.sleep_page.wake_button.setFocus()

    def wake_from_sleep(self):
        self.companion.voice_suspended = False
        self.companion.update_controls()
        for face in getattr(self, 'sleep_faces', []):
            face.timer.start(50)
        self.sleep_faces = []
        self.goto(0)

    def goto(self, index):
        self.overlay.hide()
        self.pad.enabled = True
        self.stack.setCurrentIndex(index)
        if self.preview:
            self.show()
        else:
            self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.show_voice_widget()
        if index == 0:
            self.hide_dock()
        elif index == 4:
            self.music.start()

    def browse(self, mode):
        self.console_mode=False
        self.mode = mode
        self.browser_title.setText('Arcade' if mode=='games' else 'Local media')
        self.favorite_button.setVisible(mode=='games')
        self.arcade_bluetooth.setVisible(mode=='games')
        self.filter.blockSignals(True)
        self.filter.clear()
        self.filter.addItems(['All games', 'Recently played', 'Favorites'] + [s.upper() for s in SYSTEMS] + ['WII', 'NATIVE']
                             if mode == 'games' else ['All media'])
        self.filter.blockSignals(False)
        for chip in self.quick_filters:chip.setVisible(mode=='games')
        self.browser_content.setCurrentIndex(0 if mode == 'games' else 1)
        self.previous.setVisible(mode == 'games')
        self.next.setVisible(mode == 'games')
        self.refresh_browser()
        self.goto(1)
        if mode=='games':self.show_consoles()
        else:
            self.browser_tools.show();self.filter.show();self.play_button.setText('PLAY FILE')
            self.list.setFocus()

    def refresh_browser(self):
        if self.mode == 'games':
            self.entries = [(e.title, e.system, e) for e in games(self.data / 'roms')]
            self.entries += [(title, 'NATIVE', [exe]) for title, exe in installed_native()]
            priority={'Kirby - Nightmare in Dream Land':0,'Castlevania - Aria of Sorrow':1,'One Piece':2,'Mario Kart DS':3,'Pokémon Platinum':4,'Pokemon Platinum':4,'SuperTux':5}
            self.entries.sort(key=lambda e:(0,e[0].lower()))
            self.library_hint.setText('Select a game, then Play.\nController or keyboard for retro games.')
        else:
            self.entries = [(p.stem, p.suffix[1:].upper(), p) for p in safe_files(self.data / 'media', MEDIA)]
            self.library_hint.setText('Copy music and videos to BMO/media.\nmpv: Space pauses; arrows seek; Q exits.')
        self.fill_browser()

    def entry_key(self, entry):
        obj = entry[2]
        return str(obj.path if hasattr(obj, 'path') else obj)

    def fill_browser(self):
        self.list.clear()
        choice = self.filter.currentText()
        shown=[]
        entries=self.entries
        if choice=='Recently played':entries=sorted(entries,key=lambda e:self.history.get(self.entry_key(e),{}).get('last',0),reverse=True)
        for entry in entries:
            favorite = self.entry_key(entry) in self.favorites
            if choice == 'Favorites' and not favorite: continue
            if choice=='Recently played' and self.entry_key(entry) not in self.history:continue
            if choice not in ('Favorites','Recently played', 'All games', 'All media', '') and entry[1] != choice: continue
            item = W.QListWidgetItem(('★  ' if favorite else '') + entry[0] + '   /   ' + entry[1])
            item.setData(C.Qt.UserRole, entry)
            self.list.addItem(item)
            shown.append(entry)
        self.arcade.set_entries(shown if self.mode == 'games' else [])
        if self.mode=='media':self.browser_content.setCurrentIndex(1 if shown else 2)
        self.collection_count.setText(str(len(shown))+(' games' if self.mode=='games' else ' files'))
        self.play_button.setEnabled(bool(shown))
        if self.list.count():
            self.list.setCurrentRow(self.arcade.index if self.mode=='games' else 0)
        else:
            self.library_hint.setText('Nothing here yet. Open folder to add files, then Refresh.')

    def toggle_favorite(self):
        item = self.list.currentItem()
        if item is None: return
        key = self.entry_key(item.data(C.Qt.UserRole))
        self.favorites.symmetric_difference_update({key})
        tmp = self.favorite_file.with_suffix('.tmp')
        tmp.write_text(json.dumps(sorted(self.favorites)))
        tmp.replace(self.favorite_file)
        self.fill_browser()

    def launch_selected(self):
        if self.console_mode:self.consoles.open();return
        item = self.list.currentItem()
        if item is None: return
        self.launch_entry(item.data(C.Qt.UserRole), media=self.mode == 'media')

    def launch_entry(self, selection, *, media=False, snapshot_slot=None):
        if self.proc is not None:
            return
        title, system, entry = selection
        self.pending_game = None if media else self.entry_key(selection)
        self.launch_title = '' if media else title
        self.pending_resume = snapshot_slot
        try:
            if media:
                self.start_external(media_command(entry), 'media')
            elif system == 'NATIVE':
                self.start_external(entry, 'native')
            elif system == 'WII':
                self.start_external(dolphin_command(entry, self.home), 'dolphin')
            else:
                create_controls(self.home, hidden=self.controls_hidden, analog=system=='N64')
                self.start_external(retro_command(entry, self.retro_config), 'retroarch')
        except (OSError, ValueError) as exc:
            self.pending_game = self.pending_resume = None
            self.launch_title = ''
            W.QMessageBox.warning(self, 'Unable to play', str(exc))

    def resolve_assistant_action(self, action, argument):
        if action == 'system_volume':
            return 'Adjusting BMO’s volume.', lambda: self.change_volume(argument)
        if action in ('pause_game', 'resume_game', 'save_game'):
            if self.game_session is None:
                return 'There’s no RetroArch game open right now.', None
            if action == 'save_game':
                return 'I’ll pause and check the save.', self.save_current_game
            if action == 'pause_game':
                return 'Pausing the game.', self.external_menu
            return 'Resuming the game.', self.resume_current_game
        if action in ('game_night', 'good_night'):
            if self.proc is not None:
                return 'Save and close your current game or media first.', None
            return ('Opening recently played games and turning on the lights.', self.game_night) if action == 'game_night' else (
                'Pausing Spotify and asking the lights to turn off. Good night.', self.good_night)
        if action == 'sleep':
            return 'Going to sleep. Tap the screen to wake me.', self.sleep_now
        if action in ('lights_all_on','lights_all_off'):
            task='home_all_on' if action=='lights_all_on' else 'home_all_off'
            return 'Checking all your lights.', lambda:self.home_controls.all_lights(task)
        if action == 'pc_app':
            return 'Sending that to your PC.', lambda: self.pc_controls.voice_command(argument)
        if action == 'pc_controls':
            return 'Opening PC controls.', lambda: self.goto(self.stack.indexOf(self.pc_controls))
        if action in ('light_on', 'light_off'):
            command = 'home_on' if action == 'light_on' else 'home_off'
            return 'Checking your light.', lambda: self.home_controls.voice_command(command, argument)
        if action == 'light_brightness':
            name, level = argument.rsplit('|', 1)
            return 'Checking your light.', lambda: self.home_controls.voice_command('home_brightness', name, int(level))
        if action == 'music':
            return self.music.assistant_command(argument)
        if action == 'music_volume':
            return self.music.assistant_command('volume', argument)
        if action == 'music_playlist':
            return self.music.assistant_command('playlist', argument)
        if self.proc is not None:
            return 'A game or player is open. Save your progress and return to BMO first.', None
        if action == 'menu':
            return 'Hello there! Here’s the menu. What are we playing today?', self.open_main_menu
        if action == 'home':
            return 'Opening Home.', self.open_home_hub
        if action == 'lights':
            return 'Opening your lights.', lambda: self.goto(self.stack.indexOf(self.home_controls))
        if action == 'camera':
            return 'Opening the camera.', lambda: self.goto(self.stack.indexOf(self.camera))
        if action == 'bedside':
            return 'Good night. Opening bedside mode.', lambda: self.goto(self.stack.indexOf(self.bedside))
        if action == 'find_phone':
            return 'Sending a Find My sound to your saved iPhone.', self.home_controls.ring_phone
        if action == 'spotify':
            return 'Opening Spotify.', lambda: self.goto(4)
        if action == 'games':
            return 'Opening the game library.', lambda: self.browse('games')
        if action == 'desktop':
            return 'Opening the Pi desktop.', self.desktop
        entries = [(entry.title, entry.system, entry) for entry in games(self.data / 'roms')]
        entries += [(title, 'NATIVE', [exe]) for title, exe in installed_native()]
        choices = matching_games('kirby super star ultra', entries) if argument == 'kirby' else []
        if not choices:
            choices = matching_games(argument, entries)
        if not choices:
            return 'I couldn’t find that game in your library. Try its full title.', None
        if len(choices) > 1:
            names = ', or '.join(title for title, _, _ in choices[:3])
            return f'Which game did you mean? I found {names}.', None
        title, _, _ = choices[0]
        if action == 'continue_game':
            return f'Checking snapshots for {title}.', lambda: self.offer_snapshot(choices[0])
        return f'Opening {title}.', lambda: self.launch_entry(choices[0])

    def change_volume(self, argument):
        sink = '@DEFAULT_AUDIO_SINK@'
        steps = {'up': '10%+', 'down': '10%-'}
        args = (['set-mute', sink, '1' if argument == 'mute' else '0'] if argument in ('mute', 'unmute')
                else ['set-volume', '-l', '1.0', sink, steps.get(argument, argument + '%')])
        proc = C.QProcess(self)
        def finished(code, _):
            proc.deleteLater()
            if code:
                self.show_voice_feedback('Volume control unavailable', 'puzzled')
        proc.finished.connect(finished)
        proc.errorOccurred.connect(lambda error: finished(-1, None) if error == C.QProcess.FailedToStart else None)
        proc.start('wpctl', args)

    def game_night(self):
        self.home_controls.all_lights('home_all_on')
        self.browse('games')
        self.open_console('recent')

    def good_night(self):
        self.music.client.send('pause')
        self.home_controls.all_lights('home_all_off')
        self.sleep_now()

    def offer_snapshot(self, selection):
        _, system, entry = selection
        available = snapshots(self.data / 'states', entry.path.stem) if system not in ('NATIVE', 'WII') else {}
        if not available:
            self.show_voice_feedback('No snapshot yet. Opening the game.', 'heard')
            self.launch_entry(selection)
            return
        slot = max(available.values())[2]
        dialog = W.QMessageBox(self)
        dialog.setWindowTitle('Continue game')
        dialog.setText(f'Use the latest saved snapshot for {selection[0]}?')
        use = dialog.addButton('Continue from snapshot', W.QMessageBox.AcceptRole)
        normal = dialog.addButton('Open without snapshot', W.QMessageBox.ActionRole)
        dialog.addButton(W.QMessageBox.Cancel)
        dialog.setDefaultButton(use)
        dialog.exec_()
        if dialog.clickedButton() is use:
            self.launch_entry(selection, snapshot_slot=slot)
        elif dialog.clickedButton() is normal:
            self.launch_entry(selection)

    def open_main_menu(self):
        if self.stack.currentWidget() is not self.home_page or not self.isVisible():
            self.goto(0)
        self.show_dock()

    def start_external(self, command, kind):
        if self.preview:
            W.QMessageBox.information(self, 'Preview', 'On the Pi this opens:\n' + ' '.join(command))
            return
        if self.proc is not None:
            return
        exe = shutil.which(command[0])
        if not exe:
            self.pending_game = self.pending_resume = None
            self.launch_title = ''
            W.QMessageBox.warning(self, 'App unavailable', command[0] + ' is not installed. Run the installer again.')
            return
        self.external_kind = kind
        self.active_rom = Path(command[-1]) if kind == 'retroarch' and '-L' in command else None
        self.closing = False
        self.proc = C.QProcess(self)
        if kind == 'retroarch' and self.active_rom is not None:
            self.game_session = GameSession(self.proc, self.home / '.config/bmo/app-output.log',
                                            self.data / 'states', self.active_rom)
        self.proc.setProgram(exe)
        self.proc.setArguments(command[1:])
        self.proc.setWorkingDirectory(str(self.home))
        self.proc.setProcessChannelMode(C.QProcess.MergedChannels)
        self.proc.setStandardOutputFile(str(self.home / '.config/bmo/app-output.log'), C.QIODevice.Append)
        self.proc.started.connect(self.wait_for_game_window)
        self.proc.finished.connect(self.external_finished)
        self.proc.errorOccurred.connect(self.external_error)
        if self.launch_title and self.pending_game:
            self.launch_origin = self.stack.currentIndex()
            title = self.launch_title
            self.launch_screen.begin(title, self.arcade.box_art(title))
            self.goto(self.stack.indexOf(self.launch_screen))
            process = self.proc
            C.QTimer.singleShot(160, lambda: process.start() if self.proc is process and not self.closing else None)
        else:
            self.proc.start()

    def wait_for_game_window(self):
        process = self.proc
        if self.launch_origin is None:
            self.external_started()
            return
        if W.QApplication.platformName() != 'xcb' or not shutil.which('xdotool'):
            C.QTimer.singleShot(900, lambda: self.finish_launch(process))
            return
        C.QTimer.singleShot(350, lambda: self.probe_game_window(process))

    def probe_game_window(self, process):
        if self.proc is not process or self.launch_origin is None or self.closing:
            return
        probe = C.QProcess(self)
        self.launch_probe = probe

        def checked(code, _):
            probe.deleteLater()
            if self.launch_probe is probe:
                self.launch_probe = None
            if self.proc is not process or self.closing:
                return
            if code == 0 and bytes(probe.readAllStandardOutput()).strip():
                if self.game_session is not None:
                    self.game_session.status(lambda _: self.finish_launch(process))
                else:
                    self.finish_launch(process)
            else:
                C.QTimer.singleShot(220, lambda: self.probe_game_window(process))

        probe.finished.connect(checked)
        probe.errorOccurred.connect(lambda error: checked(-1, None) if error == C.QProcess.FailedToStart else None)
        probe.start('xdotool', ['search', '--onlyvisible', '--pid', str(process.processId())])

    def finish_launch(self, process):
        if self.proc is process and not self.closing:
            origin, self.launch_origin = self.launch_origin, None
            if origin is not None:
                self.hide()
                self.stack.setCurrentIndex(origin)
            self.external_started()

    def cancel_launch(self):
        if self.launch_origin is None or self.proc is None or self.closing:
            return
        self.closing = True
        self.launch_screen.cancel.setEnabled(False)
        process = self.proc
        if process.state() == C.QProcess.NotRunning:
            self.external_finished(0, C.QProcess.NormalExit)
        else:
            if self.game_session is not None and process.state() == C.QProcess.Running:
                self.game_session.command('QUIT')
            else:
                process.terminate()
            C.QTimer.singleShot(4000, lambda: self.stop_timeout(process))

    def external_started(self):
        if self.pending_game:
            previous=self.history.get(self.pending_game,{})
            self.history[self.pending_game]={'last':time.time(),'plays':previous.get('plays',0)+1}
            tmp=self.history_file.with_suffix('.tmp');tmp.write_text(json.dumps(self.history),encoding='utf-8');tmp.replace(self.history_file)
            self.pending_game=None
        self.pad.enabled = False
        self.pad.game_shortcut = self.game_session is not None
        self.hide()
        self.show_voice_widget()
        self.menu_button.setVisible(self.external_kind in ('retroarch', 'media'))
        self.controls_button.setVisible(self.external_kind=='retroarch')
        self.controls_button.setText('Show buttons' if self.controls_hidden else 'Hide buttons')
        self.position_overlay()
        self.overlay.show()
        C.QTimer.singleShot(1000, self.raise_overlay)
        slot, self.pending_resume = self.pending_resume, None
        if slot is not None and self.game_session is not None:
            self.game_session.resume_snapshot(slot, lambda ok: self.show_voice_feedback(
                'Snapshot load requested' if ok else 'Snapshot could not be loaded', 'heard' if ok else 'puzzled'))

    def toggle_touch_controls(self):
        if self.proc is None or self.external_kind!='retroarch':return
        self.proc.write(b'OVERLAY_NEXT\n')
        self.controls_hidden=not self.controls_hidden
        self.controls_button.setText('Show buttons' if self.controls_hidden else 'Hide buttons')
        tmp=self.controls_pref.with_suffix('.tmp');tmp.write_text(json.dumps({'hidden':self.controls_hidden}),encoding='utf-8');tmp.replace(self.controls_pref)

    def position_overlay(self):
        self.overlay.layout().activate()
        self.overlay.setFixedWidth(self.overlay.layout().sizeHint().width())
        area = W.QApplication.primaryScreen().availableGeometry()
        self.overlay.move(area.right() - self.overlay.width() - 8, area.top() + 8)

    def toggle_overlay(self):
        self.overlay_collapsed = not self.overlay_collapsed
        self.overlay_actions.setVisible(not self.overlay_collapsed)
        self.overlay_toggle.setArrowType(C.Qt.LeftArrow if self.overlay_collapsed else C.Qt.RightArrow)
        label = 'Expand toolbar' if self.overlay_collapsed else 'Collapse toolbar'
        self.overlay_toggle.setToolTip(label)
        self.overlay_toggle.setAccessibleName(label)
        self.position_overlay()

    def raise_overlay(self):
        # Raising override-redirect windows over a modal causes repeated repaint
        # flashes on X11/VNC. Their topmost window flags already keep them visible.
        if W.QApplication.activeModalWidget() or W.QApplication.activePopupWidget():
            return
        if self.proc is not None and self.overlay.isVisible():
            self.overlay.raise_()

    def external_error(self, error):
        if error == C.QProcess.FailedToStart:
            self.external_finished(-1, C.QProcess.CrashExit)

    def external_finished(self, code, status):
        if self.proc is None: return
        proc, self.proc = self.proc, None
        self.game_session = None
        self.pad.game_shortcut = False
        self.pending_resume = None
        self.pending_game = None
        self.launch_title = ''
        origin, self.launch_origin = self.launch_origin, None
        if self.game_dialog is not None:
            self.game_dialog.reject()
        proc.deleteLater()
        was_closing = self.closing
        self.closing = False
        self.goto(0 if origin is None else origin)
        if code and not was_closing:
            W.QMessageBox.warning(self, 'App closed', 'The app exited with code ' + str(code) +
                                  '. Details: ~/.config/bmo/app-output.log')

    def request_home(self):
        if self.proc is None:
            existing = getattr(self, 'bluetooth_dialog', None)
            if existing is not None:existing.reject()
            self.goto(0)
            return
        if self.game_session is not None and self.game_session.pending is not None:
            self.show_voice_feedback('Wait for the game control to finish', 'puzzled')
            return
        self.overlay.hide()
        dialog=W.QDialog(self,C.Qt.Dialog|C.Qt.FramelessWindowHint|C.Qt.WindowStaysOnTopHint)
        dialog.setFixedSize(440,210)
        dialog.setStyleSheet('QDialog{background:#143b3d;border:2px solid #6eaa91;border-radius:22px;} QLabel{background:transparent;}')
        layout=W.QVBoxLayout(dialog);layout.setContentsMargins(28,25,28,25)
        label=W.QLabel('Return to BMO?');label.setStyleSheet('font-size:27px;font-weight:bold;');layout.addWidget(label)
        layout.addWidget(W.QLabel('Save your game before leaving.'))
        row=W.QHBoxLayout()
        stay=button('Keep playing',dialog.reject);stay.setDefault(True)
        leave=button('Home',dialog.accept,'yellow')
        row.addWidget(stay);row.addWidget(leave);layout.addLayout(row)
        center=W.QApplication.primaryScreen().geometry().center()
        dialog.move(center-C.QPoint(220,105))
        if dialog.exec_()!=W.QDialog.Accepted:
            if self.game_session is not None:
                self.resume_current_game()
            self.overlay.show();self.overlay.raise_();return
        self.closing = True
        proc = self.proc
        # Ask RetroArch to follow its normal exit path, including save-state flush.
        # The private stdin pipe avoids network control ports and focus-dependent keys.
        if self.external_kind == 'retroarch':
            proc.write(b'QUIT\n')
        else:
            proc.terminate()
        C.QTimer.singleShot(8000, lambda: self.stop_timeout(proc))

    def stop_timeout(self, proc):
        if self.proc is not proc or proc.state() == C.QProcess.NotRunning: return
        answer = W.QMessageBox.question(self.overlay, 'App is still closing',
            'Force close? Unsaved progress may be lost.', W.QMessageBox.Yes | W.QMessageBox.No,
            W.QMessageBox.No)
        if answer == W.QMessageBox.Yes: proc.kill()
        else: self.closing = False

    def external_menu(self):
        if self.proc is None: return
        if self.external_kind == 'media':
            try:
                import socket
                path = str(Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / ('bmo-mpv-' + str(os.getuid()) + '.sock'))
                with socket.socket(socket.AF_UNIX) as client:
                    client.settimeout(.5)
                    client.connect(path)
                    client.sendall(b'{"command":["cycle","pause"]}\n')
            except OSError as exc:
                W.QMessageBox.warning(self.overlay, 'Pause unavailable', str(exc))
        elif self.game_session is not None:
            if self.game_dialog is not None or self.game_session.pending is not None:
                return
            session = self.game_session
            session.set_paused(True, lambda ok: self.show_game_controls(session, ok))

    def save_current_game(self):
        session = self.game_session
        if session is None:
            return
        if session.pending is not None:
            self.show_voice_feedback('Game controls are busy', 'puzzled')
            return
        if self.game_dialog is not None:
            self.game_dialog.setEnabled(False)

        def saved(path):
            if self.game_session is not session:
                return
            message = 'Saved' if path else 'I couldn’t verify the snapshot. Keep the game open.'
            self.show_game_controls(session, paused)
            if self.game_dialog is not None:
                self.game_dialog.setEnabled(True)
                self.game_dialog.status.setText(message)
            self.show_voice_feedback(message, 'happy' if path else 'puzzled')
            self.companion.announce(message)

        def after_pause(ok):
            nonlocal paused
            paused = ok
            if self.game_session is session:
                session.save(saved)

        paused = False
        session.set_paused(True, after_pause)

    def resume_current_game(self):
        if self.game_dialog is not None and self.game_dialog.isEnabled():
            self.game_dialog.accept()
        elif self.game_session is not None:
            self.game_session.set_paused(False, self.report_resume)

    def report_resume(self, ok):
        if not ok and self.game_session is not None:
            self.show_voice_feedback('Couldn’t verify resume', 'puzzled')

    def show_game_controls(self, session, paused):
        if self.game_session is not session or self.game_dialog is not None:
            return
        flags = C.Qt.Dialog | C.Qt.WindowStaysOnTopHint
        if W.QApplication.platformName() == 'xcb':
            flags |= C.Qt.X11BypassWindowManagerHint
        dialog = W.QDialog(None, flags)
        self.game_dialog = dialog
        dialog.setWindowTitle('Game controls')
        dialog.setFixedWidth(490)
        dialog.setStyleSheet('QDialog{background:#132825;border:2px solid #54877a;} '
                             'QPushButton{text-align:center;} QLabel{background:transparent;}')
        layout = W.QVBoxLayout(dialog)
        dialog.status = W.QLabel('Game paused' if paused else 'Pause could not be verified')
        dialog.status.setStyleSheet('font-size:23px;font-weight:bold;')
        dialog.status.setWordWrap(True)
        layout.addWidget(dialog.status)
        resume = button('Resume', dialog.accept, 'yellow')
        save = button('Save snapshot', self.save_current_game)
        talk = button('Talk to BMO', self.companion.tap_to_talk)
        exit_game = button('Exit game', lambda: dialog.done(2))
        for controls in ((resume, save), (talk, exit_game)):
            row = W.QHBoxLayout()
            for control in controls:
                row.addWidget(control, 1)
            layout.addLayout(row)
        layout.addWidget(W.QLabel('Volume'))
        volume = TouchSlider(C.Qt.Horizontal)
        volume.setRange(0, 100)
        current = VoiceAudio.tool('wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@')
        try:
            volume.setValue(round(float(current.split()[1]) * 100))
        except (AttributeError, ValueError, IndexError):
            volume.setValue(50)
        volume.sliderReleased.connect(lambda: self.change_volume(str(volume.value())))
        layout.addWidget(volume)
        tools = W.QHBoxLayout()
        touch = button('Touch buttons', self.toggle_touch_controls)
        devices = button('Bluetooth', self.show_bluetooth)
        load = button('Load snapshot', self.load_current_snapshot)
        for control in (touch, devices, load):
            tools.addWidget(control)
        layout.addLayout(tools)
        dialog.controls = [resume, save, talk, exit_game, volume, touch, devices, load]
        dialog.volume = volume

        def closed(result):
            self.game_dialog = None
            dialog.deleteLater()
            if self.game_session is not session:
                return
            self.pad.enabled = False
            self.overlay.show()
            if result == 2:
                self.request_home()
            else:
                session.set_paused(False, self.report_resume)

        dialog.finished.connect(closed)
        self.overlay.hide()
        dialog.adjustSize()
        screen = W.QApplication.primaryScreen().availableGeometry()
        dialog.move(screen.center() - dialog.rect().center())
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        resume.setFocus()
        self.pad.enabled = True

    def load_current_snapshot(self):
        session = self.game_session
        dialog = self.game_dialog
        if session is None or dialog is None or session.pending is not None:
            return
        available = snapshots(session.state_root, session.rom.stem)
        if not available:
            dialog.status.setText('No manual snapshot for this game yet.')
            return
        if W.QMessageBox.question(dialog, 'Load snapshot', 'Replace the current moment with the latest snapshot?',
                                  W.QMessageBox.Yes | W.QMessageBox.No, W.QMessageBox.No) == W.QMessageBox.Yes:
            session.resume_snapshot(max(available.values())[2], lambda ok: dialog.status.setText(
                'Snapshot load requested' if ok else 'Snapshot could not be loaded')
                if self.game_dialog is dialog else None)

    def desktop(self):
        self.pad.enabled = False
        self.hide()
        self.show_voice_widget()
        self.menu_button.hide()
        self.position_overlay()
        self.overlay.show()
        self.overlay.raise_()

    def retro_settings(self):
        self.start_external(['retroarch', '--config', str(self.retro_config)], 'retroarch')

    def open_path(self, path):
        if self.preview: return
        G.QDesktopServices.openUrl(C.QUrl.fromLocalFile(str(path)))
        self.desktop()

    def open_folder(self):
        self.open_path(self.data / ('roms' if self.mode == 'games' else 'media'))

    def diagnostics(self):
        from .library import find_core
        lines = ['Display: ' + W.QApplication.platformName(), 'Library: ' + str(self.data)]
        lines += [s.upper() + ': ' + ('ready' if find_core(c) else 'core not installed') for s, (_, c) in SYSTEMS.items()]
        lines += [exe + ': ' + ('installed' if shutil.which(exe) else 'missing') for exe in ['retroarch', 'mpv', 'xdotool']]
        W.QMessageBox.information(self, 'BMO diagnostics', '\n'.join(lines))

    def power(self):
        box = W.QMessageBox(self)
        box.setWindowTitle('See you soon')
        box.setText('Save your work before shutting down.')
        off = box.addButton('Shut down', W.QMessageBox.DestructiveRole)
        restart = box.addButton('Restart', W.QMessageBox.ActionRole)
        box.addButton('Cancel', W.QMessageBox.RejectRole)
        box.exec_()
        if self.preview: return
        if box.clickedButton() == off: C.QProcess.startDetached('systemctl', ['poweroff'])
        elif box.clickedButton() == restart: C.QProcess.startDetached('systemctl', ['reboot'])

    def pad_key(self, key):
        if self.stack.currentWidget() is self.launch_screen:
            if key == C.Qt.Key_Escape:
                self.cancel_launch()
            return
        if hasattr(self, 'sleep_page') and self.stack.currentWidget() is self.sleep_page:
            self.wake_from_sleep()
            return
        modal = W.QApplication.activeModalWidget()
        active = W.QApplication.activeWindow()
        auxiliary = modal or (active if isinstance(active, W.QDialog) and active is not self.game_dialog else None)
        dialog = self.game_dialog
        if dialog is not None and auxiliary is None:
            if not dialog.isEnabled():
                return
            if key == C.Qt.Key_F8:
                self.companion.tap_to_talk()
            elif key == C.Qt.Key_Escape:
                dialog.accept()
            elif key in PadPoller.directions:
                focused = W.QApplication.focusWidget()
                if focused is dialog.volume and key in (C.Qt.Key_Left, C.Qt.Key_Right):
                    dialog.volume.setValue(dialog.volume.value() + (10 if key == C.Qt.Key_Right else -10))
                    self.change_volume(str(dialog.volume.value()))
                else:
                    controls = dialog.controls
                    index = controls.index(focused) if focused in controls else 0
                    offset = -1 if key in (C.Qt.Key_Up, C.Qt.Key_Left) else 1
                    controls[(index + offset) % len(controls)].setFocus()
            elif key == C.Qt.Key_Return:
                focused = W.QApplication.focusWidget()
                if focused in dialog.controls and isinstance(focused, W.QPushButton):
                    focused.click()
            return
        if key == C.Qt.Key_F8:
            if self.game_session is not None:
                self.external_menu()
            elif self.proc is None and self.isVisible():
                self.companion.tap_to_talk()
            return
        if self.stack.currentWidget() is self.home_page and self.dock.isVisible() and key in PadPoller.directions:
            self.keyPressEvent(G.QKeyEvent(C.QEvent.KeyPress, key, C.Qt.NoModifier))
            return
        if auxiliary is not None and key == C.Qt.Key_Escape:
            auxiliary.reject()
            return
        surface = auxiliary or self.stack.currentWidget()
        controller_pages = (self.home_hub, self.home_controls, self.camera, self.pc_controls, self.settings,
                            self.music, self.companion, self.bedside)
        if ((auxiliary is not None or self.isVisible()) and (surface in controller_pages or auxiliary is not None)
                and key in PadPoller.directions and move_focus(surface, key)):
            return
        target = W.QApplication.focusWidget() or self
        if key == C.Qt.Key_Return and isinstance(target, W.QComboBox) and not target.view().isVisible():
            target.showPopup()
            return
        if key == C.Qt.Key_Return and isinstance(target, W.QAbstractButton):
            target.click()
            return
        W.QApplication.sendEvent(target, G.QKeyEvent(C.QEvent.KeyPress, key, C.Qt.NoModifier))
        W.QApplication.sendEvent(target, G.QKeyEvent(C.QEvent.KeyRelease, key, C.Qt.NoModifier))

    def keyPressEvent(self, event):
        key = event.key()
        if self.stack.currentWidget() is self.launch_screen:
            if key == C.Qt.Key_Escape:
                self.cancel_launch()
            return
        if self.stack.currentIndex() == 0 and not self.dock.isVisible() and key in (C.Qt.Key_Return,C.Qt.Key_Enter,C.Qt.Key_Space):
            self.toggle_dock()
        elif key == C.Qt.Key_Escape:
              if self.stack.currentIndex()==1:self.browser_back()
              elif self.stack.currentWidget() is self.companion:self.close_assistant()
              elif self.stack.currentWidget() in (self.home_controls, self.camera, self.bedside, self.pc_controls):
                  self.open_home_hub()
              else:self.goto(0)
        elif self.stack.currentIndex() == 0 and self.dock.isVisible() and key in PadPoller.directions:
            focused = W.QApplication.focusWidget()
            index = self.home_buttons.index(focused) if focused in self.home_buttons else 0
            delta = {C.Qt.Key_Left:-1, C.Qt.Key_Right:1, C.Qt.Key_Up:-3, C.Qt.Key_Down:3}[key]
            self.home_buttons[(index + delta) % len(self.home_buttons)].setFocus()
            self.dock_timeout.start(20000)
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        # Closing the launcher leaves a return button; Quit is not a mode switch.
        event.ignore()
        self.desktop()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--home')
    parser.add_argument('--screenshot')
    parser.add_argument('--resume-game', help=argparse.SUPPRESS)
    parser.add_argument('--mode',choices=['home','menu','games','spotify','settings','ask','pc','house','lights','camera','bedside','aidot','desktop','bluetooth','sleep'],default='home')
    args = parser.parse_args()
    app = W.QApplication(sys.argv[:1])
    app.setApplicationName('bmo-home')
    app.setQuitOnLastWindowClosed(False)
    app.setStyle('Fusion')
    if os.name == 'nt':
        # Windows offscreen Qt has no automatic font discovery.
        for font in ('arial.ttf', 'arialbd.ttf'):
            G.QFontDatabase.addApplicationFont(str(Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / font))
        app.setStyleSheet(STYLE.replace('DejaVu Sans', 'Arial'))
    else:
        app.setStyleSheet(STYLE)
    # One launcher per desktop login. A second launch asks the existing one Home.
    server = N.QLocalServer()
    server.setSocketOptions(N.QLocalServer.UserAccessOption)
    name = 'bmo-home-' + os.environ.get('USER', os.environ.get('USERNAME', 'user'))
    if not args.preview:
        client = N.QLocalSocket()
        client.connectToServer(name)
        if client.waitForConnected(300):
            client.write(args.mode.encode('ascii'))
            client.waitForBytesWritten(300)
            return 0
        N.QLocalServer.removeServer(name)
        if not server.listen(name):
            raise RuntimeError(server.errorString())
    window = Launcher(args.home, args.preview)
    # SDL's joystick initialization installs a SIGTERM handler. Restore a Qt-aware
    # handler so an update can stop this launcher without killing an orphan window.
    signal.signal(signal.SIGTERM,lambda *_:app.quit())
    def show_mode(mode):
        if mode=='sleep':window.sleep_now()
        elif mode=='games':window.browse('games')
        elif mode=='spotify':window.goto(4)
        elif mode=='settings':window.goto(3)
        elif mode=='bluetooth':
            window.goto(3)
            C.QTimer.singleShot(100, window.show_bluetooth)
        elif mode=='ask' and window.proc is None:window.goto(5)
        elif mode=='pc' and window.proc is None:window.goto(window.stack.indexOf(window.pc_controls))
        elif mode == 'house' and window.proc is None:window.open_home_hub()
        elif mode == 'camera' and window.proc is None:window.goto(window.stack.indexOf(window.camera))
        elif mode in ('lights', 'aidot') and window.proc is None:
            window.goto(window.stack.indexOf(window.home_controls))
            if mode == 'aidot':
                C.QTimer.singleShot(500, window.home_controls.pair)
        elif mode == 'bedside' and window.proc is None:window.goto(window.stack.indexOf(window.bedside))
        elif mode == 'desktop' and window.proc is None:window.desktop()
        elif mode=='menu':window.goto(0);window.toggle_dock()
        else:window.request_home()
    def incoming():
        conn = server.nextPendingConnection()
        def received():
            show_mode(bytes(conn.readAll()).decode('ascii',errors='ignore'))
            conn.disconnectFromServer()
        conn.readyRead.connect(received)
        if conn.bytesAvailable():received()
    server.newConnection.connect(incoming)
    if args.mode!='home':show_mode(args.mode)
    if args.resume_game:
        def restore_game():
            entry = next((entry for entry in games(window.data / 'roms')
                          if str(entry.path) == args.resume_game), None)
            if entry is None:return
            window.start_external(retro_command(entry, window.retro_config), 'retroarch')
            process = window.proc
            C.QTimer.singleShot(5000, lambda: process.write(b'LOAD_STATE\n')
                               if window.proc is process and process.state() == C.QProcess.Running else None)
        C.QTimer.singleShot(500, restore_game)
    if args.screenshot:
        def capture():
            window.grab().save(args.screenshot)
            app.quit()
        C.QTimer.singleShot(700, capture)
    return app.exec_()

if __name__ == '__main__':
    sys.exit(main())
