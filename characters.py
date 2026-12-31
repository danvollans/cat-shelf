#!/usr/bin/env python3
"""Characters that are not part of this program: modules in the folder characters/, one folder for each.

A module brings everything about a character: its pictures, its moves, its name and its voice commands. The program,
voice control and the desktop widget look in that folder when they start, so nothing else has to be changed.

    python3 characters.py                       list the modules that are there
    python3 characters.py add FILE.character    add one, or the moves in the file to the one that is there
    python3 characters.py remove NAME
    python3 characters.py pack DIR [--only stab,walk] [--out FILE]      make a .character file from a folder

A copy of a Git repository in characters/ works too. See wiki/new-character.md for what is in a module.
Only add modules that you trust: they can hold Python code, which runs as a part of this program.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

DATA = Path(os.environ.get("CAT_SHELF_DATA") or Path(__file__).resolve().parent)       # as in cat_shelf.py
HOME = DATA / "characters"
SHIPPED = Path(__file__).resolve().parent / "characters"      # those that came with an installed program
OWN = ("normal", "cartoon", "goblin")       # the program's own characters
FORMAT = 1                                  # of the modules that this version understands


def spoken(text):
    """Is there anything to say in it?"""
    return isinstance(text, str) and re.search("[a-zA-Z]", text)


def about(folder):
    """What character.json says. Raises ValueError with a message for people."""
    try:
        out = json.loads((folder / "character.json").read_text(encoding="utf-8"))
        assert re.fullmatch("[a-z][a-z0-9_]*", out["mode"]) and spoken(out["name"])
        assert all(re.fullmatch("[a-z][a-z0-9_]*", k) and isinstance(v, list) and v and all(isinstance(p, str) and spoken(p) for p in v)
                   for k, v in out["commands"].items())
    except (OSError, ValueError, KeyError, TypeError, AttributeError, AssertionError) as e:
        raise ValueError(f"character.json is missing or has a mistake {e}".rstrip()) from None
    if out["mode"] in OWN:
        raise ValueError(f'"{out["mode"]}" is one of the program\'s own characters: the module needs another "mode"')
    if out.get("format", FORMAT) != FORMAT:
        raise ValueError("it was made for another version of cat shelf")
    return out


def find(quiet=True):
    """The modules that can be played: {mode: folder}. One that has a mistake is left out.

    Your own copy of a module goes before the one that came with the program."""
    out = {}
    for folder in [f for home in dict.fromkeys((HOME, SHIPPED)) if home.is_dir() for f in sorted(home.iterdir())]:
        if not folder.is_dir() or folder.name.startswith("."):
            continue
        try:
            mode = about(folder)["mode"]
            if mode in out and out[mode].parent != folder.parent:
                continue
            if mode in out:
                raise ValueError(f"{out[mode].name} has the same mode, {mode}")
            if not json.loads((folder / "clips.json").read_text(encoding="utf-8"))["clips"]:
                raise ValueError("it has no moves")
            out[mode] = folder
        except (OSError, ValueError, KeyError, TypeError) as e:
            if not quiet:
                print(f"Note: the character in {folder} is left out: {e}", file=sys.stderr)
    return out


def title(folder):
    """What to call it in a menu."""
    who = about(folder)
    return str(who.get("title") or who["name"].capitalize())


def behaviour(folder, strict=False):
    """The class of a character: that in its character.py, or the plain one that plays a clip for each command.

    Without strict, a character.py with a mistake is left out, and the character still does its plain moves."""
    import cat_shelf
    kind = cat_shelf.Newcomer
    if (folder / "character.py").exists():
        try:
            spec = importlib.util.spec_from_file_location("character", folder / "character.py")
            module = importlib.util.module_from_spec(spec)
            kept, sys.dont_write_bytecode = sys.dont_write_bytecode, True       # an old copy must never stand in for a new file
            try:
                spec.loader.exec_module(module)
            finally:
                sys.dont_write_bytecode = kept
            kind = module.Character
        except Exception as e:
            if strict:
                raise
            print(f"Note: {folder / 'character.py'} does not work, so only the plain moves are there: {type(e).__name__}: {e}", file=sys.stderr)
    return type("Module", (kind,), {"actions": tuple(about(folder)["commands"])})


def mode_of(folder):
    try:
        return about(folder)["mode"]
    except ValueError:
        return None


def take(file, home=HOME):
    """Add a .character file to its folder in home. Returns that. Raises ValueError if it does not fit."""
    home.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home, prefix=".") as new:
        new = Path(new)
        try:
            with zipfile.ZipFile(file) as z:
                z.extractall(new)
        except (OSError, zipfile.BadZipFile):
            raise ValueError(f"{Path(file).name} is not a .character file") from None
        mode = about(new)["mode"]
        shipped = find().get(mode) if home == HOME else None
        draft = next((d for d in home.iterdir() if d.is_dir() and d.name != new.name and (d / "character.json").exists()
                      and mode_of(d) == mode), home / mode)
        if shipped and not draft.exists():              # a file may hold one move: the others come from the program's copy
            shutil.copytree(shipped, draft)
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
                    raise ValueError("these pictures have another size than those that are there: all moves are needed at once")
            (new / "clips.json").write_text(json.dumps(meta), encoding="utf-8")
        elif not (draft / "clips.json").exists():
            raise ValueError(f"{Path(file).name} has no pictures, and there is nothing yet to add it to")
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


def main():
    ap = argparse.ArgumentParser(description="Characters from modules: list, add, remove or make them.")
    sub = ap.add_subparsers(dest="what")
    sub.add_parser("list", help="show the modules that are there")
    sub.add_parser("add", help="add a .character file").add_argument("file", type=Path)
    sub.add_parser("remove", help="remove a module").add_argument("name")
    make = sub.add_parser("pack", help="make a .character file from a folder with a character in it")
    make.add_argument("folder", type=Path)
    make.add_argument("--only", help="only these moves, such as walk,jump")
    make.add_argument("--out", type=Path, help="the file to make")
    args = ap.parse_args()
    try:
        if args.what == "pack":
            pack(args.folder, args.only.split(",") if args.only else None, args.out)
        elif args.what == "add":
            print(f"Added. Play it with: --mode {about(take(args.file))['mode']}")
        elif args.what == "remove":
            folder = find().get(args.name)
            if not folder:
                raise ValueError(f"there is no module {args.name}")
            if folder.parent != HOME:
                raise ValueError(f"{args.name} came with the program and stays with it")
            if folder.is_symlink() or (folder / ".git").exists():
                raise ValueError(f"{folder} is a Git copy or a link: remove it by hand, so that no work is lost")
            shutil.rmtree(folder)
            print(f"Removed {args.name}.")
            names = DATA / "voice.json"
            if names.exists() and f'"{args.name}"' in names.read_text(encoding="utf-8"):
                print(f"Now take its line out of {names} too, or voice control will not know what to make of it.")
        else:
            for mode, folder in find(quiet=False).items():
                print(f"--mode {mode}    {title(folder)}: {', '.join(about(folder)['commands'])}")
    except (OSError, ValueError) as e:
        raise SystemExit(f"That did not work: {e}")


if __name__ == "__main__":
    main()
