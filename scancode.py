"""Reads QR codes and barcodes from a picture (uses the zxing-cpp library)."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage

try:
    import numpy
    import zxingcpp
except ImportError:  # the library is not installed
    numpy = zxingcpp = None


def available():
    return zxingcpp is not None


def _to_array(image):
    rgb = image.convertToFormat(QImage.Format.Format_RGB888)
    bits = rgb.constBits()
    bits.setsize(rgb.sizeInBytes())
    data = numpy.frombuffer(bits, dtype=numpy.uint8).reshape(rgb.height(), rgb.bytesPerLine())
    return data[:, :rgb.width() * 3].reshape(rgb.height(), rgb.width(), 3).copy()


def decode(image):
    """Returns a list of the texts found (empty if nothing was found)."""
    if not available():
        raise RuntimeError("QR support is not installed. Run: pip install zxing-cpp")
    tries = [image]
    if max(image.width(), image.height()) < 900:  # small codes read better when enlarged
        tries.append(image.scaled(image.width() * 3, image.height() * 3,
                                  Qt.AspectRatioMode.KeepAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation))
    for picture in tries:
        results = zxingcpp.read_barcodes(_to_array(picture))
        texts = []
        for item in results:
            if item.text and item.text not in texts:
                texts.append(item.text)
        if texts:
            return texts
    return []
