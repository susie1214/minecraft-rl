"""Check the inventory cursor grid of mcrl/craft_env.py on the real client.

1. opens the inventory, saves a screenshot with every cursor cell marked (results/craft/calibration.png)
2. plays a scripted solution (log to crafting grid, shift-click the result) and reports whether planks appeared
Run only when no trainer is using the game.
"""
import os
import time

from PIL import Image, ImageDraw

from mcrl.craft_env import CraftEnv

os.makedirs("results/craft", exist_ok=True)
env = CraftEnv(task="planks", start="hotbar", seed=1)
obs = env.reset()
r = env.screen.region()
left, top, s = env.geometry()
print("window", r, "gui scale", s, "panel open", env.inventory_open())
img = Image.fromarray(env.screen.grab_full())
d = ImageDraw.Draw(img)
for row in range(6):
    for col in range(9):
        x, y = env.cell_xy(row, col)
        x, y = x - r["left"], y - r["top"]
        d.ellipse((x - 3, y - 3, x + 3, y + 3), outline=(255, 0, 0), width=2)
img.save("results/craft/calibration.png")
Image.fromarray(obs[..., -3:]).resize((336, 336), Image.NEAREST).save("results/craft/policy_view.png")

# scripted solution from the start cell (hotbar, on the log): click, go to crafting cell (row 0, col 5), click,
# go to result (col 8), shift-click
A = {n: i for i, n in enumerate(env.actions)}
plan = ["click"] + ["up"] * 5
col = env.cursor[1]
plan += (["right"] * (5 - col)) if col <= 5 else (["left"] * (col - 5))
plan += ["click", "right", "right", "right", "shift_click"]
for name in plan:
    obs, rew, done, info = env.step(A[name])
    print(f"{name:12s} reward {rew:+.3f} log_in_inv {env.count('oak_log')} planks {env.count('oak_planks')}")
    if done:
        break
print("scripted result:", info)
Image.fromarray(obs[..., -3:]).resize((336, 336), Image.NEAREST).save("results/craft/policy_view_end.png")
env._ensure_inventory(False)
env.close()
