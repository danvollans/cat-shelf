#!/usr/bin/env python3
"""Packs the folder pictures/ into the one file that everyone downloads, after something in it was drawn anew.

    pip install pillow
    python3 release/pack_pictures.py

Turns new PNG files into WebP, which has exactly the same pixels in less than half the size. Then it writes
build/cat-shelf-pictures-N.zip and the number of the new set into pictures.json, and says how to publish it.
"""
import json
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import get_pictures                                                     # noqa: E402

PICTURES = get_pictures.PICTURES
FOLDERS = ["cat_clips", "cat_clips_cartoon", "cat_clips_white", "cat_clips_cartoon_white", "goblin_clips"]


def pack(old):
    new = old.with_suffix(".webp")
    img = Image.open(old).convert("RGBA")
    img.save(new, "WEBP", lossless=True, exact=True, quality=60, method=4)
    if Image.open(new).convert("RGBA").tobytes() != img.tobytes():
        raise SystemExit(f"{old} changed")


def main():
    files, abouts = {}, {}
    for name in FOLDERS:
        about = json.loads((PICTURES / name / "clips.json").read_text())
        for frame in (f for clip in about["clips"].values() for f in clip):
            files[PICTURES / name / frame["file"]] = None
            frame["file"] = Path(frame["file"]).with_suffix(".webp").name
        abouts[PICTURES / name / "clips.json"] = about
    drawn = [f for f in files if f.suffix == ".png"]
    with ProcessPoolExecutor() as pool:
        for _ in pool.map(pack, drawn, chunksize=20):
            pass
    for path, about in abouts.items():
        path.write_text(json.dumps(about))
    for f in drawn:
        f.unlink()

    # Never the number of a published set: versions out there count on what is in it.
    number = get_pictures.wanted()["set"] + 1 if (HERE / "pictures.json").exists() else 1
    out = HERE / "build" / get_pictures.file_name(number)
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:            # WebP does not get any smaller
        def add(path, name):                                            # always the same date, for the same checksum
            z.writestr(zipfile.ZipInfo(name), path.read_bytes())
        add(HERE / "release/CREDITS.txt", "CREDITS.txt")
        for f in sorted([*abouts, *(f.with_suffix(".webp") for f in files)]):
            add(f, f.relative_to(PICTURES).as_posix())
    about = {"set": number, "sha256": get_pictures.checksum(out), "bytes": out.stat().st_size}
    (HERE / "pictures.json").write_text(json.dumps(about, indent=1) + "\n")
    (PICTURES / get_pictures.STAMP).write_text(about["sha256"])
    print(f"Made {out}, {about['bytes'] / 1e6:.0f} MB. Publish it before you push pictures.json:\n"
          f"  gh release create pictures-{number} {out.relative_to(HERE)} --latest=false "
          f"--title \"Pictures {number}\" --notes-file release/pictures.md")


if __name__ == "__main__":
    main()
