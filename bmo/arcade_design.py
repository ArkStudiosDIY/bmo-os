"""Original vector hardware artwork and shared arcade typography."""
from PyQt5 import QtCore as C, QtGui as G

def text(p,rect,value,pixels=20,color='#f4f1e8',bold=False,align=C.Qt.AlignLeft,wrap=False):
    font=G.QFont('DejaVu Sans');font.setPixelSize(pixels);font.setBold(bold)
    p.setFont(font);p.setPen(G.QColor(color))
    if not wrap:value=G.QFontMetrics(font).elidedText(value,C.Qt.ElideRight,int(rect.width()))
    p.drawText(rect,align|C.Qt.AlignVCenter|(C.Qt.TextWordWrap if wrap else 0),value)

def hardware(p,rect,key,accent):
    p.save();p.translate(rect.center());scale=min(rect.width()/300,rect.height()/220);p.scale(scale,scale)
    p.setPen(G.QPen(G.QColor('#11151d'),3));p.setBrush(G.QColor(accent))
    def rounded(x,y,w,h,r=12):p.drawRoundedRect(C.QRectF(x,y,w,h),r,r)
    def screen(x,y,w,h):
        p.setPen(C.Qt.NoPen);p.setBrush(G.QColor('#141c28'));rounded(x,y,w,h,5)
        gradient=G.QLinearGradient(x,y,x+w,y+h);gradient.setColorAt(0,G.QColor('#597a86'));gradient.setColorAt(1,G.QColor('#243743'))
        p.setBrush(gradient);rounded(x+7,y+7,w-14,h-14,3)
        p.setPen(G.QPen(G.QColor('#ffffff'),1));p.setOpacity(.16);p.drawLine(C.QPointF(x+12,y+h-18),C.QPointF(x+w-18,y+12));p.setOpacity(1)
    def controls(x,y,span):
        p.setPen(C.Qt.NoPen);p.setBrush(G.QColor('#252630'));rounded(x-15,y-4,30,8,2);rounded(x-4,y-15,8,30,2)
        p.setBrush(G.QColor('#c65372'));p.drawEllipse(C.QPointF(x+span,y-7),6,6);p.drawEllipse(C.QPointF(x+span-17,y+8),6,6)
    if key=='nds':
        rounded(-112,-100,224,98,15);rounded(-112,4,224,100,15)
        screen(-70,-89,140,75);screen(-65,15,130,75);controls(-89,55,178)
        p.setPen(G.QPen(G.QColor('#151b27'),7));p.drawLine(-93,1,93,1)
    elif key in ('gb','gbc'):
        rounded(-70,-105,140,210,20);screen(-58,-87,116,89);controls(-36,45,72)
        p.setPen(G.QPen(G.QColor('#35434b'),4));p.drawLine(-20,82,-8,78);p.drawLine(7,82,19,78)
    elif key in ('gba','psp'):
        rounded(-145,-65,290,130,40);screen(-85,-49,170,96);controls(-115,0,230)
        if key=='psp':
            p.setBrush(G.QColor('#aab5be'));p.setPen(C.Qt.NoPen);p.drawEllipse(C.QPointF(-115,32),10,10)
    elif key=='wii':
        p.rotate(-9);rounded(-68,-101,108,194,5)
        p.setPen(G.QPen(G.QColor('#38b1dd'),4));p.drawLine(16,-68,16,49)
        p.setBrush(G.QColor('#b3bdc5'));p.setPen(C.Qt.NoPen);rounded(-89,93,150,15,3)
        p.setBrush(G.QColor('#eef2f2'));rounded(66,-66,32,135,9)
        p.setBrush(G.QColor('#555f6c'));p.drawEllipse(C.QPointF(82,-23),8,8)
    elif key=='psx':
        rounded(-130,-67,260,140,19);p.setBrush(G.QColor('#a4acb9'));p.drawEllipse(C.QRectF(-65,-58,130,120))
        p.setBrush(G.QColor('#77818f'));p.drawEllipse(C.QPointF(-99,26),14,14);p.drawEllipse(C.QPointF(98,26),14,14)
        p.setPen(G.QPen(G.QColor('#6c7481'),3));p.drawLine(-102,-31,-78,-31);p.drawLine(78,-31,102,-31)
    elif key in ('all','recent','favorites','native'):
        rounded(-82,-98,164,195,14);screen(-67,-80,134,104)
        p.setBrush(G.QColor(accent));p.setPen(G.QPen(G.QColor('#11151d'),3));rounded(-94,28,188,37,5)
        p.drawLine(-50,47,-50,30);p.setBrush(G.QColor('#e0b772'));p.drawEllipse(C.QPointF(-50,27),9,9)
        p.setBrush(G.QColor('#cf7297'));p.drawEllipse(C.QPointF(37,45),7,7);p.drawEllipse(C.QPointF(58,45),7,7)
    else:
        rounded(-133,-58,266,115,19);screen(-65,-34,130,51)
        p.setPen(G.QPen(G.QColor('#333843'),7));p.drawLine(-65,30,65,30)
        p.setBrush(G.QColor('#242d3b'));p.setPen(C.Qt.NoPen);rounded(-105,44,210,44,20)
        controls(-65,66,130)
    p.restore()

def backdrop(p,rect,accent):
    p.fillRect(rect,G.QColor('#10131d'))
    glow=G.QRadialGradient(C.QPointF(rect.width()*.65,rect.height()*.30),rect.width()*.7)
    tint=G.QColor(accent);tint.setAlpha(48);glow.setColorAt(0,tint);glow.setColorAt(1,G.QColor(16,19,29,0))
    p.fillRect(rect,glow)
    p.setPen(G.QPen(G.QColor('#242b39'),1))
    for x in range(-int(rect.height()),int(rect.width()),72):
        p.drawLine(C.QPointF(x,rect.height()),C.QPointF(x+rect.height(),0))
