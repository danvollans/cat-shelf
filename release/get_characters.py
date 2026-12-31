#!/usr/bin/env python3
"""Get the finished modules that go into the downloads: python3 release/get_characters.py FOLDER

modules.json lists them. They are built and published in repositories of their own; nothing is built here.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import characters                                                       # noqa: E402


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for module in json.loads((HERE / "modules.json").read_text(encoding="utf-8")):
        with tempfile.TemporaryDirectory() as work:
            file = Path(work) / f"{module['name']}.character"
            subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", str(file), module["url"]], check=True)
            if hashlib.sha256(file.read_bytes()).hexdigest() != module["sha256"]:
                raise SystemExit(f"{module['name']}: wrong checksum")
            folder = characters.take(file, out)
        if folder.name != module["name"]:
            raise SystemExit(f"{module['name']}: the file holds {folder.name}")
        print(f"{module['name']}: {', '.join(characters.about(folder)['commands'])}")


if __name__ == "__main__":
    main()
