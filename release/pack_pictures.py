#!/usr/bin/env python3
"""Copies the pictures for a download, as WebP: the same pixels in less than half the size.

    pip install pillow
    python3 release/pack_pictures.py FOLDER
"""
import json
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent.parent
FOLDERS = ["cat_clips", "cat_clips_cartoon", "cat_clips_white", "cat_clips_cartoon_white", "goblin_clips"]


def pack(job):
    old, new = job
    img = Image.open(old).convert("RGBA")
    img.save(new, "WEBP", lossless=True, quality=60, method=4)
    back = Image.open(new).convert("RGBA")
    if ImageChops.difference(img.convert("RGBa"), back.convert("RGBa")).getbbox():      # what shows; see-through pixels may differ
        raise SystemExit(f"{old} changed")


def main():
    out, jobs = Path(sys.argv[1]), []
    for name in FOLDERS:
        (out / name).mkdir(parents=True, exist_ok=True)
        about = json.loads((HERE / name / "clips.json").read_text())
        for frame in (f for clip in about["clips"].values() for f in clip):
            new = Path(frame["file"]).with_suffix(".webp").name
            jobs.append((HERE / name / frame["file"], out / name / new))
            frame["file"] = new
        (out / name / "clips.json").write_text(json.dumps(about))
    with ProcessPoolExecutor() as pool:
        for _ in pool.map(pack, dict.fromkeys(jobs), chunksize=20):
            pass
    shutil.copytree(HERE / "shelf", out / "shelf", dirs_exist_ok=True)


if __name__ == "__main__":
    main()
