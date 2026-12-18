"""Skill library for the item progression in a normal survival world (real client, real keyboard and mouse).

Every action reaches the game as keyboard and mouse input (SendInput), the same channel a player uses.
Privileged information (labelled): RCON reads of the player's position, view angles, inventory counts and
block types around the player. A pixel-only agent would have to infer these from the screen; the planner and
the scripted skills use them so that progression is possible within the project's time budget. Learned pixel
skills (PPO, imitation) are plugged in where they already work (see agent_progress.py).

Coordinates: Minecraft yaw 0 = facing +z (south), 90 = facing -x (west); pitch > 0 looks down.
Mouse: 0.15 degree per pixel at 100% sensitivity (measured in stage 1 on 26.4).
"""
import ctypes
import math
import os
import re
import time

import numpy as np
from PIL import Image

from . import controls
from .rcon import Rcon
from .screen import Screen

DEG_PER_PX = 0.15
EYE = 1.62
REACH = 4.3
user32 = ctypes.windll.user32

# GUI layout (vanilla, GUI pixels). Recipe book: 147 x 166 panel, search box, 5 x 4 recipe buttons of 25 px.
BOOK_W, PANEL_H = 147, 166
SCREENS = {  # result slot centre and recipe book button centre, relative to the container's left/top
    "inventory": {"result": (162, 36), "book_btn": (114, None)},
    "table": {"result": (133, 44), "book_btn": (15, None)},
    "furnace": {"result": (124, 43), "book_btn": (30, None)},
}


class Stuck(Exception):
    pass


class NoTool(Stuck):
    pass


class Bot:
    def __init__(self, player=None, log=print, shots="results/milestones"):
        self.rcon = Rcon()
        self.player = player or self._find_player()
        self.screen = Screen()
        self.log, self.shots = log, shots
        os.makedirs(shots, exist_ok=True)
        # skip the death screen (setup, labelled). keep_inventory is NOT forced any more: since 2026-12-13 the run
        # follows default survival rules (items drop where the player dies and must be walked back to).
        self.cmd("gamerule immediate_respawn true")
        self.deaths = 0

    # ------------------------------------------------------------------ privileged reads (RCON)
    def _find_player(self):
        names = [n.strip() for n in self.rcon.cmd("list").split(":", 1)[-1].split(",")]
        names = [n for n in names if n and not re.fullmatch(r"rl\d+", n)]
        if not names:
            raise RuntimeError("no player online")
        return names[0]

    def cmd(self, c):
        return self.rcon.cmd(c)

    def pos(self):
        for _ in range(20):                      # None while dead or between respawn packets: wait
            v = [float(x) for x in re.findall(r"(-?[\d.]+)d", self.cmd(f"data get entity {self.player} Pos"))]
            if len(v) == 3:
                return tuple(v)
            time.sleep(0.5)
        raise Stuck("player position unavailable")

    def rot(self):
        v = [float(x) for x in re.findall(r"(-?[\d.]+)f", self.cmd(f"data get entity {self.player} Rotation"))]
        return tuple(v) if len(v) == 2 else None

    def count(self, item):
        """Items in the inventory. item may be a tag such as #minecraft:logs."""
        ref = item if item.startswith("#") or ":" in item else f"minecraft:{item}"
        m = re.search(r"(\d+)", self.cmd(f"clear {self.player} {ref} 0"))
        return int(m.group(1)) if m else 0

    def is_block(self, x, y, z, block):
        ref = block if block.startswith("#") or ":" in block else f"minecraft:{block}"
        # "at <player>" puts the check in the player's dimension (RCON alone runs in the overworld)
        return "passed" in self.cmd(f"execute at {self.player} if block {x} {y} {z} {ref}")

    def solid(self, x, y, z):
        return not (self.is_block(x, y, z, "#minecraft:air") or self.is_block(x, y, z, "water")
                    or self.is_block(x, y, z, "#minecraft:replaceable")
                    or self.is_block(x, y, z, "nether_portal"))      # walk-through, and it cannot be mined

    def find(self, block, radius=24, dy=(-8, 12), limit=1, exposed=False):
        """Nearest blocks of a type, scanning shells outward from the player."""
        p = self.pos()
        cx, cy, cz = math.floor(p[0]), math.floor(p[1]), math.floor(p[2])
        hits = []
        for r in range(0, radius + 1):
            for x in range(cx - r, cx + r + 1):
                for z in range(cz - r, cz + r + 1):
                    if max(abs(x - cx), abs(z - cz)) != r:
                        continue
                    for y in range(cy + dy[0], cy + dy[1] + 1):
                        if self.is_block(x, y, z, block):
                            if exposed and not any(self.is_block(x + a, y + b, z + c, "#minecraft:air") for a, b, c in
                                                   ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))):
                                continue
                            hits.append((x, y, z))
            if len(hits) >= limit:
                break
        hits.sort(key=lambda b: (b[0] + .5 - p[0]) ** 2 + (b[2] + .5 - p[2]) ** 2 + (b[1] - p[1]) ** 2)
        return hits[:limit]

    def inventory(self):
        """{slot: (item, count)} from the player's NBT (privileged). Items are split by brace depth because
        damaged or enchanted items carry nested {components: {...}}."""
        txt = self.cmd(f"data get entity {self.player} Inventory")
        txt = txt[txt.find("["):]
        items, depth, startpos = [], 0, None
        for i, ch in enumerate(txt):
            if ch == "{":
                if depth == 0:
                    startpos = i
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0 and startpos is not None:
                    items.append(txt[startpos:i + 1])
        out = {}
        for body in items:
            top = re.sub(r"components: \{.*\}, ", "", body)        # drop nested parts before matching
            sl, it, c = re.search(r"Slot: (\d+)b", top), re.search(r'id: "minecraft:([a-z_]+)"', top), re.search(r"count: (\d+)", top)
            if sl and it:
                out[int(sl.group(1))] = (it.group(1), int(c.group(1)) if c else 1)
        return out

    # ------------------------------------------------------------------ focus and safety
    def ensure_focus(self, idle_needed=10.0):
        if self.screen.has_focus():
            return
        controls.release_all()
        self.log("Minecraft is not in front: waiting until the PC is idle")
        while not self.screen.has_focus():
            if self.screen.idle_seconds() >= idle_needed:
                ok = self.screen.focus()
                if not ok:
                    import win32gui
                    fg = win32gui.GetForegroundWindow()
                    self.log(f"focus failed, in front: {win32gui.GetClassName(fg) if fg else None}")
            time.sleep(1.0)
        time.sleep(1.0)

    def air(self):
        m = re.search(r"(-?\d+)s", self.cmd(f"data get entity {self.player} Air"))
        return int(m.group(1)) if m else 300

    def breathe(self):
        """Drowning guard: with less than half the air left, stop and swim up (hold space)."""
        a = self.air()
        if a >= 280:
            q = self.pos()                        # head out of water here: the way back if a tunnel floods
            h = getattr(self, "dry_hist", [])
            if not h or abs(h[-1][0] - q[0]) + abs(h[-1][2] - q[2]) > 2:
                h.append(q)
                self.dry_hist = h[-40:]
            # go back to a dry spot some blocks behind: the spot where the head went under is no way out
            far = [p for p in self.dry_hist if abs(p[0] - q[0]) + abs(p[2] - q[2]) >= 5]
            self.last_dry = far[-1] if far else q
        if a >= 150:
            return
        controls.left(False)
        controls.key("w", False)
        controls.key("space", True)
        t0 = time.time()
        while time.time() - t0 < 3 and self.air() < 280:
            time.sleep(0.2)
        controls.key("space", False)
        if self.air() < 150 and getattr(self, "last_dry", None) and not getattr(self, "_going_back", False):
            # still under water: a flooded tunnel or cave has no surface above, go back to the last dry spot
            q = self.last_dry
            self.log(f"breathe: no air above, back to {q[0]:.0f},{q[1]:.0f},{q[2]:.0f}")
            controls.key("space", True)
            self._going_back = True            # walk_to calls breathe again: no nested walk back
            try:
                self.walk_to(q[0], q[2], stop=0.5, timeout=10, dig=False)
            except Stuck as e:
                self.log(f"breathe: way back failed {e}")
            finally:
                self._going_back = False
                controls.key("space", False)

    def health(self):
        m = re.search(r"(-?[\d.]+)f", self.cmd(f"data get entity {self.player} Health"))
        return float(m.group(1)) if m else None

    def ensure_world(self):
        """Close any open screen (pause menu, inventory, death screen) so mouse moves turn the view."""
        for _ in range(6):
            self.ensure_focus()
            if (self.health() or 1) <= 0:          # death screen: press the respawn button
                self.deaths += 1
                r = self.screen.region()
                bx, by = r["left"] + 0.5 * r["width"], r["top"] + 0.592 * r["height"]
                self.hover(bx, by)
                time.sleep(0.6)                     # the button reacts only after the cursor rests on it
                self.click(bx, by)
                time.sleep(2.0)
            # several tries: right after a menu closes the first mouse moves are often dropped
            for _ in range(3):
                before = self.rot()
                controls.mouse_move(30, 0)
                time.sleep(0.35)
                after = self.rot()
                if before and after and abs(after[0] - before[0]) > 0.5:
                    controls.mouse_move(-30, 0)
                    return
            controls.tap("esc", hold=0.12)
            time.sleep(1.0)
        raise Stuck("could not return to the game view")

    def snap(self, name):
        path = os.path.join(self.shots, f"{name}.png")
        Image.fromarray(self.screen.grab_full()).save(path)
        self.log(f"screenshot {path}")
        return path

    # ------------------------------------------------------------------ looking and moving
    def look(self, yaw, pitch, tol=1.5, tries=8):
        """Turn the camera. The rotation read back comes from the server, a tick or two behind the client:
        move, then wait until two reads agree before correcting again (else each correction is added on top
        of one still in flight, the camera overshoots, jitters, and ends off target)."""
        last = None
        for _ in range(tries * 3):
            r = self.rot()
            if not r:
                continue
            if last is not None and (abs((r[0] - last[0] + 180) % 360 - 180) > 0.05 or abs(r[1] - last[1]) > 0.05):
                last = r                        # still settling from the last move
                time.sleep(0.05)
                continue
            last = r
            dyaw = (yaw - r[0] + 180) % 360 - 180
            dpitch = max(-89.0, min(89.0, pitch)) - r[1]
            if abs(dyaw) < tol and abs(dpitch) < tol:
                return True
            controls.mouse_move(round(dyaw / DEG_PER_PX), round(dpitch / DEG_PER_PX))
            last = None
            time.sleep(0.1)
            last = self.rot()
            time.sleep(0.05)
        return False

    def angles_to(self, x, y, z):
        p = self.pos()
        dx, dy, dz = x - p[0], y - (p[1] + EYE), z - p[2]
        yaw = math.degrees(math.atan2(-dx, dz))
        pitch = -math.degrees(math.atan2(dy, math.hypot(dx, dz)))
        return yaw, pitch, math.sqrt(dx * dx + dy * dy + dz * dz)

    def look_at(self, x, y, z, tol=1.5):
        yaw, pitch, _ = self.angles_to(x, y, z)
        return self.look(yaw, pitch, tol)

    def walk_to(self, x, z, stop=1.0, timeout=30.0, dig=True):
        """Greedy walk with jumping; digs through what blocks the way."""
        t0, last, last_t = time.time(), None, time.time()
        try:
            while time.time() - t0 < timeout:
                self.ensure_focus()
                p = self.pos()
                wet = self.is_block(math.floor(p[0]), math.floor(p[1] + 0.2), math.floor(p[2]), "water")
                controls.key("space", wet)              # swim at the surface while crossing water
                if self.is_block(math.floor(p[0]), math.floor(p[1] + EYE), math.floor(p[2]), "water"):
                    self.breathe()
                d = math.hypot(x - p[0], z - p[2])
                if d <= stop:
                    return True
                yaw = math.degrees(math.atan2(-(x - p[0]), z - p[2]))
                hook = getattr(self, "walk_hook", None)
                if hook and not getattr(self, "_in_hook", False):   # mobs on long bridge walks (run 129)
                    self._in_hook = True
                    try:
                        hit = hook(self)
                    finally:
                        self._in_hook = False
                    if hit:
                        controls.key("w", False)
                        return False
                if self.unsafe_ahead(p, yaw):
                    self.log(f"walk_to: lava or a drop ahead of {p[0]:.0f},{p[1]:.0f},{p[2]:.0f}, stop")
                    return False
                controls.key("w", False)
                self.look(yaw, 10.0, tol=6)
                controls.key("w", True)
                controls.key("lctrl", d > 4)
                time.sleep(0.25)
                q = self.pos()
                moved = math.hypot(q[0] - p[0], q[2] - p[2])
                if moved < 0.08:
                    controls.tap("space", hold=0.25)
                    if last and time.time() - last_t > 1.5 and math.hypot(q[0] - last[0], q[2] - last[2]) < 0.3 and dig:
                        controls.key("w", False)
                        self._dig_ahead(yaw)
                        last_t = time.time()
                else:
                    last, last_t = q, time.time()
                if last is None:
                    last = q
        finally:
            controls.key("w", False)
            controls.key("lctrl", False)
            controls.key("space", False)
        return False

    def unsafe_ahead(self, p, yaw):
        """Lava at the next one or two cells (feet level or up to 3 below), or a drop of 5+ (privileged block read,
        a player sees the same lava on screen)."""
        fx, fz = -math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        fy = math.floor(p[1] + 0.01)
        for k in (0.8, 1.6):
            bx, bz = math.floor(p[0] + fx * k), math.floor(p[2] + fz * k)
            for dy in (1, 0, -1, -2, -3):
                if self.is_block(bx, fy + dy, bz, "lava"):
                    return True
            if k == 0.8 and not any(self.solid(bx, fy - d, bz) or self.is_block(bx, fy - d, bz, "water")
                                    for d in range(1, 6)):
                return True
        return False

    def _dig_ahead(self, yaw):
        p = self.pos()
        fx, fz = -math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        bx, bz = math.floor(p[0] + fx * 0.9), math.floor(p[2] + fz * 0.9)
        by = math.floor(p[1] + 0.01)
        for y in (by + 1, by, by + 2):
            if self.solid(bx, y, bz) and not self.is_block(bx, y, bz, "bedrock"):
                try:
                    self.mine(bx, y, bz, collect=False)
                except NoTool:          # stone without a pickaxe: leave it, walk_to jumps or the caller detours
                    return

    # ------------------------------------------------------------------ hands
    def held_name(self):
        m = re.search(r'id: "minecraft:([a-z_]+)"', self.cmd(f"data get entity {self.player} SelectedItem"))
        return m.group(1) if m else None

    def hold_attack_until(self, cond, timeout):
        controls.left(False)                    # a button the game still sees as down would swallow this press
        time.sleep(0.05)
        controls.left(True)
        t0 = time.time()
        try:
            n = 0
            while time.time() - t0 < timeout:
                time.sleep(0.1)
                if cond():
                    return True
                n += 1
                if n % 10 == 0 and self.air() < 150:
                    self.breathe()
                    controls.left(True)
        finally:
            controls.left(False)
        return False

    def first_solid_on_ray(self, x, y, z):
        """First solid cell on the straight line from the eye to the centre of (x, y, z) (privileged)."""
        p = self.pos()
        ex, ey, ez = p[0], p[1] + EYE, p[2]
        tx, ty, tz = x + .5, y + .5, z + .5
        n = int(math.dist((ex, ey, ez), (tx, ty, tz)) / 0.05)
        seen = set()
        for i in range(1, n):
            t = i / n
            c = (math.floor(ex + (tx - ex) * t), math.floor(ey + (ty - ey) * t), math.floor(ez + (tz - ez) * t))
            if c == (x, y, z):
                return None
            if c in seen:
                continue
            seen.add(c)
            if self.solid(*c):
                return c
        return None

    HARD = {"dirt": .5, "grass_block": .6, "sand": .5, "gravel": .6, "clay": .6, "snow_block": .2, "mud": .5,
            "stone": 1.5, "cobblestone": 2, "andesite": 1.5, "diorite": 1.5, "granite": 1.5, "tuff": 1.5,
            "deepslate": 3, "cobbled_deepslate": 3.5, "netherrack": .4, "obsidian": 50, "end_stone": 3,
            "#minecraft:logs": 2, "#minecraft:planks": 2, "#minecraft:leaves": .2, "#minecraft:coal_ores": 3,
            "#minecraft:iron_ores": 3, "#minecraft:gold_ores": 3, "#minecraft:diamond_ores": 3,
            "#minecraft:copper_ores": 3, "#minecraft:redstone_ores": 3, "#minecraft:lapis_ores": 3}
    SPEED = {"wooden": 2, "stone": 4, "iron": 6, "diamond": 8, "golden": 12}

    def break_time(self, x, y, z):
        """Seconds to break this block with the item in hand (Minecraft's formula, common blocks only)."""
        h = next((v for k, v in self.HARD.items() if self.is_block(x, y, z, k)), 2.0)
        held = self.held_name() or ""
        for kind in ("pickaxe", "axe", "shovel"):
            if held.endswith("_" + kind) and self.is_block(x, y, z, f"#minecraft:mineable/{kind}"):
                return 1.5 * h / self.SPEED.get(held.split("_")[0], 1)
        # netherrack (0.4) also needs a pickaxe: by hand it is 5 x hardness, else the hold lets go too soon (run 120)
        needs_pick = self.is_block(x, y, z, "#minecraft:mineable/pickaxe") and not self.is_block(x, y, z, "#minecraft:ice")
        return (5.0 if needs_pick else 1.5) * h

    def ray_reaches(self, pt, target):
        """True when the straight line from the eye to `pt` meets no solid cell before the `target` cell."""
        p = self.pos()
        e = (p[0], p[1] + EYE, p[2])
        n = max(2, int(math.dist(e, pt) / 0.05))
        for i in range(1, n + 1):
            t = i / n
            c = tuple(math.floor(e[j] + (pt[j] - e[j]) * t) for j in range(3))
            if c == tuple(target):
                return True
            if self.solid(*c):
                return False
        return False

    def aim_point(self, x, y, z):
        """Centre of an exposed face of the block that faces the eye (a block centre can hide behind a corner)."""
        p = self.pos()
        eye = (p[0], p[1] + EYE, p[2])
        best = None
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            if self.solid(x + dx, y + dy, z + dz):
                continue
            f = (x + .5 + dx * 0.45, y + .5 + dy * 0.45, z + .5 + dz * 0.45)
            v = (eye[0] - f[0], eye[1] - f[1], eye[2] - f[2])
            if v[0] * dx + v[1] * dy + v[2] * dz <= 0:
                continue                                    # face looks away from us
            d = math.dist(eye, f)
            if best is None or d < best[0]:
                best = (d, f)
        return best[1] if best else (x + .5, y + .5, z + .5)

    def mine(self, x, y, z, collect=True, timeout=12.0, _depth=0):
        """Break one block with the held tool. Returns True when it became air. A block in the line of
        sight is broken first (a player would also have to)."""
        if not self.solid(x, y, z):
            return True
        yaw, pitch, dist = self.angles_to(x + .5, y + .5, z + .5)
        if dist > REACH:
            self.walk_to(x + .5, z + .5, stop=2.5)
            if self.angles_to(x + .5, y + .5, z + .5)[2] > REACH + 0.5:   # straight above/below: walking
                raise Stuck(f"block {x},{y},{z} out of reach")              # cannot help, do not swing 12 s
        p = self.pos()
        px, pz = math.floor(p[0]), math.floor(p[2])
        if _depth == 0 and abs(x - px) == 1 and abs(z - pz) == 1:
            # diagonal neighbour: both side blocks can hide it, open one side first
            if self.solid(x, y, pz) and self.solid(px, y, z) and not self.is_block(x, y, pz, "bedrock"):
                self.mine(x, y, pz, collect=False, timeout=timeout, _depth=1)
        occ = self.first_solid_on_ray(x, y, z)
        if occ and _depth < 3 and not self.is_block(*occ, "bedrock"):
            self.mine(*occ, collect=False, timeout=timeout, _depth=_depth + 1)
        self.ensure_focus()
        self.pick_tool(x, y, z)
        # one aim point whose line of sight reaches this block first (block centre, else just inside an open
        # face), then hold the button with the camera still: moving the crosshair or letting go resets the break
        cands = [(x + .5, y + .5, z + .5)]
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            if not self.solid(x + dx, y + dy, z + dz):
                cands.append((x + .5 + dx * 0.3, y + .5 + dy * 0.3, z + .5 + dz * 0.3))
        pts = [c for c in cands if self.ray_reaches(c, (x, y, z))] or cands[:1]
        pts += [c for c in cands if c not in pts]
        # hold about as long as this block takes with this tool; no break by then = the crosshair is on another
        # block (the client's view differs a little from the server-side geometry): aim again at once
        seg = 1.5 * self.break_time(x, y, z) + 0.6
        t_mine, ok, aimed = time.time(), False, False
        k = 0
        while time.time() - t_mine < timeout:
            pt = pts[k % len(pts)]
            if k >= len(pts):                   # every point tried once: nudge around them
                pt = (pt[0] + (0.15 if k % 2 else -0.15), pt[1] + (0.15 if k % 3 else -0.15), pt[2])
            aimed = self.look_at(*pt, tol=0.8)
            ok = self.hold_attack_until(lambda: not self.solid(x, y, z), min(seg, timeout - (time.time() - t_mine)))
            if ok:
                break
            k += 1
        if not ok:
            r = self.rot()
            self.log(f"mine: timeout {timeout:.0f}s at {x},{y},{z} aimed={aimed} rot={r} held={self.held_name()}")
        elif time.time() - t_mine > 4:
            self.log(f"mine: slow {time.time() - t_mine:.1f}s at {x},{y},{z} held={self.held_name()}")
        if ok and collect:
            time.sleep(0.3)
            p = self.pos()
            if math.hypot(x + .5 - p[0], z + .5 - p[2]) > 1.0:
                self.walk_to(x + .5, z + .5, stop=0.6, timeout=6, dig=False)
            time.sleep(0.3)
        return ok

    TOOLS = {"pickaxe": ["diamond_pickaxe", "iron_pickaxe", "stone_pickaxe", "wooden_pickaxe"],
             "axe": ["diamond_axe", "iron_axe", "stone_axe", "wooden_axe"],
             "shovel": ["diamond_shovel", "iron_shovel", "stone_shovel", "wooden_shovel"]}

    def pick_tool(self, x, y, z):
        """Hold the right tool for the block, like a player would; never wear out tools on the wrong block."""
        for kind in ("pickaxe", "axe", "shovel"):
            if self.is_block(x, y, z, f"#minecraft:mineable/{kind}"):
                order = self.TOOLS[kind]
                hard = any(self.is_block(x, y, z, f"#minecraft:{o}") for o in ("diamond_ores", "gold_ores", "redstone_ores",
                                                                                "emerald_ores")) or self.is_block(x, y, z, "obsidian")
                if kind == "pickaxe" and not hard:
                    order = order[::-1]                 # cheapest pickaxe for plain stone, save the good ones
                    order = [t for t in order if t != "wooden_pickaxe"] + ["wooden_pickaxe"]
                for t in order:
                    if self.count(t) and self.hold_item(t):
                        return t
                if kind == "pickaxe" and not self.is_block(x, y, z, "#minecraft:mineable/shovel") \
                        and not getattr(self, "bare_hand_ok", False):
                    raise NoTool("no pickaxe")
                break
        return None          # no fitting tool: any item breaks it at hand speed, keep what is in the hand

    def select_hotbar(self, slot):
        controls.tap(str(slot + 1), hold=0.04)
        time.sleep(0.1)

    def hold_item(self, item):
        """Put `item` in the hand: press its hotbar number, or move it to the hotbar through the inventory."""
        inv = self.inventory()
        for s, (name, _) in inv.items():
            if s < 9 and name == item:
                self.select_hotbar(s)
                return True
        for s, (name, _) in inv.items():
            if 9 <= s < 36 and name == item:
                target = next((h for h in range(9) if h not in inv), 8)
                gui = self.open_screen("inventory")
                self.hover(*self.inv_slot_xy(gui, s))
                controls.tap(str(target + 1), hold=0.05)
                time.sleep(0.2)
                self.close_screen()
                self.select_hotbar(target)
                return True
        return False

    def use(self):
        controls.right(True)
        time.sleep(0.05)
        controls.right(False)
        time.sleep(0.25)

    def place(self, item, x, y, z):
        """Place a block at (x, y, z) on top of the block below it."""
        if not self.hold_item(item):
            raise Stuck(f"no {item} to place")
        p = self.pos()
        if (x, z) == (math.floor(p[0]), math.floor(p[2])) and y in (math.floor(p[1]), math.floor(p[1]) + 1):
            raise Stuck("cannot place into our own body")
        self.look_at(x + .5, y + 0.02, z + .5)
        before = self.count(item)
        self.use()
        if self.count(item) == before:
            return None
        if self.is_block(x, y, z, item):
            return (x, y, z)
        # the view ray can hit a neighbouring block first: find where it went
        hits = [b for b in self.find(item, radius=5, dy=(-3, 3), limit=8)]
        hits.sort(key=lambda b: (b[0] - x) ** 2 + (b[1] - y) ** 2 + (b[2] - z) ** 2)
        return hits[0] if hits else None

    # ------------------------------------------------------------------ screens (inventory, table, furnace)
    def gui(self):
        r = self.screen.region()
        s = max(1, min(r["width"] // 320, r["height"] // 240))
        return r, s

    def _panel_open(self):
        r, s = self.gui()
        img = self.screen.grab_full()
        gw, gh = r["width"] // s, r["height"] // s
        top = (gh - PANEL_H) // 2
        y = (top + 100) * s
        xs = [((gw - 176) // 2 + 4) * s, ((gw - 147) // 2 - 86 + 4) * s, (177 + (gw - 376) // 2 + 4) * s]
        return any(abs(int(img[y, x][0]) - 198) < 10 and abs(int(img[y, x][2]) - 198) < 10 for x in xs)

    def _book_open(self):
        r, s = self.gui()
        img = self.screen.grab_full()
        gw, gh = r["width"] // s, r["height"] // s
        x, y = ((gw - 147) // 2 - 86 + 6) * s, ((gh - PANEL_H) // 2 + 120) * s
        return abs(int(img[y, x][0]) - 198) < 10

    def layout(self, kind):
        """Screen pixel positions of the open container screen with the recipe book open."""
        r, s = self.gui()
        gw, gh = r["width"] // s, r["height"] // s
        left = 177 + (gw - 176 - 200) // 2
        top = (gh - PANEL_H) // 2
        book_l = (gw - 147) // 2 - 86

        def px(gx, gy):
            return r["left"] + gx * s, r["top"] + gy * s
        L = {"s": s, "left": left, "top": top,
             "result": px(left + SCREENS[kind]["result"][0], top + SCREENS[kind]["result"][1]),
             "search": px(book_l + 25 + 40, top + 14 + 5),
             "filter": px(book_l + 110 + 13, top + 12 + 8),
             "recipe": [px(book_l + 11 + 25 * c + 12, top + 31 + 25 * rw + 12) for rw in range(4) for c in range(5)],
             "px": px}
        return L

    def inv_slot_xy(self, L, slot):
        left, top = L["left"], L["top"]
        if slot < 9:
            return L["px"](left + 16 + 18 * slot, top + 150)
        rw, c = divmod(slot - 9, 9)
        return L["px"](left + 16 + 18 * c, top + 92 + 18 * rw)

    def hover(self, x, y):
        user32.SetCursorPos(int(x), int(y))
        controls.mouse_move(1, 0)
        controls.mouse_move(-1, 0)
        time.sleep(0.08)

    def click(self, x, y, shift=False, button="left"):
        self.hover(x, y)
        if shift:
            controls.key("lshift", True)
            time.sleep(0.03)
        b = controls.left if button == "left" else controls.right
        b(True)
        time.sleep(0.04)
        b(False)
        if shift:
            controls.key("lshift", False)
        time.sleep(0.15)

    def open_screen(self, kind, table_at=None):
        self.ensure_world()
        if kind == "inventory":
            controls.tap("e", hold=0.08)
        else:
            self.look_at(table_at[0] + .5, table_at[1] + .5, table_at[2] + .5)
            self.use()
        time.sleep(0.6)
        if not self._panel_open():
            raise Stuck(f"{kind} screen did not open")
        if not self._book_open():
            r, s = self.gui()
            gw, gh = r["width"] // s, r["height"] // s
            left = (gw - 176) // 2
            bx = SCREENS[kind]["book_btn"][0]
            by = gh // 2 - (22 if kind == "inventory" else 49) + 9
            self.click(r["left"] + (left + bx) * s, r["top"] + by * s)
            time.sleep(0.4)
        L = self.layout(kind)
        # "craftable only" filter: green when on, so recipe groups show the variant we can make
        fx, fy = L["filter"]
        reg = self.screen.region()
        img = self.screen.grab_full()
        px = img[fy - reg["top"], fx - 10 * L["s"] - reg["left"]]
        if not (int(px[1]) > int(px[0]) + 30):
            self.click(fx, fy)
            time.sleep(0.3)
        return L

    def close_screen(self):
        controls.tap("esc", hold=0.08)
        time.sleep(0.4)

    def craft(self, query, product, n=1, kind="inventory", table_at=None, result_index=0):
        """Craft through the recipe book: search, click the recipe, shift-click the result.
        Stops when the inventory holds `n` more of `product`."""
        start = self.count(product)
        L = self.open_screen(kind, table_at)
        try:
            self.click(*L["search"])
            for _ in range(24):
                controls.tap("backspace", hold=0.02)
            controls.type_text(query)
            time.sleep(0.4)
            for _ in range(64):
                if self.count(product) - start >= n:
                    break
                self.click(*L["recipe"][result_index])
                time.sleep(0.15)
                before = self.count(product)
                self.click(*L["result"], shift=True)
                time.sleep(0.2)
                if self.count(product) == before:
                    break
        finally:
            self.close_screen()
        made = self.count(product) - start
        self.log(f"craft {product}: +{made}")
        return made

    # ------------------------------------------------------------------ strength
    def strength(self):
        out = {}
        for a in ("attack_damage", "armor", "armor_toughness"):
            m = re.search(r"(-?[\d.]+)", self.cmd(f"attribute {self.player} minecraft:{a} get").split("is")[-1])
            out[a] = float(m.group(1)) if m else None
        return out

    def close(self):
        controls.release_all()
        self.rcon.close()


def ground_spots(bot, dmax=3):
    """Air cells with solid ground below and air above, nearest first, excluding our own cell (privileged scan)."""
    p = bot.pos()
    px, py, pz = math.floor(p[0]), math.floor(p[1] + 0.01), math.floor(p[2])
    out = []
    for dx in range(-dmax, dmax + 1):
        for dz in range(-dmax, dmax + 1):
            if (dx, dz) == (0, 0):
                continue
            for y in (py, py - 1, py + 1):
                x, z = px + dx, pz + dz
                if not bot.solid(x, y, z) and bot.solid(x, y - 1, z) and not bot.solid(x, y + 1, z):
                    out.append((abs(dx) + abs(dz) + abs(y - py), (x, y, z)))
                    break
    return [c for _, c in sorted(out)]


def ground_spot(bot, dmin=2, dmax=3):
    for c in ground_spots(bot, dmax):
        return c
    return None


DANGER = ("lava", "water")


def cell(bot):
    p = bot.pos()
    return math.floor(p[0]), math.floor(p[1] + 0.2), math.floor(p[2])   # +0.2: soul sand tops out at .875 (run 117 stood "inside" it)


def dangerous_near(bot, x, y, z):
    """Lava or water next to a block we are about to open (privileged)."""
    for a, b, c in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0)):
        for d in DANGER:
            if bot.is_block(x + a, y + b, z + c, d):
                return d
    return None


def step_cell(bot, dx, dy, dz, allow_water=False):
    """Move one block (dx, dz in -1..1 on one axis, dy in -1..1), digging the two-high passage first."""
    bot.breathe()
    x, y, z = cell(bot)
    nx, ny, nz = x + dx, y + dy, z + dz
    need = [(nx, ny, nz), (nx, ny + 1, nz)]
    if dy > 0:
        need.append((x, y + 2, z))              # head room for the jump
        if not bot.solid(nx, y, nz):            # the step up lands on (nx, y, nz): over a void that is a jump to death
            raise Stuck(f"no block to step up onto at {(nx, y, nz)}")
    if dy < 0:
        need.append((nx, ny + 2, nz))
    for b in need:
        if bot.is_block(*b, "lava") or (bot.is_block(*b, "water") and not allow_water):
            raise Stuck(f"liquid at {b}")
        for _ in range(4):                       # fire on netherrack burns forever: punch it out, as a player does
            if not (bot.is_block(*b, "fire") or bot.is_block(*b, "soul_fire")):
                break
            yaw, pitch, _d = bot.angles_to(b[0] + 0.5, b[1] + 0.1, b[2] + 0.5)
            bot.look(yaw, pitch, tol=3, tries=4)
            controls.left(True); time.sleep(0.05); controls.left(False)
            time.sleep(0.3)
        if bot.is_block(*b, "fire") or bot.is_block(*b, "soul_fire"):
            raise Stuck(f"fire at {b}")          # soul sand valley fires: run 103 "went up in flames"
        if bot.solid(*b):
            if not bot.count("diamond_pickaxe") and any(bot.is_block(*b, u) for u in ("obsidian", "crying_obsidian", "bedrock")):
                raise Stuck(f"unbreakable block at {b}")      # a portal frame: 12 s of swings do nothing
            d = dangerous_near(bot, *b)
            if d == "lava" or (d and not allow_water):
                raise Stuck(f"{d} next to {b}")
            for _ in range(4):                  # gravel and sand fall back in
                if not bot.solid(*b):
                    break
                # bare hands take 15 s on deepslate (5x its hardness): give them the time
                bot.mine(*b, collect=False, timeout=25 if getattr(bot, "bare_hand_ok", False) else 12)
    if not bot.solid(nx, ny - 1, nz) and dy <= 0:
        if bot.is_block(nx, ny - 1, nz, "lava") or bot.is_block(nx, ny - 2, nz, "lava"):
            raise Stuck("lava below the next cell")
        if not allow_water and not any(bot.solid(nx, ny - k, nz) or bot.is_block(nx, ny - k, nz, "water")
                                       for k in range(1, 6 if bot.health() >= 12 else 4)):   # 5 = 2 hearts, healthy
            raise Stuck(f"open drop below {(nx, ny, nz)}")     # a fall of 3+ hurts, 20+ kills
    if dy > 0:
        controls.tap("space", hold=0.3)
    # on a ledge or a one-wide bridge the walk loop (0.25 s per check, ~1 block) can carry us past the target:
    # sneak whenever the floor around the next cell is open, sneaking never walks off an edge
    risky = any(not bot.solid(nx + a, ny - 1, nz + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    if risky:
        controls.key("lshift", True)
    try:
        ok = bot.walk_to(nx + .5, nz + .5, stop=0.25, timeout=6 if risky else 4, dig=False)
    finally:
        if risky:
            controls.key("w", False)
            time.sleep(0.3)
            controls.key("lshift", False)
    time.sleep(0.15)
    return ok


def tunnel_to(bot, tx, ty, tz, stop=1, max_steps=200, allow_water=False):
    """Dig a stair/tunnel path to within `stop` blocks of a target cell."""
    for _ in range(max_steps):
        x, y, z = cell(bot)
        if max(abs(tx - x), abs(tz - z)) <= stop and abs(ty - y) <= 1:
            return True
        dx, dz = tx - x, tz - z
        dy = (1 if ty > y else -1) if ty != y else 0
        if abs(dx) >= abs(dz) and dx != 0:
            sx, sz = (1 if dx > 0 else -1), 0
        elif dz != 0:
            sx, sz = 0, (1 if dz > 0 else -1)
        else:   # straight up or down: stair around
            sx, sz = 1, 0
        step_cell(bot, sx, dy, sz, allow_water=allow_water)
    return False


def spawn_on_ground(bot, x, z, spread=20, tries=30, seed=0):
    """Setup step (not an agent action): put the player on solid ground near (x, z), not on leaves or water."""
    import random
    rng = random.Random(seed)
    for _ in range(tries):
        gx, gz = x + rng.randint(-spread, spread), z + rng.randint(-spread, spread)
        bot.cmd(f"spreadplayers {gx} {gz} 0 1 under 120 false {bot.player}")
        time.sleep(0.6)
        p = cell(bot)
        if bot.is_block(p[0], p[1] - 1, p[2], "#minecraft:leaves") or bot.is_block(*p, "water") \
                or bot.is_block(p[0], p[1] - 1, p[2], "water") or bot.is_block(p[0], p[1] - 1, p[2], "#minecraft:logs"):
            continue
        return p
    raise Stuck("no ground spot found")


def chop_tree(bot, radius=24, max_logs=6):
    """Walk to the nearest trunk and cut the logs within reach, bottom up. Returns logs gained."""
    start = bot.count("#minecraft:logs")
    p = cell(bot)
    logs = bot.find("#minecraft:logs", radius=radius, dy=(-4, 4), limit=24)
    # prefer trunks whose base stands on the ground near our height
    best = None
    for x, y, z in logs:
        while bot.is_block(x, y - 1, z, "#minecraft:logs"):
            y -= 1
        wet = any(bot.is_block(x + dx, y, z + dz, "water") for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        if abs(y - p[1]) <= 6 and bot.solid(x, y - 1, z) and not wet:   # a trunk standing in water is skipped
            best = (x, y, z)
            break
    if not best:
        return 0
    x, y, z = best
    bot.walk_to(x + .5, z + .5, stop=1.8, timeout=40)
    for yy in range(y, y + 9):
        if not bot.is_block(x, yy, z, "#minecraft:logs"):
            break
        if bot.angles_to(x + .5, yy + .5, z + .5)[2] > 4.6:
            break
        bot.mine(x, yy, z, collect=False)
    time.sleep(0.5)
    bot.walk_to(x + .5, z + .5, stop=0.4, timeout=6, dig=False)
    time.sleep(0.8)
    return bot.count("#minecraft:logs") - start


def place_near(bot, item):
    for spot in ground_spots(bot, 3)[:8]:
        if bot.first_solid_on_ray(spot[0], spot[1] - 1, spot[2]):
            continue                    # its floor is hidden behind a wall (caves): the click would hit the wall
        try:
            where = bot.place(item, *spot)
        except Stuck:
            continue
        if where:
            return where
    # walled in (1x1 shaft or tunnel): dig a two-high cell beside us and place the block on its floor
    x, y, z = cell(bot)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if dangerous_near(bot, x + dx, y, z + dz) or dangerous_near(bot, x + dx, y + 1, z + dz) or \
                any(bot.is_block(x + dx, yy, z + dz, d) for yy in (y, y + 1) for d in DANGER):
            continue
        was = getattr(bot, "bare_hand_ok", False)
        bot.bare_hand_ok = True             # the table is often placed to craft the missing pickaxe: dig by hand
        try:
            for yy in (y + 1, y):
                if bot.solid(x + dx, yy, z + dz):
                    bot.mine(x + dx, yy, z + dz, collect=False, timeout=25)
            if bot.solid(x + dx, y - 1, z + dz):
                where = bot.place(item, x + dx, y, z + dz)
                if where:
                    return where
        except (Stuck, NoTool) as e:          # this side does not work (gravel, out of reach): try the next
            bot.log(f"place_near: side {dx},{dz} failed: {e}")
        finally:
            bot.bare_hand_ok = was
    raise Stuck(f"{item} was not placed")


def pick_up_block(bot, where, tool=None):
    if tool:
        bot.hold_item(tool)
    bot.mine(*where, collect=True)


def smelt(bot, furnace_at, item, fuel, n, product):
    """Furnace by hand: shift-click the ore and the fuel from the inventory, wait, shift-click the output."""
    start = bot.count(product)
    L = bot.open_screen("furnace", furnace_at)
    try:
        inv = bot.inventory()
        for want in (item, fuel):
            for s, (name, _) in sorted(inv.items()):
                if name == want and s < 36:
                    bot.click(*bot.inv_slot_xy(L, s), shift=True)
                    break
        t0 = time.time()
        while time.time() - t0 < 10.5 * n + 15:
            time.sleep(3.0)
            bot.click(*L["result"], shift=True)
            if bot.count(product) - start >= n:
                break
    finally:
        bot.close_screen()
    return bot.count(product) - start


KEEP = {"cobblestone": 2, "cobbled_deepslate": 1, "dirt": 1, "netherrack": 6}   # netherrack: bridge blocks      # stacks of building stone worth keeping
JUNK = {"tuff", "andesite", "diorite", "granite", "dripstone_block", "pointed_dripstone",
        "calcite", "smooth_basalt", "amethyst_block", "clay_ball", "rotten_flesh", "spider_eye", "bone",
        "oak_sapling", "birch_sapling", "spruce_sapling", "brown_mushroom", "red_mushroom", "leaf_litter",
        "wheat_seeds", "moss_block", "sugar", "raw_copper", "wooden_sword", "wooden_pickaxe",
        "leather", "egg", "glow_lichen", "kelp", "sand", "basalt", "blackstone", "raw_copper_block", "oak_fence", "gravel",
        "yellow_carpet", "white_carpet", "oak_stairs",   # wool, shears, feathers kept: beds and arrows for the End (guide tips)
        # Nether pickups: a full inventory left no room for planks, so no crafting table and no pickaxe (run 98)
        "weeping_vines", "twisting_vines", "crimson_roots", "warped_roots", "nether_sprouts", "dandelion",
        "crimson_fungus", "shroomlight", "magma_block", "soul_sand", "nether_wart_block",
        "warped_wart_block", "crimson_nylium", "warped_nylium", "soul_soil",
        # run 133: 36 slots full of these, the meat from 4 kills stayed on the ground
        "glowstone_dust", "bone_block", "arrow", "quartz", "smooth_stone", "mossy_cobblestone", "sandstone",
        "stone_brick_slab", "stone_bricks"}


def drop_junk(bot, min_free=6):
    """Open the inventory and throw away (Ctrl+Q over the slot) blocks we do not need, as a player would."""
    inv = bot.inventory()
    free = 36 - sum(1 for s in inv if s < 36)
    if free >= min_free:
        return 0
    seen, drop = {}, []
    # run 218: with no stone or iron the wooden pickaxe is the only pickaxe; throwing it away left "no pickaxe"
    better_pick = any(v[0] in ("stone_pickaxe", "iron_pickaxe", "diamond_pickaxe", "netherite_pickaxe")
                      for v in inv.values())
    for s in sorted(inv, key=lambda k: -k):
        if s >= 36:
            continue
        name = inv[s][0]
        junk = name in JUNK or any(w in name for w in ("tuff", "copper", "_bricks", "polished_"))
        if name == "wooden_pickaxe" and not better_pick:
            junk = False
        if name in KEEP:
            seen[name] = seen.get(name, 0) + 1
            junk = seen[name] > KEEP[name]
        if junk:
            drop.append(s)
    if not drop:
        return 0
    # throw towards open space, then step away the other way, or the items are picked up again after 2 s
    x, y, z = cell(bot)
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    open_dirs = [d for d in dirs if not bot.solid(x + d[0], y + 1, z + d[1])]
    d = open_dirs[0] if open_dirs else dirs[0]
    bot.ensure_world()
    bot.look(math.degrees(math.atan2(-d[0], d[1])), -10.0, tol=4)
    L = bot.open_screen("inventory")
    try:
        for s in drop:
            bot.hover(*bot.inv_slot_xy(L, s))
            controls.key("lctrl", True)
            time.sleep(0.03)
            controls.tap("q", hold=0.04)
            controls.key("lctrl", False)
            time.sleep(0.08)
    finally:
        bot.close_screen()
    for _ in range(3):
        try:
            step_cell(bot, -d[0], 0, -d[1])
        except Stuck:
            break
    bot.log(f"dropped {len(drop)} junk stacks")
    return len(drop)


FACES = ((0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0))


def place_at(bot, item, x, y, z, prefer=None):
    """Place a block at (x, y, z) against a solid neighbour whose shared face the eye can see: the eye must be
    on the target's side of that face and nothing solid may sit on the line to it."""
    if bot.solid(x, y, z):
        return bot.is_block(x, y, z, item)
    if not bot.hold_item(item):
        raise Stuck(f"no {item}")
    p = bot.pos()
    eye = (p[0], p[1] + EYE, p[2])
    faces = sorted(FACES, key=lambda d: 0 if d == prefer else 1)
    for dx, dy, dz in faces:
        nx, ny, nz = x + dx, y + dy, z + dz
        if not bot.solid(nx, ny, nz):
            continue
        # face plane between target and neighbour; the eye must be on the target side
        plane = (x + .5 + dx * .5, y + .5 + dy * .5, z + .5 + dz * .5)
        side = (eye[0] - plane[0]) * dx + (eye[1] - plane[1]) * dy + (eye[2] - plane[2]) * dz
        if side >= -0.05:
            continue
        f = (x + .5 + dx * 0.52, y + .5 + dy * 0.52, z + .5 + dz * 0.52)
        if math.dist(eye, f) > 4.4:
            continue
        n = int(math.dist(eye, f) / 0.05)
        blocked = False
        for i in range(1, n - 2):
            t = i / n
            c = (math.floor(eye[0] + (f[0] - eye[0]) * t), math.floor(eye[1] + (f[1] - eye[1]) * t),
                 math.floor(eye[2] + (f[2] - eye[2]) * t))
            if c not in ((x, y, z), (nx, ny, nz)) and bot.solid(*c):
                blocked = True
                break
        if blocked:
            continue
        before = bot.count(item)
        existing = set(bot.find(item, radius=5, dy=(-3, 4), limit=40))
        bot.look_at(*f, tol=0.8)
        bot.use()
        if bot.is_block(x, y, z, item):
            return True
        if bot.count(item) < before:                     # landed somewhere else: take only that one back
            for b in bot.find(item, radius=5, dy=(-3, 4), limit=40):
                if b != (x, y, z) and b not in existing:
                    bot.mine(*b, collect=True)
                    break
    return False


def use_on(bot, item, x, y, z, aim_y=0.9):
    """Right click with `item` while looking at a point of block (x, y, z) (bucket on a fluid, flint and steel)."""
    if not bot.hold_item(item):
        raise Stuck(f"no {item}")
    bot.look_at(x + .5, y + aim_y, z + .5, tol=1.0)
    bot.use()


def pillar_up(bot, n, item="cobblestone"):
    """Jump and place a block under the feet n times (the usual way players climb straight up)."""
    if not bot.hold_item(item):
        raise Stuck(f"no {item}")
    bot.ensure_world()
    for _ in range(n):
        y0 = bot.pos()[1]
        bot.look(bot.rot()[0], 89.0, tol=2)
        controls.key("space", True)
        time.sleep(0.25)                                 # near the top of the jump
        controls.key("space", False)
        bot.use()
        time.sleep(0.5)
        if bot.pos()[1] < y0 + 0.9:
            return False
    return True
