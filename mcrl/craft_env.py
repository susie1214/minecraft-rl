"""Stage 3 on the real client: turn a log into planks in the player's inventory screen, from pixels.

What the policy sees     : the last 4 frames of the inventory panel (cropped from the game window), 84x84 RGB.
                           Screen capture does not include the Windows cursor, which a human player does see,
                           so the env draws a small cursor mark at the cursor position into each frame.
What only the env uses   : item counts in the inventory (RCON `clear <player> <item> 0`), for reward and resets.
                           Optional shaping (shaping > 0) pays for "the log has left the inventory slots", which
                           means it is on the cursor or in the crafting grid. Counted by RCON, so it is privileged
                           information used only inside the reward; the policy never sees it.
What scripts do instead  : resets (clear inventory, give items, open the inventory with E) over RCON and keys.
Actions (mouse/keyboard) : 0 noop, 1-4 move the cursor one slot up/down/left/right, 5 left click, 6 right click,
                           7 shift + left click. The cursor is moved by whole slots (SetCursorPos) instead of
                           free mouse motion, the same simplification as the fixed turn step in the log task.

Inventory layout (vanilla 176 x 166 GUI pixels, slot items 16 x 16) used for the cursor grid:
  rows of slot centers (GUI px y): 26 (helmet row / crafting top), 44 (crafting bottom), 92, 110, 128 (main), 150 (hotbar)
  columns (GUI px x): 16 + 18 * c for c = 0..8 ; crafting grid at columns 5 and 6 of the first two rows,
  the crafting result is reached from column 8 of either of the first two rows (center 162, 36).
Run `python calibrate_inventory.py` once to check these against a screenshot.
"""
import ctypes
import time
from collections import deque

import numpy as np
from PIL import Image, ImageDraw

from . import controls
from .rcon import Rcon
from .screen import Screen

ACTIONS = ["noop", "up", "down", "left", "right", "click", "right_click", "shift_click"]
ROWS_Y = [26, 44, 92, 110, 128, 150]
COLS_X = [16 + 18 * c for c in range(9)]
RESULT = (162, 36)
GUI_W, GUI_H = 176, 166
PANEL_GRAY = np.array([198, 198, 198])          # inventory panel background

user32 = ctypes.windll.user32


def gui_scale(w, h, cap=None):
    """Minecraft 'Auto' GUI scale: largest s with w >= 320 s and h >= 240 s."""
    s = max(1, min(w // 320, h // 240))
    return min(s, cap) if cap else s


class CraftEnv:
    def __init__(self, player=None, task="planks", step_seconds=0.15, max_steps=60, frame_size=84, stack=4,
                 shaping=0.0, gamma=0.99, start="random", seed=0):
        self.rcon = Rcon()
        self.player = player or self._find_player()
        self.screen = Screen(frame_size)
        self.task, self.step_seconds, self.max_steps = task, step_seconds, max_steps
        self.size, self.frames = frame_size, deque(maxlen=stack)
        self.shaping, self.gamma, self.start = shaping, gamma, start
        self.rng = np.random.default_rng(seed)
        self.actions = ACTIONS
        self.item, self.product = {"planks": ("oak_log", "oak_planks"),
                                   "table": ("oak_planks", "crafting_table")}[task]
        self.give = {"planks": 1, "table": 4}[task]

    # ---- RCON (reward and reset only) ----
    def _find_player(self):
        names = [n.strip() for n in self.rcon.cmd("list").split(":", 1)[-1].split(",")]
        names = [n for n in names if n]
        if not names:
            raise RuntimeError("no player online")
        return names[0]

    def count(self, item):
        out = self.rcon.cmd(f"clear {self.player} minecraft:{item} 0")
        digits = [int(t) for t in out.split() if t.isdigit()]
        return digits[0] if digits else 0

    # ---- screen geometry ----
    def geometry(self):
        r = self.screen.region()
        s = gui_scale(r["width"], r["height"])
        left = r["left"] + (r["width"] - GUI_W * s) // 2
        top = r["top"] + (r["height"] - GUI_H * s) // 2
        return left, top, s

    def cell_xy(self, row, col):
        """Screen pixel of a cursor cell."""
        left, top, s = self.geometry()
        gx, gy = (RESULT if (row <= 1 and col == 8) else (COLS_X[col], ROWS_Y[row]))
        return left + gx * s, top + gy * s

    def inventory_open(self):
        left, top, s = self.geometry()
        r = self.screen.region()
        img = self.screen.grab_full()
        # panel pixels just inside the top-left and bottom-right corners
        pts = [(left + 6 * s - r["left"], top + 70 * s - r["top"]), (left + 170 * s - r["left"], top + 75 * s - r["top"])]
        return all(np.abs(img[y, x].astype(int) - PANEL_GRAY).max() < 12 for x, y in pts)

    # ---- observation ----
    def _frame(self):
        left, top, s = self.geometry()
        r = self.screen.region()
        img = Image.fromarray(self.screen.grab_full())
        x0, y0 = left - r["left"], top - r["top"]
        crop = img.crop((x0, y0, x0 + GUI_W * s, y0 + GUI_H * s))
        cx, cy = self.cell_xy(*self.cursor)
        cx, cy = cx - left, cy - top
        d = ImageDraw.Draw(crop)                     # cursor mark (screen capture leaves the cursor out)
        d.polygon([(cx, cy), (cx + 7 * s, cy + 3 * s), (cx + 3 * s, cy + 7 * s)], fill=(20, 20, 20), outline=(255, 255, 255))
        self.frames.append(np.asarray(crop.resize((self.size, self.size), Image.BILINEAR)))

    def obs(self):
        return np.concatenate(list(self.frames), axis=-1)

    def _move_cursor(self):
        x, y = self.cell_xy(*self.cursor)
        user32.SetCursorPos(int(x), int(y))
        controls.mouse_move(1, 0)                   # a real input event so the game updates its hover state
        controls.mouse_move(-1, 0)

    # ---- episode ----
    def _ensure_inventory(self, want_open):
        for _ in range(4):
            if not self.screen.has_focus():
                self.screen.focus()
                time.sleep(1.0)
            if self.inventory_open() == want_open:
                return
            controls.tap("esc" if not want_open else "e", hold=0.08)
            time.sleep(0.6)
            if want_open and not self.inventory_open():      # a pause menu may have eaten the E
                controls.tap("esc", hold=0.08)
                time.sleep(0.6)
        raise RuntimeError("could not put the inventory screen in the wanted state")

    def reset(self):
        controls.release_all()
        self._ensure_inventory(False)                # closing returns grid and cursor items to the inventory
        c = self.rcon.cmd
        c(f"clear {self.player}")
        slot = int(self.rng.integers(0, 9))          # where the material sits in the hotbar
        c(f"item replace entity {self.player} hotbar.{slot} with minecraft:{self.item} {self.give}")
        self._ensure_inventory(True)
        if self.start == "random":
            self.cursor = [int(self.rng.integers(0, 6)), int(self.rng.integers(0, 9))]
        else:
            self.cursor = [5, slot]                  # easiest curriculum level: start on the material
        self._move_cursor()
        time.sleep(0.2)
        self.steps = 0
        self.phi = self._phi()
        self.frames.clear()
        for _ in range(self.frames.maxlen):
            self._frame()
        return self.obs()

    def _phi(self):
        # 1 while the material is out of the inventory slots (on the cursor or in the crafting grid)
        return float(self.count(self.item) < self.give) if self.shaping else 0.0

    def _apply(self, a):
        name = self.actions[a]
        r, col = self.cursor
        if name == "up":
            self.cursor = [max(0, r - 1), col]
        elif name == "down":
            self.cursor = [min(5, r + 1), col]
        elif name == "left":
            self.cursor = [r, max(0, col - 1)]
        elif name == "right":
            self.cursor = [r, min(8, col + 1)]
        if name in ("up", "down", "left", "right"):
            self._move_cursor()
        elif name == "click":
            controls.left(True); time.sleep(0.03); controls.left(False)
        elif name == "right_click":
            controls.right(True); time.sleep(0.03); controls.right(False)
        elif name == "shift_click":
            controls.key("lshift", True); time.sleep(0.03)
            controls.left(True); time.sleep(0.03); controls.left(False)
            controls.key("lshift", False)

    def step(self, a):
        t0 = time.time()
        self._apply(int(a))
        time.sleep(max(0.0, self.step_seconds - (time.time() - t0)))
        self._frame()
        self.steps += 1
        made = self.count(self.product)
        success = made > 0
        reward = (1.0 if success else 0.0) - 0.002
        phi = 0.0 if success else self._phi()
        if self.shaping:
            reward += self.shaping * (self.gamma * phi - self.phi)
        self.phi = phi
        done = success or self.steps >= self.max_steps
        info = {"success": success, "length": self.steps} if done else {}
        if done:
            controls.release_all()
        return self.obs(), reward, done, info

    def close(self):
        controls.release_all()
        self.rcon.close()
