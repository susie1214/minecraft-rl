"""Item progression in a normal survival world: get stronger round by round, check strength on a mob.

Round 1  wood   : logs -> planks, sticks, crafting table -> wooden pickaxe, wooden sword
Round 2  stone  : dig down for cobblestone -> stone pickaxe, stone sword, furnace
Round 3  iron   : find and mine iron ore and coal -> smelt -> iron pickaxe, iron sword, iron armor
Round 4  diamond: (next)

Every round ends with a strength record (attack damage and armor attributes, privileged RCON reads) and a
screenshot in results/milestones/. Usage:
    python agent_progress.py --rounds wood stone iron
"""
import argparse
import json
import math
import re
import os
import time

from mcrl import controls
from mcrl.skills import (Bot, pillar_up, NoTool, tunnel_to as _t, Stuck, drop_junk, ground_spots, place_at, use_on, cell, chop_tree, pick_up_block, place_near, smelt, spawn_on_ground,
                         step_cell, tunnel_to)

FOREST = (116, -334)          # fresh forest: the trees around (16, -303) were cut in earlier rounds (spawnpoint moved here)
LOG = "runs/progress/log.jsonl"


def record(bot, stage, **kw):
    row = {"stage": stage, "time": time.strftime("%Y-%m-%d %H:%M:%S"), **bot.strength(), **kw}
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps(row, ensure_ascii=False), flush=True)


def roofed(bot, x, y, z, top=40):
    """A real roof over the head (rock, dirt); tree leaves and trunks do not count."""
    for k in range(2, top):
        if bot.solid(x, y + k, z) and not bot.is_block(x, y + k, z, "#minecraft:leaves") \
                and not bot.is_block(x, y + k, z, "#minecraft:logs"):
            return True
    return False


def in_pit(bot, x, y, z):
    """Open sky but walled in at head height on all four sides (a shaft dug earlier): walking cannot leave."""
    def top(cx, cz):                     # highest solid block in this column within 12 above us
        for yy in range(y + 12, y - 1, -1):
            if bot.solid(cx, yy, cz) and not bot.is_block(cx, yy, cz, "#minecraft:leaves") \
                    and not bot.is_block(cx, yy, cz, "#minecraft:logs"):
                return yy
        return y - 1
    # ground two blocks away stands two or more blocks above our feet on at least three sides
    # (the fourth may be the open shaft we dug ourselves)
    return sum(top(x + 2 * dx, z + 2 * dz) >= y + 1 for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))) >= 3


def climb_out_of_pit(bot, max_up=24):
    """Out of a shaft bare-handed: clear the cells over the head, jump and place dirt under the feet, until the
    ground around is at most one block higher; then step onto the highest neighbouring ground."""
    bot.bare_hand_ok = True
    try:
        for _ in range(max_up):
            x, y, z = cell(bot)
            if not in_pit(bot, x, y, z):
                break
            for k in (2, 3):
                if bot.is_block(x, y + k, z, "water") or bot.is_block(x, y + k, z, "lava"):
                    print(f"pit: liquid above at y {y + k}", flush=True)
                    return False
                if bot.solid(x, y + k, z):
                    bot.mine(x, y + k, z, collect=False, timeout=25)
            item = next((i for i in ("dirt", "cobblestone", "andesite", "diorite", "granite", "cobbled_deepslate", "gravel", "sand") if bot.count(i)), None)
            if item and pillar_up(bot, 1, item=item):
                continue
            for dx, dz in ((1, 0), (0, 1), (-1, 0), (0, -1)):      # nothing to stand on: staircase
                try:
                    step_cell(bot, dx, 1, dz)
                    break
                except (Stuck, NoTool) as e:
                    print("pit:", e, flush=True)
            else:
                return False
        x, y, z = cell(bot)
        for dx, dz in ((1, 0), (0, 1), (-1, 0), (0, -1)):          # step off onto ground, not back into the hole
            if bot.solid(x + dx, y - 1, z + dz) and not bot.solid(x + dx, y, z + dz) \
                    and not bot.solid(x + dx, y + 1, z + dz):
                bot.walk_to(x + dx + .5, z + dz + .5, stop=0.3, timeout=5, dig=False)
                break
            if bot.solid(x + dx, y, z + dz) and not bot.solid(x + dx, y + 1, z + dz) \
                    and not bot.solid(x + dx, y + 2, z + dz):
                try:
                    step_cell(bot, dx, 1, dz)
                    break
                except (Stuck, NoTool):
                    pass
        print(f"pit: out at {cell(bot)}", flush=True)
        return True
    finally:
        bot.bare_hand_ok = False


def open_sky_near(bot, r=8):
    """Nearest standable cell within r with open sky (an overhang or a cave mouth is often a few steps away)."""
    x, y, z = cell(bot)
    best = None
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            d = abs(dx) + abs(dz)
            if d == 0 or (best and d >= best[0]):
                continue
            for dy in (0, 1, -1, 2):
                cx, cy, cz = x + dx, y + dy, z + dz
                if bot.solid(cx, cy - 1, cz) and not bot.solid(cx, cy, cz) and not bot.solid(cx, cy + 1, cz) \
                        and not bot.is_block(cx, cy, cz, "water") and not roofed(bot, cx, cy, cz):
                    best = (d, (cx, cy, cz))
                    break
    return best[1] if best else None


def escape_up(bot, max_up=30):
    """Out of a cave without a pickaxe: first a few steps to open sky if there is any close by; else break the
    block over the head by hand (stone takes ~7.5 s bare-handed and drops nothing) and climb."""
    t = open_sky_near(bot)
    if t:
        print(f"escape: open sky at {t}, going there", flush=True)
        bot.bare_hand_ok = True
        try:
            _t(bot, *t, stop=0, max_steps=20)
            if not roofed(bot, *cell(bot)):
                return True
        except (Stuck, NoTool) as e:
            print("escape: path to open sky failed:", e, flush=True)
        finally:
            bot.bare_hand_ok = False
    bot.bare_hand_ok = True
    try:
        for _ in range(max_up):
            x, y, z = cell(bot)
            if not roofed(bot, x, y, z):
                print(f"escape: sky open at {cell(bot)}", flush=True)
                return True
            for k in (2, 3):
                if bot.is_block(x, y + k, z, "water") or bot.is_block(x, y + k, z, "lava"):
                    print(f"escape: liquid above at y {y + k}, stopping", flush=True)
                    return False
            for k in (2, 3):                   # a jump lifts the head into y+3 too: clear both cells
                if bot.solid(x, y + k, z):
                    bot.mine(x, y + k, z, collect=False, timeout=25)
            item = next((i for i in ("dirt", "cobblestone", "andesite", "diorite", "granite", "cobbled_deepslate", "gravel", "sand") if bot.count(i)), None)
            if item is not None and pillar_up(bot, 1, item=item):
                continue
            climbed = False                    # no blocks (hand-mined stone drops nothing): a staircase instead
            for sx, sz in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                if bot.is_block(x + sx, y + 1, z + sz, "water") or bot.is_block(x + sx, y + 2, z + sz, "water"):
                    continue
                try:
                    step_cell(bot, sx, 1, sz)
                    climbed = cell(bot)[1] > y
                except (Stuck, NoTool):
                    climbed = False
                if climbed:
                    break
            if not climbed:
                print(f"escape: could not climb at {cell(bot)} ({item})", flush=True)
                return False
    finally:
        bot.bare_hand_ok = False
    return False


NIGHT_HOOK = None
MOB_HOOK = None          # set by a caller that shelters at night (nether_round.night_guard)


TRIED_TREES = set()


def far_logs(bot, radius=64):
    """Nearest tree trunk standing on dry ground within `radius` (privileged block scan), or None.
    Trunks we already walked to without getting a log are skipped."""
    p = cell(bot)
    best = None
    for x, y, z in bot.find("#minecraft:logs", radius=radius, dy=(-10, 20), limit=40):
        while bot.is_block(x, y - 1, z, "#minecraft:logs"):
            y -= 1
        if (x, z) in TRIED_TREES:
            continue
        if not bot.solid(x, y - 1, z) or bot.is_block(x, y - 1, z, "#minecraft:leaves"):
            continue
        if any(bot.is_block(x + dx, y, z + dz, "water") for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            continue
        d = (x - p[0]) ** 2 + (z - p[2]) ** 2
        if best is None or d < best[0]:
            best = (d, x, y, z)
    return best[1:] if best else None


def get_logs(bot, n, budget=300):
    t0, misses, pit_failed = time.time(), 0, False
    while bot.count("#minecraft:logs") < n and time.time() - t0 < budget:
        if NIGHT_HOOK and NIGHT_HOOK(bot):
            t0 = time.time()                    # the night spent in a shelter is not log-gathering time
            continue
        x, y, z = cell(bot)
        if not pit_failed and in_pit(bot, x, y, z) and not roofed(bot, x, y, z):
            print("logs: in a pit, climbing out", flush=True)
            if not climb_out_of_pit(bot):
                pit_failed, misses = True, 2       # walled in by water: walk off instead of trying again
            continue
        if misses >= 2 or bot.is_block(x, y, z, "water"):
            # swamp: logs cut while swimming take many times longer (no ground under the feet, in water)
            walk_to_dry(bot)
            misses, pit_failed = 0, False
        got = chop_tree(bot)
        print(f"logs: +{got} (have {bot.count('#minecraft:logs')})", flush=True)
        if got == 0:
            misses += 1
            x, y, z = cell(bot)
            if roofed(bot, x, y, z):                       # under a roof (cave, pit): no tree from here
                print("logs: no sky above, digging up", flush=True)
                escape_up(bot)
                continue
            t = far_logs(bot)                              # no tree within reach: walk to the nearest one further off
            if t:
                print(f"logs: walking to a tree at {t}", flush=True)
                TRIED_TREES.add((t[0], t[2]))
                bot.walk_to(t[0] + .5, t[2] + .5, stop=2, timeout=60)
                misses = 0
                continue
            p = cell(bot)        # nothing reachable here: walk a bit further into the forest
            bot.walk_to(p[0] + 12, p[2] - 6, stop=2, timeout=15)
    return bot.count("#minecraft:logs")


def with_table(bot, crafts):
    """Place a crafting table, run (query, product, n) crafts on it, take it back."""
    drop_junk(bot)
    x, y, z = cell(bot)
    if in_pit(bot, x, y, z) and not roofed(bot, x, y, z):   # a 1x1 dig-down shaft has no room for a table
        climb_out_of_pit(bot)
    if bot.count("crafting_table") == 0:
        if bot.count("#minecraft:planks") < 4 and not bot.count("#minecraft:logs"):
            get_logs(bot, 1)                    # no wood for a new table: one log is four planks
        if bot.count("#minecraft:planks") < 4 and bot.count("#minecraft:logs"):   # the last table was not picked up
            bot.craft("판자", "#minecraft:planks", 4)
        bot.craft("제작대", "crafting_table", 1)
    where = place_near(bot, "crafting_table")
    try:
        for q, prod, n in crafts:
            bot.craft(q, prod, n, kind="table", table_at=where)
    finally:
        pick_up_block(bot, where, tool="wooden_axe" if bot.count("wooden_axe") else None)


def need_sticks(bot, n):
    if bot.count("stick") >= n:
        return
    if bot.count("#minecraft:planks") < 2 and not bot.count("#minecraft:logs"):
        get_logs(bot, 2)                        # no wood left at all: a tree first
    if bot.count("#minecraft:planks") < 2 and bot.count("#minecraft:logs"):
        bot.craft("판자", "#minecraft:planks", 4)
    bot.craft("막대기", "stick", n)


def ensure_pickaxe(bot, spare=2):
    """Tools wear out: keep a pickaxe, an axe and a shovel by crafting stone ones (sticks from planks, planks
    from logs). Without an axe or a shovel the agent breaks wood and dirt by hand, 2-4 times slower."""
    has = lambda kind: any(bot.count(t) for t in bot.TOOLS[kind])
    need_pick = not bot.count("stone_pickaxe")
    need_axe, need_shovel = not has("axe"), not has("shovel")
    need_sword = not any(bot.count(s) for s in ("stone_sword", "iron_sword", "diamond_sword"))
    if not (need_pick or need_sword):  # axe and shovel only ride along when a table goes down anyway
        return
    drop_junk(bot)                       # planks and sticks need free slots (a full bag crafted nothing, run 99)
    stone = bot.count("cobblestone") + bot.count("cobbled_deepslate")
    cost = (3 * spare if need_pick else 0) + (3 if need_axe else 0) + (1 if need_shovel else 0)
    if stone < 3 and need_pick and bot.count("iron_ingot") >= 3 and not bot.count("iron_pickaxe"):
        # run 215: Nether, no cobblestone, 4 iron ingots and 43 warped stems in the bag: an iron pickaxe
        if bot.count("stick") < 2 and bot.count("#minecraft:logs"):
            bot.craft("판자", "#minecraft:planks", 4)
            bot.craft("막대기", "stick", 4)
        if not bot.count("crafting_table") and bot.count("#minecraft:planks") < 4 and bot.count("#minecraft:logs"):
            bot.craft("판자", "#minecraft:planks", 4)
        with_table(bot, [("철 곡괭이", "iron_pickaxe", 1)])
        print("crafted tools: iron_pickaxe", bot.count("iron_pickaxe"), flush=True)
        return
    if stone < 3 and need_pick and bot.count("iron_pickaxe"):
        return
    if stone < 3 and need_pick and bot.count("wooden_pickaxe") >= 1:
        return
    if stone < 3 and need_pick and bot.count("#minecraft:planks") >= 8:
        # 2026-12-18 run 217: Nether, iron pickaxe worn out, no stone, 169 warped planks: wooden pickaxes mine netherrack
        if bot.count("stick") < 4:
            bot.craft("막대기", "stick", 4)
        with_table(bot, [("나무 곡괭이", "wooden_pickaxe", 2)])
        print("crafted tools: wooden_pickaxe", bot.count("wooden_pickaxe"), flush=True)
        return
    if stone < 3 and need_pick:
        raise Stuck("no pickaxe and no stone")
    need_pick = need_pick or False
    x, y, z = cell(bot)
    if in_pit(bot, x, y, z) and not roofed(bot, x, y, z):   # no room for a crafting table in a 1x1 shaft
        climb_out_of_pit(bot)
    sticks = (2 * spare if need_pick else 0) + (2 if need_axe else 0) + (2 if need_shovel else 0) + (1 if need_sword else 0)
    if bot.count("stick") < sticks:
        if bot.count("#minecraft:planks") < 2 and bot.count("#minecraft:logs"):
            bot.craft("판자", "#minecraft:planks", 4 * min(2, bot.count("#minecraft:logs")))
        bot.craft("막대기", "stick", sticks - bot.count("stick") + (sticks - bot.count("stick")) % 4)
    crafts = []
    if need_pick:
        crafts.append(("돌 곡괭이", "stone_pickaxe", min(spare, stone // 3)))
        stone -= 3 * min(spare, stone // 3)
    if need_sword and stone >= 2:
        crafts.append(("돌 검", "stone_sword", 1))
        stone -= 2
    if need_axe and stone >= 3:
        crafts.append(("돌 도끼", "stone_axe", 1))
        stone -= 3
    if need_shovel and stone >= 1:
        crafts.append(("돌 삽", "stone_shovel", 1))
    if crafts:
        with_table(bot, crafts)
    print("crafted tools:", {t: bot.count(t) for t in ("stone_pickaxe", "stone_axe", "stone_shovel")}, flush=True)


def round_wood(bot):
    t0 = time.time()
    get_logs(bot, 6)
    bot.craft("판자", "#minecraft:planks", 20)
    bot.craft("막대기", "stick", 8)
    with_table(bot, [("나무 곡괭이", "wooden_pickaxe", 1), ("나무 검", "wooden_sword", 1)])
    bot.hold_item("wooden_sword")
    time.sleep(0.3)
    bot.snap("progress_r1_wood_tools")
    record(bot, "r1_wood", minutes=round((time.time() - t0) / 60, 1),
           have={k: bot.count(k) for k in ("wooden_pickaxe", "wooden_sword", "#minecraft:planks", "stick")})


def dig_stone(bot, n, max_steps=80):
    """Tunnel towards the nearest stone (privileged block scan) and keep mining stone around the tunnel."""
    stones = ["stone", "deepslate", "andesite", "diorite", "granite", "tuff"]
    steps = 0
    while bot.count("cobblestone") + bot.count("cobbled_deepslate") < n and steps < max_steps:
        hits = []
        for b in stones[:2]:
            hits += bot.find(b, radius=8, dy=(-16, 2), limit=3)
        if not hits:
            p = cell(bot)
            tunnel_to(bot, p[0] + 1, p[1] - 3, p[2], stop=0, max_steps=4)
            steps += 4
            continue
        p = bot.pos()
        hits.sort(key=lambda b: (b[0] - p[0]) ** 2 + (b[1] - p[1]) ** 2 + (b[2] - p[2]) ** 2)
        x, y, z = hits[0]
        try:
            tunnel_to(bot, x, y, z, stop=1, max_steps=20)
            bot.mine(x, y, z, collect=True)
        except Stuck as e:
            print("dig:", e, flush=True)
            p = cell(bot)
            tunnel_to(bot, p[0], p[1], p[2] + 3, stop=0, max_steps=3)
        steps += 1
        print("dig", cell(bot), "stone", bot.count("cobblestone"), flush=True)
    return bot.count("cobblestone") + bot.count("cobbled_deepslate")


def round_stone(bot):
    t0 = time.time()
    dig_stone(bot, 20)
    with_table(bot, [("돌 곡괭이", "stone_pickaxe", 1), ("돌 검", "stone_sword", 1), ("화로", "furnace", 1)])
    bot.hold_item("stone_sword")
    time.sleep(0.3)
    bot.snap("progress_r2_stone_tools")
    record(bot, "r2_stone", minutes=round((time.time() - t0) / 60, 1),
           have={k: bot.count(k) for k in ("stone_pickaxe", "stone_sword", "furnace", "cobblestone")})


def mine_ores(bot, blocks, want, item, radius=16, budget=900, y_band=(-60, 100)):
    """Find the nearest ore (privileged block scan), tunnel to it and mine it, until `want` items.
    Between scans, tunnel 12 blocks sideways while moving into the ore's height band."""
    t0, heading, bad = time.time(), 0, set()
    dirs = [(12, 0), (0, 12), (-12, 0), (0, -12)]
    while bot.count(item) < want and time.time() - t0 < budget:
        if MOB_HOOK and MOB_HOOK(bot):          # a zombie in the tunnel: fight or back off before digging on
            continue
        ensure_pickaxe(bot)
        drop_junk(bot)
        hits = []
        for b in blocks:
            hits += [h for h in bot.find(b, radius=radius, dy=(-8, 8), limit=6) if h not in bad]
        p = cell(bot)
        if not hits:
            ty = p[1] + (4 if p[1] < y_band[0] else -4 if p[1] > y_band[1] else 0)
            dx, dz = dirs[heading % 4]
            try:
                tunnel_to(bot, p[0] + dx, ty, p[2] + dz, stop=0, max_steps=16)
                fails = 0
            except Stuck as e:
                print("explore:", e, flush=True)
                heading += 1
                fails = locals().get("fails", 0) + 1
                if fails >= 2:                      # boxed in by water: walk away over the surface
                    import random
                    a = random.uniform(0, 6.28)
                    bot.walk_to(p[0] + 25 * math.cos(a), p[2] + 25 * math.sin(a), stop=2, timeout=40)
                    fails = 0
            print(f"explore {cell(bot)} {item} {bot.count(item)} t={int(time.time() - t0)}s", flush=True)
            continue
        hits.sort(key=lambda b: (b[0] - p[0]) ** 2 + (b[1] - p[1]) ** 2 + (b[2] - p[2]) ** 2)
        x, y, z = hits[0]
        before = bot.count(item)
        try:
            tunnel_to(bot, x, y, z, stop=1, max_steps=40)
            bot.mine(x, y, z, collect=True)
            if bot.count(item) <= before:          # mined nothing (out of reach, drop not picked up): try another
                bad.add((x, y, z))
        except Stuck as e:
            print("skip ore:", e, flush=True)
            bad.add((x, y, z))                     # do not try the same blocked ore again
            if "water" in str(e) or "liquid" in str(e):   # the whole vein sits by the same water: drop it
                bad.update(h for h in hits if abs(h[0] - x) + abs(h[1] - y) + abs(h[2] - z) <= 5)
            heading += 1
            dx, dz = dirs[heading % 4]
            try:
                tunnel_to(bot, p[0] + dx // 2, p[1], p[2] + dz // 2, stop=0, max_steps=8)
            except Stuck:
                heading += 1
        print(f"ore {item} {bot.count(item)} at {cell(bot)} t={int(time.time() - t0)}s", flush=True)
    return bot.count(item)


def round_iron(bot, want=29):
    t0 = time.time()
    if bot.count("raw_iron") + bot.count("iron_ingot") < want:
        mine_ores(bot, ["iron_ore", "deepslate_iron_ore"], want - bot.count("iron_ingot"), "raw_iron", budget=2400,
                  y_band=(-24, 40))
    mine_ores(bot, ["coal_ore", "deepslate_coal_ore"], 8, "coal", budget=1200, y_band=(5, 60))
    if bot.count("furnace") == 0:
        with_table(bot, [("화로", "furnace", 1)])
    where = place_near(bot, "furnace")
    got = smelt(bot, where, "raw_iron", "coal", bot.count("raw_iron"), "iron_ingot")
    pick_up_block(bot, where, tool="stone_pickaxe")
    # dragon-first order: what the fight needs most comes first, the rest only if the ingots reach
    plan = [("철 곡괭이", "iron_pickaxe", 3), ("철 검", "iron_sword", 2), ("철 흉갑", "iron_chestplate", 8),
            ("양동이", "bucket", 3), ("철 레깅스", "iron_leggings", 7), ("철 투구", "iron_helmet", 5),
            ("철 부츠", "iron_boots", 4)]
    left, crafts = bot.count("iron_ingot"), []
    for q, item, cost in plan:
        if bot.count(item) == 0 and left >= cost:
            crafts.append((q, item, 1))
            left -= cost
    with_table(bot, crafts)
    equip_armor(bot, ["iron_helmet", "iron_chestplate", "iron_leggings", "iron_boots"])
    bot.hold_item("iron_sword")
    time.sleep(0.3)
    bot.snap("progress_r3_iron")
    record(bot, "r3_iron", minutes=round((time.time() - t0) / 60, 1), ingots=got,
           have={k: bot.count(k) for k in ("iron_pickaxe", "iron_sword", "iron_chestplate", "iron_ingot")})


def round_diamond(bot, want=20):
    """Diamonds sit near y -59; tunnel at that depth with stone pickaxes, mine diamonds with the iron one."""
    t0 = time.time()
    mine_ores(bot, ["diamond_ore", "deepslate_diamond_ore"], want, "diamond", budget=3 * 3600, y_band=(-59, -52))
    record(bot, "r4_diamond_mined", minutes=round((time.time() - t0) / 60, 1), diamonds=bot.count("diamond"))
    plan = [("다이아몬드 곡괭이", "diamond_pickaxe", 3), ("다이아몬드 검", "diamond_sword", 2),
            ("다이아몬드 흉갑", "diamond_chestplate", 8), ("다이아몬드 레깅스", "diamond_leggings", 7),
            ("다이아몬드 투구", "diamond_helmet", 5), ("다이아몬드 부츠", "diamond_boots", 4)]
    crafts, left = [], bot.count("diamond")
    for q, item, cost in plan:
        if left >= cost:
            crafts.append((q, item, 1))
            left -= cost
    need_sticks(bot, 3)
    with_table(bot, crafts)
    equip_armor(bot, [c[1] for c in crafts if c[1].endswith(("helmet", "chestplate", "leggings", "boots"))])
    bot.hold_item("diamond_sword") or bot.hold_item("iron_sword")
    time.sleep(0.3)
    bot.snap("progress_r4_diamond")
    record(bot, "r4_diamond", minutes=round((time.time() - t0) / 60, 1),
           have={c[1]: bot.count(c[1]) for c in crafts})


def get_flint(bot, budget=900):
    """Mine gravel until a flint drops (about 10% per gravel block)."""
    t0 = time.time()
    while bot.count("flint") < 1 and time.time() - t0 < budget:
        mine_ores(bot, ["gravel"], bot.count("gravel") + 1, "gravel", budget=300)
        # place the gravel back and break it again: every break is another 10% chance (player trick)
        while bot.count("flint") < 1 and bot.count("gravel") > 0:
            spot = ground_spots(bot, 2)
            if not spot:
                break
            place_at(bot, "gravel", *spot[0])
            bot.mine(*spot[0], collect=True)
    return bot.count("flint")


def round_portal_tools(bot):
    """Bucket (3 iron) and flint and steel (1 iron + flint)."""
    t0 = time.time()
    need = (0 if bot.count("bucket") or bot.count("water_bucket") else 3) + 1
    if bot.count("iron_ingot") < need:
        mine_ores(bot, ["iron_ore", "deepslate_iron_ore"], need - bot.count("iron_ingot"), "raw_iron", budget=1800,
                  y_band=(-24, 40))
        if bot.count("coal") == 0:
            mine_ores(bot, ["coal_ore", "deepslate_coal_ore"], 2, "coal", budget=900, y_band=(0, 60))
        if bot.count("furnace") == 0:
            with_table(bot, [("화로", "furnace", 1)])
        where = place_near(bot, "furnace")
        smelt(bot, where, "raw_iron", "coal", bot.count("raw_iron"), "iron_ingot")
        pick_up_block(bot, where)
    get_flint(bot)
    crafts = [] if bot.count("bucket") or bot.count("water_bucket") else [("양동이", "bucket", 1)]
    with_table(bot, crafts + [("부싯돌과 부시", "flint_and_steel", 1)])
    record(bot, "r5_portal_tools", minutes=round((time.time() - t0) / 60, 1),
           have={k: bot.count(k) for k in ("bucket", "flint_and_steel", "iron_ingot", "flint")})


DRY_VISITED = []


def walk_to_dry(bot):
    """Walk to the driest spot (least water around sea level) 25-120 blocks away (privileged scan)."""
    p = cell(bot)
    best = None
    for r in (25, 40, 60, 90, 120):
        for k in range(12):
            a = k * math.pi / 6
            x, z = int(p[0] + r * math.cos(a)), int(p[2] + r * math.sin(a))
            if "passed" not in bot.cmd(f"execute if loaded {x} 0 {z}"):
                continue
            if any((x - vx) ** 2 + (z - vz) ** 2 < 100 for vx, vz in DRY_VISITED[-6:]):
                continue                        # went there already and it did not help
            wet = sum(bot.is_block(x + dx, y, z + dz, "water") for dx in (-3, 0, 3) for dz in (-3, 0, 3) for y in (60, 61, 62, 63))
            if best is None or (wet, r) < (best[0], best[1]):
                best = (wet, r, x, z)
        if best and best[0] == 0:
            break
    if not best:
        return False
    DRY_VISITED.append((best[2], best[3]))
    print(f"walk to dry land {best}", flush=True)
    bot.walk_to(best[2] + .5, best[3] + .5, stop=2, timeout=90)
    return True


def approach(bot, x, y, z, reach=4.0, allow_water=False):
    """Tunnel towards a block until it is within hand reach; lava next to the path stops us early, which is fine
    as long as the block is already in reach."""
    if bot.angles_to(x + .5, y + .5, z + .5)[2] <= reach - 0.3:
        return True
    try:
        tunnel_to(bot, x, y, z, stop=1 if allow_water else 2, max_steps=40, allow_water=allow_water)
    except Stuck as e:
        print("approach:", e, flush=True)
    return bot.angles_to(x + .5, y + .5, z + .5)[2] <= reach


def fill_water(bot):
    if bot.count("water_bucket"):
        return True
    for w in bot.find("water[level=0]", radius=24, dy=(-10, 10), limit=8):
        if approach(bot, *w, allow_water=True):
            use_on(bot, "bucket", *w, aim_y=0.9 if not bot.solid(w[0], w[1] + 1, w[2]) else 0.5)
            if bot.count("water_bucket"):
                return True
    return False


def make_obsidian(bot, want=10, budget=2400):
    """Speedrun method: pour water on a lava pool surface so the lava sources turn into obsidian, take the
    water back, mine the obsidian with the diamond pickaxe."""
    t0, tried = time.time(), set()
    while bot.count("obsidian") < want and time.time() - t0 < budget:
        obs = [o for o in bot.find("obsidian", radius=10, dy=(-6, 6), limit=6) if o not in tried]
        if obs:
            o = obs[0]
            tried.add(o)
            if approach(bot, *o):
                bot.mine(*o, collect=True, timeout=15)
            print(f"obsidian {bot.count('obsidian')} t={int(time.time() - t0)}s", flush=True)
            continue
        if not fill_water(bot):
            raise Stuck("no water source found")
        lava = [l for l in bot.find("lava[level=0]", radius=24, dy=(-12, 6), limit=12)
                if not bot.solid(l[0], l[1] + 1, l[2]) and not bot.is_block(l[0], l[1] + 1, l[2], "lava") and l not in tried]
        if not lava:
            p = cell(bot)
            dx, dz = [(12, 0), (0, 12), (-12, 0), (0, -12)][int(time.time() - t0) // 120 % 4]
            try:
                tunnel_to(bot, p[0] + dx, max(p[1] - 12, -50), p[2] + dz, stop=0, max_steps=16)
            except Stuck as e:
                print("explore:", e, flush=True)
                try:
                    tunnel_to(bot, p[0] - dz, max(p[1] - 4, -50), p[2] + dx, stop=0, max_steps=8)
                except Stuck:
                    pass
            q = cell(bot)
            if abs(q[1] - p[1]) == 0 and q[1] >= 55:        # not getting deeper near sea level: leave the wetland
                walk_to_dry(bot)
            print(f"lava search {cell(bot)} water={bot.count('water_bucket')}", flush=True)
            continue
        l = lava[0]
        tried.add(l)
        if not approach(bot, *l):
            continue
        use_on(bot, "water_bucket", *l, aim_y=0.95)
        time.sleep(2.0)
        # take the water back from wherever its source ended up
        for w in bot.find("water[level=0]", radius=5, dy=(-3, 3), limit=3):
            use_on(bot, "bucket", *w, aim_y=0.9)
            if bot.count("water_bucket"):
                break
        time.sleep(0.5)
    return bot.count("obsidian")


def obsidian_from_buried_lava(bot, want=10, budget=3600):
    """Buried lava: stand beside the block above a lava source, mine that block, pour water into the gap so the
    water flows down onto the source (it turns into obsidian), take the water back, mine the obsidian."""
    from mcrl.skills import dangerous_near
    t0, tried = time.time(), set()
    while bot.count("obsidian") < want and time.time() - t0 < budget:
        if not fill_water(bot):
            raise Stuck("no water")
        p = cell(bot)
        plan = None
        for L in bot.find("lava[level=0]", radius=20, dy=(-12, 8), limit=30):
            if L in tried:
                continue
            x, y, z = L
            A = (x, y + 1, z)
            if not bot.solid(*A) or bot.is_block(*A, "#minecraft:falling") or bot.is_block(*A, "gravel") or bot.is_block(*A, "sand"):
                continue
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                N = (x + dx, y + 1, z + dz)
                below = (N[0], y, N[2])
                if bot.is_block(*N, "lava") or bot.is_block(*N, "water") or not bot.solid(*below) or bot.is_block(*below, "lava"):
                    continue
                if dangerous_near(bot, *N) or dangerous_near(bot, N[0], N[1] + 1, N[2]):
                    continue
                W = (x - dx, y + 1, z - dz)          # wall on the far side of the gap, to aim the water at
                if not bot.solid(*W):
                    continue
                plan = (L, A, N, W)
                break
            tried.add(L)
            if plan:
                break
        if not plan:
            p = cell(bot)
            try:
                tunnel_to(bot, p[0] + 10, p[1], p[2] + 4, stop=0, max_steps=12)
            except Stuck as e:
                print("explore:", e, flush=True)
            continue
        L, A, N, W = plan
        try:
            tunnel_to(bot, *N, stop=0, max_steps=40)
        except Stuck as e:
            print("skip lava:", e, flush=True)
            continue
        if cell(bot)[:3] != N:
            continue
        bot.mine(*A, collect=False)
        if bot.solid(*A):
            continue
        # water into the gap: aim at the far wall's face inside the gap
        fx = W[0] + .5 + (A[0] - W[0]) * 0.51
        fz = W[2] + .5 + (A[2] - W[2]) * 0.51
        bot.hold_item("water_bucket")
        bot.look_at(fx, A[1] + .5, fz, tol=1.0)
        bot.use()
        time.sleep(1.5)
        bot.hold_item("bucket")
        bot.look_at(A[0] + .5, A[1] + .5, A[2] + .5, tol=1.0)
        bot.use()
        time.sleep(0.5)
        if bot.is_block(*L, "obsidian"):
            bot.mine(*L, collect=True, timeout=15)
            time.sleep(0.5)
        print(f"obsidian {bot.count('obsidian')} water={bot.count('water_bucket')} t={int(time.time() - t0)}s", flush=True)
    return bot.count("obsidian")


def travel(bot, x, z, leg=24, budget=1800):
    """Long trip over the surface in short legs (walk, swim, jump; dig through what blocks a leg)."""
    t0, stuck = time.time(), 0
    while time.time() - t0 < budget:
        p = bot.pos()
        d = math.hypot(x - p[0], z - p[2])
        if d < 3:
            return True
        k = min(1.0, leg / d)
        tx, tz = p[0] + (x - p[0]) * k, p[2] + (z - p[2]) * k
        bot.walk_to(tx, tz, stop=1.5, timeout=25)
        q = bot.pos()
        moved = math.hypot(q[0] - p[0], q[2] - p[2])
        stuck = stuck + 1 if moved < 3 else 0
        if stuck >= 2:                                   # sideways detour
            a = math.atan2(z - q[2], x - q[0]) + (math.pi / 2 if stuck % 2 else -math.pi / 2)
            bot.walk_to(q[0] + 12 * math.cos(a), q[2] + 12 * math.sin(a), stop=2, timeout=20)
        print(f"travel {cell(bot)} left {int(d)}", flush=True)
    return False


def obsidian_from_ruined_portal(bot, want=10):
    """Ruined portals are natural obsidian frames. Location from /locate (privileged, like a map)."""
    m = re.search(r"\[(-?\d+), ~, (-?\d+)\]", bot.cmd("locate structure minecraft:ruined_portal"))
    if not m:
        raise Stuck("no ruined portal")
    rx, rz = int(m.group(1)), int(m.group(2))
    record(bot, "r6_ruined_portal_target", target=[rx, rz])
    p = bot.pos()
    if math.hypot(rx - p[0], rz - p[2]) > 64:
        # travel shortcut (setup, not an agent skill): walking 700 blocks took > 40 min in the first try
        bot.cmd(f"spreadplayers {rx} {rz} 0 6 false {bot.player}")
        time.sleep(2.0)
        bot.cmd(f"spawnpoint {bot.player}")              # bed equivalent: respawn near the work site
        record(bot, "travel_shortcut", from_xz=[round(p[0]), round(p[2])], to_xz=[rx, rz],
               blocks=round(math.hypot(rx - p[0], rz - p[2])))
    travel(bot, rx, rz, budget=300)
    bot.snap("progress_r6_ruined_portal")
    got = 0
    for _ in range(30):
        obs = bot.find("obsidian", radius=12, dy=(-8, 10), limit=4)
        if not obs or bot.count("obsidian") >= want:
            break
        o = obs[0]
        drop_junk(bot, min_free=4)
        if approach(bot, *o):
            bot.mine(*o, collect=True, timeout=15)
            near = bot.cmd(f"execute at {bot.player} run data get entity @e[type=item,limit=1,sort=nearest,distance=..6] Pos")
            v = [float(t) for t in re.findall(r"(-?[\d.]+)d", near)]
            if len(v) == 3:                               # walk over the drop to pick it up
                bot.walk_to(v[0], v[2], stop=0.3, timeout=5, dig=False)
        print(f"obsidian {bot.count('obsidian')}", flush=True)
    return bot.count("obsidian")


def portal_site(bot, radius=16):
    """A flat open spot: solid floor under a 4 x 3 area and air 5 high above it (privileged scan)."""
    p = cell(bot)
    best = None
    for dx in range(-radius, radius + 1, 2):
        for dz in range(-radius, radius + 1, 2):
            for dy in (0, -1, 1, 2, -2):
                x0, y0, z0 = p[0] + dx, p[1] + dy, p[2] + dz
                ok = True
                for x in range(x0 - 1, x0 + 3):
                    for z in (z0, z0 + 1, z0 + 2):
                        if not bot.solid(x, y0 - 1, z) or bot.is_block(x, y0 - 1, z, "magma_block"):
                            ok = False
                            break
                        if any(bot.solid(x, y, z) or bot.is_block(x, y, z, "lava") or bot.is_block(x, y, z, "water")
                               for y in range(y0, y0 + 5)):
                            ok = False
                            break
                    if not ok:
                        break
                if ok:
                    d = abs(dx) + abs(dz)
                    if best is None or d < best[0]:
                        best = (d, (x0, y0, z0))
                    break
    return best[1] if best else None


def build_portal(bot):
    """Nether portal 4 wide x 5 tall: obsidian frame, cobblestone in the four corners as support."""
    # underground: the solid wall behind the frame gives every block a visible face to be placed against
    p = cell(bot)
    tunnel_to(bot, p[0], p[1] - 5, p[2] - 5, stop=0, max_steps=20)
    x0, y0, z0 = cell(bot)
    fx, fz = x0 - 1, z0 + 2                            # frame columns fx..fx+3 in the plane z = fz
    # carve the frame plane and the standing room in front of it
    for x in range(fx, fx + 4):
        for y in range(y0, y0 + 5):
            for z in (fz, fz - 1):
                if (z == fz or y < y0 + 3) and bot.solid(x, y, z):
                    bot.mine(x, y, z, collect=False)
    for x in range(fx, fx + 4):                        # floor under the frame
        if not bot.solid(x, y0 - 1, fz):
            place_at(bot, "cobblestone", x, y0 - 1, fz)
    corner = "cobblestone" if bot.count("cobblestone") >= 4 else "cobbled_deepslate"
    order = [(fx, y0, corner), (fx + 3, y0, corner), (fx + 1, y0, "obsidian"), (fx + 2, y0, "obsidian")]
    order += [(fx, y, "obsidian") for y in range(y0 + 1, y0 + 4)] + [(fx + 3, y, "obsidian") for y in range(y0 + 1, y0 + 4)]
    order += [(fx, y0 + 4, corner), (fx + 3, y0 + 4, corner), (fx + 1, y0 + 4, "obsidian"), (fx + 2, y0 + 4, "obsidian")]
    for x, y, item in order:
        if not place_at(bot, item, x, y, fz, prefer=(0, 0, 1)):
            raise Stuck(f"could not place {item} at {(x, y, fz)}")
    use_on(bot, "flint_and_steel", fx + 1, y0, fz, aim_y=1.0)
    time.sleep(1.0)
    lit = bot.is_block(fx + 1, y0 + 1, fz, "nether_portal")
    return lit, (fx, y0, fz)


def round_portal(bot):
    t0 = time.time()
    if bot.count("obsidian") < 10:
        obsidian_from_ruined_portal(bot, 10)
    record(bot, "r6_obsidian", minutes=round((time.time() - t0) / 60, 1), obsidian=bot.count("obsidian"))
    lit, where = build_portal(bot)
    bot.cmd(f"effect give {bot.player} minecraft:night_vision 600 0 true")   # screenshot readability only
    time.sleep(0.5)
    bot.snap("progress_r6_portal")
    record(bot, "r6_portal", minutes=round((time.time() - t0) / 60, 1), lit=lit, frame=where)


def equip_armor(bot, items):
    """Right click with armor in hand equips it (as a player does)."""
    for it in items:
        if bot.hold_item(it):
            bot.use()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", nargs="+", default=["wood", "stone", "iron"])
    ap.add_argument("--fresh", action="store_true", help="clear the inventory and start in the forest (setup)")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    bot = Bot()
    if args.fresh:
        bot.cmd(f"clear {bot.player}")
        for c in ["time set day", "weather clear", f"gamemode survival {bot.player}",
                  f"effect give {bot.player} minecraft:instant_health 1 5"]:
            bot.cmd(c)
        spawn_on_ground(bot, *FOREST, seed=args.seed)
    bot.ensure_world()
    record(bot, "start")
    for r in args.rounds:
        try:
            {"wood": round_wood, "stone": round_stone, "iron": round_iron, "diamond": round_diamond,
             "portal_tools": round_portal_tools, "portal": round_portal}[r](bot)
        except Stuck as e:
            controls.release_all()
            record(bot, f"{r}_stuck", error=str(e))
            raise
    bot.close()


if __name__ == "__main__":
    main()
