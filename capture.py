"""The frozen, dimmed screen with the floating dark capture bar."""
import ctypes
import sys
from ctypes import wintypes

from PyQt6.QtCore import QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (QColor, QCursor, QGuiApplication, QImage, QPainter, QPainterPath,
                         QPen, QPolygonF)
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QToolButton,
                             QVBoxLayout, QWidget)

from icons import icon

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
QToolTip { background: #f5f5f5; color: #111111; border: 1px solid #cccccc; padding: 6px; }
"""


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
        self.editor_button = self.button("editor", "Open the editor after a snip (on / off)",
                                         checkable=True)
        self.editor_button.setChecked(session.open_editor)
        self.editor_button.clicked.connect(session.set_open_editor)
        self.color_button = self.button("dropper", "Color picker (C)", checkable=True)
        self.color_button.clicked.connect(lambda: session.set_tool("color"))
        self.text_button = self.button("text", "Text extractor (T)", checkable=True)
        self.text_button.clicked.connect(lambda: session.set_tool("text"))
        for widget in (self.snip_button, self.mode_button, self.editor_button,
                       self.color_button, self.text_button):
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
        self.mode_button.setIcon(icon(self.session.mode))
        for key, item in self.mode_items.items():
            item.setChecked(key == self.session.mode)

    def mousePressEvent(self, event):
        event.accept()  # clicks on the bar must not start a selection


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

    # --- drawing ---
    def paintEvent(self, event):
        p = QPainter(self)
        full = QRectF(self.rect())
        source = QRectF(self.image.rect())
        p.drawImage(full, self.image, source)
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
        elif tool in ("snip", "text") and self.start is not None:
            self.reveal(p, self.selection(), outline)
        elif tool == "color" and self.current is not None and self.underMouse():
            self.draw_loupe(p)

        hints = {"color": "Click any pixel to copy its HEX color code",
                 "text": "Drag over text to copy it"}
        if tool in hints and self.bar:
            box = QRect(0, self.height() - 80, self.width(), 36)
            width = p.fontMetrics().horizontalAdvance(hints[tool]) + 32
            pill = QRect((self.width() - width) // 2, box.y(), width, box.height())
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#1f1f1f"))
            p.drawRoundedRect(pill, 8, 8)
            p.setPen(QColor("white"))
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, hints[tool])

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
            self.session.finish_image(self.image.copy(self.window_at(position)))
        elif self.session.tool == "snip" and self.session.mode == "fullscreen":
            self.session.finish_image(self.image.copy())
        else:
            self.start = position
            self.points = [position]
            if self.bar:
                self.bar.hide()

    def mouseMoveEvent(self, event):
        self.current = event.position()
        if self.start is not None and self.session.mode == "freeform":
            self.points.append(self.current)
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.start is None:
            return
        self.current = event.position()
        if self.session.tool == "snip" and self.session.mode == "freeform":
            result = self.cut_freeform()
        else:
            rect = self.selection()
            result = self.image.copy(rect) if rect.width() > 4 and rect.height() > 4 else None
        self.reset()
        if result is None:  # just a click: let the user try again
            return
        if self.session.tool == "text":
            self.session.finish_text(result)
        else:
            self.session.finish_image(result)

    def cut_freeform(self):
        polygon = QPolygonF([self.to_image(point) for point in self.points])
        rect = polygon.boundingRect().toAlignedRect().intersected(self.image.rect())
        if len(self.points) < 3 or rect.width() < 5 or rect.height() < 5:
            return None
        result = QImage(rect.size(), QImage.Format.Format_RGB32)
        result.fill(QColor("white"))  # white outside the shape pastes well everywhere
        path = QPainterPath()
        path.addPolygon(polygon.translated(-QPointF(rect.topLeft())))
        path.closeSubpath()
        p = QPainter(result)
        p.setClipPath(path)
        p.drawImage(QPoint(0, 0), self.image, rect)
        p.end()
        return result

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
        if key == Qt.Key.Key_Escape:
            self.session.cancel()
        elif key == Qt.Key.Key_C:
            self.session.set_tool("color")
        elif key == Qt.Key.Key_T:
            self.session.set_tool("text")

    def closeEvent(self, event):
        super().closeEvent(event)
        self.session.cancel()  # e.g. Alt+F4


class CaptureSession(QObject):
    """One capture: from pressing the shortcut until something is picked."""
    image_captured = pyqtSignal(QImage)
    text_area_captured = pyqtSignal(QImage)
    color_captured = pyqtSignal(str)
    ended = pyqtSignal()

    def __init__(self, shortcut_label, open_editor):
        super().__init__()
        self.shortcut_label = shortcut_label
        self.open_editor = open_editor
        self.mode = "rectangle"
        self.tool = "snip"
        self.windows = []
        self.overlays = []
        self.active = False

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
        self.tool = tool
        self.refresh()

    def set_mode(self, mode, overlay):
        self.mode = mode
        self.tool = "snip"
        self.refresh()
        if mode == "fullscreen":
            self.finish_image(overlay.image.copy())

    def set_open_editor(self, checked):
        self.open_editor = checked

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

    def finish_color(self, code):
        if self.close():
            self.color_captured.emit(code)
            self.ended.emit()
