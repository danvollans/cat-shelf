"""Paint the cartoon cat's eyes and mouth as small pictures: python draw_face.py OUT_DIR [--white]"""
import sys
from pathlib import Path

import cv2
import numpy as np

N, UP = 512, 4
BODY, LINE = (28, 50, 60), (6, 11, 14)
if "--white" in sys.argv:
    BODY, LINE = (243, 244, 248), (22, 24, 32)
MINT, PUPIL = (190, 214, 206), (8, 12, 14)
MOUTH, TONGUE, FANG = (146, 56, 78), (198, 92, 106), (238, 236, 222)


def page():
    return np.zeros((N * UP, N * UP, 4), np.uint8)


def spot(x, y):                       # -1..1, up is +
    return int((x * 0.5 + 0.5) * N * UP), int((0.5 - y * 0.5) * N * UP)


def size(a):
    return int(a * 0.5 * N * UP)


def oval(im, x, y, a, b, colour, tilt=0):
    cv2.ellipse(im, spot(x, y), (size(a), size(b)), tilt, 0, 360, (*colour, 255), -1)


def curve(im, pts, wide, colour=LINE):
    p = np.array([spot(x, y) for x, y in pts], np.int32)
    cv2.polylines(im, [p], False, (*colour, 255), size(wide), cv2.LINE_AA)
    for q in (p[0], p[-1]):
        cv2.circle(im, tuple(int(v) for v in q), size(wide) // 2, (*colour, 255), -1)


def save(im, name):
    im = im.astype(np.float32)
    a = im[..., 3:] / 255
    small = cv2.resize(np.dstack([im[..., :3] * a, im[..., 3]]), (N, N), interpolation=cv2.INTER_AREA)
    alpha = small[..., 3:] / 255
    rgb = small[..., :3] / np.maximum(alpha, 1e-4)
    cv2.imwrite(str(out / name), np.dstack([rgb[..., ::-1], small[..., 3]]).clip(0, 255).round().astype(np.uint8))


def eye(shut):
    im = page()
    x = np.linspace(-0.92, 0.92, 80)
    if shut >= 0.95:                  # asleep or blinking: one soft line, curved down
        oval(im, 0, 0, 0.97, 0.97, BODY)
        curve(im, [(u * 0.85, -0.30 + 0.34 * u * u) for u in x], 0.13)
        return im
    oval(im, 0, 0, 0.97, 0.97, LINE)
    oval(im, 0, 0, 0.88, 0.89, MINT)
    oval(im, 0.02, 0.06, 0.25, 0.44, PUPIL)
    if shut > 0.02:                   # the lid comes down over the eye
        edge = 0.95 - 1.45 * shut
        lid = [(u, edge + 0.22 * (1 - u * u)) for u in np.linspace(-1.05, 1.05, 80)]
        mask = page()
        cv2.fillPoly(mask, [np.array([spot(*p) for p in lid + [(1.1, 1.1), (-1.1, 1.1)]], np.int32)], (*BODY, 255))
        disc = page()
        oval(disc, 0, 0, 0.97, 0.97, BODY)
        both = (mask[..., 3] > 0) & (disc[..., 3] > 0)
        im[both] = (*BODY, 255)
        ring = page()
        curve(ring, lid, 0.09)
        both = (ring[..., 3] > 0) & (disc[..., 3] > 0)
        im[both] = (*LINE, 255)
    return im


def mouth(wide):
    """wide: 0 closed, a small cat's mouth; 1 the big open smile."""
    im = page()
    if wide < 0.05:
        curve(im, [(0, 0.52), (0, 0.30)], 0.045)
        for s in (-1, 1):
            t = np.linspace(0, 1, 40)
            curve(im, [(s * 0.46 * u, 0.30 - 0.20 * np.sin(np.pi * min(1, u * 0.86)) + 0.02 * u) for u in t], 0.045)
        return im
    t = np.linspace(-1, 1, 80)
    w, d = 0.60 + 0.20 * wide, 1.05 * wide
    top = [(w * u, 0.30 + 0.16 * u * u) for u in t]
    low = [(w * u, 0.30 + 0.16 * u * u - d * (1 - abs(u) ** 2.4) ** 0.72) for u in t[::-1]]
    shape = np.array([spot(*p) for p in top + low], np.int32)
    cv2.fillPoly(im, [shape], (*MOUTH, 255))
    inside = im[..., 3] > 0
    more = page()
    oval(more, 0, 0.30 - d * 1.02, 0.52, 0.46 * d, TONGUE)
    im[(more[..., 3] > 0) & inside] = (*TONGUE, 255)
    for s in (-1, 1):
        x = s * w * 0.72
        y = 0.30 + 0.16 * 0.72 ** 2
        cv2.fillPoly(im, [np.array([spot(x - 0.085, y), spot(x + 0.085, y), spot(x, y - 0.24 * min(1, 1.5 * wide))], np.int32)], (*FANG, 255))
    cv2.polylines(im, [shape], True, (*LINE, 255), size(0.045), cv2.LINE_AA)
    return im


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for i, s in enumerate((0, 0.25, 0.5, 0.75, 1)):
        save(eye(s), f"eye_{i}.png")
    for i, s in enumerate((0, 0.35, 0.7, 1)):
        save(mouth(s), f"mouth_{i}.png")
