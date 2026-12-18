"""PPO (clipped surrogate objective, GAE-lambda) for a vectorised discrete-action environment."""
import numpy as np
import torch
import torch.nn as nn
from torch.distributions import Categorical


def layer(i, o, std=np.sqrt(2)):
    l = nn.Linear(i, o)
    nn.init.orthogonal_(l.weight, std)
    nn.init.zeros_(l.bias)
    return l


class ActorCritic(nn.Module):
    def __init__(self, obs_dim, n_actions, hidden=256):
        super().__init__()
        self.actor = nn.Sequential(layer(obs_dim, hidden), nn.Tanh(), layer(hidden, hidden), nn.Tanh(),
                                   layer(hidden, n_actions, 0.01))
        self.critic = nn.Sequential(layer(obs_dim, hidden), nn.Tanh(), layer(hidden, hidden), nn.Tanh(),
                                    layer(hidden, 1, 1.0))

    def value(self, x):
        return self.critic(x).squeeze(-1)

    def act(self, x, action=None):
        dist = Categorical(logits=self.actor(x))
        if action is None:
            action = dist.sample()
        return action, dist.log_prob(action), dist.entropy(), self.value(x)


class RolloutBuffer:
    def __init__(self, steps, n_envs, obs_dim, device):
        shape = (steps, n_envs)
        self.obs = torch.zeros(shape + (obs_dim,), device=device)
        self.actions = torch.zeros(shape, dtype=torch.long, device=device)
        self.logp = torch.zeros(shape, device=device)
        self.rewards = torch.zeros(shape, device=device)
        self.dones = torch.zeros(shape, device=device)
        self.values = torch.zeros(shape, device=device)

    def advantages(self, last_value, last_done, gamma, lam):
        T = self.rewards.shape[0]
        adv = torch.zeros_like(self.rewards)
        gae = 0
        for t in reversed(range(T)):
            next_nonterminal = 1.0 - (last_done if t == T - 1 else self.dones[t + 1])
            next_value = last_value if t == T - 1 else self.values[t + 1]
            delta = self.rewards[t] + gamma * next_value * next_nonterminal - self.values[t]
            gae = delta + gamma * lam * next_nonterminal * gae
            adv[t] = gae
        return adv, adv + self.values


def ppo_update(model, opt, buf, adv, returns, epochs=4, minibatches=4, clip=0.2, vf_coef=0.5,
               ent_coef=0.01, max_grad_norm=0.5):
    b_obs = buf.obs.reshape(-1, buf.obs.shape[-1])
    b_act, b_logp = buf.actions.reshape(-1), buf.logp.reshape(-1)
    b_adv, b_ret = adv.reshape(-1), returns.reshape(-1)
    n = b_obs.shape[0]
    mb = n // minibatches
    stats = []
    for _ in range(epochs):
        idx = torch.randperm(n, device=b_obs.device)
        for s in range(0, n, mb):
            j = idx[s:s + mb]
            _, logp, ent, v = model.act(b_obs[j], b_act[j])
            ratio = (logp - b_logp[j]).exp()
            a = b_adv[j]
            a = (a - a.mean()) / (a.std() + 1e-8)
            pg_loss = torch.max(-a * ratio, -a * ratio.clamp(1 - clip, 1 + clip)).mean()
            v_loss = 0.5 * (v - b_ret[j]).pow(2).mean()
            loss = pg_loss + vf_coef * v_loss - ent_coef * ent.mean()
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), max_grad_norm)
            opt.step()
            with torch.no_grad():
                approx_kl = ((ratio - 1) - (logp - b_logp[j])).mean().item()
                clipfrac = ((ratio - 1).abs() > clip).float().mean().item()
            stats.append((pg_loss.item(), v_loss.item(), ent.mean().item(), approx_kl, clipfrac))
    return dict(zip(["pg_loss", "v_loss", "entropy", "approx_kl", "clipfrac"], np.mean(stats, 0).round(4).tolist()))
