"""The dark editor window for drawing on a screenshot."""
import math
import os
from datetime import datetime

from PyQt6.QtCore import QPointF, QRectF, QSize, QStandardPaths, Qt, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QFontMetricsF, QGuiApplication, QImage, QKeySequence,
                         QPainter, QPainterPath, QPen, QPolygonF, QShortcut)
from PyQt6.QtWidgets import (QButtonGroup, QColorDialog, QFileDialog, QFrame, QHBoxLayout,
                             QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
                             QSlider,
                             QToolButton, QVBoxLayout, QWidget)

from icons import app_icon, icon

TOOLS = [("pen", "Pen (P)", "P"), ("highlighter", "Highlighter (H)", "H"),
         ("line", "Line (L)", "L"), ("arrow", "Arrow (A)", "A"),
         ("box", "Box / Rectangle (B)", "B"), ("type", "Text (T)", "T"),
         ("move", "Move marks and text (V)", "V")]
COLORS = ["#e81123", "#ff8c00", "#ffe600", "#16c60c", "#0078d4", "#8e44ad",
          "#000000", "#ffffff"]
CREDIT = "Handcrafted with \u2764\ufe0f by Md Jahid Hasan Emon"

# Compact buttons for the editor window.
EDITOR_STYLE = """
QPushButton, QToolButton { padding: 3px 9px; font-size: 12px; border-radius: 4px; }
QToolButton { padding: 3px 5px; }
QToolButton:checked { border-bottom: 2px solid #4cc2ff; }
QLabel { font-size: 12px; }
QLabel#credit { color: #9a9a9a; font-size: 11px; padding: 4px; background: #202020; }
"""


def text_font(size):
    font = QFont("Segoe UI")
    font.setPixelSize(max(6, int(size)))
    font.setBold(True)
    return font


def draw_shape(p, shape):
    kind, points = shape["kind"], shape["points"]
    if kind == "type":
        font = text_font(shape["width"])
        p.setFont(font)
        p.setPen(QColor(shape["color"]))
        p.drawText(QPointF(points[0].x(), points[0].y() + QFontMetricsF(font).ascent()),
                   shape["text"])
        return
    color, width = QColor(shape["color"]), shape["width"]
    cap = Qt.PenCapStyle.RoundCap
    if kind == "highlighter":
        color.setAlpha(100)
        width *= 4
        cap = Qt.PenCapStyle.FlatCap
    pen = QPen(color, width, Qt.PenStyle.SolidLine, cap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    start, end = points[0], points[-1]
    if kind in ("pen", "highlighter"):
        if len(points) == 1:
            p.drawPoint(start)
            return
        path = QPainterPath(start)
        for point in points[1:]:
            path.lineTo(point)
        p.drawPath(path)
    elif kind == "line":
        p.drawLine(start, end)
    elif kind == "box":
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        p.setPen(pen)
        p.drawRect(QRectF(start, end).normalized())
    elif kind == "arrow":
        dx, dy = end.x() - start.x(), end.y() - start.y()
        length = math.hypot(dx, dy)
        if length < 2:
            return
        ux, uy = dx / length, dy / length
        head = min(width * 4 + 6, length)
        base = QPointF(end.x() - ux * head, end.y() - uy * head)
        p.drawLine(start, base)
        side = head * 0.55
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawPolygon(QPolygonF([end,
                                 QPointF(base.x() - uy * side, base.y() + ux * side),
                                 QPointF(base.x() + uy * side, base.y() - ux * side)]))


def segment_distance(pt, a, b):
    dx, dy = b.x() - a.x(), b.y() - a.y()
    length2 = dx * dx + dy * dy
    if length2 == 0:
        return math.hypot(pt.x() - a.x(), pt.y() - a.y())
    t = max(0.0, min(1.0, ((pt.x() - a.x()) * dx + (pt.y() - a.y()) * dy) / length2))
    return math.hypot(pt.x() - (a.x() + t * dx), pt.y() - (a.y() + t * dy))


def hit_shape(shape, pt, slack):
    """Is the point on (or close to) this drawing?"""
    kind, points = shape["kind"], shape["points"]
    if kind == "type":
        metrics = QFontMetricsF(text_font(shape["width"]))
        rect = QRectF(points[0].x(), points[0].y(),
                      metrics.horizontalAdvance(shape["text"]), metrics.height())
        return rect.adjusted(-slack, -slack, slack, slack).contains(pt)
    reach = shape["width"] * (4 if kind == "highlighter" else 1) / 2 + slack
    if kind == "box":
        box = QRectF(points[0], points[-1]).normalized()
        return box.adjusted(-reach, -reach, reach, reach).contains(pt)
    if len(points) == 1:
        return math.hypot(pt.x() - points[0].x(), pt.y() - points[0].y()) <= reach
    return any(segment_distance(pt, a, b) <= reach for a, b in zip(points, points[1:]))


def shift_shape(shape, dx, dy):
    shape["points"] = [QPointF(p.x() + dx, p.y() + dy) for p in shape["points"]]


class TextBox(QLineEdit):
    """The small box you type into when placing text. Enter = done, Esc = cancel."""
    cancelled = pyqtSignal()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
            return
        super().keyPressEvent(event)


class Canvas(QWidget):
    changed = pyqtSignal()

    def __init__(self, image):
        super().__init__()
        self.image = image
        self.shapes = []
        self.history = []  # what was done: ("add", shape) or ("move", shape, dx, dy)
        self.undone = []
        self.active = None
        self.moving = None
        self.move_last = None
        self.move_total = [0.0, 0.0]
        self.tool = "pen"
        self.color = COLORS[0]
        self.width_setting = 4
        self.dirty = False
        self.text_box = None
        self.preview = None  # a sharp, shrunk copy for showing big screenshots
        self.preview_size = None
        self.text_anchor = None
        self.text_color = self.color
        self.text_size = 24
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMinimumSize(300, 200)

    def set_tool(self, name):
        self.commit_text()
        self.tool = name
        cursors = {"type": Qt.CursorShape.IBeamCursor, "move": Qt.CursorShape.OpenHandCursor}
        self.setCursor(cursors.get(name, Qt.CursorShape.CrossCursor))

    def add_shape(self, shape):
        self.shapes.append(shape)
        self.history.append(("add", shape))
        self.undone.clear()
        self.dirty = True

    def begin_text(self, position):
        """Opens a box at the clicked spot; the text is added when the user presses Enter."""
        self.commit_text()
        zoom = self.view()[1]
        self.text_anchor = self.to_image(position)
        self.text_color = self.color
        self.text_size = (self.width_setting * 3 + 12) * max(1.0, self.devicePixelRatioF())
        box = TextBox(self)
        font = text_font(self.text_size * zoom)
        box.setFont(font)
        box.setStyleSheet(f"QLineEdit {{ background: rgba(0, 0, 0, 90); color: {self.text_color};"
                          "border: 1px dashed #4cc2ff; padding: 0 4px; }")
        box.setPlaceholderText("Type, then press Enter")
        height = int(QFontMetricsF(font).height()) + 10
        box.setFixedHeight(height)
        box.setFixedWidth(220)
        box.textChanged.connect(lambda text, b=box: b.setFixedWidth(
            max(220, int(QFontMetricsF(b.font()).horizontalAdvance(text)) + 40)))
        box.editingFinished.connect(self.commit_text)
        box.cancelled.connect(self.cancel_text)
        box.move(int(position.x()), int(position.y()))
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
            self.add_shape({"kind": "type", "color": self.text_color,
                            "width": self.text_size, "text": text,
                            "points": [self.text_anchor]})
            self.update()
            self.changed.emit()

    def cancel_text(self):
        box, self.text_box = self.text_box, None
        if box is not None:
            box.hide()
            box.deleteLater()

    def view(self):
        """Where the picture sits inside the widget, and its zoom level."""
        ratio = self.devicePixelRatioF()
        zoom = min(1 / ratio, (self.width() - 24) / self.image.width(),
                   (self.height() - 24) / self.image.height())
        zoom = max(zoom, 0.01)
        w, h = self.image.width() * zoom, self.image.height() * zoom
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h), zoom

    def to_image(self, point):
        area, zoom = self.view()
        x = min(max((point.x() - area.x()) / zoom, 0), self.image.width())
        y = min(max((point.y() - area.y()) / zoom, 0), self.image.height())
        return QPointF(x, y)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#141414"))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        area, zoom = self.view()
        ratio = self.devicePixelRatioF()
        wanted = QSize(round(area.width() * ratio), round(area.height() * ratio))
        if wanted.width() < self.image.width():
            # Shrinking in one step looks jagged, so make a smooth copy once and reuse it.
            if self.preview_size != wanted:
                self.preview = self.image.scaled(
                    wanted, Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation)
                self.preview_size = wanted
            p.drawImage(area, self.preview, QRectF(self.preview.rect()))
        else:
            p.drawImage(area, self.image, QRectF(self.image.rect()))
        p.translate(area.topLeft())
        p.scale(zoom, zoom)
        p.setClipRect(QRectF(self.image.rect()))
        for shape in self.shapes + ([self.active] if self.active else []):
            draw_shape(p, shape)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if not self.view()[0].contains(event.position()):
            self.commit_text()
            return
        if self.tool == "type":
            self.begin_text(event.position())
            return
        self.commit_text()
        if self.tool == "move":
            point = self.to_image(event.position())
            slack = 8 / self.view()[1]
            for shape in reversed(self.shapes):  # the top-most drawing first
                if hit_shape(shape, point, slack):
                    self.moving, self.move_last = shape, point
                    self.move_total = [0.0, 0.0]
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
                    break
            return
        # Keep line thickness comfortable on high resolution screens.
        width = self.width_setting * max(1.0, self.devicePixelRatioF())
        self.active = {"kind": self.tool, "color": self.color, "width": width,
                       "points": [self.to_image(event.position())]}
        self.update()

    def mouseMoveEvent(self, event):
        if self.moving:
            point = self.to_image(event.position())
            dx, dy = point.x() - self.move_last.x(), point.y() - self.move_last.y()
            shift_shape(self.moving, dx, dy)
            self.move_total[0] += dx
            self.move_total[1] += dy
            self.move_last = point
            self.update()
            return
        if not self.active:
            return
        point = self.to_image(event.position())
        if self.active["kind"] in ("pen", "highlighter"):
            self.active["points"].append(point)
        else:
            self.active["points"] = [self.active["points"][0], point]
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.moving:
            dx, dy = self.move_total
            if abs(dx) > 0.5 or abs(dy) > 0.5:
                self.history.append(("move", self.moving, dx, dy))
                self.undone.clear()
                self.dirty = True
            self.moving = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.update()
            self.changed.emit()
            return
        if not self.active:
            return
        is_freehand = self.active["kind"] in ("pen", "highlighter")
        if is_freehand or len(self.active["points"]) > 1:
            self.add_shape(self.active)
        self.active = None
        self.update()
        self.changed.emit()

    def apply(self, action, forward):
        """Does or reverses one step from the history."""
        kind, shape = action[0], action[1]
        if kind == "add":
            if forward:
                self.shapes.append(shape)
            else:
                self.shapes = [item for item in self.shapes if item is not shape]
        else:
            sign = 1 if forward else -1
            shift_shape(shape, sign * action[2], sign * action[3])

    def undo(self):
        self.commit_text()
        if self.history:
            action = self.history.pop()
            self.apply(action, forward=False)
            self.undone.append(action)
            self.dirty = True
            self.update()
            self.changed.emit()

    def redo(self):
        if self.undone:
            action = self.undone.pop()
            self.apply(action, forward=True)
            self.history.append(action)
            self.dirty = True
            self.update()
            self.changed.emit()

    def result(self):
        """The screenshot with all drawings on it, at full quality."""
        self.commit_text()
        output = self.image.convertToFormat(QImage.Format.Format_RGB32)
        p = QPainter(output)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for shape in self.shapes:
            draw_shape(p, shape)
        p.end()
        return output


class Editor(QMainWindow):
    new_requested = pyqtSignal()
    closed = pyqtSignal(object)

    def __init__(self, image):
        super().__init__()
        self.setWindowTitle("SnipIQ Editor")
        self.setWindowIcon(app_icon())
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.canvas = Canvas(image)
        self.setStyleSheet(EDITOR_STYLE)

        top = QHBoxLayout()
        top.setContentsMargins(8, 5, 8, 5)
        top.setSpacing(4)
        new = self.text_button("+ New", "New snip (Ctrl+N)", self.new_requested.emit)
        new.setObjectName("primary")
        top.addWidget(new)
        top.addSpacing(8)

        tools = QButtonGroup(self)
        for name, tip, key in TOOLS:
            button = QToolButton()
            button.setIcon(icon(name))
            button.setIconSize(QSize(16, 16))
            button.setToolTip(tip)
            button.setCheckable(True)
            button.setShortcut(key)
            button.clicked.connect(lambda _=False, n=name: self.pick_tool(n))
            tools.addButton(button)
            top.addWidget(button)
            if name == "pen":
                button.setChecked(True)
        top.addStretch()
        self.undo_button = self.text_button("Undo", "Undo (Ctrl+Z)", self.canvas.undo)
        self.redo_button = self.text_button("Redo", "Redo (Ctrl+Y)", self.canvas.redo)
        top.addWidget(self.undo_button)
        top.addWidget(self.redo_button)
        top.addSpacing(8)
        top.addWidget(self.text_button("Copy", "Copy to clipboard (Ctrl+C)", self.copy))
        top.addWidget(self.text_button("Save", "Save as a file (Ctrl+S)", self.save))

        colors = QHBoxLayout()
        colors.setContentsMargins(8, 0, 8, 5)
        colors.setSpacing(4)
        colors.addWidget(QLabel("Color"))
        self.swatches = QButtonGroup(self)
        for value in COLORS:
            swatch = QPushButton()
            swatch.setCheckable(True)
            swatch.setFixedSize(18, 18)
            swatch.setToolTip(value.upper())
            swatch.setStyleSheet(
                f"QPushButton {{ background: {value}; border: 2px solid #555; "
                "border-radius: 9px; padding: 0; }"
                "QPushButton:checked { border: 2px solid #4cc2ff; }")
            swatch.clicked.connect(lambda _=False, v=value: self.pick_color(v))
            self.swatches.addButton(swatch)
            colors.addWidget(swatch)
            if value == COLORS[0]:
                swatch.setChecked(True)
        colors.addWidget(self.text_button("More...", "Choose any color", self.more_colors))
        colors.addSpacing(10)
        colors.addWidget(QLabel("Thickness"))
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(1, 20)
        slider.setValue(self.canvas.width_setting)
        slider.setFixedWidth(110)
        slider.valueChanged.connect(self.pick_width)
        colors.addWidget(slider)
        colors.addStretch()

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: #333;")

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(top)
        layout.addLayout(colors)
        layout.addWidget(line)
        layout.addWidget(self.canvas, 1)
        credit = QLabel(CREDIT)
        credit.setObjectName("credit")
        credit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(credit)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Screenshot copied to clipboard", 5000)

        for keys, action in [("Ctrl+Z", self.canvas.undo), ("Ctrl+Y", self.canvas.redo),
                             ("Ctrl+Shift+Z", self.canvas.redo), ("Ctrl+C", self.copy),
                             ("Ctrl+S", self.save), ("Ctrl+N", self.new_requested.emit)]:
            QShortcut(QKeySequence(keys), self).activated.connect(action)

        self.canvas.changed.connect(self.update_buttons)
        self.update_buttons()
        self.fit_to_screen(image)

    def text_button(self, text, tip, action):
        button = QPushButton(text)
        button.setToolTip(tip)
        button.setAutoDefault(False)
        button.clicked.connect(lambda _=False: action())
        return button

    def fit_to_screen(self, image):
        screen = QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        ratio = screen.devicePixelRatio()
        width = min(max(int(image.width() / ratio) + 60, 680), int(area.width() * 0.9))
        height = min(max(int(image.height() / ratio) + 160, 460), int(area.height() * 0.9))
        self.resize(width, height)
        self.move(area.center().x() - width // 2, area.center().y() - height // 2)

    def update_buttons(self):
        self.undo_button.setEnabled(bool(self.canvas.history))
        self.redo_button.setEnabled(bool(self.canvas.undone))

    def pick_tool(self, name):
        self.canvas.set_tool(name)

    def pick_color(self, value):
        self.canvas.color = value

    def pick_width(self, value):
        self.canvas.width_setting = value

    def more_colors(self):
        color = QColorDialog.getColor(QColor(self.canvas.color), self, "Choose a color")
        if color.isValid():
            self.swatches.setExclusive(False)
            for swatch in self.swatches.buttons():
                swatch.setChecked(False)
            self.swatches.setExclusive(True)
            self.pick_color(color.name())

    def copy(self):
        QGuiApplication.clipboard().setImage(self.canvas.result())
        self.statusBar().showMessage("Copied to clipboard", 4000)

    def save(self):
        folder = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.PicturesLocation)
        name = "SnipIQ " + datetime.now().strftime("%Y-%m-%d %H-%M-%S") + ".png"
        path, chosen = QFileDialog.getSaveFileName(
            self, "Save screenshot", os.path.join(folder, name),
            "PNG image (*.png);;JPEG image (*.jpg)")
        if not path:
            return False
        if not path.lower().endswith((".png", ".jpg", ".jpeg")):
            path += ".jpg" if "jpg" in chosen else ".png"
        quality = 100 if path.lower().endswith((".jpg", ".jpeg")) else -1  # best JPEG quality
        if not self.canvas.result().save(path, None, quality):
            QMessageBox.warning(self, "Save failed", "Could not save the file there.")
            return False
        self.canvas.dirty = False
        self.statusBar().showMessage("Saved: " + path, 6000)
        return True

    def closeEvent(self, event):
        self.canvas.commit_text()
        if self.canvas.dirty:
            buttons = QMessageBox.StandardButton
            answer = QMessageBox.question(
                self, "Unsaved drawing", "Save your drawing before closing?",
                buttons.Save | buttons.Discard | buttons.Cancel, buttons.Save)
            if answer == buttons.Cancel or (answer == buttons.Save and not self.save()):
                event.ignore()
                return
        self.closed.emit(self)
        event.accept()
