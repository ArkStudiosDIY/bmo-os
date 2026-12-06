"""Animated horizontal hardware carousel for the BMO arcade."""
from PyQt5 import QtCore as C,QtGui as G,QtWidgets as W
from .touch import TouchSwipeSurface
from .arcade_design import text,hardware,backdrop
SYSTEMS = [
    ('gba', 'Game Boy Advance', 'Nintendo', '#a6a0ef', 'GBA'),
    ('nds', 'Nintendo DS', 'Nintendo', '#a8ced7', 'DS'),
    ('n64', 'Nintendo 64', 'Nintendo', '#dfba75', 'N64'),
    ('wii', 'Nintendo Wii', 'Nintendo', '#a7d9e6', 'Wii'),
    ('psx', 'PlayStation', 'Sony', '#a3b9d7', 'PS1'),
    ('psp', 'PlayStation Portable', 'Sony', '#b0c6db', 'PSP'),
    ('gb', 'Game Boy', 'Nintendo', '#c6d194', 'GB'),
    ('gbc', 'Game Boy Color', 'Nintendo', '#deb0d2', 'GBC'),
    ('nes', 'Nintendo Entertainment System', 'Nintendo', '#e1afa3', 'NES'),
    ('snes', 'Super Nintendo', 'Nintendo', '#bdb0e7', 'SNES'),
    ('megadrive', 'Mega Drive', 'Sega', '#9fbedc', 'MD'),
    ('native', 'Desktop Arcade', 'Collection', '#d6c195', 'PC'),
    ('all', 'All games', 'Collection', '#b9cba7', 'ALL'),
    ('recent', 'Recently played', 'Collection', '#b8c2d2', 'REC'),
    ('favorites', 'Favorites', 'Collection', '#d8bd87', '★'),
]

class ConsoleShelf(TouchSwipeSurface,W.QWidget):
    selected=C.pyqtSignal(str)
    activated=C.pyqtSignal(str)
    def __init__(self,parent=None):
        super().__init__(parent)
        self.index=0;self._position=0.;self.systems=list(SYSTEMS);self.counts={};self.covers={};self._press=None;self.hitboxes=[]
        self.setMinimumHeight(320);self.setFocusPolicy(C.Qt.StrongFocus)
        self.setAccessibleName('Console carousel. Swipe left or right, then tap the selected console.')
        self.animation=C.QPropertyAnimation(self,b'position',self)
        self.animation.setDuration(260);self.animation.setEasingCurve(C.QEasingCurve.OutCubic)
    @C.pyqtProperty(float)
    def position(self):return self._position
    @position.setter
    def position(self,value):self._position=value;self.update()
    def set_counts(self,counts,covers=None):
        selected=self.systems[self.index][0]
        self.counts=counts;self.covers=covers or {}
        self.systems=[item for item in SYSTEMS if counts.get(item[0],0) or item[0] in ('all','recent','favorites')]
        self.index=next((i for i,item in enumerate(self.systems) if item[0]==selected),0)
        self.animation.stop();self.position=float(self.index)
    def choose(self,index):
        self.index=index%len(self.systems)
        self.animation.stop();self.animation.setStartValue(self.position);self.animation.setEndValue(float(self.index));self.animation.start()
        self.selected.emit(self.systems[self.index][0])
    def move(self,delta):self.choose(self.index+delta)
    def open(self):self.activated.emit(self.systems[self.index][0])
    def keyPressEvent(self,event):
        if event.key() in (C.Qt.Key_Left,C.Qt.Key_Up):self.move(-1)
        elif event.key() in (C.Qt.Key_Right,C.Qt.Key_Down):self.move(1)
        elif event.key() in (C.Qt.Key_Return,C.Qt.Key_Enter,C.Qt.Key_Space):self.open()
        else:super().keyPressEvent(event)
    def mousePressEvent(self,event):self._press=event.pos()
    def mouseReleaseEvent(self,event):
        if self._press is None:return
        delta=event.pos()-self._press;self._press=None
        axis=delta.x() if abs(delta.x())>=abs(delta.y()) else delta.y()
        if abs(axis)>36:self.move(-1 if axis>0 else 1);return
        for rect,index in reversed(self.hitboxes):
            if rect.contains(event.pos()):
                if index==self.index:self.open()
                else:self.choose(index)
                return
    def wheelEvent(self,event):
        delta=event.angleDelta().y() or event.angleDelta().x()
        if delta:self.move(-1 if delta>0 else 1)
    def paintEvent(self,event):
        p=G.QPainter(self);p.setRenderHints(G.QPainter.Antialiasing|G.QPainter.SmoothPixmapTransform)
        w,h=self.width(),self.height();active=self.systems[self.index]
        backdrop(p,self.rect(),active[3]);self.hitboxes=[]
        text(p,C.QRectF(22,5,w-44,22),'CHOOSE YOUR CONSOLE',12,'#9baabb',True)
        card_w=w*.79;card_h=h-102;gap=22
        order=sorted(range(len(self.systems)),key=lambda i:abs(i-self.position),reverse=True)
        for i in order:
            offset=i-self.position;x=(w-card_w)/2+offset*(card_w+gap)
            if x+card_w<0 or x>w:continue
            key,name,maker,color,short=self.systems[i]
            rect=C.QRectF(x,38,card_w,card_h);self.hitboxes.append((rect,i))
            p.setOpacity(max(.35,1-abs(offset)*.45))
            gradient=G.QLinearGradient(rect.topLeft(),rect.bottomRight())
            gradient.setColorAt(0,G.QColor(color).darker(360));gradient.setColorAt(1,G.QColor('#1b2130'))
            p.setBrush(gradient);p.setPen(G.QPen(G.QColor(color if i==self.index else '#394052'),1.5))
            p.drawRoundedRect(rect,22,22)
            p.setPen(C.Qt.NoPen);p.setBrush(G.QColor(color));p.drawRoundedRect(C.QRectF(x+27,64,36,4),2,2)
            text(p,C.QRectF(x+28,83,card_w*.48,24),maker.upper(),13,color,True)
            title={'nes':'Nintendo NES','snes':'Super Nintendo','psp':'PlayStation\nPortable','gba':'Game Boy\nAdvance','nds':'Nintendo DS','n64':'Nintendo 64'}.get(key,name)
            text(p,C.QRectF(x+26,115,card_w*.47,card_h-130),title,37 if len(name)<26 else 32,'#f7f4ec',True,wrap=True)
            hardware(p,C.QRectF(x+card_w*.49,57,card_w*.48,card_h-50),key,color)
            count=self.counts.get(key,0)
            text(p,C.QRectF(x+28,rect.bottom()-42,card_w-56,25),f'{count:02} GAMES  /  OPEN COLLECTION',12,color,True)
            p.setOpacity(1)
        radius=3;step=min(18,(w-70)/max(1,len(self.systems)))
        left=w/2-(len(self.systems)-1)*step/2
        for i in range(len(self.systems)):
            p.setPen(C.Qt.NoPen);p.setBrush(G.QColor(active[3] if i==self.index else '#414959'))
            p.drawEllipse(C.QPointF(left+i*step,h-29),radius+2 if i==self.index else radius,radius)
        text(p,C.QRectF(22,h-44,130,26),f'{self.index+1:02} / {len(self.systems):02}',12,'#a2adbb')
        text(p,C.QRectF(w-222,h-44,200,26),'SWIPE TO EXPLORE',11,'#8c9baa',align=C.Qt.AlignRight)
