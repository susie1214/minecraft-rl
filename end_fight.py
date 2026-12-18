"""Start condition B: the boss fight from a copied save (dragon alive, 10 crystals, iron armor/sword, bow and
arrows given by command). Runs nether_round.dragon_fight and logs, once a second, the dragon's health and the
crystal count (PRIVILEGED reads, used only for judging and the log, never as policy input beyond what the fight
script already labels) to runs/progress/endB_<tag>_hp.csv.

usage: python end_fight.py TAG [budget_seconds]
"""
import csv
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nether_round as nr
from mcrl import rcon as R
from mcrl.skills import Bot


def watcher(path, stop):
    c = R.Rcon(password=R.find_password(("server_endtest", "server_world")))
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time", "dragon_hp", "crystals", "player_hp"])
        while not stop.is_set():
            try:
                hp = re.search(r"(-?[\d.]+)f", c.cmd("execute in minecraft:the_end run data get entity "
                                                       "@e[type=minecraft:ender_dragon,limit=1] Health"))
                n = re.search(r"Count: (\d+)", c.cmd("execute in minecraft:the_end if entity "
                                                      "@e[type=minecraft:end_crystal]"))
                me = re.search(r"(-?[\d.]+)f", c.cmd("data get entity yfggfrhgfh Health"))
                w.writerow([time.strftime("%H:%M:%S"), hp.group(1) if hp else "none",
                            n.group(1) if n else 0, me.group(1) if me else ""])
                f.flush()
            except Exception as e:
                w.writerow([time.strftime("%H:%M:%S"), "err", str(e)[:60], ""])
            time.sleep(1.0)


def main():
    tag = sys.argv[1]
    budget = float(sys.argv[2]) if len(sys.argv) > 2 else 2400
    stop = threading.Event()
    threading.Thread(target=watcher, args=(f"runs/progress/endB_{tag}_hp.csv", stop), daemon=True).start()
    bot = Bot()
    for i in range(4):                       # right after a rejoin the first mouse moves are sometimes ignored
        try:
            bot.ensure_world()
            break
        except Exception as e:
            print(f"ensure_world retry {i}: {e}", flush=True)
            time.sleep(5)
    t0 = time.time()
    try:
        ok = nr.dragon_fight2(bot, budget=budget)
        print(f"END_FIGHT result killed={ok} minutes={(time.time() - t0) / 60:.1f}", flush=True)
    except Exception as e:
        print(f"END_FIGHT result killed=False error={type(e).__name__}: {e} minutes={(time.time() - t0) / 60:.1f}",
              flush=True)
        raise
    finally:
        stop.set()
        time.sleep(1.5)


if __name__ == "__main__":
    main()
