"""Presentation videos with Korean captions (what the scene is, who controls it, where to look), H.264 for PowerPoint.

out: results/videos/wood_ppo_vs_random.mp4, results/videos/dragon_B5d_kill.mp4
"""
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "results", "videos")
FONT = ImageFont.truetype(r"C:\Windows\Fonts\malgunbd.ttf", 22)
SMALL = ImageFont.truetype(r"C:\Windows\Fonts\malgun.ttf", 18)
W, H, FPS = 854, 480, 12


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def caption(frame, top, bottom):
    img = Image.fromarray(cv2.cvtColor(cv2.resize(frame, (W, H)), cv2.COLOR_BGR2RGB)).convert("RGBA")
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    d.rectangle([0, 40, W, 78], fill=(20, 28, 60, 215))       # below the boss bar (y 0-35)
    d.rectangle([0, H - 34, W, H], fill=(0, 0, 0, 170))
    d.text((10, 45), top, font=FONT, fill=(255, 255, 255, 255))
    d.text((10, H - 30), bottom, font=SMALL, fill=(255, 230, 140, 255))
    return cv2.cvtColor(np.array(Image.alpha_composite(img, over).convert("RGB")), cv2.COLOR_RGB2BGR)


def frames(path, every=1, repeat=1, start=0, stop=None):
    v = cv2.VideoCapture(path)
    i = 0
    while True:
        ok, f = v.read()
        if not ok or (stop is not None and i >= stop):
            break
        if i >= start and (i - start) % every == 0:
            for _ in range(repeat):
                yield f
        i += 1


def write(name, parts):
    os.makedirs(OUT, exist_ok=True)
    tmp = os.path.join(OUT, name + ".tmp.mp4")
    vw = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    n = 0
    for gen, top, bottom in parts:
        for f in gen:
            vw.write(caption(f, top, bottom))
            n += 1
    vw.release()
    out = os.path.join(OUT, name + ".mp4")
    subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-i", tmp, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf",
                    # dragon video at crf 30, slow: the deck must stay under the 10 MB mail attachment limit
                    "30" if name.startswith("dragon") else "26", "-preset", "slow" if name.startswith("dragon") else "medium",
                    "-movflags", "+faststart", out], check=True)
    os.remove(tmp)
    print(out, f"{n / FPS:.1f} s", os.path.getsize(out) // 1024, "KB")


def main():
    ev = os.path.join(ROOT, "results", "pixel_ppo", "eval", "videos")
    src_fps = cv2.VideoCapture(os.path.join(ev, "ppo_00.mp4")).get(cv2.CAP_PROP_FPS) or 10
    slow = max(1, round(FPS * 2 / src_fps))           # PPO clips at half speed
    parts = []
    for k in range(3):
        parts.append((frames(os.path.join(ev, f"ppo_{k:02d}.mp4"), repeat=slow),
                      f"맨손 영상 · 학습한 PPO 정책이 조종 · 평가 {k + 1}판 (0.5배속)",
                      "나무 앞에서 시작 · 원목이 아래 핫바에 들어오면 성공"))
    parts.append((frames(os.path.join(ev, "random_00.mp4"), every=max(1, round(src_fps / FPS)), stop=int(src_fps * 8)),
                  "맨손 영상 · 무작위 행동 (비교 기준) · 처음 8초",
                  "같은 시작 조건 · 나무를 거의 캐지 못함 (30판 중 0판 성공)"))
    write("wood_ppo_vs_random", parts)

    eb = os.path.join(ROOT, "results", "endB")
    fps = cv2.VideoCapture(os.path.join(eb, "B5d.mp4")).get(cv2.CAP_PROP_FPS) or 6
    write("dragon_B5d_kill", [
        (frames(os.path.join(eb, "B5d.mp4"), every=int(round(fps * 8 / FPS)) or 1),
         "보스전 전용 세이브(장비 지급) · 스크립트가 조종 · 8배속",
         "수정 10개 제거: 활 사격 → 철창 기둥에 블록 쌓기 → 철창 깨기 → 내려와서 사격"),
        (frames(os.path.join(eb, "B5d_cont.mp4"), every=max(1, int(round(fps * 2 / FPS)))),
         "같은 전투 이어서 · 스크립트가 조종 · 2배속",
         "위쪽 보스 체력 바가 줄어드는 것을 보세요 · 마지막에 드래곤 사망 연출"),
    ])


if __name__ == "__main__":
    main()
