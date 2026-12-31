#!/usr/bin/env python3
"""Gets the pictures of the cats and the goblin, which are too big for Git.

They are in one file on the project's releases page. pictures.json says which set of pictures goes with this version
of the program, so after "git pull" there is only something to download if the pictures have changed.
The program does this by itself when it starts. To do it by hand:

    python3 get_pictures.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PICTURES = HERE / "pictures"
STAMP = "set.txt"                       # in PICTURES: the checksum of the file that they came from
RELEASES = "https://github.com/danvollans/cat-shelf/releases/download"
TRIES = 5


def wanted():
    """The set that goes with this version of the program: its number, checksum and size."""
    return json.loads((HERE / "pictures.json").read_text(encoding="utf-8"))


def file_name(number):
    return f"cat-shelf-pictures-{number}.zip"


def missing():
    try:
        return (PICTURES / STAMP).read_text(encoding="utf-8").strip() != wanted()["sha256"]
    except FileNotFoundError:
        return True


def checksum(path):
    out = hashlib.sha256()
    with open(path, "rb") as f:
        while part := f.read(1 << 20):
            out.update(part)
    return out.hexdigest()


def fetch(url, path, tick):
    """Download into path, and go on where an earlier try stopped if possible. Returns what went wrong, or None."""
    if curl := shutil.which("curl"):    # comes with Macs and Windows too, and knows their certificates
        run = subprocess.Popen([curl, "-fsSL", "--connect-timeout", "20", "--speed-limit", "1000", "--speed-time", "30",
                                "-C", "-", "-o", str(path), url], stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            while True:
                try:
                    _, said = run.communicate(timeout=0.25)
                    return said.strip() or f"curl stopped with code {run.returncode}" if run.returncode else None
                except subprocess.TimeoutExpired:
                    tick(path.stat().st_size if path.exists() else 0)
        finally:
            if run.poll() is None:
                run.kill()
                run.wait()
    try:
        with urllib.request.urlopen(url, timeout=30) as source, open(path, "wb") as f:
            while part := source.read(1 << 18):
                f.write(part)
                tick(f.tell())
    except OSError as e:
        return str(e)


def get(tick=lambda part: None):
    """Download and unpack the pictures, unless the right ones are here. tick is told how far it is, from 0 to 1.

    What tick raises stops it. Raises OSError, with a text for people, if it does not work."""
    if not missing():
        return
    want = wanted()
    url = f"{RELEASES}/pictures-{want['set']}/{file_name(want['set'])}"
    part = HERE / f"pictures-{want['sha256'][:12]}.part"
    for old in HERE.glob("pictures-*.part"):                # of another set
        if old != part:
            old.unlink()
    for n in range(TRIES):
        if n:
            for _ in range(20):                             # at power-on, the network may still be starting
                time.sleep(0.25)
                tick(0)
        size = part.stat().st_size if part.exists() else 0
        problem = None
        if size < want["bytes"]:
            problem = fetch(url, part, lambda done: tick(min(done / want["bytes"], 1)))
            size = part.stat().st_size if part.exists() else 0
        if size >= want["bytes"]:
            if checksum(part) == want["sha256"]:
                break
            part.unlink()
            problem = "the download was damaged"
    else:
        raise OSError(f"The pictures could not be downloaded: {problem or 'the download stopped early'}\n{url}")
    new = HERE / "pictures.new"
    shutil.rmtree(new, ignore_errors=True)
    with zipfile.ZipFile(part) as z:
        z.extractall(new)
    (new / STAMP).write_text(want["sha256"], encoding="utf-8")      # last, so half a set never counts
    if PICTURES.exists():
        shutil.rmtree(PICTURES)
    new.rename(PICTURES)
    part.unlink()


def main():
    """Get them with a progress bar. Also what the other programs call before they need a picture."""
    if not missing():
        return
    size, shown = wanted()["bytes"], [None]
    print(f"Getting the pictures of the cats and the goblin, once: {size / 1e6:.0f} MB.", flush=True)
    live = sys.stdout is not None and sys.stdout.isatty()

    def tick(part):
        now = int(part * 100) if live else int(part * 10) * 10
        if now != shown[0]:
            shown[0] = now
            print(f"\r  [{'#' * (now // 4):<25}] {now:3d}%" if live else f"  {now}%", end="" if live else "\n", flush=True)
    try:
        get(tick)
    except OSError as e:
        raise SystemExit(("\n" if live else "") + str(e))
    print("\nThe pictures are ready." if live else "The pictures are ready.", flush=True)


class InBackground:
    """Gets them while a window stays responsive: look at `part`, `done` and `problem` now and then."""
    def __init__(self):
        self.part, self.done, self.problem, self.stopped = 0.0, False, None, False
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def tick(self, part):
        if self.stopped:
            raise InterruptedError("stopped")
        self.part = part

    def run(self):
        try:
            get(self.tick)
        except Exception as e:
            self.problem = str(e)
        self.done = True

    def stop(self):
        self.stopped = True
        self.thread.join(5)


if __name__ == "__main__":
    main()
