"""Offline text recognition using the OCR engine that is built into Windows."""
import asyncio
import threading

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter


def _prepare(image, max_side):
    """Adds a margin and enlarges small text, which makes reading more accurate."""
    margin = 24
    padded = QImage(image.width() + margin * 2, image.height() + margin * 2,
                    QImage.Format.Format_ARGB32)
    padded.fill(QColor(image.pixel(0, 0)))
    painter = QPainter(padded)
    painter.drawImage(margin, margin, image)
    painter.end()
    longest = max(padded.width(), padded.height())
    factor = min(3.0 if padded.height() < 300 else 2.0, max_side / longest)
    if abs(factor - 1.0) > 0.01:
        padded = padded.scaled(int(padded.width() * factor), int(padded.height() * factor),
                               Qt.AspectRatioMode.IgnoreAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
    return padded.convertToFormat(QImage.Format.Format_ARGB32)


def recognize(image):
    """Returns the text found in a QImage."""
    import winrt.windows.foundation  # noqa: F401  (needed by the engine)
    import winrt.windows.foundation.collections  # noqa: F401
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        english = Language("en-US")
        if OcrEngine.is_language_supported(english):
            engine = OcrEngine.try_create_from_language(english)
    if engine is None:
        raise RuntimeError("Windows has no text recognition language installed. Add English "
                           "under Settings > Time & language > Language & region.")

    try:
        largest = int(OcrEngine.max_image_dimension)
    except (AttributeError, TypeError):
        largest = 2600
    ready = _prepare(image, largest)
    bits = ready.constBits()
    bits.setsize(ready.sizeInBytes())
    writer = DataWriter()
    writer.write_bytes(bytes(bits))
    bitmap = SoftwareBitmap.create_copy_from_buffer(
        writer.detach_buffer(), BitmapPixelFormat.BGRA8, ready.width(), ready.height())

    async def run():
        return await engine.recognize_async(bitmap)

    result = asyncio.run(run())
    return "\n".join(line.text for line in result.lines).strip()


class OcrWorker(QObject):
    """Runs recognition in the background so the app does not freeze."""
    finished = pyqtSignal(str, str)  # (text, error message)

    def start(self, image):
        copy = image.copy()

        def work():
            try:
                self.finished.emit(recognize(copy), "")
            except Exception as error:
                self.finished.emit("", str(error))

        threading.Thread(target=work, daemon=True).start()
