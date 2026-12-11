from .touch import TouchListWidget
from .touch import TouchSlider
"""Native Spotify now-playing surface; connects only to the local Soloist API."""
import asyncio
import json
import queue
import threading
import time
from PyQt5 import QtCore as C,QtGui as G,QtWidgets as W,QtNetwork as N
from .touch import TouchPushButton
from .spotify_library import PlaylistLibrary
from .icons import icon
from .companion_actions import normalize
from .spotify_account import SpotifyAccount, REDIRECT
from .navigation import scroll_panel

class SpotifyClient(C.QObject):
    message=C.pyqtSignal(dict)
    connected=C.pyqtSignal(bool)
    playback_requested=C.pyqtSignal()
    def __init__(self,parent=None):
        super().__init__(parent)
        self.commands=queue.Queue(maxsize=64)
        self.running=False
    def start(self):
        if self.running:return
        self.running=True
        threading.Thread(target=self.worker,daemon=True).start()
    def send(self,command,*,voice_focus=False,**fields):
        if not voice_focus and command in ('play', 'pause', 'skip_next', 'skip_prev', 'seek'):
            self.playback_requested.emit()
        try:self.commands.put_nowait({'type':'command','command':command,**fields})
        except queue.Full:pass
    def worker(self):
        try:asyncio.run(self.listen())
        except RuntimeError:pass
    async def listen(self):
        try:import websockets
        except ImportError:
            self.connected.emit(False);return
        while self.running:
            try:
                async with websockets.connect('ws://127.0.0.1:9090',open_timeout=3,close_timeout=1) as ws:
                    self.connected.emit(True)
                    while self.running:
                        while not self.commands.empty():await ws.send(json.dumps(self.commands.get_nowait()))
                        try:
                            message=await asyncio.wait_for(ws.recv(),timeout=.2)
                            self.message.emit(json.loads(message))
                        except asyncio.TimeoutError:pass
            except RuntimeError:return
            except Exception:
                try:self.connected.emit(False)
                except RuntimeError:return
                await asyncio.sleep(2)

def control(text,callback,size=64):
    b=TouchPushButton(text);b.setFixedSize(size,size)
    b.setStyleSheet(f'min-width:{size}px;max-width:{size}px;min-height:{size}px;max-height:{size}px;padding:0;border:0;border-radius:{size//2}px;background:#233935;text-align:center;font-size:23px;')
    b.clicked.connect(callback);b.setCursor(C.Qt.PointingHandCursor);return b

class AlbumCover(W.QLabel):
    def paintEvent(self,event):
        image=self.pixmap()
        if image is None or image.isNull():super().paintEvent(event);return
        p=G.QPainter(self);p.setRenderHint(G.QPainter.Antialiasing)
        clip=G.QPainterPath();clip.addRoundedRect(C.QRectF(self.rect()),20,20);p.setClipPath(clip)
        p.drawPixmap(self.rect(),image)

class ClickSlider(TouchSlider):
    def set_from_pointer(self,event):
        span=max(1,self.width()-14)
        position=max(0,min(span,event.x()-7))
        self.setValue(W.QStyle.sliderValueFromPosition(self.minimum(),self.maximum(),position,span))
    def mousePressEvent(self,event):
        if event.button()==C.Qt.LeftButton:
            self.setSliderDown(True);self.set_from_pointer(event);event.accept()
        else:super().mousePressEvent(event)
    def mouseMoveEvent(self,event):
        if self.isSliderDown():self.set_from_pointer(event);event.accept()
        else:super().mouseMoveEvent(event)
    def mouseReleaseEvent(self,event):
        if event.button()==C.Qt.LeftButton and self.isSliderDown():
            self.set_from_pointer(event);self.setSliderDown(False);event.accept()
        else:super().mouseReleaseEvent(event)

class MusicPage(W.QWidget):
    library_url = C.pyqtSignal(str)
    library_result = C.pyqtSignal(object)
    def __init__(self,launcher):
        super().__init__()
        self.setAttribute(C.Qt.WA_StyledBackground,True)
        self.launcher=launcher
        self.library = PlaylistLibrary(launcher.home)
        self.library_account = SpotifyAccount(launcher.home)
        self.library_busy = False
        self.library_cancelled = threading.Event()
        self.library_url.connect(lambda url: G.QDesktopServices.openUrl(C.QUrl(url)))
        self.library_result.connect(self.library_finished)
        W.QApplication.instance().aboutToQuit.connect(self.library_cancelled.set)
        self.logged_in = False
        self.live = False
        self.playing=False
        self.paused_for_voice = False
        self.client = SpotifyClient(self)
        self.client.playback_requested.connect(self.cancel_voice_resume)
        self.duration=1
        self.position=0
        self.anchor=time.monotonic()
        self.art_url=''
        self.ambient=G.QPixmap()
        self.client.message.connect(self.receive)
        self.client.connected.connect(self.connection)
        self.network=N.QNetworkAccessManager(self)
        self.setStyleSheet('QWidget{background:transparent;color:#f6f5e9;} QPushButton{border:0;border-radius:27px;background:#233935;text-align:center;font-size:23px;padding:0;} QPushButton:pressed{background:#487b66;} QPushButton:focus{border:2px solid #c8dfb7;} QLabel#artist{color:#b1c3b6;font-size:20px;} QLabel#track{font-size:32px;font-weight:bold;} QSlider::groove:horizontal{height:5px;background:#526657;border-radius:2px;} QSlider::sub-page:horizontal{background:#9fddb7;border-radius:2px;} QSlider::handle:horizontal{background:#f0edcf;width:16px;margin:-6px 0;border-radius:8px;}')
        layout=W.QVBoxLayout(self);layout.setContentsMargins(32,22,32,28);layout.setSpacing(16)
        top=W.QHBoxLayout();top.addWidget(control('‹',lambda:launcher.goto(0),54))
        title=W.QLabel('Spotify');title.setStyleSheet('font-size:32px;font-weight:bold;color:#f1eee0;');top.addWidget(title);top.addStretch(1)
        playlists = TouchPushButton('Playlists')
        playlists.setFixedSize(120,44)
        playlists.setStyleSheet('font-size:15px;border:1px solid #54695e;border-radius:22px;background:#202b3a;')
        playlists.clicked.connect(self.show_playlists)
        top.addWidget(playlists)
        speakers=TouchPushButton('Audio')
        speakers.setFixedSize(120,44)
        speakers.setStyleSheet('font-size:15px;border:1px solid #54695e;border-radius:22px;background:#202b3a;')
        speakers.clicked.connect(launcher.show_bluetooth)
        top.addWidget(speakers)
        files=TouchPushButton('Local files');files.setFixedSize(126,44);files.setStyleSheet('font-size:15px;border:1px solid #54695e;border-radius:22px;background:#202b3a;');files.clicked.connect(lambda:launcher.browse('media'));top.addWidget(files)
        layout.addLayout(top)
        body=W.QHBoxLayout();body.setSpacing(30)
        self.cover=AlbumCover('♫');self.cover.setAlignment(C.Qt.AlignCenter);self.cover.setFixedSize(306,306)
        self.cover.setStyleSheet('background:#202a3a;border-radius:22px;color:#1ed760;font-size:120px;')
        body.addWidget(self.cover)
        right=W.QVBoxLayout();right.setSpacing(14)
        self.track=W.QLabel('Ready when you are');self.track.setObjectName('track');self.track.setWordWrap(True);self.track.setMaximumHeight(108)
        self.artist=W.QLabel('Choose a playlist or play to BMO from Spotify');self.artist.setObjectName('artist');self.artist.setWordWrap(True);self.artist.setMaximumHeight(60)
        eyebrow=W.QLabel('NOW PLAYING');eyebrow.setStyleSheet('color:#a4cfb4;font-size:12px;font-weight:bold;letter-spacing:3px;')
        right.addStretch(1);right.addWidget(eyebrow);right.addWidget(self.track);right.addWidget(self.artist);right.addSpacing(12)
        self.seek=ClickSlider(C.Qt.Horizontal);self.seek.setRange(0,1000);self.seek.sliderReleased.connect(self.seek_to)
        right.addWidget(self.seek)
        stamps=W.QHBoxLayout();self.elapsed=W.QLabel('0:00');self.total=W.QLabel('0:00');stamps.addWidget(self.elapsed);stamps.addStretch(1);stamps.addWidget(self.total);right.addLayout(stamps)
        buttons=W.QHBoxLayout();buttons.setSpacing(18)
        buttons.addStretch(1)
        previous = control('', lambda:self.client.send('skip_prev'))
        previous.setAccessibleName('Previous track')
        previous.setIcon(icon('previous'));previous.setIconSize(C.QSize(29,29))
        buttons.addWidget(previous)
        self.play=control('',self.toggle,78)
        self.play.setIcon(icon('play', '#162b25'));self.play.setIconSize(C.QSize(34,34))
        self.play.setAccessibleName('Play or pause Spotify')
        self.play.setStyleSheet('QPushButton{background:#bce4ab;color:#162b25;border:2px solid #bce4ab;'
                                'border-radius:39px;font-size:30px;padding:0;}'
                                'QPushButton:focus{border:4px solid #fff1ba;background:#d4efc6;}'
                                'QPushButton:disabled{background:#526b60;color:#c5d1c6;}')
        buttons.addWidget(self.play)
        following = control('', lambda:self.client.send('skip_next'))
        following.setAccessibleName('Next track')
        following.setIcon(icon('next'));following.setIconSize(C.QSize(29,29))
        buttons.addWidget(following);buttons.addStretch(1);right.addLayout(buttons);right.addStretch(1)
        body.addLayout(right,1);layout.addWidget(scroll_panel(body),1)
        bottom=W.QHBoxLayout();self.state=W.QLabel('●  BMO');self.state.setStyleSheet('font-size:15px;color:#73b292;');bottom.addWidget(self.state);bottom.addStretch(1)
        bottom.addWidget(W.QLabel('−'));self.volume=ClickSlider(C.Qt.Horizontal);self.volume.setFixedWidth(170);self.volume.setRange(0,100);self.volume.setValue(70);self.volume.sliderReleased.connect(lambda:self.client.send('set_volume',volume=self.volume.value()));bottom.addWidget(self.volume);bottom.addWidget(W.QLabel('+'));layout.addLayout(bottom)
        self.timer=C.QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(500)
        self.client.connected.connect(self.set_available)

    def set_available(self, connected):
        self.live = connected
        if not connected:
            self.logged_in = False
        self.play.setEnabled(connected and self.logged_in)
        self.seek.setEnabled(connected and self.logged_in)

    def show_playlists(self):
        self.start()
        dialog = W.QDialog(self)
        dialog.setWindowFlags(C.Qt.Dialog | C.Qt.FramelessWindowHint)
        dialog.setWindowTitle('Your playlists')
        dialog.setMinimumSize(800, 420)
        dialog.resize(930, 518)
        dialog.setStyleSheet('QDialog{background:#10131d;border:1px solid #45615a;border-radius:18px;} '
                             'QPushButton{background:#202b3a;color:#e8eee4;border:1px solid #476158;'
                             'border-radius:18px;font-size:15px;padding:8px 16px;min-height:24px;} '
                             'QPushButton:focus{border:2px solid #d3e6bd;} '
                             'QPushButton:pressed{background:#406c59;} QPushButton:disabled{color:#70877c;} '
                             'QScrollBar:vertical{background:#142925;width:12px;margin:0;} '
                             'QScrollBar::handle:vertical{background:#6a9b89;border-radius:6px;min-height:32px;} '
                             'QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;} '
                             'QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:none;} '
                             'QListWidget{background:transparent;border:0;font-size:17px;} '
                             'QListWidget::item{background:#202b3a;border:1px solid #3b5650;'
                             'border-radius:14px;padding:17px;margin:4px;} '
                             'QListWidget::item:selected{background:#30584b;border:2px solid #c7e3b8;}')
        layout = W.QVBoxLayout(dialog)
        layout.setContentsMargins(20,20,20,20)
        layout.setSpacing(12)
        header = W.QHBoxLayout()
        title = W.QLabel('Your playlists')
        title.setStyleSheet('font-size:28px;font-weight:700;')
        header.addWidget(title, 1)
        connect = TouchPushButton('Sync library' if self.library_account.saved().get('access_token') else 'Connect library')
        connect.setEnabled(not self.library_busy)
        connect.clicked.connect(lambda: (dialog.reject(), self.sync_library()))
        header.addWidget(connect)
        add = TouchPushButton('Add playlist')
        header.addWidget(add)
        layout.addLayout(header)
        note = W.QLabel()
        note.setWordWrap(True)
        note.setStyleSheet('color:#a8beb4;font-size:15px;')
        layout.addWidget(note)
        listing = TouchListWidget()
        listing.setViewMode(W.QListView.IconMode)
        listing.setResizeMode(W.QListView.Adjust)
        listing.setMovement(W.QListView.Static)
        listing.setWrapping(True)
        listing.setGridSize(C.QSize(252, 116))
        listing.setIconSize(C.QSize(36, 36))
        listing.setVerticalScrollMode(W.QAbstractItemView.ScrollPerPixel)
        layout.addWidget(listing, 1)
        def fill():
            listing.clear()
            liked = W.QListWidgetItem(icon('music', '#c5b8ff'), '♥  Liked Songs')
            liked.setData(C.Qt.UserRole, self.library_account.saved().get('collection_uri', 'liked'))
            liked.setData(C.Qt.UserRole + 1, True)
            liked.setSizeHint(C.QSize(240, 100))
            listing.addItem(liked)
            for playlist in self.library.items():
                item = W.QListWidgetItem(icon('music', '#acd8ae'), playlist['name'])
                item.setData(C.Qt.UserRole, playlist['uri'])
                item.setSizeHint(C.QSize(240, 100))
                listing.addItem(item)
        def add_playlist():
            if self.add_playlist():
                fill()
        add.clicked.connect(add_playlist)
        footer = W.QHBoxLayout()
        remove = TouchPushButton('Remove shortcut')
        remove.clicked.connect(lambda: (self.library.remove(listing.currentItem().data(C.Qt.UserRole)), fill())
                               if listing.currentItem() and not listing.currentItem().data(C.Qt.UserRole + 1) else None)
        footer.addWidget(remove)
        footer.addStretch()
        close = TouchPushButton('Back')
        close.clicked.connect(dialog.reject)
        footer.addWidget(close)
        play = TouchPushButton('Play playlist')
        play.setEnabled(False)
        play.setStyleSheet('background:#c7e3b8;color:#132c26;border:0;border-radius:18px;'
                          'font-size:15px;font-weight:bold;padding:8px 16px;min-height:24px;')
        play.clicked.connect(dialog.accept)
        footer.addWidget(play)
        listing.currentItemChanged.connect(lambda: play.setEnabled(bool(listing.currentItem()) and self.logged_in))
        listing.itemActivated.connect(lambda _: dialog.accept() if self.logged_in else None)
        layout.addLayout(footer)
        fill()
        listing.setCurrentRow(0)
        listing.setFocus()
        note.setVisible(not self.logged_in)
        if not self.logged_in:
            note.setText('Choose BMO in Spotify to connect playback. You can add playlist shortcuts now.')
        if dialog.exec_() == W.QDialog.Accepted and listing.currentItem():
            uri = listing.currentItem().data(C.Qt.UserRole)
            if uri == 'liked':
                self.state.setText('Connect your Spotify library to play Liked Songs.')
                self.sync_library()
                return
            self.client.send('play', uri=uri)
            self.state.setText('Starting playlist…')

    def add_playlist(self):
        dialog = W.QDialog(self)
        dialog.setWindowTitle('Add a Spotify playlist')
        form = W.QFormLayout(dialog)
        name, link = W.QLineEdit(), W.QLineEdit()
        name.setMaxLength(100)
        link.setMaxLength(500)
        link.setPlaceholderText('https://open.spotify.com/playlist/…')
        for label, field in [('Name', name), ('Spotify link', link)]:
            row = W.QHBoxLayout()
            row.addWidget(field)
            keyboard = TouchPushButton('Keyboard')
            keyboard.clicked.connect(lambda checked=False, target=field: self.launcher.companion.edit_with_keyboard(target))
            row.addWidget(keyboard)
            form.addRow(label, row)
        error = W.QLabel()
        form.addRow(error)
        buttons = W.QDialogButtonBox(W.QDialogButtonBox.Save | W.QDialogButtonBox.Cancel)
        def save():
            try:
                self.library.add(name.text(), link.text())
                dialog.accept()
            except ValueError as exc:
                error.setText(str(exc))
        buttons.accepted.connect(save)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        return dialog.exec_() == W.QDialog.Accepted

    def sync_library(self):
        if self.library_busy:
            return
        account = self.library_account.saved()
        client_id = ''
        if not account.get('access_token'):
            dialog = W.QDialog(self)
            dialog.setWindowTitle('Connect your Spotify library')
            dialog.setMinimumWidth(630)
            form = W.QFormLayout(dialog)
            note = W.QLabel('Create a Spotify Developer app and register this redirect address:')
            note.setWordWrap(True)
            form.addRow(note)
            callback = W.QLineEdit(REDIRECT)
            callback.setReadOnly(True)
            form.addRow('Redirect URI', callback)
            client = W.QLineEdit(account.get('client_id', ''))
            client.setMaxLength(32)
            row = W.QHBoxLayout()
            row.addWidget(client)
            keyboard = TouchPushButton('Keyboard')
            keyboard.clicked.connect(lambda: self.launcher.companion.edit_with_keyboard(client))
            row.addWidget(keyboard)
            form.addRow('Client ID', row)
            dashboard = TouchPushButton('Open Spotify Developer dashboard')
            dashboard.clicked.connect(lambda: G.QDesktopServices.openUrl(C.QUrl('https://developer.spotify.com/dashboard')))
            form.addRow(dashboard)
            info = W.QLabel('Use the same Spotify account that plays on BMO. This connection reads your playlist list.')
            info.setWordWrap(True)
            form.addRow(info)
            buttons = W.QDialogButtonBox(W.QDialogButtonBox.Ok | W.QDialogButtonBox.Cancel)
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            form.addRow(buttons)
            if dialog.exec_() != W.QDialog.Accepted:
                return
            client_id = client.text().strip()
        self.library_busy = True
        self.library_cancelled.clear()
        self.state.setText('Connecting Spotify library…' if client_id else 'Refreshing playlists…')
        def worker():
            try:
                if client_id:
                    self.library_account.authorize(client_id, self.library_url.emit, self.library_cancelled)
                items = self.library_account.playlists()
                self.library.add_many(items)
                self.library_account.collection_uri()
                result = f'{len(items)} playlists synced. Open Playlists to choose one.'
            except ValueError as exc:
                result = str(exc)
            except Exception:
                result = 'Could not sync Spotify playlists. Check Wi-Fi and reconnect the library.'
            self.library_result.emit(result)
        threading.Thread(target=worker, daemon=True).start()

    def library_finished(self, result):
        self.library_busy = False
        self.state.setText(result)

    def assistant_command(self, command, argument=''):
        self.start()
        if not self.live or not self.logged_in:
            return 'Open Spotify on your phone or PC and choose BMO to connect playback.', lambda: self.launcher.goto(4)
        commands = {'pause': 'pause', 'resume': 'play', 'next': 'skip_next', 'previous': 'skip_prev'}
        if command == 'liked':
            uri = self.library_account.saved().get('collection_uri')
            if uri:
                return 'Starting your Liked Songs.', lambda: self.client.send('play', uri=uri)
            return 'Connect your Spotify library first to play Liked Songs.', self.sync_library
        if command in commands:
            return 'Sending that to Spotify.', lambda: self.client.send(commands[command])
        if command == 'volume':
            return f'Setting Spotify volume to {argument} percent.', lambda: self.client.send('set_volume', volume=int(argument))
        if command == 'playlist':
            matches = [item for item in self.library.items() if normalize(item['name']) == normalize(argument)]
            if not matches:
                matches = [item for item in self.library.items() if normalize(argument) in normalize(item['name'])]
            if len(matches) == 1:
                item = matches[0]
                return f'Starting {item["name"]}.', lambda: self.client.send('play', uri=item['uri'])
            return 'Open Playlists to choose one, or add its Spotify link first.', lambda: (self.launcher.goto(4), self.show_playlists())
        return 'Opening your playlists.', lambda: (self.launcher.goto(4), self.show_playlists())
    def paintEvent(self,event):
        p=G.QPainter(self);p.fillRect(self.rect(),G.QColor('#10131d'))
        if not self.ambient.isNull():
            p.setOpacity(.24);p.drawPixmap(self.rect(),self.ambient);p.setOpacity(1)
        shade=G.QLinearGradient(0,0,self.width(),self.height());shade.setColorAt(0,G.QColor(13,28,25,30));shade.setColorAt(1,G.QColor(8,22,20,225));p.fillRect(self.rect(),shade)
    def start(self):self.client.start();self.client.send('get_auth_state');self.client.send('get_state')
    def cancel_voice_resume(self):
        self.paused_for_voice = False

    def voice_focus(self, active):
        if active:
            if self.live and self.logged_in and self.playing:
                self.paused_for_voice = True
                self.client.send('pause', voice_focus=True)
        elif self.paused_for_voice:
            self.paused_for_voice = False
            if self.live and self.logged_in:
                self.client.send('play', voice_focus=True)

    def connection(self,ok):
        if not ok:
            self.cancel_voice_resume()
            self.playing = False
            self.set_available(False)
        self.state.setText('●  BMO · Spotify Connect' if ok else '○  Spotify offline')
    def toggle(self):self.client.send('pause' if self.playing else 'play')
    def seek_to(self):self.client.send('seek',position_ms=int(self.seek.value()/1000*self.duration))
    def receive(self,event):
        kind=event.get('type')
        if kind=='auth_state':
            self.logged_in = bool(event.get('logged_in'))
            if not self.logged_in:
                self.cancel_voice_resume()
            self.set_available(True)
            if event.get('logged_in'):self.client.send('get_state')
            else:self.state.setText('○  Choose BMO in Spotify')
        elif kind=='playback_state':
            self.playing=event.get('status')=='playing'
            self.set_item(event.get('item',{}))
            self.position=event.get('position',{}).get('position_ms',0);self.anchor=time.monotonic()
            if not self.volume.isSliderDown():self.volume.setValue(event.get('volume',70))
        elif kind=='track_changed':
            self.cancel_voice_resume()
            self.set_item(event.get('item',{}));self.position=0;self.anchor=time.monotonic()
        elif kind=='playback_changed':
            self.position=self.current_position();self.anchor=time.monotonic();self.playing=event.get('status')=='playing'
            if self.playing or event.get('status') == 'stopped':
                self.cancel_voice_resume()
        elif kind=='position_sync':self.position=event.get('position',{}).get('position_ms',0);self.anchor=time.monotonic()
        elif kind=='volume_changed' and not self.volume.isSliderDown():self.volume.setValue(event.get('volume',70))
        elif kind == 'error':
            self.state.setText(str(event.get('message', 'Spotify could not complete that request.'))[:160])
        context = event.get('context', {})
        if context.get('entity_type') == 'playlist':
            name = context.get('decorations', {}).get('identity', {}).get('name')
            uri = context.get('uri')
            if name and uri:
                try:
                    self.library.add(name, uri)
                except ValueError:
                    pass
        self.play.setIcon(icon('pause' if self.playing else 'play', '#162b25'));self.tick()
    def set_item(self,item):
        decorations=item.get('decorations',{})
        title=decorations.get('identity',{}).get('name')
        if title:self.track.setText(title)
        artists=[x.get('entity',{}).get('decorations',{}).get('identity',{}).get('name','') for x in decorations.get('creators',[])]
        self.artist.setText(' · '.join(x for x in artists if x))
        self.duration=max(1,decorations.get('playback',{}).get('duration_ms',1))
        covers=decorations.get('visual_identity',{}).get('cover',[])
        if covers:
            url=next((x['url'] for x in covers if x.get('size')=='large'),covers[-1].get('url',''))
            if url and url!=self.art_url and C.QUrl(url).scheme()=='https':
                self.art_url=url;reply=self.network.get(N.QNetworkRequest(C.QUrl(url)))
                reply.finished.connect(lambda:self.art_loaded(reply))
    def art_loaded(self,reply):
        if reply.url().toString()!=self.art_url:reply.deleteLater();return
        image=G.QPixmap();image.loadFromData(bytes(reply.readAll()))
        if not image.isNull():
            self.cover.setPixmap(image.scaled(320,320,C.Qt.KeepAspectRatio,C.Qt.SmoothTransformation))
            self.ambient=image.scaled(24,24,C.Qt.IgnoreAspectRatio,C.Qt.SmoothTransformation).scaled(1024,600,C.Qt.IgnoreAspectRatio,C.Qt.SmoothTransformation);self.update()
        reply.deleteLater()
    def current_position(self):return min(self.duration,self.position+(time.monotonic()-self.anchor)*1000 if self.playing else self.position)
    def tick(self):
        pos=self.current_position()
        if not self.seek.isSliderDown():self.seek.setValue(int(pos/self.duration*1000))
        fmt=lambda ms:f'{int(ms)//60000}:{int(ms)//1000%60:02d}'
        self.elapsed.setText(fmt(pos));self.total.setText(fmt(self.duration))
