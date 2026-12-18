"""PPO from pixels on the real Minecraft client (stage 2: break the log in front of you).

train : python train_pixel_ppo.py --steps 100000
eval  : python train_pixel_ppo.py --eval runs/pixel_ppo/best.pt --episodes 30
        (also runs the random and always-attack baselines with the same seeds)
The game window must stay in front; the run stops safely if it loses focus.
"""
import argparse
import json
import os
import time
from collections import deque

import imageio
import numpy as np
import torch
import torch.nn as nn
from PIL import Image, ImageDraw
from torch.distributions import Categorical

from mcrl import controls
from mcrl.pixel_env import ACTION_SETS, PixelLogEnv
from mcrl import craft_env


def make_env(args, seed, shaping=0.0):
    """log: break the trunk (pixel_env). planks / table: craft in the inventory screen (craft_env)."""
    if args.task == "combat":
        from mcrl.combat_env import CombatEnv
        return CombatEnv(mob=args.mob, gear=args.gear, seed=seed, max_steps=args.max_steps, turn_px=args.turn_px,
                         action_set=args.action_set)
    if args.task == "world":
        from mcrl.world_env import WorldLogEnv
        return WorldLogEnv(seed=seed, max_steps=args.max_steps, turn_px=args.turn_px, tool=None if args.tool == "none" else args.tool,
                           action_set=args.action_set)
    if args.task == "log":
        return PixelLogEnv(seed=seed, max_steps=args.max_steps, turn_px=args.turn_px, tool=None if args.tool == "none" else args.tool,
                           action_set=args.action_set, shaping=shaping, gamma=args.gamma, phi=args.phi)
    return craft_env.CraftEnv(task=args.task, max_steps=args.max_steps, shaping=shaping, gamma=args.gamma,
                              start=args.start, seed=seed)


def action_names(args):
    return ACTION_SETS[args.action_set] if args.task in ("log", "world", "combat") else craft_env.ACTIONS
from mcrl.ppo import layer


class CnnActorCritic(nn.Module):
    """Nature-DQN style encoder over 4 stacked RGB frames (12 x 84 x 84)."""

    def __init__(self, n_actions, in_ch=12):
        super().__init__()
        self.enc = nn.Sequential(
            nn.Conv2d(in_ch, 32, 8, 4), nn.ReLU(), nn.Conv2d(32, 64, 4, 2), nn.ReLU(),
            nn.Conv2d(64, 64, 3, 1), nn.ReLU(), nn.Flatten(), layer(64 * 7 * 7, 512), nn.ReLU())
        self.pi = layer(512, n_actions, 0.01)
        self.v = layer(512, 1, 1.0)

    def forward(self, obs):                      # obs uint8 [B, 84, 84, 12]
        h = self.enc(obs.permute(0, 3, 1, 2).float() / 255.0)
        return self.pi(h), self.v(h).squeeze(-1)


class VideoLog:
    """Full-resolution frames with a HUD: goal, action, return. One MP4 per recorded episode."""

    def __init__(self, folder):
        self.folder, self.writer = folder, None
        os.makedirs(folder, exist_ok=True)

    def start(self, name):
        self.writer = imageio.get_writer(os.path.join(self.folder, name), fps=5, codec="libx264",
                                         quality=7, macro_block_size=1)

    def add(self, env, action, ret, step):
        if self.writer is None:
            return
        img = Image.fromarray(env.screen.grab_full())
        d = ImageDraw.Draw(img, "RGBA")
        d.rectangle([8, 8, 330, 92], fill=(0, 0, 0, 140))
        d.text((16, 14), "goal: break the log in front", fill="white")
        d.text((16, 38), f"step {step}  action: {env.actions[action]}", fill="white")
        d.text((16, 62), f"return: {ret:+.3f}", fill="white")
        self.writer.append_data(np.asarray(img))

    def stop(self):
        if self.writer is not None:
            self.writer.close()
            self.writer = None


def run_episode(env, policy, video=None, name=None):
    obs, done, ret, info = env.reset(), False, 0.0, {}
    if video and name:
        video.start(name)
    while not done:
        a = policy(obs)
        obs, r, done, info = env.step(a)
        ret += r
        if video:
            video.add(env, a, ret, env.steps)
    if video:
        video.stop()
    return ret, info


def evaluate(args):
    device = "cuda" if torch.cuda.is_available() else "cpu"
    acts = action_names(args)
    model = CnnActorCritic(len(acts)).to(device)
    model.load_state_dict(torch.load(args.eval, map_location=device))
    model.eval()

    def ppo(o):
        with torch.no_grad():
            logits, _ = model(torch.as_tensor(o[None], device=device))
        return int(Categorical(logits=logits).sample())

    rng = np.random.default_rng(1)
    policies = {"ppo": ppo, "random": lambda o: int(rng.integers(len(acts)))}
    if "attack" in acts:
        policies["always_attack"] = lambda o: acts.index("attack")
    out = os.path.join(os.path.dirname(args.eval), "eval")
    video = VideoLog(os.path.join(out, "videos"))
    report = {}
    for name, pol in policies.items():
        env = make_env(args, args.eval_seed)   # same unseen start positions for every policy
        res = [run_episode(env, pol, video, f"{name}_{i:02d}.mp4" if i < 3 else None)[1]
               for i in range(args.episodes)]
        env.close()
        wins = [r for r in res if r["success"]]
        report[name] = {"success": len(wins), "episodes": len(res),
                        "mean_steps_success": float(np.mean([r["length"] for r in wins])) if wins else None}
        print(name, report[name], flush=True)
    json.dump(report, open(os.path.join(out, "eval.json"), "w"), indent=1)


def train(args):
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(args.seed)
    os.makedirs(args.out, exist_ok=True)
    json.dump(vars(args), open(os.path.join(args.out, "config_resume.json" if args.init else "config.json"), "w"), indent=1)
    log = open(os.path.join(args.out, "log.jsonl"), "a")
    video = VideoLog(os.path.join(args.out, "videos"))

    env = make_env(args, args.seed, args.shaping)
    model = CnnActorCritic(len(env.actions)).to(device)
    if args.init:                    # resume after an interruption: weights only, the Adam state starts fresh
        model.load_state_dict(torch.load(args.init, map_location=device))
    opt = torch.optim.Adam(model.parameters(), lr=args.lr, eps=1e-5)
    T = args.rollout
    buf_obs = torch.zeros((T, 84, 84, 12), dtype=torch.uint8, device=device)
    buf_a, buf_logp, buf_r, buf_d, buf_v = (torch.zeros(T, device=device) for _ in range(5))

    obs, ep, ep_ret, recent, best = env.reset(), 0, 0.0, deque(maxlen=50), -1.0
    if args.init:                    # keep counting episodes where the interrupted run stopped
        ep = sum(1 for l in open(os.path.join(args.out, "log.jsonl"), encoding="utf-8") if '"episode"' in l)
    counts = np.zeros(len(env.actions), dtype=int)       # actions taken in the current episode
    t0, step = time.time(), args.start_step
    try:
        while step < args.steps:
            for t in range(T):
                with torch.no_grad():
                    logits, v = model(torch.as_tensor(obs[None], device=device))
                dist = Categorical(logits=logits)
                a = dist.sample()
                buf_obs[t] = torch.as_tensor(obs, device=device)
                buf_a[t], buf_logp[t], buf_v[t] = a, dist.log_prob(a), v
                obs, r, done, info = env.step(int(a))
                video.add(env, int(a), ep_ret + r, env.steps)
                buf_r[t], buf_d[t] = r, float(done)
                ep_ret += r
                counts[int(a)] += 1
                step += 1
                if args.shaping_anneal:          # fade the aim bonus out so late training sees only the true reward
                    env.shaping = args.shaping * max(0.0, 1.0 - step / args.shaping_anneal)
                if done:
                    recent.append((info["success"], info["length"]))
                    rec = {"episode": ep, "step": step, "success": info["success"], "length": info["length"],
                           "return": round(ep_ret, 3), "minutes": round((time.time() - t0) / 60, 1),
                           "actions": counts.tolist(), "on_log_frac": info.get("on_log_frac")}
                    rec.update({k: info[k] for k in ("dealt", "taken", "died") if k in info})   # combat task
                    counts[:] = 0
                    log.write(json.dumps(rec) + "\n")
                    log.flush()
                    video.stop()
                    ep += 1
                    ep_ret = 0.0
                    obs = env.reset()
                    if ep % args.video_every == 0:
                        video.start(f"train_ep{ep:05d}.mp4")

            # PPO update on the rollout just collected; release keys so nothing happens in game meanwhile
            controls.release_all()
            env.attack_held = False
            with torch.no_grad():
                _, last_v = model(torch.as_tensor(obs[None], device=device))
            adv = torch.zeros(T, device=device)
            gae = 0.0
            for t in reversed(range(T)):
                nv = last_v[0] if t == T - 1 else buf_v[t + 1]
                nonterm = 1.0 - buf_d[t]
                delta = buf_r[t] + args.gamma * nv * nonterm - buf_v[t]
                gae = delta + args.gamma * args.lam * nonterm * gae
                adv[t] = gae
            ret = adv + buf_v
            adv = (adv - adv.mean()) / (adv.std() + 1e-8)
            update_start = time.time()
            for _ in range(args.epochs):
                for idx in torch.randperm(T, device=device).split(args.minibatch):
                    logits, v = model(buf_obs[idx])
                    dist = Categorical(logits=logits)
                    ratio = (dist.log_prob(buf_a[idx]) - buf_logp[idx]).exp()
                    pg = torch.max(-adv[idx] * ratio, -adv[idx] * ratio.clamp(1 - 0.2, 1 + 0.2)).mean()
                    loss = pg + 0.5 * (v - ret[idx]).pow(2).mean() - args.ent * dist.entropy().mean()
                    opt.zero_grad()
                    loss.backward()
                    nn.utils.clip_grad_norm_(model.parameters(), 0.5)
                    opt.step()
            s = np.array(recent, dtype=float) if recent else np.zeros((1, 2))
            rec = {"update_at_step": step, "success_last50": round(s[:, 0].mean(), 3),
                   "len_last50": round(s[:, 1].mean(), 1), "update_seconds": round(time.time() - update_start, 2),
                   "minutes": round((time.time() - t0) / 60, 1)}
            print(json.dumps(rec), flush=True)
            log.write(json.dumps(rec) + "\n")
            torch.save(model.state_dict(), os.path.join(args.out, "latest.pt"))
            if len(recent) >= 20 and rec["success_last50"] >= best:
                best = rec["success_last50"]
                torch.save(model.state_dict(), os.path.join(args.out, "best.pt"))
            obs = env.reset()            # the game kept running during the update, start clean
            ep_ret = 0.0
            counts[:] = 0
    finally:
        video.stop()
        env.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default="log", choices=["log", "world", "combat", "planks", "table"])
    ap.add_argument("--mob", default="zombie", help="combat: mob to summon")
    ap.add_argument("--gear", default="iron", choices=["none", "wood", "stone", "iron", "diamond"], help="combat: gear tier given at reset")
    ap.add_argument("--start", default="random", choices=["random", "hotbar"], help="craft tasks: cursor start cell")
    ap.add_argument("--steps", type=int, default=100_000)
    ap.add_argument("--rollout", type=int, default=512)
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--minibatch", type=int, default=128)
    ap.add_argument("--lr", type=float, default=2.5e-4)
    ap.add_argument("--gamma", type=float, default=0.99)
    ap.add_argument("--lam", type=float, default=0.95)
    ap.add_argument("--ent", type=float, default=0.01)
    ap.add_argument("--max-steps", type=int, default=150)
    ap.add_argument("--turn-px", type=int, default=100)
    ap.add_argument("--action-set", default="full", choices=["full", "basic"])
    ap.add_argument("--tool", default="iron_axe", help="item in hand at reset; 'none' for bare hand (about 3 s per oak log)")
    ap.add_argument("--shaping", type=float, default=0.0,
                    help="weight of the potential-based aim reward (privileged, reward only); 0 = sparse task reward")
    ap.add_argument("--shaping-anneal", type=int, default=0,
                    help="if > 0, shaping falls linearly from --shaping to 0 at this step")
    ap.add_argument("--phi", default="v2", choices=["v1", "v2"], help="aim potential version (see mcrl/pixel_env.py)")
    ap.add_argument("--init", default=None, help="resume from these weights")
    ap.add_argument("--start-step", type=int, default=0, help="step count already done when resuming")
    ap.add_argument("--video-every", type=int, default=25)
    ap.add_argument("--out", default="runs/pixel_ppo")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--eval", default=None)
    ap.add_argument("--eval-seed", type=int, default=777)
    ap.add_argument("--episodes", type=int, default=30)
    args = ap.parse_args()
    evaluate(args) if args.eval else train(args)


if __name__ == "__main__":
    main()
