"""Redraw the rendered cat as a flat cartoon: one solid black shape, plain eyes, no light or shade.

    python flat_look.py FRAMES_IN FRAMES_OUT eyes.json [PART/PARTS]
"""
import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

BODY = (16, 12, 13)                 # colours are blue, green, red
IRIS = (70, 235, 170)
PINK = (150, 130, 245)
WIDE = 1.25                         # size of the eyes; about 1 is the real cat's eyeball
UP = 4                              # drawn this much larger, then shrunk, for clean edges


def step(x, a, b):
    return np.clip((x - a) / (b - a), 0, 1)


CLOSED = lambda e: e["shut"] >= 0.75


def flat(im, eyes):
    h, w = im.shape[:2]
    im = im.astype(np.float32)
    a = im[..., 3] / 255
    b, g, r = im[..., 0], im[..., 1], im[..., 2]
    big = lambda m: cv2.resize(m, (w * UP, h * UP), interpolation=cv2.INTER_CUBIC)
    # Outline: blurred and cut again, which rounds the corners and drops small dents.
    shape = big(a)
    soft = cv2.GaussianBlur(shape, (0, 0), 2.2 * UP)
    fine = cv2.GaussianBlur(shape, (0, 0), 0.8 * UP)
    body = np.maximum(step(soft, 0.44, 0.50), step(fine, 0.52, 0.60))     # the second keeps thin parts such as the tail
    out = np.empty((h * UP, w * UP, 3), np.float32)
    out[:] = BODY
    # Eyes: plain almonds with a slit, placed where the posed head has them.
    drawn = np.zeros((h * UP, w * UP), np.float32)
    inside = cv2.GaussianBlur(cv2.erode(body, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (4 * UP + 1,) * 2)), (0, 0), UP * 0.4)
    for (x, y), across, up, face in eyes["eyes"]:
        seen = step(np.float32(face), 0.02, 0.18) if not CLOSED(eyes) else step(np.float32(face), 0.0, 0.1)
        if seen <= 0:
            continue
        ux, uy = across[0] - x, across[1] - y
        long = np.hypot(ux, uy) or 1.0
        vx, vy = up[0] - x, up[1] - y
        tall = np.hypot(vx, vy) or 1.0
        k = max(long, 0.5 * tall) / long                     # seen from the side it stays wide enough to read
        A = np.float32([[ux * k, vx], [uy * k, vy]]) * WIDE * UP
        t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        point = lambda px, py: ((A @ np.stack([px, py])).T + np.float32([x, y]) * UP)
        shut = float(eyes["shut"])
        eye = np.zeros_like(drawn)
        if shut < 0.75:
            top = 0.86 * (1 - shut)
            py = np.where(np.sin(t) > 0, np.sin(t) * top, np.sin(t) * 0.62 * (1 - 0.5 * shut))
            cv2.fillPoly(eye, [np.int32(point(np.cos(t), py) * 16)], 1.0, cv2.LINE_AA, 4)
            slit = np.zeros_like(drawn)
            cv2.fillPoly(slit, [np.int32(point(0.24 * np.cos(t), 0.95 * np.sin(t)) * 16)], 1.0, cv2.LINE_AA, 4)
            eye *= 1 - slit
        else:                                                # asleep: one curved line
            q = np.linspace(-0.95, 0.95, 24)
            cv2.polylines(eye, [np.int32(point(q, 0.42 * q * q - 0.42) * 16)], False, 1.0, 2 * UP, cv2.LINE_AA, 4)
        drawn = np.maximum(drawn, eye * float(seen))
    out += (np.float32(IRIS) - out) * (drawn * inside)[..., None]
    pink = step(big(np.where(a > 0.5, r - 1.35 * np.maximum(g, b * 0.9), 0)), 25, 45)
    if pink.sum() > 6 * UP * UP:
        out += (np.float32(PINK) - out) * cv2.GaussianBlur(pink, (0, 0), UP * 0.5)[..., None]
    small = lambda m: cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA)
    return np.dstack([small(out), small(body) * 255]).clip(0, 255).round().astype(np.uint8)


if __name__ == "__main__":
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    part, parts = map(int, (sys.argv[4] if len(sys.argv) > 4 else "0/1").split("/"))
    dst.mkdir(parents=True, exist_ok=True)
    eyes = json.loads(Path(sys.argv[3]).read_text())
    shutil.copy(src / "clips.json", dst)
    files = sorted(f for f in src.iterdir() if f.suffix in (".png", ".webp"))
    for f in files[part::parts]:
        cv2.imwrite(str(dst / (f.stem + ".png")), flat(cv2.imread(str(f), cv2.IMREAD_UNCHANGED), eyes[f.stem]))
