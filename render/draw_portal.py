"""Draw the goblin's magic portal as small pictures with see-through edges.

    python draw_portal.py OUT_DIR

The portal is a tall oval that stands on the shelf, seen at an angle.
Clips: open, swirl (loops), close. Colours are premultiplied by alpha.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

W, H = 520, 760                     # picture size
CX, CY, RX, RY = 260, 385, 118, 300     # the oval; its lower tip is at CY + RY
FPS = 24
OPEN, SWIRL, CLOSE = 26, 72, 16
DEEP, MID, HOT, SPARK = (np.array(c, float) / 255 for c in ((22, 6, 44), (96, 30, 170), (120, 255, 90), (235, 255, 190)))

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
rng = np.random.default_rng(3)


def loop_noise(seed, count=9):
    """Smooth waves that repeat exactly after one turn of t."""
    r = np.random.default_rng(seed)
    return [(r.integers(1, 7), r.integers(-3, 4) or 1, r.uniform(0, 6.283), r.uniform(0.4, 1)) for _ in range(count)]


RIM, FLAME = loop_noise(1), loop_noise(2, 12)
SPARKS = [(rng.uniform(0, 6.283), rng.integers(1, 3), rng.uniform(0, 1), rng.uniform(0.5, 1), rng.integers(1, 4)) for _ in range(70)]


def waves(a, t, parts):
    return sum(w * np.sin(k * a + 6.283 * s * t + p) for k, s, p, w in parts) / len(parts) ** 0.5


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def draw(t, size, flash=0.0):
    """t: place in the swirl loop, 0 to 1. size: 0 shut, 1 open. """
    if size < 0.01:
        return np.zeros((H, W, 4), np.float32)
    tall = smooth(size * 1.6) * (0.25 + 0.75 * smooth(size))      # a bright slit first, then it widens
    wide = smooth((size - 0.25) / 0.75) * 0.94 + 0.06
    bottom = CY + RY
    cy = bottom - RY * tall
    u, v = (xx - CX) / (RX * wide), (yy - cy) / (RY * tall)
    a = np.arctan2(v, u)
    r = np.hypot(u, v) / (1 + 0.022 * waves(a, t, RIM))
    px = (r - 1) * RX * np.sqrt(wide) * 1.05                      # distance from the edge, in pixels
    inside = smooth(-px / 3 + 0.5)
    # Inside: spiral arms that sink into a dark middle.
    s = np.log(np.maximum(r, 0.03))
    arms = 0.5 + 0.5 * np.sin(3 * a + 6.5 * s + 6.283 * 2 * t)
    fine = 0.5 + 0.5 * np.sin(5 * a + 11 * s + 6.283 * 3 * t + 1.7 * np.sin(2 * a - 6.283 * t))
    glow = np.clip(0.75 * arms ** 2 + 0.45 * fine ** 3, 0, 1.2) * smooth((r - 0.08) / 0.75)
    body = DEEP + (MID - DEEP) * np.clip(glow, 0, 1)[..., None] + (HOT - MID) * (np.clip(glow * r ** 3 - 0.35, 0, 1) * 0.9)[..., None]
    body = body * (1 + 0.6 * flash)
    # The ring: a white-hot line, green fire outside it.
    lick = 1 + 0.5 * waves(a, t, FLAME)
    line = np.exp(-(px / 5.0) ** 2)
    fire = np.where(px > 0, np.exp(-np.maximum(px, 0) / (15 * np.clip(lick, 0.35, 2))), np.exp(np.minimum(px, 0) / 9))
    ring_c = HOT * fire[..., None] + (SPARK - HOT * 0.5) * line[..., None]
    ring_a = np.clip(fire * 0.95 + line, 0, 1)
    ring_a[ring_a < 0.02] = 0
    fade = smooth((np.minimum(np.minimum(xx, W - xx), np.minimum(yy, H - yy))) / 25)
    # Sparks fly off the ring.
    dots = np.zeros((H, W), np.float32)
    for ang, turns, start, power, speed in SPARKS:
        life = (start + speed * t) % 1
        b = ang + 0.9 * life * turns
        out = 1 + 0.75 * life * power
        x, y = CX + np.cos(b) * RX * wide * out * 1.05 + 10 * np.cos(b) * life, cy + np.sin(b) * RY * tall * (1 + 0.12 * life * power) - 26 * life
        if y < bottom + 4:
            cv2.circle(dots, (int(x * 16), int(y * 16)), int(16 * (1.2 + 2.6 * power * (1 - life))), float((1 - life) ** 0.7 * min(1, size * 1.5)), -1, cv2.LINE_AA, 4)
    dots = np.maximum(dots, 0.55 * cv2.GaussianBlur(dots, (0, 0), 4) * 2)
    d = np.clip(dots, 0, 1) * fade
    ring_a = ring_a * fade
    al = ring_a + d * (1 - ring_a)
    col = np.maximum(ring_c * fade[..., None], SPARK * d[..., None])
    ring = np.dstack([np.minimum(np.clip(col, 0, 1), al[..., None]), al])
    ins = (inside * fade)[..., None]
    base = np.dstack([np.clip(body, 0, 1) * ins, ins])
    return (ring + base * (1 - ring[..., 3:])).astype(np.float32)


def clips():
    out = {"open": [], "swirl": [], "close": []}
    for i in range(OPEN):
        k = i / OPEN
        over = 1 + 0.07 * np.sin(np.pi * np.clip((k - 0.6) / 0.4, 0, 1))         # springs open a touch too far
        out["open"].append(((i - OPEN) % SWIRL / SWIRL, k ** 0.9 * over, max(0, 1 - abs(k - 0.7) / 0.3)))
    for i in range(SWIRL):
        out["swirl"].append((i / SWIRL, 1, 0))
    for i in range(CLOSE):
        out["close"].append((i / SWIRL, 1 - ((i + 1) / CLOSE) ** 1.6, 0.6 * i / CLOSE))
    return out


if __name__ == "__main__":
    dst = Path(sys.argv[1])
    dst.mkdir(parents=True, exist_ok=True)
    meta = {"fps": FPS, "size": [W, H], "anchor": [CX, CY + RY], "oval": [RX, RY], "clips": {}}
    for name, frames in clips().items():
        meta["clips"][name] = len(frames)
        for i, args in enumerate(frames):
            cv2.imwrite(str(dst / f"{name}_{i:03d}.png"), (draw(*args)[..., [2, 1, 0, 3]] * 255).round().astype(np.uint8))
    (dst / "portal.json").write_text(json.dumps(meta))
    print(meta)
