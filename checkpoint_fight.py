"""Strength checkpoint: summon one mob next to the player (setup) and fight it with the gear the agent made.

The fight uses real mouse input: turn towards the mob, walk in, click when the attack cooldown is recharged
(0.625 s for a sword). Mob position and health are privileged RCON reads used for aiming and the record.
Usage: python checkpoint_fight.py zombie skeleton spider
"""
import json
import math
import re
import sys
import time

from mcrl import controls
from mcrl.skills import Bot, ground_spots
import agent_progress as ap

TAG = "rl_check"


def mob_state(bot):
    txt = bot.cmd(f"data get entity @e[tag={TAG},limit=1] Pos")
    v = [float(x) for x in re.findall(r"(-?[\d.]+)d", txt)]
    hp = re.search(r"(-?[\d.]+)f", bot.cmd(f"data get entity @e[tag={TAG},limit=1] Health"))
    return (tuple(v) if len(v) == 3 else None), (float(hp.group(1)) if hp else None)


def fight(bot, mob, timeout=60.0):
    bot.cmd("difficulty normal")
    obj = f"k_{mob}"[:16]
    bot.cmd(f"scoreboard objectives add {obj} minecraft.killed:minecraft.{mob}")
    def kills():
        m = re.search(r"has (\d+)", bot.cmd(f"scoreboard players get {bot.player} {obj}"))
        return int(m.group(1)) if m else 0
    k0 = kills()
    bot.cmd(f"kill @e[tag={TAG}]")
    spot = next((s for s in ground_spots(bot, 4) if max(abs(s[0] - bot.pos()[0]), abs(s[2] - bot.pos()[2])) >= 3), None)
    spot = spot or ground_spots(bot, 4)[-1]
    bot.cmd(f"summon minecraft:{mob} {spot[0] + .5} {spot[1]} {spot[2] + .5} {{Tags:[\"{TAG}\"],PersistenceRequired:1b}}")
    time.sleep(0.5)
    bot.ensure_world()
    bot.hold_item("diamond_sword") or bot.hold_item("iron_sword") or bot.hold_item("stone_sword")
    hp0, t0, last_hit, hits = bot.health(), time.time(), 0.0, 0
    _, mob_hp0 = mob_state(bot)
    shot_done = False
    while time.time() - t0 < timeout:
        bot.ensure_focus()
        mpos, mhp = mob_state(bot)
        if mpos is None:
            break
        yaw, pitch, dist = bot.angles_to(mpos[0], mpos[1] + 0.9, mpos[2])
        bot.look(yaw, pitch, tol=4, tries=3)
        controls.key("w", dist > 2.4)
        if dist < 3.2 and time.time() - last_hit >= 0.65:
            controls.left(True); time.sleep(0.03); controls.left(False)
            last_hit, hits = time.time(), hits + 1
            if mob == "creeper":                   # hit and back off so the fuse resets (player tactic)
                controls.key("w", False); controls.key("s", True); time.sleep(0.5); controls.key("s", False)
            if not shot_done and hits == 2:
                bot.snap(f"checkpoint_{mob}_fight")
                shot_done = True
        time.sleep(0.05)
    controls.release_all()
    time.sleep(0.2)
    killed = kills() > k0                          # the game's own kill statistic, not "the mob is gone"
    if killed:
        time.sleep(0.3)
        bot.snap(f"checkpoint_{mob}_killed")
    bot.cmd(f"kill @e[tag={TAG}]")
    res = {"mob": mob, "killed": killed, "seconds": round(time.time() - t0, 1), "clicks": hits,
           "mob_hp": mob_hp0, "player_hp_lost": round(hp0 - (bot.health() or 0), 1)}
    ap.record(bot, f"check_{mob}", **res)
    return res


if __name__ == "__main__":
    bot = Bot()
    # screenshots only: underground is pitch dark, so night vision makes the milestone images readable (setup)
    bot.cmd(f"effect give {bot.player} minecraft:night_vision 600 0 true")
    for m in sys.argv[1:] or ["zombie"]:
        fight(bot, m)
        bot.cmd(f"effect give {bot.player} minecraft:instant_health 1 3")
        time.sleep(1)
