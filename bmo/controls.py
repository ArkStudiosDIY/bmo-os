"""Generate a native-resolution RetroArch touch controller with transparent hit targets."""
from pathlib import Path
from PyQt5 import QtCore as C,QtGui as G

def create_controls(home,hidden=False,analog=False):
    folder=Path(home)/'BMO/controls';folder.mkdir(parents=True,exist_ok=True)
    controls=[('up',85,490,25,25),('down',85,570,25,25),('left',45,530,25,25),('right',125,530,25,25),
              ('a',960,530,29,29),('b',900,570,29,29),('x',900,490,29,29),('y',840,530,29,29),
              ('l',255,548,37,21),('r',745,548,37,21),('select',437,550,43,19),('start',552,550,43,19)]
    if analog:
        controls = [
            ('analog_left', 92, 510, 65, 65), ('analog_right', 746, 514, 49, 49),
            ('b', 958, 535, 29, 29), ('y', 888, 555, 29, 29),
            ('l2', 222, 545, 34, 22), ('l', 307, 545, 34, 22),
            ('r', 834, 481, 34, 22), ('start', 535, 551, 43, 19),
        ]
    labels = {'analog_left': 'STICK', 'analog_right': 'CAM', 'b': 'A', 'y': 'B', 'l2': 'Z'} if analog else {}
    # The second page contains no art or hit targets. OVERLAY_NEXT switches between
    # the controller and a clean picture without touching the emulated touchscreen.
    lines=['overlays = 2','overlay0_full_screen = true','overlay0_normalized = true','overlay0_descs = '+str(len(controls))]
    for i,(name,x,y,rx,ry) in enumerate(controls):
        image=G.QImage(120,90,G.QImage.Format_ARGB32);image.fill(C.Qt.transparent)
        p=G.QPainter(image);p.setRenderHint(G.QPainter.Antialiasing)
        p.setPen(G.QPen(G.QColor('#bddcca'),3));p.setBrush(G.QColor(18,43,44,210))
        rect=C.QRectF(4,4,112,82)
        if name in ('a','b','x','y','analog_left','analog_right'):p.drawEllipse(rect)
        else:p.drawRoundedRect(rect,15,15)
        if name in ('up','down','left','right'):
            p.translate(60,45);p.rotate({'up':0,'right':90,'down':180,'left':270}[name])
            p.setBrush(G.QColor('#e6eed2'));p.setPen(C.Qt.NoPen)
            p.drawPolygon(G.QPolygonF([C.QPointF(0,-18),C.QPointF(-20,14),C.QPointF(20,14)]))
        else:
            p.setPen(G.QColor('#f0f2d9'));p.setFont(G.QFont('DejaVu Sans',20 if len(name)==1 else 12,G.QFont.Bold))
            p.drawText(rect,C.Qt.AlignCenter,labels.get(name, name.upper()))
        p.end();image.save(str(folder/(name+'.png')))
        shape = 'radial' if name.startswith('analog_') else 'rect'
        lines.append(f'overlay0_desc{i} = "{name},{x/1024:.6f},{y/600:.6f},{shape},{rx/1024:.6f},{ry/600:.6f}"')
        lines.append(f'overlay0_desc{i}_overlay = "{name}.png"')
        lines.append(f'overlay0_desc{i}_alpha_mod = 1.6')
    lines+=['overlay1_full_screen = true','overlay1_normalized = true','overlay1_descs = 0']
    if hidden:
        # Put the clean page first at load time; no startup command/timing race.
        lines=[line.replace('overlay0_','overlay_TMP_').replace('overlay1_','overlay0_').replace('overlay_TMP_','overlay1_') for line in lines]
    target=folder/'bmo.cfg';target.write_text('\n'.join(lines)+'\n',encoding='utf-8',newline='\n')
    return target
