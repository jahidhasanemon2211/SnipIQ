"""Text extraction.

Tesseract (reads 100+ languages, including Bangla) is used first when it is installed.
If it finds nothing, the OCR engine built into Windows is tried.
"""
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
import threading

from PyQt6.QtCore import QObject, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter

USER_TESSDATA = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                             "SnipIQ", "tessdata")
DEFAULT_LANGUAGES = ["ben", "eng"]
LANGUAGE_NAMES = {
    "eng": "English", "ben": "Bangla", "hin": "Hindi", "ara": "Arabic", "urd": "Urdu",
    "chi_sim": "Chinese (Simplified)", "chi_tra": "Chinese (Traditional)",
    "jpn": "Japanese", "kor": "Korean", "rus": "Russian", "fra": "French", "deu": "German",
    "spa": "Spanish", "por": "Portuguese", "ita": "Italian", "tur": "Turkish",
    "tam": "Tamil", "tel": "Telugu", "mar": "Marathi", "nep": "Nepali", "tha": "Thai",
    "vie": "Vietnamese", "ind": "Indonesian", "ukr": "Ukrainian", "ell": "Greek",
    "heb": "Hebrew", "fas": "Persian", "asm": "Assamese", "pan": "Punjabi",
    "guj": "Gujarati", "kan": "Kannada", "mal": "Malayalam", "sin": "Sinhala",
    "mya": "Burmese", "khm": "Khmer",
}
_copied = False


def language_name(code):
    return LANGUAGE_NAMES.get(code, code)


def find_tesseract():
    """Looks next to the app, on the PATH and in Program Files."""
    here = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                           else os.path.abspath(__file__))
    candidates = [os.path.join(here, "tesseract", "tesseract.exe")]
    on_path = shutil.which("tesseract")
    if on_path:
        candidates.append(on_path)
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(variable)
        if base:
            candidates.append(os.path.join(base, "Tesseract-OCR", "tesseract.exe"))
    return next((path for path in candidates if os.path.isfile(path)), None)


def installed_languages():
    """Language codes that have a data file in the SnipIQ language folder."""
    global _copied
    exe = find_tesseract()
    if exe and not _copied:  # take over the languages that came with Tesseract itself
        _copied = True
        bundled = os.path.join(os.path.dirname(exe), "tessdata")
        try:
            os.makedirs(USER_TESSDATA, exist_ok=True)
            if os.path.isdir(bundled):
                for name in os.listdir(bundled):
                    target = os.path.join(USER_TESSDATA, name)
                    if name.endswith(".traineddata") and not os.path.exists(target):
                        shutil.copyfile(os.path.join(bundled, name), target)
        except OSError:
            pass
    try:
        names = os.listdir(USER_TESSDATA)
    except OSError:
        return []
    codes = [n[:-len(".traineddata")] for n in names if n.endswith(".traineddata")]
    return sorted(c for c in codes if c not in ("osd", "equ"))


def tesseract_ready():
    return bool(find_tesseract() and installed_languages())


def _is_dark(image):
    pixel = image.scaled(1, 1, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation).pixelColor(0, 0)
    return 0.299 * pixel.red() + 0.587 * pixel.green() + 0.114 * pixel.blue() < 128


def _tesseract_text(image, languages):
    exe = find_tesseract()
    installed = set(installed_languages())
    chosen = [code for code in languages if code in installed]
    if not exe or not chosen:
        return ""
    dark = _is_dark(image)
    for invert in (dark, not dark):  # Tesseract likes dark text on a light background
        ready = _prepare(image, 6000, invert=invert).convertToFormat(
            QImage.Format.Format_Grayscale8)
        handle, path = tempfile.mkstemp(suffix=".png")
        os.close(handle)
        try:
            ready.save(path, "PNG")
            done = subprocess.run(
                [exe, path, "stdout", "--tessdata-dir", USER_TESSDATA,
                 "-l", "+".join(chosen), "--psm", "6"],
                stdin=subprocess.DEVNULL, capture_output=True, timeout=90,
                env=dict(os.environ, OMP_THREAD_LIMIT="1"),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        finally:
            try:
                os.remove(path)  # the temporary picture is deleted straight away
            except OSError:
                pass
        text = done.stdout.decode("utf-8", "replace")
        text = "\n".join(line.rstrip() for line in text.splitlines() if line.strip())
        if any(char.isalnum() for char in text):
            return text
    return ""


def _prepare(image, max_side, invert=False):
    """Adds a margin and enlarges small text, which makes reading more accurate."""
    return _prepare_scaled(image, max_side, invert)[0]


def _prepare_scaled(image, max_side, invert=False):
    """Like _prepare, but also returns (picture, scale factor, margin) so that positions
    found in the prepared picture can be mapped back onto the original."""
    margin = 24
    source = image.convertToFormat(QImage.Format.Format_RGB32)
    if invert:  # light text on a dark background is read better when flipped
        source.invertPixels()
    padded = QImage(source.width() + margin * 2, source.height() + margin * 2,
                    QImage.Format.Format_ARGB32)
    padded.fill(source.pixelColor(0, 0))
    painter = QPainter(padded)
    painter.drawImage(margin, margin, source)
    painter.end()
    longest = max(padded.width(), padded.height())
    factor = min(3.0 if padded.height() < 300 else 2.0, max_side / longest)
    if abs(factor - 1.0) > 0.01:
        padded = padded.scaled(int(padded.width() * factor), int(padded.height() * factor),
                               Qt.AspectRatioMode.IgnoreAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
    return padded.convertToFormat(QImage.Format.Format_ARGB32), factor, margin


def _back(x, y, w, h, factor, margin):
    """A box in the prepared picture -> a box in the original picture."""
    return QRect(int((x - margin) / factor), int((y - margin) / factor),
                 max(1, int(w / factor)), max(1, int(h / factor)))


def _tesseract_lines(image, languages):
    """Words with their positions, grouped by line: [[(word, QRect), ...], ...]."""
    exe = find_tesseract()
    installed = set(installed_languages())
    chosen = [code for code in languages if code in installed]
    if "eng" in installed and "eng" not in chosen:
        chosen.append("eng")
    if not exe or not chosen:
        return []
    dark = _is_dark(image)
    for invert in (dark, not dark):
        ready, factor, margin = _prepare_scaled(image, 6000, invert=invert)
        ready = ready.convertToFormat(QImage.Format.Format_Grayscale8)
        handle, path = tempfile.mkstemp(suffix=".png")
        os.close(handle)
        try:
            ready.save(path, "PNG")
            done = subprocess.run(
                [exe, path, "stdout", "--tessdata-dir", USER_TESSDATA,
                 "-l", "+".join(chosen), "--psm", "6", "tsv"],
                stdin=subprocess.DEVNULL, capture_output=True, timeout=90,
                env=dict(os.environ, OMP_THREAD_LIMIT="1"),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        lines = {}
        for row in done.stdout.decode("utf-8", "replace").splitlines()[1:]:
            cells = row.split("\t")
            if len(cells) < 12 or not cells[11].strip():
                continue
            try:
                key = tuple(int(c) for c in cells[1:5])
                x, y, w, h = (int(c) for c in cells[6:10])
            except ValueError:
                continue
            lines.setdefault(key, []).append(
                (cells[11].strip(), _back(x, y, w, h, factor, margin)))
        if lines:
            return list(lines.values())
    return []


def _windows_lines(image):
    """Words with their positions from the OCR engine built into Windows."""
    return _windows_text(image, want_words=True)


def _windows_text(image, want_words=False):
    """Text found by the OCR engine built into Windows (tries several ways)."""
    import winrt.windows.foundation  # noqa: F401  (needed by the engine)
    import winrt.windows.foundation.collections  # noqa: F401
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    # Every language Windows can read: your own languages first, then English.
    engines, seen = [], set()

    def add(engine):
        if engine is None:
            return
        tag = engine.recognizer_language.language_tag
        if tag not in seen:
            seen.add(tag)
            engines.append(engine)

    add(OcrEngine.try_create_from_user_profile_languages())
    english = Language("en-US")
    if OcrEngine.is_language_supported(english):
        add(OcrEngine.try_create_from_language(english))
    try:
        for language in OcrEngine.available_recognizer_languages:
            add(OcrEngine.try_create_from_language(language))
    except Exception:
        pass
    if not engines:
        raise RuntimeError("Windows has no text recognition language installed. Add English "
                           "under Settings > Time & language > Language & region.")

    try:
        largest = int(OcrEngine.max_image_dimension)
    except (AttributeError, TypeError):
        largest = 2600

    def to_bitmap(ready):
        bits = ready.constBits()
        bits.setsize(ready.sizeInBytes())
        writer = DataWriter()
        writer.write_bytes(bytes(bits))
        return SoftwareBitmap.create_copy_from_buffer(
            writer.detach_buffer(), BitmapPixelFormat.BGRA8, ready.width(), ready.height())

    prepared = [_prepare_scaled(image, largest), _prepare_scaled(image, largest, invert=True)]
    bitmaps = [(to_bitmap(item[0]), item[1], item[2]) for item in prepared]

    async def run():
        for bitmap, factor, margin in bitmaps:
            for engine in engines:
                result = await engine.recognize_async(bitmap)
                text = "\n".join(line.text for line in result.lines).strip()
                if not text:
                    continue
                if not want_words:
                    return text
                lines = []
                for line in result.lines:
                    words = []
                    for word in line.words:
                        box = word.bounding_rect
                        words.append((word.text, _back(box.x, box.y, box.width, box.height,
                                                       factor, margin)))
                    lines.append(words)
                return lines
        return [] if want_words else ""

    return asyncio.run(run())


def recognize(image, languages=None):
    """Returns the text found in a QImage."""
    try:
        text = _tesseract_text(image, languages or DEFAULT_LANGUAGES)
    except Exception:
        text = ""
    if text:
        return text
    try:
        return _windows_text(image)
    except Exception:
        if tesseract_ready():
            return ""  # Tesseract worked but found nothing
        raise


class OcrWorker(QObject):
    """Runs recognition in the background so the app does not freeze."""
    finished = pyqtSignal(str, str)  # (text, error message)

    def start(self, image, languages=None):
        copy = image.copy()

        def work():
            try:
                self.finished.emit(recognize(copy, languages), "")
            except Exception as error:
                self.finished.emit("", str(error))

        threading.Thread(target=work, daemon=True).start()


def find_sensitive(image, languages=None):
    """Rectangles (in the picture's own pixels) around emails, phone numbers and card
    numbers. Raises an error when no text reading is possible at all."""
    from sensitive import boxes_from_lines
    lines = []
    try:
        lines = _tesseract_lines(image, languages or DEFAULT_LANGUAGES)
    except Exception:
        lines = []
    if not lines:
        try:
            lines = _windows_lines(image)
        except Exception:
            if not tesseract_ready():
                raise
    return boxes_from_lines(lines)


class SensitiveWorker(QObject):
    """Looks for sensitive details in the background."""
    found = pyqtSignal(list, str)  # (rectangles, error message)

    def start(self, image, languages=None):
        copy = image.copy()

        def work():
            try:
                self.found.emit(find_sensitive(copy, languages), "")
            except Exception as error:
                self.found.emit([], str(error))

        threading.Thread(target=work, daemon=True).start()
