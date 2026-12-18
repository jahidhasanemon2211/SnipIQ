"""Saving user settings, 'start with Windows', and the Shortcut Settings window."""
import json
import os
import sys

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import (QCheckBox, QDialog, QGridLayout, QHBoxLayout, QLabel,
                             QListWidget, QListWidgetItem, QPushButton, QVBoxLayout)

from ocr import DEFAULT_LANGUAGES, installed_languages, language_name

APP_NAME = "SnipIQ"
OLD_NAME = "SnipTool"  # the first version of this app
DEFAULT_SHORTCUTS = ["Win+Shift+S", "PrtSc"]
DEFAULT_TEXT_SHORTCUT = "Win+T"

SETTINGS_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
SETTINGS_FILE = os.path.join(SETTINGS_DIR, "settings.json")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
OLD_SETTINGS_FILE = os.path.join(os.path.dirname(SETTINGS_DIR), OLD_NAME, "settings.json")


def load_settings():
    data = {"shortcuts": list(DEFAULT_SHORTCUTS), "text_shortcut": DEFAULT_TEXT_SHORTCUT,
            "ocr_languages": list(DEFAULT_LANGUAGES)}
    # Keep the settings made in the first version.
    path = SETTINGS_FILE if os.path.exists(SETTINGS_FILE) else OLD_SETTINGS_FILE
    try:
        with open(path, "r", encoding="utf-8") as f:
            saved = json.load(f)
        shortcuts = saved.get("shortcuts")
        if isinstance(shortcuts, list) and len(shortcuts) == 2:
            data["shortcuts"] = [str(s) for s in shortcuts]
        if isinstance(saved.get("text_shortcut"), str):
            data["text_shortcut"] = saved["text_shortcut"]
        languages = saved.get("ocr_languages")
        if isinstance(languages, list):
            data["ocr_languages"] = [str(code) for code in languages]
    except (OSError, ValueError, AttributeError):
        pass  # First run, or a damaged file: use the defaults.
    return data


def save_settings(data):
    try:
        os.makedirs(SETTINGS_DIR, exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass


def _startup_command():
    if getattr(sys, "frozen", False):  # running as the .exe
        return f'"{sys.executable}"'
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")
    return f'"{pythonw}" "{script}"'


def is_startup_enabled():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, APP_NAME)
        return True
    except OSError:
        return False


def set_startup(enabled):
    import winreg
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            if enabled:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, _startup_command())
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
    except OSError:
        pass


def move_old_startup():
    """Replaces the 'start with Windows' entry of the first version."""
    if not getattr(sys, "frozen", False):
        return
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_ALL_ACCESS) as key:
            winreg.QueryValueEx(key, OLD_NAME)  # raises if there is none
            winreg.DeleteValue(key, OLD_NAME)
        set_startup(True)
    except OSError:
        pass


class SettingsDialog(QDialog):
    """Lets the user record new shortcuts by pressing them."""

    def __init__(self, settings, hook):
        super().__init__()
        self.settings = settings
        self.hook = hook
        self.values = list(settings["shortcuts"]) + [settings.get("text_shortcut", "")]
        self.recording = None

        self.setWindowTitle("SnipIQ - Shortcut Settings")
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        intro = QLabel("Click <b>Change</b>, then press the keys you want. Press Esc to cancel. "
                       "The <b>Text extractor</b> shortcut copies the text you drag over.")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        grid = QGridLayout()
        self.value_labels = []
        self.change_buttons = []
        for i, title in enumerate(["Snip shortcut 1", "Snip shortcut 2", "Text extractor"]):
            value = QLabel()
            value.setObjectName("keycap")
            change = QPushButton("Change")
            change.clicked.connect(lambda _=False, n=i: self.start_recording(n))
            clear = QPushButton("Clear")
            clear.clicked.connect(lambda _=False, n=i: self.clear(n))
            grid.addWidget(QLabel(title), i, 0)
            grid.addWidget(value, i, 1)
            grid.addWidget(change, i, 2)
            grid.addWidget(clear, i, 3)
            self.value_labels.append(value)
            self.change_buttons.append(change)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)

        self.message = QLabel("")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)

        layout.addWidget(QLabel("<b>Text extractor languages</b>"))
        languages = installed_languages()
        if languages:
            hint = QLabel("Tick the languages you read. Fewer ticks means faster and "
                          "more accurate results.")
            hint.setWordWrap(True)
            layout.addWidget(hint)
            self.language_list = QListWidget()
            self.language_list.setMaximumHeight(130)
            chosen = set(settings.get("ocr_languages", DEFAULT_LANGUAGES))
            for code in languages:
                item = QListWidgetItem(f"{language_name(code)}  ({code})")
                item.setData(Qt.ItemDataRole.UserRole, code)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if code in chosen
                                   else Qt.CheckState.Unchecked)
                self.language_list.addItem(item)
            layout.addWidget(self.language_list)
        else:
            self.language_list = None
            note = QLabel("No extra languages installed. Run <b>install_ocr.bat</b> once "
                          "to read Bangla, Hindi, Arabic, Chinese and more.")
            note.setWordWrap(True)
            layout.addWidget(note)

        self.startup = QCheckBox("Start automatically when I sign in to Windows")
        self.startup.setChecked(is_startup_enabled())
        layout.addWidget(self.startup)

        buttons = QHBoxLayout()
        defaults = QPushButton("Restore defaults")
        defaults.clicked.connect(self.restore_defaults)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Save")
        save.setObjectName("primary")
        save.clicked.connect(self.save)
        buttons.addWidget(defaults)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)
        credit = QLabel("Handcrafted with ❤️ by Md Jahid Hasan Emon")
        credit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        credit.setStyleSheet("color: #8a8a8a; font-size: 11px;")
        layout.addWidget(credit)

        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.stop_recording)
        self.hook.recorded.connect(self.on_recorded)
        self.finished.connect(self.cleanup)
        self.refresh()

    def refresh(self):
        for i, label in enumerate(self.value_labels):
            if self.recording == i:
                label.setText("Press keys now...")
            else:
                label.setText(self.values[i] or "(none)")

    def start_recording(self, index):
        self.recording = index
        self.message.setText("")
        self.hook.set_recording(True)
        self.timeout.start(10000)
        self.refresh()

    def stop_recording(self):
        self.recording = None
        self.timeout.stop()
        self.hook.set_recording(False)
        self.refresh()

    def on_recorded(self, combo, error):
        if self.recording is None:
            return
        index = self.recording
        if error:
            self.message.setText(error)
        elif combo:
            for other in range(len(self.values)):
                if other != index and self.values[other] == combo:
                    self.values[other] = ""
            self.values[index] = combo
        self.stop_recording()

    def clear(self, index):
        self.stop_recording()
        self.values[index] = ""
        self.refresh()

    def restore_defaults(self):
        self.stop_recording()
        self.values = list(DEFAULT_SHORTCUTS) + [DEFAULT_TEXT_SHORTCUT]
        self.message.setText("")
        self.refresh()

    def save(self):
        self.settings["shortcuts"] = list(self.values[:2])
        self.settings["text_shortcut"] = self.values[2]
        if self.language_list is not None:
            self.settings["ocr_languages"] = [
                self.language_list.item(i).data(Qt.ItemDataRole.UserRole)
                for i in range(self.language_list.count())
                if self.language_list.item(i).checkState() == Qt.CheckState.Checked]
        save_settings(self.settings)
        set_startup(self.startup.isChecked())
        self.accept()

    def cleanup(self, _result):
        self.stop_recording()
        self.hook.recorded.disconnect(self.on_recorded)
