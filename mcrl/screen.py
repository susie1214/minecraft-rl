"""Grab frames from the Minecraft client window (Windows only)."""
import ctypes

import mss
import numpy as np
import win32gui
from PIL import Image

ctypes.windll.user32.SetProcessDPIAware()     # real pixel coordinates on scaled displays


def find_window(title_prefix="Minecraft"):
    hits = []

    def visit(h, _):
        t = win32gui.GetWindowText(h)
        if win32gui.IsWindowVisible(h) and t.startswith(title_prefix) and "Launcher" not in t:
            hits.append(h)
    win32gui.EnumWindows(visit, None)
    if not hits:
        raise RuntimeError("Minecraft game window not found (is the game running, not only the launcher?)")
    return hits[0]


class Screen:
    def __init__(self, size=84, hwnd=None):
        self.hwnd = hwnd or find_window()
        self.size = size
        self.sct = mss.MSS() if hasattr(mss, "MSS") else mss.mss()

    def region(self):
        l, t, r, b = win32gui.GetClientRect(self.hwnd)
        x, y = win32gui.ClientToScreen(self.hwnd, (0, 0))
        return {"left": x, "top": y, "width": r - l, "height": b - t}

    def grab_full(self):
        img = self.sct.grab(self.region())
        return np.asarray(Image.frombytes("RGB", img.size, img.rgb))

    def grab(self):
        """size x size RGB uint8, the policy input."""
        full = Image.fromarray(self.grab_full())
        return np.asarray(full.resize((self.size, self.size), Image.BILINEAR))

    def focus(self):
        """Bring the game to the front. Windows only allows this after a key event, hence the Alt tap."""
        import time
        import win32api
        import win32con
        fg = win32gui.GetForegroundWindow()
        if fg and win32gui.GetClassName(fg) in ("Windows.UI.Core.CoreWindow", "Shell_TrayWnd",
                                                "Shell_SecondaryTrayWnd"):
            # Start/search flyouts hold the foreground against every focus call; Esc closes them.
            # Only these shell flyouts get the Esc, never a window of another program.
            win32api.keybd_event(win32con.VK_ESCAPE, 0, 0, 0)
            win32api.keybd_event(win32con.VK_ESCAPE, 0, win32con.KEYEVENTF_KEYUP, 0)
            time.sleep(0.8)
            if self.has_focus():
                return True
        win32api.keybd_event(win32con.VK_MENU, 0, 0, 0)
        win32api.keybd_event(win32con.VK_MENU, 0, win32con.KEYEVENTF_KEYUP, 0)
        try:
            win32gui.SetForegroundWindow(self.hwnd)
        except Exception:
            pass
        if not self.has_focus():
            # The shell's search flyout (and some other windows) keep the foreground against a plain
            # SetForegroundWindow: attach to the foreground thread's input and minimize/restore the game.
            import ctypes
            import time
            import win32process
            fg = win32gui.GetForegroundWindow()
            t1 = win32process.GetWindowThreadProcessId(fg)[0]
            t2 = win32api.GetCurrentThreadId()
            ctypes.windll.user32.AttachThreadInput(t2, t1, True)
            try:
                win32gui.ShowWindow(self.hwnd, win32con.SW_MINIMIZE)
                time.sleep(0.3)
                win32gui.ShowWindow(self.hwnd, win32con.SW_SHOWNORMAL)
                win32gui.SetForegroundWindow(self.hwnd)
                win32gui.BringWindowToTop(self.hwnd)
            except Exception:
                pass
            finally:
                ctypes.windll.user32.AttachThreadInput(t2, t1, False)
            time.sleep(0.8)
        if not self.has_focus():
            # last resort, as a person would: click on the game's title bar (only after the PC has been idle)
            l, t, r, b = win32gui.GetWindowRect(self.hwnd)
            old = win32api.GetCursorPos()
            win32api.SetCursorPos(((l + r) // 2, t + 12))
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            time.sleep(0.8)
            if not self.has_focus():
                win32api.SetCursorPos(old)
        return self.has_focus()

    def wait_for_focus(self, timeout=600, stable=2.0):
        """Wait until the user clicks into the game and it stays in front for `stable` seconds."""
        import time
        t0, since = time.time(), None
        while time.time() - t0 < timeout:
            if self.has_focus():
                since = since or time.time()
                if time.time() - since >= stable:
                    return True
            else:
                since = None
            time.sleep(0.1)
        raise SystemExit("timed out waiting for the Minecraft window to be in front")

    @staticmethod
    def idle_seconds():
        """Seconds since the last keyboard or mouse input from anyone (GetLastInputInfo)."""
        import ctypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        info = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
        ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
        return (ctypes.windll.kernel32.GetTickCount() - info.dwTime) / 1000.0

    def has_focus(self):
        return win32gui.GetForegroundWindow() == self.hwnd

    def require_focus(self):
        """Stop before sending input anywhere else than the game."""
        if not self.has_focus():
            from . import controls
            controls.release_all()
            raise SystemExit("Minecraft window lost focus: input stopped for safety")
