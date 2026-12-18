"""Train a PPO agent that walks to a hay column in Minecraft and breaks it.

Needs the local server running (see README) before starting.
"""
import argparse
import json
import os
import time
from collections import deque

import numpy as np
import torch

from mcrl.env import N_ACTIONS, OBS_DIM, MinecraftVecEnv
from mcrl.ppo import ActorCritic, RolloutBuffer, ppo_update


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bots", type=int, default=8)
    ap.add_argument("--total-steps", type=int, default=200_000)
    ap.add_argument("--rollout", type=int, default=128)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--gamma", type=float, default=0.99)
    ap.add_argument("--lam", type=float, default=0.95)
    ap.add_argument("--ent", type=float, default=0.01)
    ap.add_argument("--max-steps", type=int, default=200)
    ap.add_argument("--out", default="runs/ppo")
    ap.add_argument("--resume", default=None)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    os.makedirs(args.out, exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    env = MinecraftVecEnv(n_bots=args.bots, max_steps=args.max_steps, seed=args.seed)
    model = ActorCritic(OBS_DIM, N_ACTIONS).to(device)
    if args.resume:
        model.load_state_dict(torch.load(args.resume, map_location=device))
    opt = torch.optim.Adam(model.parameters(), lr=args.lr, eps=1e-5)
    buf = RolloutBuffer(args.rollout, args.bots, OBS_DIM, device)
    json.dump(vars(args), open(os.path.join(args.out, "config.json"), "w"), indent=1)
    log = open(os.path.join(args.out, "log.jsonl"), "a")

    obs = torch.tensor(env.reset(), device=device)
    done = torch.zeros(args.bots, device=device)
    recent = deque(maxlen=100)
    ep_ret = np.zeros(args.bots)
    n_updates = args.total_steps // (args.rollout * args.bots)
    global_step, t0, best = 0, time.time(), -1.0

    try:
        for update in range(1, n_updates + 1):
            for g in opt.param_groups:
                g["lr"] = args.lr * (1 - (update - 1) / n_updates)
            for t in range(args.rollout):
                buf.obs[t], buf.dones[t] = obs, done
                with torch.no_grad():
                    action, logp, _, value = model.act(obs)
                buf.actions[t], buf.logp[t], buf.values[t] = action, logp, value
                next_obs, reward, d, infos = env.step(action.cpu().numpy())
                buf.rewards[t] = torch.tensor(reward, device=device)
                ep_ret += reward
                for i, info in enumerate(infos):
                    if info:
                        recent.append((info["success"], info["length"], ep_ret[i]))
                        ep_ret[i] = 0
                obs = torch.tensor(next_obs, device=device)
                done = torch.tensor(d, dtype=torch.float32, device=device)
                global_step += args.bots

            with torch.no_grad():
                last_value = model.value(obs)
            adv, ret = buf.advantages(last_value, done, args.gamma, args.lam)
            stats = ppo_update(model, opt, buf, adv, ret, ent_coef=args.ent)

            rec = {"update": update, "step": global_step, "minutes": round((time.time() - t0) / 60, 1),
                   "sps": round(global_step / (time.time() - t0), 1), **stats}
            if recent:
                s = np.array(recent, dtype=np.float64)
                rec.update(success=round(s[:, 0].mean(), 3), ep_len=round(s[:, 1].mean(), 1),
                           ep_return=round(s[:, 2].mean(), 2), episodes=len(recent))
                if len(recent) >= 20 and rec["success"] >= best:
                    best = rec["success"]
                    torch.save(model.state_dict(), os.path.join(args.out, "best.pt"))
            print(json.dumps(rec), flush=True)
            log.write(json.dumps(rec) + "\n")
            log.flush()
            torch.save(model.state_dict(), os.path.join(args.out, "latest.pt"))
    finally:
        env.close()


if __name__ == "__main__":
    main()
