#!/usr/bin/env python3
"""Listens for "hey cat" and a command, for cat_shelf.py --voice on.

All of it happens on this computer: no sound is saved or sent anywhere.

    ./voice_setup.sh                        once, to install the speech recognizer
    python3 voice.py --mode goblin          try the microphone without the picture: prints what it hears

cat_shelf.py runs this file as a program of its own, so that listening never slows the picture.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "voice.json"
MODEL = HERE / "voice" / "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
RATE = 16000
CHILD = 1.25                    # a child's voice is about this much higher than those the recognizer learned from
CHUNK = RATE // 10
LINUX = sys.platform.startswith("linux")       # records with arecord there, and with sounddevice on a Mac
USUAL = "the usual microphone"
DEFAULTS = {"normal": "cat", "cartoon": "cat", "goblin": "goblin",      # what each of them is called
            "sounds_like": {},              # other spellings of a name: {"ziggy": ["ziggee"]}
            "seconds": 6,                   # how long they wait for a command
            "microphone": "auto"}           # or a name, see wiki/voice-control.md

# What you can say. The key is the action: do_jump and so on in cat_shelf.py.
# Some phrases are wrong on purpose: that is how the recognizer tends to spell the right ones.
ALL = {
    "shutdown": ["shut down", "shutdown", "turn off"],
    "startup": ["start up", "startup", "start it up", "start top", "stark up", "start", "turn on"],
    "wakeup": ["wake up", "wake it up", "time to wake up"],         # from a long rest, and it brings the picture back too
}
CAT = {
    "jump": ["jump", "jump up", "jump down", "go jump"],
    "basket": ["basket", "in the basket", "into the basket", "go hide", "hide"],
    "scratch": ["scratch", "scratch the wall", "scratch it"],
    "stretch": ["stretch", "do a stretch", "big stretch"],
    "nap": ["take a nap", "nap time", "go to sleep", "go to bed", "take an app", "take a nab"],
    "lick": ["lick your paw", "lick your paws", "clean your paw", "wash your paws", "lick", "like your paw", "lick your pa"],
    "rest": ["sleep for a while", "for a while", "sleep for awhile", "sleep a while"],
    "sit": ["sit down", "sit", "stay"],
    "yarn": ["yarn", "play with the yarn", "play with the ball", "get the ball"],
}
GOBLIN = {
    "juggle": ["juggle", "juggle your knife", "jungle your knife", "throw your knife", "toss your knife",
               "sit down", "sit"],                  # that is how he juggles,
    "rest": ["chill for a while", "for a while", "chill for awhile", "chill", "chill out"],
    "wakeup": ["do something", "do some thing", "do anything", "something", "some thing", "do sum thing",
               "to something", "do some", "due something"] + ALL["wakeup"],
    "stab": ["stab", "stab the air", "stab it", "attack", "fight"],
    "flip": ["backflip", "back flip", "do a flip", "flip"],
    "wheel": ["cartwheel", "cart wheel", "do a cartwheel"],
    "portal": ["portal", "open a portal", "magic portal", "go through the portal", "teleport"],
}
COMMANDS = {"normal": {**CAT, **ALL}, "cartoon": {**CAT, **ALL}, "goblin": {**ALL, **GOBLIN}}


def settings(path=CONFIG):
    """The names and the rest from voice.json. Raises ValueError with a message for people."""
    out = dict(DEFAULTS)
    if path.exists():
        try:
            mine = json.loads(path.read_text())
        except ValueError as e:
            raise ValueError(f"{path.name} has a typing mistake: {e}")
        if not isinstance(mine, dict):
            raise ValueError(f"{path.name} must look like voice_example.json")
        unknown = sorted(set(mine) - set(DEFAULTS))
        if unknown:
            raise ValueError(f"{path.name}: I don't know {', '.join(unknown)}. Use {', '.join(DEFAULTS)}.")
        out.update(mine)
    for mode in COMMANDS:
        if not isinstance(out[mode], str) or not plain(out[mode]):
            raise ValueError(f'{path.name}: the name for "{mode}" needs letters from a to z, such as "ziggy".')
    if isinstance(out["seconds"], bool) or not isinstance(out["seconds"], (int, float)) or not 2 <= out["seconds"] <= 30:
        raise ValueError(f'{path.name}: "seconds" must be a number from 2 to 30.')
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


def spellings(name, extra=()):
    """The name as the recognizer might spell it: it knows sounds only by the way English writes them."""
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
    return list(dict.fromkeys(out[:14] + [plain(e) for e in extra if plain(e)]))


def keywords(mode, config):
    """[(phrase, action)]; the action of the name itself is "wake"."""
    name = plain(config[mode])
    like = {plain(k): v for k, v in config["sounds_like"].items()}
    out = [("hey " + s, "wake") for s in spellings(name, like.get(name, ()))]
    for action, phrases in COMMANDS[mode].items():
        out += [(p, action) for p in phrases]
    return out


def build(words):
    import sentencepiece
    import sherpa_onnx
    pieces = sentencepiece.SentencePieceProcessor(model_file=str(MODEL / "bpe.model"))
    lines, seen = [], set()
    for phrase, action in words:
        tokens = " ".join(pieces.encode(phrase.upper(), out_type=str))
        if tokens not in seen and "<unk>" not in tokens:
            seen.add(tokens)
            lines.append(f"{tokens} :2.0 #0.05 @{action}")
    part = lambda kind: str(MODEL / f"{kind}-epoch-12-avg-2-chunk-16-left-64.int8.onnx")
    listfile = MODEL.parent / f"keywords-{os.getpid()}.txt"         # the recognizer wants them in a file
    listfile.write_text("\n".join(lines) + "\n")
    try:
        return sherpa_onnx.KeywordSpotter(
            tokens=str(MODEL / "tokens.txt"), encoder=part("encoder"), decoder=part("decoder"), joiner=part("joiner"),
            keywords_file=str(listfile), num_threads=1, max_active_paths=8)
    finally:
        listfile.unlink()


class Hearing:
    """Feed it sound, get back "wake" and the names of actions.

    It listens twice: to the sound as it is, and slowed down, which turns a child's voice into a deeper one.
    """

    def __init__(self, words):
        self.spotter = build(words)
        self.clear()

    def clear(self):
        self.streams = [(self.spotter.create_stream(), rate) for rate in (RATE, round(RATE / CHILD))]
        self.time, self.last = 0.0, {}

    def feed(self, samples):
        out = []
        self.time += len(samples) / RATE
        for stream, rate in self.streams:
            stream.accept_waveform(rate, samples)       # a lower rate than the real one means: play it slower
            while self.spotter.is_ready(stream):
                self.spotter.decode_stream(stream)
                found = self.spotter.get_result(stream).strip()
                if found:
                    self.spotter.reset_stream(stream)
                    if self.time - self.last.get(found, -9) > 1.5:      # not the same word from both
                        out.append(found)
                    self.last[found] = self.time
        return out


def find_microphone():
    """The first USB microphone, or else the first of any kind. On a Mac, the one chosen in its settings."""
    if not LINUX:
        return USUAL
    listed = subprocess.run(["arecord", "-l"], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"}).stdout
    cards = re.findall(r"^card \d+: (\S+) \[(.*?)\], device (\d+): (.*)$", listed, re.M)
    if not cards:
        return None
    card = next((c for c in cards if "usb" in " ".join(c).lower()), cards[0])
    return f"plughw:CARD={card[0]},DEV={card[2]}"


def say(word):
    print(word, flush=True)


def record(microphone):
    """The sound of a microphone, a tenth of a second at a time, until it stops."""
    if LINUX:
        recorder = subprocess.Popen(["arecord", "-q", "-D", microphone, "-f", "S16_LE", "-r", str(RATE), "-c", "1",
                                     "-t", "raw"], stdout=subprocess.PIPE)
        try:
            while data := recorder.stdout.read(2 * CHUNK):
                yield data[:len(data) // 2 * 2]
        finally:
            recorder.kill()
            recorder.wait()
    else:
        import sounddevice
        try:
            with sounddevice.RawInputStream(RATE, CHUNK, None if microphone == USUAL else microphone, 1, "int16") as stream:
                while True:
                    yield bytes(stream.read(CHUNK)[0])
        except (sounddevice.PortAudioError, ValueError) as e:       # unplugged, or no such microphone
            say(f"# {e}")


def listen(mode, parent=None):
    """Print each word heard on a line of its own, for as long as the program that started this runs."""
    import numpy as np
    config = settings()
    hearing, told, hint = Hearing(keywords(mode, config)), None, False
    while True:
        microphone = find_microphone() if config["microphone"] == "auto" else config["microphone"]
        state = f"# listening on {microphone}" if microphone else "# no microphone found; plug one in"
        if state != told:
            told = state
            say(state)
        if microphone:
            silent = 0                      # chunks without any sound at all: a real microphone always has some noise
            for data in record(microphone):
                if parent and os.getppid() != parent:
                    return
                sound = np.frombuffer(data, np.int16)
                silent = 0 if sound.any() else silent + 1
                if silent == 50 and not hint:
                    hint = True
                    say("# only silence so far: is the microphone switched off?" + ("" if LINUX else
                        " On a Mac, allow it for the terminal app in System Settings > Privacy & Security > Microphone."))
                for word in hearing.feed(sound.astype(np.float32) / 32768):
                    say(word)
            told = None
            say("# the microphone stopped; trying again")
        time.sleep(3)                       # unplugged, or not there yet at power-on
        if parent and os.getppid() != parent:
            return


class Ears:
    """The listening program, seen from cat_shelf.py."""

    def __init__(self, mode):
        self.heard, self.lock = [], threading.Lock()
        self.program = subprocess.Popen(
            [sys.executable, "-u", str(HERE / "voice.py"), "--mode", mode,
             "--parent", str(os.getpid())], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        for line in self.program.stdout:
            word = line.strip()
            print("Voice:", word.lstrip("# "), flush=True)
            if word and not word.startswith("#"):
                with self.lock:
                    self.heard.append(word)
        print("Voice: listening has stopped", flush=True)

    def words(self):
        """What was heard since the last time."""
        with self.lock:
            out, self.heard = self.heard, []
        return out

    def close(self):
        self.program.terminate()


def missing():
    """What still has to be installed, in words, or None."""
    from importlib.util import find_spec
    from shutil import which
    needed = ["sherpa_onnx", "sentencepiece", "numpy"] + ([] if LINUX else ["sounddevice"])
    if not all(find_spec(m) for m in needed) or not (MODEL / "tokens.txt").exists():
        return f"Voice control is not installed yet. Run this once: {HERE / 'voice_setup.sh'}"
    if LINUX and not which("arecord"):
        return "The recording program is missing. Install it with: sudo apt install -y alsa-utils"


def main():
    ap = argparse.ArgumentParser(description="Try the microphone: prints the names and commands it hears.")
    ap.add_argument("--mode", choices=COMMANDS, default="normal", help="whose name and commands to listen for")
    ap.add_argument("--parent", type=int, help=argparse.SUPPRESS)
    args = ap.parse_args()
    try:
        name = plain(settings()[args.mode])
    except ValueError as e:
        raise SystemExit(str(e))
    if problem := missing():
        raise SystemExit(problem)
    if args.parent:
        os.nice(5)                          # the picture comes first
    else:
        print(f'Say "hey {name}", and then one of these. Ctrl+C stops.')
        for action, phrases in COMMANDS[args.mode].items():
            print(f"  {action}: {', '.join(phrases)}")
    try:
        listen(args.mode, args.parent)
    except (KeyboardInterrupt, BrokenPipeError):
        pass


if __name__ == "__main__":
    main()
