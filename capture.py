"""The frozen screen: pick an area, then mark it up in place, all on the same screen."""
import ctypes
import os
import sys
from ctypes import wintypes
from datetime import datetime

from PyQt6.QtCore import (QObject, QPoint, QPointF, QRect, QRectF, QSize, QStandardPaths, Qt,
                          QUrl, pyqtSignal)
from PyQt6.QtGui import (QColor, QCursor, QDesktopServices, QFontMetricsF, QGuiApplication, QImage, QPainter,
                         QPainterPath, QPen, QPolygonF)
from PyQt6.QtWidgets import (QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QLabel,
                             QLineEdit, QMessageBox, QPushButton, QSlider, QToolButton,
                             QVBoxLayout, QWidget)

from annotate import COLORS, EMOJIS, Annotations, text_font
from icons import icon
from ocr import SensitiveWorker

CREDIT = "Handcrafted with ❤️ by Md Jahid Hasan Emon"
SHARE_TARGETS = {
    "whatsapp": ("whatsapp", "whatsapp://", "https://web.whatsapp.com/", "WhatsApp"),
    "messenger": ("fb-messenger", "fb-messenger://", "https://www.messenger.com/", "Messenger"),
    "telegram": ("tg", "tg://", "https://web.telegram.org/", "Telegram"),
}

EDIT_TOOLS = [("select", "Select and adjust the area (S)"), ("pen", "Pen (P)"),
              ("highlighter", "Highlighter (H)"), ("line", "Line (L)"),
              ("arrow", "Arrow (A)"), ("box", "Box (B)"), ("ellipse", "Circle / ellipse (E)"),
              ("rounded", "Rounded box (D)"), ("number", "Numbered step (N)"),
              ("type", "Text (T)"), ("sticker", "Emoji sticker (J)"),
              ("blur", "Blur sensitive details (U)"),
              ("pixel", "Pixelate sensitive details (X)"),
              ("eraser", "Eraser: click a mark to remove it (Z)"),
              ("move", "Move marks and text (V)")]
TOOL_KEYS = {"S": "select", "P": "pen", "H": "highlighter", "L": "line", "A": "arrow",
             "B": "box", "E": "ellipse", "D": "rounded", "N": "number", "T": "type",
             "J": "sticker", "U": "blur", "X": "pixel", "Z": "eraser", "V": "move"}

MODES = [("rectangle", "Rectangle"), ("window", "Window"),
         ("fullscreen", "Full screen"), ("freeform", "Freeform")]

BAR_STYLE = """
QFrame#bar, QFrame#menu { background: #1f1f1f; border: 1px solid #3a3a3a; border-radius: 8px; }
QLabel#keys { background: #2c2c2c; color: #f2f2f2; border-radius: 5px; padding: 4px 8px;
              font-size: 11px; }
QToolButton { background: transparent; border: none; border-radius: 4px; padding: 0; }
QToolButton:hover, QToolButton:checked { background: #333333; }
QToolButton:checked { border-bottom: 2px solid #4cc2ff; }
QPushButton { background: transparent; color: #f2f2f2; border: none; border-radius: 5px;
              padding: 5px 16px 5px 8px; text-align: left; font-size: 12px; }
QPushButton:hover { background: #333333; }
QPushButton:checked { background: #2d2d2d; border-left: 2px solid #4cc2ff; }
QFrame#divider { background: #444444; border: none; }
QLabel#small { color: #bbbbbb; font-size: 11px; }
QPushButton#action { background: #2d2d2d; border: 1px solid #3d3d3d; padding: 3px 10px;
                     text-align: center; font-size: 12px; }
QPushButton#action:hover { background: #3a3a3a; }
QPushButton#action:disabled { color: #6f6f6f; }
QPushButton#primary { background: #0067c0; border: 1px solid #0067c0; padding: 3px 12px;
                      text-align: center; font-size: 12px; }
QPushButton#primary:hover { background: #1a7fd4; }
QLabel#credit { color: #8a8a8a; font-size: 10px; }
QLabel#status { color: #4cc2ff; font-size: 11px; }
QToolButton#emoji { font-size: 15px; }
QToolTip { background: #f5f5f5; color: #111111; border: 1px solid #cccccc; padding: 6px; }
"""


def scheme_registered(scheme):
    """Is an app installed that opens links like `whatsapp://`?"""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, scheme))
        return True
    except OSError:
        return False


def list_windows():
    """Rectangles (in real screen pixels) of the open windows, front-most first."""
    if sys.platform != "win32":
        return []
    user32 = ctypes.WinDLL("user32")
    dwmapi = ctypes.WinDLL("dwmapi")
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    for function in (user32.IsWindowVisible, user32.IsIconic):
        function.argtypes = [wintypes.HWND]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD,
                                             ctypes.c_void_p, wintypes.DWORD]
    found = []

    def visit(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        cloaked = ctypes.c_int(0)  # hidden windows, e.g. on another virtual desktop
        dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
        if cloaked.value:
            return True
        if user32.GetWindowLongW(hwnd, -20) & 0x20:  # click-through overlay
            return True
        name = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, name, 256)
        if name.value in ("Progman", "WorkerW"):  # the desktop itself
            return True
        rect = wintypes.RECT()
        if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect)) != 0:
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
        width, height = rect.right - rect.left, rect.bottom - rect.top
        if width > 20 and height > 20:
            found.append(QRect(rect.left, rect.top, width, height))
        return True

    user32.EnumWindows(callback_type(visit), 0)
    return found


class CaptureBar(QFrame):
    def __init__(self, session, parent):
        super().__init__(parent)
        self.session = session
        self.setObjectName("bar")
        self.setCursor(Qt.CursorShape.ArrowCursor)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(7, 4, 7, 4)
        layout.setSpacing(4)

        keys = QLabel(session.shortcut_label or "Snip")
        keys.setObjectName("keys")
        layout.addWidget(keys)
        layout.addWidget(self.divider())

        self.snip_button = self.button("photo", "Screenshot", checkable=True)
        self.snip_button.clicked.connect(lambda: session.set_tool("snip"))
        self.mode_button = self.button("rectangle", "Snipping mode")
        self.mode_button.clicked.connect(self.toggle_menu)
        self.color_button = self.button("dropper", "Color picker (C)", checkable=True)
        self.color_button.clicked.connect(lambda: session.set_tool("color"))
        self.text_button = self.button("text", "Text extractor (T)", checkable=True)
        self.text_button.clicked.connect(lambda: session.set_tool("text"))
        self.qr_button = self.button("qr", "QR code / barcode reader (Q)", checkable=True)
        self.qr_button.clicked.connect(lambda: session.set_tool("qr"))
        self.scroll_button = self.button("scroll", "Scrolling capture (R)", checkable=True)
        self.scroll_button.clicked.connect(lambda: session.set_tool("scroll"))
        for widget in (self.snip_button, self.mode_button, self.color_button, self.text_button,
                       self.qr_button, self.scroll_button):
            layout.addWidget(widget)
        layout.addWidget(self.divider())
        close = self.button("close", "Close (Esc)")
        close.clicked.connect(session.cancel)
        layout.addWidget(close)

        # The drop-down list of capture modes.
        self.menu = QFrame(parent)
        self.menu.setObjectName("menu")
        self.menu.setCursor(Qt.CursorShape.ArrowCursor)
        self.menu.setStyleSheet(BAR_STYLE)
        menu_layout = QVBoxLayout(self.menu)
        menu_layout.setContentsMargins(4, 4, 4, 4)
        menu_layout.setSpacing(2)
        self.mode_items = {}
        for key, title in MODES:
            item = QPushButton(icon(key), "  " + title)
            item.setIconSize(QSize(16, 16))
            item.setCheckable(True)
            item.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            item.clicked.connect(lambda _=False, k=key: self.choose(k))
            menu_layout.addWidget(item)
            self.mode_items[key] = item
        self.menu.hide()

        self.setStyleSheet(BAR_STYLE)
        self.refresh()
        self.adjustSize()

    def button(self, name, tip, checkable=False):
        button = QToolButton()
        button.setIcon(icon(name))
        button.setIconSize(QSize(18, 18))
        button.setFixedSize(32, 28)
        button.setToolTip(tip)
        button.setCheckable(checkable)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return button

    def divider(self):
        line = QFrame()
        line.setObjectName("divider")
        line.setFixedSize(1, 18)
        return line

    def toggle_menu(self):
        if self.menu.isVisible():
            self.menu.hide()
            return
        self.menu.adjustSize()
        below = self.mapTo(self.parentWidget(), QPoint(self.mode_button.x(), self.height() + 4))
        self.menu.move(below)
        self.menu.show()
        self.menu.raise_()

    def choose(self, mode):
        self.menu.hide()
        self.session.set_mode(mode, self.parentWidget())

    def refresh(self):
        self.snip_button.setChecked(self.session.tool == "snip")
        self.color_button.setChecked(self.session.tool == "color")
        self.text_button.setChecked(self.session.tool == "text")
        self.qr_button.setChecked(self.session.tool == "qr")
        self.scroll_button.setChecked(self.session.tool == "scroll")
        self.mode_button.setIcon(icon(self.session.mode))
        for key, item in self.mode_items.items():
            item.setChecked(key == self.session.mode)

    def mousePressEvent(self, event):
        event.accept()  # clicks on the bar must not start a selection


class EditBar(QFrame):
    """The tools that appear next to the selected area."""

    def __init__(self, session, parent):
        super().__init__(parent)
        self.session = session
        self.setObjectName("bar")
        self.setCursor(Qt.CursorShape.ArrowCursor)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(7, 5, 7, 5)
        outer.setSpacing(4)

        # Row 1: the drawing tools.
        top = QHBoxLayout()
        top.setSpacing(2)
        group = QButtonGroup(self)
        self.tool_buttons = {}
        for name, tip in EDIT_TOOLS:
            button = self.tool_button(name, tip)
            button.clicked.connect(lambda _=False, n=name: session.set_edit_tool(n))
            group.addButton(button)
            top.addWidget(button)
            self.tool_buttons[name] = button
        top.addSpacing(4)
        close = QToolButton()
        close.setIcon(icon("close"))
        close.setIconSize(QSize(16, 16))
        close.setFixedSize(26, 26)
        close.setToolTip("Close (Esc). Your latest edit is already on the clipboard")
        close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close.clicked.connect(session.cancel)
        top.addWidget(close)
        outer.addLayout(top)

        # Row 2: colors and size.
        bottom = QHBoxLayout()
        bottom.setSpacing(5)
        self.swatches = QButtonGroup(self)
        for value in COLORS:
            swatch = QPushButton()
            swatch.setCheckable(True)
            swatch.setFixedSize(16, 16)
            swatch.setToolTip(value.upper())
            swatch.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            swatch.setStyleSheet(
                f"QPushButton {{ background: {value}; border: 2px solid #555;"
                "border-radius: 8px; padding: 0; }"
                "QPushButton:checked { border: 2px solid #4cc2ff; }")
            swatch.clicked.connect(lambda _=False, v=value: session.set_color(v))
            self.swatches.addButton(swatch)
            bottom.addWidget(swatch)
            if value == COLORS[0]:
                swatch.setChecked(True)
        bottom.addSpacing(10)
        label = QLabel("Size / strength")
        label.setObjectName("small")
        bottom.addWidget(label)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(1, 20)
        slider.setValue(4)
        slider.setFixedWidth(110)
        slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        slider.valueChanged.connect(session.set_width)
        bottom.addWidget(slider)
        bottom.addStretch()
        outer.addLayout(bottom)

        # Row 3 (only while the sticker tool is on): the emoji to place.
        self.emoji_row = QWidget()
        emoji_layout = QHBoxLayout(self.emoji_row)
        emoji_layout.setContentsMargins(0, 0, 0, 0)
        emoji_layout.setSpacing(1)
        self.emoji_group = QButtonGroup(self)
        self.emoji_buttons = {}
        for emoji in EMOJIS:
            button = QToolButton()
            button.setObjectName("emoji")
            button.setText(emoji)
            button.setCheckable(True)
            button.setFixedSize(24, 26)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _=False, e=emoji: session.set_sticker(e))
            self.emoji_group.addButton(button)
            emoji_layout.addWidget(button)
            self.emoji_buttons[emoji] = button
        self.emoji_row.hide()
        outer.addWidget(self.emoji_row)

        # Row 4 (after pressing Share): where to send it.
        self.share_row = QWidget()
        share_layout = QHBoxLayout(self.share_row)
        share_layout.setContentsMargins(0, 0, 0, 0)
        share_layout.setSpacing(4)
        hint = QLabel("Opens the app. Then press Ctrl+V in a chat:")
        hint.setObjectName("small")
        share_layout.addWidget(hint)
        for key, (_, _, _, title) in SHARE_TARGETS.items():
            share_layout.addWidget(self.action(title, "Copy and open " + title,
                                               lambda k=key: session.share(k)))
        share_layout.addStretch()
        self.share_row.hide()
        outer.addWidget(self.share_row)

        # Row 5: actions.
        actions = QHBoxLayout()
        actions.setSpacing(4)
        self.undo_button = self.action("Undo", "Undo (Ctrl+Z)", session.undo)
        self.redo_button = self.action("Redo", "Redo (Ctrl+Y)", session.redo)
        actions.addWidget(self.undo_button)
        actions.addWidget(self.redo_button)
        actions.addSpacing(4)
        actions.addWidget(self.action("Auto-blur", "Find emails, phone numbers and card "
                                      "numbers and blur them", session.auto_blur,
                                      "autoblur"))
        actions.addWidget(self.action("QR", "Read the QR code / barcode in this area and "
                                      "copy its text", session.read_qr, "qr"))
        self.share_button = self.action("Share", "Send to WhatsApp, Messenger or Telegram",
                                        self.toggle_share)
        actions.addWidget(self.share_button)
        actions.addStretch()
        actions.addWidget(self.action("Save", "Save as a file (Ctrl+S)", session.save))
        done = self.action("Copy", "Copy and close (Enter)", session.finish_edit)
        done.setObjectName("primary")
        actions.addWidget(done)
        outer.addLayout(actions)

        self.status = QLabel("")
        self.status.setObjectName("status")
        self.status.hide()
        outer.addWidget(self.status)
        credit = QLabel(CREDIT)
        credit.setObjectName("credit")
        credit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(credit)

        self.setStyleSheet(BAR_STYLE)
        self.refresh()
        self.adjustSize()

    def tool_button(self, name, tip):
        button = QToolButton()
        button.setIcon(icon(name))
        button.setIconSize(QSize(18, 18))
        button.setFixedSize(30, 28)
        button.setToolTip(tip)
        button.setCheckable(True)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return button

    def action(self, text, tip, callback, icon_name=None):
        button = QPushButton(text)
        button.setObjectName("action")
        button.setToolTip(tip)
        if icon_name:
            button.setIcon(icon(icon_name))
            button.setIconSize(QSize(14, 14))
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(lambda _=False: callback())
        return button

    def toggle_share(self):
        self.share_row.setVisible(not self.share_row.isVisible())
        self.relayout()

    def set_status(self, text):
        self.status.setText(text)
        self.status.setVisible(bool(text))
        self.relayout()

    def relayout(self):
        self.adjustSize()
        overlay = self.parentWidget()
        if overlay is not None and hasattr(overlay, "place_edit_bar"):
            overlay.place_edit_bar()

    def refresh(self):
        marks = self.session.annotations
        for name, button in self.tool_buttons.items():
            button.setChecked(name == marks.tool)
        for emoji, button in self.emoji_buttons.items():
            button.setChecked(emoji == marks.sticker)
        want = marks.tool == "sticker"
        if self.emoji_row.isVisible() != want:
            self.emoji_row.setVisible(want)
            self.relayout()
        self.undo_button.setEnabled(bool(marks.history))
        self.redo_button.setEnabled(bool(marks.undone))

    def mousePressEvent(self, event):
        event.accept()  # clicks on the bar must not reach the picture below


class TextBox(QLineEdit):
    """The small box you type into when placing text. Enter = done, Esc = cancel."""
    cancelled = pyqtSignal()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
            return
        super().keyPressEvent(event)


HANDLE_CURSORS = {"tl": Qt.CursorShape.SizeFDiagCursor, "br": Qt.CursorShape.SizeFDiagCursor,
                  "tr": Qt.CursorShape.SizeBDiagCursor, "bl": Qt.CursorShape.SizeBDiagCursor,
                  "t": Qt.CursorShape.SizeVerCursor, "b": Qt.CursorShape.SizeVerCursor,
                  "l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor}


class Overlay(QWidget):
    """Covers one monitor with a frozen picture of itself."""

    def __init__(self, session, screen, image):
        super().__init__()
        self.session = session
        self.image = image  # in real pixels
        self.start = None
        self.current = None
        self.points = []
        self.bar = None
        self.edit_bar = None
        self.resizing = None
        self.moving_sel = None
        self.text_box = None
        self.text_anchor = None
        self.text_color = COLORS[0]
        self.text_size = 24
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.origin = screen.geometry().topLeft()

    def add_bar(self):
        self.bar = CaptureBar(self.session, self)
        self.place_bar()
        self.bar.show()

    def place_bar(self):
        if self.bar:
            self.bar.move((self.width() - self.bar.width()) // 2, 12)

    def resizeEvent(self, event):
        self.place_bar()

    # --- converting between window coordinates and picture pixels ---
    def scale_x(self):
        return self.image.width() / max(1, self.width())

    def scale_y(self):
        return self.image.height() / max(1, self.height())

    def to_image(self, point):
        x = min(max(point.x() * self.scale_x(), 0), self.image.width() - 1)
        y = min(max(point.y() * self.scale_y(), 0), self.image.height() - 1)
        return QPointF(x, y)

    def to_widget(self, rect):
        return QRectF(rect.x() / self.scale_x(), rect.y() / self.scale_y(),
                      rect.width() / self.scale_x(), rect.height() / self.scale_y())

    def selection(self):
        """The dragged area, in picture pixels."""
        a, b = self.to_image(self.start), self.to_image(self.current)
        return QRectF(a, b).normalized().toAlignedRect().intersected(self.image.rect())

    def window_at(self, point):
        pixel = self.to_image(point).toPoint()
        for rect in self.session.windows:
            local = rect.translated(-self.origin)
            if local.contains(pixel):
                return local.intersected(self.image.rect())
        return self.image.rect()

    def editing_here(self):
        return self.session.stage == "edit" and self is self.session.edit_overlay

    # --- the editing stage ---
    def enter_edit(self):
        self.start = None
        self.points = []
        if self.bar:
            self.bar.menu.hide()
            self.bar.hide()
        self.edit_bar = EditBar(self.session, self)
        self.place_edit_bar()
        self.edit_bar.show()
        self.setFocus()
        self.update()

    def sel_widget(self):
        return self.to_widget(self.session.sel)

    def place_edit_bar(self):
        if not self.edit_bar:
            return
        self.edit_bar.adjustSize()
        rect = self.sel_widget()
        bar = self.edit_bar
        x = int(rect.center().x() - bar.width() / 2)
        x = max(8, min(x, self.width() - bar.width() - 8))
        y = int(rect.bottom() + 8)
        if y + bar.height() > self.height() - 8:  # no room below: go above
            y = int(rect.top() - bar.height() - 8)
        if y < 8:  # no room above either: sit inside the area
            y = int(rect.bottom() - bar.height() - 8)
        y = max(8, min(y, self.height() - bar.height() - 8))
        bar.move(x, y)

    def handle_at(self, pos):
        rect = self.sel_widget()
        spots = {"tl": rect.topLeft(), "tr": rect.topRight(), "br": rect.bottomRight(),
                 "bl": rect.bottomLeft(), "t": QPointF(rect.center().x(), rect.top()),
                 "b": QPointF(rect.center().x(), rect.bottom()),
                 "l": QPointF(rect.left(), rect.center().y()),
                 "r": QPointF(rect.right(), rect.center().y())}
        for name, spot in spots.items():
            if abs(pos.x() - spot.x()) <= 8 and abs(pos.y() - spot.y()) <= 8:
                return name
        return None

    def resize_selection(self, name, point):
        rect = self.session.sel
        left, top, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
        if "l" in name:
            left = point.x()
        if "r" in name:
            right = point.x()
        if "t" in name:
            top = point.y()
        if "b" in name:
            bottom = point.y()
        new = QRectF(QPointF(left, top), QPointF(right, bottom)).normalized()
        if new.width() >= 8 and new.height() >= 8:
            self.session.sel = new.intersected(QRectF(self.image.rect()))

    def update_cursor(self, pos):
        pos = QPointF(pos)
        handle = self.handle_at(pos)
        if handle:
            self.setCursor(HANDLE_CURSORS[handle])
        elif not self.sel_widget().contains(pos):
            self.setCursor(Qt.CursorShape.ArrowCursor)
        else:
            tool = self.session.annotations.tool
            shapes = {"select": Qt.CursorShape.SizeAllCursor, "type": Qt.CursorShape.IBeamCursor,
                      "move": Qt.CursorShape.OpenHandCursor}
            self.setCursor(shapes.get(tool, Qt.CursorShape.CrossCursor))

    def press_edit(self, event):
        pos = event.position()
        self.commit_text()
        handle = self.handle_at(pos)
        if handle:
            self.resizing = handle
            return
        if not self.sel_widget().contains(pos):
            return
        marks = self.session.annotations
        if marks.tool == "select":
            self.moving_sel = self.to_image(pos)
        elif marks.tool == "type":
            self.begin_text(pos)
        elif marks.press(self.to_image(pos), self.scale_x()) and marks.moving:
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.update()

    def move_edit(self, event):
        pos = event.position()
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            self.update_cursor(pos)
            return
        point = self.to_image(pos)
        if self.resizing:
            self.resize_selection(self.resizing, point)
            self.place_edit_bar()
        elif self.moving_sel is not None:
            area = self.session.sel.translated(point.x() - self.moving_sel.x(),
                                               point.y() - self.moving_sel.y())
            area.moveTo(min(max(area.x(), 0), self.image.width() - area.width()),
                        min(max(area.y(), 0), self.image.height() - area.height()))
            self.session.sel = area
            self.moving_sel = point
            self.place_edit_bar()
        else:
            self.session.annotations.drag(point)
        self.update()

    def release_edit(self, event):
        changed = False
        if self.resizing or self.moving_sel is not None:
            self.resizing = None
            self.moving_sel = None
            changed = True
        elif self.session.annotations.release():
            changed = True
        if self.session.annotations.tool == "move":
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        if changed:
            self.session.after_edit()
        self.update()

    # --- text placed on the picture ---
    def begin_text(self, pos):
        marks = self.session.annotations
        scale = self.scale_x()
        self.text_anchor = self.to_image(pos)
        self.text_color = marks.color
        self.text_size = (marks.width_setting * 3 + 12) * scale
        box = TextBox(self)
        font = text_font(self.text_size / scale)
        box.setFont(font)
        box.setStyleSheet(f"QLineEdit {{ background: rgba(0, 0, 0, 90); color: {self.text_color};"
                          "border: 1px dashed #4cc2ff; padding: 0 4px; }")
        box.setPlaceholderText("Type, then press Enter")
        box.setFixedHeight(int(QFontMetricsF(font).height()) + 10)
        box.setFixedWidth(220)
        box.textChanged.connect(lambda text, b=box: b.setFixedWidth(
            max(220, int(QFontMetricsF(b.font()).horizontalAdvance(text)) + 40)))
        box.editingFinished.connect(self.commit_text)
        box.cancelled.connect(self.cancel_text)
        box.move(int(pos.x()), int(pos.y()))
        box.show()
        box.setFocus()
        self.text_box = box

    def commit_text(self):
        box, self.text_box = self.text_box, None
        if box is None:
            return
        text = box.text().strip()
        box.hide()
        box.deleteLater()
        if text:
            self.session.annotations.add_text(self.text_anchor, text, self.text_color,
                                              self.text_size)
            self.session.after_edit()
            self.update()

    def cancel_text(self):
        box, self.text_box = self.text_box, None
        if box is not None:
            box.hide()
            box.deleteLater()
        self.setFocus()

    # --- drawing ---
    def paintEvent(self, event):
        p = QPainter(self)
        full = QRectF(self.rect())
        source = QRectF(self.image.rect())
        p.drawImage(full, self.image, source)
        if self.session.stage == "edit":
            if self.editing_here():
                self.paint_edit(p, full)
            else:
                p.fillRect(self.rect(), QColor(0, 0, 0, 130))
            return
        tool, mode = self.session.tool, self.session.mode
        if tool != "color":
            p.fillRect(self.rect(), QColor(0, 0, 0, 110))
        outline = QPen(QColor("white"), 2)

        if tool == "snip" and mode == "window":
            if self.current is not None and self.underMouse():
                self.reveal(p, self.window_at(self.current), QPen(QColor("#4cc2ff"), 4))
        elif tool == "snip" and mode == "freeform":
            if len(self.points) > 1:
                path = QPainterPath(self.points[0])
                for point in self.points[1:]:
                    path.lineTo(point)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.setPen(outline)
                p.drawPath(path)
        elif tool in ("snip", "text", "qr", "scroll") and self.start is not None:
            self.reveal(p, self.selection(), outline)
        elif tool == "color" and self.current is not None and self.underMouse():
            self.draw_loupe(p)

        hints = {"color": "Click any pixel to copy its HEX color code",
                 "text": "Drag over text to copy it",
                 "qr": "Drag over a QR code or barcode to copy what it says",
                 "scroll": "Drag over the scrolling area. Keep the mouse still. Esc stops"}
        if tool in hints and self.bar:
            box = QRect(0, self.height() - 80, self.width(), 36)
            width = p.fontMetrics().horizontalAdvance(hints[tool]) + 32
            pill = QRect((self.width() - width) // 2, box.y(), width, box.height())
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#1f1f1f"))
            p.drawRoundedRect(pill, 8, 8)
            p.setPen(QColor("white"))
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, hints[tool])
        if self.bar and tool != "color":  # the credit line, always visible
            p.setPen(QColor(255, 255, 255, 150))
            p.drawText(QRect(0, self.height() - 32, self.width(), 20),
                       Qt.AlignmentFlag.AlignCenter, CREDIT)

    def paint_edit(self, p, full):
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.scale(self.width() / self.image.width(), self.height() / self.image.height())
        self.session.annotations.paint(p, self.image)
        p.restore()

        sel = self.sel_widget()
        dim = QPainterPath()  # everything except the selected area
        dim.addRect(full)
        dim.addRect(sel)
        p.fillPath(dim, QColor(0, 0, 0, 130))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#4cc2ff"), 1.5))
        p.drawRect(sel)

        p.setPen(QPen(QColor("#202020"), 1))
        p.setBrush(QColor("white"))
        for spot in (sel.topLeft(), sel.topRight(), sel.bottomRight(), sel.bottomLeft(),
                     QPointF(sel.center().x(), sel.top()), QPointF(sel.center().x(), sel.bottom()),
                     QPointF(sel.left(), sel.center().y()), QPointF(sel.right(), sel.center().y())):
            p.drawRect(QRectF(spot.x() - 4, spot.y() - 4, 8, 8))

        size = self.session.sel
        label = f"{int(size.width())} x {int(size.height())}"
        width = p.fontMetrics().horizontalAdvance(label) + 14
        top = sel.top() - 24 if sel.top() > 30 else sel.top() + 6
        pill = QRectF(sel.left() + (0 if sel.top() > 30 else 6), top, width, 18)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1f1f1f"))
        p.drawRoundedRect(pill, 5, 5)
        p.setPen(QColor("white"))
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, label)

    def reveal(self, p, rect, pen):
        target = self.to_widget(rect)
        p.drawImage(target, self.image, QRectF(rect))
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(target)

    def draw_loupe(self, p):
        pixel = self.to_image(self.current).toPoint()
        color = self.image.pixelColor(pixel)
        size = 132
        x, y = self.current.x() + 22, self.current.y() + 22
        if x + size > self.width():
            x = self.current.x() - 22 - size
        if y + size + 36 > self.height():
            y = self.current.y() - 58 - size
        area = QRectF(x, y, size, size)
        p.fillRect(area, QColor("black"))
        p.drawImage(area, self.image, QRectF(pixel.x() - 5, pixel.y() - 5, 11, 11))
        cell = size / 11
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("white"), 2))
        p.drawRect(QRectF(x + cell * 5, y + cell * 5, cell, cell))
        p.drawRect(area)
        label = QRectF(x, y + size, size, 36)
        p.fillRect(label, QColor("#1f1f1f"))
        p.fillRect(QRectF(x + 10, y + size + 9, 18, 18), color)
        p.setPen(QColor("white"))
        p.drawText(label.adjusted(36, 0, 0, 0), Qt.AlignmentFlag.AlignCenter,
                   color.name().upper())

    # --- mouse and keyboard ---
    def mousePressEvent(self, event):
        if self.session.stage == "edit":
            if self.editing_here() and event.button() == Qt.MouseButton.LeftButton:
                self.press_edit(event)
            return
        if event.button() == Qt.MouseButton.RightButton:
            self.session.cancel()
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.bar and self.bar.menu.isVisible():
            self.bar.menu.hide()
            return
        position = event.position()
        self.current = position
        if self.session.tool == "color":
            color = self.image.pixelColor(self.to_image(position).toPoint())
            self.session.finish_color(color.name().upper())
        elif self.session.tool == "snip" and self.session.mode == "window":
            self.session.pick(self, self.window_at(position))
        elif self.session.tool == "snip" and self.session.mode == "fullscreen":
            self.session.pick(self, self.image.rect())
        else:
            self.start = position
            self.points = [position]
            if self.bar:
                self.bar.hide()

    def mouseMoveEvent(self, event):
        if self.session.stage == "edit":
            if self.editing_here():
                self.move_edit(event)
            return
        self.current = event.position()
        if self.start is not None and self.session.mode == "freeform":
            self.points.append(self.current)
        self.update()

    def mouseReleaseEvent(self, event):
        if self.session.stage == "edit":
            if self.editing_here() and event.button() == Qt.MouseButton.LeftButton:
                self.release_edit(event)
            return
        if event.button() != Qt.MouseButton.LeftButton or self.start is None:
            return
        self.current = event.position()
        tool = self.session.tool
        if tool == "snip" and self.session.mode == "freeform":
            shape = self.freeform_shape()
            self.reset()
            if shape is None:  # just a click: let the user try again
                return
            polygon, rect = shape
            self.session.begin_edit(self, rect, polygon)
            return
        rect = self.selection()
        big_enough = rect.width() > 4 and rect.height() > 4
        self.reset()
        if not big_enough:
            return
        if tool == "text":
            self.session.finish_text(self.image.copy(rect))
        elif tool == "qr":
            self.session.finish_qr(self.image.copy(rect))
        elif tool == "scroll":
            self.session.finish_scroll(self, rect)
        else:
            self.session.pick(self, rect)

    def freeform_shape(self):
        polygon = QPolygonF([self.to_image(point) for point in self.points])
        rect = polygon.boundingRect().toAlignedRect().intersected(self.image.rect())
        if len(self.points) < 3 or rect.width() < 5 or rect.height() < 5:
            return None
        return polygon, rect

    def reset(self):
        self.start = None
        self.points = []
        if self.bar:
            self.bar.show()
        self.update()

    def leaveEvent(self, event):
        self.update()

    def keyPressEvent(self, event):
        key = event.key()
        if self.session.stage == "edit":
            self.edit_key(event)
            return
        if key == Qt.Key.Key_Escape:
            self.session.cancel()
        elif key == Qt.Key.Key_C:
            self.session.set_tool("color")
        elif key == Qt.Key.Key_T:
            self.session.set_tool("text")
        elif key == Qt.Key.Key_Q:
            self.session.set_tool("qr")
        elif key == Qt.Key.Key_R:
            self.session.set_tool("scroll")

    def edit_key(self, event):
        key = event.key()
        ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if key == Qt.Key.Key_Escape:
            self.session.cancel()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.session.finish_edit()
        elif ctrl and key == Qt.Key.Key_Z:
            self.session.redo() if shift else self.session.undo()
        elif ctrl and key == Qt.Key.Key_Y:
            self.session.redo()
        elif ctrl and key == Qt.Key.Key_C:
            self.session.finish_edit()
        elif ctrl and key == Qt.Key.Key_S:
            self.session.save()
        elif not ctrl and event.text().upper() in TOOL_KEYS:
            self.session.set_edit_tool(TOOL_KEYS[event.text().upper()])

    def closeEvent(self, event):
        super().closeEvent(event)
        self.session.cancel()  # e.g. Alt+F4


class CaptureSession(QObject):
    """One capture: from pressing the shortcut until something is picked."""
    image_captured = pyqtSignal(QImage)
    text_area_captured = pyqtSignal(QImage)
    color_captured = pyqtSignal(str)
    qr_area_captured = pyqtSignal(QImage)
    scroll_area_captured = pyqtSignal(object, QRect, QPoint)  # screen, area, centre on screen
    notice = pyqtSignal(str)
    ended = pyqtSignal()

    def __init__(self, shortcut_label):
        super().__init__()
        self.shortcut_label = shortcut_label
        self.mode = "rectangle"
        self.tool = "snip"
        self.stage = "pick"  # "pick" while choosing an area, "edit" while marking it up
        self.windows = []
        self.overlays = []
        self.active = False
        self.edit_overlay = None
        self.annotations = None
        self.sel = None  # the chosen area, in screenshot pixels
        self.mask = None  # the outline for freeform snips
        self.ocr_languages = None  # set by the app, used by Auto-blur
        self.sensitive = SensitiveWorker()
        self.sensitive.found.connect(self.on_sensitive)
        self.finding = False

    def start(self):
        cursor = QCursor.pos()
        self.windows = list_windows()
        shots = []
        for screen in QGuiApplication.screens():  # photograph first, then cover
            image = screen.grabWindow(0).toImage().convertToFormat(QImage.Format.Format_RGB32)
            image.setDevicePixelRatio(1.0)
            if not image.isNull():
                shots.append((screen, image))
        if not shots:
            self.ended.emit()
            return
        self.active = True
        main = None
        for screen, image in shots:
            overlay = Overlay(self, screen, image)
            self.overlays.append(overlay)
            if screen.geometry().contains(cursor):
                main = overlay
        main = main or self.overlays[0]
        main.add_bar()
        for overlay in self.overlays:
            overlay.showFullScreen()
        main.raise_()
        main.activateWindow()
        main.setFocus()
        if sys.platform == "win32":
            ctypes.windll.user32.SetForegroundWindow(wintypes.HWND(int(main.winId())))

    def refresh(self):
        for overlay in self.overlays:
            overlay.start = None
            overlay.points = []
            if overlay.bar:
                overlay.bar.refresh()
            overlay.update()

    def set_tool(self, tool):
        if self.stage == "pick":
            self.tool = tool
            self.refresh()

    def set_mode(self, mode, overlay):
        self.mode = mode
        self.tool = "snip"
        self.refresh()
        if mode == "fullscreen":
            self.pick(overlay, overlay.image.rect())

    def pick(self, overlay, rect):
        """An area was chosen: it is copied at once and can be marked up right here."""
        self.begin_edit(overlay, rect)

    # --- the editing stage ---
    def begin_edit(self, overlay, rect, mask=None):
        self.stage = "edit"
        self.edit_overlay = overlay
        self.sel = QRectF(rect)
        self.mask = mask
        self.annotations = Annotations()
        overlay.enter_edit()
        for other in self.overlays:
            other.update()
        self.copy_current()  # the clipboard is filled the moment the area is chosen

    def render_result(self):
        """The chosen area with every mark on it, at full quality."""
        base = self.edit_overlay.image
        canvas = base.copy()
        p = QPainter(canvas)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.annotations.paint(p, base)  # blur and pixelate always use the original picture
        p.end()
        rect = self.sel.toAlignedRect().intersected(base.rect())
        cropped = canvas.copy(rect)
        if self.mask is None:
            return cropped
        result = QImage(rect.size(), QImage.Format.Format_RGB32)
        result.fill(QColor("white"))
        path = QPainterPath()
        path.addPolygon(self.mask.translated(-QPointF(rect.topLeft())))
        path.closeSubpath()
        q = QPainter(result)
        q.setClipPath(path)
        q.drawImage(0, 0, cropped)
        q.end()
        return result

    def copy_current(self):
        QGuiApplication.clipboard().setImage(self.render_result())

    def after_edit(self):
        """Keeps the clipboard equal to what is on the screen."""
        self.copy_current()
        if self.edit_overlay and self.edit_overlay.edit_bar:
            self.edit_overlay.edit_bar.refresh()
        self.refresh_view()

    def refresh_view(self):
        if self.edit_overlay:
            self.edit_overlay.update()

    def set_edit_tool(self, name):
        if self.stage != "edit":
            return
        self.edit_overlay.commit_text()
        self.annotations.tool = name
        self.edit_overlay.edit_bar.refresh()
        self.edit_overlay.update_cursor(self.edit_overlay.mapFromGlobal(QCursor.pos()))

    def set_sticker(self, emoji):
        self.annotations.sticker = emoji
        self.set_edit_tool("sticker")

    def status(self, text):
        if self.edit_overlay and self.edit_overlay.edit_bar:
            self.edit_overlay.edit_bar.set_status(text)

    # --- Auto-blur, QR and sharing ---
    def auto_blur(self):
        if self.stage != "edit" or self.finding:
            return
        self.edit_overlay.commit_text()
        area = self.sel.toAlignedRect().intersected(self.edit_overlay.image.rect())
        self.finding = True
        self.status("Looking for emails, phone numbers and card numbers...")
        self.sensitive.start(self.edit_overlay.image.copy(area), self.ocr_languages)

    def on_sensitive(self, rects, error):
        self.finding = False
        if not self.active or self.stage != "edit":
            return
        if error:
            self.status("Auto-blur could not read the text: " + error[:120])
            return
        if not rects:
            self.status("Nothing sensitive found. You can still blur by hand (U).")
            return
        offset = self.sel.toAlignedRect().topLeft()
        shapes = []
        for rect in rects:
            rect = rect.translated(offset)
            shapes.append({"kind": "blur", "color": self.annotations.color, "width": 5,
                           "points": [QPointF(rect.topLeft()), QPointF(rect.bottomRight())]})
        self.annotations.add_many(shapes)
        self.after_edit()
        self.status(f"Blurred {len(shapes)} item(s). Move them (V) or erase them (Z) if "
                    "needed. Ctrl+Z undoes all.")

    def read_qr(self):
        if self.stage != "edit":
            return
        self.edit_overlay.commit_text()
        area = self.sel.toAlignedRect().intersected(self.edit_overlay.image.rect())
        self.finish_qr(self.edit_overlay.image.copy(area))

    def share(self, target):
        if self.stage != "edit":
            return
        scheme, app_url, web_url, title = SHARE_TARGETS[target]
        self.finish_edit(f"Screenshot copied. Open a chat in {title} and press Ctrl+V.")
        if scheme_registered(scheme):
            QDesktopServices.openUrl(QUrl(app_url))
        else:
            QDesktopServices.openUrl(QUrl(web_url))

    def set_color(self, value):
        self.annotations.color = value

    def set_width(self, value):
        self.annotations.width_setting = value

    def undo(self):
        self.edit_overlay.commit_text()
        if self.annotations.undo():
            self.after_edit()

    def redo(self):
        if self.annotations.redo():
            self.after_edit()

    def finish_edit(self, note=None):
        """Copy the result and close."""
        if self.stage != "edit" or not self.active:
            return
        self.edit_overlay.commit_text()
        image = self.render_result()
        if self.close():
            self.image_captured.emit(image)
            if note:
                self.notice.emit(note)
            self.ended.emit()

    def save(self):
        if self.stage != "edit":
            return
        self.edit_overlay.commit_text()
        image = self.render_result()
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
        name = "SnipIQ " + datetime.now().strftime("%Y-%m-%d %H-%M-%S") + ".png"
        for overlay in self.overlays:  # the file window would otherwise hide behind them
            overlay.hide()
        path, chosen = QFileDialog.getSaveFileName(
            None, "Save screenshot", os.path.join(folder, name),
            "PNG image (*.png);;JPEG image (*.jpg)")
        saved = False
        if path:
            if not path.lower().endswith((".png", ".jpg", ".jpeg")):
                path += ".jpg" if "jpg" in chosen else ".png"
            quality = 100 if path.lower().endswith((".jpg", ".jpeg")) else -1
            saved = image.save(path, None, quality)
            if not saved:
                QMessageBox.warning(None, "Save failed", "Could not save the file there.")
        if saved:
            self.finish_edit("Saved: " + path)
            return
        for overlay in self.overlays:  # cancelled: go back to marking up
            overlay.showFullScreen()
        self.edit_overlay.raise_()
        self.edit_overlay.activateWindow()
        self.edit_overlay.setFocus()

    # --- ending ---
    def close(self):
        if not self.active:
            return False
        self.active = False
        for overlay in self.overlays:
            overlay.hide()
            overlay.close()
        return True

    def cancel(self):
        if self.close():
            self.ended.emit()

    def finish_image(self, image):
        if self.close():
            self.image_captured.emit(image)
            self.ended.emit()

    def finish_text(self, image):
        if self.close():
            self.text_area_captured.emit(image)
            self.ended.emit()

    def finish_qr(self, image):
        if self.close():
            self.qr_area_captured.emit(image)
            self.ended.emit()

    def finish_scroll(self, overlay, rect):
        centre = overlay.origin + overlay.to_widget(rect).center().toPoint()
        screen = overlay.screen()
        if self.close():
            self.scroll_area_captured.emit(screen, QRect(rect), centre)
            self.ended.emit()

    def finish_color(self, code):
        if self.close():
            self.color_captured.emit(code)
            self.ended.emit()
