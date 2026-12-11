"""Direct Qt touch activation, including press/hold/release controls."""
from PyQt5 import QtCore as C, QtWidgets as W


class DirectTouchActivation:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setAttribute(C.Qt.WA_AcceptTouchEvents, True)
        self.touch_active = False

    def event(self, event):
        kind = event.type()
        if kind == C.QEvent.TouchBegin and self.isEnabled():
            self.touch_active = True
            self.setDown(True)
            self.pressed.emit()
            event.accept()
            return True
        if kind in (C.QEvent.TouchUpdate, C.QEvent.TouchEnd, C.QEvent.TouchCancel) and self.touch_active:
            points = event.touchPoints() if kind != C.QEvent.TouchCancel else []
            inside = bool(points and self.rect().contains(points[0].pos().toPoint()))
            self.setDown(inside and kind == C.QEvent.TouchUpdate)
            if kind != C.QEvent.TouchUpdate:
                self.touch_active = False
                self.released.emit()
                if kind == C.QEvent.TouchEnd and inside and self.isEnabled():
                    if self.isCheckable():
                        self.nextCheckState()
                    self.clicked.emit(self.isChecked())
            event.accept()
            return True
        return super().event(event)


class TouchPushButton(DirectTouchActivation, W.QPushButton):
    pass


class TouchToolButton(DirectTouchActivation, W.QToolButton):
    pass


class TouchSlider(W.QSlider):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setAttribute(C.Qt.WA_AcceptTouchEvents, True)

    def event(self, event):
        if event.type() in (C.QEvent.TouchBegin, C.QEvent.TouchUpdate, C.QEvent.TouchEnd):
            points=event.touchPoints()
            if points and self.isEnabled():
                if event.type()==C.QEvent.TouchBegin:self.setSliderDown(True)
                pos=points[0].pos()
                horizontal=self.orientation()==C.Qt.Horizontal
                span=max(1,(self.width() if horizontal else self.height())-14)
                coordinate=(pos.x() if horizontal else pos.y())-7
                self.setValue(W.QStyle.sliderValueFromPosition(self.minimum(),self.maximum(),
                    max(0,min(span,round(coordinate))),span,not horizontal))
                if event.type()==C.QEvent.TouchEnd:self.setSliderDown(False)
                event.accept();return True
        if event.type()==C.QEvent.TouchCancel:
            self.setSliderDown(False);event.accept();return True
        return super().event(event)


class TouchListWidget(W.QListWidget):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.viewport().setAttribute(C.Qt.WA_AcceptTouchEvents,True)
        self.touch_origin=None

    def viewportEvent(self,event):
        kind=event.type()
        if kind in (C.QEvent.TouchBegin,C.QEvent.TouchUpdate,C.QEvent.TouchEnd):
            points=event.touchPoints()
            if not points:return True
            pos=points[0].pos()
            if kind==C.QEvent.TouchBegin:
                self.touch_origin=pos
                self.touch_scroll=self.verticalScrollBar().value()
                self.touch_dragged=False
            if self.touch_origin is not None:
                delta=pos.y()-self.touch_origin.y()
                self.touch_dragged=self.touch_dragged or abs(delta)>12
                if self.touch_dragged:
                    self.verticalScrollBar().setValue(self.touch_scroll-round(delta))
                if kind==C.QEvent.TouchEnd:
                    if not self.touch_dragged:
                        item=self.itemAt(pos.toPoint())
                        if item and not item.isHidden():
                            self.setCurrentItem(item)
                            self.itemClicked.emit(item)
                    self.touch_origin=None
            event.accept();return True
        if kind==C.QEvent.TouchCancel:
            self.touch_origin=None;event.accept();return True
        return super().viewportEvent(event)


class TouchComboBox(W.QComboBox):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.setAttribute(C.Qt.WA_AcceptTouchEvents,True)
        self.view().viewport().setAttribute(C.Qt.WA_AcceptTouchEvents,True)
        self.view().viewport().installEventFilter(self)
        self.view().setVerticalScrollMode(W.QAbstractItemView.ScrollPerPixel)
        self.popup_touch_start = None
        self.popup_touch_scroll = 0
        self.popup_touch_dragged = False

    def event(self,event):
        if event.type() in (C.QEvent.TouchBegin,C.QEvent.TouchUpdate,C.QEvent.TouchEnd):
            if event.type()==C.QEvent.TouchEnd and self.isEnabled():self.showPopup()
            event.accept();return True
        return super().event(event)

    def eventFilter(self,watched,event):
        if watched is self.view().viewport():
            kind = event.type()
            if kind in (C.QEvent.TouchBegin, C.QEvent.TouchUpdate, C.QEvent.TouchEnd, C.QEvent.TouchCancel):
                points = event.touchPoints() if kind != C.QEvent.TouchCancel else []
                bar = self.view().verticalScrollBar()
                if kind == C.QEvent.TouchBegin and points:
                    self.popup_touch_start = points[0].pos().y()
                    self.popup_touch_scroll = bar.value()
                    self.popup_touch_dragged = False
                elif kind == C.QEvent.TouchUpdate and points and self.popup_touch_start is not None:
                    delta = points[0].pos().y() - self.popup_touch_start
                    self.popup_touch_dragged |= abs(delta) > 10
                    if self.popup_touch_dragged:
                        bar.setValue(self.popup_touch_scroll - round(delta))
                elif kind == C.QEvent.TouchEnd and points and not self.popup_touch_dragged:
                    index = self.view().indexAt(points[0].pos().toPoint())
                    if index.isValid():
                        self.setCurrentIndex(index.row())
                        self.hidePopup()
                        self.activated[int].emit(index.row())
                if kind in (C.QEvent.TouchEnd, C.QEvent.TouchCancel):
                    self.popup_touch_start = None
                event.accept()
                return True
        return super().eventFilter(watched,event)


class TouchSwipeSurface:
    """Deliver native touchscreen gestures to the same handler as mouse swipes."""
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.setAttribute(C.Qt.WA_AcceptTouchEvents,True)
        self._touch_origin=None

    def event(self,event):
        kind=event.type()
        if kind==C.QEvent.TouchBegin:
            points=event.touchPoints()
            if points:self._touch_origin=points[0].pos()
            event.accept();return True
        if kind in (C.QEvent.TouchUpdate,C.QEvent.TouchEnd,C.QEvent.TouchCancel) and self._touch_origin is not None:
            if kind==C.QEvent.TouchEnd:
                from PyQt5 import QtGui as G
                points=event.touchPoints()
                end=points[0].pos() if points else self._touch_origin
                self.mousePressEvent(G.QMouseEvent(C.QEvent.MouseButtonPress,self._touch_origin,C.Qt.LeftButton,C.Qt.LeftButton,C.Qt.NoModifier))
                self.mouseReleaseEvent(G.QMouseEvent(C.QEvent.MouseButtonRelease,end,C.Qt.LeftButton,C.Qt.NoButton,C.Qt.NoModifier))
            if kind in (C.QEvent.TouchEnd,C.QEvent.TouchCancel):self._touch_origin=None
            event.accept();return True
        return super().event(event)
