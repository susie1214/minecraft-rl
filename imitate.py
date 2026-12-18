"""Learn a combat skill from a scripted demonstrator, then hand it to PPO.

1. collect : the teacher (mcrl/combat_env.py teacher_action, privileged positions) plays; frames + its actions are saved
2. bc      : behaviour cloning, the pixel policy (same CNN as train_pixel_ppo.py) learns to predict the teacher's action
3. dagger  : the student plays, the teacher labels every visited frame, the data is added and the student retrained
             (DAgger, Ross et al. 2011), so the student also learns how to recover from its own mistakes
Each round prints the student's success rate on fresh episodes. The final weights start PPO with --init.

python imitate.py --mob cow --gear iron --out runs/imit_cow --rounds 4
"""
import argparse
import json
import os
import time

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torch.distributions import Categorical

from mcrl.combat_env import CombatEnv
from train_pixel_ppo import CnnActorCritic

MILESTONES = {1, 10, 100, 1000}


def run(env, model, episodes, device, beta, rng, shots, tag):
    """Play episodes. Each step the teacher labels the frame; the student acts with probability 1 - beta."""
    obs_l, act_l, results = [], [], []
    for _ in range(episodes):
        obs, done = env.reset(), False
        while not done:
            label = env.teacher_action()
            if model is None or rng.random() < beta:
                a = label
            else:
                with torch.no_grad():
                    logits, _ = model(torch.as_tensor(obs[None], device=device))
                a = int(Categorical(logits=logits).sample())
            obs_l.append(obs)
            act_l.append(label)
            obs, _, done, info = env.step(a)
        results.append(info)
        if info["success"]:
            shots["kills"] += 1
            if shots["kills"] in MILESTONES:
                Image.fromarray(env.screen.grab_full()).save(os.path.join(shots["dir"], f"{tag}_kill{shots['kills']:04d}.png"))
    return np.stack(obs_l), np.array(act_l), results


def fit(model, X, Y, device, epochs=6, batch=128, lr=2.5e-4):
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    n = len(X)
    w = np.bincount(Y, minlength=model.pi.out_features).astype(float)
    weight = torch.as_tensor(1.0 / np.maximum(w, 1) * n / len(w[w > 0]), dtype=torch.float32, device=device)  # class balance
    weight = weight.clamp(max=10.0)
    for ep in range(epochs):
        perm, tot = np.random.permutation(n), 0.0
        for i in range(0, n, batch):
            idx = perm[i:i + batch]
            logits, _ = model(torch.as_tensor(X[idx], device=device))
            loss = nn.functional.cross_entropy(logits, torch.as_tensor(Y[idx], device=device), weight=weight)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += loss.item() * len(idx)
        print(f"  bc epoch {ep} loss {tot / n:.3f}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mob", default="cow")
    ap.add_argument("--gear", default="iron")
    ap.add_argument("--max-steps", type=int, default=150)
    ap.add_argument("--demo-episodes", type=int, default=60)
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--round-episodes", type=int, default=30)
    ap.add_argument("--out", default="runs/imit_cow")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    shots = {"kills": 0, "dir": os.path.join("results", "milestones")}
    os.makedirs(shots["dir"], exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    rng = np.random.default_rng(args.seed)
    env = CombatEnv(mob=args.mob, gear=args.gear, max_steps=args.max_steps, seed=args.seed)
    model = CnnActorCritic(len(env.actions)).to(device)
    log = open(os.path.join(args.out, "log.jsonl"), "a")
    tag = f"{args.mob}_{args.gear}"
    t0 = time.time()

    def record(stage, res):
        wins = [r for r in res if r["success"]]
        rec = {"stage": stage, "episodes": len(res), "success": len(wins),
               "mean_len": round(float(np.mean([r["length"] for r in wins])), 1) if wins else None,
               "minutes": round((time.time() - t0) / 60, 1)}
        print(json.dumps(rec), flush=True)
        log.write(json.dumps(rec) + "\n")
        log.flush()

    try:
        X, Y, res = run(env, None, args.demo_episodes, device, 1.0, rng, shots, tag + "_teacher")
        record("teacher", res)
        for r in range(args.rounds):
            fit(model, X, Y, device)
            torch.save(model.state_dict(), os.path.join(args.out, f"bc_round{r}.pt"))
            beta = max(0.0, 0.5 - 0.25 * r)              # teacher takes over less each round
            Xn, Yn, res = run(env, model, args.round_episodes, device, beta, rng, shots, tag + "_student")
            record(f"dagger{r}_beta{beta:.2f}", res)
            X, Y = np.concatenate([X, Xn]), np.concatenate([Y, Yn])
        fit(model, X, Y, device)
        torch.save(model.state_dict(), os.path.join(args.out, "bc_final.pt"))
        _, _, res = run(env, model, args.round_episodes, device, 0.0, rng, shots, tag + "_student")
        record("student_final", res)
    finally:
        env.close()


if __name__ == "__main__":
    main()
