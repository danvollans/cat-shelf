#!/usr/bin/env python3
"""Makes a poster of the voice commands to print: a US Letter page each for the cat, the goblin and the projector.

    python3 poster/make_poster.py                       all three, with your names from voice.json
    python3 poster/make_poster.py --look inverted       with the white cat
    python3 poster/make_poster.py --cat-name Ziggy      with another name
    python3 poster/make_poster.py --check               only check that every voice command is on it

The commands come from voice.py and the pictures from pictures/. tiles.json says which words and which
picture stand for each command. If the two don't fit together, this says so and makes no poster.
An individual character, such as Zap, gets its page in its own repository: character-kit/poster.py makes it with what is here.
It needs Chrome or Chromium to make the PDF. See wiki/poster.md.
"""
import argparse
import base64
import html
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO))
import get_pictures                                                     # noqa: E402
import voice                                                            # noqa: E402

EXTRAS = ("shelves", "basket", "zzz", "yarn", "screen", "portal", "scribble", "lit", "unlit", "everyone")
COLORS = ("dark", "sunny")
KEYS = {"action", "say", "note", "picture", "with", "color", "who"}
FOLDERS = {"normal": "cat_clips", "cartoon": "cat_clips_cartoon", "goblin": "goblin_clips"}
SPARE = {"dark"}                        # "dark mode" alone: the poster has "dark mode on" and "dark mode off", which are clearer
EVERYONE = (("normal", "sit_023"), ("goblin", "cast_000"), ("cartoon", "sit_035"))      # in the picture for "next character"
BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "chrome",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            "/opt/pw-browsers/chromium")


def meant(say, commands):
    """The action that these words start: the one with the longest phrase in them. "Jump into the basket" is no jump."""
    found = [(len(p), a) for a, phrases in commands.items() for p in phrases if f" {p} " in f" {voice.plain(say)} "]
    return max(found)[1] if found else None


def find(folder, name):
    """A picture of a clip: WebP, or PNG if it was drawn just now."""
    path = get_pictures.PICTURES / folder / f"{name}.webp"
    return path if path.exists() else path.with_suffix(".png")


def folder(mode, white=False):
    """Where the pictures of a character are. Only the cats have a white look."""
    return str(FOLDERS[mode]) + ("_white" if white and mode in ("normal", "cartoon") else "")


def problems(kind, tiles, commands, modes):
    """Everything that would make the poster wrong or incomplete, in words."""
    out, known = [], [t.get("action") for t in tiles]
    for action, phrases in commands.items():
        if action not in known and action not in SPARE:
            out.append(f'the command "{phrases[0]}" is not on the poster. Add a line with "action": "{action}".')
    for t in tiles:
        name = f'"{t.get("say", t.get("action"))}"'
        if set(t) - KEYS or not t.get("action") or not t.get("say"):
            out.append(f'{name}: a line needs "action" and "say", and may have {", ".join(sorted(KEYS - {"action", "say"}))}.')
            continue
        if t["action"] not in commands:
            out.append(f'{name}: there is no command "{t["action"]}" any more.')
        elif meant(t["say"], commands) != t["action"]:
            out.append(f'{name}: saying this does not start "{t["action"]}". It listens for: {", ".join(commands[t["action"]])}.')
        if known.count(t["action"]) > 1:
            out.append(f'{name}: "{t["action"]}" is there more than once.')
        if t.get("with") not in (None, *EXTRAS):
            out.append(f'{name}: "with" can be {", ".join(EXTRAS)}.')
        if t.get("color") not in (None, *COLORS):
            out.append(f'{name}: "color" can be {" or ".join(COLORS)}.')
        if t.get("who") not in (None, *FOLDERS):
            out.append(f'{name}: "who" can be {", ".join(FOLDERS)}.')
            continue
        if not t.get("picture") and t.get("with") not in ("screen", "everyone"):
            out.append(f'{name}: it needs a "picture".')
        wanted = [t.get("picture"), {"basket": "basket_000", "portal": "portal_swirl_000"}.get(t.get("with"))]
        drawn = [(m, p) for m in ([t["who"]] if t.get("who") else modes) for p in wanted if p]
        for mode, p in EVERYONE if t.get("with") == "everyone" else drawn:
            out += [f"{name}: there is no picture {f}/{p}." for f in dict.fromkeys((folder(mode), folder(mode, True)))
                    if not find(f, p).exists()]
    return [f"{kind}: {p}" for p in dict.fromkeys(out)]


def data(path, kind=None):
    return f"data:{kind or 'image/' + path.suffix[1:]};base64,{base64.b64encode(path.read_bytes()).decode()}"


def size(path):
    """Width and height of a picture."""
    top = path.read_bytes()[:30]
    if path.suffix == ".png":
        return struct.unpack(">II", top[16:24])
    if top[12:16] == b"VP8L":                               # lossless WebP
        bits = int.from_bytes(top[21:25], "little")
        return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1
    return tuple(int.from_bytes(top[i:i + 3], "little") + 1 for i in (24, 27))      # WebP with extras


class Clips:
    def __init__(self, folder):
        self.folder = folder

    def img(self, name, style=""):
        return f'<img src="{data(find(self.folder, name))}" style="{style}">'

    def in_basket(self, name):
        """The cat behind the rim of its basket. In clips.json, x and y say how far a picture reaches left and up from the paws."""
        meta = json.loads((get_pictures.PICTURES / self.folder / "clips.json").read_text())
        parts = []
        for clip, shift in ((name, -meta["basket"] / meta["units_per_px"]), ("basket_000", 0)):
            path = find(self.folder, clip)
            at = next(f for f in meta["clips"][clip.rsplit("_", 1)[0]] if f["file"] == path.name)
            width, height = size(path)
            parts.append((shift - at["x"], -at["y"], width, height, path))
        left, top = min(p[0] for p in parts), min(p[1] for p in parts)
        right, bottom = max(p[0] + p[2] for p in parts), max(p[1] + p[3] for p in parts)
        images = "".join(f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="{data(p)}"/>'
                         for x, y, w, h, p in parts)
        return f'<svg class="whole" viewBox="{left} {top} {right - left} {bottom - top}">{images}</svg>'


SHELVES = '<svg class="over shelves" viewBox="0 0 200 120"><rect x="2" y="104" width="62" height="10" rx="3"/>' \
          '<rect x="136" y="74" width="62" height="10" rx="3"/></svg>'
ZZZ = '<svg class="over zzz" viewBox="0 0 120 90">' + "".join(
    f'<text x="{x}" y="{y}" font-size="{s}" transform="rotate(-10 {x} {y})">Z</text>'
    for x, y, s in ((6, 82, 24), (30, 64, 34), (64, 48, 46))) + "</svg>"
SCRIBBLE = '''<svg class="over scribble" viewBox="0 0 150 120"><path d="M38 88C14 88 6 66 20 54C10 34 32 18 48 25C58 6 92 6
101 22C124 16 143 34 134 52C148 68 134 90 110 87C98 98 76 98 66 92L38 114Z" fill="#fff" stroke="#1d1430" stroke-width="5"
stroke-linejoin="round"/><path d="M34 62C28 40 52 34 56 52C60 74 36 76 46 56C56 32 78 28 74 50C70 78 52 74 66 54C82 30 104 32
96 52C86 76 70 74 84 56C98 38 124 42 116 58C106 76 90 70 78 62C62 50 48 60 60 70C76 80 96 66 104 74" fill="none"
stroke="#1d1430" stroke-width="4" stroke-linecap="round"/></svg>'''
YARN = '''<svg class="over yarn" viewBox="0 0 60 60"><circle cx="30" cy="30" r="26" fill="#f0567f" stroke="#1d1430"
stroke-width="3"/><path fill="none" stroke="#a82450" stroke-width="2.6" stroke-linecap="round" d="M9 22C22 14 38 14 51 22M6
32C22 22 40 22 54 32M10 43C22 32 40 32 50 43M20 8C12 24 14 40 24 53M36 6C46 20 46 38 38 53"/></svg>'''


PROJECTOR = '''<svg class="hero" viewBox="0 0 190 130"><path d="M118 60L188 8V112L118 78Z" fill="#ffe08a"/><g stroke="#1d1430"
stroke-width="5" stroke-linejoin="round"><path d="M26 92V108M96 92V108" stroke-linecap="round"/><rect x="6" y="36" width="110"
height="58" rx="14" fill="#fff"/><circle cx="92" cy="66" r="19" fill="#8fd0dc"/></g><circle cx="92" cy="66" r="8"
fill="#1d1430"/><path d="M22 54H52M22 66H52M22 78H52" stroke="#1d1430" stroke-width="5" stroke-linecap="round"/></svg>'''
GEAR = '<svg class="gear" viewBox="-50 -50 100 100">' + "".join(
    f'<rect x="-9" y="-49" width="18" height="98" rx="5" transform="rotate({a})"/>' for a in (0, 45, 90, 135)) \
    + '<circle r="38"/><text y="18">?</text></svg>'


def art(tile, clips, white):
    picture, extra = tile.get("picture"), tile.get("with")
    if tile.get("who"):
        # "Dark mode on" and "off" show what the wall looks like then, whatever the rest of the poster shows.
        clips = Clips(folder(tile["who"], {"lit": False, "unlit": True}.get(extra, white)))
    if extra == "everyone":
        return '<div class="row">' + "".join(Clips(folder(m, white)).img(p) for m, p in EVERYONE) + "</div>"
    if extra in ("lit", "unlit"):
        return f'<div class="screen {extra}">{clips.img(picture)}</div>'
    if extra == "shelves":
        return SHELVES + clips.img(picture, "height:82%;margin-bottom:10%")
    if extra == "basket":
        return clips.in_basket(picture)
    if extra == "zzz":
        return clips.img(picture, "height:88%;margin-right:20%;max-width:80%") + ZZZ
    if extra == "yarn":
        return clips.img(picture, "height:88%;margin-right:14%") + YARN
    if extra == "scribble":
        return clips.img(picture, "height:80%;margin-right:22%") + SCRIBBLE
    if extra == "portal":
        return clips.img(picture, "height:88%;margin-right:-8%") + clips.img("portal_swirl_000", "height:94%")
    if extra == "screen":
        return f'<div class="screen{" on" if picture else ""}">{clips.img(picture) if picture else ""}</div>'
    return clips.img(picture)


def page(kind, name, who, hero, tiles, clips=None, footer="", white=False, style=""):
    boxes = "".join(
        f'<div class="tile {t.get("color", "")}"><div class="art">{art(t, clips, white)}</div><b>{html.escape(t["say"])}</b>'
        + (f'<i>{html.escape(t["note"])}</i>' if t.get("note") else "") + "</div>" for t in tiles)
    columns = 3 if len(tiles) <= 15 else 4
    size = {3: 23 if len(tiles) <= 9 else 20, 4: 16}[columns]
    return f'''<section class="{kind}" style="--columns:{columns};--size:{size}pt;{style}"><header>{clips.img(hero) if clips else hero}<div>
<small>{"Always start with" if clips else "Whoever is on the wall, start with"}</small><h1>“Hey {html.escape(name)}!”</h1>
<p>{"<span>?</span>" if clips else GEAR} pops up when {html.escape(who)} is listening. Then say:</p></div></header>
<main>{boxes}</main><footer>{footer}</footer></section>'''


STYLE = '''@page{size:8.5in 11in;margin:0}*{box-sizing:border-box;margin:0}
body{font-family:Fredoka;color:#1d1430;-webkit-print-color-adjust:exact;print-color-adjust:exact}
section{width:8.5in;height:11in;padding:.42in .45in .3in;display:flex;flex-direction:column;break-after:page;overflow:hidden}
section:last-child{break-after:auto}
.white{--main:#5b3a9e;--ink:#fff;--soft:#cdbcf0;--deep:#a88fe0}.black{--main:#b79cec;--ink:#1d1430;--soft:#e6dcfa;--deep:#b79cec}
.goblin{--main:#2f6b2a;--ink:#fff;--soft:#e4efc6;--deep:#b9d684}
.projector{--main:#17607a;--ink:#fff;--soft:#d3ecf2;--deep:#97cddb}
header{background:var(--main);color:var(--ink);border-radius:.3in;height:1.95in;display:flex;align-items:center;gap:.3in;
padding:.12in .4in;flex:none}header img,.hero{height:1.7in}.hero{height:1.35in}.gear{height:1.9em;vertical-align:middle;fill:#fff}
.gear text{fill:#1d1430;font-size:50px;font-weight:700;text-anchor:middle}header div{flex:1;min-width:0}
small{font-size:19pt;font-weight:600}h1{font-size:54pt;line-height:1;font-weight:700;white-space:nowrap}
p{font-size:16pt;font-weight:600;margin-top:.08in;white-space:nowrap}p span{display:inline-block;background:#fff;color:#1d1430;
border-radius:50%;width:1.45em;line-height:1.45em;text-align:center;font-weight:700}
main{flex:1;min-height:0;display:flex;flex-wrap:wrap;justify-content:center;gap:.14in;margin-top:.16in}
.tile{width:calc((100% - (var(--columns) - 1)*.14in)/var(--columns) - .01in);height:var(--height);background:var(--soft);
border-radius:.22in;padding:.12in .1in .1in;display:flex;flex-direction:column;align-items:center;text-align:center;overflow:hidden}
.dark{background:var(--deep)}.sunny{background:#ffe08a}
.art{flex:1;min-height:0;width:100%;position:relative;display:flex;justify-content:center;align-items:flex-end}
.art>img{height:100%;max-width:100%;object-fit:contain;object-position:bottom}.whole{height:100%;max-width:100%}
b{font-size:var(--size);line-height:1.02;font-weight:700;margin-top:.07in;max-width:100%}
i{font-style:normal;font-weight:600;font-size:calc(var(--size)*.57);line-height:1.1;margin-top:.03in}
.over{position:absolute}.zzz{right:-3%;top:0;height:66%}.zzz text{font-family:Fredoka;font-weight:700;fill:#fff;stroke:#1d1430;
stroke-width:5;paint-order:stroke;stroke-linejoin:round}.scribble{right:0;top:0;height:52%}.yarn{right:3%;bottom:0;height:36%}
.shelves{left:0;bottom:0;width:100%;fill:#8a5a34}
.screen{height:92%;aspect-ratio:1.45;max-width:96%;background:#0c0814;border:.05in solid #fff;border-radius:.1in;display:flex;
justify-content:center;align-items:flex-end;padding:.06in}.on{background:var(--main)}.screen img{height:100%}
.lit{background:#cdbcf0}.row{position:relative;height:100%;width:100%}
.row img{position:absolute;bottom:0;left:0;height:62%}.row img:first-child{transform:scaleX(-1)}.row img:nth-child(2){left:36%;height:94%}.row img:nth-child(3){left:auto;right:-1%}
footer{height:.2in;font-size:7.5pt;font-weight:600;text-align:center;padding-top:.07in;color:#555;flex:none}'''
# Long names and long commands get smaller letters until they fit.
FIT = '''document.fonts.ready.then(()=>{const shrink=(e,bad)=>{let s=parseFloat(getComputedStyle(e).fontSize);
while(bad(e)&&s>12)e.style.fontSize=--s+"px"};
document.querySelectorAll("h1,p").forEach(e=>shrink(e,e=>e.scrollWidth>e.clientWidth));
document.querySelectorAll("b,i").forEach(e=>shrink(e,e=>e.scrollWidth>e.clientWidth||
e.getBoundingClientRect().height>2.3*parseFloat(getComputedStyle(e).fontSize)))})'''


def print_pdf(page_file, pdf, browser):
    """Let a browser print it. Returns what went wrong, or None."""
    with tempfile.TemporaryDirectory() as profile:
        command = [browser, "--headless", "--disable-gpu", f"--user-data-dir={profile}", "--no-pdf-header-footer",
                   "--virtual-time-budget=5000", f"--print-to-pdf={pdf}", page_file.as_uri()]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            command.insert(1, "--no-sandbox")                   # Chrome refuses to run as root otherwise
        try:
            done = subprocess.run(command, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as e:
            return str(e)
    return None if pdf.exists() else done.stderr[-500:] or "it made no file"


def titled(name):
    return " ".join(w[:1].upper() + w[1:] for w in name.split())


def switch_words(tile, names):
    """ "Switch to Ziggy" where a character has a name of its own, and "switch to the goblin" where it has not."""
    mode = tile["action"].removeprefix("show-")
    name = voice.plain(names.get(mode, ""))
    own = name not in ("", "cat", "goblin") and [voice.plain(names[m]) for m in FOLDERS].count(name) == 1
    return {**tile, "say": f"switch to {titled(name)}"} if own else tile


def make_pdf(pages, out):
    """Print the pages to a PDF. Without a browser to do it, this stops with a message and leaves the pages as HTML."""
    fonts = "".join(f'@font-face{{font-family:Fredoka;font-weight:{w};src:url('
                    f'{data(HERE / f"fredoka-latin-{w}-normal.woff2", "font/woff2")})}}' for w in (600, 700))
    # Rows share the height that the title leaves: 11 - .42 - 1.95 - .16 - .2 - .3 inches.
    rows = 'document.querySelectorAll("main").forEach(m=>{const c=+getComputedStyle(m).getPropertyValue("--columns"),' \
           'r=Math.ceil(m.children.length/c);m.style.setProperty("--height",`calc((7.96in - ${r-1}*.14in)/${r})`)});'
    text = f'<!doctype html><meta charset="utf-8"><title>Voice commands</title><style>{fonts}{STYLE}</style>' \
           f'{"".join(pages)}<script>{rows}{FIT}</script>'

    pdf = out.expanduser().resolve()
    pdf.parent.mkdir(parents=True, exist_ok=True)
    pdf.unlink(missing_ok=True)
    page_file = pdf.with_suffix(".html")
    page_file.write_text(text, encoding="utf-8")
    browser = next((b for b in map(shutil.which, BROWSERS) if b), None)
    failed = print_pdf(page_file, pdf, browser) if browser else "Chrome or Chromium was not found"
    if failed:
        sys.exit(f"No PDF: {failed}\nOpen {page_file} in a browser and print it from there: Letter, no margins, "
                 "with background graphics.")
    page_file.unlink()
    print(f"Made {pdf}")


def main():
    ap = argparse.ArgumentParser(description="Make a poster of the voice commands to print.")
    ap.add_argument("--mode", choices=(*FOLDERS, "projector"), action="append",
                    help="who gets a page; give it more than once for more pages (default: cartoon, goblin and projector)")
    ap.add_argument("--look", choices=("normal", "inverted"), default="normal", help="inverted: the white cat")
    ap.add_argument("--cat-name", help="default: the name in voice.json")
    ap.add_argument("--goblin-name", help="default: the name in voice.json")
    ap.add_argument("--out", type=Path, default=HERE / "voice-command-poster.pdf", help="the PDF to make")
    ap.add_argument("--check", action="store_true", help="only check that the poster has every command")
    args = ap.parse_args()
    get_pictures.main()

    try:
        tiles = json.loads((HERE / "tiles.json").read_text(encoding="utf-8"))
    except ValueError as e:
        sys.exit(f"tiles.json has a typing mistake: {e}")
    wrong = problems("goblin", tiles["goblin"], voice.COMMANDS["goblin"], ["goblin"])
    for mode in ("normal", "cartoon"):
        wrong += problems("cat", tiles["cat"], voice.COMMANDS[mode], [mode])
    shown = {a: names for a, names in voice.switches(dict(voice.DEFAULTS)).items() if a.removeprefix("show-") in FOLDERS}
    wrong += problems("projector", tiles["projector"], {**voice.PROJECTOR, **shown}, [])
    if wrong:
        sys.exit("The poster does not fit the voice commands. Change poster/tiles.json:\n- " + "\n- ".join(dict.fromkeys(wrong)))
    if args.check:
        print("The poster has every voice command.")
        return

    try:
        names = voice.settings()
    except ValueError as e:
        sys.exit(str(e))
    cats = [m for m in ("normal", "cartoon") if m in (args.mode or ())] or ["cartoon"]
    names.update({m: args.cat_name for m in cats if args.cat_name})
    names["goblin"] = args.goblin_name or names["goblin"]
    white, pages = args.look == "inverted", []
    for mode in dict.fromkeys(args.mode or ["cartoon", "goblin", "projector"]):
        name = titled(names[mode])
        if mode == "projector":
            lines = [switch_words(t, names) for t in tiles["projector"]]
            pages.append(page(mode, name, "the projector" if name.lower() == mode else name, PROJECTOR, lines, white=white,
                              footer="Goblin model by milakpro, CC BY 4.0, changed"))
        elif mode == "goblin":
            pages.append(page(mode, name, "he", "toss_000", tiles[mode], Clips(folder(mode)),
                              "Goblin model by milakpro, CC BY 4.0, changed"))
        else:
            pages.append(page("white" if white else "black", name, "the cat" if name.lower() == "cat" else name, "sit_035",
                              tiles["cat"], Clips(folder(mode, white))))
    make_pdf(pages, args.out)


if __name__ == "__main__":
    main()
