"""Compare a trained PPO policy with a random policy and a scripted baseline on fresh arenas.

The scripted baseline turns toward the target, jumps forward and digs when the target
is in sight. It uses the same observation as the agent, so it is a fair upper reference.
"""
import argparse
import json
import math

import numpy as np
import torch

from mcrl.env import N_ACTIONS, OBS_DIM, MinecraftVecEnv
from mcrl.ppo import ActorCritic


def scripted(x):
    if x[6] > 0.5:
        return 6
    ang = math.degrees(math.atan2(x[1], x[0]))
    return 4 if ang > 20 else 3 if ang < -20 else 2


def run(env, policy, episodes):
    obs = env.reset()
    done_eps = []
    while len(done_eps) < episodes:
        obs, _, _, infos = env.step(policy(obs))
        done_eps += [i for i in infos if i]
    done_eps = done_eps[:episodes]
    return {"success": float(np.mean([e["success"] for e in done_eps])),
            "mean_steps": float(np.mean([e["length"] for e in done_eps])),
            "mean_steps_when_success": float(np.mean([e["length"] for e in done_eps if e["success"]] or [np.nan]))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="runs/ppo_reach/best.pt")
    ap.add_argument("--bots", type=int, default=8)
    ap.add_argument("--episodes", type=int, default=80)
    ap.add_argument("--greedy", action="store_true")
    ap.add_argument("--out", default="runs/ppo_reach/eval.json")
    args = ap.parse_args()

    model = ActorCritic(OBS_DIM, N_ACTIONS)
    model.load_state_dict(torch.load(args.model, map_location="cpu"))
    model.eval()

    def ppo(obs):
        with torch.no_grad():
            logits = model.actor(torch.tensor(obs))
        if args.greedy:
            return logits.argmax(-1).numpy()
        return torch.distributions.Categorical(logits=logits).sample().numpy()

    env = MinecraftVecEnv(n_bots=args.bots, seed=12345)
    report = {}
    try:
        for name, pol in [("ppo", ppo),
                          ("random", lambda o: np.random.randint(0, N_ACTIONS, len(o))),
                          ("scripted", lambda o: [scripted(x) for x in o])]:
            report[name] = run(env, pol, args.episodes)
            print(name, report[name], flush=True)
    finally:
        env.close()
    json.dump(report, open(args.out, "w"), indent=1)


if __name__ == "__main__":
    main()
