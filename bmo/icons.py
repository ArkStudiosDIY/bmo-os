"""Small vector marks; independent of system symbol fonts."""
import math
from PyQt5 import QtCore as C,QtGui as G

def icon(name,color='#dff0d4',size=40):
    pix=G.QPixmap(size,size);pix.fill(C.Qt.transparent)
    p=G.QPainter(pix);p.setRenderHint(G.QPainter.Antialiasing);p.setWindow(0,0,40,40)
    p.setPen(G.QPen(G.QColor(color),2.8,C.Qt.SolidLine,C.Qt.RoundCap,C.Qt.RoundJoin));p.setBrush(C.Qt.NoBrush)
    if name=='home':
        p.drawPolyline(G.QPolygonF([C.QPointF(4,19),C.QPointF(20,5),C.QPointF(36,19)]))
        p.drawPolyline(G.QPolygonF([C.QPointF(9,18),C.QPointF(9,35),C.QPointF(17,35),C.QPointF(17,25),C.QPointF(24,25),C.QPointF(24,35),C.QPointF(31,35),C.QPointF(31,18)]))
    elif name=='games':
        p.drawRoundedRect(C.QRectF(3,10,34,22),8,8);p.drawLine(10,21,19,21);p.drawLine(14,16,14,26);p.drawEllipse(C.QPointF(27,18),1.8,1.8);p.drawEllipse(C.QPointF(31,24),1.8,1.8)
    elif name=='music':
        p.drawEllipse(C.QPointF(20,20),16,16)
        for y,width in [(15,22),(21,18),(27,13)]:
            path=G.QPainterPath(C.QPointF(20-width/2,y));path.quadTo(20,y-5,20+width/2,y);p.drawPath(path)
    elif name=='desktop':
        p.drawRoundedRect(C.QRectF(4,6,32,23),3,3);p.drawLine(20,29,20,35);p.drawLine(12,35,28,35)
    elif name=='light':
        p.drawEllipse(C.QRectF(11, 5, 18, 18))
        p.drawLine(16, 24, 16, 29);p.drawLine(24, 24, 24, 29)
        p.drawLine(16, 29, 24, 29);p.drawLine(18, 34, 22, 34)
    elif name=='phone':
        p.drawRoundedRect(C.QRectF(10, 3, 20, 34), 5, 5)
        p.drawLine(17, 31, 23, 31)
    elif name=='camera':
        p.drawRoundedRect(C.QRectF(4, 11, 32, 23), 5, 5)
        p.drawLine(14, 7, 25, 7)
        p.drawEllipse(C.QPointF(20, 22), 7, 7)
    elif name=='moon':
        p.drawArc(5, 5, 30, 30, 65 * 16, 260 * 16)
        path=G.QPainterPath(C.QPointF(26, 6));path.quadTo(13, 25, 33, 29);p.drawPath(path)
    elif name=='chat':
        p.drawRoundedRect(C.QRectF(5,7,30,23),7,7)
        p.drawPolyline(G.QPolygonF([C.QPointF(10,30),C.QPointF(10,36),C.QPointF(18,30)]))
        p.drawLine(13,15,27,15)
        p.drawLine(13,22,23,22)
    elif name=='mic':
        p.drawRoundedRect(C.QRectF(15,5,10,21),5,5)
        p.drawArc(10,12,20,20,180*16,180*16)
        p.drawLine(20,32,20,37)
        p.drawLine(14,37,26,37)
    elif name=='expand':
        p.drawLine(12,28,28,12)
        p.drawPolyline(G.QPolygonF([C.QPointF(17,12),C.QPointF(28,12),C.QPointF(28,23)]))
    elif name=='assistant':
        p.drawRoundedRect(C.QRectF(5,11,30,22),7,7)
        p.drawEllipse(C.QPointF(15,22),1.5,1.5);p.drawEllipse(C.QPointF(25,22),1.5,1.5)
        p.drawLine(20,11,20,5)
    elif name=='web':
        p.drawEllipse(C.QRectF(5,5,30,30))
        p.drawEllipse(C.QRectF(13,5,14,30))
        p.drawLine(6,20,34,20)
    elif name=='folder':
        p.drawPolyline(G.QPolygonF([C.QPointF(5,31),C.QPointF(5,9),C.QPointF(16,9),
                                    C.QPointF(21,14),C.QPointF(35,14),C.QPointF(35,31),C.QPointF(5,31)]))
    elif name=='calculator':
        p.drawRoundedRect(C.QRectF(9,4,22,32),4,4)
        p.drawLine(14,12,26,12)
        for x in (15,25):
            for y in (21,28):
                p.drawPoint(x,y)
    elif name=='settings':
        p.drawEllipse(C.QPointF(20,20),10,10);p.drawEllipse(C.QPointF(20,20),3,3)
        for i in range(8):
            t=i*math.pi/4;p.drawLine(C.QPointF(20+11*math.cos(t),20+11*math.sin(t)),C.QPointF(20+16*math.cos(t),20+16*math.sin(t)))
    elif name=='star':
        points=[]
        for i in range(10):
            t=i*math.pi/5-math.pi/2;r=15 if i%2==0 else 7
            points.append(C.QPointF(20+r*math.cos(t),20+r*math.sin(t)))
        p.drawPolygon(G.QPolygonF(points))
    elif name=='refresh':
        p.drawArc(7,7,26,26,40*16,285*16);p.drawPolyline(G.QPolygonF([C.QPointF(30,4),C.QPointF(34,14),C.QPointF(24,14)]))
    elif name=='play':
        p.setBrush(G.QColor(color));p.drawPolygon(G.QPolygonF([C.QPointF(13,7),C.QPointF(32,20),C.QPointF(13,33)]))
    elif name=='pause':
        p.setPen(G.QPen(G.QColor(color), 5, C.Qt.SolidLine, C.Qt.RoundCap))
        p.drawLine(14, 9, 14, 31);p.drawLine(26, 9, 26, 31)
    elif name in ('previous','next'):
        sign=-1 if name=='previous' else 1
        p.drawPolyline(G.QPolygonF([C.QPointF(20-sign*5,9),C.QPointF(20+sign*6,20),C.QPointF(20-sign*5,31)]))
    p.end();return G.QIcon(pix)
