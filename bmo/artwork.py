"""Small code-drawn arcade cover marks; no system text or emulator UI in cover art."""
from pathlib import Path
import math
from PyQt5 import QtCore as C,QtGui as G

def ensure_artwork(home):
    folder=Path(home)/'BMO/artwork';folder.mkdir(parents=True,exist_ok=True)
    marker=folder/'.bmo-artwork-v2'
    if marker.exists():return
    for name in ['2048','breakout','tictactoe','mines','sudoku','chromium-b-s-u']:
        image=G.QImage(256,256,G.QImage.Format_ARGB32);image.fill(C.Qt.transparent)
        p=G.QPainter(image);p.setRenderHint(G.QPainter.Antialiasing)
        if name=='2048':
            for i,(label,color) in enumerate([('2','#f4e5b3'),('4','#efce72'),('8','#ef9b62'),('16','#e76566')]):
                r=C.QRectF(12+(i%2)*120,12+(i//2)*120,110,110)
                p.setPen(C.Qt.NoPen);p.setBrush(G.QColor(color));p.drawRoundedRect(r,14,14)
                p.setPen(G.QColor('#332944'));p.setFont(G.QFont('DejaVu Sans',36,G.QFont.Bold));p.drawText(r,C.Qt.AlignCenter,label)
        elif name=='breakout':
            for y,color in enumerate(['#f08a91','#f5cc7a','#a6d9bd','#aabff0']):
                for x in range(5):
                    p.setBrush(G.QColor(color));p.setPen(C.Qt.NoPen);p.drawRoundedRect(C.QRectF(7+x*50,22+y*29,44,22),5,5)
            p.setBrush(G.QColor('#f7efcb'));p.drawEllipse(C.QPointF(164,174),12,12)
            p.setBrush(G.QColor('#d3eee0'));p.drawRoundedRect(C.QRectF(71,220,112,12),5,5)
        elif name=='tictactoe':
            p.setPen(G.QPen(G.QColor('#dcecd2'),7,C.Qt.SolidLine,C.Qt.RoundCap))
            for n in [88,168]:p.drawLine(n,12,n,244);p.drawLine(12,n,244,n)
            p.setPen(G.QPen(G.QColor('#f6cc7d'),10,C.Qt.SolidLine,C.Qt.RoundCap));p.drawLine(28,28,66,66);p.drawLine(66,28,28,66)
            p.setPen(G.QPen(G.QColor('#9cdbe2'),10));p.drawEllipse(C.QRectF(107,107,40,40));p.drawEllipse(C.QRectF(188,188,40,40))
        elif name=='mines':
            p.setPen(G.QPen(G.QColor('#e9d381'),10,C.Qt.SolidLine,C.Qt.RoundCap))
            for i in range(8):
                t=i*math.pi/4;p.drawLine(C.QPointF(128+65*math.cos(t),140+65*math.sin(t)),C.QPointF(128+92*math.cos(t),140+92*math.sin(t)))
            p.setPen(C.Qt.NoPen);p.setBrush(G.QColor('#f0d37d'));p.drawEllipse(C.QPointF(128,140),71,71)
            p.setBrush(G.QColor('#263b48'));p.drawEllipse(C.QPointF(105,121),12,12);p.drawEllipse(C.QPointF(151,121),12,12)
        elif name=='sudoku':
            p.setPen(C.Qt.NoPen);p.setBrush(G.QColor('#f2ebcf'));p.drawRoundedRect(C.QRectF(12,12,232,232),18,18)
            p.setPen(G.QPen(G.QColor('#586d84'),3))
            for x in [90,167]:p.drawLine(x,20,x,236);p.drawLine(20,x,236,x)
            p.setFont(G.QFont('DejaVu Sans',29,G.QFont.Bold))
            for i,n in enumerate(['1','7','3','9','2','8','4','6','5']):p.drawText(C.QRectF(13+i%3*77,13+i//3*77,77,77),C.Qt.AlignCenter,n)
        else:
            p.setBrush(G.QColor('#a8e5df'));p.setPen(G.QPen(G.QColor('#e8f4bf'),4))
            p.drawPolygon(G.QPolygonF([C.QPointF(128,12),C.QPointF(178,133),C.QPointF(234,220),C.QPointF(145,189),C.QPointF(128,224),C.QPointF(109,189),C.QPointF(22,220),C.QPointF(78,133)]))
            p.setBrush(G.QColor('#346988'));p.drawEllipse(C.QRectF(108,103,40,58))
        p.end();image.save(str(folder/(name+'.png')))
    marker.write_text('Original vector arcade marks.\n',encoding='utf-8',newline='\n')
