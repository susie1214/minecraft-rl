"""Stage 1: can we see the real game and control it?

Run with the client connected to the local server (Multiplayer > Direct Connection > localhost)
and the game window in front. The script measures, and writes runs/stage1/report.json:
  1. capture speed of the client window
  2. whether relative mouse moves turn the camera (read back over RCON)
  3. whether holding left click breaks a log that ends up in the inventory
  4. how long a reset over RCON takes
Do not touch mouse or keyboard while it runs (about 30 s).
"""
import json
import os
import re
import time

import numpy as np
from PIL import Image

from mcrl import controls
from mcrl.rcon import Rcon
from mcrl.screen import Screen

OUT = "runs/stage1"


def player_name(rcon):
    names = rcon.cmd("list").split(":", 1)[-1]
    humans = [n.strip() for n in names.split(",") if n.strip() and not re.fullmatch(r"rl\d+", n.strip())]
    if not humans:
        raise SystemExit("no human player online: join localhost with the 26.4 client first")
    return humans[0]


def rotation(rcon, name):
    txt = rcon.cmd(f"data get entity {name} Rotation")
    return [float(v) for v in re.findall(r"(-?[\d.]+)f", txt)]


def log_count(rcon, name):
    txt = rcon.cmd(f"clear {name} minecraft:oak_log 0")       # count only, removes nothing
    m = re.search(r"(\d+)", txt)
    return int(m.group(1)) if m else 0


def main():
    os.makedirs(OUT, exist_ok=True)
    rcon = Rcon()
    name = player_name(rcon)
    report = {"player": name}
    for c in ["gamerule doTileDrops true", "gamerule block_drops true", f"gamemode survival {name}",
              f"clear {name}", "time set day"]:
        rcon.cmd(c)

    screen = Screen(84)
    print("click into the Minecraft window now and leave mouse and keyboard alone", flush=True)
    screen.wait_for_focus()
    if screen.grab_full().std() < 2:
        raise SystemExit("captured frame is a flat colour: is something covering the game window?")

    # 1. capture speed
    t = time.time()
    frames = [screen.grab() for _ in range(60)]
    report["capture_fps_84px"] = round(60 / (time.time() - t), 1)
    Image.fromarray(screen.grab_full()).save(f"{OUT}/full_frame.png")
    Image.fromarray(np.concatenate(frames[:4], 1)).resize((84 * 4 * 3, 84 * 3), Image.NEAREST).save(f"{OUT}/policy_input.png")

    # arena: stand at (1000, -60, 1000) facing north, log column 2 blocks ahead
    t = time.time()
    rcon.cmd("fill 996 -60 996 1004 -56 1004 air")
    rcon.cmd("fill 1000 -60 998 1000 -57 998 oak_log")
    rcon.cmd(f"tp {name} 1000.5 -60 1000.5 180 0")
    report["reset_seconds"] = round(time.time() - t, 3)
    time.sleep(1.0)

    # 2. camera. A menu (pause, settings) swallows mouse input, so retry until a turn registers or 90 s pass.
    print("close any menu (Esc) so the game view is showing; the test retries for 90 s", flush=True)
    tries, turned, before, after, back = 0, False, None, None, None
    deadline = time.time() + 90
    while time.time() < deadline and not turned:
        tries += 1
        rcon.cmd(f"tp {name} 1000.5 -60 1000.5 180 0")
        time.sleep(0.5)
        before = rotation(rcon, name)
        screen.require_focus()
        controls.mouse_move(300, 0)
        time.sleep(0.5)
        after = rotation(rcon, name)
        controls.mouse_move(-300, 0)
        time.sleep(0.5)
        back = rotation(rcon, name)
        turned = bool(before and after and abs(after[0] - before[0]) > 1.0)
        if not turned:
            time.sleep(2.0)
    report["camera"] = {"tries": tries, "before": before, "after_dx300": after, "after_return": back,
                        "degrees_per_300px": round(after[0] - before[0], 2) if turned else None, "turns": turned}

    # 3. hold attack on the log in front (bare hand needs about 3 s for oak log)
    rcon.cmd(f"tp {name} 1000.5 -60 1000.5 180 0")
    time.sleep(0.5)
    n0 = log_count(rcon, name)
    screen.require_focus()
    controls.left(True)
    time.sleep(4.0)
    controls.left(False)
    time.sleep(1.0)                      # let the dropped item get picked up
    n1 = log_count(rcon, name)
    report["attack"] = {"logs_before": n0, "logs_after": n1, "collected": n1 > n0,
                        "rotation_after": rotation(rcon, name)}
    Image.fromarray(screen.grab_full()).save(f"{OUT}/after_attack.png")

    controls.release_all()
    report["passed"] = report["camera"]["turns"] and report["attack"]["collected"] and report["capture_fps_84px"] >= 20
    json.dump(report, open(f"{OUT}/report.json", "w"), indent=1)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
