"""Native cinematic game feature and directly selectable cartridge shelf."""
from pathlib import Path
from PyQt5 import QtCore as C,QtGui as G,QtWidgets as W
from .touch import TouchSwipeSurface
from .catalog import details,SYSTEM_NAMES
from .arcade import art_key
from .arcade_design import text as arcade_text,backdrop

class GameRoom(TouchSwipeSurface, W.QWidget):
    selected=C.pyqtSignal(int)
    activated=C.pyqtSignal(int)
    def __init__(self,artwork,parent=None):
        super().__init__(parent)
        self.artwork=Path(artwork);self.entries=[];self.index=0;self._position=0.;self._images={};self._press=None;self.hitboxes=[]
        self.setFocusPolicy(C.Qt.StrongFocus);self.setMinimumHeight(280)
        self.animation=C.QPropertyAnimation(self,b'position',self);self.animation.setDuration(260);self.animation.setEasingCurve(C.QEasingCurve.OutCubic)
    @C.pyqtProperty(float)
    def position(self):return self._position
    @position.setter
    def position(self,value):self._position=value;self.update()
    def set_entries(self,entries):
        self.entries=list(entries);self.index=min(self.index,max(0,len(entries)-1));self._images.clear()
        self.position=float(self.index);self.selected.emit(self.index);self.update()
    def choose(self,index):
        if not self.entries:return
        self.index=max(0,min(len(self.entries)-1,index));self.animation.stop();self.animation.setStartValue(self.position);self.animation.setEndValue(float(self.index));self.animation.start();self.selected.emit(self.index)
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
        dx=event.x()-self._press.x();self._press=None
        if abs(dx)>45:self.move(-1 if dx>0 else 1);return
        for rect,index in reversed(self.hitboxes):
            if rect.contains(event.pos()):
                if index==self.index:self.activated.emit(index)
                else:self.choose(index)
                return
        if self.entries and event.y()<self.height()*.68:self.activated.emit(self.index)
    def wheelEvent(self,event):self.move(-1 if event.angleDelta().y()>0 else 1)
    def image(self,title,scene=False):
        key=(title,scene)
        if key not in self._images:
            path=self.artwork/(art_key(title)+('-scene' if scene else '')+'.png')
            self._images[key]=G.QPixmap(str(path)) if path.exists() else G.QPixmap()
        return self._images[key]
    def box_art(self, title):
        key = (title, 'box')
        if key not in self._images:
            path = self.artwork / (art_key(title) + '-box.png')
            self._images[key] = G.QPixmap(str(path)) if path.exists() else G.QPixmap()
        return self._images[key]
    def text(self,p,rect,text,size=16,color='#f4f0df',bold=False,wrap=False):
        p.setPen(G.QColor(color));p.setFont(G.QFont('DejaVu Sans',size,G.QFont.Bold if bold else G.QFont.Normal))
        p.drawText(rect,C.Qt.AlignLeft|C.Qt.AlignVCenter|(C.Qt.TextWordWrap if wrap else 0),text)
    def picture(self,p,rect,image,fill=True,radius=16):
        if image.isNull():return
        p.save();clip=G.QPainterPath();clip.addRoundedRect(rect,radius,radius);p.setClipPath(clip)
        scaled=image.scaled(max(1,int(rect.width())),max(1,int(rect.height())),C.Qt.KeepAspectRatioByExpanding if fill else C.Qt.KeepAspectRatio,C.Qt.SmoothTransformation)
        p.drawPixmap(int(rect.center().x()-scaled.width()/2),int(rect.center().y()-scaled.height()/2),scaled);p.restore()
    def paintEvent(self,event):
        p=G.QPainter(self);p.setRenderHints(G.QPainter.Antialiasing|G.QPainter.SmoothPixmapTransform)
        w,h=self.width(),self.height();self.hitboxes=[]
        if not self.entries:
            backdrop(p,self.rect(),'#aec2dc')
            arcade_text(p,C.QRectF(24,0,w-48,h),'No games here yet',25,'#b8c4d2',align=C.Qt.AlignCenter)
            return
        title,system,_=self.entries[self.index];meta=details(title);accent=meta['accent']
        backdrop(p,self.rect(),accent)
        arcade_text(p,C.QRectF(22,5,w-44,22),SYSTEM_NAMES.get(system,system),12,accent,True)
        name=meta['name']+(' · '+meta['subtitle'] if meta['subtitle'] else '')
        arcade_text(p,C.QRectF(22,31,w-44,40),name,30,'#faf6ed',True,align=C.Qt.AlignCenter)
        available=h-139;cover_h=min(302,available);cover_w=cover_h*.72
        top=77+(available-cover_h)/2;spacing=cover_w*.89
        order=sorted(range(len(self.entries)),key=lambda i:abs(i-self.position),reverse=True)
        for i in order:
            distance=i-self.position
            if abs(distance)>3.1:continue
            factor=max(.68,1-abs(distance)*.115)
            cw,ch=cover_w*factor,cover_h*factor
            center=C.QPointF(w/2+distance*spacing,top+cover_h/2)
            rect=C.QRectF(center.x()-cw/2,center.y()-ch/2,cw,ch)
            if rect.right()<0 or rect.left()>w:continue
            self.hitboxes.append((rect,i))
            p.save();p.setOpacity(max(.22,1-abs(distance)*.3))
            p.translate(center);p.rotate(max(-9,min(9,distance*4)))
            local=C.QRectF(-cw/2,-ch/2,cw,ch)
            p.setPen(C.Qt.NoPen);p.setBrush(G.QColor(0,0,0,135));p.drawRoundedRect(local.translated(0,10),10,10)
            p.setBrush(G.QColor('#202a3a'));p.setPen(G.QPen(G.QColor(accent if i==self.index else '#47515f'),3 if i==self.index else 1))
            p.drawRoundedRect(local,10,10)
            image=self.box_art(self.entries[i][0])
            if image.isNull():image=self.image(self.entries[i][0])
            if not image.isNull():
                self.picture(p,local.adjusted(5,5,-5,-5),image,False,6)
            else:
                fallback=details(self.entries[i][0])
                p.fillRect(local.adjusted(6,6,-6,-6),G.QColor(fallback['base']))
                arcade_text(p,local.adjusted(15,18,-15,-18),fallback['name'],22,fallback['accent'],True,C.Qt.AlignCenter,True)
            p.restore()
        arcade_text(p,C.QRectF(24,h-50,w-48,23),meta['genre'],13,'#abb7c4',align=C.Qt.AlignCenter)
        arcade_text(p,C.QRectF(24,h-25,w-48,22),f'{self.index+1:02}  /  {len(self.entries):02}',12,accent,align=C.Qt.AlignCenter)
