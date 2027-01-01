#!/usr/bin/env python3
"""Listens for "hey cat" and a command, for cat_shelf.py --voice on.

All of it happens on this computer: no sound is saved or sent anywhere.

    ./voice_setup.sh                        once, to install the speech recognizer
    python3 voice.py --mode goblin          try the microphone without the picture: prints what it hears

cat_shelf.py runs this file as a program of its own, so that listening never slows the picture.
"""
import argparse
import difflib
import functools
import json
import math
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import characters

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("CAT_SHELF_DATA") or HERE)       # as in cat_shelf.py
CONFIG = DATA / "voice.json"
MODELS = next((d for d in [HERE / "voice"] if d.exists()), DATA / "voice")      # a download brings them along
PACKED = getattr(sys, "frozen", False)                      # the finished Mac or Windows app: no Python of its own
BY_SOUND = MODELS / "sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20"                 # better at names, and from a distance
BY_LETTER = MODELS / "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"         # better at some commands
DOWNLOADS = "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models"
CHECKSUMS = {BY_SOUND: "68447f4fbc67e70eee3a93961f36e81e98f47aef73ce7e7ca00885c6cd3616a6",
             BY_LETTER: "f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a"}
RATE = 16000
CHILD = 1.25                    # a child's voice is about this much higher than those the recognizer learned from
CHUNK = RATE // 10
LINUX = sys.platform.startswith("linux")       # records with arecord there, and with sounddevice on a Mac or Windows
MAC, WINDOWS = sys.platform == "darwin", sys.platform == "win32"
USUAL = "the usual microphone"
DEFAULTS = {"normal": "cat", "cartoon": "cat", "goblin": "goblin",      # what each of them is called
            "projector": "projector",       # for what is not up to one of them: "hey projector, switch to the goblin"
            "sounds_like": {},              # other spellings of a name: {"ziggy": ["ziggee"]}
            "sensitivity": "medium",        # or low, or high: how easily it takes something for a name
            "seconds": 6,                   # how long they wait for a command
            "microphone": "auto"}           # or a name, see wiki/voice-control.md

# For a name, by sound and by letter: how much the recognizer helps it along, and how sure it must be.
SENSITIVITY = {"low": ((3.0, 0.02), (2.0, 0.05)), "medium": ((4.0, 0.01), (3.0, 0.02)), "high": ((5.0, 0.005), (4.0, 0.01))}

# What you can say. The key is the action: do_jump and so on in cat_shelf.py.
ALL = {
    "shutdown": ["shut down", "shutdown", "turn off"],
    "startup": ["start up", "startup", "start it up", "start", "turn on"],
    "wakeup": ["wake up", "wake it up", "time to wake up"],         # from a long rest, and it brings the picture back too
}
CAT = {
    "jump": ["jump", "jump up", "jump down", "go jump"],
    "basket": ["basket", "in the basket", "into the basket", "go hide", "hide"],
    "scratch": ["scratch", "scratch the wall", "scratch it"],
    "stretch": ["stretch", "do a stretch", "big stretch"],
    "nap": ["take a nap", "nap time", "go to sleep", "go to bed"],
    "lick": ["lick your paw", "lick your paws", "clean your paw", "wash your paws", "lick"],
    "rest": ["sleep for a while", "for a while", "sleep a while"],
    "sit": ["sit down", "sit", "stay"],
    "yarn": ["yarn", "play with the yarn", "play with the ball", "get the ball"],
}
GOBLIN = {
    "juggle": ["juggle", "juggle your knife", "throw your knife", "toss your knife",
               "sit down", "sit"],                  # that is how he juggles
    "rest": ["chill for a while", "for a while", "chill", "chill out"],
    "wakeup": ["do something", "do anything", "something"] + ALL["wakeup"],
    "stab": ["stab", "stab the air", "stab it", "attack", "fight"],
    "flip": ["backflip", "do a backflip", "do a flip", "flip"],
    "wheel": ["cartwheel", "do a cartwheel"],
    "portal": ["portal", "open a portal", "magic portal", "go through the portal", "teleport"],
}
NAMES = ("wake", "projector")   # the actions that are names, said after "hey"
MISHEARD = {
    "startup": ["start top", "stark up"],
    "nap": ["take an app", "take a nab"],
    "lick": ["like your paw", "lick your pa"],
    "juggle": ["jungle your knife"],
    "flip": ["back flip"],
    "wheel": ["cart wheel"],
}
PROJECTOR = {                   # after "hey projector"; "show-goblin" and so on come from switches()
    "show-next": ["next character", "switch character", "switch characters", "change character", "next one"],
    "dark-on": ["dark mode on", "turn on dark mode", "turn dark mode on", "dark on"],
    "dark-off": ["dark mode off", "turn off dark mode", "turn dark mode off", "dark off", "light mode"],
    "dark": ["dark mode"],                              # the other way round from how it is now
    "picture-off": ["shut down", "shutdown"],
    "picture-on": ["start up", "startup"],
}
COMMANDS = {"normal": {**CAT, **ALL}, "cartoon": {**CAT, **ALL}, "goblin": {**ALL, **GOBLIN}}


def add(folder):
    """A character from a module, by its character.json. Returns its mode."""
    about = characters.about(Path(folder))
    mode = about["mode"]
    DEFAULTS[mode] = about["name"]
    COMMANDS[mode] = {**about["commands"], **ALL}
    return mode


def modules():
    """Get to know the characters in the folder characters/."""
    for folder in characters.find().values():
        add(folder)


GONE = set()                    # names in voice.json without a module, which were told


def settings(path=CONFIG):
    """The names and the rest from voice.json. Raises ValueError with a message for people."""
    modules()
    out = dict(DEFAULTS)
    if path.exists():
        try:
            mine = json.loads(path.read_text())
        except ValueError as e:
            raise ValueError(f"{path.name} has a typing mistake: {e}")
        if not isinstance(mine, dict):
            raise ValueError(f"{path.name} must look like voice_example.json")
        for name in [k for k, v in mine.items() if k not in DEFAULTS and isinstance(v, str) and not difflib.get_close_matches(k, DEFAULTS)]:
            if name not in GONE:
                GONE.add(name)
                print(f"Note: {path.name} has a name for {name}, and no module of that name is there.", file=sys.stderr)
            del mine[name]
        unknown = sorted(set(mine) - set(DEFAULTS))
        if unknown:
            raise ValueError(f"{path.name}: I don't know {', '.join(unknown)}. Use {', '.join(DEFAULTS)}.")
        out.update(mine)
    for mode in [*COMMANDS, "projector"]:
        if not isinstance(out[mode], str) or not plain(out[mode]):
            raise ValueError(f'{path.name}: the name for "{mode}" needs letters from a to z, such as "ziggy".')
    if isinstance(out["seconds"], bool) or not isinstance(out["seconds"], (int, float)) or not 2 <= out["seconds"] <= 30:
        raise ValueError(f'{path.name}: "seconds" must be a number from 2 to 30.')
    if out["sensitivity"] not in SENSITIVITY:
        raise ValueError(f'{path.name}: "sensitivity" must be {", ".join(SENSITIVITY)}.')
    like = out["sounds_like"]
    if not isinstance(like, dict) or not all(isinstance(v, list) and all(isinstance(s, str) for s in v) for v in like.values()):
        raise ValueError(f'{path.name}: "sounds_like" must look like {{"ziggy": ["ziggee"]}}.')
    if not isinstance(out["microphone"], str):
        raise ValueError(f'{path.name}: "microphone" must be a name in quotes.')
    return out


def plain(text):
    """Only letters and single spaces. People may write "hey" with the name or leave it out."""
    text = re.sub(r"[^a-z ]", "", text.lower().replace("-", " "))
    return re.sub(r"^hey ", "", " ".join(text.split()))


# How English letters usually sound, for names that the recognizer's dictionary lacks. The first match counts.
LETTERS = [("tch", "CH"), ("sch", "S K"), ("igh", "AY"), ("ch", "CH"), ("sh", "SH"), ("th", "TH"), ("ph", "F"), ("wh", "W"),
           ("ck", "K"), ("ng$", "NG"), ("qu", "K W"), ("kn", "N"), ("ee", "IY"), ("ea", "IY"), ("ie$", "IY"), ("ey$", "IY"),
           ("ei", "EY"), ("ai", "EY"), ("ay", "EY"), ("oo", "UW"), ("ou", "AW"), ("ow$", "OW"), ("ow", "AW"), ("oa", "OW"),
           ("oy", "OY"), ("oi", "OY"), ("au", "AO"), ("aw", "AO"), ("ue$", "UW"), ("ar", "AA R"), ("er", "ER"), ("ir", "ER"),
           ("ur", "ER"), ("or", "AO R"), ("a$", "AH"), ("i$", "IY"), ("o$", "OW"), ("u$", "UW"), ("y$", "IY"), ("^y", "Y"),
           ("c(?=[eiy])", "S"), ("x", "K S"), ("a(?=[^aeiouy]e$)", "EY"), ("i(?=[^aeiouy]e$)", "AY"),
           ("o(?=[^aeiouy]e$)", "OW"), ("u(?=[^aeiouy]e$)", "UW"), ("(?<=[^aeiouy])e$", ""), ("a", "AE"), ("e", "EH"),
           ("i", "IH"), ("o", "AA"), ("u", "AH"), ("y", "IH"), ("b", "B"), ("c", "K"), ("d", "D"), ("f", "F"), ("g", "G"),
           ("h", "HH"), ("j", "JH"), ("k", "K"), ("l", "L"), ("m", "M"), ("n", "N"), ("p", "P"), ("q", "K"), ("r", "R"),
           ("s", "S"), ("t", "T"), ("v", "V"), ("w", "W"), ("z", "Z")]


def spell_out(word):
    """A guess at the sounds of a word that is in no dictionary, such as a made-up name."""
    word, out, at = re.sub(r"([^aeiou])\1", r"\1", word), [], 0
    while at < len(word):
        for letters, sounds in LETTERS:
            found = re.compile(letters.lstrip("^")).match(word, at)
            if found and not (letters[0] == "^" and at):
                out += sounds.split()
                at = found.end()
                break
        else:
            at += 1
    stress = iter("1" + "0" * len(out))         # the first vowel is the strong one
    return [x + next(stress) if x[0] in "AEIOU" else x for x in out]


def sounds(phrase, book):
    out = []
    for word in phrase.split():
        halves = next(((word[:i], word[i:]) for i in range(3, len(word) - 2)
                       if word[:i] in book and word[i:] in book), None)         # such as back and flip
        out += book.get(word) or (book[halves[0]] + book[halves[1]] if halves else spell_out(word))
    return out


def called(name, book):
    """The ways a name may sound after "hey", also when the h is lost across a room."""
    out = [sounds(name, book)]
    if re.search("g[eiy]", name):               # Gigi: as in giraffe, or as in gift?
        out += [["G" if x == "JH" else x for x in out[0]], ["JH" if x == "G" else x for x in out[0]]]
    out += [[x.replace("IY1", "IH1") for x in o] for o in out]
    return [hey + o for o in out for hey in (["HH", "EY1"], ["EY1"], ["HH", "EH1"])]


def spellings(name):
    """The name as the recognizer that goes by letters might spell it."""
    swaps = [(r"y$", "ie"), (r"y$", "ee"), (r"y$", "i"), (r"ie$", "y"), (r"i$", "y"), (r"a$", "er"), (r"a$", "ah"),
             (r"([bdfgklmnprstz])\1", r"\1"), (r"([aeiou])([bdgklmnpt])([aeiouy])", r"\1\2\2\3"),
             (r"u", "oo"), (r"oo", "u"), (r"^z", "s"), (r"^c(?=[aou])", "k"), (r"^k", "c"), (r"ph", "f"),
             (r"t$", "ts"), (r"t$", "p"), (r"n$", "ns"), (r"$", "s")]
    out = [name]
    for was, new in swaps:
        for word in out[:3]:
            other = re.sub(was, new, word)
            if other not in out:
                out.append(other)
    return out[:14]


def switches(config):
    """{"show-goblin": ["goblin", ...]}: what each character may be called after "switch to"."""
    shown = {mode: plain(characters.title(folder)) for mode, folder in characters.find().items()}
    names = [(mode, plain(config[mode])) for mode in COMMANDS]          # the names you chose go first
    names += [("normal", "black cat"), ("normal", "real cat"), ("normal", "realistic cat"), ("normal", "normal cat"),
              ("cartoon", "cartoon cat"), ("cartoon", "cartoon"), ("goblin", "goblin"), ("normal", "cat"), *shown.items()]
    out, taken = {}, {""}
    for mode, name in names:
        if name not in taken:
            taken.add(name)
            out.setdefault("show-" + mode, []).append(name)
    return out


def also(name, config):
    """A name, and the other spellings of it in voice.json."""
    like = {plain(k): v for k, v in config["sounds_like"].items()}
    return [name] + [plain(e) for e in like.get(name, ()) if plain(e)]


def keywords(mode, config, projector=True):
    """[(phrase, action)]; the action of the name itself is "wake", and that of the projector's name "projector"."""
    out = [(n, "wake") for n in also(plain(config[mode]), config)]
    if projector:
        out += [(n, "projector") for n in also(plain(config["projector"]), config)]
    return out + [(p, action) for action, phrases in COMMANDS[mode].items() for p in phrases]


def projector_keywords(config):
    """The same for what may follow "hey projector"."""
    out = [(p, action) for action, phrases in PROJECTOR.items() for p in phrases]
    shown = switches(config)
    for action, names in shown.items():
        for name in names:
            # Just the name is enough, unless another one ends like it: cat and cartoon cat.
            alone = [] if any(other.endswith(" " + name) for o in shown.values() for other in o) else [""]
            out += [(before + n, action) for n in also(name, config)
                    for before in alone + ["switch to ", "switch to the ", "to the ", "show me ", "show the ", "show me the "]]
    return out


@functools.lru_cache
def dictionary():
    """How English words sound."""
    book = {}
    for line in (BY_SOUND / "en.phone").read_text(encoding="utf-8").splitlines():
        word, *how = line.split()
        book.setdefault(word.lower(), how)
    return book


def by_sound(words, name=SENSITIVITY["medium"][0]):
    """Each phrase as the sounds it is made of, with its action and two numbers as in SENSITIVITY."""
    book = dictionary()
    for phrase, action in words:
        if action in NAMES:
            yield from ((how, action, *name) for how in called(phrase, book))
        else:
            yield sounds(phrase, book), action, 1.5, 0.05


def by_letter(words, name=SENSITIVITY["medium"][1]):
    """The same as pieces of written words. MISHEARD holds what this one makes of some phrases."""
    import sentencepiece
    pieces = sentencepiece.SentencePieceProcessor(model_file=str(BY_LETTER / "bpe.model"))
    actions = {a for _, a in words}
    for phrase, action in words + [(p, a) for a, phrases in MISHEARD.items() if a in actions for p in phrases]:
        for text in ["hey " + n for n in spellings(phrase)] if action in NAMES else [phrase]:
            yield pieces.encode(text.upper(), out_type=str), action, *(name if action in NAMES else (2.0, 0.05))


def lines(phrases):
    """The same in the way the recognizer wants it, each only once."""
    out = {}
    for how, action, help_along, sure in phrases:
        if "<unk>" not in how:
            out.setdefault(" ".join(how), f"{' '.join(how)} :{help_along} #{sure} @{action}")
    return list(out.values())


def build(model, by):
    """A recognizer. What it listens for comes with each of its streams, so that this can change at any time; here it
    only gets something that nobody says, because it wants to have something."""
    import sherpa_onnx
    part = lambda kind: str(next(iter(sorted(model.glob(f"{kind}-*chunk-16-left-64.int8.onnx"))), None)
                            or next(model.glob(f"{kind}-*chunk-16-left-64.onnx")))
    listfile = DATA / f"keywords-{os.getpid()}.txt"               # the recognizer wants them in a file
    listfile.write_text("\n".join(lines((how, "nothing", 0.1, 0.99) for how, *_ in by([("zucchini xylophone", "nothing")]))) + "\n", encoding="utf-8")
    try:
        return sherpa_onnx.KeywordSpotter(
            tokens=str(model / "tokens.txt"), encoder=part("encoder"), decoder=part("decoder"), joiner=part("joiner"),
            keywords_file=str(listfile), num_threads=1, max_active_paths=20)
    finally:
        listfile.unlink()


class Loudness:
    """Turns quiet voices up, and loud ones down, to the loudness the recognizer learned from."""
    VOICE, NOISE = 0.10, 0.012              # how loud a voice should become, and at most the noise of an empty room

    def __init__(self, most=100):
        self.most, self.gain, self.voice, self.quiet = most, 1.0, 0.0, []
        self.still = []
        self.silent = 0.0                                   # for how many seconds there was only the room itself

    def __call__(self, samples):
        import numpy as np
        samples = samples - samples.mean()
        level = float(np.sqrt((samples ** 2).mean()))
        self.voice = max(level, 0.90 * self.voice)          # follows a voice at once, and forgets it within a second
        self.quiet = (self.quiet + [level])[-50:]           # the quietest moments of 5 seconds are the room itself
        room = sorted(self.quiet)[len(self.quiet) // 5]
        hiss = float(np.sqrt((np.diff(samples) ** 2).mean()))       # without rumble, which comes and goes in a quiet room too
        self.still = (self.still + [hiss])[-50:]
        self.silent = 0.0 if hiss > 1.3 * sorted(self.still)[len(self.still) // 5] else self.silent + len(samples) / RATE
        gain = min(self.VOICE / max(self.voice, 1e-6), max(1.0, self.NOISE / max(room, 1e-6)), self.most)
        slope, self.gain = np.linspace(self.gain, gain, len(samples), dtype=np.float32), gain
        return np.clip(samples * slope, -1, 1)


class Hearing:
    """Feed it sound, get back "wake" and the names of actions.

    Two recognizers listen, because each catches what the other misses. Both listen twice: to the sound as it is,
    and slowed down, which turns a child's voice into a deeper one.
    """

    def __init__(self, words, projector=None, seconds=6, sensitivity="medium"):
        from concurrent.futures import ThreadPoolExecutor
        self.spotters = [build(BY_SOUND, by_sound), build(BY_LETTER, by_letter)]
        self.pool = ThreadPoolExecutor(4)                           # each copy of the sound on a processor core of its own
        self.use(words, projector, seconds, sensitivity)

    def use(self, words, projector=None, seconds=6, sensitivity="medium"):
        """What to listen for. projector: what counts only for some seconds after the projector's name. Those words
        have streams of their own, because "turn off dark mode" would be "turn off" to the others."""
        names = [(phrase, action) for phrase, action in words if action in NAMES]
        self.sets = {which: ["/".join(lines(by(some, name))) for by, name in zip((by_sound, by_letter), SENSITIVITY[sensitivity])]
                     for which, some in (("usual", words), ("projector", names + projector if projector else None)) if some}
        self.seconds = seconds
        self.clear()

    def start(self, which):
        self.streams[which] = [[(s.create_stream(words), rate) for rate in (RATE, round(RATE / CHILD))]
                               for s, words in zip(self.spotters, self.sets[which])]

    def clear(self):
        self.streams = {}                       # "usual" and "projector", but seldom both: that is twice the work
        self.start("usual")
        self.open, self.recent, self.held = 0.0, [], []     # seconds left for the projector; the last sound; sound left out
        self.time, self.last = 0.0, {}
        self.loudness = Loudness()

    def feed(self, samples, behind=0.0):
        """behind: how many seconds of sound are waiting after this. Silence is left out, and sooner to catch up."""
        import numpy as np
        long = len(samples) / RATE
        self.time += long
        samples = self.loudness(samples)
        if self.also_open() and self.time > self.open:
            del self.streams["projector"]
            if "usual" not in self.streams:
                self.start("usual")
        self.recent = (self.recent + [samples])[-8:]
        if self.loudness.silent > (0.5 if behind > 0.3 else 1.5):
            self.held = (self.held + [samples])[-3:]                # a little of it, for how the next word begins
            return []
        samples, self.held = np.concatenate([*self.held, samples]), []
        out = self.recognize(list(self.streams), samples)
        if "projector" in out and "projector" in self.sets:
            self.open = self.time + self.seconds + 1
            if not self.also_open():
                out += self.recognize(["projector"], np.concatenate(self.recent))   # what came while the name was recognized
                if self.time - self.last.get("wake", -9) > 1.5:
                    self.streams.pop("usual", None)
        if "wake" in out and "usual" not in self.streams:
            out += self.recognize(["usual"], np.concatenate(self.recent))
        return out

    def also_open(self):
        return "projector" in self.streams

    def recognize(self, which, samples):
        for w in which:
            if w not in self.streams:
                self.start(w)
        jobs = [(spotter, [self.streams[w][i][n] for w in which], samples) for n in range(2) for i, spotter in enumerate(self.spotters)]
        out = []
        for found in self.pool.map(lambda job: self.spot(*job), jobs):
            for word in found:
                if self.time - self.last.get(word, -9) > 1.5:       # not the same word from each of them
                    out.append(word)
                self.last[word] = self.time
        return out

    def lighter(self):
        """Rather hear a little less than fall behind. Returns whether there was something to leave out."""
        if len(self.spotters) == 1:
            return False
        self.spotters.pop()
        return True

    @staticmethod
    def spot(spotter, streams, samples):
        out = []
        for stream, rate in streams:
            stream.accept_waveform(rate, samples)       # a lower rate than the real one means: play it slower
            while spotter.is_ready(stream):
                spotter.decode_stream(stream)
                found = spotter.get_result(stream).strip()
                if found:
                    spotter.reset_stream(stream)
                    out.append(found)
        return out


def find_microphone():
    """The first USB microphone, or else the first of any kind. On a Mac or Windows, the one chosen in its settings."""
    if not LINUX:
        import sounddevice
        try:
            return f"{USUAL}, {sounddevice.query_devices(kind='input')['name']}"
        except (sounddevice.PortAudioError, ValueError):
            return None
    listed = subprocess.run(["arecord", "-l"], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"}).stdout
    cards = re.findall(r"^card \d+: (\S+) \[(.*?)\], device (\d+): (.*)$", listed, re.M)
    if not cards:
        return None
    card = next((c for c in cards if "usb" in " ".join(c).lower()), cards[0])
    return f"plughw:CARD={card[0]},DEV={card[2]}"


ALLOW = " Allow it for Cat Shelf, or for Terminal if you started it there, in System Settings > Privacy & Security > Microphone." if MAC else \
    " Allow it for desktop apps in Settings > Privacy & security > Microphone." if WINDOWS else ""


def say(word):
    print(word, flush=True)


def record(microphone):
    """The sound of a microphone, a tenth of a second at a time, until it stops."""
    if LINUX:
        recorder = subprocess.Popen(["arecord", "-q", "-D", microphone, "-f", "S16_LE", "-r", str(RATE), "-c", "1",
                                     "-t", "raw", "-B", "1000000"], stdout=subprocess.PIPE)
        try:
            while data := recorder.stdout.read(2 * CHUNK):
                yield data[:len(data) // 2 * 2]
        finally:
            recorder.kill()
            recorder.wait()
    else:
        import sounddevice
        try:
            with sounddevice.RawInputStream(RATE, CHUNK, None if microphone.startswith(USUAL) else microphone, 1, "int16") as stream:
                while True:
                    yield bytes(stream.read(CHUNK)[0])
        except (sounddevice.PortAudioError, ValueError) as e:       # unplugged, or no such microphone
            say(f"# {e}")


def steadily(microphone):
    """The same as record(), with how many seconds wait after each piece. It goes on recording while the recognizers are
    busy, so that a slow computer hears everything, if a little later."""
    pieces = queue.Queue()

    def fill():
        try:
            for data in record(microphone):
                pieces.put(data)
        finally:
            pieces.put(None)
    threading.Thread(target=fill, daemon=True).start()
    while data := pieces.get():
        yield data, pieces.qsize() * CHUNK / RATE


def meter(level, gain):
    """One line that shows how loud it is, for trying the microphone."""
    db = 20 * math.log10(max(level, 1e-5))
    bar = "#" * max(0, min(30, round((db + 70) / 2)))
    print(f"\r  volume {db:4.0f} dB [{bar:<30}] made {gain:3.0f} times louder ", end="", flush=True)


def listen(mode, trying=True, projector=True):
    """Print each word heard on a line of its own. Trying: a person reads it, so show how loud it is too."""
    import numpy as np

    def words(mode):
        config = settings()
        return keywords(mode, config, projector), projector_keywords(config) if projector else None, config["seconds"], config["sensitivity"]
    config = settings()
    say("# getting ready to listen")
    hearing = Hearing(*words(mode))
    told, hint, slow, pieces, took = None, False, -10.0, 0, 0.0
    peak = 0.0
    while True:
        microphone = find_microphone() if config["microphone"] == "auto" else config["microphone"]
        state = f"# listening on {microphone}" if microphone else "# no microphone found; plug one in"
        if state != told:
            told = state
            say(state)
        if microphone:
            silent = 0                      # chunks without any sound at all: a real microphone always has some noise
            for data, behind in steadily(microphone):
                while not wanted.empty():
                    try:
                        hearing.use(*words(wanted.get()))
                    except (ValueError, KeyError) as e:
                        say(f"# still listening to the name before: {e}")
                sound = np.frombuffer(data, np.int16)
                silent = 0 if sound.any() else silent + 1
                if silent == 50 and not hint:
                    hint = True
                    say("# only silence so far: is the microphone switched off?" + ALLOW)
                sound = sound.astype(np.float32) / 32768
                began = time.perf_counter()
                heard = hearing.feed(sound, behind)
                pieces, took = pieces + 1, took + time.perf_counter() - began
                if pieces == 200 and not trying:
                    say(f"# listening takes {took / pieces * RATE / CHUNK:.0%} of the time")     # from 100% on, it can't keep up
                if behind > 3 and hearing.time > slow + 10:         # one thing at a time, and then see if that helped
                    slow = hearing.time
                    say("# this computer is busy: " + ("listening with one recognizer instead of two" if hearing.lighter() else
                                                       f"what you say is understood {behind:.0f} seconds later"))
                if trying and sys.stdout.isatty():
                    peak = max(0.8 * peak, float(np.sqrt((sound ** 2).mean())))
                    meter(peak, hearing.loudness.gain)
                    if heard:
                        print("\r" + " " * 78, end="\r")
                for word in heard:
                    say(f"{word}    (volume {20 * math.log10(max(peak, 1e-5)):.0f} dB)" if peak else word)
            told = None
            say("# the microphone stopped; trying again")
        time.sleep(3)                       # unplugged, or not there yet at power-on


wanted = queue.Queue()          # whose name and commands to listen for from now on


def follow():
    """Take orders from the program that started this one, and stop when it ends, however it ends: its side of the pipe
    closes then."""
    for line in sys.stdin:
        wanted.put(line.strip())
    os._exit(0)


class Ears:
    """The listening program, seen from cat_shelf.py."""

    def __init__(self, mode, draft=None):
        self.heard, self.lock = [], threading.Lock()
        self.silent = False                     # the microphone gives no sound at all
        self.state = "starting"                 # then "ready", or "deaf" without a microphone
        self.program = subprocess.Popen(
            [*([sys.executable, "--listen"] if PACKED else [sys.executable, "-u", str(HERE / "voice.py")]), "--mode", mode, "--follow",
             *(["--draft", str(draft)] if draft else [])],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8", errors="replace",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0)
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        for line in self.program.stdout:
            word = line.strip()
            print("Voice:", word.lstrip("# "), flush=True)
            if word.startswith(("# listening on", "# no microphone")):
                self.state = "ready" if word.startswith("# listening on") else "deaf"
            self.silent = self.silent or word.startswith("# only silence")
            if word and not word.startswith("#"):
                with self.lock:
                    self.heard.append(word)
        self.state = "deaf"
        print("Voice: listening has stopped", flush=True)

    def words(self):
        """What was heard since the last time."""
        with self.lock:
            out, self.heard = self.heard, []
        return out

    def change(self, mode):
        """Listen to somebody else from now on, without the time that starting takes."""
        try:
            self.program.stdin.write(mode + "\n")
            self.program.stdin.flush()
        except OSError:
            pass                                # it has stopped, and read() says so
        self.words()

    def close(self):
        self.program.terminate()


def missing():
    """What still has to be installed, in words, or None."""
    how = HERE / "voice_setup.sh"
    if WINDOWS:
        how = f"{Path(sys.executable).with_name('python.exe')} {HERE / 'voice.py'} --install"
    elif "CAT_SHELF_COMMAND" in os.environ:             # the Debian package
        how = os.environ["CAT_SHELF_COMMAND"] + " voice-setup"
    from importlib.util import find_spec
    from shutil import which
    needed = ["sherpa_onnx", "sentencepiece", "numpy"] + ([] if LINUX else ["sounddevice"])
    if not all(find_spec(m) for m in needed) or not all((m / "tokens.txt").exists() for m in (BY_SOUND, BY_LETTER)):
        return f"Voice control is not installed yet, or an update needs a new part. Run this once: {how}"
    if LINUX and not which("arecord"):
        return "The recording program is missing. Install it with: sudo apt install -y alsa-utils"


def install():
    """Get the packages and the models. voice_setup.sh and the desktop widget run this."""
    import hashlib
    import tarfile
    packages = ["sherpa-onnx>=1.12,<3", "sentencepiece", "numpy"] + ([] if LINUX else ["sounddevice"])
    subprocess.run([sys.executable, "-m", "pip", "install", *packages], check=True)
    MODELS.mkdir(exist_ok=True)
    for model, checksum in CHECKSUMS.items():
        if (model / "tokens.txt").exists():
            continue
        packed = MODELS / "model.tar.bz2"
        try:                                # curl comes with Macs and Windows too, and knows their certificates
            subprocess.run(["curl", "-fL", "--retry", "3", "-o", str(packed), f"{DOWNLOADS}/{model.name}.tar.bz2"], check=True)
            if hashlib.sha256(packed.read_bytes()).hexdigest() != checksum:
                raise SystemExit("The download is damaged. Please try again.")
            with tarfile.open(packed) as tar:
                tar.extractall(MODELS, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
        finally:
            packed.unlink(missing_ok=True)
    if not CONFIG.exists():
        CONFIG.write_text((HERE / "voice_example.json").read_text())


def main():
    ap = argparse.ArgumentParser(description="Try the microphone: prints the names and commands it hears.")
    modules()
    ap.add_argument("--mode", default="normal", help=f"whose name and commands to listen for: {', '.join(COMMANDS)}")
    ap.add_argument("--draft", help="folder of a new character that is still being made; see tryout.py")
    ap.add_argument("--install", action="store_true", help="download what is needed; voice_setup.sh does this for you")
    ap.add_argument("--follow", action="store_true", help=argparse.SUPPRESS)       # started by another program
    args = ap.parse_args()
    if args.draft:
        args.mode = add(args.draft)
    if args.mode not in COMMANDS:
        ap.error(f"--mode must be one of {', '.join(COMMANDS)}")
    if args.install:
        try:
            return install()
        except (OSError, subprocess.CalledProcessError) as e:
            raise SystemExit(f"That did not work: {e}")
    try:
        name = plain(settings()[args.mode])
    except ValueError as e:
        raise SystemExit(str(e))
    if problem := missing():
        raise SystemExit(problem)
    if args.follow:
        threading.Thread(target=follow, daemon=True).start()
        if not WINDOWS:
            os.nice(10)                     # the picture comes first
    else:
        print(f'Say "hey {name}", and then one of these. Ctrl+C stops.')
        for action, phrases in COMMANDS[args.mode].items():
            print(f"  {action}: {', '.join(phrases)}")
        if not args.draft:
            config = settings()
            print(f'Or say "hey {plain(config["projector"])}", and then one of these.')
            for action, phrases in PROJECTOR.items():
                print(f"  {action}: {', '.join(phrases)}")
            for action, names in switches(config).items():
                print(f"  {action}: switch to the {', '.join(names)}")
    try:
        listen(args.mode, trying=not args.follow, projector=not args.draft)
    except (KeyboardInterrupt, BrokenPipeError):
        pass


if __name__ == "__main__":
    main()
