"""Figures for the pixel track, straight from the training logs and videos.

python make_pixel_figures.py              -> results/pixel_progress/*.png
python make_pixel_figures.py --snapshot   -> also keeps a time-stamped copy of the main curve in history/

Every run under runs/ that has a log.jsonl is drawn; runs are told apart by name and colour.
"""
import argparse
import json
import os
import shutil
import time

import imageio.v2 as imageio
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

RUNS = [  # folder, label, colour (fixed order, the same run keeps its colour in every figure)
    ("runs/pixel_ppo_barehand", "맨손, 행동 9개", "#9AA5B1"),
    ("runs/pixel_ppo_axe_9act", "철도끼, 행동 9개", "#E8833A"),
    ("runs/pixel_ppo", "철도끼, 행동 6개", "#2A6FDB"),
    ("runs/pixel_ppo_shaped_v1", "조준 보상 v1 (실패: 뒤로 걷기)", "#B07AA1"),
    ("runs/pixel_ppo_shaped", "조준 보상 v2 (손 닿는 거리 안에서만)", "#1B9E77"),
    ("runs/pixel_ppo_anneal", "조준 보상 v2 점차 0으로 (6.3만 스텝에서 중단)", "#C9A227"),
]
ACTIONS6 = ["가만히", "앞", "뒤", "왼쪽", "오른쪽", "공격"]
OUT = "results/pixel_progress"


def load(folder):
    p = os.path.join(folder, "log.jsonl")
    if not os.path.exists(p):
        return [], []
    rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    return [r for r in rows if "episode" in r], [r for r in rows if "update_at_step" in r]


def rolling(x, k):
    x = np.asarray(x, dtype=float)
    return np.array([x[max(0, i - k + 1):i + 1].mean() for i in range(len(x))])


def style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", color="#E5E7EB")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def fig_success(data):
    """Rolling success rate over training steps, one line per run, with each episode as a tick."""
    fig, ax = plt.subplots(figsize=(11, 5))
    for (folder, label, col), (eps, _) in zip(RUNS, data):
        if not eps:
            continue
        steps = [e["step"] for e in eps]
        succ = [float(e["success"]) for e in eps]
        ax.plot(steps, 100 * rolling(succ, 50), color=col, lw=2, label=f"{label} ({sum(succ):.0f}/{len(eps)}판)")
    style(ax, "원목 획득 성공률 (최근 50판 이동평균)", "학습 스텝 (행동 횟수)", "성공률 %")
    ax.set_ylim(0, 102)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2)
    fig.tight_layout()
    return fig


def fig_length(data):
    """Steps needed per successful episode: falls if the agent gets faster at chopping."""
    fig, ax = plt.subplots(figsize=(11, 5))
    for (folder, label, col), (eps, _) in zip(RUNS, data):
        wins = [(e["step"], e["length"]) for e in eps if e["success"]]
        if not wins:
            continue
        x, y = zip(*wins)
        ax.scatter(x, y, s=6, color=col, alpha=0.15)
        if len(y) >= 5:
            ax.plot(x, rolling(y, 100), color=col, lw=2.5, label=f"{label} (최근 100번 성공 평균)")
    style(ax, "성공한 판에서 원목까지 걸린 행동 수", "학습 스텝 (행동 횟수)", "행동 수 (1 = 0.2초)")
    ax.set_ylim(0, 80)
    ax.legend(frameon=False, loc="upper right")
    return fig


def fig_actions(eps, label):
    """Share of each action per block of 20 episodes (runs that log action counts)."""
    eps = [e for e in eps if e.get("actions")]
    if len(eps) < 20:
        return None
    k = 20
    blocks = [np.sum([e["actions"] for e in eps[i:i + k]], axis=0) for i in range(0, len(eps) - k + 1, k)]
    share = np.array([b / b.sum() for b in blocks]) * 100
    x = np.arange(len(blocks)) * k + k / 2
    cols = ["#D1D5DB", "#93C5FD", "#60A5FA", "#FCD34D", "#FBBF24", "#EF4444"]
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.stackplot(x, share.T, labels=ACTIONS6[:share.shape[1]], colors=cols[:share.shape[1]],
                 edgecolor="white", linewidth=1)
    style(ax, f"행동 비율 변화 (20판 단위) - {label}", "판 번호", "비율 %")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    fig.tight_layout()
    return fig


def fig_onlog(data):
    """Fraction of steps with the crosshair on the trunk (privileged diagnostic, not seen by the policy)."""
    fig, ax = plt.subplots(figsize=(11, 5))
    any_line = False
    for (folder, label, col), (eps, _) in zip(RUNS, data):
        pts = [(e["episode"], e["on_log_frac"]) for e in eps if e.get("on_log_frac") is not None]
        if len(pts) < 5:
            continue
        x, y = zip(*pts)
        ax.plot(x, 100 * rolling(y, 20), color=col, lw=2, label=label)
        any_line = True
    if not any_line:
        plt.close(fig)
        return None
    style(ax, "조준점이 나무에 있던 시간 비율 (20판 이동평균)", "판 번호", "비율 %")
    ax.text(0.01, 0.95, "서버 좌표로 계산한 진단값, 정책 입력에는 없음", transform=ax.transAxes, fontsize=9, color="#6B7280")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, loc="upper right")
    return fig


def fig_frames(folder, label, n_videos=6, n_frames=5):
    """Contact sheet: rows = recorded training episodes (early to late), columns = moments in the episode."""
    vdir = os.path.join(folder, "videos")
    if not os.path.isdir(vdir):
        return None
    vids = sorted(f for f in os.listdir(vdir) if f.startswith("train_ep") and f.endswith(".mp4"))
    if not vids:
        return None
    pick = [vids[int(i)] for i in np.linspace(0, len(vids) - 1, min(n_videos, len(vids)))]
    pick = list(dict.fromkeys(pick))
    fig, axes = plt.subplots(len(pick), n_frames, figsize=(n_frames * 2.6, len(pick) * 1.6), squeeze=False)
    for r, name in enumerate(pick):
        try:
            frames = imageio.mimread(os.path.join(vdir, name), memtest=False)
        except Exception:
            frames = []
        idx = np.linspace(0, len(frames) - 1, n_frames).astype(int) if frames else []
        for c in range(n_frames):
            ax = axes[r][c]
            ax.axis("off")
            if len(idx):
                ax.imshow(frames[idx[c]])
            if c == 0:
                ax.text(-0.05, 0.5, name[8:13].lstrip("0") + "판", transform=ax.transAxes, ha="right",
                        va="center", fontsize=9)
    fig.suptitle(f"학습 영상 장면 (위: 초반 → 아래: 최근, 왼쪽: 판 시작 → 오른쪽: 판 끝) - {label}", fontsize=11)
    fig.tight_layout()
    return fig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", action="store_true")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    data = [load(f) for f, _, _ in RUNS]
    figs = {"success_rate.png": fig_success(data), "steps_to_log.png": fig_length(data),
            "on_log_frac.png": fig_onlog(data)}
    for (folder, label, _), (eps, _) in zip(RUNS, data):
        tag = os.path.basename(folder)
        figs[f"actions_{tag}.png"] = fig_actions(eps, label)
        figs[f"frames_{tag}.png"] = fig_frames(folder, label)
    for name, fig in figs.items():
        if fig is None:
            continue
        fig.savefig(os.path.join(OUT, name), dpi=130, bbox_inches="tight")
        plt.close(fig)
        print("wrote", name)
    if args.snapshot:
        hist = os.path.join(OUT, "history")
        os.makedirs(hist, exist_ok=True)
        stamp = time.strftime("%m%d_%H%M")
        shutil.copy(os.path.join(OUT, "success_rate.png"), os.path.join(hist, f"success_rate_{stamp}.png"))


if __name__ == "__main__":
    main()
