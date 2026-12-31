#!/usr/bin/env python3
"""Try a new character in a window while it is still being made: only its own moves and voice commands.

    ./tryout.command                    on a Mac: installs what it needs the first time, then opens the window
    python3 tryout.py [FILE.character]  the same without the installing

Drag a .character file onto the window to add what is in it. A file may hold one move or all of them: it replaces
those moves and leaves the others. Everything is kept in drafts/NAME/, and the window starts over when that changes.
The other characters are not needed for this, and nothing here touches them.

    python3 tryout.py --pack DIR [--only stab,walk]     make a .character file from a folder; see wiki/new-character.md
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame

import cat_shelf
import voice

DRAFTS = cat_shelf.DATA / "drafts"
SIZE, STRIP = (1280, 720), 96           # the projector's picture, and room for the buttons under it
KEYS = "1234567890"
INK, DIM, HOT, PAPER = (235, 232, 240), (150, 145, 160), (255, 190, 90), (38, 35, 44)


# ---- .character files -------------------------------------------------------
def about(folder):
    """What character.json says. Raises ValueError with a message for people."""
    try:
        out = json.loads((folder / "character.json").read_text(encoding="utf-8"))
        assert re.fullmatch("[a-z][a-z0-9_]*", out["mode"]) and voice.plain(out["name"])
        assert all(re.fullmatch("[a-z][a-z0-9_]*", k) and isinstance(v, list) and v and all(isinstance(p, str) and voice.plain(p) for p in v)
                   for k, v in out["commands"].items())
    except (OSError, ValueError, KeyError, TypeError, AttributeError, AssertionError) as e:
        raise ValueError(f"character.json is missing or has a mistake {e}".rstrip()) from None
    return out


def take(file):
    """Add a .character file to its draft. Returns the draft's folder. Raises ValueError if it does not fit."""
    DRAFTS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DRAFTS, prefix=".") as new:
        new = Path(new)
        try:
            with zipfile.ZipFile(file) as z:
                z.extractall(new)
        except (OSError, zipfile.BadZipFile):
            raise ValueError(f"{Path(file).name} is not a .character file") from None
        draft = DRAFTS / about(new)["mode"]
        if (new / "clips.json").exists():
            meta = json.loads((new / "clips.json").read_text(encoding="utf-8"))
            for clip in meta["clips"].values():
                for frame in clip:
                    if Path(frame["file"]).name != frame["file"] or not (new / frame["file"]).is_file():
                        raise ValueError(f"{Path(file).name} lacks the picture {frame['file']}")
            if (draft / "clips.json").exists():
                old = json.loads((draft / "clips.json").read_text(encoding="utf-8"))
                if old["units_per_px"] == meta["units_per_px"]:
                    meta = {**old, **meta, "clips": {**old["clips"], **meta["clips"]}}
                elif set(old["clips"]) - set(meta["clips"]):
                    raise ValueError("these pictures have another size than the draft's: all moves are needed at once")
            (new / "clips.json").write_text(json.dumps(meta), encoding="utf-8")
        elif not (draft / "clips.json").exists():
            raise ValueError(f"{Path(file).name} has no pictures, and there is no draft yet to add it to")
        draft.mkdir(exist_ok=True)
        for f in sorted(new.iterdir(), key=lambda f: f.name == "clips.json"):       # the list of pictures comes last
            if f.is_file():
                shutil.move(f, draft / f.name)
    used = {e["file"] for clip in json.loads((draft / "clips.json").read_text(encoding="utf-8"))["clips"].values() for e in clip}
    for f in draft.iterdir():
        if f.suffix in (".png", ".webp") and f.name not in used:
            f.unlink()
    return draft


def pack(folder, only, out):
    """Make a .character file: the moves in `only`, or all."""
    who, meta = about(folder), json.loads((folder / "clips.json").read_text(encoding="utf-8"))
    lost = set(only or ()) - set(meta["clips"])
    if lost:
        raise ValueError(f"no such move: {', '.join(sorted(lost))}")
    meta["clips"] = {k: v for k, v in meta["clips"].items() if not only or k in only}
    out = out or Path(f"{who['mode']}.character")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("clips.json", json.dumps(meta))
        for f in ["character.json", "character.py", *sorted({e["file"] for v in meta["clips"].values() for e in v})]:
            if (folder / f).exists():
                z.write(folder / f, f)
    print(f"{out}: {', '.join(meta['clips'])}, {out.stat().st_size / 1e6:.1f} MB")


# ---- the window -------------------------------------------------------------
def behaviour(folder, actions):
    """The class in character.py, or the plain one that plays a clip for each command."""
    kind = cat_shelf.Newcomer
    if (folder / "character.py").exists():
        spec = importlib.util.spec_from_file_location("character", folder / "character.py")
        module = importlib.util.module_from_spec(spec)
        sys.dont_write_bytecode = True                  # an old copy must never stand in for a new file
        spec.loader.exec_module(module)
        kind = module.Character
    return type("Draft", (kind,), {"actions": actions})


class Stage(cat_shelf.App):
    """cat_shelf's picture with a new character in it."""

    def __init__(self, screen, folder, shelves):
        self.kind = behaviour(folder, tuple(about(folder)["commands"]))
        self.doing = None
        super().__init__(screen, config=DRAFTS / "no-setup.json", frames=cat_shelf.Frames(folder), project=shelves)

    def character(self, shelves, size, seen, ball):
        cat = self.kind(shelves, size, self.frames, seen)
        do = cat.do

        def watched(action):
            self.doing = action
            try:
                yield from do(action)
            finally:
                self.doing = None
        cat.do = watched
        return cat

    def order(self, action):
        """As if it had been called and told so."""
        if self.asleep:
            self.hear("wake")
            self.hear("startup")
        self.cat.called, self.cat.wish, self.cat.settle = True, action, 0.0


class Window:
    def __init__(self, draft):
        self.screen = pygame.display.set_mode((SIZE[0], SIZE[1] + STRIP))
        pygame.display.set_caption("New character")
        self.font, self.big = pygame.font.Font(None, 24), pygame.font.Font(None, 40)
        self.draft, self.stage, self.ears = draft, None, None
        self.note, self.slow, self.again, self.last, self.shelves = "", False, False, None, True
        self.clock, self.stamp, self.changing, self.shown, self.wanted = 0.0, None, None, None, True
        self.buttons, self.listening = [], None
        self.start()

    def state(self):
        """Changes whenever a file of the draft does."""
        out = []
        for name in ("character.json", "character.py", "clips.json"):
            try:
                s = (self.draft / name).stat()
                out.append((s.st_mtime_ns, s.st_size))
            except OSError:
                out.append(None)
        return out

    def start(self):
        """Begin, or begin again, with what is in the draft now."""
        self.stage, self.actions, self.last, self.shown = None, [], None, None
        self.screen.fill((0, 0, 0))
        if self.draft:
            self.stamp = self.state()
            try:
                who = about(self.draft)
                self.actions = list(who["commands"])
                self.stage = Stage(self.screen.subsurface((0, 0, *SIZE)), self.draft, self.shelves)
                self.note = f'Say "hey {who["name"]}", and then a command' if self.listen(who) else self.note
            except Exception as e:                      # a mistake in the draft must not close the window
                traceback.print_exc()
                self.fail(e)
        self.strip()

    def fail(self, e):
        self.stage, self.note = None, ""
        self.screen.fill((0, 0, 0))
        for i, text in enumerate(["This draft does not work yet:", f"{type(e).__name__}: {e}"[:110], "The window tries again when its files change."]):
            img = self.font.render(text, True, INK)
            self.screen.blit(img, img.get_rect(center=(SIZE[0] // 2, SIZE[1] // 2 + 34 * i - 34)))
        pygame.display.flip()

    def listen(self, who):
        """Voice control for this character alone. Returns whether it is on."""
        now = json.dumps([who["mode"], who["name"], who["commands"]])
        if self.ears and (now != self.listening or not self.wanted):
            self.ears.close()
            self.ears = None
        if self.wanted and not self.ears:
            if voice.missing():
                self.note = "Voice is off: run ./voice_setup.sh once to install it"
                return False
            self.ears, self.listening = voice.Ears(who["mode"], self.draft), now
        self.stage.ears = self.ears
        if not self.wanted:
            self.note = "Voice is off"
        return bool(self.ears)

    def drop(self, file):
        try:
            self.draft = take(file)
        except Exception as e:
            self.note = f"Not added: {e}"
            print(self.note, file=sys.stderr)
            return
        (DRAFTS / "last.txt").write_text(self.draft.name)
        self.start()

    def press(self, key):
        """A key, or a click on its button."""
        if key in KEYS[:len(self.actions)] and self.stage:
            action = self.actions[KEYS.index(key)]
            if action in self.stage.cat.can():
                self.last, self.note = action, ""
                self.stage.order(action)
            else:
                self.note = f'"{action}" has no pictures yet, or cannot be done now'
        elif key == "s":
            self.slow = not self.slow
        elif key == "l":
            self.again = not self.again
        elif key == "w" and self.stage:
            self.shelves = not self.shelves
            self.start()
        elif key == "v" and self.stage:
            self.wanted = not self.wanted
            if self.listen(about(self.draft)):
                self.note = "Voice is on"

    def strip(self):
        """The buttons. Drawn only when something on them changed."""
        doing = self.stage.doing if self.stage else None
        can = self.stage.cat.can() if self.stage else ()
        now = (doing, self.note, self.slow, self.again, self.wanted, bool(self.ears), self.shelves, tuple(sorted(can)))
        if now == self.shown:
            return
        self.shown, self.buttons, x = now, [], 14
        self.screen.fill(PAPER, (0, SIZE[1], SIZE[0], STRIP))
        rows = [[(KEYS[i], a, HOT if a == doing else INK if a in can else DIM) for i, a in enumerate(self.actions[:len(KEYS)])],
                [("s", "slow motion", HOT if self.slow else INK), ("l", "repeat", HOT if self.again else INK),
                 ("w", "wooden shelves", HOT if self.shelves else INK), ("v", "voice", HOT if self.ears else INK)]]
        for row, y in zip(rows, (SIZE[1] + 12, SIZE[1] + 54)):
            x = 14
            for key, text, colour in row if self.draft else ():
                img = self.font.render(f"{key.upper()}  {text}", True, colour)
                box = pygame.Rect(x, y, img.get_width() + 20, 32)
                pygame.draw.rect(self.screen, colour, box, 1, 6)
                self.screen.blit(img, img.get_rect(center=box.center))
                self.buttons.append((box, key))
                x = box.right + 10
        img = self.font.render(self.note, True, INK)
        self.screen.blit(img, img.get_rect(midright=(SIZE[0] - 14, SIZE[1] + 70)))
        if not self.draft:
            img = self.big.render("Drag a .character file onto this window", True, INK)
            self.screen.blit(img, img.get_rect(center=(SIZE[0] // 2, SIZE[1] // 2)))
        pygame.display.flip()

    def step(self, dt):
        self.clock += dt
        if self.draft and self.clock > 0.5:             # someone else may write into the draft too: wait until it rests
            self.clock, now = 0.0, self.state()
            if now == self.stamp:
                self.changing = None
            elif now == self.changing:
                self.changing = None
                self.start()
            else:
                self.changing = now
        if self.stage:
            try:
                self.stage.step(dt * (0.25 if self.slow else 1))
                if self.again and self.last and not self.stage.doing and not self.stage.cat.called:
                    self.stage.order(self.last)
            except Exception as e:
                traceback.print_exc()
                self.fail(e)
        self.strip()

    def event(self, e):
        if e.type == pygame.QUIT or e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            return False
        if e.type == pygame.KEYDOWN and e.unicode:
            self.press(e.unicode.lower())
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for box, key in self.buttons:
                if box.collidepoint(e.pos):
                    self.press(key)
                    break
        elif e.type == pygame.DROPFILE:
            self.drop(e.file)
        return True

    def run(self):
        clock = pygame.time.Clock()
        while all([self.event(e) for e in pygame.event.get()]):
            self.step(min(clock.tick(cat_shelf.FPS) / 1000, 0.1))

    def close(self):
        if self.ears:
            self.ears.close()


def main():
    ap = argparse.ArgumentParser(description="Try a new character in a window while it is still being made.")
    ap.add_argument("file", nargs="?", help="a .character file, or the name of a draft (default: the last one)")
    ap.add_argument("--pack", metavar="DIR", type=Path, help="make a .character file from a folder with a character in it")
    ap.add_argument("--only", help="with --pack: only these moves, such as walk,jump")
    ap.add_argument("--out", type=Path, help="with --pack: the file to make")
    args = ap.parse_args()
    try:
        if args.pack:
            return pack(args.pack, args.only.split(",") if args.only else None, args.out)
        last = DRAFTS / "last.txt"
        if args.file and (DRAFTS / args.file / "clips.json").exists():
            draft = DRAFTS / args.file
        elif args.file:
            draft = take(args.file)
        else:
            draft = DRAFTS / last.read_text().strip() if last.exists() else None
            draft = draft if draft and (draft / "clips.json").exists() else None
    except ValueError as e:
        raise SystemExit(str(e))
    if draft:
        last.write_text(draft.name)
    pygame.display.init()
    pygame.font.init()
    window = Window(draft)
    try:
        window.run()
    finally:
        window.close()
        pygame.quit()


if __name__ == "__main__":
    main()
