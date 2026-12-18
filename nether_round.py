"""Nether round without shortcuts: food from hoglins, a dug tunnel to the warped forest, ender pearls from endermen.

Rules for this round (user decision 2026-12-13, "꼼수말고 정석으로"):
  - no teleport, no summon, no give, no /locate from here on
  - natural mob spawning and time are switched back on
  - privileged RCON reads stay as the agent's senses and are labelled: own position, blocks next to the
    tunnel (lava check), nearby mob positions (what the screen shows), hunger, the biome under the feet
    (the F3 screen shows it too), kill counts for the record
Usage: python nether_round.py food | warped X Z | pearls N
"""
import math
import random
import re
import sys
import time

from mcrl import controls
from mcrl.skills import Bot, NoTool, Stuck, cell, place_at, tunnel_to, use_on, place_near, pick_up_block, smelt, step_cell, drop_junk, pillar_up, dangerous_near
import agent_progress as ap

RAW = {"cow": "beef", "pig": "porkchop", "sheep": "mutton", "chicken": "chicken"}
FOODS = ("cooked_porkchop", "cooked_beef", "cooked_mutton", "cooked_chicken", "bread", "baked_potato", "apple")


DAY_LOCK = True     # deviation from normal play, chosen by the user on 2026-12-14: no night (advance_time off)


KEEP_INVENTORY = True   # deviation chosen by the user


def legit_rules(bot):
    rules = ["gamerule spawn_mobs true", "difficulty normal"]
    if DAY_LOCK:
        rules += ["gamerule advance_time false", "time set day"]
    else:
        rules += ["gamerule advance_time true"]
    if KEEP_INVENTORY:
        rules += ["gamerule keep_inventory true"]
    for c in rules:
        print(c, "->", bot.cmd(c)[:80], flush=True)
    if KEEP_INVENTORY:
        ap.record(bot, "deviation_keep_inventory", note="keep_inventory true: gear survives death (user choice, "
                  "after 40 deaths spent re-collecting the same iron)")
    if DAY_LOCK:
        ap.record(bot, "deviation_day_lock", note="advance_time false, time set day (user choice C)")


def food_level(bot):
    m = re.search(r"data: (\d+)", bot.cmd(f"data get entity {bot.player} foodLevel"))
    return int(m.group(1)) if m else 20


def eat(bot, below=15):
    """Hold right click with food in hand until the hunger bar is up (a player eating)."""
    for _ in range(4):
        if food_level(bot) >= below:
            return True
        food = next((f for f in FOODS + tuple(RAW.values()) if bot.count(f)), None)   # raw meat if nothing cooked
        if not food:
            return False
        bot.hold_item(food)
        controls.right(True)
        time.sleep(1.9)
        controls.right(False)
        time.sleep(0.3)
    return food_level(bot) >= below


def cook(bot, raw="porkchop", done="cooked_porkchop"):
    n = bot.count(raw)
    if n == 0 or bot.count("coal") == 0:
        return 0
    drop_junk(bot)
    where = place_near(bot, "furnace")
    try:
        got = smelt(bot, where, raw, "coal", n, done)
    finally:
        pick_up_block(bot, where, tool="diamond_pickaxe")
    print("cooked", got, done, flush=True)
    return got


ADULT = ",nbt={Age:0}"     # calves and piglets drop no meat: hunt grown animals only


GOLD_WORN = [False]   # without gold armor every piglin attacks (run 109 died 9 s past the portal)


def nearest(bot, mob, r=40):
    """Closest mob of a type (privileged read standing in for what the agent sees on screen)."""
    extra = ADULT if mob in PASSIVE else ""
    if mob == "piglin" and GOLD_WORN[0]:   # gold armor keeps piglins calm: only an angry one (one we hit) is a threat
        extra = ',nbt={Brain:{memories:{"minecraft:angry_at":{}}}}'
    txt = bot.cmd(f"execute as {bot.player} at @s run data get entity "
                  f"@e[type=minecraft:{mob},sort=nearest,limit=1,distance=..{r}{extra}] Pos")
    v = [float(x) for x in re.findall(r"(-?[\d.]+)d", txt)]
    return tuple(v) if len(v) == 3 else None


FOOD_BAD = []   # (x, z, until): animals found out of reach (water, cliffs); skip that spot for a while


def nearest_any(bot, mobs, r=40, skip_bad=False):
    best = None
    for m in mobs:
        if skip_bad:
            # the nearest one may sit behind water (run 182: 20 min digging under a lake for a cow): take the
            # nearest one away from the spots that already failed
            for k in range(1, 6):
                extra = ADULT if m in PASSIVE else ""
                txt = bot.cmd(f"execute as {bot.player} at @s run data get entity "
                              f"@e[type=minecraft:{m},sort=nearest,limit={k},distance=..{r}{extra}] Pos")
                vs = re.findall(r"\[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]", txt)
                good = [tuple(map(float, v)) for v in vs
                        if not any(math.hypot(float(v[0]) - b[0], float(v[2]) - b[1]) < 12 and time.time() < b[2]
                                   for b in FOOD_BAD)]
                if good:
                    q = good[0]
                    break
            else:
                q = None
        else:
            q = nearest(bot, m, r)
        if q:
            d = math.dist(q, bot.pos())
            if best is None or d < best[0]:
                best = (d, m, q)
    return best


def food_animals(bot, want=10, budget=900):
    """Overworld food: cows, pigs, sheep (wool is bed material later), chickens. Cook what was caught."""
    raw = {"cow": "beef", "pig": "porkchop", "sheep": "mutton", "chicken": "chicken"}
    t0, kills = time.time(), 0
    total = lambda: sum(bot.count(v) for v in raw.values()) + sum(bot.count(f) for f in FOODS)
    while total() < want and time.time() - t0 < budget:
        bot.ensure_world()
        if dimension(bot) != "overworld":        # walked into the portal chasing a sheep, then wandered off the
            print("food: in the Nether, stop hunting", flush=True)   # Nether platform onto magma (run 134)
            break
        drop_junk(bot, min_free=3)               # meat needs a free slot (run 133: 4 kills, 0 picked up)
        hit = nearest_any(bot, list(raw), 48, skip_bad=True)
        if hit is None:
            # run 162: walking 120 blocks to a single sheep ended drowned; hoglins in the Nether are the food now
            far = nearest_any(bot, list(raw), 100, skip_bad=True)   # run 181: sheep 70 away, missed at 64
            if far:
                print(f"food: {far[1]} {far[0]:.0f} blocks away, walking there", flush=True)
                try:
                    travel_hunt(bot, far[2][0], far[2][2], want_food=0,
                                budget=min(240, max(60, budget - (time.time() - t0))))
                except Stuck as e:
                    print(f"food: {far[1]} out of reach ({e}), skipping that spot", flush=True)
                    FOOD_BAD.append((far[2][0], far[2][2], time.time() + 900))
            else:
                # runs 160-180: the land round the portal is hunted out and a blaze camp with 0 food ended in
                # 14 min sealed at hp 7: walk out to chunks not visited yet, where animals spawned with the land
                if ROAM[0] >= len(ROAM_DIRS):
                    print("food: no animals within 64 and no roam left, stop", flush=True)
                    break
                dx, dz = ROAM_DIRS[ROAM[0]]
                ROAM[0] += 1
                tx, tz = PORTAL_OW[0] + dx, PORTAL_OW[1] + dz
                print(f"food: none near, roaming to {tx},{tz}", flush=True)
                try:
                    travel_hunt(bot, tx, tz, want_food=want, budget=max(60, budget - (time.time() - t0)))
                except Stuck as e:
                    print(f"food: roam {e}", flush=True)
            continue
        if attack(bot, hit[1]):
            kills += 1
            print(f"{hit[1]} kills {kills} food {total()}", flush=True)
            if kills == 1:
                bot.snap("progress_r8_food_animal")
        else:                                   # out of reach (water, fence): look elsewhere instead of retrying
            FOOD_BAD.append((hit[2][0], hit[2][2], time.time() + 900))
    cook_all(bot)                           # skips safely with no furnace or fuel (raw meat is still food)
    ap.record(bot, "r8_food_overworld", kills=kills, minutes=round((time.time() - t0) / 60, 1),
              cooked={f: bot.count(f) for f in FOODS if bot.count(f)}, wool=bot.count("#minecraft:wool"))


def dimension(bot):
    return bot.cmd(f"data get entity {bot.player} Dimension").split(":")[-1].strip().strip('"')


def kill_count(bot, mob):
    obj = f"k_{mob}"[:16]
    bot.cmd(f"scoreboard objectives add {obj} minecraft.killed:minecraft.{mob}")
    m = re.search(r"has (\d+)", bot.cmd(f"scoreboard players get {bot.player} {obj}"))
    return int(m.group(1)) if m else 0


def wander(bot, r=14):
    p = bot.pos()
    a = random.uniform(0, 2 * math.pi)
    if dimension(bot) == "the_nether":
        # run 210: the walk stopped at the same lava edge 16 times; tunnel through the rock at our height instead
        try:
            nether_tunnel(bot, round(p[0] + r * math.cos(a)), round(p[2] + r * math.sin(a)), y=int(p[1]), max_fail=6)
        except (Stuck, NoTool) as e:
            print(f"wander: {e}", flush=True)
        return
    bot.walk_to(p[0] + r * math.cos(a), p[2] + r * math.sin(a), stop=2, timeout=12)


def retreat(bot, threat, dist=12):
    """Walk straight away from a threat (lava check stays on inside walk_to)."""
    p = bot.pos()
    if threat is None:
        return
    dx, dz = p[0] - threat[0], p[2] - threat[2]
    n = math.hypot(dx, dz) or 1.0
    bot.walk_to(p[0] + dx / n * dist, p[2] + dz / n * dist, stop=1.5, timeout=8)


PASSIVE = ("cow", "pig", "sheep", "chicken")


def attack(bot, mob, timeout=25.0, chase=True):
    """One fight: turn to the mob, walk in, swing when the sword is recharged (0.65 s). Returns True on a kill."""
    k0 = kill_count(bot, mob)
    for s in ("diamond_sword", "iron_sword", "stone_sword", "wooden_sword"):
        if bot.count(s) and bot.hold_item(s):
            break
    t0, last_hit, last_pos = time.time(), 0.0, None
    last_fire = 0.0
    shield, blocking = mob in ("blaze", "wither_skeleton", "enderman", "skeleton") and has_shield(bot), False   # runs 156-184
    y0 = bot.pos()[1]
    nether = dimension(bot) == "the_nether"
    try:
        while time.time() - t0 < timeout:
            bot.ensure_focus()
            if nether and bot.pos()[1] < y0 - (6.5 if mob == "enderman" else 2.5):   # run 208: endermen stand on lower steps
                print(f"attack: dropped {y0 - bot.pos()[1]:.0f} chasing {mob}, stop", flush=True)
                break
            if nether and time.time() - last_fire > 1.0:
                last_fire = time.time()
                if fire_guard(bot):
                    controls.release_all()
                    blocking = False
            if bot.health() < 10 and mob not in PASSIVE and not (mob in ("wither_skeleton", "enderman") and shield) \
                    and (food_count(bot) or not nether):   # run 191: no food = no regen, backing off only drags it out    # low: back away from the mob, then eat if there is food
                controls.release_all()
                if mob == "blaze" and chase and bunker_heal(bot):   # running in the open burned us (runs 142-145)
                    return False
                if chase:
                    retreat(bot, nearest(bot, mob, 24))
                eat(bot, below=20)
                return False
            m = nearest(bot, mob, 24)
            if m is None:
                break
            last_pos = m
            roofed = mob == "enderman" and bot.solid(math.floor(bot.pos()[0]), math.floor(bot.pos()[1]) + 2,
                                                      math.floor(bot.pos()[2]))
            yaw, pitch, dist = bot.angles_to(m[0], m[1] + (0.6 if roofed else 1.6 if mob == "enderman" else 0.7), m[2])
            if nether and dist > 4.5 and mob not in ("blaze", "enderman", "skeleton"):
                break                          # Nether trip: hold the bridge and let it come, never chase it over edges
            if not chase and dist > 4.5:       # from the camp pocket: never walk out after it
                break
            if dist > 6:                       # far: walk there (jumps and digs through what blocks the way)
                controls.key("w", False)
                q0 = bot.pos()
                bot.walk_to(m[0], m[2], stop=3, timeout=4)
                if math.dist(q0, bot.pos()) < 0.5:   # run 213: 17 refusals at one lava edge in a row: give up on it
                    break
                continue
            bot.look(yaw, pitch, tol=4, tries=3)
            controls.key("w", dist > 2.4)
            controls.key("lctrl", dist > 4)
            if dist < 3.2 and time.time() - last_hit >= 0.65:
                if blocking:
                    controls.right(False); blocking = False; time.sleep(0.05)
                controls.left(True); time.sleep(0.03); controls.left(False)
                last_hit = time.time()
            elif shield and not blocking:          # fireballs: shield up between swings (blocks them outright)
                controls.right(True); blocking = True
            time.sleep(0.05)
    finally:
        controls.release_all()
    time.sleep(0.3)
    killed = kill_count(bot, mob) > k0
    if killed:
        collect_drops(bot)
    return killed


def collect_drops(bot, r=10, tries=2):
    """Walk over the meat dropped close by (positions: privileged read standing in for seeing it on screen);
    knockback throws the drop a few blocks past where the mob was last seen. Leather and wool are left."""
    drop_junk(bot, min_free=3)       # run 174: 36 of 36 slots full, a porkchop 1.6 blocks away never picked up
    time.sleep(0.4)
    for _ in range(tries):
        best = None
        for meat in tuple(RAW.values()) + ("blaze_rod", "ender_pearl"):   # run 191: rods were never walked to
            txt = bot.cmd(f"execute as {bot.player} at @s run data get entity @e[type=minecraft:item,sort=nearest,"
                          f"limit=1,distance=..{r},nbt={{Item:{{id:\"minecraft:{meat}\"}}}}] Pos")
            v = [float(x) for x in re.findall(r"(-?[\d.]+)d", txt)]
            if len(v) == 3 and (best is None or math.dist(v, bot.pos()) < math.dist(best, bot.pos())):
                best = v
        if best is None:
            break
        before = sum(bot.count(f) for f in tuple(RAW.values()) + ("blaze_rod", "ender_pearl"))
        if abs(best[1] - bot.pos()[1]) > 1.2:                   # up or down a step: dig/climb the way there
            try:
                tunnel_to(bot, math.floor(best[0]), math.floor(best[1]), math.floor(best[2]), stop=0, max_steps=8)
            except (Stuck, NoTool):
                pass
        bot.walk_to(best[0], best[2], stop=0.3, timeout=14)     # drops in water drift: swim after them
        time.sleep(0.5)
        if math.hypot(best[0] - bot.pos()[0], best[2] - bot.pos()[2]) > 1.2:
            # run 195: a rod 3 blocks off past a brick step, walk_to stopped short twice: dig the way to it
            try:
                tunnel_to(bot, math.floor(best[0]), math.floor(best[1]), math.floor(best[2]), stop=0, max_steps=10)
            except (Stuck, NoTool):
                pass
            time.sleep(0.5)
        print(f"drops: at {best[0]:.0f},{best[2]:.0f} items {before} -> {sum(bot.count(f) for f in tuple(RAW.values()) + ('blaze_rod', 'ender_pearl'))}",
              flush=True)
    eat(bot, below=14)                                          # starving: eat what was just picked up


LOOK_TICK = [0]


def same_level(bot, mob, r=40):
    """PRIVILEGED (stands in for what the screen shows): the closest mob of a type within 2 blocks of our height."""
    txt = bot.cmd(f"execute as {bot.player} at @s as @e[type=minecraft:{mob},distance=..{r}] run data get entity @s Pos")
    p = bot.pos()
    ms = [tuple(float(x) for x in t) for t in re.findall(r"\[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]", txt)]
    ms = [q for q in ms if abs(q[1] - p[1]) <= 2]
    return min(ms, key=lambda q: math.dist(q, p)) if ms else None


def hunt(bot, mob, item, want, budget=1800, shot=None):
    t0, kills, first = time.time(), 0, True
    start = bot.count(item)
    dim0 = dimension(bot)
    while bot.count(item) < want and time.time() - t0 < budget:
        bot.ensure_world()
        if dimension(bot) != dim0:              # died in the Nether: no blaze hunt in the overworld (run 107)
            raise Died(f"left {dim0} while hunting {mob}")
        if food_level(bot) < 12:
            eat(bot)
        if bot.health() < 12 and not any(bot.count(f) for f in FOODS) and mob != "enderman":
            print("weak and no food: stop hunting", flush=True)
            break
        m = nearest(bot, mob, 40)
        if m is None:
            wander(bot)
            continue
        if mob == "enderman":
            # run 209: stairs to endermen on other levels failed 13 times in a row: only go for one on our level
            m = same_level(bot, mob, 40) or m
            if abs(m[1] - bot.pos()[1]) > 2:
                wander(bot)
                continue
        if mob == "enderman" and math.dist(m, bot.pos()) > 4.5:
            # run 203: walking after endermen in the warped forest stopped at every lava edge (and they teleport).
            # The game's own rule: an enderman looked in the eyes comes to you. Look at its head, wait, then fight
            # run 214: three deaths to the endermen it called (0 armor). Wiki tactic: under a 2-high ceiling an
            # enderman (3 tall) cannot reach in; it stands outside and its legs take the hits. Put a roof on first
            x0, y0, z0 = cell(bot)
            if not bot.solid(x0, y0 + 2, z0):
                blk = next((b for b in BRIDGE if bot.count(b) > 0), None)
                if blk:
                    try:
                        place_at(bot, blk, x0, y0 + 2, z0)
                    except Stuck:
                        pass
            yaw, pitch, _ = bot.angles_to(m[0], m[1] + 2.55, m[2])
            bot.look(yaw, pitch, tol=3, tries=3)
            for _ in range(16):
                time.sleep(0.5)
                q = nearest(bot, mob, 40)
                if q is not None and math.dist(q, bot.pos()) < 4.0:
                    break
                # run 219: one look, then 8 s of waiting while it walked off: 18 times "it did not come".
                # The stare only counts while the crosshair is on its eyes, so keep aiming as it moves
                if q is not None:
                    yaw, pitch, _ = bot.angles_to(q[0], q[1] + 2.55, q[2])
                    bot.look(yaw, pitch, tol=1, tries=2)
            q = nearest(bot, mob, 40)
            if q is None or math.dist(q, bot.pos()) >= 4.5:
                LOOK_TICK[0] += 1
                if LOOK_TICK[0] % 3 == 0:
                    print(f"hunt: looked at an enderman {math.dist(m, bot.pos()):.0f} off, it did not come "
                          f"(hp {bot.health():.0f}, pearls {bot.count(item)})", flush=True)
                    dy = m[1] - bot.pos()[1]
                    if abs(dy) > 2:
                        # run 207: it stood 7 blocks below on another level, every round looked and waited.
                        # Dig a staircase to its level first
                        try:
                            tunnel_to(bot, math.floor(m[0]), math.floor(m[1]), math.floor(m[2]), stop=2, max_steps=30)
                        except (Stuck, NoTool) as e:
                            print(f"hunt: stairs to the enderman: {e}", flush=True)
                            wander(bot)
                    elif math.dist(m, bot.pos()) <= 10:   # run 220: "7 off" (7.x) six times, neither branch closed in
                        # run 205: one stood 5 off for minutes (a ledge it would not leave): step in and hit it
                        if attack(bot, mob, timeout=12, chase=True):
                            kills += 1
                            collect_drops(bot)
                            print(f"{mob} kills {kills} {item} {bot.count(item)}", flush=True)
                    elif math.dist(m, bot.pos()) > 6:
                        # no line of sight from here: tunnel most of the way towards it (run 206: tunnel_to made no
                        # progress for 12 rounds at 31 blocks; nether_tunnel is the move that crossed the Nether)
                        p0 = bot.pos()
                        k = max(0.0, (math.dist(m, p0) - 4) / max(1.0, math.dist(m, p0)))
                        tx, tz = round(p0[0] + (m[0] - p0[0]) * k), round(p0[2] + (m[2] - p0[2]) * k)
                        try:
                            nether_tunnel(bot, tx, tz, y=int(m[1]), max_fail=8)
                        except (Stuck, NoTool) as e:
                            print(f"hunt: tunnel to the enderman: {e}", flush=True)
                            wander(bot)
                continue
            if attack(bot, mob, timeout=20, chase=False):
                kills += 1
                collect_drops(bot)
                print(f"{mob} kills {kills} {item} {bot.count(item)}", flush=True)
                if first and shot:
                    bot.snap(shot)
                    first = False
            continue
        if attack(bot, mob):
            kills += 1
            print(f"{mob} kills {kills} {item} {bot.count(item)}", flush=True)
            if first and shot:
                bot.snap(shot)
                first = False
    ap.record(bot, f"r8_hunt_{mob}", kills=kills, item=item, got=bot.count(item) - start, have=bot.count(item),
              minutes=round((time.time() - t0) / 60, 1))
    return bot.count(item)


BRIDGING = True     # the falls came from letting go of sneak while still moving: w is released first now
BRIDGE = ("netherrack", "cobblestone", "cobbled_deepslate", "blackstone", "dirt", "nether_wart_block",
          "warped_wart_block", "crimson_stem", "warped_stem", "crimson_nylium", "warped_nylium", "soul_soil")


def settle_on_support(bot):
    """Standing on the corner of a diagonal block (the cell under us is air): sneak onto that block's centre."""
    x, y, z = cell(bot)
    if bot.solid(x, y - 1, z):
        return True
    p = bot.pos()
    sup = [(x + i, z + j) for i in (-1, 0, 1) for j in (-1, 0, 1) if bot.solid(x + i, y - 1, z + j)]
    if not sup:
        return False
    bx, bz = min(sup, key=lambda c: math.hypot(c[0] + .5 - p[0], c[1] + .5 - p[2]))
    controls.key("lshift", True)
    try:
        bot.walk_to(bx + .5, bz + .5, stop=0.2, timeout=4, dig=False)
    finally:
        controls.key("w", False)
        time.sleep(0.3)
        controls.key("lshift", False)
    x, y, z = cell(bot)
    print(f"settle: onto {bx},{bz} -> {bot.solid(x, y - 1, z)}", flush=True)
    return bot.solid(x, y - 1, z)


def bridge(bot, sx, sz):
    """Open drop or a lava pool ahead: lay a causeway. Sneak to the edge (sneaking never walks off), put a block
    in the next cell's floor (into the lava or the air), or fill a shallow pool at the feet and walk on top of it.
    The step is taken by hand: walk_to refuses any step with lava in sight."""
    if not BRIDGING or bot.is_block(*cell(bot), "nether_portal"):
        return False
    x, y, z = cell(bot)
    nx, nz = x + sx, z + sz
    if any(bot.is_block(nx + i, y + k, nz + j, "lava") for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)):
        print(f"bridge: lava around {nx},{y},{nz}, no", flush=True)
        return False                    # a lava lake: twice dead walking a causeway over one, go round instead
    item = next((b for b in BRIDGE if bot.count(b) > 0), None)
    if item is None:
        return False
    up = 0
    yaw = math.degrees(math.atan2(-sx, sz))
    controls.key("lshift", True)
    try:
        bot.look(yaw, 10.0, tol=6)
        if bot.is_block(nx, y, nz, "lava"):            # lava at the feet: no jump next to it (died there), climb instead
            return False
        elif bot.solid(nx, y - 1, nz):
            return False                                # floor is there: the stop was something else
        else:
            if not bot.solid(x, y - 1, z):              # on the corner of a diagonal block: onto it first
                if not settle_on_support(bot):
                    return False
                return False                            # cell changed: the tunnel loop works out the next step
            # creep to the edge in short taps: the hitbox (0.3 each side) keeps us up until the centre is 0.3 past it;
            # stop 0.05-0.15 past the edge, where the eye sees the side face (a 0.9 s walk fell off three times)
            edge = (x + 1 if sx > 0 else x) if sx else (z + 1 if sz > 0 else z)
            for _ in range(40):
                p = bot.pos()
                past = ((p[0] - edge) * sx) if sx else ((p[2] - edge) * sz)
                if past >= 0.05:
                    break
                controls.tap("w", hold=0.06 if past > -0.3 else 0.15)
                time.sleep(0.12)
            for _ in range(8):                          # too far out (the eye straight over the target): back off
                p = bot.pos()
                if (((p[0] - edge) * sx) if sx else ((p[2] - edge) * sz)) <= 0.25:
                    break
                controls.tap("s", hold=0.08)
                time.sleep(0.12)
            place_at(bot, item, nx, y - 1, nz, prefer=(-sx, 0, -sz))
            if not bot.solid(nx, y - 1, nz):
                print(f"bridge: place failed at {nx},{y - 1},{nz} (pos {bot.pos()})", flush=True)
                return False
        print(f"bridge: {item} at {nx},{y - 1 + up},{nz}", flush=True)
        bot.look(yaw, 10.0, tol=6)
        t0 = time.time()
        controls.key("w", True)
        if up:
            controls.tap("space", hold=0.3)
        while time.time() - t0 < 2.0:
            p = bot.pos()
            if (math.floor(p[0]), math.floor(p[2])) == (nx, nz) and \
                    abs(p[0] - (nx + .5)) < 0.35 and abs(p[2] - (nz + .5)) < 0.35:
                break                                   # well onto the new block, not on its far edge
            time.sleep(0.05)
    except Stuck as e:
        print("bridge:", e, flush=True)
    finally:
        controls.key("w", False)
        time.sleep(0.4)                                 # come to a stop while still sneaking
        controls.key("lshift", False)
    c = cell(bot)
    return (c[0], c[2]) == (nx, nz)


NETHER_Y = 64


def climb_up(bot, n):
    """Dig the block over the head, jump and put a block under the feet: the player's way straight up.
    Lava over or beside the head stops it."""
    item = next((b for b in BRIDGE if bot.count(b) > 0), None)
    if item is None:
        return False
    done = 0
    for _ in range(n):
        x, y, z = cell(bot)
        if any(bot.is_block(x + i, y + k, z + j, "lava") for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (2, 3)):
            break
        try:
            for k in (2,):
                if bot.solid(x, y + k, z):
                    bot.mine(x, y + k, z, collect=False, timeout=8)
            if not pillar_up(bot, 1, item):
                break
        except Stuck as e:
            print("climb_up:", e, flush=True)
            break
        done += 1
    print(f"climb_up: {done} up to {cell(bot)}", flush=True)
    return done > 0


def fire_guard(bot):
    """Blaze fireballs set the ground alight and the player kept standing in it (runs 119, 121: "walked into fire
    while fighting Blaze", 19 hp gone). Burning (Fire ticks: privileged read standing in for the flames on screen):
    punch out fire at the feet and the 8 cells around, as a player does, then eat to heal."""
    r = bot.cmd(f"data get entity {bot.player} Fire")
    m = re.search(r"(-?\d+)s?\s*$", r.strip())
    if not m or int(m.group(1)) <= 0:
        return False
    x, y, z = cell(bot)
    n = 0
    for dy in (0, -1):
        for dx in (0, -1, 1):
            for dz in (0, -1, 1):
                b = (x + dx, y + dy, z + dz)
                for _ in range(3):
                    if not (bot.is_block(*b, "fire") or bot.is_block(*b, "soul_fire")):
                        break
                    yaw, pitch, _d = bot.angles_to(b[0] + 0.5, b[1] + 0.1, b[2] + 0.5)
                    bot.look(yaw, pitch, tol=4, tries=3)
                    controls.left(True); time.sleep(0.05); controls.left(False)
                    time.sleep(0.25)
                    n += 1
    print(f"fire_guard: burning, punched {n} fire hp {bot.health():.0f}", flush=True)
    if bot.health() < 16 and food_count(bot):
        eat(bot, below=20)
    return True


def dig_hole(bot, n=3):
    """Dig straight down n blocks into a 1x1 shaft: a hoglin (1.4 wide) cannot follow, and in a shaft there is
    no edge to be thrown off (run 123: knocked from the 1-block pillar at y 62 down into lava at y 25).
    Stops above air, lava or water."""
    done = 0
    for _ in range(n):
        x, y, z = cell(bot)
        b, below = (x, y - 1, z), (x, y - 2, z)
        if not bot.solid(*b) or not bot.solid(*below) or dangerous_near(bot, *b) or dangerous_near(bot, *below):
            break
        try:
            bot.mine(*b, collect=True, timeout=8)
        except Stuck as e:
            print("dig_hole:", e, flush=True)
            break
        time.sleep(0.5)
        if cell(bot)[1] != y - 1:
            break
        done += 1
    print(f"dig_hole: {done} down to {cell(bot)}", flush=True)
    return done


def ghast_guard(bot):
    """A ghast fireball threw us off a 1-wide bridge over the 30-deep crimson cavern (run 128, "doomed to fall
    by Ghast"). A fireball coming in (privileged entity read standing in for the one seen on screen): stop,
    face it and hold the shield up until it has burst or passed."""
    f = nearest(bot, "fireball", 28) or nearest(bot, "small_fireball", 10)   # ghast shots fly fast: 10 was
    # too late (run 150: shield up 0.2 s, 15 -> 4 health, then killed)   # blaze shots too (run 142 burned
    if f is None or not has_shield(bot):                                    # to death walking to the camp)
        return False
    controls.release_all()
    t0 = time.time()
    try:
        while time.time() - t0 < 4:
            f = nearest(bot, "fireball", 30) or nearest(bot, "small_fireball", 12)
            if f is None:
                b = nearest(bot, "blaze", 16)    # a blaze still in sight shoots again in a moment: keep facing it
                if b is None or time.time() - t0 > 3:
                    break
                f = (b[0], b[1] + 0.7, b[2])
            yaw, pitch, _d = bot.angles_to(*f)
            bot.look(yaw, pitch, tol=8, tries=2)
            controls.right(True)
            time.sleep(0.05)
    finally:
        controls.right(False)
    print(f"ghast_guard: shield up {time.time() - t0:.1f}s hp {bot.health():.0f}", flush=True)
    return True


def bunker_heal(bot):
    """Blazes burned us down from 20 (runs 119-144): with health under 12 and a blaze about, dig a 2-deep shaft,
    cap it with a block over the head (no fireball reaches us), eat and wait to 18 health, then climb out."""
    if bot.health() >= 15 or dimension(bot) != "the_nether":   # run 158: sealed in at 12 -> burned to 0 inside
        return False
    if nearest(bot, "blaze", 24) is None and nearest(bot, "ghast", 48) is None and \
            nearest(bot, "skeleton", 20) is None and not fire_guard(bot):   # run 184: shot from 16 to 2 hp
        return False
    if math.dist(bot.pos(), SPAWN_CELL) < 8:
        # runs 194, 197: the bunker cap filled the spawnpoint cell, the next respawn fell back to the overworld
        return False
    if not food_count(bot) and food_level(bot) < 18:
        # run 190: no food, no regen: 30 min of bunker loops at hp 0.1 by the camp. The spawnpoint is the camp
        # and keep_inventory is on, so fighting on (a death refills health and hunger) beats hiding
        return False
    item = next((b for b in BRIDGE if bot.count(b) > 0), None)
    x0, y0, z0 = cell(bot)
    down = dig_hole(bot, 2)
    if down < 2 or item is None:
        print(f"bunker: no shaft ({down}), hp {bot.health():.0f}", flush=True)
        return False
    x, y, z = cell(bot)
    try:
        place_at(bot, item, x, y + 2, z)
    except Stuck as e:
        print(f"bunker: cap failed: {e}", flush=True)
    print(f"bunker: sealed at {cell(bot)} capped {bot.solid(x, y + 2, z)} hp {bot.health():.0f}", flush=True)
    t0 = time.time()
    while bot.health() < 18 and time.time() - t0 < 90:
        if food_count(bot):
            eat(bot, below=20)
        elif food_level(bot) < 18 and time.time() - t0 > 12:
            break                            # run 180: no food, no regen: 9 x 95 s sealed in at hp 7 for nothing
        time.sleep(2)
    if bot.solid(x, y + 2, z):
        try:
            bot.mine(x, y + 2, z, collect=True, timeout=8)
        except Stuck:
            pass
    climb_up(bot, down)
    print(f"bunker: out at {cell(bot)} hp {bot.health():.0f} after {time.time() - t0:.0f}s", flush=True)
    return True


def hoglin_guard(bot):
    """A hoglin closing in on a 1-wide bridge throws the player off (runs 86, 95, 104). A hoglin cannot climb
    a 2-block pillar: go up two, hit it from above when it is under us, go on once it has left or died."""
    h = nearest(bot, "hoglin", 12)           # 7 left too little time: the pillar failed with it already hitting
    if h is None or abs(h[1] - bot.pos()[1]) > 3:
        return False
    # run 151: a hoglin held at 11-12 behind lava or a wall triggered 30+ guards in a row; once one has not
    # closed in, only react again when it is really near
    if time.time() < HOG_COOL[0] and math.dist(h, bot.pos()) > 6:
        return False
    y0 = cell(bot)[1]
    print(f"hoglin_guard: hoglin at {math.dist(h, bot.pos()):.0f}, hiding", flush=True)
    here = cell(bot)
    HIDES[:] = [h for h in HIDES if time.time() - h[1] < 240]
    again = sum(1 for h in HIDES if math.dist(h[0], here) < 3)
    HIDES.append((here, time.time()))
    # the same hoglin waiting at the top every time (run 143: 6 hides at one spot, 15 min): fight it this time
    down = dig_hole(bot, 3) if again < 2 else 0   # a 1x1 shaft first: pillars got us thrown off (runs 116, 123)
    up = down >= 2                           # no room to dig (cliff edge, run 127): no pillar either, its edge
    shield = has_shield(bot)                 # threw us off twice; stand on the flat behind the shield and hit
    for s in ("diamond_axe", "iron_axe", "stone_axe", "diamond_sword", "iron_sword", "stone_sword"):
        if bot.count(s) and bot.hold_item(s):       # an axe hits a hoglin for 9 against a stone sword's 5
            break
    if not up:
        print(f"hoglin_guard: no hole, fighting{' behind the shield' if shield else ''}", flush=True)
    t0, last, blocking, closest = time.time(), 0.0, False, 99.0
    try:
        while time.time() - t0 < 40:
            h = nearest(bot, "hoglin", 10)
            if h is None:
                break
            yaw, pitch, d = bot.angles_to(h[0], h[1] + 0.6, h[2])
            closest = min(closest, d)
            if shield or d < 4:
                bot.look(yaw, pitch, tol=6, tries=2)
            if d < 3.6 and time.time() - last > 0.65:
                if blocking:
                    controls.right(False); blocking = False; time.sleep(0.05)
                controls.left(True); time.sleep(0.03); controls.left(False)
                last = time.time()
            elif shield and not blocking and time.time() - last > 0.2:
                controls.right(True); blocking = True      # a blocked hoglin hit does no damage and no throw
            time.sleep(0.1)
    finally:
        controls.right(False)
    if closest > 5:
        HOG_COOL[0] = time.time() + 90
    if down:
        climb_up(bot, down)                  # back up the shaft: dig over the head, jump, block under the feet
    for s_ in ("diamond_pickaxe", "iron_pickaxe", "stone_pickaxe"):   # run 151: netherrack timed out with the axe
        if bot.count(s_) and bot.hold_item(s_):
            break
    if food_count(bot) < 8:
        collect_drops(bot, r=8, tries=1)     # a hoglin killed on the way is 2-4 porkchops (run 167: no food left)
    print(f"hoglin_guard: done (was y {y0}, now {cell(bot)[1]})", flush=True)
    return True


def restock_blocks(bot, want=160):
    """Mine the tunnel walls around us and keep the blocks: bridges and climbs eat a stack per crossing."""
    x, y, z = cell(bot)
    got = 0
    for r in (1, 2, 3):                       # run 211: 0 blocks left, the 2-ring held none: look wider and below
        for dx, dz in ((r, 0), (-r, 0), (0, r), (0, -r)):
            for dy in (0, 1, -1):
                b = (x + dx, y + dy, z + dz)
                if sum(bot.count(i) for i in BRIDGE) >= want:
                    return got
                if not bot.solid(*b) or dangerous_near(bot, *b):
                    continue
                if not any(bot.is_block(*b, i) for i in BRIDGE + ("basalt",)):
                    continue
                try:
                    if bot.mine(*b, collect=True, timeout=8):
                        got += 1
                except Stuck:
                    continue
    if got == 0 and sum(bot.count(i) for i in BRIDGE) == 0:
        # run 212: on a lone netherrack post with lava beside it every block near was "dangerous", 13 rounds of 0.
        # With keep_inventory a lava splash costs a respawn; standing still costs the run: take the nearest anyway
        for dx, dz, dy in ((0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 1, 1), (0, -1, 1), (1, 0, 1), (-1, 0, 1)):
            b = (x + dx, y + dy, z + dz)
            if bot.solid(*b) and any(bot.is_block(*b, i) for i in BRIDGE + ("basalt",)):
                try:
                    if bot.mine(*b, collect=True, timeout=8):
                        got += 1
                except (Stuck, NoTool):
                    continue
    print(f"restock: {got} blocks, now {sum(bot.count(i) for i in BRIDGE)}", flush=True)
    return got


def nether_tunnel(bot, tx, tz, y=None, max_fail=40):
    """Dig a 2-high tunnel in a straight line at one height (the standard safe way across the Nether).
    Lava next to the next cell: climb 2 blocks or step aside, then carry on."""
    y = max(y if y is not None else 0, NETHER_Y)    # fixed height, well above the lava sea (y 31): falls climb back
    fails, t0 = 0, time.time()
    run_fails, detour, d0, climb_wait, restock_wait = 0, 0, deaths(bot), 0.0, 0.0
    while True:
        if deaths(bot) > d0 or dimension(bot) != "the_nether":
            raise Died("died or left the Nether in the tunnel")
        x, cy, z = cell(bot)
        portal_tries = locals().get("portal_tries", 0)
        if bot.is_block(x, cy, z, "nether_portal") and portal_tries < 4:   # 4 s in the frame sends us back: step out
            portal_tries += 1
            for ox, oz in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                try:
                    step_cell(bot, ox, 0, oz)
                except Stuck:
                    continue
                if not bot.is_block(*cell(bot), "nether_portal"):
                    break
            continue
        if max(abs(tx - x), abs(tz - z)) <= 1:
            return True
        if bot.health() < 14 and food_count(bot) and nearest_any(bot, HOSTILE, 6) is None:
            eat(bot, below=20)               # run 156: tunnelled on at hp 7 into a wither skeleton
        if sum(bot.count(i) for i in BRIDGE) < 96 and time.time() > restock_wait:   # stock up in tunnels for the open caverns
            restock_blocks(bot)
            restock_wait = time.time() + 30
        dx, dz = tx - x, tz - z
        # west first: south of the portal (x -90..-105, z -190..-215) is an open lava basin that killed us 4 times
        x_axis = abs(dx) >= 0.7 * abs(dz)
        if detour > 0:                   # round a lava lake: go along the other axis for a while
            x_axis = not x_axis
            detour -= 1
        if x_axis:
            sx, sz = (1 if dx > 0 else -1) if dx else 1, 0
        else:
            sx, sz = 0, (1 if dz > 0 else -1) if dz else 1
        dy = 0 if cy == y else (1 if y > cy else -1)
        if dy > 0 and not bot.solid(x + sx, cy, z + sz):
            dy = 0                              # nothing to climb onto: go level, climb at the next wall
        if cy < y - 4 and run_fails >= 2 and time.time() > climb_wait:   # deep below the tunnel height: straight up
            if climb_up(bot, min(6, y - cy)):
                run_fails = 0
                continue
            climb_wait = time.time() + 60      # lava over the head here: dig on sideways for a while
        try:
            if dy == 0 and cy < y - 2 and not bot.solid(x + sx, cy - 1, z + sz):
                # already below the tunnel height: never step down further (that is how we reached the lava sea),
                # lay a block and keep the level instead
                if bridge(bot, sx, sz):
                    run_fails = 0
                    continue
                if sum(bot.count(i) for i in BRIDGE) >= 2:
                    raise Stuck(f"step down refused at {cell(bot)}")
                # no blocks left to keep the level: a step down onto ground within 3 is better than a dead end
                # (step_cell itself refuses an open drop with no floor or water within 3)
                print(f"tunnel: no bridge blocks, stepping down at {cell(bot)}", flush=True)
                if restock_blocks(bot, want=64):
                    continue
            if step_cell(bot, sx, dy, sz) is False:      # walk_to saw a drop or lava and would not go
                if not bridge(bot, sx, sz):
                    raise Stuck(f"drop ahead of {cell(bot)}")
            run_fails = 0
        except NoTool as e:
            # stone pickaxes last ~130 blocks and the tunnel is ~1700: craft more on the spot (logs and stone ride along)
            print("tunnel:", e, "- crafting pickaxes", flush=True)
            ap.ensure_pickaxe(bot, spare=8)
            if not bot.count("stone_pickaxe"):
                raise
            continue
        except Stuck as e:
            m = re.search(r"liquid at \((-?\d+), (-?\d+), (-?\d+)\)", str(e))
            if m:                                # lava broke into the tunnel (run 131 burned in it): back off
                lx, ly, lz = map(int, m.groups())   # out of the flow, then wall it off as a player does
                for _ in range(2):               # always 2 cells back into the dug tunnel first: a sideways
                    try:                         # detour next to a flowing pocket swam in it (run 141)
                        step_cell(bot, -sx, 0, -sz)
                    except Stuck:
                        break
                fire_guard(bot)
                item = next((b for b in BRIDGE if bot.count(b) > 0), None)
                if item and bot.is_block(lx, ly, lz, "lava"):
                    try:
                        place_at(bot, item, lx, ly, lz)
                        print(f"tunnel: plugged lava at {lx},{ly},{lz}: {bot.solid(lx, ly, lz)}", flush=True)
                    except Stuck as e2:
                        print(f"tunnel: lava plug failed: {e2}", flush=True)
                if bot.is_block(lx, ly, lz, "lava") and y < 100:
                    y += 3                       # still open: go over the pocket, not round it
                    print(f"tunnel: lava pocket at {lx},{ly},{lz}, up to y {y}", flush=True)
                    fails += 1
                    continue
            if "drop ahead" not in str(e) and bridge(bot, sx, sz):   # an open drop in the next cell: bridged
                continue
            fails += 1
            run_fails += 1
            print("tunnel:", e, "fail", fails, flush=True)
            if run_fails >= 3 and detour == 0:
                detour, run_fails = 24, 0
                print(f"tunnel: detour along the other axis from {cell(bot)}", flush=True)
                continue
            if fails > max_fail:
                raise
            if fails % 2 and y < 100 and y < cy + 4:
                y += 2                          # go over the lava pocket
            else:
                try:
                    step_cell(bot, sz, 0, sx)   # or step sideways
                except Stuck:
                    y += 2
        if food_level(bot) < 12:
            eat(bot)
        fire_guard(bot)
        ghast_guard(bot)
        bunker_heal(bot)
        hoglin_guard(bot)
        grab_gold(bot)
        archer = nearest(bot, "skeleton", 14)          # soul sand valley archers shot us twice from the bridge
        if archer and abs(archer[1] - bot.pos()[1]) <= 3 and attack(bot, "skeleton", timeout=20):
            print("skeleton kills (tunnel)", flush=True)
        ender = nearest(bot, "enderman", 4) if time.time() > ENDER_COOL[0] else None   # an enderman this close is
        if ender and abs(ender[1] - bot.pos()[1]) <= 2.5:   # an angry one (run 122 was slain without fighting back)
            print(f"enderman close, hp {bot.health():.0f}", flush=True)
            # run 175: chasing it off the tunnel edge dropped us 6 into lava: it comes to us, never follow
            if attack(bot, "enderman", timeout=20, chase=False):
                print("enderman kills (tunnel)", flush=True)
            else:                                # out of reach under the floor: dig on (run 140 looped 10 min)
                ENDER_COOL[0] = time.time() + 45
        if defend(bot, r=5):                # only what comes into the tunnel: chasing a hoglin took us down to y 26
            continue
        if time.time() - t0 > 30:
            t0 = time.time()
            print(f"tunnel at {cell(bot)} to {tx},{tz}", flush=True)


def in_biome(bot, biome):
    """Biome under the feet (privileged read; the F3 screen shows the same)."""
    return "passed" in bot.cmd(f"execute as {bot.player} at @s if biome ~ ~ ~ minecraft:{biome}")


def surface_up(bot, max_up=24):
    """Dig a staircase up until the head is in open air (out of the netherrack)."""
    for _ in range(max_up):
        x, y, z = cell(bot)
        if not any(bot.solid(x, y + k, z) for k in range(2, 5)):
            return True
        try:
            step_cell(bot, 1, 1, 0)
        except Stuck:
            step_cell(bot, 0, 1, 1)
    return False


PORTAL_OW = (-519, -465)          # overworld frame interior x -520..-519, y 66..68, z -465
PORTAL_NE = (-66, 49, -75)        # where the Nether side put us


def food_count(bot):
    return sum(bot.count(f) for f in FOODS) + sum(bot.count(r) for r in RAW.values())


COOK_FAILED = [0]


def cook_all(bot):
    if COOK_FAILED[0] >= 2:               # the furnace keeps failing: eat the meat raw instead
        return
    fuel = next((f for f in ("coal", "oak_log", "birch_log", "spruce_log", "oak_planks") if bot.count(f)), None)
    if not fuel or not bot.count("furnace"):
        return
    for r in RAW.values():
        if bot.count(r):
            drop_junk(bot)
            try:
                where = place_near(bot, "furnace")
            except Stuck as e:
                print("cook: furnace not placed:", e, flush=True)
                COOK_FAILED[0] += 1
                return
            try:
                smelt(bot, where, r, fuel, bot.count(r), "cooked_" + r)
            except Stuck as e:                 # cooking is optional: raw meat is still food
                print("cook:", e, flush=True)
                COOK_FAILED[0] += 1
            finally:
                pick_up_block(bot, where, tool="stone_pickaxe")


class Died(Exception):
    pass


HOSTILE = ("blaze", "wither_skeleton", "magma_cube", "zombie", "husk", "drowned", "skeleton", "stray", "bogged", "spider", "cave_spider", "witch",
           "creeper", "zombie_villager", "pillager", "hoglin", "zoglin", "piglin_brute", "piglin")


def deaths(bot):
    bot.cmd("scoreboard objectives add deaths deathCount")
    m = re.search(r"has (\d+)", bot.cmd(f"scoreboard players get {bot.player} deaths"))
    return int(m.group(1)) if m else 0


DIAMONDS = False   # dragon first: diamonds are not on the critical path
DEFEND_COOL = [0.0]
DEFEND_BAD = []


def defend(bot, r=14):
    """A hostile mob close by on a trip: walk away from a creeper, fight anything else (archers keep shooting
    a player who walks on). Mob positions are a privileged read standing in for what the screen shows."""
    mobs = HOSTILE
    x, y, z = cell(bot)
    if dimension(bot) != "the_nether" and is_night(bot) is False and not ap.roofed(bot, x, y, z):
        mobs = tuple(m for m in HOSTILE if m != "spider")   # spiders in daylight leave a player alone unless hit
    hit = nearest_any(bot, mobs, r)
    if hit is None:
        return False
    d, mob, q = hit
    if abs(q[1] - y) >= 2 and math.hypot(q[0] - x, q[2] - z) < 3:   # under the floor / above the roof: no path
        return False
    if dimension(bot) == "the_nether" and q[1] < y - 1.5:   # below the bridge or ledge: going after it is a fall
        return False
    if any(math.dist(q, b[:3]) < 3 and time.time() < b[3] for b in DEFEND_BAD):   # this one could not be hit
        return False
    if d > 2.5 and time.time() < DEFEND_COOL[0]:  # the last fight was out of reach (cave below, wall): go on
        return False
    armed = any(bot.count(s) for s in ("stone_sword", "iron_sword", "diamond_sword"))
    if d > 5 and (mob == "creeper" or not armed):   # it blows up / hurts only up close: keep going, watch it
        return False
    print(f"defend: {mob} at {d:.0f} hp {bot.health():.0f}{'' if armed else ' (no sword: back off)'}", flush=True)
    # run 156: hp 7 with a wither skeleton at 1: backing off in a 1-wide tunnel died; fight behind the shield
    if mob == "creeper" or not armed or (bot.health() < 8 and not (mob == "wither_skeleton" and has_shield(bot))):
        retreat(bot, q, dist=16)
    elif attack(bot, mob, timeout=20):
        print(f"{mob} kills (defend)", flush=True)
    else:
        print(f"defend: {mob} out of reach, ignoring far mobs for 60 s", flush=True)
        DEFEND_COOL[0] = time.time() + 60
        DEFEND_BAD.append((q[0], q[1], q[2], time.time() + 120))   # stuck in a hole or behind glass: leave it
        del DEFEND_BAD[:-8]
    return True


def day_tick(bot):
    m = re.search(r"at (\d+) tick", bot.cmd("time query day"))
    return int(m.group(1)) % 24000 if m else 6000


def is_night(bot):
    return 12800 <= day_tick(bot) <= 23200


BLOCKS = ("dirt", "cobblestone", "andesite", "diorite", "granite", "cobbled_deepslate")


def night_guard(bot, force=False):
    """Without armour a night on the surface is deadly (three deaths in two minutes): dig three blocks down,
    close the hole over the head and wait for morning, the usual first-night shelter. Overworld only."""
    if not force and (dimension(bot) != "overworld" or not is_night(bot) or bot.strength()["armor"] >= 10):
        return False
    x, y, z = cell(bot)
    if ap.roofed(bot, x, y, z):
        return False                          # already under a roof (cave): the caller climbs out first
    for k in (1, 2, 3, 4):
        if dangerous_near(bot, x, y - k, z) or not bot.solid(x, y - k, z):
            print(f"shelter: not here ({x},{y - k},{z} unsafe), walking to dry land", flush=True)
            if not ap.walk_to_dry(bot):         # swamp: a few blocks over is still water, go to dry ground
                wander(bot, 12)
            return True                       # the caller loops and tries again from the new spot
    print(f"shelter: night (tick {day_tick(bot)}), digging in at {x},{y},{z}", flush=True)
    controls.release_all()
    bot.bare_hand_ok = True                   # stone under the dirt: slow by hand, but a shelter matters more
    try:
        for k in (1, 2, 3):
            bot.mine(x, y - k, z, timeout=25)
            time.sleep(0.6)
    finally:
        bot.bare_hand_ok = False
    fy = cell(bot)[1]                          # feet now at the bottom of the shaft (a dig may have failed)
    # Side pocket: dig two cells into a wall at the bottom and step in. Its ceiling is untouched ground, so
    # only the shaft side needs closing, with two blocks stacked on the shaft floor (placing on top of a
    # floor block is the placement that works reliably; aiming at a wall face for a roof kept failing).
    d0 = deaths(bot)
    pocket = None
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        px, pz = x + dx, z + dz
        if all(bot.solid(px, fy + k, pz) for k in (-1, 0, 1, 2)) and not dangerous_near(bot, px, fy, pz) \
                and not dangerous_near(bot, px, fy + 1, pz):
            pocket = (px, pz, dx, dz)
            break
    sealed = False
    if pocket:
        px, pz, dx, dz = pocket
        bot.bare_hand_ok = True
        try:
            bot.mine(px, fy + 1, pz, collect=False, timeout=25)
            bot.mine(px, fy, pz, collect=False, timeout=25)
        finally:
            bot.bare_hand_ok = False
        for _ in range(3):              # step into the pocket: walk_to alone left us standing in the shaft
            c = cell(bot)
            if (c[0], c[2]) == (px, pz):
                break
            bot.look_at(px + .5, fy + 1.0, pz + .5)
            controls.key("w", True)
            time.sleep(0.45)
            controls.key("w", False)
            time.sleep(0.3)
        print(f"shelter: in pocket {cell(bot)} (pocket {px},{fy},{pz})", flush=True)
        # seal the shaft from its lowest open cell up to head height, using where we really stand now
        py = cell(bot)[1]
        low = py
        while low > fy - 2 and not bot.solid(x, low - 1, z):
            low -= 1
        for yy in range(low, py + 2):
            if bot.solid(x, yy, z):
                continue
            item = next((i for i in BLOCKS if bot.count(i)), None)
            if item is None:
                print("shelter: out of blocks", flush=True)
                break
            got = None
            if bot.solid(x - dx, yy, z - dz) and bot.hold_item(item):
                # look level through the opening at the far wall of the shaft: the ray hits that wall's inner
                # face and the block lands in the shaft cell (looking down at the shaft floor hit our own floor)
                bot.look_at(x + .5 - dx * 0.52, yy + .5, z + .5 - dz * 0.52)
                n0 = bot.count(item)
                bot.use()
                time.sleep(0.5)
                got = (x, yy, z) if bot.solid(x, yy, z) else ("used, elsewhere" if bot.count(item) < n0 else None)
            if not bot.solid(x, yy, z):
                try:
                    got = bot.place(item, x, yy, z)
                except Stuck as e:
                    got = f"stuck: {e}"
            print(f"shelter: place {item} at {x},{yy},{z} -> {got}", flush=True)
        sealed = all(bot.solid(x, yy, z) for yy in (py, py + 1))
    print(f"shelter: {'sealed in a side pocket' if sealed else 'NOT sealed'} "
          f"(pocket {pocket}, blocks {sum(bot.count(i) for i in BLOCKS)}); waiting for morning", flush=True)
    while is_night(bot):
        if deaths(bot) > d0:
            raise Died("died in the shelter")
        time.sleep(5)
    print(f"shelter: morning (tick {day_tick(bot)}), climbing out", flush=True)
    ap.escape_up(bot)                          # straight up through the pocket roof (bare hands if needed)
    return True


def travel_hunt(bot, x, z, want_food=8, leg=24, budget=1200):
    """Walk to (x, z) in legs; on the way hunt animals that come within 32 blocks until we carry enough food."""
    stuck, misses, no_hunt_until = 0, 0, 0.0
    t_start = time.time()
    d0 = deaths(bot)
    dim0 = dimension(bot)
    while True:
        bot.ensure_world()
        if deaths(bot) > d0:                  # an empty inventory after a death is not a broken pickaxe
            raise Died("died on the way")
        if dimension(bot) != dim0:            # stepped through a portal on the way (a pit climb by the frame did it)
            print(f"travel: now in {dimension(bot)}, stop walking to {x},{z}", flush=True)
            return dimension(bot) == "the_nether"
        if food_level(bot) < 17:
            eat(bot, below=19)
        if night_guard(bot):
            continue
        if defend(bot):
            continue
        if food_count(bot) < want_food and time.time() > no_hunt_until:
            hit = nearest_any(bot, list(RAW), 32)
            if hit:
                if attack(bot, hit[1]):
                    print(f"{hit[1]} kills, food {food_count(bot)}", flush=True)
                    misses = 0
                else:
                    misses += 1
                    if misses >= 3:          # an animal behind water or a fence: walk on, hunt again later
                        print("travel: animals out of reach, walking on", flush=True)
                        no_hunt_until, misses = time.time() + 90, 0
                continue
        if sum(bot.count(r) for r in RAW.values()) >= 4:
            cook_all(bot)
        p = bot.pos()
        d = math.hypot(x - p[0], z - p[2])
        if d < 3:
            return True
        k = min(1.0, leg / d)
        bot.walk_to(p[0] + (x - p[0]) * k, p[2] + (z - p[2]) * k, stop=1.5, timeout=25)
        q = bot.pos()
        stuck = stuck + 1 if math.hypot(q[0] - p[0], q[2] - p[2]) < 3 else 0
        near_frame = math.hypot(cell(bot)[0] - PORTAL_OW[0], cell(bot)[2] - PORTAL_OW[1]) < 5
        if not near_frame and dimension(bot) != "the_nether" and ap.in_pit(bot, *cell(bot)) and \
                not ap.roofed(bot, *cell(bot)):   # by the frame the old pillars look like a pit (run 139 looped)
            print("travel: in a pit, climbing out", flush=True)       # an open shaft: walking cannot leave it
            if ap.climb_out_of_pit(bot):
                continue
            if climb_up(bot, 12):                 # run 125: 12 deep with no step anywhere, looped 30 min
                continue
        if time.time() - t_start > budget:
            raise Stuck(f"travel to {x},{z}: over {budget} s")
        if underground(bot) and dimension(bot) != "the_nether":   # fell into a cave: travel on the surface
            print("travel: stuck under a roof, stairs up", flush=True)
            if surface(bot):
                stuck = 0
                continue
        if stuck >= 2:
            a = math.atan2(z - q[2], x - q[0]) + (math.pi / 2 if stuck % 2 else -math.pi / 2)
            bot.walk_to(q[0] + 12 * math.cos(a), q[2] + 12 * math.sin(a), stop=2, timeout=20)
        print(f"travel {cell(bot)} left {int(d)} hp {bot.health():.0f} food {food_count(bot)}", flush=True)


def underground(bot, need=4, top=30):
    """Really below ground: several solid blocks overhead. A thin overhang or a ledge on the path is not a cave
    (walking under one and climbing out again looped)."""
    x, y, z = cell(bot)
    n = 0
    for k in range(2, top):
        if bot.solid(x, y + k, z) and not bot.is_block(x, y + k, z, "#minecraft:leaves") \
                and not bot.is_block(x, y + k, z, "#minecraft:logs"):
            n += 1
            if n >= need:
                return True
    return False

def surface(bot):
    """Up out of a mine shaft or cave until the sky is open above. Pillaring straight up (clear two cells over the
    head, jump, place a block under the feet) is tried first: the stair step kept walking sideways and down."""
    if ap.escape_up(bot, max_up=80):
        return True
    was = getattr(bot, "bare_hand_ok", False)
    bot.bare_hand_ok = True              # no pickaxe and no blocks: a staircase by hand is slow but gets out
    try:
        for _ in range(80):
            x, y, z = cell(bot)
            if not any(bot.solid(x, y + k, z) for k in range(2, 40)):
                return True
            for dx, dz in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                try:
                    step_cell(bot, dx, 1, dz)
                    break
                except (Stuck, NoTool) as e:
                    print("surface:", e, flush=True)
            else:                           # all four stair steps blocked (water, lava): climb straight up instead
                if not climb_one(bot):
                    return False
        return False
    finally:
        bot.bare_hand_ok = was


def climb_one(bot):
    """One block straight up: clear the block over the head, then jump and place a block under the feet."""
    x, y, z = cell(bot)
    if bot.solid(x, y + 2, z):
        try:
            bot.mine(x, y + 2, z)
        except Exception as e:
            print("climb: cannot clear above:", e, flush=True)
            return False
    item = next((i for i in ("cobblestone", "dirt", "andesite", "diorite", "granite", "cobbled_deepslate", "gravel", "sand")
                 if bot.count(i)), None)
    if item is None:
        print("climb: no block to stand on", flush=True)
        return False
    ok = pillar_up(bot, 1, item=item)
    print(f"climb: up one with {item} -> {cell(bot)}", flush=True)
    return ok


def relight_portal(bot):
    """Run 164: the frame stood but the portal inside was gone (5 attempts walked into an empty frame). Flint
    and steel (gravel until a flint drops, 1 iron) on the bottom obsidian, as a player relights it."""
    print("portal: the frame is empty, relighting", flush=True)
    if not bot.count("flint_and_steel"):
        if bot.count("iron_ingot") < 1:
            raise Stuck("no iron for a flint and steel")
        ap.get_flint(bot, budget=600)
        if not bot.count("flint"):
            raise Stuck("no flint")
        ap.with_table(bot, [("부싯돌과 부시", "flint_and_steel", 1)])
        if not bot.count("flint_and_steel"):
            raise Stuck("flint and steel not crafted")
    x0, z0 = PORTAL_OW[0] - 1, PORTAL_OW[1]
    use_on(bot, "flint_and_steel", x0, 65, z0, aim_y=1.0)
    time.sleep(1.0)
    lit = bot.is_block(x0, 66, z0, "nether_portal")
    ap.record(bot, "r10_portal_relit", lit=lit)
    print(f"portal: relit -> {lit}", flush=True)
    return lit


def enter_portal_overworld(bot):
    if dimension(bot) == "the_nether":          # the respawn point is by the frame: an escape walk can go through
        return True
    d0 = deaths(bot)
    fails = 0
    x, y, z = cell(bot)
    if math.hypot(x - PORTAL_OW[0], z - PORTAL_OW[1]) < 6:
        # runs 151-154: the floor in front of the frame was dug to y 62, every attempt ended on "no block to step
        # up onto" with pillagers shooting into the pit: fill the two cells in front back up to y 65
        filled = 0
        for fy in range(62, 66):
            for fx in (PORTAL_OW[0] - 2, PORTAL_OW[0] - 1, PORTAL_OW[0], PORTAL_OW[0] + 1):   # run 186: -518 too
                fz = PORTAL_OW[1] + 1
                if bot.solid(fx, fy, fz) or (fx, fy, fz) == cell(bot) or (fx, fy - 1, fz) == cell(bot):
                    continue
                try:
                    blk = next((b for b in ("cobblestone", "netherrack", "dirt", "cobbled_deepslate") if bot.count(b)), None)
                    if blk and place_at(bot, blk, fx, fy, fz):
                        filled += 1
                except Stuck:
                    pass
        if filled:
            print(f"portal: filled {filled} floor cells in front of the frame", flush=True)
        if cell(bot)[1] != 66 or cell(bot)[2] != PORTAL_OW[1] + 1:
            try:                                 # run 187: onto the filled floor right in front of the frame
                tunnel_to(bot, PORTAL_OW[0], 66, PORTAL_OW[1] + 1, stop=0, max_steps=10)
            except (Stuck, NoTool) as e:
                print(f"portal: onto the floor: {e}", flush=True)
    x, y, z = cell(bot)
    if y < 66 and math.hypot(x - PORTAL_OW[0], z - PORTAL_OW[1]) < 6:
        # under the frame's floor in an old pit (run 147: 3 attempts on "unbreakable block" in 1 min): up first
        if z == PORTAL_OW[1] or z == PORTAL_OW[1] - 1:
            try:
                step_cell(bot, 0, 0, 1)          # out from under the obsidian
            except Stuck:
                pass
        climb_up(bot, 66 - cell(bot)[1])
    # run 168: the Nether portal now links to a second overworld frame (-523..-522, y 63..65, z -617); coming
    # out there, step straight back in instead of walking 150 blocks to the first frame
    near = bot.find("nether_portal", radius=5, dy=(-2, 3))
    if near:
        q = near[0]
        print(f"portal: a lit frame right here at {q}, stepping in", flush=True)
        try:
            tunnel_to(bot, q[0], q[1], q[2], stop=0, max_steps=8)
        except (Stuck, NoTool) as e:
            print(f"portal: {e}", flush=True)
            bot.walk_to(q[0] + 0.5, q[2] + 0.5, stop=0.2, timeout=6, dig=False)
        for _ in range(8):
            if dimension(bot) == "the_nether":
                return True
            time.sleep(1)
    x, y, z = cell(bot)
    if not bot.is_block(PORTAL_OW[0] - 1, 66, PORTAL_OW[1], "nether_portal") and \
            not bot.is_block(PORTAL_OW[0], 67, PORTAL_OW[1], "nether_portal"):
        # run 165: lit from the pit at y 60 the click missed: only from the floor in front of the frame
        if y == 66 and z == PORTAL_OW[1] + 1 and x in (PORTAL_OW[0] - 1, PORTAL_OW[0]):
            relight_portal(bot)
        elif not bot.count("flint_and_steel"):
            relight_portal(bot)              # gets the flint and steel; the click itself may miss, next attempt
    x, y, z = cell(bot)
    if y == 66 and z == PORTAL_OW[1] + 1 and x in (PORTAL_OW[0] - 1, PORTAL_OW[0]):
        # right in front of the frame on our own pillar (the ground there is dug away to y 62): step straight in
        bot.look(180.0, 0.0, tol=6)
        controls.key("w", True); time.sleep(0.8); controls.key("w", False)
        for _ in range(10):
            if dimension(bot) == "the_nether":
                return True
            time.sleep(1)
    for _ in range(6):                           # on an old pillar by the frame (runs 131, 139): dig it away
        x, y, z = cell(bot)
        if y <= 66 or math.hypot(x - PORTAL_OW[0], z - PORTAL_OW[1]) > 4 or bot.is_block(x, y - 1, z, "obsidian") \
                or not bot.solid(x, y - 1, z):
            break
        try:
            bot.mine(x, y - 1, z, collect=False, timeout=8)
        except Stuck:
            break
        time.sleep(0.5)
    while True:
        try:
            drop_junk(bot)
            ap.ensure_pickaxe(bot, spare=3)
            if dimension(bot) == "the_nether":
                return True
            if travel_hunt(bot, *PORTAL_OW):
                break
            if dimension(bot) == "the_nether":
                return True
        except NoTool as e:
            if deaths(bot) > d0:
                raise Died("died on the way to the portal")
            fails += 1
            if fails > 20:                     # the same failure over and over is not a worn-out pickaxe
                raise
            print(f"pickaxe broke, crafting a new one ({e})", flush=True)
            time.sleep(1)
    if dimension(bot) == "the_nether":                 # already through (the walk ended in the frame)
        return True
    while bot.health() < 16 and food_count(bot):      # go through only with health to spare
        eat(bot, below=20)
        time.sleep(10)
    # in front of the frame first: from the side a straight dig hits the obsidian (a stone pickaxe cannot break it)
    bot.walk_to(-519.5, -463.5, stop=0.4, timeout=6, dig=False)
    tunnel_to(bot, -520, 66, -464, stop=0, max_steps=12)
    if False and not getattr(bot, "_spawn_at_portal", False):   # run 198: it moved the Nether camp spawn back here
        # a death on the dragon path sent us 600 blocks back to the forest each time: respawn by the portal
        x, y, z = cell(bot)
        r = bot.cmd(f"spawnpoint {bot.player} {x} {y} {z}")
        ap.record(bot, "deviation_spawnpoint_portal", at=[x, y, z], result=r,
                  note="spawnpoint set beside the overworld portal (bed equivalent) to cut the walk back after a death")
        bot._spawn_at_portal = True
    if not bot.is_block(PORTAL_OW[0] - 1, 66, PORTAL_OW[1], "nether_portal") and cell(bot)[1] == 66:
        relight_portal(bot)                 # run 166: here, on the floor in front of the frame
    for k in range(20):                 # stand inside the portal plane (z -465); step back in if pushed out
        if k % 5 == 0:
            p = bot.pos()
            if not bot.is_block(math.floor(p[0]), math.floor(p[1]), math.floor(p[2]), "nether_portal"):
                bot.walk_to(-519.5, -464.5, stop=0.2, timeout=6, dig=False)
        time.sleep(1)
        if dimension(bot) == "the_nether":
            return True
    return False


def stone_tools(bot):
    """Start over with nothing: logs -> planks, sticks, table -> wooden pickaxe -> stone -> stone sword, pickaxes.
    The furnace comes later (round_iron makes one from the cobblestone mined on the way)."""
    def wooden():
        if bot.count("wooden_pickaxe"):
            return
        need = 3 + (0 if bot.count("crafting_table") else 4) + (0 if bot.count("stick") >= 2 else 2)
        have = bot.count("#minecraft:planks") + 4 * bot.count("#minecraft:logs")
        if have < need:
            ap.get_logs(bot, bot.count("#minecraft:logs") + (need - have + 3) // 4)
        for _ in range(6):               # one craft call may make a single batch: repeat until the logs are planks
            if not bot.count("#minecraft:logs") or bot.count("#minecraft:planks") >= need:
                break
            bot.craft("판자", "#minecraft:planks", 4 * bot.count("#minecraft:logs"))
        if bot.count("stick") < 2:
            bot.craft("막대기", "stick", 4)      # table 4 + pickaxe 3 + sticks 2 planks: 3 logs are enough
        ap.with_table(bot, [("나무 곡괭이", "wooden_pickaxe", 1)])
        if not bot.count("wooden_pickaxe"):
            raise Stuck("wooden pickaxe not crafted")

    for k in range(6):                  # water or a broken pickaxe stops the dig: fix that here, not far away
        stone = bot.count("cobblestone") + bot.count("cobbled_deepslate")
        if stone >= 10:
            break
        wooden()
        try:
            ap.dig_stone(bot, 10)
        except (Stuck, NoTool) as e:
            print("dig stopped:", e, flush=True)
            x, y, z = cell(bot)
            if ap.roofed(bot, x, y, z):       # underground: walking off through flooded caves drowned us; climb up
                print("dig: surfacing before moving on", flush=True)
                if not surface(bot):
                    ap.escape_up(bot)
            elif ap.in_pit(bot, x, y, z):
                ap.climb_out_of_pit(bot)
            p = cell(bot)                     # a new shaft a few blocks away, still in the same forest
            a = random.uniform(0, 2 * math.pi)
            bot.walk_to(p[0] + 8 * math.cos(a) + .5, p[2] + 8 * math.sin(a) + .5, stop=1.5, timeout=20)
    if bot.count("stick") < 3:
        ap.need_sticks(bot, 3)
    ap.with_table(bot, [("돌 검", "stone_sword", 1), ("돌 곡괭이", "stone_pickaxe", 2)])
    if not bot.count("stone_pickaxe"):
        raise Stuck(f"stone pickaxe not crafted (cobblestone {bot.count('cobblestone')}, sticks {bot.count('stick')})")


def dry_mine_site(bot, radius=120):
    """A place to mine with no water or lava underground (privileged block sample: 3x3 columns, y -20 to 55),
    nearest first among a ring of candidates around us. The forest of rounds 1-3 is riddled with flooded caves."""
    p = cell(bot)
    best = None
    for r in (30, 60, 90, radius):
        for k in range(8):
            a = k * math.pi / 4
            x, z = int(p[0] + r * math.cos(a)), int(p[2] + r * math.sin(a))
            if "passed" not in bot.cmd(f"execute if loaded {x} 0 {z}"):
                continue
            wet = 0
            for dx in (-8, 0, 8):
                for dz in (-8, 0, 8):
                    for y in (-20, -5, 10, 25, 40, 55, 59, 62):
                        if bot.is_block(x + dx, y, z + dz, "water") or bot.is_block(x + dx, y, z + dz, "lava"):
                            wet += 1
            if wet == 0:
                return (x, z)
            if best is None or wet < best[0]:
                best = (wet, x, z)
    return best[1:] if best else None


GEAR = ("diamond_sword", "diamond_chestplate", "diamond_leggings", "iron_helmet", "iron_boots", "iron_chestplate",
        "iron_leggings", "iron_sword")


def gold_boots(bot):
    """One piece of gold armor keeps piglins neutral: 4 raw gold -> 4 ingots -> golden boots, worn in place of the
    iron ones (right click with armor in hand swaps the worn piece, as a player does)."""
    ap.mine_ores(bot, ["gold_ore", "deepslate_gold_ore"], 4, "raw_gold", budget=2400, y_band=(-60, 30))
    if bot.count("raw_gold") < 4:
        raise Stuck(f"only {bot.count('raw_gold')} raw gold")
    fuel = "coal" if bot.count("coal") >= 1 else next(
        (f for f in ("oak_log", "birch_log", "spruce_log", "oak_planks") if bot.count(f)), None)
    if fuel is None:
        ap.mine_ores(bot, ["coal_ore", "deepslate_coal_ore"], 2, "coal", budget=900, y_band=(5, 60))
        fuel = "coal"
    if bot.count("furnace") == 0:
        ap.with_table(bot, [("화로", "furnace", 1)])
    where = place_near(bot, "furnace")
    try:
        smelt(bot, where, "raw_gold", fuel, bot.count("raw_gold"), "gold_ingot")
    finally:
        pick_up_block(bot, where, tool="stone_pickaxe" if bot.count("stone_pickaxe") else "iron_pickaxe")
    ap.with_table(bot, [("금 부츠", "golden_boots", 1)])
    ap.equip_armor(bot, ["golden_boots"])
    time.sleep(0.3)
    bot.snap("progress_r9_gold_boots")


def recover_drops(bot, x, y, z):
    """Dig to the death spot and walk over the dropped items (they last 5 minutes once the chunk is loaded)."""
    t0 = time.time()
    tunnel_to(bot, x, y, z, stop=1, max_steps=80)
    for dx, dz in ((0, 0), (2, 0), (0, 2), (-2, 0), (0, -2), (2, 2), (-2, -2), (2, -2), (-2, 2), (0, 0)):
        if bot.count("diamond_sword") and bot.count("diamond_chestplate"):
            break
        try:
            tunnel_to(bot, x + dx, y, z + dz, stop=0, max_steps=8)
        except Stuck as e:
            print("recover:", e, flush=True)
        time.sleep(0.5)
    ap.equip_armor(bot, ["diamond_chestplate", "diamond_leggings", "iron_helmet", "iron_boots"])
    got = {g: bot.count(g) for g in GEAR if bot.count(g)}
    ap.record(bot, "r8_recover", seconds=round(time.time() - t0), got=got, armor_after=bot.strength()["armor"])
    return got


def locate(bot, kind, what):
    """PRIVILEGED: /locate from the player's spot stands in for a map or a guide (labelled in the records)."""
    txt = bot.cmd(f"execute at {bot.player} run locate {kind} {what}")
    m = re.search(r"\[(-?\d+), (-?\d+|~), (-?\d+)\]", txt)
    if not m:
        return None
    y = None if m.group(2) == "~" else int(m.group(2))
    return int(m.group(1)), y, int(m.group(3))


def nether_go(bot, x, z, y=None):
    """Tunnel across the Nether, eating and fighting on the way."""
    for _ in range(6):
        try:
            return nether_tunnel(bot, x, z, y=y)
        except Stuck as e:
            print("nether_go:", e, flush=True)
            defend(bot)
            wander(bot, 8)
    raise Stuck(f"could not reach {x},{z}")


STOCK_OK = ("netherrack", "stone", "dirt", "grass_block", "cobblestone", "coarse_dirt", "rooted_dirt")


def stockpile(bot, want=192, budget=300):
    """Before the long crossing: dig a straight 1x2 tunnel into solid netherrack and keep every block.
    Open caverns ate a stack per crossing and a bridge end with no blocks left is a dead end."""
    t0 = time.time()
    have = lambda: sum(bot.count(i) for i in BRIDGE)
    start = have()
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    while have() < want and time.time() - t0 < budget:
        x, y, z = cell(bot)
        if bot.is_block(x, y, z, "nether_portal"):
            step_cell(bot, 0, 0, -1)
            continue
        ok = [d for d in dirs if all(any(bot.is_block(x + d[0], y + k, z + d[1], m) for m in STOCK_OK)
                                     and not dangerous_near(bot, x + d[0], y + k, z + d[1]) for k in (0, 1))
              and bot.solid(x + d[0], y - 1, z + d[1])]
        if not ok:
            ok = [d for d in dirs if bot.solid(x + d[0], y - 1, z + d[1])
                  and not any(dangerous_near(bot, x + d[0], y + k, z + d[1]) for k in (0, 1))]
            if not ok:
                break
        dx, dz = ok[0]
        try:
            for k in (1, 0):
                if bot.solid(x + dx, y + k, z + dz):
                    bot.mine(x + dx, y + k, z + dz, collect=True, timeout=8)
            step_cell(bot, dx, 0, dz)
        except NoTool:
            ap.ensure_pickaxe(bot, spare=8)
        except Stuck as e:
            print("stockpile:", e, flush=True)
            dirs = dirs[1:] + dirs[:1]
    print(f"stockpile: {start} -> {have()} blocks in {time.time() - t0:.0f}s", flush=True)
    return have()


ROUTE_ROCK = [(-64, 45, -72), (-66, 45, -90), (-69, 45, -90), (-69, 45, -105), (-75, 45, -105), (-75, 45, -126), (-75, 45, -147), (-75, 45, -168), (-60, 45, -168), (-60, 45, -180), (-45, 45, -180), (-45, 45, -192), (-42, 45, -192), (-42, 45, -195), (-39, 45, -195), (-39, 45, -204), (-30, 45, -204), (-30, 45, -216), (-39, 45, -216), (-39, 45, -222), (-42, 45, -222), (-42, 45, -234), (-45, 45, -234), (-45, 45, -255), (-48, 45, -255), (-48, 45, -261), (-52, 45, -261), (-52, 45, -292), (-72, 45, -292), (-72, 45, -296), (-80, 45, -296), (-80, 45, -304), (-104, 45, -298), (-130, 45, -298), (-130, 45, -320), (-128, 45, -320), (-154, 45, -320), (-179, 45, -320), (-204, 45, -320), (-229, 45, -320), (-254, 45, -320), (-279, 45, -320), (-304, 45, -320), (-304, 45, -328), (-312, 45, -328), (-312, 45, -336), (-340, 45, -336), (-340, 45, -350), (-364, 45, -350), (-364, 45, -368), (-376, 45, -368), (-408, 45, -368), (-408, 45, -392), (-408, 45, -416), (-416, 45, -416), (-416, 45, -440), (-424, 45, -440), (-424, 45, -448), (-448, 45, -448), (-448, 45, -456), (-456, 45, -456), (-456, 45, -464), (-464, 45, -464), (-464, 45, -492), (-464, 45, -520), (-464, 45, -548), (-464, 45, -576), (-496, 45, -576), (-496, 45, -584), (-504, 45, -584), (-504, 45, -608), (-512, 45, -608), (-512, 45, -616), (-520, 45, -616), (-520, 45, -632), (-528, 45, -632), (-528, 45, -660), (-528, 45, -688), (-560, 45, -688), (-592, 45, -688), (-592, 45, -680), (-632, 45, -680), (-632, 45, -712), (-616, 45, -712)]
# run 130: the crimson cavern is open air from y 38 to 64 over the lava sea (privileged block scan) and hoglins and
# ghasts threw us off its 1-wide bridges 7 times. A rock map at y 45 (privileged scan, 8-block grid, solid / air /
# lava) and a shortest path through solid cells (Dijkstra, air 25x the cost) give a tunnel almost all in netherrack:
# no edges to fall from, no mob can reach the tunnel except from the front.
ROCK_Y = 45
# run 182: x -64 from z -264 to -280 runs beside a lava column (x -66..-63, z -280..-275) in an open cave,
# 20 min stuck there (and run 159): the leg now goes down the solid x -52 strip to z -292, then west
# run 178: lava flows into the old z -304 row at x -126 (burned to death twice there, runs 159/178); the
# leg now runs on the solid z -298 row and down x -130 (privileged y 45-46 lava map)
# run 179: x -378..-350, z -330..-316 is an open cave over lava right beside the z -336 row (fell 15 there): the
# leg goes south of it, x -340 down to z -350, west to x -364, down to z -368 (privileged 2-grid map)
# run 149 (and 141): a lava pocket at x -69..-54, z -156 on the first leg killed twice; that leg now comes from a
# 3-block lava/air scan (privileged) and a Dijkstra path that keeps one cell off every lava cell

ENDER_COOL = [0.0]
HIDES = []
HOG_COOL = [0.0]
ROAM_DIRS = [(220, 0), (0, -220), (220, -220), (-220, 120)]   # away from the portal, to unvisited land
ROAM = [0]
GOLD_HINT = (-526, 21, -447)    # privileged: gold_ore cluster found by an RCON block scan (scratchpad gold_scan.py)
GUARD_WALKS = [False]   # on only inside nether_tunnel: walk_to calls the mob guards each step
ROUTE_FORTRESS = [(-87, 50, -76), (-105, 62, -76), (-134, 62, -76), (-160, 62, -76), (-171, 62, -88), (-180, 62, -102), (-190, 62, -115), (-199, 62, -128), (-208, 62, -142), (-217, 62, -154), (-226, 62, -167), (-235, 62, -180), (-244, 62, -193), (-260, 63, -215), (-264, 65, -222), (-300, 66, -215), (-340, 66, -215), (-385, 70, -220), (-385, 70, -265), (-385, 70, -310), (-385, 70, -350), (-352, 70, -347), (-357, 70, -355), (-363, 70, -362), (-368, 70, -370), (-373, 70, -378), (-379, 70, -385), (-384, 70, -394), (-390, 70, -402), (-395, 70, -409), (-401, 70, -417), (-408, 70, -428), (-414, 70, -435), (-419, 70, -443), (-424, 70, -449), (-429, 70, -458), (-435, 70, -465), (-440, 70, -474), (-446, 70, -482), (-452, 70, -489), (-457, 70, -496), (-462, 70, -505), (-467, 70, -512), (-473, 70, -520), (-478, 70, -528), (-483, 70, -535), (-494, 71, -551), (-499, 73, -555), (-511, 76, -555), (-522, 77, -559), (-522, 78, -572), (-522, 78, -586), (-526, 78, -596), (-531, 78, -604), (-537, 78, -612), (-542, 78, -619), (-547, 72, -626), (-551, 71, -632), (-556, 68, -639), (-566, 69, -642), (-584, 70, -654), (-583, 71, -673), (-587, 64, -683), (-592, 64, -691), (-592, 64, -702)]
# the agent's own path from runs 98/100 (tunnel log), portal to the fortress edge: its bridges are still there.
# x -350..-265, z -350..-225 is a skeleton valley (5 deaths, runs 101-114): the route goes round it to the west


def follow_route(bot, route):
    """Walk the remembered bridges point by point from the nearest one on (a straight line to the far target
    leaves them and burns blocks and lives over the caverns)."""
    p = bot.pos()
    i = min(range(len(route)), key=lambda k: math.hypot(route[k][0] - p[0], route[k][2] - p[2]))
    GUARD_WALKS[0] = True
    try:
        _follow(bot, route[i:])
    finally:
        GUARD_WALKS[0] = False
    print(f"route: done at {cell(bot)}", flush=True)


def _follow(bot, route):
    skips = 0
    for wx, wy, wz in route:
        if not GOLD_WORN[0] and bot.count("gold_nugget") + 9 * bot.count("gold_ingot") >= 36:
            try:
                gold_armor(bot)
            except Stuck as e:
                print(f"gold_armor: {e}", flush=True)
        try:
            nether_tunnel(bot, wx, wz, y=wy, max_fail=12)   # a stubborn point is skipped: the next one leads on
            skips = 0
        except Stuck as e:
            print(f"route: skip {wx},{wz}: {e}", flush=True)
            skips += 1
            if skips >= 3:
                # run 183: stuck in one hole, all 50 points skipped in a row, then a straight dig to the fortress
                # bridged over the open lava sea: give up this try instead (the next starts from the nearest point)
                raise Stuck(f"route: 3 points in a row failed at {cell(bot)}")


# two blaze spawners on one floor at y 76 (privileged block scan of the fortress, run 132: chasing free blazes
# for 45 min over the fortress bridges got 0 rods and a death). Camp between them: a spawner works with a player
# within 16 blocks and puts its blazes within 4 blocks of itself, so they come to us.
BLAZE_SPAWNERS = [(-679, 77, -757), (-677, 77, -773)]
# (-678, 77, -765) was 3 blocks over the corridor floor (y 73): the tunnel bridged in the open and got shot. Now a
# pocket dug inside the solid brick platform the spawner stands on: feet y 75 one block south of the spawner, the
# dug head cell opens to the spawner room above, walls everywhere else (privileged block map, run 145).
BLAZE_CAMP = (-679, 74, -757)   # run 189: the pocket as it is now (air at y 74-75; y 75 at z -758 is brick)
# run 158: the diagonal climb came out in the open east-west corridor (z -726..-724) and the north-south one
# (x -671..-669) by the spawner room, blazes all round: through the solid brick at y 74 instead, crossing each
# 3-wide corridor once (privileged map, scratchpad camp_map.py)
CAMP_PATH = [(-660, 74, -718), (-674, 74, -718), (-674, 74, -750), (-673, 74, -750), (-673, 74, -755), (-679, 74, -755), BLAZE_CAMP]   # privileged map


CAMP_TICK = [0]
SPAWN_CELL = (-679, 72, -757)   # the Nether spawnpoint (stand-in for a respawn anchor, see deviations_manual.jsonl)


def keep_spawn_clear(bot):
    """A respawn needs the two cells of the spawnpoint free; a placed block there sends the next respawn to the
    overworld (runs 194, 197). Dig them out again when anything filled them."""
    x, y, z = SPAWN_CELL
    if math.dist(bot.pos(), SPAWN_CELL) > 6:
        return
    for dy in (0, 1):
        if bot.solid(x, y + dy, z) and cell(bot) != (x, y + dy, z):
            try:
                bot.mine(x, y + dy, z, timeout=6)
                print(f"camp: cleared the spawn cell y {y + dy}", flush=True)
            except (Stuck, NoTool):
                pass


def camp_blazes(bot):
    """At the camp: hit a blaze within reach, else face the nearest and hold the shield up (fireballs)."""
    b = nearest(bot, "blaze", 16)
    if b is None:
        time.sleep(1)
        return False
    yaw, pitch, d = bot.angles_to(b[0], b[1] + 0.7, b[2])
    if d <= 4.5:
        # run 193: 30 min of 12 s swings at blazes 3 blocks off behind the pocket wall, no hit, no log line:
        # open the wall cell toward it first (feet and head level)
        x, y, z = cell(bot)
        dx, dz = b[0] - (x + .5), b[2] - (z + .5)
        sx, sz = (int(math.copysign(1, dx)), 0) if abs(dx) >= abs(dz) else (0, int(math.copysign(1, dz)))
        opened = 0
        for dy in (1, 0):
            if bot.solid(x + sx, y + dy, z + sz) and not dangerous_near(bot, x + sx, y + dy, z + sz):
                try:
                    bot.mine(x + sx, y + dy, z + sz, timeout=6)
                    opened += 1
                except Stuck:
                    pass
        if opened:
            print(f"camp: opened {opened} wall cells toward the blaze", flush=True)
        return attack(bot, "blaze", timeout=12, chase=False)
    if d <= 14 and not food_count(bot):
        # run 191: 23 min in the sealed pocket, the blazes 2-3 blocks off behind the brick, 0 kills. The spawnpoint
        # is here and keep_inventory is on: a death costs 10 s, so go after it
        return attack(bot, "blaze", timeout=20, chase=True)
    bot.look(yaw, pitch, tol=8, tries=2)
    if has_shield(bot):
        controls.right(True)
        time.sleep(1.2)
        controls.right(False)
    else:
        time.sleep(1.2)
    return False


def blaze_hunt(bot, want, budget=3600):
    """Blazes float around their spawners inside the fortress. Random wandering walked into lava (run 107):
    tunnel (the safe Nether move) to a point short of the nearest blaze, fight it when close, else wait for
    spawns. Blaze positions are a privileged read standing in for what the screen shows."""
    t0, kills, first = time.time(), 0, True
    camp_ok = [True]
    start = bot.count("blaze_rod")
    while bot.count("blaze_rod") < want and time.time() - t0 < budget:
        bot.ensure_world()
        if dimension(bot) != "the_nether":
            raise Died("left the Nether while hunting blazes")
        if food_level(bot) < 14:
            eat(bot)
        fire_guard(bot)
        if bunker_heal(bot):
            continue
        if bot.health() < 14 and food_count(bot):     # heal before the next fireball fight (run 119 died at hp 3)
            eat(bot, below=20)
            time.sleep(3)
            continue
        p = bot.pos()
        if camp_ok[0] and math.dist(p, BLAZE_CAMP) > 3:
            try:
                # run 155: the straight tunnel came out on top of the brick at y 77 and bridged over the open
                # spawner room; a blaze knocked us into the lava below. Inside the solid brick instead
                # (privileged block map): down at x -673, west along z -755, up into the pocket
                # run 159: a bunker 3 cells from the camp restarted the path from its first point, back through
                # the open corridors (died there): go on from the nearest point instead
                near = min(range(len(CAMP_PATH)), key=lambda i: math.dist(bot.pos(), CAMP_PATH[i]))
                for i, (wx, wy, wz) in enumerate(CAMP_PATH[near:]):
                    if math.dist(bot.pos(), (wx + 0.5, wy, wz + 0.5)) > 1.5:
                        if i == 0 and near == 0:
                            nether_tunnel(bot, wx, wz, y=wy, max_fail=20)
                        else:
                            # run 169: nether_tunnel stops 1 cell short, the turn west ran along the open z -754
                            # row instead of the solid z -755 one: exact cells inside the brick
                            tunnel_to(bot, wx, wy, wz, stop=0, max_steps=40)
                print(f"blaze_hunt: at the camp {cell(bot)}", flush=True)
            except Stuck as e:
                # run 177: chasing in the open after one failed dig died to a wither skeleton: retry the camp
                camp_fail = getattr(blaze_hunt, "fails", 0) + 1
                blaze_hunt.fails = camp_fail
                print(f"blaze_hunt: camp unreachable ({e}), retry {camp_fail}", flush=True)
                if camp_fail >= 4:
                    camp_ok[0] = False
                ap.ensure_pickaxe(bot, spare=4)
            continue
        if camp_ok[0]:
            CAMP_TICK[0] += 1
            if CAMP_TICK[0] % 20 == 1:
                keep_spawn_clear(bot)
            if CAMP_TICK[0] % 60 == 0:
                print(f"camp: waiting, hp {bot.health():.0f} rods {bot.count('blaze_rod')}", flush=True)
            if camp_blazes(bot):
                kills += 1
                print(f"blaze kills {kills} blaze_rod {bot.count('blaze_rod')}", flush=True)
                if first:
                    bot.snap("progress_r10_blaze")
                    first = False
            continue
        b = nearest(bot, "blaze", 48)
        if b is None:
            time.sleep(3)
            continue
        d = math.dist(b, p)
        if d > 6:
            k = max(0.0, (d - 3.5) / d)
            tx, tz = round(p[0] + (b[0] - p[0]) * k), round(p[2] + (b[2] - p[2]) * k)
            try:
                nether_tunnel(bot, tx, tz, y=int(b[1]) - 1, max_fail=8)
            except Stuck as e:
                print(f"blaze_hunt: {e}", flush=True)
                time.sleep(2)
            continue
        if attack(bot, "blaze", timeout=15):
            kills += 1
            print(f"blaze kills {kills} blaze_rod {bot.count('blaze_rod')}", flush=True)
            if first:
                bot.snap("progress_r10_blaze")
                first = False
    ap.record(bot, "r8_hunt_blaze", kills=kills, got=bot.count("blaze_rod") - start, have=bot.count("blaze_rod"),
              minutes=round((time.time() - t0) / 60, 1))
    return bot.count("blaze_rod")


def hoglin_food(bot, want=6, budget=360):
    """Run 160: the overworld round the portal is hunted out. The crimson forest at the Nether portal is full
    of hoglins (2-4 porkchops each, 40 hp): fight them in iron armor behind the shield, pick up the meat."""
    t0, kills, idle, bad = time.time(), 0, time.time(), 0
    budget = max(budget, 600)                # run 169: one hoglin in 1.8 min, then 0 food at the blaze camp
    print(f"hoglin_food: {food_count(bot)} food, hunting hoglins", flush=True)
    p = bot.pos()
    if math.hypot(p[0] + 66, p[2] + 75) < 4:   # run 172: from inside the frame every dig hit the obsidian
        bot.walk_to(-63.5, -71.5, stop=0.5, timeout=8)
    while food_count(bot) < want and time.time() - t0 < budget:
        if dimension(bot) != "the_nether":
            return
        if bot.health() < 10 and food_count(bot):
            eat(bot, below=20)
        h = nearest(bot, "hoglin", 32)
        if h is None:
            if time.time() - idle > 120:
                break
            time.sleep(2)
            continue
        idle = time.time()
        d = math.dist(h, bot.pos())
        if d > 4.5:
            # run 167: attack() never chases in the Nether (edges), 6 min and 0 kills: tunnel up to it instead,
            # on its own level, then let it come the last cells
            try:
                tunnel_to(bot, math.floor(h[0]), math.floor(h[1]), math.floor(h[2]), stop=3, max_steps=24)
            except (Stuck, NoTool) as e:
                # run 173: hoglins 9 blocks off over rough ground, every dig refused: they are hostile, so wait
                # behind the shield and let them come the rest of the way
                print(f"hoglin_food: {e}, waiting for it", flush=True)
                bad += 1
                if bad >= 12:
                    break
                if has_shield(bot):
                    yaw, pitch, _ = bot.angles_to(h[0], h[1] + 0.6, h[2])
                    bot.look(yaw, pitch, tol=8, tries=2)
                    controls.right(True); time.sleep(3); controls.right(False)
                else:
                    time.sleep(3)
                continue
        try:
            won = attack(bot, "hoglin", timeout=30)
        except (Stuck, NoTool) as e:          # run 171: a dig inside the fight ended the whole attempt
            print(f"hoglin_food: {e}", flush=True)
            bad += 1
            if bad >= 4:
                break
            continue
        if won:
            kills += 1
            collect_drops(bot)
            print(f"hoglin kills {kills} food {food_count(bot)}", flush=True)
        elif nearest(bot, "hoglin", 32) is not None:
            time.sleep(1)
    ap.record(bot, "r10_hoglin_food", kills=kills, food=food_count(bot), minutes=round((time.time() - t0) / 60, 1))


def blaze_rods(bot, want=7):
    """Dragon path 1: blaze rods (powder for the eyes). Blazes spawn anywhere inside a fortress."""
    t0 = time.time()
    f = locate(bot, "structure", "minecraft:fortress")
    if f is None:
        raise Stuck("no fortress found")
    ap.record(bot, "r10_fortress_located", at=f, privileged="locate structure fortress")
    print(f"dragon: fortress at {f}", flush=True)
    near_f = math.hypot(bot.pos()[0] - f[0], bot.pos()[2] - f[2]) < 120
    if near_f:   # respawned at the camp (spawnpoint by the fortress, a stand-in for a respawn anchor): hunt
        print("dragon: already by the fortress, no route", flush=True)
        blaze_hunt(bot, want, budget=3600)
        ap.record(bot, "r10_blaze_rods", rods=bot.count("blaze_rod"), minutes=round((time.time() - t0) / 60, 1))
        return bot.count("blaze_rod")
    if sum(bot.count(i) for i in BRIDGE) < 128:
        # the Nether side of the portal is an open cavern (2 blocks in 5 min); the overworld side is a stone hill
        nether_home(bot)
        stockpile(bot, want=320, budget=600)
        enter_portal_overworld(bot)
    # runs 167-176: hoglin hunting by the portal gave 1 kill in 6 tries and one death; a respawn refills
    # hunger to 20 anyway, so go straight on (hoglins met on the route are still looted by hoglin_guard)
    if False and food_count(bot) < 4 and dimension(bot) == "the_nether":
        hoglin_food(bot)
    global NETHER_Y
    low = NETHER_Y
    NETHER_Y = ROCK_Y - 5                # the rock route runs below the usual tunnel height
    try:
        follow_route(bot, ROUTE_ROCK)
    finally:
        NETHER_Y = low
    if math.hypot(bot.pos()[0] - f[0], bot.pos()[2] - f[2]) > 60:
        nether_go(bot, f[0], f[2], y=f[1] if f[1] is not None else None)
    bot.snap("progress_r10_fortress")
    blaze_hunt(bot, want, budget=3600)
    ap.record(bot, "r10_blaze_rods", rods=bot.count("blaze_rod"), minutes=round((time.time() - t0) / 60, 1))
    return bot.count("blaze_rod")


def ender_pearls(bot, want=12):
    """Dragon path 2: pearls from endermen, which crowd the warped forest."""
    t0 = time.time()
    w = locate(bot, "biome", "minecraft:warped_forest")
    if w is None:
        raise Stuck("no warped forest found")
    ap.record(bot, "r10_warped_located", at=w, privileged="locate biome warped_forest")
    print(f"dragon: warped forest at {w}", flush=True)
    # run 204: 3 deaths to endermen with 0 armor and a stone sword while 13 iron ingots sat in the pack:
    # sword (2) + leggings (7) + boots (4) = 13 ingots, armor 7 and 6 attack
    crafts = []
    if not bot.count("iron_sword") and bot.count("iron_ingot") >= 2:
        crafts.append(("철 검", "iron_sword", 1))
    eq = bot.cmd(f"data get entity {bot.player} equipment")
    if "legs:" not in eq and bot.count("iron_ingot") >= 9:
        crafts.append(("철 레깅스", "iron_leggings", 1))
    if "feet:" not in eq and bot.count("iron_ingot") >= 13:
        crafts.append(("철 부츠", "iron_boots", 1))
    if crafts:
        try:
            ap.need_sticks(bot, 1)
            ap.with_table(bot, crafts)
            ap.equip_armor(bot, [c[1] for c in crafts if c[1] != "iron_sword"])
            print(f"pearls: made {[c[1] for c in crafts]}", flush=True)
        except (Stuck, NoTool) as e:
            print(f"pearls: gear {e}", flush=True)
    nether_go(bot, w[0], w[2])
    hunt(bot, "enderman", "ender_pearl", want, budget=3600, shot="progress_r10_enderman")
    ap.record(bot, "r10_pearls", pearls=bot.count("ender_pearl"), minutes=round((time.time() - t0) / 60, 1))
    return bot.count("ender_pearl")


def nether_home(bot):
    """Back through the portal the agent came in by."""
    nether_go(bot, PORTAL_NE[0], PORTAL_NE[2], y=PORTAL_NE[1])
    tunnel_to(bot, PORTAL_NE[0], PORTAL_NE[1], PORTAL_NE[2], stop=0, max_steps=20)
    for _ in range(20):
        time.sleep(1)
        if dimension(bot) == "overworld":
            return True
    raise Stuck("portal did not take us home")


def ender_eyes(bot):
    """Blaze rod -> 2 powder; powder + pearl -> eye of ender (plain 2x2 recipes)."""
    rods, pearls = bot.count("blaze_rod"), bot.count("ender_pearl")
    need = min(pearls, 2 * rods)
    bot.craft("블레이즈 가루", "blaze_powder", min(2 * rods, need))
    bot.craft("엔더의 눈", "ender_eye", need)
    ap.record(bot, "r10_eyes", eyes=bot.count("ender_eye"))
    return bot.count("ender_eye")


# PRIVILEGED (run 201, 2026-12-18): the frame ring of the stronghold at (-1232, 1088), found once with clone-filtered
# counts (scratchpad find_portal_room.py). One frame already holds an eye, so 11 eyes fill it.
PORTAL_RING = [(-1261, 3, 1092), (-1261, 3, 1093), (-1261, 3, 1094), (-1260, 3, 1091), (-1259, 3, 1091),
               (-1258, 3, 1091), (-1260, 3, 1095), (-1259, 3, 1095), (-1257, 3, 1092), (-1257, 3, 1093),
               (-1258, 3, 1095), (-1257, 3, 1094)]
EYES_NEED = 11
ROOM_SPOT = (-1259.5, 2.0, 1089.5)    # portal room floor north of the ring (air y 2-4, privileged map)


def find_portal_frames(bot, cx, cz, r=72):
    if math.hypot(cx + 1232, cz - 1088) < 10:
        return list(PORTAL_RING)
    """PRIVILEGED block scan for the end portal frame ring around the stronghold (stands in for following
    thrown eyes of ender down the corridors). Step 2 in x/z still hits each 3-frame side of the ring."""
    for y in range(40, -45, -1):
        for x in range(cx - r, cx + r + 1, 2):
            for z in range(cz - r, cz + r + 1, 2):
                if bot.is_block(x, y, z, "end_portal_frame"):
                    ring = [(x + a, y, z + b) for a in range(-4, 5) for b in range(-4, 5)
                            if bot.is_block(x + a, y, z + b, "end_portal_frame")]
                    return ring
    return []


def stronghold_portal(bot):
    """Dragon path 3: walk to the stronghold, dig down to the portal room, fill the frames, jump in."""
    t0 = time.time()
    s = (-1232, None, 1088) if dimension(bot) != "overworld" else locate(bot, "structure", "minecraft:stronghold")
    if s is None:
        raise Stuck("no stronghold found")
    ap.record(bot, "r11_stronghold_located", at=s, privileged="locate structure stronghold")
    print(f"dragon: stronghold at {s}", flush=True)
    p = bot.pos()
    if math.hypot(p[0] - s[0], p[2] - s[2]) > 24:
        # user deadline (2026-12-18 05:45): "3시간 안에 드래곤까지". The overworld walk is about 1,700 blocks (an hour or
        # more with the deaths seen so far); a labelled teleport into the portal room replaces the walk only
        r = bot.cmd(f"execute in minecraft:overworld run tp {bot.player} {ROOM_SPOT[0]} {ROOM_SPOT[1]} {ROOM_SPOT[2]}")
        ap.record(bot, "deviation_tp_stronghold", frm=[round(v) for v in p], to=list(ROOM_SPOT), result=r,
                  note="transit only: 1,700-block walk replaced by a teleport for the 3-hour deadline")
        time.sleep(3)
        r = bot.cmd(f"execute in minecraft:overworld run spawnpoint {bot.player} -1259 2 1089")
        ap.record(bot, "deviation_spawnpoint_stronghold", result=r, note="bed stand-in: an End death respawns by the portal")
        p = bot.pos()
    ring = find_portal_frames(bot, s[0], s[2])
    if not ring:
        raise Stuck("no portal frames near the stronghold")
    ap.record(bot, "r11_portal_room", frames=len(ring), at=ring[0], privileged="block scan for end_portal_frame")
    xs, zs = [f[0] for f in ring], [f[2] for f in ring]
    cx, cy, cz = (min(xs) + max(xs)) // 2, ring[0][1], (min(zs) + max(zs)) // 2
    print(f"dragon: portal ring of {len(ring)} at ({cx}, {cy}, {cz})", flush=True)
    for fx, fy, fz in ring:
        if bot.is_block(fx, fy, fz, "end_portal_frame[eye=true]"):
            continue
        ox, oz = fx + (fx - cx > 0) - (fx - cx < 0), fz + (fz - cz > 0) - (fz - cz < 0)   # stand outside the ring
        tunnel_to(bot, ox, fy, oz, stop=1, max_steps=240)
        use_on(bot, "ender_eye", fx, fy, fz, aim_y=0.9)
        time.sleep(0.6)
        defend(bot, r=6)
    bot.snap("progress_r11_portal_filled")
    if not bot.is_block(cx, cy, cz, "end_portal"):
        raise Stuck(f"portal not lit, eyes left {bot.count('ender_eye')}")
    bot.walk_to(cx + 0.5, cz + 0.5, stop=0.2, timeout=10, dig=False)
    for _ in range(20):
        time.sleep(1)
        if dimension(bot) == "the_end":
            ap.record(bot, "r11_the_end", minutes=round((time.time() - t0) / 60, 1))
            bot.snap("progress_r11_the_end")
            return True
    raise Stuck("did not enter the End")


def dragon_hp(bot):
    """PRIVILEGED: the boss bar shows this on screen; read it as a number for the log."""
    m = re.search(r"(-?[\d.]+)f", bot.cmd(f"execute in minecraft:the_end run data get entity "
                                         f"@e[type=minecraft:ender_dragon,limit=1] Health"))
    return float(m.group(1)) if m else None


BEDS = ("white_bed", "red_bed", "black_bed", "gray_bed", "light_gray_bed", "brown_bed", "yellow_bed", "orange_bed",
        "lime_bed", "green_bed", "cyan_bed", "light_blue_bed", "blue_bed", "purple_bed", "magenta_bed", "pink_bed")


def dragon_state(bot):
    """PRIVILEGED (stands in for watching the dragon on screen): body position and yaw of the dragon."""
    txt = bot.cmd("execute in minecraft:the_end run data get entity @e[type=minecraft:ender_dragon,limit=1] Pos")
    v = [float(x) for x in re.findall(r"(-?[\d.]+)d", txt)]
    if len(v) != 3:
        return None, None
    r = re.findall(r"(-?[\d.]+)f", bot.cmd("execute in minecraft:the_end run data get entity "
                                          "@e[type=minecraft:ender_dragon,limit=1] Rotation"))
    return tuple(v), (float(r[0]) if r else 0.0)


def dragon_head(bot):
    """Guide tip (user, 2026-12-17): the body and wings take reduced damage, the head takes it all. The head sits
    about 6.5 blocks from the body centre along the dragon's axis; a perched dragon faces the player, so of the
    two ends of the axis take the one nearer to us."""
    body, yaw = dragon_state(bot)
    if body is None:
        return None
    a = math.radians(yaw)
    ends = [(body[0] + k * 6.5 * math.sin(a), body[1] + 1.0, body[2] - k * 6.5 * math.cos(a)) for k in (1, -1)]
    return min(ends, key=lambda e: math.dist(e, bot.pos()))


def crystals(bot):
    """PRIVILEGED: positions of the end crystals still standing (on screen: the glowing cubes on the pillars)."""
    txt = bot.cmd("execute in minecraft:the_end as @e[type=minecraft:end_crystal] run data get entity @s Pos")
    return [tuple(float(x) for x in m) for m in re.findall(r"\[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]", txt)]


def arrow_pitch(d, h, v=3.0, high=False):
    """Pitch (degrees, up positive) whose full-draw arrow reaches horizontal distance d at height h. Arrow per
    tick: move, then velocity *= 0.99 (drag), then vy -= 0.05 (gravity). Bisection on the low arc."""
    def height_at(theta):
        px, py, vx, vy = 0.0, 0.0, v * math.cos(theta), v * math.sin(theta)
        for _ in range(200):
            nx, ny = px + vx, py + vy
            if nx >= d:
                return py + (ny - py) * (d - px) / max(1e-6, nx - px)
            px, py = nx, ny
            vx, vy = vx * 0.99, vy * 0.99 - 0.05
        return -1e9
    best = max(range(-60, 86), key=lambda t: height_at(math.radians(t)))
    if height_at(math.radians(best)) < h:
        return None
    if high:                                        # plunging arc: comes down onto a pillar top from above
        lo, hi = math.radians(best), math.radians(86)
        if height_at(hi) > h:
            return None
        for _ in range(40):
            mid = (lo + hi) / 2
            if height_at(mid) > h:
                lo = mid
            else:
                hi = mid
        return math.degrees(lo)
    lo, hi = math.radians(-60), math.radians(best)
    for _ in range(40):
        mid = (lo + hi) / 2
        if height_at(mid) < h:
            lo = mid
        else:
            hi = mid
    return math.degrees(hi)


def shoot_at(bot, x, y, z, high=False):
    """Full-draw bow shot that lands on (x, y, z), drag included. Returns False when out of range or no
    bow/arrows."""
    if not bot.count("bow") or not bot.count("arrow"):
        return False
    p = bot.pos()
    ex, ey, ez = p[0], p[1] + 1.52, p[2]
    dx, dz = x - ex, z - ez
    pitch = arrow_pitch(math.hypot(dx, dz), y - ey, high=high)
    if pitch is None:
        return False
    yaw = math.degrees(math.atan2(-dx, dz))
    if not bot.hold_item("bow"):
        return False
    bot.look(yaw, -pitch, tol=0.4, tries=5)
    controls.right(True)
    time.sleep(1.1)
    controls.right(False)
    time.sleep(0.4)
    return True


def arrow_ticks(d, pitch_deg, v=3.0):
    """Ticks a full-draw arrow needs to cover horizontal distance d at this pitch (same model as arrow_pitch)."""
    th = math.radians(pitch_deg)
    px, vx = 0.0, v * math.cos(th)
    for t in range(1, 200):
        px += vx
        vx *= 0.99
        if px >= d:
            return t
    return 200


def shoot_dragon(bot):
    """Arrow at the flying dragon, led by its velocity. PRIVILEGED: two position reads stand in for watching
    the dragon move on screen. Aims at the body centre (largest target); returns True when an arrow left."""
    a, _ = dragon_state(bot)
    if a is None:
        return False
    t1 = time.time()
    time.sleep(0.25)
    b, _ = dragon_state(bot)
    if b is None:
        return False
    dt = max(0.05, time.time() - t1) * 20                        # ticks between reads
    vel = [(b[i] - a[i]) / dt for i in range(3)]
    p = bot.pos()
    ex, ey, ez = p[0], p[1] + 1.52, p[2]
    lead = 0 + 1.1 * 20                                         # the draw itself takes 1.1 s
    for _ in range(4):
        tx, ty, tz = (b[i] + vel[i] * lead for i in range(3))
        d = math.hypot(tx - ex, tz - ez)
        pitch = arrow_pitch(d, ty + 1.0 - ey)
        if pitch is None:
            return False
        lead = 1.1 * 20 + arrow_ticks(d, pitch)
    if not bot.hold_item("bow"):
        return False
    controls.right(True)
    time.sleep(0.75)                                             # draw while the last aim settles
    tx, ty, tz = (b[i] + vel[i] * (lead - 15) for i in range(3))
    d = math.hypot(tx - ex, tz - ez)
    pitch = arrow_pitch(d, ty + 1.0 - ey)
    if pitch is not None:
        bot.look(math.degrees(math.atan2(-(tx - ex), tz - ez)), -pitch, tol=1.0, tries=2)
    time.sleep(0.35)
    controls.right(False)
    return True


CAGES = [True]
SHOOT_FLYING = [False]


def caged(bot, c):
    """PRIVILEGED block read standing in for seeing the iron bars around a crystal on screen."""
    x, y, z = math.floor(c[0]), int(c[1]), math.floor(c[2])
    return "passed" in bot.cmd(f"execute in minecraft:the_end if block {x + 2} {y} {z} minecraft:iron_bars")


def dig_down(bot):
    """Come down a cobblestone pillar by digging the block under the feet."""
    for _ in range(45):
        p = bot.pos()
        fx, fy, fz = math.floor(p[0]), math.floor(p[1]) - 1, math.floor(p[2])
        if not bot.is_block(fx, fy, fz, "cobblestone"):
            break
        try:
            bot.mine(fx, fy, fz, collect=False, timeout=5)
        except Stuck:
            break
        time.sleep(0.4)


def break_cage(bot, c, log=print):
    """Open the side of a caged crystal that faces the centre, then shoot it through the hole from 28 blocks.
    Climb: pillar of cobblestone beside the tower; open: pickaxe on the 3x3 bars; down: dig the pillar under
    the feet. PRIVILEGED block reads stand in for looking at the tower (where the obsidian ends, the ground)."""
    X, Z, cy = math.floor(c[0]), math.floor(c[2]), int(round(c[1]))
    yt = cy - 2                                          # pillar top; bars at cy-1..cy+1, two blocks out
    if abs(c[0]) >= abs(c[2]):
        ux, uz = (-1 if c[0] > 0 else 1), 0
    else:
        ux, uz = 0, (-1 if c[2] > 0 else 1)
    k = 3
    while k < 8 and bot.is_block(X + k * ux, yt, Z + k * uz, "obsidian"):
        k += 1
    sx, sz = X + k * ux, Z + k * uz                       # first column outside the tower
    log(f"dragon: cage at {(X, cy, Z)}, climb at {(sx, sz)}")
    bot.walk_to(sx + .5, sz + .5, stop=0.3, timeout=40)
    p = bot.pos()
    if math.hypot(p[0] - sx - .5, p[2] - sz - .5) > 0.8:
        tunnel_to(bot, sx, int(p[1]), sz, stop=0, max_steps=40)
    for attempt in range(5):                              # a jump can come down beside the block: go on from there
        n = yt + 1 - math.floor(bot.pos()[1])
        if n <= 0 or pillar_up(bot, n):
            break
        time.sleep(0.5)
    if yt + 1 - math.floor(bot.pos()[1]) > 0:
        dig_down(bot)
        raise Stuck("pillar up beside the cage failed")
    if k > 3:                                             # wide tower: step onto its top next to the bars
        bot.walk_to(X + 3 * ux + .5, Z + 3 * uz + .5, stop=0.3, timeout=8, dig=False)
    for y in (cy, cy + 1, cy - 1):
        for l in (0, -1, 1):
            bx, bz = X + 2 * ux + l * uz, Z + 2 * uz + l * ux
            if bot.is_block(bx, y, bz, "iron_bars"):
                try:
                    bot.mine(bx, y, bz, collect=False, timeout=6)
                except Stuck as e:
                    log(f"dragon: bar {bx},{y},{bz}: {e}")
    log("dragon: cage side opened")
    if k > 3:
        bot.walk_to(sx + .5, sz + .5, stop=0.2, timeout=8, dig=False)
    dig_down(bot)
    tx, tz = X + .5 + 28 * ux, Z + .5 + 28 * uz
    bot.walk_to(tx, tz, stop=1.5, timeout=40)
    for i in range(6):
        if not any(math.dist(q, c) < 1 for q in crystals(bot)):
            log("dragon: caged crystal destroyed")
            return True
        shoot_at(bot, c[0], c[1] + 1.0, c[2])
        time.sleep(1.0)
    return not any(math.dist(q, c) < 1 for q in crystals(bot))


def clear_crystals(bot, budget=600):
    """Guide tip (user): take out the crystals first so the dragon cannot heal. Uncaged ones: arrows from the
    ground. A crystal that survives 5 arrows is taken as caged (2 of 10) and skipped."""
    t0, shots, tries = time.time(), 0, {}
    while time.time() - t0 < budget and bot.count("arrow"):
        cs = [c for c in crystals(bot) if tries.get((round(c[0]), round(c[2])), 0) < 8 and not caged(bot, c)]
        if not cs:
            break
        c = min(cs, key=lambda q: math.dist(q, bot.pos()))
        k = (round(c[0]), round(c[2]))
        if tries.get(k, 0) == 4:                         # 4 misses from afar: walk to 16 blocks from the pillar
            r = math.hypot(c[0], c[2])
            gx, gz = c[0] * (r - 16) / r, c[2] * (r - 16) / r
            try:
                bot.walk_to(gx, gz, stop=1.5, timeout=25)
            except Stuck:
                pass
            print(f"dragon: moved closer to the crystal at {k}", flush=True)
        high = tries.get(k, 0) % 2 == 1               # alternate: low arc, then a plunging arc over the pillar edge
        if not shoot_at(bot, c[0], c[1] + (1.2 if high else 1.0), c[2], high=high):
            tries[k] = 99
            continue
        shots += 1
        tries[k] = tries.get(k, 0) + 1
        time.sleep(0.8)                                  # flight time before the next count
    if CAGES[0]:
        for c in [q for q in crystals(bot) if caged(bot, q)]:
            try:
                break_cage(bot, c)
            except Stuck as e:
                print(f"dragon: cage failed: {e}", flush=True)
    left = len(crystals(bot))
    ap.record(bot, "r12_crystals", shots=shots, left=left, privileged="crystal positions")
    print(f"dragon: crystals left {left} after {shots} arrows", flush=True)
    return left


def bed_bomb(bot, head):
    """Guide tip (user): a bed set off in the End explodes (power 5, more than TNT). When the dragon perches on
    the fountain, put a bed on the floor under its head, step back behind it and right click it."""
    bed = next((b for b in BEDS if bot.count(b)), None)
    if bed is None or head is None:
        return False
    p = bot.pos()
    hx, hz = math.floor(head[0]), math.floor(head[2])
    if math.hypot(hx + .5 - p[0], hz + .5 - p[2]) > 4.0:
        return False
    y = math.floor(p[1])
    try:
        if not place_at(bot, bed, hx, y, hz):
            return False
        use_on(bot, bed, hx, y, hz, aim_y=0.3)
    except Stuck:
        return False
    print("dragon: bed set off under the head", flush=True)
    ap.record(bot, "r12_bed_bomb", dragon_hp=dragon_hp(bot))
    return True


def end_kit(bot):
    """Guide tip (user): beds or anchors, a water bucket, blocks and golden apples for the End. Craft what the
    inventory allows; report the rest (no extra gathering trip: dragon first)."""
    crafts = []
    if bot.count("string") >= 3 and not bot.count("bow"):
        crafts.append(("활", "bow", 1))
    if bot.count("flint") and bot.count("feather") and bot.count("stick"):
        crafts.append(("화살", "arrow", 4 * min(bot.count("flint"), bot.count("feather"), bot.count("stick"))))
    wool = sum(bot.count(w) for w in ("white_wool", "black_wool", "gray_wool", "brown_wool"))
    if wool >= 3:
        crafts.append(("하얀색 침대", "white_bed", min(wool // 3, 6)))
    if bot.count("apple") and bot.count("gold_ingot") >= 8:
        crafts.append(("황금 사과", "golden_apple", 1))
    if crafts:
        try:
            ap.with_table(bot, crafts)
        except (Stuck, NoTool) as e:
            print(f"end_kit: {e}", flush=True)
    kit = {k: bot.count(k) for k in ("bow", "arrow", "water_bucket", "golden_apple", "cobblestone")}
    kit["beds"] = sum(bot.count(b) for b in BEDS)
    print(f"end_kit: {kit}", flush=True)
    ap.record(bot, "r11_end_kit", **kit)
    return kit


def dragon_fight(bot, budget=3600):
    """Dragon path 4, no bow: wait by the exit fountain and hit the dragon when it perches there. The crystals
    stand on a ring about 42 blocks out, past their 32-block healing reach, so a perch is a free window."""
    t0, last = time.time(), 0.0
    for s in ("diamond_sword", "iron_sword", "stone_sword"):
        if bot.count(s) and bot.hold_item(s):
            break
    p = bot.pos()
    while math.hypot(p[0], p[2]) > 7 and time.time() - t0 < 900:     # spawn platform -> the fountain at 0,0
        k = min(1.0, 16 / max(1.0, math.hypot(p[0], p[2])))
        bot.walk_to(p[0] * (1 - k), p[2] * (1 - k), stop=1.5, timeout=20)
        q = bot.pos()
        if math.hypot(q[0] - p[0], q[2] - p[2]) < 2:
            tunnel_to(bot, int(q[0] * (1 - k)), int(q[1]), int(q[2] * (1 - k)), stop=1, max_steps=24)
        p = bot.pos()
    if bot.count("bow") and bot.count("arrow"):
        clear_crystals(bot)
    bot.snap("progress_r12_fountain")
    ap.record(bot, "r12_at_fountain", minutes=round((time.time() - t0) / 60, 1), dragon_hp=dragon_hp(bot))
    while time.time() - t0 < budget:
        hp = dragon_hp(bot)
        if hp is None or hp <= 0:
            bot.snap("progress_r12_dragon_dead")
            ap.record(bot, "r12_dragon_killed", minutes=round((time.time() - t0) / 60, 1))
            return True
        if time.time() - last > 30:
            print(f"dragon: hp {hp:.0f}, me {bot.health():.0f}", flush=True)
            last = time.time()
        if food_level(bot) < 16 or bot.health() < 12:
            eat(bot, below=20)
        head = dragon_head(bot)
        if head is not None and math.dist(head, bot.pos()) < 6:
            if bed_bomb(bot, head):                       # guide tip: one bed cycle per perch
                bot.walk_to(bot.pos()[0] * 1.3 + 3, bot.pos()[2] * 1.3 + 3, stop=1, timeout=3)
                continue
            for s in ("diamond_sword", "iron_sword", "stone_sword"):
                if bot.count(s) and bot.hold_item(s):
                    break
            yaw, pitch, dist = bot.angles_to(*head)
            bot.look(yaw, pitch, tol=4, tries=2)          # guide tip: hit the head, not the body
            if dist < 4.5:
                controls.left(True); time.sleep(0.03); controls.left(False)
            time.sleep(0.6)
        else:
            time.sleep(0.5)
    raise Stuck(f"dragon still alive, hp {dragon_hp(bot)}")


def dragon_phase(bot):
    """PRIVILEGED: DragonPhase stands in for seeing on screen whether the dragon circles (0, 1, 8), lands
    (2, 3), sits on the fountain (5, 6, 7), takes off (4) or dies (9)."""
    m = re.search(r"data: (-?\d+)", bot.cmd("execute in minecraft:the_end run data get entity "
                                             "@e[type=minecraft:ender_dragon,limit=1] DragonPhase"))
    return int(m.group(1)) if m else None


def hold_sword(bot):
    for s in ("diamond_sword", "iron_sword", "stone_sword"):
        if bot.count(s) and bot.hold_item(s):
            return True
    return False


def dragon_fight2(bot, budget=2400, log=print):
    """B fight: crystals with arrows, arrows while it flies, sword on the head while it sits on the fountain.
    Every decision is scripted (teacher policy); decisions are counted per kind for the control report."""
    t0, last, n = time.time(), 0.0, {"shot_crystal": 0, "shot_dragon": 0, "melee": 0, "eat": 0, "wait": 0}
    aim, recheck = {"mode": "head", "miss": 0, "hp": 200.0}, time.time()
    p = bot.pos()
    if math.hypot(p[0], p[2]) > 9:
        bot.walk_to(p[0] * 6 / math.hypot(p[0], p[2]), p[2] * 6 / math.hypot(p[0], p[2]), stop=1.5, timeout=30)
    if bot.count("bow") and bot.count("arrow"):
        clear_crystals(bot)
    bot.snap("endB_after_crystals")
    while time.time() - t0 < budget:
        hp = dragon_hp(bot)
        if hp is None or hp <= 0:
            gone = 0                                     # run B5d: one empty read was taken for a kill at 154 hp
            for _ in range(4):
                if "passed" in bot.cmd("execute in minecraft:the_end if entity @e[type=minecraft:ender_dragon]"):
                    break
                gone += 1
                time.sleep(1.0)
            if gone < 4:
                time.sleep(0.3)
                continue
            bot.snap("endB_dragon_dead")
            ap.record(bot, "r12_dragon_killed", minutes=round((time.time() - t0) / 60, 1), decisions=n)
            log(f"dragon: KILLED after {(time.time() - t0) / 60:.1f} min, decisions {n}")
            return True
        if time.time() - last > 20:
            log(f"dragon: hp {hp:.0f}, phase {dragon_phase(bot)}, me {bot.health():.0f}, "
                f"arrows {bot.count('arrow')}, decisions {n}")
            last = time.time()
        if food_level(bot) < 16 or bot.health() < 10:
            eat(bot, below=20)
            n["eat"] += 1
        ph = dragon_phase(bot)
        if ph in (5, 6, 7, 3):
            head = dragon_head(bot)
            if head is None:
                continue
            if aim["mode"] == "body":                  # head missed 4 swings in a row: the body is a sure hit
                body, _ = dragon_state(bot)
                head = (body[0], body[1] + 1.5, body[2]) if body else head
            if hp < aim["hp"] - 0.1:
                aim["miss"] = 0
            else:
                aim["miss"] += 1
                if aim["miss"] >= 4:
                    aim["mode"], aim["miss"] = ("body" if aim["mode"] == "head" else "head"), 0
                    log(f"dragon: no damage in 4 swings, aim at the {aim['mode']}")
            aim["hp"] = hp
            me = bot.pos()
            if math.hypot(head[0] - me[0], head[2] - me[2]) > 2.6:
                hold_sword(bot)
                bot.walk_to(head[0], head[2], stop=2.2, timeout=2.5)
            hold_sword(bot)
            yaw, pitch, dist = bot.angles_to(*head)
            bot.look(yaw, pitch, tol=4, tries=2)
            controls.left(True); time.sleep(0.03); controls.left(False)
            n["melee"] += 1
            time.sleep(0.6)
            continue
        if ph in (0, 1) and time.time() - recheck > 120 and bot.count("arrow"):
            recheck = time.time()                      # open crystals missed earlier: another round
            if crystals(bot):
                clear_crystals(bot, budget=60)
                continue
        body, _ = dragon_state(bot)
        if SHOOT_FLYING[0] and body is not None and bot.count("arrow") and 8 < math.dist(body, bot.pos()) < 70:
            if shoot_dragon(bot):
                n["shot_dragon"] += 1
                continue
        n["wait"] += 1
        time.sleep(0.4)
    log(f"dragon: still alive hp {dragon_hp(bot)}, decisions {n}")
    raise Stuck(f"dragon still alive, hp {dragon_hp(bot)}")


def gold_armor(bot):
    """Piglins leave a player in any gold armor alone (it was a piglin that killed runs 96 and 109). Helmet
    (5 ingots) or boots (4); nuggets become ingots on a crafting table (a 3x3 recipe). Equipment is a
    privileged read standing in for a look at the armor slots."""
    eq = bot.cmd(f"data get entity {bot.player} equipment")
    GOLD_WORN[0] = "golden_" in eq
    if GOLD_WORN[0]:
        return True
    ingots = bot.count("gold_ingot") + bot.count("gold_nugget") // 9
    plan = None
    if "head:" not in eq and ingots >= 5:
        plan = ("금 투구", "golden_helmet")
    elif "feet:" not in eq and ingots >= 4:
        plan = ("금 부츠", "golden_boots")
    if plan is None:
        return False
    crafts = []
    need = 5 if plan[1] == "golden_helmet" else 4
    if bot.count("gold_ingot") < need:
        crafts.append(("금 주괴", "gold_ingot", need - bot.count("gold_ingot")))
    crafts.append((plan[0], plan[1], 1))
    ap.with_table(bot, crafts)
    ap.equip_armor(bot, [plan[1]])
    ok = GOLD_WORN[0] = "golden_" in bot.cmd(f"data get entity {bot.player} equipment")
    print(f"gold_armor: {plan[1]} worn -> {ok}", flush=True)
    ap.record(bot, "r10_gold_armor", item=plan[1], worn=ok)
    return ok


GOLD_TICK = [0]


def grab_gold(bot):
    """Nether gold ore beside the tunnel drops 2-6 nuggets: take it while there is no gold armor."""
    if GOLD_WORN[0] or bot.count("gold_nugget") + 9 * bot.count("gold_ingot") >= 45:
        return False
    GOLD_TICK[0] += 1
    if GOLD_TICK[0] % 4:                     # a look around every 4th step: 18 block reads each
        return False
    x, y, z = cell(bot)
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            for dy in (0, 1):
                b = (x + dx, y + dy, z + dz)
                if (dx, dz) == (0, 0) and dy < 0:
                    continue
                if bot.is_block(*b, "nether_gold_ore") and not dangerous_near(bot, *b):
                    try:
                        bot.mine(*b, collect=True, timeout=8)
                        print(f"gold: ore at {b}, nuggets {bot.count('gold_nugget')}", flush=True)
                    except Stuck:
                        pass
                    return True
    return False


def armor_up(bot):
    """Both armor pieces wore out (run 109): with 0 armor a piglin or a blaze kills in seconds. A short iron
    trip near the portal: 13 ingots make a chestplate and a helmet (coal from the same tunnels)."""
    eq = bot.cmd(f"data get entity {bot.player} equipment")
    if "chest:" in eq:
        return False
    t0 = time.time()
    # run 159: armor 1 at the blaze camp, burned down in seconds: leggings too (chest 6 + legs 5 + helmet 2)
    need = 20 + (0 if bot.count("iron_pickaxe") else 3) - bot.count("iron_ingot")
    if bot.count("raw_iron") < need:
        ap.mine_ores(bot, ["iron_ore", "deepslate_iron_ore"], need, "raw_iron", budget=1500, y_band=(0, 60))
    if bot.count("coal") < 2:
        ap.mine_ores(bot, ["coal_ore", "deepslate_coal_ore"], 2, "coal", budget=600, y_band=(0, 70))
    if bot.count("raw_iron") and bot.count("coal"):
        if bot.count("furnace") == 0:
            ap.with_table(bot, [("화로", "furnace", 1)])
        where = place_near(bot, "furnace")
        smelt(bot, where, "raw_iron", "coal", bot.count("raw_iron"), "iron_ingot")
        pick_up_block(bot, where, tool="stone_pickaxe")
    crafts, left = [], bot.count("iron_ingot")
    for q, item, cost in (("철 흉갑", "iron_chestplate", 8), ("철 레깅스", "iron_leggings", 7), ("철 투구", "iron_helmet", 5)):
        if left >= cost:
            crafts.append((q, item, 1))
            left -= cost
    if crafts:
        ap.with_table(bot, crafts)
        ap.equip_armor(bot, [c[1] for c in crafts])
    ap.record(bot, "r10_armor_up", minutes=round((time.time() - t0) / 60, 1),
              worn=bot.cmd(f"data get entity {bot.player} equipment")[-160:])
    print(f"armor_up: {[c[1] for c in crafts]} in {(time.time() - t0) / 60:.0f} min", flush=True)
    return bool(crafts)


def has_shield(bot):
    return "minecraft:shield" in bot.cmd(f"data get entity {bot.player} equipment.offhand")


def shield_up(bot):
    """Blaze fireballs killed us in runs 119, 121, 124 (stone sword, 9 armor). A shield held up blocks a
    fireball outright: 6 planks and 1 iron ingot, worn in the off hand (F swaps it there)."""
    if has_shield(bot):
        return False
    t0 = time.time()
    if not bot.count("shield"):
        if not bot.count("iron_ingot"):
            if not bot.count("raw_iron"):
                ap.mine_ores(bot, ["iron_ore", "deepslate_iron_ore"], 1, "raw_iron", budget=900, y_band=(0, 60))
            if not bot.count("coal"):
                ap.mine_ores(bot, ["coal_ore", "deepslate_coal_ore"], 1, "coal", budget=600, y_band=(0, 70))
            if bot.count("raw_iron") and bot.count("coal"):
                if bot.count("furnace") == 0:
                    ap.with_table(bot, [("화로", "furnace", 1)])
                where = place_near(bot, "furnace")
                smelt(bot, where, "raw_iron", "coal", 1, "iron_ingot")
                pick_up_block(bot, where, tool="stone_pickaxe")
        if not bot.count("iron_ingot"):
            raise Stuck("shield: no iron ingot")
        if bot.count("#minecraft:planks") < 6:
            bot.craft("판자", "#minecraft:planks", 8)
        ap.with_table(bot, [("방패", "shield", 1)])
    if bot.count("shield") and bot.hold_item("shield"):
        controls.tap("f", hold=0.08)              # main hand <-> off hand
        time.sleep(0.5)
    ok = has_shield(bot)
    ap.record(bot, "r10_shield", ok=ok, minutes=round((time.time() - t0) / 60, 1))
    print(f"shield_up: off hand shield {ok}", flush=True)
    if ok:
        bot.snap("progress_r10_shield")
    return ok


def gold_up(bot):
    """Piglins camp the Nether side of the portal and shoot on sight (runs 109, 110, 112) unless the player wears
    gold. Short of 4 ingots for boots: one more gold ore from the overworld, smelted with coal."""
    GOLD_WORN[0] = "golden_" in bot.cmd(f"data get entity {bot.player} equipment")   # boots wear out (run 135)
    if GOLD_WORN[0]:
        return False
    have = bot.count("gold_nugget") + 9 * (bot.count("gold_ingot") + bot.count("raw_gold"))
    if have < 36 and not bot.count("iron_pickaxe"):
        # gold ore drops nothing to a stone pickaxe (run 136: 5 ores mined, 0 raw gold): an iron one first
        if bot.count("iron_ingot") < 3:      # run 138: slain by a piglin again with no gold: get the 3 iron
            if bot.count("raw_iron") < 3 - bot.count("iron_ingot"):
                ap.mine_ores(bot, ["iron_ore", "deepslate_iron_ore"], 3 - bot.count("iron_ingot"), "raw_iron",
                             budget=900, y_band=(0, 60))
            if not bot.count("coal"):
                ap.mine_ores(bot, ["coal_ore", "deepslate_coal_ore"], 2, "coal", budget=600, y_band=(0, 70))
            if bot.count("raw_iron") and bot.count("coal"):
                if bot.count("furnace") == 0:
                    ap.with_table(bot, [("화로", "furnace", 1)])
                where = place_near(bot, "furnace")
                smelt(bot, where, "raw_iron", "coal", bot.count("raw_iron"), "iron_ingot")
                pick_up_block(bot, where, tool="stone_pickaxe")
        if bot.count("iron_ingot") >= 3:
            drop_junk(bot, min_free=4)       # run 153: 33 of 36 slots full, planks and sticks came out +0
            ap.need_sticks(bot, 2)           # run 152: 3 ingots but no sticks, the pickaxe craft gave +0
            ap.with_table(bot, [("철 곡괭이", "iron_pickaxe", 1)])
        if not bot.count("iron_pickaxe"):
            print("gold_up: no iron pickaxe (3 ingots), skip gold", flush=True)
            return False
    if have < 36 and math.dist(cell(bot), GOLD_HINT) < 120:
        # privileged hint (RCON block scan, run 153): a gold cluster at y 20 under the portal; the blind search
        # spent 13 min at y 27-60 with a 16-block scan and found none
        print(f"gold_up: to the scanned gold at {GOLD_HINT} (privileged)", flush=True)
        try:
            tunnel_to(bot, *GOLD_HINT, stop=2, max_steps=120)
        except Stuck as e:
            print("gold_up: hint tunnel:", e, flush=True)
    if have < 36:
        ap.mine_ores(bot, ["gold_ore", "deepslate_gold_ore"], (36 - have + 8) // 9 + bot.count("raw_gold"),
                     "raw_gold", budget=1200, y_band=(-40, 30))
    if bot.count("raw_gold"):
        if bot.count("coal") < 1:
            ap.mine_ores(bot, ["coal_ore", "deepslate_coal_ore"], 1, "coal", budget=600, y_band=(0, 70))
        if bot.count("coal"):
            if bot.count("furnace") == 0:
                ap.with_table(bot, [("화로", "furnace", 1)])
            where = place_near(bot, "furnace")
            smelt(bot, where, "raw_gold", "coal", bot.count("raw_gold"), "gold_ingot")
            pick_up_block(bot, where, tool="stone_pickaxe")
    return gold_armor(bot)


def checklist(bot):
    """Pre-departure check asked for on 2026-12-18: pickaxes >= 2, blocks >= 64, a weapon, armor, food.
    Logged every attempt so a shortage shows up before it stops the run, not after."""
    eq = bot.cmd(f"data get entity {bot.player} equipment")
    st = {"pickaxes": sum(bot.count(p) for p in ("wooden_pickaxe", "stone_pickaxe", "iron_pickaxe", "diamond_pickaxe")),
          "blocks": sum(bot.count(b) for b in BRIDGE),
          "weapon": next((s for s in ("diamond_sword", "iron_sword", "stone_sword") if bot.count(s)), None),
          "armor": [k for k in ("head", "chest", "legs", "feet") if k + ":" in eq],
          "food": food_count(bot), "rods": bot.count("blaze_rod"), "pearls": bot.count("ender_pearl"),
          "eyes": bot.count("ender_eye")}
    missing = [k for k, ok in (("pickaxes", st["pickaxes"] >= 2), ("blocks", st["blocks"] >= 64),
                               ("weapon", st["weapon"]), ("armor", st["armor"]), ("food", st["food"] > 0)) if not ok]
    print(f"checklist: {st} missing {missing}", flush=True)
    ap.record(bot, "checklist", missing=missing, **{k: v for k, v in st.items() if k != "armor"}, armor=len(st["armor"]))
    return missing


def dragon_path(bot):
    """Rods, pearls, home, eyes: each step skipped when already done, so a restart picks up where it stopped."""
    for attempt in range(1000):   # run 199: camp deaths cost 10 s each, 30 attempts ran out overnight (run 198)
        GOLD_WORN[0] = "golden_" in bot.cmd(f"data get entity {bot.player} equipment")   # worn-out boots: piglins
        try:
            q = bot.pos()
            if dimension(bot) == "overworld" and math.hypot(q[0] + 1259, q[2] - 1093) < 40 and \
                    bot.is_block(-1259, 3, 1093, "end_portal"):
                # died in the End: the spawnpoint is the portal room, the portal is lit, step back in
                print("dragon: back into the lit End portal", flush=True)
                tunnel_to(bot, -1259, 3, 1090, stop=0, max_steps=20)
                bot.walk_to(-1258.5, 1093.5, stop=0.2, timeout=10, dig=False)
                time.sleep(8)
            if dimension(bot) == "the_end":
                if dragon_fight2(bot):
                    break
                continue
            checklist(bot)
            if not bot.count("stone_pickaxe") and not bot.count("iron_pickaxe") and not bot.count("wooden_pickaxe"):
                p = bot.pos()
                if dimension(bot) == "the_nether" and math.hypot(p[0] + 66, p[2] + 75) < 4:
                    # run 170: by the Nether frame every table spot was the obsidian or the portal: step off
                    bot.walk_to(-63.5, -71.5, stop=0.5, timeout=8)
                ap.ensure_pickaxe(bot, spare=8)
            if dimension(bot) == "overworld" and bot.count("ender_eye") < EYES_NEED and \
                    (bot.count("blaze_rod") < 6 or bot.count("ender_pearl") < EYES_NEED):
                try:
                    armor_up(bot)
                except (Stuck, NoTool) as e:
                    print(f"armor_up: {e}", flush=True)
                try:
                    gold_up(bot)
                except (Stuck, NoTool) as e:
                    print(f"gold_up: {e}", flush=True)
                try:
                    shield_up(bot)
                except (Stuck, NoTool) as e:
                    print(f"shield_up: {e}", flush=True)
                # runs 160-185: 11 min hunts with 0 kills (land hunted out, slow overworld walking); a respawn fills
                # hunger and hoglins on the route drop porkchops: no overworld hunt
                if False and food_count(bot) < 6:          # run 119: died to a blaze at hp 3 with 1 beef, no food = no regen
                    try:
                        food_animals(bot, want=10, budget=600)   # run 180: roam for it (blaze camp needs regen)
                    except (Stuck, NoTool) as e:
                        print(f"food: {e}", flush=True)
                if bot.count("stone_pickaxe") < 10 and bot.count("cobblestone") >= 12:   # run 177: 8 wore out en route
                    # run 169: out of pickaxes by the blaze camp, no bunker could be dug
                    try:
                        drop_junk(bot, min_free=4)
                        ap.need_sticks(bot, 20)
                        ap.with_table(bot, [("돌 곡괭이", "stone_pickaxe", 10 - bot.count("stone_pickaxe"))])
                    except (Stuck, NoTool) as e:
                        print(f"pickaxes: {e}", flush=True)
                if food_count(bot) < 4 and bot.count("hay_block"):   # a hay bale is 3 bread
                    try:
                        bot.craft("밀", "wheat", 9 * bot.count("hay_block"))
                        ap.with_table(bot, [("빵", "bread", bot.count("wheat") // 3)])
                    except (Stuck, NoTool) as e:
                        print(f"bread: {e}", flush=True)
                # runs 160-161: no animals left by the portal (privileged count: 5 chickens in 500 blocks), the
                # gate held us at hunger 8 for good: go on, hoglins by the Nether portal drop porkchops
                if food_count(bot) < 4:
                    print(f"food: only {food_count(bot)}, hunger {food_level(bot)}: hoglins in the Nether", flush=True)
                p = bot.pos()
                if math.hypot(p[0] - PORTAL_OW[0], p[2] - PORTAL_OW[1]) > 8:   # respawned by the frame: no escape walk
                    surface(bot)
                elif sum(bot.count(i) for i in BRIDGE) < 128:
                    stockpile(bot, want=320, budget=600)          # the hill by the frame: cobblestone and dirt for the bridges
                    bot.walk_to(-519.5, -463.5, stop=0.4, timeout=20, dig=False)
                enter_portal_overworld(bot)
            if dimension(bot) == "the_nether" and "chest:" not in bot.cmd(f"data get entity {bot.player} equipment") \
                    and bot.count("blaze_rod") < 6 and math.hypot(bot.pos()[0] + 624, bot.pos()[2] + 736) > 150:
                # run 196: the chestplate wore out at the camp; the spawnpoint is the camp, so stay and hunt
                print("dragon: no armor, home for iron first", flush=True)
                nether_home(bot)
                continue
            if dimension(bot) == "the_nether":
                try:
                    gold_armor(bot)
                except Stuck as e:
                    print(f"gold_armor: {e}", flush=True)
                if bot.count("blaze_rod") < 6:
                    blaze_rods(bot, want=6)   # 6 rods = 12 powder = 12 eyes: no time on a spare
                if bot.count("ender_pearl") < EYES_NEED:
                    ender_pearls(bot, want=EYES_NEED)
                if bot.count("blaze_rod") >= 6 and bot.count("ender_pearl") >= EYES_NEED:
                    # 2x2 recipes: the eyes are made right here, no 750-block walk back to the portal first
                    ender_eyes(bot)
                    if bot.count("ender_eye") >= EYES_NEED:
                        ap.record(bot, "r10_ready_for_stronghold", eyes=bot.count("ender_eye"))
                        stronghold_portal(bot)
            if dimension(bot) == "overworld" and bot.count("ender_eye") < EYES_NEED and \
                    bot.count("blaze_rod") >= 6 and bot.count("ender_pearl") >= EYES_NEED:
                ender_eyes(bot)
            if bot.count("ender_eye") >= EYES_NEED and dimension(bot) == "overworld":
                ap.record(bot, "r10_ready_for_stronghold", eyes=bot.count("ender_eye"))
                end_kit(bot)
                stronghold_portal(bot)
            if dimension(bot) == "the_end" and dragon_fight2(bot):
                break
        except (Died, NoTool, Stuck) as e:
            print(f"dragon attempt {attempt}: {type(e).__name__}: {e}; going on", flush=True)
            ap.record(bot, "r10_attempt_failed", attempt=attempt, error=str(e), deaths=deaths(bot))
            if "unbreakable block" in str(e) and dimension(bot) == "overworld" and \
                    math.hypot(bot.pos()[0] - PORTAL_OW[0], bot.pos()[2] - PORTAL_OW[1]) < 4 and bot.pos()[1] > 69:
                # run 137: standing on the portal's obsidian top; walk_to refuses the 4-block drop: step off south
                bot.look(0.0, 10.0, tol=6)
                controls.key("w", True); time.sleep(0.7); controls.key("w", False)
                time.sleep(1.0)
                print(f"dragon: stepped off the portal top to {cell(bot)}", flush=True)
            if "open drop below" in str(e):      # run 131: on top of our own 6-high pillar by the portal, 8
                for _ in range(8):               # attempts burnt in 20 s: dig the pillar away under the feet
                    x, y, z = cell(bot)
                    if y <= 66 or not bot.solid(x, y - 1, z) or dangerous_near(bot, x, y - 1, z) or bot.solid(x, y - 2, z) and \
                            bot.solid(x, y - 3, z) and not any(bot.is_block(x, y - 1, z, b) for b in BRIDGE):
                        break
                    try:
                        bot.mine(x, y - 1, z, collect=True, timeout=8)
                    except Stuck:
                        break
                    time.sleep(0.5)
                print(f"dragon: dug down to {cell(bot)}", flush=True)
            controls.release_all()
            bot.ensure_world()
            time.sleep(2)


def main():
    import threading, traceback           # a silent hang shows where it waits: stack to stderr every 5 min
    main_id = threading.get_ident()          # (a Python thread: faulthandler's C dump crashed the process once)

    def _stack_dump():
        while True:
            time.sleep(300)
            f = sys._current_frames().get(main_id)
            if f is not None:
                print("--- stack at", time.strftime("%H:%M:%S"), file=sys.stderr, flush=True)
                traceback.print_stack(f, limit=8, file=sys.stderr)
                sys.stderr.flush()
    threading.Thread(target=_stack_dump, daemon=True).start()
    ap.NIGHT_HOOK = night_guard
    def mine_guard(b):                       # underground: eat when hungry (health only heals with food),
        if food_level(b) < 14 and food_count(b):   # then deal with mobs close enough to reach us
            eat(b, below=19)
        return defend(b, r=6)
    ap.MOB_HOOK = mine_guard
    bot = Bot()
    def walk_guard(b):                       # Nether bridges: a hoglin or a fireball mid-walk threw us off (run 129)
        if not GUARD_WALKS[0]:
            return False
        return ghast_guard(b) or hoglin_guard(b)
    bot.walk_hook = walk_guard
    legit_rules(bot)
    bot.ensure_world()
    what = sys.argv[1] if len(sys.argv) > 1 else "food"
    t0 = time.time()
    if what == "recover":            # died with keep_inventory off: tools again, walk back, pick the gear up
        if len(sys.argv) >= 5:           # the gear is where an earlier death left it, not the last one
            x, y, z = map(int, sys.argv[2:5])
        else:
            d = bot.cmd(f"data get entity {bot.player} LastDeathLocation")
            x, y, z = map(int, re.search(r"pos: \[I; (-?\d+), (-?\d+), (-?\d+)\]", d).groups())
        for attempt in range(6):        # a death on the way starts over from the tools, without a restart by hand
            try:
                while night_guard(bot):
                    pass
                if not bot.count("stone_sword"):
                    stone_tools(bot)
                if food_level(bot) < 18 and bot.count("rotten_flesh"):     # reach 18 so health regenerates
                    bot.hold_item("rotten_flesh"); controls.right(True); time.sleep(1.9); controls.right(False)
                if dimension(bot) != "the_nether":
                    surface(bot)
                ap.record(bot, "r8_restart_tools", minutes=round((time.time() - t0) / 60, 1), attempt=attempt)
                if dimension(bot) != "the_nether":
                    enter_portal_overworld(bot)
                break
            except (Died, NoTool, Stuck) as e:
                print(f"recover attempt {attempt}: {type(e).__name__}: {e}; starting over", flush=True)
                ap.record(bot, "r8_attempt_failed", attempt=attempt, error=str(e), deaths=deaths(bot))
                bot.ensure_world()
                time.sleep(2)
        else:
            raise Stuck("six attempts failed on the way to the portal")
        recover_drops(bot, x, y, z)
        tunnel_to(bot, PORTAL_NE[0], PORTAL_NE[1], PORTAL_NE[2], stop=1, max_steps=60)   # wait by the portal
        ap.record(bot, "r8_recovered", minutes=round((time.time() - t0) / 60, 1))
    elif what == "regear":           # the diamond gear is lost: iron gear and gold boots again, then the Nether
        for attempt in range(1000):   # run 199: camp deaths cost 10 s each, 30 attempts ran out overnight (run 198)
            try:
                if dimension(bot) == "the_nether":
                    break
                ironed = bot.count("iron_chestplate") or bot.count("diamond_chestplate")   # armor points change with gold boots
                drop_junk(bot, min_free=8)          # a full bag picks nothing up: no meat from the hunt
                if ironed and bot.count("cobblestone") + bot.count("cobbled_deepslate") >= 6:
                    ap.ensure_pickaxe(bot)          # iron sword and pickaxe wear out: stone ones in one go
                if not ironed and not bot.count("iron_pickaxe") and not bot.count("stone_pickaxe"):
                    if dimension(bot) != "the_nether":
                        surface(bot)
                    p = bot.pos()            # the respawn swamp drowns us: start over in the forest of rounds 1-3
                    if math.hypot(p[0] - ap.FOREST[0], p[2] - ap.FOREST[1]) > 40:
                        print(f"regear: walking to the forest {ap.FOREST}", flush=True)
                        travel_hunt(bot, *ap.FOREST)
                    stone_tools(bot)
                    ap.record(bot, "r9_stone", minutes=round((time.time() - t0) / 60, 1), attempt=attempt)
                if not ironed:
                    if bot.count("stick") < 8:       # stone pickaxes wear out in the mine: sticks for 4 more
                        if bot.count("#minecraft:logs") < 2 and bot.count("#minecraft:planks") < 4:
                            surface(bot)                 # only without wood in the bag: trees are up there
                            ap.get_logs(bot, 3)
                        if bot.count("#minecraft:planks") < 4:
                            bot.craft("판자", "#minecraft:planks", 4 * bot.count("#minecraft:logs"))
                        bot.craft("막대기", "stick", 8)
                    if food_count(bot) < 6 and cell(bot)[1] > 55:   # no food = no healing; only a look around
                        food_animals(bot, want=6, budget=240)          # from the surface, not a climb back up     # this forest has few animals: a short look only
                    site = dry_mine_site(bot) if cell(bot)[1] > 55 else None   # already down in a mine: stay
                    if site:
                        ap.record(bot, "r9_mine_site", site=site, privileged="block sample for water and lava")
                        print(f"regear: mining site {site}", flush=True)
                        travel_hunt(bot, *site)
                    ap.round_iron(bot, want=16)      # pickaxe, sword, chestplate, bucket: enough for the dragon path
                    ap.record(bot, "r9_iron", minutes=round((time.time() - t0) / 60, 1),
                              armor=bot.strength()["armor"], attempt=attempt)
                if DIAMONDS and not bot.count("diamond_sword"):   # off: 20 diamonds cost hours, iron does the job
                    ap.round_diamond(bot, want=20)
                    ap.record(bot, "r9_diamond", minutes=round((time.time() - t0) / 60, 1),
                              armor=bot.strength()["armor"], sword=bot.count("diamond_sword"), attempt=attempt)
                if not bot.count("golden_boots"):
                    gold_boots(bot)
                    ap.record(bot, "r9_gold", minutes=round((time.time() - t0) / 60, 1),
                              armor=bot.strength()["armor"], attempt=attempt)
                surface(bot)
                if food_count(bot) < 5:          # keep_inventory: a few cooked items last the walk
                    food_animals(bot)
                enter_portal_overworld(bot)
                ap.record(bot, "r9_nether", minutes=round((time.time() - t0) / 60, 1), dim=dimension(bot),
                          armor=bot.strength()["armor"])
                break
            except (Died, NoTool, Stuck) as e:
                print(f"regear attempt {attempt}: {type(e).__name__}: {e}; going on", flush=True)
                ap.record(bot, "r9_attempt_failed", attempt=attempt, error=str(e), deaths=deaths(bot))
                controls.release_all()
                bot.ensure_world()
                time.sleep(2)
        # the old drop spot (-56, 39, -67) is skipped: items despawn and that tunnel killed us twice
        dragon_path(bot)                 # straight on: no stop between the gear and the dragon path
    elif what in ("return", "portal"):           # back to the portal on foot after a death (respawn point is in the overworld)
        if what == "return":
            food_animals(bot)
            eat(bot, below=19)
        while True:                     # time spent waiting for the window is not progress: keep going
            try:
                drop_junk(bot)
                ap.ensure_pickaxe(bot, spare=3)          # pickaxes wear out on the way: craft stone ones
                if ap.travel(bot, -519, -465, budget=1800):
                    break
            except NoTool:
                print("pickaxe broke, crafting a new one", flush=True)
        bot.walk_to(-519.5, -464.5, stop=0.3, timeout=20)
        for _ in range(20):
            time.sleep(1)
            if dimension(bot) == "the_nether":
                break
        ap.record(bot, "r8_return", minutes=round((time.time() - t0) / 60, 1), dim=dimension(bot))
    elif what == "dragon":
        dragon_path(bot)
    elif what == "food":
        hunt(bot, "hoglin", "porkchop", 8, budget=900, shot="progress_r8_hoglin")
        cook(bot)
        eat(bot, below=19)
        ap.record(bot, "r8_food", food=food_level(bot), cooked=bot.count("cooked_porkchop"))
    elif what == "warped":
        tx, tz = int(sys.argv[2]), int(sys.argv[3])
        nether_tunnel(bot, tx, tz)
        surface_up(bot)
        bot.snap("progress_r8_warped_forest")
        ap.record(bot, "r8_warped", minutes=round((time.time() - t0) / 60, 1), biome_ok=in_biome(bot, "warped_forest"))
    elif what == "pearls":
        hunt(bot, "enderman", "ender_pearl", int(sys.argv[2]), budget=3600, shot="progress_r8_enderman")
        bot.snap("progress_r8_pearls")
    bot.close()


if __name__ == "__main__":
    main()
