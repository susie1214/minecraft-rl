"""Keyboard and mouse input through the Win32 SendInput API (scan codes, relative mouse moves)."""
import ctypes
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_SCANCODE, KEYEVENTF_KEYUP = 0x0008, 0x0002
MOUSEEVENTF_MOVE, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0001, 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010

# set-1 scan codes of the default Minecraft key bindings
SCAN = {"w": 0x11, "a": 0x1E, "s": 0x1F, "d": 0x20, "space": 0x39, "lshift": 0x2A,
        "lctrl": 0x1D, "e": 0x12, "esc": 0x01, "f3": 0x3D, "p": 0x19, "q": 0x10, "enter": 0x1C,
        "backspace": 0x0E, "t": 0x14, "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06, "6": 0x07,
        "7": 0x08, "8": 0x09, "9": 0x0A, "f": 0x21}
KEYEVENTF_UNICODE = 0x0004


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def _send(*inputs):
    arr = (INPUT * len(inputs))(*inputs)
    sent = user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))
    if sent != len(inputs):
        raise ctypes.WinError(ctypes.get_last_error())


def key(name, down):
    flags = KEYEVENTF_SCANCODE | (0 if down else KEYEVENTF_KEYUP)
    _send(INPUT(INPUT_KEYBOARD, _U(ki=KEYBDINPUT(0, SCAN[name], flags, 0, 0))))


def tap(name, hold=0.05):
    if name == "esc":                   # Ctrl still held for sprinting + Esc = Windows Start menu (steals the game)
        key("lctrl", False)
    key(name, True)
    time.sleep(hold)
    key(name, False)


def type_text(text, delay=0.02):
    """Type text as Unicode characters (works for Korean in text fields)."""
    for ch in text:
        for up in (0, KEYEVENTF_KEYUP):
            _send(INPUT(INPUT_KEYBOARD, _U(ki=KEYBDINPUT(0, ord(ch), KEYEVENTF_UNICODE | up, 0, 0))))
        time.sleep(delay)


def mouse_move(dx, dy):
    _send(INPUT(INPUT_MOUSE, _U(mi=MOUSEINPUT(int(dx), int(dy), 0, MOUSEEVENTF_MOVE, 0, 0))))


def left(down):
    _send(INPUT(INPUT_MOUSE, _U(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTDOWN if down else MOUSEEVENTF_LEFTUP, 0, 0))))


def right(down):
    _send(INPUT(INPUT_MOUSE, _U(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_RIGHTDOWN if down else MOUSEEVENTF_RIGHTUP, 0, 0))))


def release_all():
    for k in ("w", "a", "s", "d", "space", "lshift", "lctrl"):
        key(k, False)
    left(False)
    right(False)
