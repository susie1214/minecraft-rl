"""Build result figures in results/figures from runs/ (state track now, pixel track when it exists)."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "results/figures"
C = ["#257de0", "#f47230", "#00b894", "#f2a600"]
INK, MUTED, GRID = "#1f2430", "#6b7280", "#e5e7eb"

plt.rcParams.update({"font.family": ["Malgun Gothic", "DejaVu Sans"], "font.size": 11,
                     "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
                     "axes.unicode_minus": False})


def jl(path):
    return [json.loads(l) for l in open(path)] if os.path.exists(path) else []


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name), dpi=200)
    plt.close(fig)
    print("saved", name)


def state_curve(run="runs/ppo_reach"):
    rows = [r for r in jl(os.path.join(run, "log.jsonl")) if "success" in r]
    if not rows:
        return
    x = [r["step"] / 1000 for r in rows]
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.8))
    a.plot(x, [r["success"] * 100 for r in rows], color=C[0], lw=2)
    a.set_ylim(0, 105)
    a.set_title("성공률 % (최근 100 에피소드)", color=INK, loc="left", fontsize=11)
    a.set_xlabel("환경 스텝 (천, 봇 8개 합계)")
    b.plot(x, [r["ep_len"] for r in rows], color=C[0], lw=2)
    b.set_ylim(0, 210)
    b.set_title("에피소드 길이 (스텝, 최대 200)", color=INK, loc="left", fontsize=11)
    b.set_xlabel("환경 스텝 (천, 봇 8개 합계)")
    fig.suptitle("상태 트랙 PPO: 목표 블록까지 이동 후 캐기 (특권 정보 사용)", color=INK, x=0.01, ha="left")
    fig.text(0.01, 0.01, "관측에 좌표·주변 블록 격자 포함. 실제 화면 픽셀 정책이 아님", color=MUTED, fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(os.path.join(OUT, "state_ppo_curve.png"), dpi=200)
    plt.close(fig)
    print("saved state_ppo_curve.png")


def eval_bars(path, name, title, note):
    if not os.path.exists(path):
        return
    d = json.load(open(path))
    for v in d.values():                       # pixel eval stores counts, state eval stores rates
        if "episodes" in v:
            v["success"] = v["success"] / v["episodes"]
            v["mean_steps"] = v.get("mean_steps", v.get("mean_steps_success") or 0)
    names = list(d)
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.6))
    s = a.bar(names, [d[k]["success"] * 100 for k in names], color=C[0], width=0.55)
    a.bar_label(s, fmt="%.0f", color=INK, padding=2)
    a.set_ylim(0, 115)
    a.set_title("성공률 %", color=INK, loc="left", fontsize=11)
    m = b.bar(names, [d[k]["mean_steps"] for k in names], color=C[0], width=0.55)
    b.bar_label(m, fmt="%.1f", color=INK, padding=2)
    b.set_ylim(0, max(d[k]["mean_steps"] for k in names) * 1.18)
    b.set_title("평균 스텝 수 (낮을수록 빠름)", color=INK, loc="left", fontsize=11)
    fig.suptitle(title, color=INK, x=0.01, ha="left")
    fig.text(0.01, 0.01, note, color=MUTED, fontsize=9)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(os.path.join(OUT, name), dpi=200)
    plt.close(fig)
    print("saved", name)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    state_curve()
    eval_bars("runs/ppo_reach/eval.json", "state_eval.png", "상태 트랙 평가: 정책별 40 에피소드",
              "평가 시드 12345, 봇 8개, 에피소드 최대 200 스텝")
    eval_bars("runs/pixel_ppo/eval/eval.json", "pixel_eval.png", "픽셀 트랙 평가: 나무 캐기",
              "실제 클라이언트 화면 84x84 입력, 평가 시드 777")
