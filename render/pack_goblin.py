"""Turn the goblin's rendered pictures and the portal's into the files the player loads.

    python pack_goblin.py RENDER_DIR PORTAL_DIR ../goblin_clips

Paints the magic light at his palm, adds a soft shadow, crops, and joins both sets.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

src, gate, dst = map(Path, sys.argv[1:4])
meta = json.loads((src / "clips.json").read_text())
portal = json.loads((gate / "portal.json").read_text())
dst.mkdir(parents=True, exist_ok=True)
for old in [*dst.glob("*.png"), *dst.glob("*.webp")]:
    old.unlink()
W, H = meta["size"]
ppu = 1 / meta["units_per_px"]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
clips = {}


def save(name, i, im, ax, ay):
    im[im[..., 3] < 0.012] = 0
    ys, xs = np.nonzero(im[..., 3])
    if not len(ys):
        ys = xs = np.array([0])
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    file = f"{name}_{i:03d}.png"
    cv2.imwrite(str(dst / file), (im[y0:y1, x0:x1] * 255).round().astype(np.uint8))
    clips.setdefault(name, []).append({"file": file, "x": round(float(ax - x0), 2), "y": round(float(ay - y0), 2)})


def grade(im):
    """Brighter and stronger colours. A purple wall dulls green, so green gets a little more."""
    c = np.where(im[..., :3] > 0.04, ((im[..., :3] + 0.055) / 1.055) ** 2.4, im[..., :3] / 12.92)
    c = c * np.array([1.62, 1.95, 1.72], np.float32)                    # blue, green, red
    grey = c @ np.array([0.1, 0.6, 0.3], np.float32)
    c = np.maximum(grey[..., None] + (c - grey[..., None]) * 1.22, 0)
    c = np.where(c > 0.6, 0.6 + 0.4 * np.tanh((c - 0.6) / 0.4), c)          # bright spots roll off softly
    im[..., :3] = np.where(c > 0.0031, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055, c * 12.92)
    return im


def light(im, x, y, power, i):
    """A ball of green light with rays and sparks."""
    r = np.hypot(xx - x, yy - y) / (ppu * 0.10 * power ** 0.5)
    a = np.arctan2(yy - y, xx - x)
    rays = 1 + 0.35 * np.sin(5 * a + i * 0.35) * np.sin(3 * a - i * 0.22)
    halo = np.clip(np.exp(-(r / (0.95 * rays)) ** 1.5) * 1.0, 0, 1)
    core = np.exp(-(r / 0.36) ** 4)
    # Green fire around a purple heart, like the portal: white would vanish on a lit wall.
    col = np.array([0.18, 0.92, 0.34]) * halo[..., None]
    col = col * (1 - core[..., None]) + np.array([0.62, 0.10, 0.36]) * core[..., None]
    al = np.clip(halo * 0.9 + core, 0, 1)
    rng = np.random.default_rng(9)
    dots = np.zeros((H, W), np.float32)
    for _ in range(22):
        ang, start, turn, far = rng.uniform(0, 6.283), rng.uniform(), rng.uniform(-1, 1), rng.uniform(0.5, 1.5)
        life = (start + i / 20) % 1
        d = ppu * 0.10 * far * (1.6 - 1.5 * life)                       # sparks are drawn into the ball
        px, py = x + d * np.cos(ang + 2 * turn * life), y + d * np.sin(ang + 2 * turn * life)
        cv2.circle(dots, (int(px * 16), int(py * 16)), int(16 * ppu / 500 * (1 + 2 * life)), float(np.sin(np.pi * life) * min(1, power * 1.5)), -1, cv2.LINE_AA, 4)
    al = np.maximum(al, dots)
    col = np.maximum(col, np.array([0.75, 1.0, 0.9]) * dots[..., None])
    al[al < 0.012] = 0
    glow = np.dstack([np.minimum(np.clip(col, 0, 1), al[..., None]), al])
    return glow + im * (1 - glow[..., 3:])


for name, n in meta["clips"].items():
    for i in range(n):
        im = cv2.imread(str(src / f"{name}_{i:03d}.png"), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255
        im = grade(im)
        im[..., :3] *= im[..., 3:]
        small = cv2.resize(im[..., 3], (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        soft = cv2.resize(cv2.GaussianBlur(small, (0, 0), 4.5 * ppu / 500), (W, H))
        soft = np.roll(soft, int(9 * ppu / 500), axis=0) * 0.30
        soft[int(meta["anchor"][1]) + 2:] = 0                           # no shadow on the shelf's front
        a = im[..., 3]
        im[..., 3] = a + soft * (1 - a)
        spot = meta["glow"].get(f"{name}_{i:03d}")
        if spot:
            im = light(im, *spot, i)
        save(name, i, im, *meta["anchor"])

k = ppu * 0.515 / portal["oval"][1]                     # the portal stands 1.03 units tall
for name, n in portal["clips"].items():
    for i in range(n):
        im = cv2.imread(str(gate / f"{name}_{i:03d}.png"), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255
        im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        save("portal_" + name, i, im, portal["anchor"][0] * k, (portal["anchor"][1] + 4) * k)
meta["portal"] = portal["oval"][0] * k / ppu
del meta["glow"]
meta["clips"] = clips
(dst / "clips.json").write_text(json.dumps(meta))
print({k: len(v) for k, v in clips.items()})
