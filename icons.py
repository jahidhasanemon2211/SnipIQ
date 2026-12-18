"""The SnipIQ logo, plus the small toolbar icons (drawn by code)."""
import os
import sys

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

WHITE = "#f2f2f2"


def _plus(p, x, y):
    p.drawLine(QPointF(x - 5, y), QPointF(x + 5, y))
    p.drawLine(QPointF(x, y - 5), QPointF(x, y + 5))


def _corner_box(p):
    """A rounded box with its lower right corner left open (room for a plus)."""
    path = QPainterPath(QPointF(17, 25))
    path.lineTo(9, 25)
    path.quadTo(5, 25, 5, 21)
    path.lineTo(5, 10)
    path.quadTo(5, 6, 9, 6)
    path.lineTo(23, 6)
    path.quadTo(27, 6, 27, 10)
    path.lineTo(27, 16)
    p.drawPath(path)


def draw(name, p, color):
    """Draws the icon called `name` inside a 32 x 32 square."""
    p.setPen(QPen(QColor(color), 2.2, Qt.PenStyle.SolidLine,
                  Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if name == "photo":
        p.drawRoundedRect(QRectF(4, 6, 24, 20), 5, 5)
    elif name == "rectangle":
        _corner_box(p)
        _plus(p, 24, 24)
    elif name == "window":
        _corner_box(p)
        p.drawLine(QPointF(5, 12), QPointF(27, 12))
        _plus(p, 24, 24)
    elif name == "fullscreen":
        p.drawRoundedRect(QRectF(3, 7, 26, 18), 5, 5)
        for x, y, dx, dy in [(8, 12, 4, 4), (24, 12, -4, 4), (8, 20, 4, -4), (24, 20, -4, -4)]:
            p.drawLine(QPointF(x, y), QPointF(x + dx, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + dy))
    elif name == "freeform":
        path = QPainterPath(QPointF(18, 25))
        path.cubicTo(6, 29, 1, 20, 7, 15)
        path.cubicTo(6, 4, 25, 2, 27, 16)
        p.drawPath(path)
        _plus(p, 24, 24)
    elif name == "editor":
        p.drawRoundedRect(QRectF(4, 5, 21, 21), 4, 4)
        p.drawLine(QPointF(7, 22), QPointF(14, 15))
        p.drawLine(QPointF(14, 15), QPointF(17, 18))
        p.setPen(QPen(QColor(color), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(19, 27), QPointF(28, 18))
    elif name == "dropper":
        p.drawLine(QPointF(5, 27), QPointF(8, 20))
        p.drawLine(QPointF(8, 20), QPointF(18, 10))
        p.drawLine(QPointF(5, 27), QPointF(12, 24))
        p.drawLine(QPointF(12, 24), QPointF(22, 14))
        p.drawLine(QPointF(15, 7), QPointF(25, 17))
        p.drawEllipse(QRectF(19, 4, 9, 9))
    elif name == "text":
        for x, y, dx, dy in [(4, 4, 6, 6), (28, 4, -6, 6), (4, 28, 6, -6), (28, 28, -6, -6)]:
            p.drawLine(QPointF(x, y), QPointF(x + dx, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + dy))
        for y, end in [(11, 22), (16, 22), (21, 17)]:
            p.drawLine(QPointF(10, y), QPointF(end, y))
    elif name == "close":
        p.drawLine(QPointF(8, 8), QPointF(24, 24))
        p.drawLine(QPointF(24, 8), QPointF(8, 24))
    elif name == "pen":
        p.drawPolygon(QPolygonF([QPointF(6, 26), QPointF(8, 19), QPointF(21, 6),
                                 QPointF(26, 11), QPointF(13, 24)]))
    elif name == "highlighter":
        p.drawPolygon(QPolygonF([QPointF(9, 17), QPointF(20, 6), QPointF(26, 12),
                                 QPointF(15, 23)]))
        p.drawLine(QPointF(9, 17), QPointF(7, 24))
        p.drawLine(QPointF(7, 24), QPointF(15, 23))
        p.setPen(QPen(QColor("#ffe600"), 4))
        p.drawLine(QPointF(5, 29), QPointF(27, 29))
    elif name == "line":
        p.drawLine(QPointF(6, 26), QPointF(26, 6))
    elif name == "arrow":
        p.drawLine(QPointF(6, 26), QPointF(26, 6))
        p.drawLine(QPointF(26, 6), QPointF(15, 7))
        p.drawLine(QPointF(26, 6), QPointF(25, 17))
    elif name == "box":
        p.drawRect(QRectF(5, 8, 22, 17))
    elif name == "select":
        p.drawPolygon(QPolygonF([QPointF(9, 5), QPointF(9, 25), QPointF(14, 20),
                                 QPointF(18, 28), QPointF(21, 26.5), QPointF(17, 19),
                                 QPointF(24, 19)]))
    elif name == "blur":
        p.drawEllipse(QRectF(5, 5, 22, 22))
        p.drawEllipse(QRectF(10, 10, 12, 12))
        p.drawEllipse(QRectF(14.5, 14.5, 3, 3))
    elif name == "pixel":
        p.drawRect(QRectF(5, 5, 22, 22))
        for pos in (12.3, 19.7):
            p.drawLine(QPointF(pos, 5), QPointF(pos, 27))
            p.drawLine(QPointF(5, pos), QPointF(27, pos))
        p.setBrush(QColor(color))
        for x, y in ((5, 5), (19.7, 12.3), (12.3, 19.7)):
            p.drawRect(QRectF(x, y, 7.3, 7.3))
    elif name == "move":
        p.drawLine(QPointF(16, 4), QPointF(16, 28))
        p.drawLine(QPointF(4, 16), QPointF(28, 16))
        heads = [((16, 4), (12, 8), (20, 8)), ((16, 28), (12, 24), (20, 24)),
                 ((4, 16), (8, 12), (8, 20)), ((28, 16), (24, 12), (24, 20))]
        for tip, left, right in heads:
            p.drawLine(QPointF(*tip), QPointF(*left))
            p.drawLine(QPointF(*tip), QPointF(*right))
    elif name == "ellipse":
        p.drawEllipse(QRectF(4, 7, 24, 18))
    elif name == "rounded":
        p.drawRoundedRect(QRectF(4, 7, 24, 18), 7, 7)
    elif name == "number":
        p.drawEllipse(QRectF(4, 4, 24, 24))
        p.drawLine(QPointF(13, 12), QPointF(17, 9))
        p.drawLine(QPointF(17, 9), QPointF(17, 23))
    elif name == "sticker":
        p.drawEllipse(QRectF(4, 4, 24, 24))
        p.drawPoint(QPointF(12, 13))
        p.drawPoint(QPointF(20, 13))
        p.drawArc(QRectF(9, 10, 14, 13), 200 * 16, 140 * 16)
    elif name == "eraser":
        p.drawPolygon(QPolygonF([QPointF(4, 21), QPointF(17, 7), QPointF(27, 15),
                                 QPointF(18, 25), QPointF(10, 25)]))
        p.drawLine(QPointF(10.5, 14), QPointF(21, 21))
    elif name == "qr":
        for x, y in ((5, 5), (19, 5), (5, 19)):
            p.drawRect(QRectF(x, y, 8, 8))
        p.setBrush(QColor(color))
        for x, y in ((8, 8), (22, 8), (8, 22), (19, 19), (24, 24)):
            p.drawRect(QRectF(x - 0.5, y - 0.5, 2, 2))
    elif name == "scroll":
        p.drawRoundedRect(QRectF(8, 3, 16, 26), 4, 4)
        p.drawLine(QPointF(16, 9), QPointF(16, 23))
        p.drawLine(QPointF(16, 23), QPointF(12, 19))
        p.drawLine(QPointF(16, 23), QPointF(20, 19))
    elif name == "autoblur":
        p.drawEllipse(QRectF(4, 8, 18, 18))
        p.drawEllipse(QRectF(9, 13, 8, 8))
        for x, y in ((25, 5), (28, 10), (22, 10)):
            p.drawLine(QPointF(x - 2, y), QPointF(x + 2, y))
            p.drawLine(QPointF(x, y - 2), QPointF(x, y + 2))
    elif name == "type":
        p.drawLine(QPointF(7, 8), QPointF(25, 8))
        p.drawLine(QPointF(16, 8), QPointF(16, 26))
        p.drawLine(QPointF(12, 26), QPointF(20, 26))


def icon(name, color=WHITE):
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(2, 2)
    draw(name, p, color)
    p.end()
    return QIcon(pix)


def resource_path(name):
    """Finds a file both when running the code and inside the .exe."""
    folder = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(folder, name)


def app_icon():
    return QIcon(resource_path("logo.png"))
