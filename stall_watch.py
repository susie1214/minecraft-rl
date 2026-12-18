"""Stall alarm: every 60 s read (PRIVILEGED, judging only) pearls, rods, eyes, dimension, position and health.
When none of pearls/rods/eyes changed and the player moved under 10 blocks for 5 minutes, print STALL, save a
screenshot and the last log lines, so a silent loop is caught in 5 minutes instead of 30.

usage: python stall_watch.py AGENT_LOG [server_folder]
"""
import math
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcrl import rcon as R
from mcrl.screen import Screen
from PIL import Image

P = "yfggfrhgfh"


def read(c):
    inv = c.cmd(f"data get entity {P} Inventory")
    cnt = lambda item: sum(int(n) for n in re.findall(r'count: (\d+), Slot: \d+b, id: "minecraft:' + item + '"', inv))
    pos = [float(x) for x in re.findall(r"(-?[\d.]+)d", c.cmd(f"data get entity {P} Pos"))]
    dim = c.cmd(f"data get entity {P} Dimension").split(":")[-1].strip().strip('"')
    hp = re.search(r"(-?[\d.]+)f", c.cmd(f"data get entity {P} Health"))
    return {"pearls": cnt("ender_pearl"), "rods": cnt("blaze_rod"), "eyes": cnt("ender_eye"), "dim": dim,
            "pos": pos, "hp": float(hp.group(1)) if hp else None}


def main():
    log = sys.argv[1]
    folder = sys.argv[2] if len(sys.argv) > 2 else "server_world"
    c = R.Rcon(password=R.find_password((folder,)))
    hist = []
    while True:
        try:
            s = read(c)
        except Exception as e:
            print(f"{time.strftime('%H:%M')} watch error {e}", flush=True)
            time.sleep(60)
            try:
                c = R.Rcon(password=R.find_password((folder,)))
            except Exception:
                pass
            continue
        hist.append((time.time(), s))
        print(f"{time.strftime('%H:%M')} pearls {s['pearls']} rods {s['rods']} eyes {s['eyes']} {s['dim']} "
              f"pos {[round(v) for v in s['pos']]} hp {s['hp']}", flush=True)
        old = [h for t, h in hist if time.time() - t >= 290]
        if old:
            o = old[-1]
            same = all(o[k] == s[k] for k in ("pearls", "rods", "eyes", "dim"))
            moved = math.dist(o["pos"], s["pos"]) if len(o["pos"]) == 3 and len(s["pos"]) == 3 else 99
            if same and moved < 10:
                shot = f"results/milestones/stall_{time.strftime('%H%M')}.png"
                try:
                    Image.fromarray(Screen().grab_full()).save(shot)
                except Exception:
                    shot = "none"
                tail = open(log, encoding="utf8", errors="replace").read().splitlines()[-6:] if os.path.exists(log) else []
                print(f"STALL 5 min: moved {moved:.1f}, screenshot {shot}; last log: " + " | ".join(t[:90] for t in tail),
                      flush=True)
                hist = hist[-1:]
        time.sleep(60)


if __name__ == "__main__":
    main()
