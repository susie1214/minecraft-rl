"""Record the Minecraft window to an mp4 so a fight can be checked frame by frame against the event log.

usage: python record_game.py OUT.mp4 [fps] [max_minutes]
Each frame carries the wall-clock time (HH:MM:SS.s) in the corner so video and log lines line up.
Stops on Ctrl+C, when the file STOP_RECORDING sits next to OUT.mp4, or after max_minutes.
"""
import os
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcrl.screen import Screen


def main():
    out = sys.argv[1]
    fps = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
    max_min = float(sys.argv[3]) if len(sys.argv) > 3 else 120.0
    stop_flag = os.path.join(os.path.dirname(os.path.abspath(out)), "STOP_RECORDING")
    scr = Screen()
    frame = scr.grab_full()
    h, w = frame.shape[:2]
    scale = min(1.0, 960 / w)
    size = (int(w * scale) // 2 * 2, int(h * scale) // 2 * 2)
    vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    t0, n = time.time(), 0
    try:
        while time.time() - t0 < max_min * 60 and not os.path.exists(stop_flag):
            t = time.time()
            try:
                frame = scr.grab_full()
            except Exception:
                time.sleep(0.5)
                continue
            img = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR), size)
            stamp = time.strftime("%H:%M:%S", time.localtime(t)) + f".{int((t % 1) * 10)}"
            cv2.putText(img, stamp, (8, size[1] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3)
            cv2.putText(img, stamp, (8, size[1] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            vw.write(img)
            n += 1
            time.sleep(max(0.0, 1.0 / fps - (time.time() - t)))
    except KeyboardInterrupt:
        pass
    finally:
        vw.release()
        print(f"recorded {n} frames, {time.time() - t0:.0f} s -> {out}", flush=True)


if __name__ == "__main__":
    main()
