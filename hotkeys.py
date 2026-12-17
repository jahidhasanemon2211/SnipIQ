"""Global keyboard shortcuts.

Windows reserves Win+Shift+S for its own Snipping Tool, so the normal way of
registering a shortcut does not work for it. Instead we use a "low level
keyboard hook": we see each key press first and, if it is one of our
shortcuts, we keep it for ourselves. Keys are never stored or sent anywhere.
"""
import ctypes
import threading
from ctypes import wintypes

from PyQt6.QtCore import QObject, pyqtSignal

WH_KEYBOARD_LL = 13
WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x100, 0x101, 0x104, 0x105
WM_QUIT = 0x0012
KEYEVENTF_KEYUP = 0x0002
VK_SNAPSHOT = 0x2C
VK_ESCAPE = 0x1B
VK_DUMMY = 0xE8  # a key code that does nothing

MODIFIER_ORDER = ["Win", "Ctrl", "Alt", "Shift"]
MODIFIER_KEYS = {"Win": (0x5B, 0x5C), "Ctrl": (0x11,), "Alt": (0x12,), "Shift": (0x10,)}
ALL_MODIFIER_VKS = {0x10, 0x11, 0x12, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5}

KEY_NAMES = {VK_SNAPSHOT: "PrtSc", 0x13: "Pause", 0x91: "ScrollLock", 0x20: "Space",
             0x2D: "Insert", 0x2E: "Delete", 0x24: "Home", 0x23: "End",
             0x21: "PageUp", 0x22: "PageDown", 0x25: "Left", 0x26: "Up",
             0x27: "Right", 0x28: "Down", 0x09: "Tab", 0x0D: "Enter"}
KEY_NAMES.update({code: chr(code) for code in range(ord("A"), ord("Z") + 1)})
KEY_NAMES.update({code: chr(code) for code in range(ord("0"), ord("9") + 1)})
KEY_NAMES.update({0x70 + i: f"F{i + 1}" for i in range(24)})
NAME_TO_VK = {name: code for code, name in KEY_NAMES.items()}

# Keys that are safe to use on their own, without Ctrl / Alt / Win.
STANDALONE = {VK_SNAPSHOT, 0x13, 0x91} | {0x70 + i for i in range(24)}


def parse_shortcut(text):
    """'Win+Shift+S' -> (frozenset({'Win','Shift'}), 83). Returns None if invalid."""
    if not text:
        return None
    parts = text.split("+")
    key = NAME_TO_VK.get(parts[-1])
    mods = frozenset(parts[:-1])
    if key is None or not mods <= set(MODIFIER_ORDER):
        return None
    return mods, key


def format_shortcut(mods, vk):
    return "+".join([m for m in MODIFIER_ORDER if m in mods] + [KEY_NAMES[vk]])


def check_new_shortcut(mods, vk):
    """Returns an error message, or an empty string if the shortcut is fine."""
    if vk not in KEY_NAMES:
        return "That key is not supported. Try a letter, a number, F1-F12 or PrtSc."
    if vk not in STANDALONE and not mods & {"Win", "Ctrl", "Alt"}:
        return "Please include Ctrl, Alt or the Windows key, so normal typing still works."
    if mods == {"Win"} and vk == ord("L"):
        return "Win+L locks your computer and cannot be changed."
    return ""


class KeyMatcher:
    """The decision logic: should this key press be taken by our app?"""

    def __init__(self):
        self.bindings = {}  # (modifiers, key) -> "snip" or "text"
        self.recording = False
        self.swallowed = set()
        self.passed_down = set()  # presses we let through to Windows

    def set_bindings(self, snip_shortcuts, text_shortcuts):
        self.bindings = {}
        for texts, action in ((snip_shortcuts, "snip"), (text_shortcuts, "text")):
            for text in texts:
                parsed = parse_shortcut(text)
                if parsed:
                    self.bindings.setdefault(parsed, action)

    def handle(self, vk, is_down, mods):
        """Returns (swallow, event). event is None, ('trigger', action) or ('recorded', combo, error)."""
        if vk in ALL_MODIFIER_VKS or vk == VK_DUMMY:
            return False, None
        if not is_down:
            seen_press = vk in self.passed_down
            self.passed_down.discard(vk)
            if vk in self.swallowed:
                self.swallowed.discard(vk)
                return True, None
            # Some laptops only report the release of Print Screen.
            if (vk == VK_SNAPSHOT and not seen_press and not self.recording
                    and (mods, vk) in self.bindings):
                return True, ("trigger", self.bindings[(mods, vk)])
            if not (vk == VK_SNAPSHOT and self.recording and not seen_press):
                return False, None
        elif vk in self.swallowed:  # key is being held down
            return True, None
        if self.recording:
            self.recording = False
            if is_down:
                self.swallowed.add(vk)
            if vk == VK_ESCAPE and not mods:
                return True, ("recorded", "", "")
            error = check_new_shortcut(mods, vk)
            combo = "" if error else format_shortcut(mods, vk)
            return True, ("recorded", combo, error)
        if (mods, vk) in self.bindings:
            self.swallowed.add(vk)
            return True, ("trigger", self.bindings[(mods, vk)])
        self.passed_down.add(vk)
        return False, None


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_void_p)]


class KeyboardHook(QObject):
    triggered = pyqtSignal(str)  # "snip" or "text"
    recorded = pyqtSignal(str, str)  # (shortcut, error message)
    failed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.matcher = KeyMatcher()
        self._thread = None
        self._thread_id = None

    def set_bindings(self, snip_shortcuts, text_shortcuts):
        self.matcher.set_bindings(snip_shortcuts, text_shortcuts)

    def set_recording(self, on):
        self.matcher.recording = on

    def start(self):
        # A separate thread keeps the keyboard responsive while the app is busy.
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        if self._thread_id:
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            self._thread.join(timeout=1)

    def _run(self):
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        hook_type = ctypes.WINFUNCTYPE(wintypes.LPARAM, ctypes.c_int,
                                       wintypes.WPARAM, wintypes.LPARAM)
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, hook_type,
                                             wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = ctypes.c_void_p
        user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                          wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = wintypes.LPARAM
        user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
        user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        user32.GetAsyncKeyState.restype = ctypes.c_short
        user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE,
                                       wintypes.DWORD, ctypes.c_size_t]
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE

        def pressed(vk):
            return bool(user32.GetAsyncKeyState(vk) & 0x8000)

        def callback(code, wparam, lparam):
            try:
                if code == 0 and wparam in (WM_KEYDOWN, WM_SYSKEYDOWN, WM_KEYUP, WM_SYSKEYUP):
                    vk = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents.vkCode
                    is_down = wparam in (WM_KEYDOWN, WM_SYSKEYDOWN)
                    mods = frozenset(name for name, keys in MODIFIER_KEYS.items()
                                     if any(pressed(k) for k in keys))
                    swallow, event = self.matcher.handle(vk, is_down, mods)
                    if event:
                        if "Win" in mods or "Alt" in mods:
                            # Stops the Start menu opening when Win is released.
                            user32.keybd_event(VK_DUMMY, 0, 0, 0)
                            user32.keybd_event(VK_DUMMY, 0, KEYEVENTF_KEYUP, 0)
                        if event[0] == "trigger":
                            self.triggered.emit(event[1])
                        else:
                            self.recorded.emit(event[1], event[2])
                    if swallow:
                        return 1
            except Exception:
                pass  # Never let an error block the keyboard.
            return user32.CallNextHookEx(None, code, wparam, lparam)

        proc = hook_type(callback)
        self._thread_id = kernel32.GetCurrentThreadId()
        handle = user32.SetWindowsHookExW(WH_KEYBOARD_LL, proc,
                                          kernel32.GetModuleHandleW(None), 0)
        if not handle:
            self.failed.emit()
            return
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(message))
            user32.DispatchMessageW(ctypes.byref(message))
        user32.UnhookWindowsHookEx(handle)
