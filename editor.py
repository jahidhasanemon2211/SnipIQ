"""The dark editor window for drawing on a screenshot."""
import math
import os
from datetime import datetime

from PyQt6.QtCore import QPointF, QRectF, QSize, QStandardPaths, Qt, pyqtSignal
from PyQt6.QtGui import (QColor, QGuiApplication, QImage, QKeySequence, QPainter,
                         QPainterPath, QPen, QPolygonF, QShortcut)
from PyQt6.QtWidgets import (QButtonGroup, QColorDialog, QFileDialog, QFrame, QHBoxLayout,
                             QLabel, QMainWindow, QMessageBox, QPushButton, QSlider,
                             QToolButton, QVBoxLayout, QWidget)

from icons import app_icon, icon

TOOLS = [("pen", "Pen (P)", "P"), ("highlighter", "Highlighter (H)", "H"),
         ("line", "Line (L)", "L"), ("arrow", "Arrow (A)", "A"),
         ("box", "Box / Rectangle (B)", "B")]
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


def draw_shape(p, shape):
    kind, points = shape["kind"], shape["points"]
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


class Canvas(QWidget):
    changed = pyqtSignal()

    def __init__(self, image):
        super().__init__()
        self.image = image
        self.shapes = []
        self.undone = []
        self.active = None
        self.tool = "pen"
        self.color = COLORS[0]
        self.width_setting = 4
        self.dirty = False
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMinimumSize(300, 200)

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
            return
        # Keep line thickness comfortable on high resolution screens.
        width = self.width_setting * max(1.0, self.devicePixelRatioF())
        self.active = {"kind": self.tool, "color": self.color, "width": width,
                       "points": [self.to_image(event.position())]}
        self.update()

    def mouseMoveEvent(self, event):
        if not self.active:
            return
        point = self.to_image(event.position())
        if self.active["kind"] in ("pen", "highlighter"):
            self.active["points"].append(point)
        else:
            self.active["points"] = [self.active["points"][0], point]
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or not self.active:
            return
        is_freehand = self.active["kind"] in ("pen", "highlighter")
        if is_freehand or len(self.active["points"]) > 1:
            self.shapes.append(self.active)
            self.undone.clear()
            self.dirty = True
        self.active = None
        self.update()
        self.changed.emit()

    def undo(self):
        if self.shapes:
            self.undone.append(self.shapes.pop())
            self.dirty = True
            self.update()
            self.changed.emit()

    def redo(self):
        if self.undone:
            self.shapes.append(self.undone.pop())
            self.dirty = True
            self.update()
            self.changed.emit()

    def result(self):
        """The screenshot with all drawings on it, at full quality."""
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
        self.undo_button.setEnabled(bool(self.canvas.shapes))
        self.redo_button.setEnabled(bool(self.canvas.undone))

    def pick_tool(self, name):
        self.canvas.tool = name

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
        if not self.canvas.result().save(path):
            QMessageBox.warning(self, "Save failed", "Could not save the file there.")
            return False
        self.canvas.dirty = False
        self.statusBar().showMessage("Saved: " + path, 6000)
        return True

    def closeEvent(self, event):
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
