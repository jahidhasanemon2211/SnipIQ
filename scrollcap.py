"""Scrolling screenshots: scroll a window step by step and stitch the pieces together."""
from PyQt6.QtCore import QObject, QPoint, QTimer, pyqtSignal
from PyQt6.QtGui import QImage, QPainter

EDGE = 24  # pixels at the right edge are ignored (the scroll bar moves while scrolling)


def row_hashes(image):
    """One number per pixel row, so rows can be compared quickly."""
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    bits = image.constBits()
    bits.setsize(image.sizeInBytes())
    data = bytes(bits)
    step, keep = image.bytesPerLine(), image.width() * 4
    if image.width() > EDGE * 6:
        keep -= EDGE * 4
    return [hash(data[i * step:i * step + keep]) for i in range(image.height())]


def find_shift(prev, new):
    """How many pixels the content moved up between two frames.

    Returns 0 when nothing moved (the end of the page) and None when the two frames
    cannot be lined up."""
    height = len(prev)
    same = sum(1 for a, b in zip(prev, new) if a == b)
    if same >= height * 0.995:
        return 0
    block = max(4, min(12, height // 5))
    where = {}
    for i in range(height - block + 1):
        where.setdefault(tuple(prev[i:i + block]), []).append(i)
    middle = height // 3
    anchors = sorted(range(height - block + 1), key=lambda a: abs(a - middle))
    best, best_ratio, tried = None, 0.0, 0
    for a in anchors:
        piece = tuple(new[a:a + block])
        if len(set(piece)) < max(3, block * 2 // 3):
            continue  # plain rows (e.g. white space) match everywhere
        tried += 1
        for i in where.get(piece, []):
            shift = i - a
            if shift <= 0:
                continue
            overlap = height - shift
            if overlap < height * 0.1:
                continue
            ratio = sum(1 for k in range(overlap) if prev[shift + k] == new[k]) / overlap
            if ratio > best_ratio:
                best, best_ratio = shift, ratio
        if best_ratio >= 0.9 or tried >= 12:
            break
    return best if best_ratio >= 0.75 else None


class ScrollCapture(QObject):
    """Takes a picture, scrolls, takes another, ... until the page stops moving."""
    finished = pyqtSignal(QImage, str)  # (the long picture, a message for the user)

    def __init__(self, grab, scroll, notches=None, wait_ms=380, max_frames=150,
                 max_height=30000, stop_requested=None):
        super().__init__()
        self.grab, self.scroll = grab, scroll
        self.notches = notches
        self.wait_ms = wait_ms
        self.max_frames, self.max_height = max_frames, max_height
        self.stop_requested = stop_requested or (lambda: False)
        self.strips = []
        self.last = None
        self.last_hashes = None
        self.frames = 0
        self.height = 0
        self.done = False

    def start(self, delay_ms=400):
        QTimer.singleShot(delay_ms, self.tick)

    def tick(self):
        if self.done:
            return
        if self.stop_requested():
            self.finish("Stopped.")
            return
        frame = self.grab()
        reason = self.feed(frame)
        if reason:
            self.finish(reason)
            return
        notches = self.notches or max(1, min(3, frame.height() // 400))
        self.scroll(notches)
        QTimer.singleShot(self.wait_ms, self.tick)

    def feed(self, frame):
        """Adds one picture. Returns None to go on, or the reason to stop."""
        frame = frame.convertToFormat(QImage.Format.Format_RGB32)
        hashes = row_hashes(frame)
        self.frames += 1
        if self.last is None:
            self.strips.append(frame)
            self.height = frame.height()
        else:
            shift = find_shift(self.last_hashes, hashes)
            if shift == 0:
                return "Reached the end."
            if shift is None:
                return "Stopped: the page moved too much to join the pieces."
            self.strips.append(frame.copy(0, frame.height() - shift, frame.width(), shift))
            self.height += shift
        self.last, self.last_hashes = frame, hashes
        if self.height >= self.max_height:
            return "Stopped: the picture is very tall."
        if self.frames >= self.max_frames:
            return "Stopped: too many steps."
        return None

    def result(self):
        width = self.strips[0].width()
        canvas = QImage(width, self.height, QImage.Format.Format_RGB32)
        painter = QPainter(canvas)
        y = 0
        for strip in self.strips:
            painter.drawImage(QPoint(0, y), strip)
            y += strip.height()
        painter.end()
        return canvas

    def finish(self, message):
        if self.done:
            return
        self.done = True
        self.finished.emit(self.result(), message)
