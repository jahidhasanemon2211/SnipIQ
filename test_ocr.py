"""Quick check that text recognition works on this PC."""
from PyQt6.QtGui import QColor, QFont, QImage, QPainter
from PyQt6.QtWidgets import QApplication

from ocr import recognize

app = QApplication([])
image = QImage(500, 100, QImage.Format.Format_RGB32)
image.fill(QColor("white"))
painter = QPainter(image)
painter.setPen(QColor("black"))
painter.setFont(QFont("Arial", 28))
painter.drawText(20, 65, "Hello SnipIQ 123")
painter.end()
print("Text found:", recognize(image))
