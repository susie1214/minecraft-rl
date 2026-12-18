# Minecraft RL agent: design notes (A-F)

Written 2026-12-11. Each claim is tagged:
[사실] checked against a source or run on this PC, [제안] design choice, [미검증] assumption still to test.

Test machine [사실]: Windows 11 Home, Ryzen AI 7 350 (8C/16T), 31 GB RAM, RTX 5070 Ti Laptop 12 GB (driver 610.91),
no WSL, Python 3.12.10, PyTorch 2.11.0+cu128, Minecraft Java 26.4 client (pixel track, local 26.4 server in server_pixel/); the state track bots use a 26.1.2 server because mineflayer 4.39 supports up to 26.1, OpenJDK 25 (bundled with the launcher),
Node.js 26.15.0, mineflayer 4.39.0.

---

## A. Overall structure and the learning loop

Two tracks share one local server.

| Track | Policy input | Purpose |
|---|---|---|
| state (done) | target vector, 5x5 block grid, flags read from the game | fast pipeline check, upper reference |
| pixel (main) | screenshots of the real client window only | the actual research goal |

Learning loop of the pixel track [제안]:

| Step | Module | Input -> output |
|---|---|---|
| 1 game start | `start_server.py`, client joins `localhost` | - -> running world |
| 2 observe | `mcrl/screen.py` (mss capture) | client window -> 84x84 RGB, last 4 frames stacked |
| 3 act | `mcrl/controls.py` (SendInput) | action id -> key down/up, relative mouse move, left click held |
| 4 world changes, reward | `mcrl/pixel_env.py` + RCON | inventory before/after -> reward (reward-only info, never shown to the policy) |
| 5 end | `pixel_env.py` | log obtained or time limit -> done |
| 6 learn | `train_pixel_ppo.py` | rollout of T steps -> PPO update of CNN weights |
| 7 new episode | RCON `tp`, `fill`, `clear`, `kill @e[type=item]` | -> same start distribution, new random seed |

When are weights updated: only in step 6, after a fixed rollout (e.g. 512 env steps), several epochs of PPO minibatch
SGD on the clipped objective. Between updates the policy is frozen. This is the part that is RL: rewards -> returns ->
advantages (GAE) -> gradient of the policy and value loss -> new parameters. An LLM that reads the screen and issues
commands is not part of this project.

Storage: `runs/<exp>/config.json` (all settings, versions, seed), `log.jsonl` (one line per update and per episode),
`latest.pt` / `best.pt`, `videos/ep_XXXX.mp4` (every Nth episode and every evaluation episode), `eval.json`.
Rollout buffers stay in GPU memory and are discarded after each update (on-policy).

---

## B. Environment candidates

| | Screen pixels | Move/look/attack | Inventory, goal check | Reset / repeat | Nether, End, dragon | Needs | Account / license | Fit here |
|---|---|---|---|---|---|---|---|---|
| MineRL 1.0 | yes [사실 1] | yes, VPT action space | yes | yes | full survival env exists, End reachability 확인 필요 [사실 2] | Java 8, Linux, WSL on Windows [사실 3] | MIT code, MC 1.16.5 | needs WSL install, old MC |
| MineDojo | yes | yes | yes | yes | task "kill the ender dragon" defined [사실 4] | JDK 8, tested on Ubuntu/macOS only [사실 5] | MIT | Windows not supported officially |
| CraftGround | yes, mod reads the framebuffer [사실 6] | yes | 확인 필요 | 확인 필요 | 확인 필요 | Fabric mod, Java | 확인 필요 | not evaluated |
| Craftium (Luanti) | yes | yes | yes | yes | not Minecraft | Linux wheels [사실 5] | LGPL/MIT mismatch | not real Minecraft |
| mineflayer + vanilla server | no rendering | yes (API) | yes | yes, RCON | game supports it | Node, Java 25 | MIT, offline-mode local server | used for the state track [사실: runs here] |
| real client capture (chosen) | yes, real window | keyboard + mouse via SendInput; camera 미검증 | via RCON (reward only) | yes, RCON | game supports it | nothing extra | own Minecraft licence, Minecraft EULA accepted by the user | only real-time, one window |

Choice [제안]: real client capture for pixels, the local server for reward and reset, mineflayer track kept as the
state baseline. Reason: it is the only option that runs natively on this PC with the current game, without WSL or
Java 8. Cost: real time only (20 ticks/s), one environment, the PC is busy while training.

---

## C. Minimum viable project (stage 1 and 2)

Stage 1 checks, all must pass before any training [제안]:
1. capture rate of the client window at 84x84 (target >= 20 fps): 68.2 fps measured on 26.4 [확인]. The first frame was black because another maximised window covered the game: mss copies the screen, so the game window must stay in front and focused. stage1_check.py now waits for focus and rejects a flat frame.
2. relative mouse movement turns the camera, with Raw Input on and off [미검증, see MC-230446]
3. holding left click breaks a log, RCON sees the log in the inventory [미검증]
4. a full reset finishes in under 1 s [미검증]

Stage 2 task "log in front of you":

| Item | Setting |
|---|---|
| start | player teleported 2-4 blocks from a 1x1 oak log column, yaw offset within +-30 deg, empty inventory |
| policy input | 4 stacked 84x84 RGB frames, nothing else |
| actions (9) | noop, forward, back, turn left, turn right, look up, look down, jump, attack (held for the step) |
| step | 200 ms (5 decisions/s) |
| reward | +1 when the RCON inventory count of logs goes up, -0.001 per step |
| end | log collected, or 30 s (150 steps) |
| reset | RCON clear, kill dropped items, rebuild the tree, teleport with a new random offset |

Reward-only info (used by the environment, not by the policy): inventory, player position (to detect falling out of
the arena). Scripted parts: resets and tree building over RCON. The policy itself never calls any game API.

---

## D. Roadmap to the Ender Dragon

Each stage has its own checkpoint training (start from saved state) and is evaluated separately from a full run in
a fresh world. Only stage 1-2 are planned for implementation now; everything after stage 3 is a plan.

| Stage | Start / end | Skill | Success check | Reward idea (hypothesis) | Main risk |
|---|---|---|---|---|---|
| 1 run + observe | client in world / fixed script | - | checks C.1-4 pass | - | raw input, focus |
| 2 log in front | near a log / log or 30 s | aim, hold attack | log in inventory | +1 per log | attacking air, looking down |
| 3 find a tree | random spot in a forest seed / log or 2 min | search, approach | log in inventory | +1 per log, small novelty bonus | sparse reward; pure RL failed in MineRL [사실 7] |
| 4 resources + crafting | fresh survival / 10 min | inventory GUI, crafting table | wooden then stone pickaxe | +1 per new item kind (once) | GUI actions, long horizon |
| 5 tools + survival | as 4, mobs on | iron tools, shelter, night | survive a night with iron pickaxe | item milestones, -1 death | death loops |
| 6 Nether | iron gear given / portal built | obsidian, portal, blaze rods | rods in inventory | milestone bonuses | lava, very long horizon |
| 7 End portal | eyes of ender given / stronghold | throw eyes, travel, fill frame | standing in the End | milestones | navigation over km |
| 8 dragon | in the End with gear / dragon dead | combat, crystals | dragon killed | milestones, damage dealt | no public pure-RL success found [사실 8] |

Reward pitfalls to watch: farming one intermediate reward (give milestone rewards once per episode), reward for
meaningless actions (no reward for attacking or moving itself), sparse reward (curriculum on start distance,
demonstrations), credit assignment over long episodes (shorter stages, checkpoints, gamma close to 1).

Train / test split: separate world seeds and tree positions; evaluation uses seeds never seen in training, plus a
second tree type (birch) as an out-of-distribution test.

---

## E. First experiment

Baselines: random policy, "hold attack, do nothing else", and the state-track PPO as an upper reference.
Main method: PPO with a small CNN (Nature-CNN style), from scratch.

Report for every evaluation: successes / episodes (e.g. 37 / 50), mean time to success, env steps used, wall-clock
hours, three seeds when time allows, learning curve, videos of evaluation episodes.

Switch rules [제안]:
- if PPO success on stage 2 stays under 20 % after about 100k steps (about 6 hours at 5 Hz): record 30-60 minutes of
  the user's own play (frames + keys) and pretrain by behaviour cloning, then fine-tune with PPO.
- if that is still too slow for stage 3: try VPT weights, which requires matching its 128x128 input, 20 Hz control
  and camera bins [사실 1], or move to MineRL under WSL.
- Dreamer-style world models are kept for later: the published Minecraft result needed 100M steps on an A100 for
  9 days [사실 9], far beyond this laptop.

| Method | Helps with | Pixels + basic controls | Needs data or model | Compute | Here |
|---|---|---|---|---|---|
| PPO | baseline, simple tasks | yes | no | low | first experiment |
| BC + PPO | sparse rewards | yes | user demos | low-medium | fallback 1 |
| VPT + fine-tune | long horizons | yes, if inputs match | VPT weights (MIT repo) | 0.5B params | fallback 2, 미검증 here |
| DreamerV3 | sample efficiency | yes | no | very high for Minecraft | later |
| hierarchical / skills | stages 4-8 | yes | per-skill training | medium | later |

---

## F. Difficulties and resources

| Issue | Fact or estimate |
|---|---|
| real time | 5 decisions/s -> 18k steps/hour, 150k per night [계산] |
| one window | no parallel envs; the PC cannot be used during training |
| raw mouse input | must be verified on 26.4; the 26.4 mouse settings screen shows no Raw Input option [미검증] |
| window focus | capture and SendInput need the game in front; a background process cannot bring it forward, so the user clicks the game once [확인] |
| sample efficiency | pure RL on MineRL Treechop stayed near random after 12M frames [사실 7] |
| scale of published work | VPT RL fine-tuning: 80 GPUs and 56,719 CPUs for 6 days [사실 1] |
| GPU here | a CNN policy at 84x84 trains easily on 12 GB; the bottleneck is the game, not the GPU [제안] |

Sources
1. VPT, Baker et al. 2022, https://arxiv.org/abs/2206.11795 , https://github.com/openai/Video-Pre-Training
2. MineRL 1.0 human survival spec, https://github.com/minerllabs/minerl/blob/v1.0.0/minerl/herobraine/env_specs/human_survival_specs.py
3. MineRL docs, https://minerl.readthedocs.io/en/latest/tutorials/index.html
4. MineDojo simulator docs, https://docs.minedojo.org/sections/core_api/sim.html
5. https://github.com/MineDojo/MineDojo , https://github.com/mikelma/craftium
6. CraftGround, https://github.com/yhs0602/CraftGround
7. MineRL dataset paper (Treechop baselines), https://arxiv.org/abs/1907.13440
8. No pure-RL dragon kill found in a search on 2026-12-11; LLM agent report: https://theaiinsider.tech/2026/10/20/google-deepmind-ai-agents-beat-minecraft-after-27-hours-and-605-deaths/
9. DreamerV3, Hafner et al., https://arxiv.org/abs/2301.04104 , Nature 2025 https://www.nature.com/articles/s41586-025-08744-2
10. mineflayer supported versions, https://github.com/PrismarineJS/mineflayer
