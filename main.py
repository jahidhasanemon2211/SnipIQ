"""SnipIQ: start this file to run the app."""
import ctypes
import sys

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QCursor, QGuiApplication
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication, QLabel, QMenu, QMessageBox, QSystemTrayIcon

from capture import CaptureSession
from hotkeys import KeyboardHook
from icons import app_icon
import ocr
from ocr import OcrWorker
from settings import SettingsDialog, load_settings, move_old_startup

SERVER_NAME = "SnipIQ-single-instance"
VERSION = "2.0"  # shown in the start-up message, so you can tell which version is running

DARK_STYLE = """
QMainWindow, QDialog, QMessageBox, QColorDialog { background: #202020; }
QWidget { color: #f2f2f2; font-family: "Segoe UI"; font-size: 13px; }
QPushButton, QToolButton { background: #2d2d2d; border: 1px solid #3d3d3d;
    border-radius: 6px; padding: 6px 12px; }
QPushButton:hover, QToolButton:hover { background: #3a3a3a; }
QPushButton:disabled { color: #6f6f6f; }
QToolButton { padding: 6px 8px; }
QToolButton:checked { background: #3a3a3a; border-bottom: 3px solid #4cc2ff; }
QPushButton#primary { background: #0067c0; border-color: #0067c0; }
QLabel#keycap { background: #2c2c2c; border-radius: 5px; padding: 6px 10px; }
QStatusBar { background: #202020; color: #bbbbbb; }
QMenu { background: #2b2b2b; border: 1px solid #444; padding: 4px; }
QMenu::item { padding: 7px 28px; }
QMenu::item:selected { background: #3d3d3d; }
QToolTip { background: #f5f5f5; color: #111111; border: 1px solid #cccccc; padding: 5px; }
"""


class Toast(QLabel):
    """A small message that disappears by itself."""

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                            Qt.WindowType.WindowStaysOnTopHint |
                            Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setStyleSheet("background: #1f1f1f; color: white; border: 1px solid #4cc2ff;"
                           "padding: 6px 10px; font-size: 11px;")
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)

    def show_message(self, text, milliseconds=2500):
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        width = 240
        self.setFixedWidth(width)
        self.setText(text)
        self.ensurePolished()
        self.setFixedHeight(self.heightForWidth(width))
        self.move(area.right() - self.width() - 10, area.bottom() - self.height() - 10)
        self.show()
        self.timer.start(milliseconds)


class SnipApp:
    def __init__(self, app):
        self.app = app
        self.settings = load_settings()
        self.session = None
        self.dialog = None
        self.pending = False
        self.pending_tool = "snip"
        self.toast = Toast()

        self.ocr = OcrWorker()
        self.ocr.finished.connect(self.on_text)

        self.tray = QSystemTrayIcon(app_icon())
        self.menu = QMenu()
        self.menu.addAction("New Snip", lambda: self.new_snip(300))
        self.menu.addAction("Extract Text", lambda: self.new_snip(300, "text"))
        self.menu.addAction("Shortcut Settings", self.show_settings)
        self.menu.addSeparator()
        self.menu.addAction("Exit", self.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.on_tray)

        self.hook = KeyboardHook()
        self.hook.triggered.connect(self.on_hotkey)
        self.hook.failed.connect(self.on_hook_failed)
        self.apply_shortcuts()
        self.hook.start()
        self.tray.show()
        self.toast.show_message(f"SnipIQ {VERSION} is running in the system tray.\n" + self.describe())

    def describe(self):
        active = [s for s in self.settings["shortcuts"] if s]
        if not active:
            return "No shortcut set. Click the tray icon to take a snip."
        text = self.settings.get("text_shortcut")
        extra = f" Press {text} to copy text." if text else ""
        return "Press " + " or ".join(active) + " to take a snip." + extra

    def apply_shortcuts(self):
        self.hook.set_bindings(self.settings["shortcuts"], [self.settings.get("text_shortcut", "")])
        self.tray.setToolTip(f"SnipIQ {VERSION} - " + self.describe())

    def on_tray(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:  # left click
            self.new_snip(300)

    def on_hotkey(self, action):
        self.new_snip(0, "text" if action == "text" else "snip")

    def on_hook_failed(self):
        self.toast.show_message("Keyboard shortcuts could not be started. "
                                "You can still click the tray icon.", 8000)

    def new_snip(self, delay, tool="snip"):
        if self.session or self.pending or self.dialog:
            return
        self.pending = True
        self.pending_tool = tool
        self.toast.hide()
        QTimer.singleShot(delay, self.start_capture)

    def start_capture(self):
        self.pending = False
        label = next((s for s in self.settings["shortcuts"] if s), "")
        self.session = CaptureSession(label)
        self.session.tool = self.pending_tool  # "text" starts straight in the text extractor
        self.pending_tool = "snip"
        self.session.image_captured.connect(self.on_image)
        self.session.text_area_captured.connect(self.on_text_area)
        self.session.color_captured.connect(self.on_color)
        self.session.notice.connect(self.toast.show_message)
        self.session.ended.connect(self.on_ended)
        try:
            self.session.start()
        except Exception as error:
            if self.session:
                self.session.close()
            self.session = None
            self.toast.show_message(f"Capture failed: {error}", 8000)

    def on_ended(self):
        if not self.session:
            return
        finished, self.session = self.session, None
        # Keep it alive a moment, until Qt has finished closing its windows.
        QTimer.singleShot(500, lambda: finished)

    def on_image(self, image):
        self.app.clipboard().setImage(image)  # copy immediately
        self.toast.show_message("Screenshot copied to clipboard.")

    def on_color(self, code):
        self.app.clipboard().setText(code)
        self.toast.show_message(f"Color {code} copied to clipboard.")

    def on_text_area(self, image):
        self.toast.show_message("Reading text...", 20000)
        self.ocr.start(image, self.settings.get("ocr_languages"))

    def on_text(self, text, error):
        if error:
            self.toast.show_message("Text extraction failed: " + error, 10000)
        elif not text:
            hint = ("" if ocr.tesseract_ready() else
                    "\nFor Bangla and other languages, run install_ocr.bat once.")
            self.toast.show_message("No text found. Try a larger or clearer area." + hint, 5000)
        else:
            self.app.clipboard().setText(text)
            preview = text if len(text) <= 80 else text[:80] + "..."
            self.toast.show_message("Text copied to clipboard:\n" + preview, 3500)

    def show_settings(self):
        if self.session:
            return
        if self.dialog:
            self.dialog.activateWindow()
            return
        self.dialog = SettingsDialog(self.settings, self.hook)
        self.dialog.setWindowIcon(app_icon())
        self.dialog.exec()
        self.dialog = None
        self.apply_shortcuts()

    def quit(self):
        self.hook.stop()
        self.tray.hide()
        self.app.quit()


def main():
    if sys.platform == "win32":  # lets the taskbar show our own icon
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SnipIQ")
    app = QApplication(sys.argv)
    app.setApplicationName("SnipIQ")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_STYLE)
    app.setWindowIcon(app_icon())

    if sys.platform != "win32":
        QMessageBox.critical(None, "SnipIQ", "This app only works on Windows.")
        return 1

    # If the app is already running, ask that copy to take a snip, then stop.
    socket = QLocalSocket()
    socket.connectToServer(SERVER_NAME)
    if socket.waitForConnected(300):
        socket.write(b"snip")
        socket.waitForBytesWritten(300)
        return 0
    server = QLocalServer()
    QLocalServer.removeServer(SERVER_NAME)
    server.listen(SERVER_NAME)

    move_old_startup()
    controller = SnipApp(app)

    def on_second_launch():
        connection = server.nextPendingConnection()
        if connection:
            connection.disconnected.connect(connection.deleteLater)
            controller.new_snip(300)

    server.newConnection.connect(on_second_launch)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
