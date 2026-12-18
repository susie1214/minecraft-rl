"""Combat in a normal generated world: kill one mob, from pixels, with keyboard and mouse.

What the policy sees     : the last 4 screenshots of the game window, 84x84 RGB. Nothing else.
What only the env uses   : mob health and player health (RCON `data get entity`), for reward and episode end.
What scripts do instead  : resets over RCON: heal the player, hand out the gear tier (preparation, not learned),
                           teleport to the arena and summon the target mob a few blocks in front.
Actions (keyboard/mouse) : same names as pixel_env; "attack" is one click per step (entities are hit per click,
                           and the 0.2 s step lets the policy learn the attack cooldown timing).
"""
import math
import re
import time

import numpy as np

from . import controls
from .pixel_env import PixelLogEnv

ARENA = (-208, -367)          # plains found with /locate biome minecraft:plains in this project's world
GEAR = {   # tier -> (main hand, armour pieces); given by RCON at reset
    "none": (None, None),
    "wood": ("wooden_sword", None),
    "stone": ("stone_sword", "leather"),
    "iron": ("iron_sword", "iron"),
    "diamond": ("diamond_sword", "diamond"),
}
TAG = "rl_target"


class CombatEnv(PixelLogEnv):
    def __init__(self, mob="zombie", gear="iron", dist=(3, 6), max_steps=200, arena=ARENA, **kw):
        kw.setdefault("action_set", "full")
        super().__init__(max_steps=max_steps, dist=dist, tool=None, **kw)
        self.mob, self.gear, self.arena = mob, gear, arena
        for c in ["difficulty normal", "gamerule doMobSpawning false", "gamerule spawn_mobs false",
                  "gamerule keepInventory true", "gamerule doImmediateRespawn true",
                  f"forceload add {arena[0] - 32} {arena[1] - 32} {arena[0] + 32} {arena[1] + 32}"]:
            self.rcon.cmd(c)

    # ---- privileged readings (reward only) ----
    def _health(self, target):
        m = re.search(r"(-?[\d.]+)f", self.rcon.cmd(f"data get entity {target} Health"))
        return float(m.group(1)) if m else None

    def mob_health(self):
        return self._health(f"@e[tag={TAG},limit=1]")

    def player_health(self):
        return self._health(self.player)

    def aim(self):
        self.reach = False
        return False, 180.0

    def mob_position(self):
        txt = self.rcon.cmd(f"data get entity @e[tag={TAG},limit=1] Pos")
        v = [float(x) for x in re.findall(r"(-?[\d.]+)d", txt)]
        return v if len(v) == 3 else None

    def teacher_action(self):
        """Scripted demonstrator (privileged: reads player and mob positions over RCON). It picks from the same
        discrete actions as the policy: turn toward the mob, tilt the view to its body, walk into reach, and
        click only when the sword has recharged (attack cooldown about 0.6 s = 3 steps)."""
        A = self.actions.index
        pos, rot, mob = self.position(), self.rotation(), self.mob_position()
        if not (pos and rot and mob):
            return A("noop")
        ex, ey, ez = pos[0], pos[1] + 1.62, pos[2]
        dx, dz = mob[0] - ex, mob[2] - ez
        dist = math.hypot(dx, dz)
        want_yaw = math.degrees(math.atan2(-dx, dz))
        yaw_err = (want_yaw - rot[0] + 180) % 360 - 180
        want_pitch = -math.degrees(math.atan2(mob[1] + 0.7 - ey, max(dist, 0.1)))
        pitch_err = want_pitch - rot[1]
        turn_step = 0.15 * self.turn_px / 2                   # degrees per look up/down action (half a turn step)
        if abs(yaw_err) > max(10.0, math.degrees(math.atan2(0.45, max(dist, 0.5)))):
            return A("turn_right") if yaw_err > 0 else A("turn_left")
        if "look_down" in self.actions and abs(pitch_err) > turn_step / 2 + 3:
            return A("look_down") if pitch_err > 0 else A("look_up")
        if dist > 2.6:
            return A("forward")
        if self.steps - self.last_attack >= 3:
            return A("attack")
        return A("noop")

    # ---- episode ----
    def _equip(self):
        c = self.rcon.cmd
        c(f"clear {self.player}")
        weapon, armour = GEAR[self.gear]
        if weapon:
            c(f"item replace entity {self.player} weapon.mainhand with minecraft:{weapon}")
        if armour:
            for slot, piece in [("head", "helmet"), ("chest", "chestplate"), ("legs", "leggings"), ("feet", "boots")]:
                c(f"item replace entity {self.player} armor.{slot} with minecraft:{armour}_{piece}")

    def reset(self):
        controls.release_all()
        self.attack_held = False
        c = self.rcon.cmd
        c(f"kill @e[tag={TAG}]")
        c(f"spreadplayers {self.arena[0]} {self.arena[1]} 0 8 under 120 false {self.player}")
        time.sleep(0.3)
        x, y, z = self.position()
        c(f"kill @e[type=item,distance=..40,x={x:.0f},y={y:.0f},z={z:.0f}]")
        c(f"effect clear {self.player}")
        c(f"effect give {self.player} instant_health 1 10 true")
        c(f"effect give {self.player} saturation 1 10 true")
        self._equip()
        yaw = float(self.rng.uniform(-180, 180))
        c(f"tp {self.player} {x:.2f} {y:.2f} {z:.2f} {yaw:.1f} 0")
        time.sleep(0.3)
        self._check_control()
        c(f"tp {self.player} {x:.2f} {y:.2f} {z:.2f} {yaw:.1f} 0")
        # target in front of the player, within +-40 degrees of the view direction
        d = float(self.rng.uniform(*self.dist))
        a = math.radians(yaw + float(self.rng.uniform(-40, 40)))
        mx, mz = x - math.sin(a) * d, z + math.cos(a) * d
        c(f"summon minecraft:{self.mob} {mx:.2f} {y + 0.5:.2f} {mz:.2f} {{Tags:[\"{TAG}\"],PersistenceRequired:1b}}")
        c(f"effect give @e[tag={TAG}] fire_resistance infinite 0 true")       # undead mobs would burn in daylight
        time.sleep(0.3)
        self.mob_hp0 = self.mob_hp = self.mob_health() or 0.0
        self.hp = self.player_health() or 20.0
        self.steps, self.dealt, self.taken, self.last_attack = 0, 0.0, 0.0, -10
        self.phi, self.on_log_steps = 0.0, 0
        self.frames.clear()
        for _ in range(self.frames.maxlen):
            self._frame()
        return self.obs()

    def _apply(self, a):
        name = self.actions[a]
        if name == "attack":
            self.last_attack = self.steps
            controls.left(True)
            time.sleep(0.03)
            controls.left(False)
            return None
        return super()._apply(a)

    def step(self, a):
        if not self.screen.has_focus():
            self._check_control()
        t0 = time.time()
        hold = self._apply(int(a))
        time.sleep(max(0.0, self.step_seconds - (time.time() - t0)))
        if hold:
            controls.key(hold, False)
        self._frame()
        self.steps += 1
        mob = self.mob_health()
        hp = self.player_health()
        lost = False
        if mob is None:                          # gone: a kill only if it was hit recently, otherwise it wandered off or despawned
            if "passed" in self.rcon.cmd(f"execute if entity @e[tag={TAG}]"):
                mob = self.mob_hp                # reading failed, the mob is still there
            elif self.steps - self.last_attack > 6:
                lost, mob = True, self.mob_hp
        killed = not lost and (mob is None or mob <= 0)
        dealt = max(0.0, self.mob_hp - (0.0 if killed else mob))
        taken = max(0.0, self.hp - hp) if hp is not None else 0.0
        died = hp is not None and hp <= 0
        self.dealt += dealt
        self.taken += taken
        reward = dealt / max(1.0, self.mob_hp0) - 0.5 * taken / 20.0 + (1.0 if killed else 0.0) - (1.0 if died else 0.0) - 0.001
        self.mob_hp, self.hp = (0.0 if killed else mob), (hp if hp is not None else self.hp)
        done = killed or died or lost or self.steps >= self.max_steps
        info = {"success": killed, "length": self.steps, "dealt": round(self.dealt, 1),
                "taken": round(self.taken, 1), "died": died, "lost": lost} if done else {}
        if done:
            controls.release_all()
        return self.obs(), reward, done, info
