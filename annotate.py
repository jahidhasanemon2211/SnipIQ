"""Marks on a screenshot: what they are, how they are painted, picked up and undone.

All points are in screenshot pixels, so the marks stay exactly where you put them
even when the selected area is made bigger or smaller.
"""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainterPath, QPen, QPolygonF

COLORS = ["#e81123", "#ff8c00", "#ffe600", "#16c60c", "#0078d4", "#8e44ad",
          "#000000", "#ffffff"]
FREEHAND = ("pen", "highlighter")
HIDERS = ("blur", "pixel")  # these cover sensitive details


def text_font(size):
    font = QFont("Segoe UI")
    font.setPixelSize(max(6, int(size)))
    font.setBold(True)
    return font


def hidden_area(shape, base):
    a, b = shape["points"][0], shape["points"][-1]
    return QRectF(a, b).normalized().toAlignedRect().intersected(base.rect())


def draw_hider(p, shape, base):
    """Blur or pixelate the part of the ORIGINAL screenshot under the shape."""
    area = hidden_area(shape, base)
    if area.width() < 2 or area.height() < 2:
        return
    block = max(8, int(shape["width"] * 3))
    key = (area.x(), area.y(), area.width(), area.height(), block, shape["kind"])
    if shape.get("cache_key") != key:  # only redo the work when the shape changed
        small = base.copy(area).scaled(
            max(1, area.width() // block), max(1, area.height() // block),
            Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        mode = (Qt.TransformationMode.SmoothTransformation if shape["kind"] == "blur"
                else Qt.TransformationMode.FastTransformation)
        shape["cache"] = small.scaled(area.size(), Qt.AspectRatioMode.IgnoreAspectRatio, mode)
        shape["cache_key"] = key
    p.drawImage(area.topLeft(), shape["cache"])


def draw_shape(p, shape, base):
    kind, points = shape["kind"], shape["points"]
    if kind in HIDERS:
        draw_hider(p, shape, base)
        return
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
    if kind in FREEHAND:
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
        base_point = QPointF(end.x() - ux * head, end.y() - uy * head)
        p.drawLine(start, base_point)
        side = head * 0.55
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawPolygon(QPolygonF([
            end,
            QPointF(base_point.x() - uy * side, base_point.y() + ux * side),
            QPointF(base_point.x() + uy * side, base_point.y() - ux * side)]))


def segment_distance(pt, a, b):
    dx, dy = b.x() - a.x(), b.y() - a.y()
    length2 = dx * dx + dy * dy
    if length2 == 0:
        return math.hypot(pt.x() - a.x(), pt.y() - a.y())
    t = max(0.0, min(1.0, ((pt.x() - a.x()) * dx + (pt.y() - a.y()) * dy) / length2))
    return math.hypot(pt.x() - (a.x() + t * dx), pt.y() - (a.y() + t * dy))


def hit_shape(shape, pt, slack):
    """Is the point on (or close to) this mark?"""
    kind, points = shape["kind"], shape["points"]
    if kind == "type":
        metrics = QFontMetricsF(text_font(shape["width"]))
        rect = QRectF(points[0].x(), points[0].y(),
                      metrics.horizontalAdvance(shape["text"]), metrics.height())
        return rect.adjusted(-slack, -slack, slack, slack).contains(pt)
    reach = shape["width"] * (4 if kind == "highlighter" else 1) / 2 + slack
    if kind == "box" or kind in HIDERS:
        box = QRectF(points[0], points[-1]).normalized()
        return box.adjusted(-reach, -reach, reach, reach).contains(pt)
    if len(points) == 1:
        return math.hypot(pt.x() - points[0].x(), pt.y() - points[0].y()) <= reach
    return any(segment_distance(pt, a, b) <= reach for a, b in zip(points, points[1:]))


def shift_shape(shape, dx, dy):
    shape["points"] = [QPointF(p.x() + dx, p.y() + dy) for p in shape["points"]]


class Annotations:
    """Everything drawn so far, the chosen tool, and undo / redo."""

    def __init__(self):
        self.shapes = []
        self.history = []  # ("add", shape) or ("move", shape, dx, dy)
        self.undone = []
        self.active = None
        self.moving = None
        self.move_last = None
        self.move_total = [0.0, 0.0]
        self.tool = "select"
        self.color = COLORS[0]
        self.width_setting = 4

    # --- adding ---
    def add_shape(self, shape):
        self.shapes.append(shape)
        self.history.append(("add", shape))
        self.undone.clear()

    def add_text(self, point, text, color, size):
        self.add_shape({"kind": "type", "color": color, "width": size,
                        "text": text, "points": [point]})

    # --- mouse ---
    def press(self, point, scale):
        """Starts a mark (or grabs one to move). `scale` = screenshot pixels per screen pixel."""
        if self.tool == "move":
            for shape in reversed(self.shapes):  # the top-most mark first
                if hit_shape(shape, point, 8 * scale):
                    self.moving, self.move_last = shape, point
                    self.move_total = [0.0, 0.0]
                    return True
            return False
        self.active = {"kind": self.tool, "color": self.color,
                       "width": self.width_setting * scale, "points": [point]}
        return True

    def drag(self, point):
        if self.moving:
            dx, dy = point.x() - self.move_last.x(), point.y() - self.move_last.y()
            shift_shape(self.moving, dx, dy)
            self.move_total[0] += dx
            self.move_total[1] += dy
            self.move_last = point
        elif self.active:
            if self.active["kind"] in FREEHAND:
                self.active["points"].append(point)
            else:
                self.active["points"] = [self.active["points"][0], point]

    def release(self):
        """Finishes the current mark. Returns True if something changed."""
        if self.moving:
            dx, dy = self.move_total
            shape, self.moving = self.moving, None
            if abs(dx) > 0.5 or abs(dy) > 0.5:
                self.history.append(("move", shape, dx, dy))
                self.undone.clear()
                return True
            return False
        if self.active:
            shape, self.active = self.active, None
            if shape["kind"] in FREEHAND or len(shape["points"]) > 1:
                self.add_shape(shape)
                return True
        return False

    # --- undo / redo ---
    def _apply(self, action, forward):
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
        if not self.history:
            return False
        action = self.history.pop()
        self._apply(action, forward=False)
        self.undone.append(action)
        return True

    def redo(self):
        if not self.undone:
            return False
        action = self.undone.pop()
        self._apply(action, forward=True)
        self.history.append(action)
        return True

    def paint(self, p, base):
        for shape in self.shapes + ([self.active] if self.active else []):
            draw_shape(p, shape, base)
