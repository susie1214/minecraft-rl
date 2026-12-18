"""Log task in a normal generated world: start somewhere in a forest, find a tree, break one log, from pixels.

Same observation and actions as pixel_env (last 4 screenshots, keyboard/mouse). Differences:
- the world is a normal Minecraft world (terrain, many trees of mixed shape, grass, flowers, animals, water)
- reset teleports the player to a random surface spot inside a forest area, facing a random direction;
  nothing is built for the agent, so it has to search (this is where time spent looking around shows up)
- success = any log (#minecraft:logs) enters the inventory
Privileged information, used only by the env: inventory log count and positions (RCON), for reward and reset.
"""
import time

import numpy as np

from . import controls
from .pixel_env import PixelLogEnv

FOREST = (16, -303)            # found with /locate biome minecraft:forest in the world generated for this project


class WorldLogEnv(PixelLogEnv):
    def __init__(self, center=FOREST, radius=48, max_steps=300, **kw):
        kw.setdefault("action_set", "full")
        super().__init__(max_steps=max_steps, **kw)
        self.center, self.radius = center, radius
        # animals stay on (normal world); daylight and weather stay fixed so the screen does not go dark
        for c in ["gamerule spawn_mobs true", "gamerule doMobSpawning true",
                  f"forceload add {center[0] - radius - 16} {center[1] - radius - 16} {center[0] + radius + 16} {center[1] + radius + 16}"]:
            self.rcon.cmd(c)

    def _surface_spot(self):
        """Random surface point in the forest that is not on leaves or in water."""
        c = self.rcon.cmd
        for _ in range(20):
            x = self.center[0] + int(self.rng.integers(-self.radius, self.radius + 1))
            z = self.center[1] + int(self.rng.integers(-self.radius, self.radius + 1))
            c(f"spreadplayers {x} {z} 0 1 under 120 false {self.player}")
            time.sleep(0.2)
            bad = c(f"execute at {self.player} if block ~ ~-1 ~ #minecraft:leaves")
            wet = c(f"execute at {self.player} if block ~ ~ ~ minecraft:water")
            if "passed" not in bad and "passed" not in wet:
                return self.position()
        return self.position()

    def reset(self):
        controls.release_all()
        self.attack_held = False
        c = self.rcon.cmd
        c(f"clear {self.player}")
        if self.tool:
            c(f"item replace entity {self.player} weapon.mainhand with minecraft:{self.tool}")
        x, y, z = self._surface_spot()
        c(f"kill @e[type=item,distance=..80,x={x:.0f},y={y:.0f},z={z:.0f}]")
        yaw = float(self.rng.uniform(-180, 180))
        c(f"tp {self.player} {x:.2f} {y:.2f} {z:.2f} {yaw:.1f} 0")
        time.sleep(0.5)
        self._check_control()
        c(f"tp {self.player} {x:.2f} {y:.2f} {z:.2f} {yaw:.1f} 0")
        time.sleep(0.5)
        self.trunk = None
        self.steps, self.logs = 0, self.log_count()
        self.phi, self.on_log_steps = 0.0, 0
        self.frames.clear()
        for _ in range(self.frames.maxlen):
            self._frame()
        return self.obs()

    def aim(self):                 # no single target trunk in a real forest
        self.reach = False
        return False, 180.0
