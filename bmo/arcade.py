"""Animated cover carousel rendered natively for the Pi touchscreen."""
from pathlib import Path
import math
import time
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W

def art_key(title):
    return ''.join(c.lower() if c.isalnum() else '-' for c in title).strip('-')

class ArcadeCarousel(W.QWidget):
    selected = C.pyqtSignal(int)
    activated = C.pyqtSignal(int)
    def __init__(self, artwork, parent=None):
        super().__init__(parent)
        self.artwork=Path(artwork)
        self.entries=[]
        self.index=0
        self._position=0.0
        self._images={}
        self._press=None
        self.setFocusPolicy(C.Qt.StrongFocus)
        self.setMinimumHeight(300)
        self.animation=C.QPropertyAnimation(self,b'position',self)
        self.animation.setDuration(240)
        self.animation.setEasingCurve(C.QEasingCurve.OutCubic)
        self.timer=C.QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(50)

    def animate(self):
        if self.isVisible():self.update()

    @C.pyqtProperty(float)
    def position(self):return self._position
    @position.setter
    def position(self,value):self._position=value;self.update()

    def set_entries(self,entries):
        self.entries=list(entries)
        self.index=min(self.index,max(0,len(entries)-1))
        self.position=float(self.index)
        self.selected.emit(self.index)
        self.update()

    def choose(self,index):
        if not self.entries:return
        self.index=max(0,min(len(self.entries)-1,index))
        self.animation.stop()
        self.animation.setStartValue(self.position)
        self.animation.setEndValue(float(self.index))
        self.animation.start()
        self.selected.emit(self.index)

    def move(self,delta):
        if self.entries:self.choose((self.index+delta)%len(self.entries))

    def keyPressEvent(self,event):
        if event.key() in (C.Qt.Key_Left,C.Qt.Key_Up):self.move(-1)
        elif event.key() in (C.Qt.Key_Right,C.Qt.Key_Down):self.move(1)
        elif event.key() in (C.Qt.Key_Return,C.Qt.Key_Enter,C.Qt.Key_Space):
            if self.entries:self.activated.emit(self.index)
        else:super().keyPressEvent(event)

    def mousePressEvent(self,event):self._press=event.pos()
    def mouseReleaseEvent(self,event):
        if self._press is None:return
        dx=event.x()-self._press.x()
        self._press=None
        if abs(dx)>45:self.move(-1 if dx>0 else 1);return
        center=self.width()/2
        if event.x()<center-155:self.move(-1)
        elif event.x()>center+155:self.move(1)
        elif self.entries:self.activated.emit(self.index)

    def wheelEvent(self,event):self.move(-1 if event.angleDelta().y()>0 else 1)

    def image(self,title):
        if title not in self._images:
            p=self.artwork/(art_key(title)+'.png')
            self._images[title]=G.QPixmap(str(p)) if p.exists() else G.QPixmap()
        return self._images[title]

    def paintEvent(self,event):
        p=G.QPainter(self);p.setRenderHint(G.QPainter.Antialiasing)
        w,h=self.width(),self.height()
        bg=G.QLinearGradient(0,0,0,h);bg.setColorAt(0,G.QColor('#101c30'));bg.setColorAt(1,G.QColor('#070e1c'))
        p.fillRect(self.rect(),bg)
        now=time.monotonic()
        for i in range(24):
            x=(i*149+73)%max(w,1);y=(i*67+19)%max(h,1)
            color=G.QColor('#a7e5e2');color.setAlpha(int(22+18*math.sin(now*.7+i)))
            p.setPen(color);p.drawPoint(x,y)
        p.setPen(G.QPen(G.QColor('#17374b'),1))
        for x in range(-w,w*2,100):p.drawLine(w//2,h//2,x,h)
        for i in range(6):
            y=int(h*.61+(i/5)**2*h*.39);p.drawLine(0,y,w,y)
        if not self.entries:
            p.setPen(G.QColor('#95b7c2'));p.setFont(G.QFont('DejaVu Sans',22))
            p.drawText(self.rect(),C.Qt.AlignCenter,'No games in this collection')
            return
        visible=sorted(range(len(self.entries)),key=lambda i:abs(i-self.position),reverse=True)
        for i in visible:
            distance=i-self.position
            if abs(distance)>2.4:continue
            scale=max(.70,1-abs(distance)*.19)
            cw=min(324,w*.33)*scale;ch=min(382,h*.92)*scale
            cx=w/2+distance*min(292,w*.29)
            cy=h*.49+abs(distance)*17
            rect=C.QRectF(cx-cw/2,cy-ch/2,cw,ch)
            p.save();p.setOpacity(max(.25,1-abs(distance)*.31))
            self.draw_card(p,rect,self.entries[i],abs(distance)<.1,now)
            p.restore()

    def draw_card(self,p,r,entry,active,now):
        title,system,_=entry
        themes=[('#4934a4','#e7b6ff'),('#046b79','#90f5d5'),('#a9374b','#ffddb0'),('#235f9e','#a0ddff')]
        low=title.lower()
        n=2 if 'kart' in low else 0 if 'platinum' in low or 'pok' in low else sum(map(ord,title))%4
        base,accent=themes[n]
        shadow=r.translated(0,10);p.setPen(C.Qt.NoPen);p.setBrush(G.QColor(0,0,0,110));p.drawRoundedRect(shadow,22,22)
        p.setBrush(G.QColor(base));p.setPen(G.QPen(G.QColor(accent if active else '#425775'),3 if active else 1));p.drawRoundedRect(r,22,22)
        p.save();clip=G.QPainterPath();clip.addRoundedRect(r,21,21);p.setClipPath(clip)
        p.setPen(G.QPen(G.QColor(255,255,255,15),2))
        for i in range(9):
            x=r.left()-70+i*64;p.drawLine(C.QPointF(x,r.bottom()),C.QPointF(x+170,r.top()))
        glow=G.QRadialGradient(r.center().x(),r.top()+r.height()*.4,r.width()*.65)
        glow.setColorAt(0,G.QColor(accent));glow.setColorAt(1,G.QColor(255,255,255,0))
        p.setOpacity(.2);p.fillRect(r,glow);p.setOpacity(1)
        badge=C.QRectF(r.left()+20,r.top()+17,r.width()-40,23)
        p.setPen(G.QColor('#f4f0ff'));font=G.QFont('DejaVu Sans',10);font.setLetterSpacing(G.QFont.AbsoluteSpacing,2);font.setBold(True);p.setFont(font)
        names={'NDS':'NINTENDO DS','NATIVE':'ARCADE','GB':'GAME BOY','GBC':'GAME BOY COLOR','NES':'NINTENDO'}
        p.drawText(badge,C.Qt.AlignLeft|C.Qt.AlignVCenter,names.get(system,system))
        image=self.image(title)
        art=C.QRectF(r.left()+35,r.top()+65,r.width()-70,r.height()*.49)
        if not image.isNull():
            scaled=image.scaled(int(art.width()),int(art.height()),C.Qt.KeepAspectRatio,C.Qt.FastTransformation)
            p.drawPixmap(int(art.center().x()-scaled.width()/2),int(art.center().y()-scaled.height()/2),scaled)
        else:
            # Original geometric arcade mark, also a useful fallback for user-added ROMs.
            cx,cy=art.center().x(),art.center().y();size=art.width()*.30
            p.setPen(G.QPen(G.QColor(accent),5));p.setBrush(G.QColor(255,255,255,25))
            p.drawRoundedRect(C.QRectF(cx-size*1.25,cy-size*.65,size*2.5,size*1.3),18,18)
            p.drawLine(C.QPointF(cx-size*.8,cy),C.QPointF(cx-size*.2,cy));p.drawLine(C.QPointF(cx-size*.5,cy-size*.3),C.QPointF(cx-size*.5,cy+size*.3))
            p.setBrush(G.QColor(accent));p.setPen(C.Qt.NoPen);p.drawEllipse(C.QPointF(cx+size*.65,cy-size*.15),8,8);p.drawEllipse(C.QPointF(cx+size*.25,cy+size*.2),8,8)
        footer=C.QRectF(r.left(),r.bottom()-r.height()*.30,r.width(),r.height()*.3)
        gradient=G.QLinearGradient(0,footer.top(),0,r.bottom());gradient.setColorAt(0,G.QColor(6,12,24,0));gradient.setColorAt(1,G.QColor(6,12,24,240));p.fillRect(footer,gradient)
        p.setPen(G.QColor('#fff8ec'));p.setFont(G.QFont('DejaVu Sans',20 if active else 17,G.QFont.Bold))
        text=C.QRectF(r.left()+22,r.bottom()-101,r.width()-44,78)
        p.drawText(text,C.Qt.AlignLeft|C.Qt.AlignBottom|C.Qt.TextWordWrap,title.replace('Pokemon','Pokémon'))
        p.restore()
        if active:
            p.setPen(G.QPen(G.QColor(accent),3));p.setBrush(C.Qt.NoBrush);p.drawRoundedRect(r,22,22)
