"""Join the parts of a character into one file, in the folder of its repository: python pack.py build/module NAME.character"""
import json
import sys
import zipfile
from pathlib import Path

folder, out = Path(sys.argv[1]), Path(sys.argv[2])
frames = [f["file"] for clip in json.loads((folder / "clips.json").read_text())["clips"].values() for f in clip]
with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:        # WebP does not get any smaller
    def add(path, name):                                        # always the same date, for the same checksum
        z.writestr(zipfile.ZipInfo(name), path.read_bytes())
    add(Path("module/character.json"), "character.json")
    add(Path("module/character.py"), "character.py")
    add(folder / "clips.json", "clips.json")
    for name in sorted(set(frames)):
        add(folder / name, name)
print(f"{out}: {len(frames)} pictures, {out.stat().st_size / 1e6:.1f} MB")
