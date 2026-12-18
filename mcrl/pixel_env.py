"""Stage 2 on the real client: break the log in front of you, from pixels.

What the policy sees     : the last 4 screenshots of the game window, 84x84 RGB. Nothing else.
What only the env uses   : log count in the inventory and the player position (RCON), for reward and resets.
                           Optional aim shaping (shaping > 0) also reads position and view angles to score
                           "looking at the trunk"; this is privileged information used only inside the reward,
                           the policy never sees it (same idea as MineDojo's privileged dense rewards).
What scripts do instead  : resets (clear inventory, rebuild the tree, teleport) over RCON.
Actions (keyboard/mouse) : 0 noop, 1 forward (W), 2 back (S), 3 turn left, 4 turn right,
                           5 look up, 6 look down, 7 jump (Space), 8 attack (left button held)
"""
import math
import re
import time
from collections import deque

import numpy as np

from . import controls
from .rcon import Rcon
from .screen import Screen

ACTIONS = ["noop", "forward", "back", "turn_left", "turn_right", "look_up", "look_down", "jump", "attack"]
N_ACTIONS = len(ACTIONS)
# "basic" drops look up/down and jump: the trunk is at eye height, and in the full set random exploration
# spent much of each episode looking at the sky (seen in the training videos)
ACTION_SETS = {"full": ACTIONS, "basic": ["noop", "forward", "back", "turn_left", "turn_right", "attack"]}
ARENA = (3000, -60, 3000)            # far from the state-track arenas


class PixelLogEnv:
    def __init__(self, player=None, step_seconds=0.2, max_steps=150, frame_size=84, stack=4,
                 turn_px=100, dist=(2, 4), yaw_jitter=30.0, tool="iron_axe", action_set="full", seed=0,
                 shaping=0.0, gamma=0.99, phi="v2"):
        self.rcon = Rcon()
        self.player = player or self._find_player()
        self.screen = Screen(frame_size)
        self.step_seconds, self.max_steps = step_seconds, max_steps
        self.turn_px = turn_px          # mouse pixels per turn step; stage 1 measured 0.15 deg per px on 26.4 at 100% sensitivity, so 100 px = 15 deg
        self.dist, self.yaw_jitter = dist, yaw_jitter
        self.actions = ACTION_SETS[action_set]
        self.tool = tool                # scripted setup, not an observation: item put in the selected hotbar slot at reset (None = bare hand)
        self.rng = np.random.default_rng(seed)
        self.frames = deque(maxlen=stack)
        self.attack_held = False
        self.shaping, self.gamma, self.phi_version = shaping, gamma, phi   # potential-based shaping (Ng et al. 1999): r + c*(gamma*phi' - phi)
        for c in ["gamerule doTileDrops true", "gamerule block_drops true", "gamerule doMobSpawning false",
                  "gamerule spawn_mobs false", "gamerule doDaylightCycle false", "gamerule advance_time false",
                  "time set day", "weather clear", f"gamemode survival {self.player}",
                  f"forceload add {ARENA[0] - 16} {ARENA[2] - 16} {ARENA[0] + 16} {ARENA[2] + 16}"]:
            self.rcon.cmd(c)

    def _find_player(self):
        names = [n.strip() for n in self.rcon.cmd("list").split(":", 1)[-1].split(",")]
        names = [n for n in names if n and not re.fullmatch(r"rl\d+", n)]
        if not names:
            raise RuntimeError("no player online")
        return names[0]

    def log_count(self):
        m = re.search(r"(\d+)", self.rcon.cmd(f"clear {self.player} #minecraft:logs 0"))
        return int(m.group(1)) if m else 0

    def rotation(self):
        txt = self.rcon.cmd(f"data get entity {self.player} Rotation")
        v = [float(x) for x in re.findall(r"(-?[\d.]+)f", txt)]
        return v if len(v) == 2 else None

    def position(self):
        txt = self.rcon.cmd(f"data get entity {self.player} Pos")
        v = [float(x) for x in re.findall(r"(-?[\d.]+)d", txt)]
        return v if len(v) == 3 else None

    def aim(self):
        """(looking at the trunk within reach, horizontal angle to the trunk in degrees). Privileged: reward
        and diagnostics only. Ray march from the eyes along the view direction, 0.1 block steps up to 4.5."""
        pos, rot = self.position(), self.rotation()
        if not pos or not rot:
            self.reach = False
            return False, 180.0
        tx, ty, tz = self.trunk
        yaw, pitch = math.radians(rot[0]), math.radians(rot[1])
        dx, dy, dz = -math.sin(yaw) * math.cos(pitch), -math.sin(pitch), math.cos(yaw) * math.cos(pitch)
        ex, ey, ez = pos[0], pos[1] + 1.62, pos[2]
        on = False
        for i in range(1, 46):
            t = i * 0.1
            bx, by, bz = math.floor(ex + dx * t), math.floor(ey + dy * t), math.floor(ez + dz * t)
            if bx == tx and bz == tz and ty <= by <= ty + 3:
                on = True
                break
        want = math.degrees(math.atan2(-(tx + 0.5 - ex), tz + 0.5 - ez))    # yaw that faces the trunk
        err = abs((rot[0] - want + 180.0) % 360.0 - 180.0)
        self.reach = math.hypot(tx + 0.5 - ex, tz + 0.5 - ez) <= 4.3      # trunk centre within hand reach
        return on, err

    def _phi(self, on, err):
        if self.phi_version == "v1":
            # v1: facing angle anywhere. Failed: stepping back also shrinks the angle, so the policy learned to
            # walk away (71% "back", 0 logs in 75 episodes)
            return 0.5 * (1.0 - err / 180.0) + 0.5 * float(on)
        # v2: only counts while the trunk is within reach, so leaving reach loses the potential
        return float(self.reach) * (0.4 * (1.0 - err / 180.0) + 0.6 * float(on))

    def _wait_focus(self, idle_needed=60.0):
        """If the game is not in front, release every key and wait. Once nobody has touched the PC for
        `idle_needed` seconds, bring the game back to the front ourselves, so training resumes unattended
        but never takes the screen away from someone who is working."""
        if self.screen.has_focus():
            return
        controls.release_all()
        self.attack_held = False
        print("Minecraft lost focus: waiting until the PC is idle, then refocusing", flush=True)
        while not self.screen.has_focus():
            if self.screen.idle_seconds() >= idle_needed:
                self.screen.focus()
            time.sleep(1.0)
        time.sleep(1.0)

    def _check_control(self):
        """A menu (pause on lost focus, settings, chat) swallows input. Confirm a mouse turn reaches the game;
        if it does not while the game is in front, a menu is open, so press Esc once and test again."""
        while True:
            self._wait_focus()
            # several tries first: right after a menu closes the first mouse move is often not applied,
            # and pressing Esc then would open the pause menu again
            for _ in range(4):
                before = self.rotation()
                controls.mouse_move(self.turn_px, 0)
                time.sleep(0.4)
                after = self.rotation()
                if before and after and abs(after[0] - before[0]) > 1.0:
                    return
            if self.screen.has_focus():
                print("mouse input did not reach the game: closing the menu with Esc", flush=True)
                controls.tap("esc", hold=0.12)        # a 50 ms tap is not always taken by the pause screen
            time.sleep(2.0)

    def obs(self):
        return np.concatenate(list(self.frames), axis=-1)      # 84 x 84 x 12

    def _frame(self):
        self.frames.append(self.screen.grab())

    def reset(self):
        controls.release_all()
        self.attack_held = False
        x, y, z = ARENA
        c = self.rcon.cmd
        c(f"clear {self.player}")
        if self.tool:
            c(f"item replace entity {self.player} weapon.mainhand with minecraft:{self.tool}")
            if self.tool not in c(f"data get entity {self.player} SelectedItem"):
                raise RuntimeError(f"{self.tool} is not in the player's hand")
        c(f"kill @e[type=item,x={x},y={y},z={z},distance=..20]")
        c(f"fill {x - 6} {y} {z - 6} {x + 6} {y + 4} {z + 6} air")
        d = int(self.rng.integers(self.dist[0], self.dist[1] + 1))
        c(f"fill {x} {y} {z - d} {x} {y + 3} {z - d} oak_log")          # 4-high trunk to the north
        self.trunk = (x, y, z - d)
        yaw = 180.0 + float(self.rng.uniform(-self.yaw_jitter, self.yaw_jitter))   # 180 = facing north
        c(f"tp {self.player} {x + 0.5} {y} {z + 0.5} {yaw:.1f} 0")
        time.sleep(0.3)
        self._check_control()                                     # turns the view, so teleport again after it
        c(f"tp {self.player} {x + 0.5} {y} {z + 0.5} {yaw:.1f} 0")
        time.sleep(0.3)
        self.steps, self.logs = 0, self.log_count()
        on, err = self.aim()
        self.phi, self.on_log_steps = self._phi(on, err), 0
        self.frames.clear()
        for _ in range(self.frames.maxlen):
            self._frame()
        return self.obs()

    def _apply(self, a):
        name = self.actions[a]
        hold = {"forward": "w", "back": "s", "jump": "space"}.get(name)
        if hold:
            controls.key(hold, True)
        if name == "turn_left":
            controls.mouse_move(-self.turn_px, 0)
        elif name == "turn_right":
            controls.mouse_move(self.turn_px, 0)
        elif name == "look_up":
            controls.mouse_move(0, -self.turn_px // 2)
        elif name == "look_down":
            controls.mouse_move(0, self.turn_px // 2)
        # attack stays pressed across consecutive attack steps, otherwise mining restarts
        if name == "attack" and not self.attack_held:
            controls.left(True)
            self.attack_held = True
        elif name != "attack" and self.attack_held:
            controls.left(False)
            self.attack_held = False
        return hold

    def step(self, a):
        if not self.screen.has_focus():            # resumed after a pause: a pause menu may be open
            self._check_control()
        t0 = time.time()
        hold = self._apply(int(a))
        time.sleep(max(0.0, self.step_seconds - (time.time() - t0)))
        if hold:
            controls.key(hold, False)
        self._frame()
        self.steps += 1
        n = self.log_count()
        success = n > self.logs
        reward = (1.0 if success else 0.0) - 0.001
        on, err = self.aim()
        self.on_log_steps += int(on)
        phi = 0.0 if success else self._phi(on, err)
        if self.shaping:
            reward += self.shaping * (self.gamma * phi - self.phi)
        self.phi = phi
        done = success or self.steps >= self.max_steps
        info = {"success": success, "length": self.steps,
                "on_log_frac": round(self.on_log_steps / self.steps, 3)} if done else {}
        if done:
            controls.release_all()
            self.attack_held = False
        return self.obs(), reward, done, info

    def close(self):
        controls.release_all()
        self.rcon.close()
