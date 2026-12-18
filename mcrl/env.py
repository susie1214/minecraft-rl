"""Vectorised Minecraft environment: N bots, each in its own arena on a superflat world.

Task (an MDP):
  state   egocentric vector to the target, heading, a 5x5 two-layer obstacle map,
          flags for "looking at target", "on ground", "digging"
  actions 0 idle, 1 forward, 2 jump forward, 3 turn left, 4 turn right,
          5 back, 6 dig the block under the crosshair, 7 sprint
  reward  +10 when the target (a 2-high hay column) loses a block,
          + (previous distance - distance), -0.01 per step
  episode ends on success or after max_steps
"""
import json
import math
import os
import subprocess
import time

import numpy as np

from .rcon import Rcon

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GROUND_Y = -60            # first air block above the default superflat layers
ARENA_SPACING = 64
ARENA_RADIUS = 12
N_ACTIONS = 8


def obs_vector(o):
    fwd, right, dy = o["rel"]
    d = max(o["dist"], 1e-6)
    grid = np.asarray(o["grid"], dtype=np.float32)
    return np.concatenate([
        np.array([fwd / 16.0, right / 16.0, dy / 4.0, fwd / d, right / d, min(d, 32.0) / 16.0,
                  o["looking_at_target"], o["on_ground"], o["digging"]], dtype=np.float32),
        (grid == 1).astype(np.float32),
        (grid == 2).astype(np.float32),
    ])


OBS_DIM = 9 + 2 * 50


class MinecraftVecEnv:
    def __init__(self, n_bots=4, host="127.0.0.1", port=25565, rcon_port=25575, rcon_password=None,
                 version="26.1", ticks_per_step=4, max_steps=200, n_obstacles=(4, 10),
                 target_dist=(5, 11), seed=0, bot_prefix="rl"):
        self.n = n_bots
        self.ticks = ticks_per_step
        self.max_steps = max_steps
        self.n_obstacles = n_obstacles
        self.target_dist = target_dist
        self.rng = np.random.default_rng(seed)
        self.rcon = Rcon("127.0.0.1", rcon_port, rcon_password)
        self.names = [f"{bot_prefix}{i}" for i in range(n_bots)]
        self._setup_world()

        node = os.path.join(os.path.dirname(ROOT), "tools", "node", "node.exe")
        if not os.path.exists(node):
            node = "node"
        self.proc = subprocess.Popen([node, os.path.join(ROOT, "bridge", "bridge.js")],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=open(os.path.join(ROOT, "bridge.log"), "a"),
                                     text=True, encoding="utf8", bufsize=1)
        r = self._call(cmd="init", host=host, port=port, n_bots=n_bots, version=version,
                       prefix=bot_prefix, target_name="hay_block")
        assert r["ok"], r
        self.steps = np.zeros(n_bots, dtype=np.int64)
        self.prev_dist = np.zeros(n_bots)
        self.targets = [[] for _ in range(n_bots)]

    # ---------- plumbing ----------
    def _call(self, **msg):
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("bridge exited, see bridge.log")
        r = json.loads(line)
        if not r.get("ok"):
            raise RuntimeError(r.get("error"))
        return r

    def _setup_world(self):
        for c in ["time set day", "weather clear", "difficulty peaceful",
                  "gamerule doDaylightCycle false", "gamerule advance_time false",
                  "gamerule doWeatherCycle false", "gamerule advance_weather false",
                  "gamerule doMobSpawning false", "gamerule spawn_mobs false",
                  "gamerule doTileDrops false", "gamerule block_drops false",
                  "gamerule doImmediateRespawn true", "gamerule announceAdvancements false"]:
            self.rcon.cmd(c)          # old and new gamerule names; the unknown one is ignored
        for i in range(self.n):
            cx = self._center(i)[0]
            self.rcon.cmd(f"forceload add {cx - 16} -16 {cx + 16} 16")

    def _center(self, i):
        return i * ARENA_SPACING, 0

    def _build_arena(self, i):
        cx, cz = self._center(i)
        r = ARENA_RADIUS
        c = self.rcon.cmd
        c(f"fill {cx - r} {GROUND_Y} {cz - r} {cx + r} {GROUND_Y + 3} {cz + r} air")
        c(f"fill {cx - r - 1} {GROUND_Y} {cz - r - 1} {cx + r + 1} {GROUND_Y + 2} {cz - r - 1} barrier")
        c(f"fill {cx - r - 1} {GROUND_Y} {cz + r + 1} {cx + r + 1} {GROUND_Y + 2} {cz + r + 1} barrier")
        c(f"fill {cx - r - 1} {GROUND_Y} {cz - r - 1} {cx - r - 1} {GROUND_Y + 2} {cz + r + 1} barrier")
        c(f"fill {cx + r + 1} {GROUND_Y} {cz - r - 1} {cx + r + 1} {GROUND_Y + 2} {cz + r + 1} barrier")

        dist = self.rng.uniform(*self.target_dist)
        ang = self.rng.uniform(0, 2 * math.pi)
        tx, tz = cx + int(round(dist * math.cos(ang))), cz + int(round(dist * math.sin(ang)))
        target = [[tx, GROUND_Y, tz], [tx, GROUND_Y + 1, tz]]
        c(f"fill {tx} {GROUND_Y} {tz} {tx} {GROUND_Y + 1} {tz} hay_block")

        n_obs = self.rng.integers(*self.n_obstacles, endpoint=True)
        for _ in range(n_obs):
            ox, oz = cx + self.rng.integers(-r + 1, r), cz + self.rng.integers(-r + 1, r)
            if abs(ox - cx) <= 1 and abs(oz - cz) <= 1 or (ox == tx and oz == tz):
                continue
            h = 1 if self.rng.random() < 0.5 else 2          # 1-high can be jumped, 2-high cannot
            c(f"fill {ox} {GROUND_Y} {oz} {ox} {GROUND_Y + h - 1} {oz} stone")

        yaw_deg = float(self.rng.uniform(-180, 180))
        c(f"tp {self.names[i]} {cx + 0.5} {GROUND_Y} {cz + 0.5} {yaw_deg} 0")
        # Minecraft yaw (degrees, 0 = +z) -> mineflayer yaw (radians, 0 = -z)
        return target, math.radians(180 - yaw_deg)

    def _reset_bots(self, ids):
        targets, yaws = {}, {}
        for i in ids:
            targets[i], yaws[i] = self._build_arena(i)
            self.targets[i] = targets[i]
            self.steps[i] = 0
        yaw_list = [yaws.get(i, 0.0) for i in range(self.n)]
        r = self._call(cmd="set_targets", targets={str(i): t for i, t in targets.items()},
                       yaw=yaw_list, settle_ticks=10)
        return r["obs"]

    # ---------- gym-style API ----------
    def reset(self):
        obs = self._reset_bots(range(self.n))
        self.prev_dist = np.array([o["dist"] for o in obs])
        return np.stack([obs_vector(o) for o in obs])

    def step(self, actions):
        r = self._call(cmd="step", actions=[int(a) for a in actions], ticks=self.ticks)
        obs = r["obs"]
        self.steps += 1
        rewards = np.zeros(self.n, dtype=np.float32)
        dones = np.zeros(self.n, dtype=bool)
        infos = [{} for _ in range(self.n)]
        for i, o in enumerate(obs):
            success = o["targets_left"] < 2
            if success:
                rewards[i] += 10.0
            else:
                rewards[i] += float(self.prev_dist[i] - o["dist"])
            rewards[i] -= 0.01
            self.prev_dist[i] = o["dist"]
            if success or self.steps[i] >= self.max_steps:
                dones[i] = True
                infos[i] = {"success": bool(success), "length": int(self.steps[i])}
        done_ids = [i for i in range(self.n) if dones[i]]
        if done_ids:
            new = self._reset_bots(done_ids)
            for i in done_ids:
                obs[i] = new[i]
                self.prev_dist[i] = new[i]["dist"]
        return np.stack([obs_vector(o) for o in obs]), rewards, dones, infos

    def close(self):
        try:
            self._call(cmd="close")
        except Exception:
            pass
        self.proc.wait(timeout=5)
        self.rcon.close()
