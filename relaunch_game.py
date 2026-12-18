"""Bring the Minecraft client back if it closed during training: launcher -> Play -> Multiplayer ->
Direct Connect -> join the local training server. Uses only the launcher and game UI (mouse clicks).

Positions are fractions of the window, measured on the 26.4 client and launcher 3.46 at their default
layout. Exits 0 once the player is online, 1 if it gave up.
"""
import ctypes
import os
import subprocess
import sys
import time

ctypes.windll.shcore.SetProcessDpiAwareness(2)        # physical pixels for both rectangles and clicks

import win32api
import win32con
import win32gui
import win32process

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcrl.rcon import Rcon

LAUNCHER_APP = r"shell:AppsFolder\Microsoft.4297127D64EC6_8wekyb3d8bbwe!Minecraft"
GAME_PREFIX = "Minecraft 26"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def find(prefix):
    found = []
    win32gui.EnumWindows(lambda h, _: found.append(h) if win32gui.IsWindowVisible(h)
                         and win32gui.GetWindowText(h).startswith(prefix) else None, None)
    return found[0] if found else None


def front(h, show=win32con.SW_SHOWNORMAL):
    fg = win32gui.GetForegroundWindow()
    t1 = win32process.GetWindowThreadProcessId(fg)[0]
    t2 = win32api.GetCurrentThreadId()
    ctypes.windll.user32.AttachThreadInput(t2, t1, True)
    win32gui.ShowWindow(h, win32con.SW_MINIMIZE)
    time.sleep(0.3)
    win32gui.ShowWindow(h, show)
    try:
        win32gui.SetForegroundWindow(h)
        win32gui.BringWindowToTop(h)
    except Exception:
        pass
    ctypes.windll.user32.AttachThreadInput(t2, t1, False)
    time.sleep(0.8)
    return win32gui.GetForegroundWindow() == h


def click_rel(h, fx, fy, wait=2.0, show=win32con.SW_SHOWNORMAL):
    """Click at a fraction of the window's client area."""
    if win32gui.GetForegroundWindow() != h:
        front(h, show)
    l, t, r, b = win32gui.GetClientRect(h)
    x0, y0 = win32gui.ClientToScreen(h, (0, 0))
    win32api.SetCursorPos((x0 + int(fx * (r - l)), y0 + int(fy * (b - t))))
    time.sleep(0.2)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0)
    time.sleep(0.08)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0)
    time.sleep(wait)


def player_online():
    try:
        names = Rcon().cmd("list").split(":", 1)[-1].strip()
        return bool(names)
    except Exception:
        return False


def start_game():
    if find(GAME_PREFIX):
        return True
    h = find("Minecraft Launcher")
    if not h:
        log("starting the launcher")
        subprocess.Popen(["explorer.exe", LAUNCHER_APP])
        for _ in range(60):
            time.sleep(2)
            h = find("Minecraft Launcher")
            if h:
                break
        if not h:
            return False
        time.sleep(8)
    front(h, win32con.SW_MAXIMIZE)
    click_rel(h, 0.131, 0.060, 2, win32con.SW_MAXIMIZE)          # "Play" tab of Java Edition
    click_rel(h, 0.520, 0.714, 3, win32con.SW_MAXIMIZE)           # green Play button
    for _ in range(90):                    # the game takes about 30-60 s to reach the title screen
        time.sleep(2)
        if find(GAME_PREFIX):
            time.sleep(20)
            return True
    return False


DISCONNECT_REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcrl", "ref", "disconnected_buttons.png")


def disconnected_screen(h):
    """True on the "Connection lost" screen (the server went away): its two wide buttons match a saved crop.
    Measured at the 854x480 window; another size is treated as not matching."""
    from PIL import Image, ImageGrab
    import numpy as np
    l, t, r, b = win32gui.GetClientRect(h)
    if (r - l, b - t) != (854, 480) or not os.path.exists(DISCONNECT_REF):
        return False
    x0, y0 = win32gui.ClientToScreen(h, (0, 0))
    now = np.asarray(ImageGrab.grab((x0 + 228, y0 + 255, x0 + 625, y0 + 341)).convert("L"), float)
    ref = np.asarray(Image.open(DISCONNECT_REF).convert("L"), float)
    return now.shape == ref.shape and abs(now - ref).mean() < 25


def join_server():
    h = find(GAME_PREFIX)
    if not h:
        return False
    lh = find("Minecraft Launcher")
    if lh:
        win32gui.ShowWindow(lh, win32con.SW_MINIMIZE)
    if win32gui.GetForegroundWindow() != h:
        front(h)
    if disconnected_screen(h):               # "Back to server list" leads straight to the Direct Connect button
        log("connection-lost screen: back to the server list")
        click_rel(h, 0.498, 0.669, 3)
    else:
        click_rel(h, 0.498, 0.588, 3)        # Multiplayer
        click_rel(h, 0.313, 0.746, 3)        # "Proceed" on the third-party server notice (if shown)
    click_rel(h, 0.498, 0.823, 2)            # Direct Connect
    click_rel(h, 0.498, 0.740, 12)           # Join Server (address field already holds localhost)
    return player_online()


def main():
    for attempt in range(3):
        if player_online() and find(GAME_PREFIX):
            log("player online")
            return 0
        log(f"attempt {attempt + 1}: start game")
        if start_game() and join_server():
            log("joined the training server")
            return 0
        time.sleep(10)
    log("gave up")
    return 1


if __name__ == "__main__":
    sys.exit(main())
