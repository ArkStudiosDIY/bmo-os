"""Shared scrolling and directional focus for BMO's controller pages."""

from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W


def scroll_panel(layout):
    panel = W.QWidget()
    panel.setStyleSheet('QWidget#scrollBody { background:transparent; }')
    panel.setObjectName('scrollBody')
    panel.setLayout(layout)
    scroll = W.QScrollArea()
    scroll.setFrameShape(W.QFrame.NoFrame)
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff)
    scroll.setFocusPolicy(C.Qt.NoFocus)
    scroll.setWidget(panel)
    scroll.viewport().setStyleSheet('background:transparent;')
    W.QScroller.grabGesture(scroll.viewport(), W.QScroller.TouchGesture)
    return scroll


def move_focus(page, key):
    directions = {C.Qt.Key_Left: (-1, 0), C.Qt.Key_Right: (1, 0),
                  C.Qt.Key_Up: (0, -1), C.Qt.Key_Down: (0, 1)}
    dx, dy = directions[key]
    focused = W.QApplication.focusWidget()
    if (isinstance(focused, W.QLineEdit) and dx
            or isinstance(focused, W.QAbstractSpinBox) and dy
            or isinstance(focused, W.QComboBox) and focused.view().isVisible()):
        return False
    if isinstance(focused, W.QAbstractSlider) and dx:
        before = focused.value()
        W.QApplication.sendEvent(focused, G.QKeyEvent(C.QEvent.KeyPress, key, C.Qt.NoModifier))
        if focused.value() != before:
            focused.sliderReleased.emit()
        return True
    if isinstance(focused, W.QListWidget) and focused.count():
        before = focused.currentRow()
        W.QApplication.sendEvent(focused, G.QKeyEvent(C.QEvent.KeyPress, key, C.Qt.NoModifier))
        if focused.currentRow() != before or dx:
            return True
    if isinstance(focused, W.QTextBrowser) and dy:
        scroll = focused.verticalScrollBar()
        before = scroll.value()
        scroll.setValue(before + dy * 75)
        if scroll.value() != before:
            return True
    controls = [widget for widget in page.findChildren(W.QWidget)
                if isinstance(widget, (W.QAbstractButton, W.QSlider, W.QListWidget,
                                       W.QComboBox, W.QLineEdit, W.QAbstractSpinBox, W.QTextBrowser))
                and widget.isVisibleTo(page) and widget.isEnabled()
                and widget.focusPolicy() != C.Qt.NoFocus
                and (not isinstance(widget, W.QListWidget) or widget.count())]
    if not controls:
        return False
    target = controls[0]
    if focused in controls:
        center = focused.mapToGlobal(focused.rect().center())
        candidates = []
        for widget in controls:
            pos = widget.mapToGlobal(widget.rect().center()) - center
            distance = pos.x() * dx + pos.y() * dy
            across = abs(pos.x() * dy - pos.y() * dx)
            if distance > 8:
                candidates.append((distance + across * 2.5, widget))
        if not candidates:
            if isinstance(focused, W.QTextBrowser) and dy:
                focused.verticalScrollBar().setValue(focused.verticalScrollBar().value() + dy * 70)
            return True
        target = min(candidates, key=lambda candidate: candidate[0])[1]
    target.setFocus()
    parent = target.parentWidget()
    while parent is not None and parent is not page:
        if isinstance(parent, W.QScrollArea):
            parent.ensureWidgetVisible(target, 12, 14)
        parent = parent.parentWidget()
    return True
