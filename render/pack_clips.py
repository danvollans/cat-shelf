"""Turn rendered frames into the small files the player loads.

    python pack_clips.py RENDER_DIR ../pictures/cat_clips [--no-shadow]

Adds a soft shadow on the wall unless told not to, crops, and stores colours premultiplied by alpha.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
SHADOW = 0.0 if "--no-shadow" in sys.argv else 0.34
meta = json.loads((src / "clips.json").read_text())
dst.mkdir(parents=True, exist_ok=True)
for old in [*dst.glob("*.png"), *dst.glob("*.webp")]:
    old.unlink()
W, H = meta["size"]
clips = {}
for name, n in meta["clips"].items():
    clips[name] = []
    for i in range(n):
        im = cv2.imread(str(src / f"{name}_{i:03d}.png"), cv2.IMREAD_UNCHANGED) \
            if (src / f"{name}_{i:03d}.png").exists() else \
            cv2.imread(str(src / f"{name}_{i:03d}.webp"), cv2.IMREAD_UNCHANGED)
        if im is None:
            sys.exit(f"missing {name}_{i:03d}.png")
        if im.shape[0] != H:
            im = cv2.resize(im, None, fx=H / im.shape[0], fy=H / im.shape[0], interpolation=cv2.INTER_CUBIC)
        w = im.shape[1]
        ax = meta["anchor"][0] + (w - W) / 2                  # some pictures are wider, on both sides
        a = im[..., 3:].astype(np.float32) / 255
        parts, tag, stats, _ = cv2.connectedComponentsWithStats((a[..., 0] > 0.04).astype(np.uint8))
        keep = np.isin(tag, [k for k in range(1, parts) if stats[k, cv2.CC_STAT_AREA] > 400])
        a *= cv2.dilate(keep.astype(np.uint8), np.ones((3, 3)))[..., None]     # drop stray hairs
        rgb = im[..., :3].astype(np.float32) * a
        small = cv2.resize(a[..., 0], (w // 4, H // 4), interpolation=cv2.INTER_AREA)
        soft = cv2.resize(cv2.GaussianBlur(small, (0, 0), 4.5), (w, H))
        soft = np.roll(soft, 9, axis=0) * SHADOW
        if name not in ("fly", "launch"):
            soft[int(meta["anchor"][1]) + 2:] = 0           # no shadow on the shelf's front
        a2 = a[..., 0] + soft * (1 - a[..., 0])
        a2[a2 < 0.012] = 0
        out = np.dstack([np.minimum(rgb, a2[..., None] * 255), a2 * 255]).round().astype(np.uint8)
        file = f"{name}_{i:03d}.png"
        if not out[..., 3].any():                           # out of sight in the basket
            cv2.imwrite(str(dst / file), np.zeros((1, 1, 4), np.uint8))
            clips[name].append({"file": file, "x": 0, "y": 0, "empty": True})
            continue
        ys, xs = np.nonzero(out[..., 3])
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        cv2.imwrite(str(dst / file), out[y0:y1, x0:x1])
        clips[name].append({"file": file, "x": round(ax - float(x0), 2),
                            "y": round(meta["anchor"][1] - float(y0), 2)})
meta["clips"] = clips
(dst / "clips.json").write_text(json.dumps(meta))
print({k: len(v) for k, v in clips.items()})
