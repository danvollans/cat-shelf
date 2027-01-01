"""Make the page with the voice commands of a character, to print: python poster.py build/module NAME-poster.pdf [--name SPARKY]

Start it in the folder of the character's repository. It looks like the poster of cat shelf itself (poster/make_poster.py).
The commands come from module/character.json, so a new one is on the page by itself: with the first words for it, and the
middle picture of its move. poster.json, which does not have to be there, says what to do better:

    {"color": "#3b4cb0", "who": "he", "hero": "dance_086", "footer": "",
     "tiles": [{"action": "hug", "say": "give me a hug", "note": "", "picture": "hug_054"}]}
"""
import argparse
import json
import sys
from pathlib import Path

CAT_SHELF = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(CAT_SHELF), str(CAT_SHELF / "poster")]
import make_poster
import voice

KEYS = {"color", "who", "hero", "footer", "tiles"}


def mix(color, white):
    """The color with this much white in it."""
    return "#" + "".join(f"{round(int(color[i:i + 2], 16) * (1 - white) + 255 * white):02x}" for i in (1, 3, 5))


def palette(color):
    """All colors of the page from the one of the title: dark letters on a light one, white letters on a dark one."""
    light = sum(w * int(color[i:i + 2], 16) for w, i in ((.299, 1), (.587, 3), (.114, 5))) > 150
    return f'--main:{color};--ink:{"#1d1430" if light else "#fff"};--soft:{mix(color, .78)};--deep:{mix(color, .5)}'


def lines(own, commands, clips, hero):
    """A line for each command: what poster.json says, and something sensible for the rest."""
    def auto(action):
        moves = clips.get(action)
        return {"action": action, "say": commands[action][0],
                "picture": Path(moves[len(moves) // 2]["file"]).stem if moves else hero}
    usual = {"wakeup": {"say": "wake up", "picture": hero, "color": "sunny"},
             "shutdown": {"say": "shut down", "note": "the wall goes dark", "with": "screen", "color": "dark"},
             "startup": {"say": "start up", "note": "the picture comes back", "picture": hero, "with": "screen", "color": "sunny"}}
    said = {t.get("action"): t for t in own}
    out = [{**(auto(t["action"]) if t.get("action") in commands else {}), **usual.get(t.get("action"), {}), **t} for t in own]
    out += [auto(a) for a in commands if a not in said and a not in usual]
    # Those that every character has go last. Waking up is only worth a place if it can be asleep.
    return out + [{"action": a, **t} for a, t in usual.items() if a not in said and (a != "wakeup" or "sleep" in commands)]


def main():
    ap = argparse.ArgumentParser(description="Make the page with the voice commands of a character, to print.")
    ap.add_argument("folder", type=Path, help="with the finished pictures and clips.json")
    ap.add_argument("out", type=Path, help="the PDF to make")
    ap.add_argument("--name", help="what you call it at home, if that is not its own name")
    args = ap.parse_args()
    mode = voice.add(Path("module"))
    try:
        plan = json.loads(Path("poster.json").read_text(encoding="utf-8")) if Path("poster.json").exists() else {}
    except ValueError as e:
        sys.exit(f"poster.json has a typing mistake: {e}")
    clips = json.loads((args.folder / "clips.json").read_text(encoding="utf-8"))["clips"]
    make_poster.FOLDERS[mode] = args.folder.resolve()
    commands, color = voice.COMMANDS[mode], plan.get("color", "#3f4a8a")
    hero = plan.get("hero") or Path(clips.get("idle", next(iter(clips.values())))[0]["file"]).stem
    tiles = lines(plan.get("tiles", []), commands, clips, hero)

    wrong = [f'"{k}" means nothing here. There can be {", ".join(sorted(KEYS))}.' for k in sorted(set(plan) - KEYS)]
    if len(color) != 7 or color[0] != "#" or set(color[1:].lower()) - set("0123456789abcdef"):
        wrong.append(f'"color" must be like #3f4a8a, not {color}.')
    if not make_poster.find(args.folder.resolve(), hero).exists():
        wrong.append(f'"hero": there is no picture {hero}.')
    wrong += make_poster.problems(mode, tiles, commands, [mode])
    if wrong:
        sys.exit("The poster does not fit the character. Change poster.json:\n- " + "\n- ".join(wrong))

    name = make_poster.titled(voice.plain(args.name or voice.DEFAULTS[mode]))
    make_poster.make_pdf([make_poster.page(mode, name, plan.get("who") or name, hero, tiles,
                                           make_poster.Clips(args.folder.resolve()), plan.get("footer", ""),
                                           style=palette(color))], args.out)


if __name__ == "__main__":
    main()
