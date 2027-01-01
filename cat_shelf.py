#!/usr/bin/env python3
"""Projection-map a realistic black cat that lives on real shelves.

A projector cannot project black, so this lights the wall softly and leaves the
cat dark: the cat is where the light is not.

    python3 cat_shelf.py                          play (until you do setup, the shelves are in their default places)
    python3 cat_shelf.py --setup                  line the picture up with your shelves
    python3 cat_shelf.py --layout my_shelves.json use measured shelf sizes
    python3 cat_shelf.py --windowed               try it in a window on a laptop
    python3 cat_shelf.py --voice on               listen for "hey cat, jump into the basket" (see wiki/voice-control.md)
    python3 cat_shelf.py --layout my_shelves.json --video out.mp4 --mock-wall
                                                  save a preview (needs ffmpeg)

Cat model: "3D Black and white Cat rigged" by cherrsie, TurboSquid 2253779
(Standard License), recoloured and re-animated. The walk's timing comes from
"Rigged and animated Cat" by JonasDichelle, blendswap.com/blend/18519, CC-BY 4.0.
"""
import argparse
import gc
import json
import math
import os
import random
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pygame

import characters
import get_pictures

sys.modules.setdefault("cat_shelf", sys.modules[__name__])       # so that a module's "import cat_shelf" gets this very program
HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("CAT_SHELF_DATA") or HERE)       # your own setup; elsewhere when this is an installed package
CONFIG = DATA / "shelves.json"
PICTURES = get_pictures.PICTURES                            # not in Git: get_pictures.py downloads them
CLIPS = PICTURES / "cat_clips"
MODES = {"normal": CLIPS, "cartoon": PICTURES / "cat_clips_cartoon", "goblin": PICTURES / "goblin_clips"}      # who to show
WHITE = {"normal": PICTURES / "cat_clips_white", "cartoon": PICTURES / "cat_clips_cartoon_white"}     # --dark-mode on
SHELF = HERE / "shelf"        # pictures of the wood and the brackets, for --shelves project
LONG_SHELF = 1.6              # from this many cat lengths, a drawn shelf gets three brackets
FPS = 48                      # twice the 24 frames a second of the cat clips
PAWS = 0.52                   # room the paws need on each side, in body lengths
DEFAULTS = {
    # Positions are fractions of the projector image, 0..1, y pointing down.
    "shelves": [[[0.08, 0.84], [0.36, 0.84]],
                [[0.42, 0.62], [0.68, 0.62]],
                [[0.70, 0.40], [0.95, 0.40]]],
    "corners": [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]],
    "handles": None,          # measured layouts: where four shelf ends land
    "ball": {"pos": [0.66, 0.62], "size": 0.19},   # yarn: place, and width in cat lengths
    "cat_size": 0.17,         # nose-to-rump length, as a fraction of image width
    "shelf_thickness": 0.0,   # strip below each line that hides the cat
    "light": 1.0,             # brightness of the light on the wall
}
PERCENT = 50                  # how much of the picture --partial uses, unless --percent says otherwise


def folder_of(mode, dark):
    """Where somebody's pictures are. In dark mode only the cats look different."""
    return dark and WHITE.get(mode) or {**MODES, **characters.find()}[mode]


def part_setup(percent):
    """What setup starts from when only part of the picture is used: one shelf up to 40%, else two."""
    share = percent / 100
    if percent <= 40:
        return {"shelves": [[[0.10, 0.80], [0.90, 0.80]]],
                "ball": {"pos": [0.84, 0.80], "size": 0.19}, "cat_size": min(0.37, 0.17 / share)}
    return {"shelves": [[[0.10, 0.82], [0.50, 0.82]], [[0.50, 0.54], [0.90, 0.54]]],
            "ball": {"pos": [0.868, 0.54], "size": 0.19}, "cat_size": min(0.26, 0.17 / share)}


def part_config(side, percent):
    """Every side and percent has a setup file of its own."""
    return DATA / (f"shelves-{side}.json" if percent == PERCENT else f"shelves-{side}-{percent}.json")


LIGHT = (255, 248, 250)       # near white, so the wall keeps its own colour


# ---- small maths helpers --------------------------------------------------
def lerp(a, b, t):
    return a + (b - a) * t


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def smooth(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def mat_apply(m, x, y):
    w = m[6] * x + m[7] * y + m[8]
    if abs(w) < 1e-9:
        w = 1e-9
    return (m[0] * x + m[1] * y + m[2]) / w, (m[3] * x + m[4] * y + m[5]) / w


def mat_mul(a, b):
    return tuple(sum(a[3 * r + k] * b[3 * k + c] for k in range(3))
                 for r in range(3) for c in range(3))


def mat_inverse(m):
    a, b, c, d, e, f, g, h, i = m
    return (e * i - f * h, c * h - b * i, b * f - c * e,
            f * g - d * i, a * i - c * g, c * d - a * f,
            d * h - e * g, b * g - a * h, a * e - b * d)


def unit_to_quad(quad):
    """Homography taking the unit square onto four corner points."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = quad
    dx1, dx2, sx = x1 - x2, x3 - x2, x0 - x1 + x2 - x3
    dy1, dy2, sy = y1 - y2, y3 - y2, y0 - y1 + y2 - y3
    det = dx1 * dy2 - dx2 * dy1
    if abs(det) < 1e-9:
        return (1, 0, 0, 0, 1, 0, 0, 0, 1)
    g = (sx * dy2 - dx2 * sy) / det
    k = (dx1 * sy - sx * dy1) / det
    return (x1 - x0 + g * x1, x3 - x0 + k * x3, x0,
            y1 - y0 + g * y1, y3 - y0 + k * y3, y0, g, k, 1.0)


def quad_to_quad(src, dst):
    return mat_mul(unit_to_quad(dst), mat_inverse(unit_to_quad(src)))


def is_convex(quad):
    signs = []
    for i in range(4):
        (ax, ay), (bx, by), (cx, cy) = quad[i], quad[(i + 1) % 4], quad[(i + 2) % 4]
        signs.append((bx - ax) * (cy - by) - (by - ay) * (cx - bx))
    return min(signs) > 1e-4 or max(signs) < -1e-4


# ---- measured shelves -----------------------------------------------------
class Layout:
    """Real shelf sizes. Wall coordinates are in the file's units, y down."""

    def __init__(self, path, most=None):
        """most: use only that many shelves, from the top of the file."""
        d = json.loads(Path(path).read_text())
        self.left_out = max(0, len(d["shelves"]) - most) if most else 0
        d["shelves"] = d["shelves"][:most]
        self.units = d.get("units", "inches")
        self.cat = float(d.get("cat_length") or (46 if self.units.startswith("c") else 18))
        self.shelves, self.thick = [], []
        for i, s in enumerate(d["shelves"], 1):
            try:
                left, top, length = float(s["left"]), float(s["height"]), float(s["length"])
            except (KeyError, TypeError, ValueError):
                raise SystemExit(f"Shelf {i} needs numbers for left, height and length.")
            if length <= 0:
                raise SystemExit(f"Shelf {i} needs a length above zero.")
            self.shelves.append(((left, -top), (left + length, -top)))
            self.thick.append(float(s.get("thickness", 0)))
        self.ball = None
        if d.get("ball"):
            try:
                i = int(d["ball"]["shelf"]) - 1
                if i < 0 or i >= len(self.shelves) + self.left_out:
                    raise IndexError
                size = float(d["ball"].get("size", 0.19 * self.cat))
                along = float(d["ball"]["from_left"])
                if i < len(self.shelves):                   # else its shelf is not in use
                    (x, y), _ = self.shelves[i]
                    self.ball = (x + along, y), size
            except (KeyError, TypeError, ValueError, IndexError):
                raise SystemExit("The ball needs the number of its shelf, and from_left and size as numbers.")
        order = sorted(range(len(self.shelves)), key=lambda i: self.shelves[i][0][1])
        self.high, self.low = order[0], order[-1]
        if len(self.shelves) > 1 and self.shelves[self.high][0][1] == self.shelves[self.low][0][1]:
            raise SystemExit("Measured layouts with several shelves need two at different heights.")

    def anchors(self):
        """Four shelf ends that pin the layout to the picture, or the two ends of a single shelf."""
        if len(self.shelves) == 1:
            return list(self.shelves[0])
        (ll, lr), (hl, hr) = self.shelves[self.low], self.shelves[self.high]
        return [ll, lr, hr, hl]

    def first_guess(self, w, h):
        """Fit everything in the image, with a cat's height above the top shelf."""
        xs = [p[0] for s in self.shelves for p in s]
        ys = [p[1] for s in self.shelves for p in s]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys) - 1.1 * self.cat, max(ys) + 0.2 * self.cat
        k = min(0.92 * w / (x1 - x0), 0.96 * h / (y1 - y0))
        ox, oy = (w - k * (x0 + x1)) / 2, (h - k * (y0 + y1)) / 2
        return [[(ox + k * x) / w, (oy + k * y) / h] for x, y in self.anchors()]

    def notes(self):
        out = []
        if self.left_out:
            n = len(self.shelves)
            out.append("this part of the picture has room for " + ("one shelf: using the first one" if n == 1 else
                       "two shelves: using the first two") + f" in the file, not the other {self.left_out}.")
        for i, (a, b) in enumerate(self.shelves, 1):
            if b[0] - a[0] < 2 * PAWS * self.cat:
                out.append(f"Shelf {i} is short for a {self.cat:g} {self.units} cat: its paws will overhang.")
        return out


# ---- the cat's picture frames ----------------------------------------------
class Frames:
    def __init__(self, folder=CLIPS):
        self.meta = json.loads((folder / "clips.json").read_text())
        self.folder = folder
        self.count = {k: len(v) for k, v in self.meta["clips"].items()}
        self.raw, self.cache, self.scale = {}, {}, None

    def load(self, scale, tick=None):
        """Read all frames, shrunk to `scale`. Kept in memory for smooth play."""
        if self.scale and abs(scale / self.scale - 1) < 0.01:
            return
        self.raw, self.cache, self.scale = {}, {}, scale
        jobs = [(k, i, e) for k, v in self.meta["clips"].items() for i, e in enumerate(v)]

        def read(job):
            k, i, e = job
            img = pygame.image.load(str(self.folder / e["file"])).convert_alpha()
            size = (max(1, round(img.get_width() * scale)), max(1, round(img.get_height() * scale)))
            sx, sy = size[0] / img.get_width(), size[1] / img.get_height()
            return (k, i), (pygame.transform.smoothscale(img, size), e["x"] * sx, e["y"] * sy)
        # Several at a time, but one processor core stays free: for hearing what somebody says meanwhile, for example.
        with ThreadPoolExecutor(clamp((os.cpu_count() or 2) - 1, 1, 4)) as pool:
            for n, (key, picture) in enumerate(pool.map(read, jobs)):
                self.raw[key] = picture
                if tick and n % 10 == 0:
                    tick(n / len(jobs))

    def get(self, clip, i, flip):
        """Image plus the pixel in it that stands on the shelf."""
        key = (clip, i, flip)
        if not flip:
            return self.raw[clip, i]
        if key not in self.cache:               # quick to make, so only the latest one is kept
            self.cache.clear()
            img, ax, ay = self.raw[clip, i]
            self.cache[key] = (pygame.transform.flip(img, True, False), img.get_width() - ax, ay)
        return self.cache[key]


# ---- the cat's behaviour ----------------------------------------------------
class Called(Exception):
    """Someone said its name: drop what is left of the current action."""


class Cat:
    basket = None
    # Moves that go faster once it is called, so that nobody has to wait long.
    HURRY = {"stand", "sit", "lick", "stretch", "yarn", "lie_down", "sleep", "scratch", "climb", "spring",
             "toss", "stab", "stand_up"}
    called = listening = False      # its name was heard; it is now waiting for a command
    patience = settle = 0.0         # seconds left to say a command, and to correct one
    seconds = 6                     # how long it waits for a command
    wish = None                     # the command it will follow
    rested = False                  # had a long sleep: skip the next nap
    resting, mood = False, None     # told to rest until it is woken, and what is drawn over its head then
    # These may be the start of a longer command, such as "jump into the basket", or a short word heard by mistake.
    # A command that is not listed here, or has a higher number, takes their place.
    UNSURE = {"sit": 0, "lick": 0, "jump": 1, "juggle": 1, "nap": 2, "stretch": 2}

    def __init__(self, shelves, size, frames, on_screen=lambda x, y: True, ball=None):
        """shelves: [((x,y),(x,y)), ...] left to right in wall units; size: body length;
        ball: (place, width) of the real ball of yarn, or None."""
        self.shelves, self.size, self.frames, self.on_screen = shelves, size, frames, on_screen
        meta = frames.meta
        self.unit = size / meta["body"]                 # one model unit on the wall
        # Two ways of walking: long steps, and small ones for short shelves.
        self.gaits = []
        for clip, start, stride in (("walk", "start", "stride"), ("pace", "pace_start", "pace_stride")):
            stride, n = meta[stride] * self.unit, frames.count[clip]
            self.gaits.append((clip, start, stride, 0.5 * frames.count[start] / n * stride))
        self.place_ball(ball)
        self.place_basket()
        first = 1 if self.basket and self.basket[0] == 0 and len(shelves) > 1 else 0
        self.shelf, self.u = first, sum(self.usable(first)) / 2
        self.base = self.trip = None
        if len(shelves) == 1:                           # the spot it always walks back to
            self.base = self.u = self.basket[2] if self.basket else self.u if self.spot is None else self.spot
        self.x, self.y = self.on_shelf(first, self.u)
        self.right, self.tilt, self.frame = True, 0.0, ("sit", 0, False)
        self.sitting, self.previous, self.left = True, None, 0.0
        self.go_home = self.is_home = False
        self.life = self.live()
        next(self.life)

    # -- shelf geometry --
    def on_shelf(self, i, u):
        (ax, ay), (bx, by) = self.shelves[i]
        return lerp(ax, bx, u), lerp(ay, by, u)

    def length(self, i):
        return max(math.dist(*self.shelves[i]), 1e-6)

    def place_ball(self, ball):
        """Put the ball on its nearest shelf and work out where the cat plays with it."""
        self.ball = self.spot = None
        if not ball:
            return
        (x, y), width = ball
        found = []
        for i, ((ax, ay), (bx, by)) in enumerate(self.shelves):
            u = clamp(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / self.length(i) ** 2, 0, 1)
            found.append((math.dist((x, y), self.on_shelf(i, u)), i, u))
        _, i, u = min(found)
        half = 0.5 * width / self.length(i)
        u = clamp(u, min(half, 0.5), max(1 - half, 0.5))
        self.ball = i, u, width
        # The cat keeps to the roomier side of the ball and reaches out from there.
        self.ball_right = u >= 0.5
        reach = self.frames.meta["yarn"] * self.unit / self.length(i)
        at = u - half - reach if self.ball_right else u + half + reach
        room = 0.95 * PAWS * self.size / self.length(i)
        if (at if self.ball_right else 1 - at) >= room:
            self.spot = at

    def place_basket(self):
        """Stand a basket on a random shelf that is long enough and free of yarn. It stays there."""
        self.basket = None
        meta, many = self.frames.meta, len(self.shelves)
        need = (meta["basket_foot"] + meta["basket"]) * self.unit + 0.92 * PAWS * self.size
        free = [i for i in range(many) if self.length(i) >= need and not (self.ball and self.ball[0] == i)]
        if many == 1 and self.length(0) < need + 0.3 * self.size:       # room to walk and stretch as well
            return
        if not free:
            return
        i = random.choice(free)
        # At the end away from the other shelves, so that the cat seldom has to fly over it.
        middle = lambda k: self.on_shelf(k, 0.5)[0]
        right = random.random() < 0.5 if many == 1 else \
            middle(i) >= sum(middle(k) for k in range(many) if k != i) / (many - 1)
        self.basket_right = right
        self.basket_wide = meta["basket_wide"] * self.unit / self.length(i)
        edge, reach = (meta[k] * self.unit / self.length(i) for k in ("basket_foot", "basket"))
        # The cat leans out past the basket on its way in: stay clear of the picture's edge if the shelf is long enough.
        slack = self.length(i) - need - (0.3 * self.size if many == 1 else 0)
        for _ in range(int(slack / (0.25 * self.unit))):
            x, y = self.on_shelf(i, 1 - edge if right else edge)
            if self.on_screen(x + (5.4 if right else -5.4) * self.unit, y):
                break
            edge += 0.25 * self.unit / self.length(i)
        # The shelf, the basket's place on it, and the spot the cat climbs in from.
        self.basket = (i, 1 - edge, 1 - edge - reach) if right else (i, edge, edge + reach)

    def span(self, i):
        """The part of a shelf that is free: all of it, or up to the ball or the basket."""
        if self.basket and self.basket[0] == i:
            u, half = self.basket[1], self.basket_wide
            return (0.0, max(0.0, u - half)) if self.basket_right else (min(1.0, u + half), 1.0)
        if self.ball and self.ball[0] == i:
            _, u, width = self.ball
            half = 0.5 * width / self.length(i)
            return (0.0, max(0.0, u - half)) if self.ball_right else (min(1.0, u + half), 1.0)
        return 0.0, 1.0

    def usable(self, i):
        """Range of u that keeps all four paws on the shelf, whichever way it faces."""
        lo, hi = self.span(i)
        m = min(PAWS * self.size / self.length(i), (hi - lo) / 2)
        return lo + m, hi - m

    def reachable(self):
        """Spots the cat can walk to, as (u, (gait, strides)).

        Whole strides keep the paws from sliding. Only the last bit of a very
        short shelf is covered with a small step made up to 30% shorter.
        """
        if self.trip:                       # away from a single shelf's base: back the way it came
            return [(self.base, self.trip)]
        lo, hi = self.usable(self.shelf)
        out = []
        for sign, room in ((-1, self.u - lo), (1, hi - self.u)):
            for gait, (_, _, stride, ramp) in enumerate(self.gaits):
                full = (stride + 2 * ramp) / self.length(self.shelf)
                more = stride / self.length(self.shelf)
                if room >= full:
                    count = int((room - full) / more + 1e-6) + 1
                    out += [(self.u + sign * (full + k * more), (gait, k + 1)) for k in range(count)]
                    break
                if gait and room >= 0.7 * full:
                    out.append((self.u + sign * room, (gait, room / full)))
        return out

    # -- jump planning --
    def arc(self, p, q):
        s = self.size
        apex = min(p[1], q[1]) - 0.10 * s - 0.06 * abs(q[0] - p[0])
        g = 23.0 * s                                    # real gravity for a cat this size
        up, down = math.sqrt(2 * (p[1] - apex) / g), math.sqrt(2 * (q[1] - apex) / g)
        return apex, g, up, up + down

    def arc_point(self, p, q, arc, t):
        apex, g, up, total = arc
        return lerp(p[0], q[0], t / total), apex + 0.5 * g * (t - up) ** 2

    def plan(self, target, land=None):
        """Choose take-off and landing spots whose arc clears the shelves."""
        best = None
        if self.basket and target == self.basket[0]:
            land = self.basket[2]
        tlo, thi = self.usable(target) if land is None else (land, land)
        for u, strides in [(self.u, None)] + self.reachable():
            for j in range(7):
                v = lerp(tlo, thi, j / 6)
                p, q = self.on_shelf(self.shelf, u), self.on_shelf(target, v)
                arc = self.arc(p, q)
                dx = abs(q[0] - p[0])
                cost = dx + 0.25 * abs(u - self.u) * self.length(self.shelf)
                cost += max(0, 0.8 * self.size - dx) * 4        # no straight-up hops
                if not self.on_screen((p[0] + q[0]) / 2, arc[0] - 0.7 * self.size):
                    cost += 2 * self.size
                blocked = self.hits(p, q, arc)
                cost += blocked * 10 * self.size
                if best is None or cost < best[0]:
                    best = (cost, u, strides, v, blocked)
        return best[1:]

    def hits(self, p, q, arc):
        """How many times the paws or back would pass through a shelf."""
        count, steps = 0, 24
        for lift in (0.0, 0.5 * self.size):
            prev = None
            for k in range(1, steps):
                x, y = self.arc_point(p, q, arc, arc[3] * k / steps)
                y -= lift
                if prev:
                    for (ax, ay), (bx, by) in self.shelves:
                        pad = 0.2 * self.size
                        if ax - pad <= x <= bx + pad:
                            line = lerp(ay, by, clamp((x - ax) / max(bx - ax, 1e-6), 0, 1))
                            if (prev[1] - line) * (y - line) < 0:
                                count += 1
                prev = (x, y)
        return count

    # -- actions: generators that are sent dt each frame --
    def play(self, clip, order=None, flip=False, move=None):
        """Show a clip's frames in turn. move(i) is called once per frame."""
        order = range(self.frames.count[clip]) if order is None else order
        rate = self.frames.meta.get("rates", {}).get(clip, self.frames.meta["fps"])
        for i in order:
            self.frame = (clip, i, flip)
            if move:
                move()
            # Time left over from the last picture counts, or slow screens would slow the cat.
            self.left += 1.0 / (rate * (2 if self.called and not self.listening and clip in self.HURRY else 1))
            while self.left > 1e-6:
                self.left -= yield

    # -- voice control --
    def can(self):
        """The commands this wall has room for."""
        if self.resting:                                # nothing else gets it up
            return {"wakeup"}
        self.round(None)                                # works out where there is room to scratch
        return {"lick", "stretch", "nap", "sit", "rest"} | ({"scratch"} if self.walls else set()) | \
            ({"yarn"} if self.spot is not None else set()) | ({"basket"} if self.basket else set()) | \
            ({"jump"} if len(self.shelves) > 1 else set())

    def call(self, seconds):
        """Someone said its name."""
        self.called, self.wish, self.settle = True, None, 0.0
        self.patience = self.seconds = seconds

    def command(self, action):
        """Someone said what to do. "Jump" gives way to the rest of "jump into the basket"."""
        if self.called and action in self.can() and (self.wish is None or
                                                       self.UNSURE.get(action, 3) > self.UNSURE.get(self.wish, 3)):
            self.wish, self.settle = action, 1.3 if action in ("nap", "juggle") else 0.7

    def wake(self):
        """Get up now, without having been called."""
        if self.resting:
            self.called, self.wish, self.settle = True, "wakeup", 0.0

    def rest(self, clip, mood):
        """Do the same thing over and over until someone says to wake up."""
        self.mood = mood
        n, i, up = self.frames.count[clip], 0, False
        while not up or i:                              # ends where the clip does, or it would jolt
            yield from self.play(clip, [i])
            i = (i + 1) % n
            up = self.called and self.wish is not None and self.settle <= 0
            if self.called and self.wish is None and self.patience <= 0:
                self.called = False
            self.listening = self.called and not up     # once it knows, it hurries to the end
        self.called = self.listening = self.resting = False
        self.wish = self.mood = None

    def check(self):
        """Called between moves, where it can stop without a jolt."""
        if self.called:
            raise Called

    def attend(self):
        """Sit up and wait for a command."""
        yield from self.stand()
        yield from self.play("sit_down")
        self.sitting = True

    def idle(self, n):
        yield from self.play("sit", [n % self.frames.count["sit"]])

    def answer(self):
        """Its name was heard: listen, and do as it is told, if anything."""
        while self.called:
            try:
                if not self.sitting and self.wish is None:
                    yield from self.attend()
                self.listening, n = True, 0
                self.patience = max(self.patience, 0.7 * self.seconds)      # it may have been busy until now
                while (self.patience > 0 and self.wish is None) or self.settle > 0:
                    yield from self.idle(n)
                    n += 1
                wish = self.wish
                self.called, self.listening, self.wish = False, False, None
                if wish:
                    yield from self.do(wish)
            except Called:
                pass

    def do(self, action):
        yield from getattr(self, "do_" + action)()

    def do_rest(self):
        """Sleep for as long as it takes."""
        self.resting = True
        yield from self.stand()
        yield from self.play("lie_down")
        yield from self.rest("sleep", "zzz")
        self.rested = True
        yield from self.play("lie_down", range(self.frames.count["lie_down"] - 1, -1, -1))
        yield from self.stretch()

    def do_sit(self):
        yield from self.sit()
        yield from self.sit()

    def face(self, right):
        if right != self.right:
            yield from self.play("turn")
            self.right = right

    def nap(self):
        """Lie down, curl up, sleep a while, get up again and stretch."""
        yield from self.play("lie_down")
        for _ in range(random.choice((2, 3, 4))):
            if not self.called:
                yield from self.play("sleep")
        n = self.frames.count["lie_down"]
        yield from self.play("lie_down", range(n - 1, -1, -1))
        self.check()
        yield from self.stretch()

    def yarn(self):
        """Play with the real ball of yarn, from the one spot where the paws meet it."""
        yield from self.face(self.ball_right)
        yield from self.play("yarn")

    def stretch(self):
        """Stretch, turning round if need be, where the shelf has room for it."""
        need = 0.75 * self.size / self.length(self.shelf)
        lo, hi = self.span(self.shelf)
        ahead, behind = (hi - self.u, self.u - lo) if self.right else (self.u - lo, hi - self.u)
        if max(ahead, behind) < need:
            return
        yield from self.face(self.right if ahead >= need else not self.right)
        yield from self.play("stretch")

    def walk(self, u, strides):
        if not strides:
            return
        yield from self.face(u > self.u)
        gait, strides = strides
        clip, start, stride, _ = self.gaits[gait]
        n = self.frames.count[start]
        sign = (1 if u > self.u else -1) / self.length(self.shelf)
        step = stride / self.frames.count[clip] * min(strides, 1)

        def advance(k):
            def go():
                self.u += sign * step * k[0]
                self.x, self.y = self.on_shelf(self.shelf, self.u)
                k[0] += k[1]
            return go

        yield from self.play(start, move=advance([0.5 / n, 1.0 / n]))
        for _ in range(max(1, int(strides))):
            yield from self.play(clip, move=advance([1.0, 0.0]))
        yield from self.play(start, range(n - 1, -1, -1), move=advance([1 - 0.5 / n, -1.0 / n]))
        if self.base is not None:
            self.trip = None if self.trip else (gait, strides)
            if not self.trip:
                self.u = self.base
                self.x, self.y = self.on_shelf(self.shelf, self.u)

    def back(self):
        """With a single shelf: walk back to where the basket or the yarn is in reach."""
        if self.trip:
            yield from self.stand()
            yield from self.walk(self.base, self.trip)

    def jump(self, target, v):
        p, q = (self.x, self.y), self.on_shelf(target, v)
        yield from self.face(q[0] > p[0])
        yield from self.play("crouch")
        yield from self.play("launch")
        arc, n, t = self.arc(p, q), self.frames.count["fly"], 0.0
        while t < arc[3]:
            t = min(t + (yield), arc[3])
            self.x, self.y = self.arc_point(p, q, arc, t)
            part = t / arc[3]
            self.frame = ("fly", min(int(part * n), n - 1), False)
            climb = math.atan2(-arc[1] * (t - arc[2]), abs(q[0] - p[0]) / arc[3] + self.size)
            self.tilt = 0.55 * clamp(climb, -0.9, 0.9) * smooth(part / 0.35) * smooth((1 - part) / 0.3)
        self.shelf, self.u, self.tilt = target, v, 0.0
        yield from self.play("land")
        if self.basket and target == self.basket[0]:
            yield from self.hide()

    def hide(self):
        """Creep into the basket, stay out of sight for 2 seconds, spring out and fight thin air."""
        yield from self.face(self.basket_right)
        yield from self.play("climb")
        meta, out = self.frames.meta, 0
        for e in reversed(meta["clips"]["climb"]):              # the climb already ends out of sight
            if not e.get("empty"):
                break
            out += 1
        yield from self.play("climb", [self.frames.count["climb"] - 1] * max(0, 2 * meta["fps"] - out))
        self.right = not self.right                             # it comes out facing the other way
        yield from self.play("spring")

    def scratch(self):
        """Turn to the wall, scratch it like a scratching post, and turn on round."""
        yield from self.play("to_wall")
        yield from self.play("scratch")
        yield from self.play("from_wall")
        self.right = not self.right

    def tall(self, i, u):
        """Is there room above this spot for a cat reaching up the wall?"""
        x, y = self.on_shelf(i, u)
        top = y - 1.35 * self.size
        for (ax, ay), (bx, by) in self.shelves:
            line = lerp(ay, by, clamp((x - ax) / max(bx - ax, 1e-6), 0, 1))
            if ax - 0.25 * self.size <= x <= bx + 0.25 * self.size and top < line < y - 0.1 * self.size:
                return False
        return self.on_screen(x, top)

    def sit(self):
        if not self.sitting:
            yield from self.play("sit_down")
            self.sitting = True
        yield from self.play("sit")

    def stand(self):
        if self.sitting:
            yield from self.play("sit_down", range(self.frames.count["sit_down"] - 1, -1, -1))
            self.sitting = False

    def hop(self):
        """Jump to another shelf: rather a near one with a clear path, and not straight back."""
        self.check()
        others = [i for i in range(len(self.shelves)) if i != self.shelf]
        plans, weights = [self.plan(i) for i in others], []
        for i, (_, _, _, blocked) in zip(others, plans):
            d = math.dist((self.x, self.y), self.on_shelf(i, 0.5)) / self.size
            weight = (0.25 if i == self.previous else 1.0) / (1 + d * d)
            if self.basket and i == self.basket[0]:     # it has its own turn in every round
                weight *= 0.3
            weights.append(weight * (0.02 if blocked else 1.0))
        goal, (u, strides, v, _) = random.choices(list(zip(others, plans)), weights)[0]
        yield from self.leap(goal, u, strides, v)

    def leap(self, goal, u, strides, v):
        self.check()
        yield from self.stand()
        self.previous = self.shelf
        yield from self.walk(u, strides)
        self.check()
        if random.random() < 0.4:
            yield from self.play("stand")
        yield from self.jump(goal, v)

    def visit(self, goal, land):
        """Jump to one exact spot, by way of other shelves if that is the better route."""
        if self.base is not None:
            yield from self.stand()
            yield from self.back()
            return
        for tries in range(6):
            if self.shelf != goal:
                u, strides, v, blocked = self.plan(goal, land)
                far = math.dist((self.x, self.y), self.on_shelf(goal, v)) > 3 * self.size
                if tries >= 4 or len(self.shelves) == 2 or not (blocked or (far and tries < 2)):
                    yield from self.leap(goal, u, strides, v)
                    return
            yield from self.hop()

    # The things the cat does. Each comes up once in every round, in a new order.
    def do_lick(self):
        yield from self.sit()
        self.check()
        yield from self.play("lick")

    def do_stretch(self):
        yield from self.stand()
        need = 0.75 * self.size / self.length(self.shelf)
        lo, hi = self.span(self.shelf)
        if max(hi - self.u, self.u - lo) < need:        # no room here: go where there is
            spots = [s for s in self.reachable() if max(hi - s[0], s[0] - lo) >= need]
            if spots:
                yield from self.walk(*random.choice(spots))
            elif self.roomy():
                yield from self.visit(*random.choice(self.roomy()))
        self.check()
        yield from self.stretch()

    def roomy(self):
        """Spots to jump to that leave room for a stretch: (shelf, u)."""
        out = []
        for i in range(len(self.shelves) if self.base is None else 0):
            (lo, hi), (a, b) = self.span(i), self.usable(i)
            if not (self.basket and self.basket[0] == i):
                out += [(i, u) for u in (a, b) if max(hi - u, u - lo) >= 0.75 * self.size / self.length(i)]
        return out

    def do_scratch(self):
        yield from self.stand()
        if not self.tall(self.shelf, self.u):           # needs headroom: go where there is some
            i = random.choice([i for i in self.walls if i != self.shelf] or [self.shelf])
            if i != self.shelf:
                yield from self.visit(i, sum(self.usable(i)) / 2)
        self.check()
        if self.tall(self.shelf, self.u):
            yield from self.scratch()

    def do_basket(self):
        yield from self.visit(self.basket[0], self.basket[2])       # a jump there ends in the basket
        if self.base is not None:
            self.check()
            yield from self.hide()

    def do_jump(self):
        for _ in range(random.choice((1, 2, 2, 3))):
            yield from self.hop()

    def do_nap(self):
        yield from self.stand()
        yield from self.nap()

    def do_yarn(self):
        yield from self.visit(self.ball[0], self.spot)
        self.check()
        yield from self.yarn()

    def round(self, last):
        """All the actions this wall allows, shuffled."""
        todo = ["lick", "stretch", "nap"]
        self.walls = [i for i in range(len(self.shelves)) if self.tall(i, sum(self.usable(i)) / 2)
                      and (self.base is not None or not (self.basket and self.basket[0] == i))]
        if self.walls:
            todo += ["scratch"]
        todo += (["yarn"] if self.spot is not None else []) + (["basket"] if self.basket else [])
        if len(self.shelves) > (2 if self.basket else 1):       # with two, the basket gives jumps enough
            todo += ["jump"]
        while True:
            random.shuffle(todo)
            # No action twice in a row, and no second stretch right after a nap ends in one.
            if todo[0] != last and ("nap", "stretch") not in zip([last] + todo, todo):
                return todo

    def live(self):
        yield
        home, last = (self.shelf, self.u), None
        yield from self.sit()
        while True:
            for last in self.round(last):
                if last == "nap" and self.rested:
                    self.rested = False
                    continue
                try:
                    self.check()
                    yield from getattr(self, "do_" + last)()
                except Called:
                    pass
                yield from self.answer()
                if random.random() < 0.4:
                    yield from self.sit()
                elif not self.sitting and random.random() < 0.4 and self.reachable():
                    yield from self.walk(*random.choice(self.reachable()))
            if self.go_home:                            # a video ends as it began, so it can loop
                yield from self.visit(*home)
                yield from self.stand()
                yield from self.face(True)
                yield from self.play("sit_down")
                self.sitting = self.is_home = True
                yield from self.play("sit")

    def update(self, dt):
        self.patience -= dt
        self.settle -= dt
        self.life.send(dt)


# ---- the goblin's behaviour --------------------------------------------------
class Goblin(Cat):
    """Sits and juggles a knife, stabs the air, and leaves through a magic portal for another shelf."""
    STAY = 0.36                 # how far past a portal he stops, in his own units
    AHEAD = 0.66                # how far ahead of him he opens the next one

    def __init__(self, shelves, size, frames, on_screen=None, ball=None):
        self.shelves, self.size, self.frames = shelves, size, frames
        self.unit = size / frames.meta["body"]
        self.ball = None
        self.portals = []       # each is a dict: x, y, clip, i, time left over
        self.cut = None         # (x, side): he shows only on that side (-1 or 1) of a portal
        self.tilt, self.left, self.seen = 0.0, 0.0, True
        self.go_home = self.is_home = False
        self.tricks, self.sitting = [], True
        self.shelf, self.right = 0, True
        _, self.x, out = self.spots(0, True)
        self.ahead = out - self.x                   # where the next portal opens, seen from him
        self.y = self.height(self.x)
        self.frame = ("toss", 0, False)
        self.life = self.live()
        next(self.life)

    def height(self, x):
        (ax, ay), (bx, by) = self.shelves[self.shelf]
        return lerp(ay, by, clamp((x - ax) / max(bx - ax, 1e-6), 0, 1))

    def spots(self, shelf, right):
        """Where he arrives, sits and leaves on a shelf. Short shelves bring the three closer together."""
        (ax, _), (bx, _) = self.shelves[shelf]
        span = (self.STAY + self.AHEAD) * self.unit
        room = 0.24 * self.unit
        k = clamp((bx - ax - 2 * room) / span, 0.86, 1)
        start = (ax + bx - span * k) / 2
        if bx - ax > span + 2 * room:               # a long shelf: anywhere on it
            start = random.uniform(ax + room, bx - room - span)
        row = [start, start + self.STAY * self.unit * k, start + span * k]
        return row if right else [ax + bx - x for x in row]

    # -- portals --
    def open_portal(self, x):
        gate = {"x": x, "y": self.height(x), "clip": "portal_open", "i": 0, "left": 0.0}
        self.portals.append(gate)
        return gate

    def shut_portal(self, gate):
        gate["clip"], gate["i"] = "portal_close", 0

    def update(self, dt):
        for gate in list(self.portals):
            gate["left"] += dt * self.frames.meta["fps"]
            while gate["left"] >= 1:
                gate["left"] -= 1
                gate["i"] += 1
                if gate["i"] >= self.frames.count[gate["clip"]]:
                    if gate["clip"] == "portal_close":
                        self.portals.remove(gate)
                        break
                    gate["clip"], gate["i"] = "portal_swirl", 0
        super().update(dt)

    # -- what he does --
    def step_on(self, units):
        self.x += units * self.unit * (1 if self.right else -1)
        self.y = self.height(self.x)

    def wait(self, seconds):
        self.left += seconds
        while self.left > 1e-6:
            self.left -= yield

    def stroll(self, clip, moves):
        moves = iter(moves)
        yield from self.play(clip, move=lambda: self.step_on(next(moves)))

    def leave(self, x):
        """Open a portal ahead and walk into it."""
        gate = None
        cast = self.frames.count["cast"]
        yield from self.play("cast", range(cast - 14))
        gate = self.open_portal(x)
        yield from self.play("cast", range(cast - 14, cast))
        yield from self.play("hold", range(22))
        ahead = 1 if self.right else -1
        self.cut = x, -ahead
        yield from self.stroll("go", self.frames.meta["go"])
        pace, i = self.frames.meta["stride"] / self.frames.count["walk"], 0
        while (self.x - x) * ahead < 0.34 * self.unit:
            yield from self.play("walk", [i % self.frames.count["walk"]], move=lambda: self.step_on(pace))
            i += 1
        self.seen = False
        self.shut_portal(gate)

    def arrive(self, shelf, right, spots):
        """Walk out of a new portal and stop beside it."""
        self.shelf, self.right = shelf, right
        gate = self.open_portal(spots[0])
        yield from self.wait(1.15)
        ahead = 1 if right else -1
        self.cut = spots[0], ahead
        meta, loops = self.frames.meta, 2
        self.x = spots[1] - ahead * (loops * meta["stride"] + sum(meta["stop"])) * self.unit
        self.y = self.height(self.x)
        self.seen = True
        pace = meta["stride"] / self.frames.count["walk"]
        for _ in range(loops):
            yield from self.stroll("walk", [pace] * self.frames.count["walk"])
        yield from self.stroll("stop", meta["stop"])
        self.cut = None
        self.shut_portal(gate)

    def path(self, steps, back=False, scale=1.0):
        """Play (clip, picture, how far it moves him) steps, or play them backwards."""
        for clip, i, far in reversed(steps) if back else steps:
            if not back:
                self.step_on(far * scale)
            yield from self.play(clip, [i])
            if back:
                self.step_on(-far * scale)

    def cartwheels(self):
        """Cartwheel across the shelf and back again. Returns False if the shelf is too short."""
        meta = self.frames.meta
        (ax, _), (bx, _) = self.shelves[self.shelf]
        begin, edge = self.x, 0.20 * self.unit
        behind = ((self.x - ax if self.right else bx - self.x) - edge) / self.unit
        ahead = ((bx - self.x if self.right else self.x - ax) - edge) / self.unit
        far, count = sum(meta["wheel"]), self.frames.count["walk"]
        steps = []                                  # to make room he first creeps backwards
        if ahead < far:
            steps = [("off", i, m) for i, m in enumerate(meta["off"])] + [("stop", i, m) for i, m in enumerate(meta["stop"])]
            loop, n = [("walk", i, meta["stride"] / count) for i in range(count)], len(meta["off"])
            room = sum(m for _, _, m in steps)
            if room > behind + 0.05:
                return False
            while ahead + room < far and room + meta["stride"] <= behind:
                steps[n:n] = loop
                room += meta["stride"]
            ahead += room
        scale = min(1, ahead / far)
        if scale < 0.8:
            return False
        wheel = [("wheel", i, m) for i, m in enumerate(meta["wheel"])]
        yield from self.path(steps, back=True)
        yield from self.path(wheel, scale=scale)
        yield from self.wait(0.25)
        yield from self.path(wheel, back=True, scale=scale)
        yield from self.path(steps)
        self.x, self.y = begin, self.height(begin)
        return True

    def trick(self):
        """The backflip and the cartwheels take turns, in random order."""
        if not self.tricks:
            self.tricks = random.sample(["flip", "wheel"], 2)
        if self.tricks.pop() == "flip" or not (yield from self.cartwheels()):
            yield from self.play("flip")

    def sit(self):
        if not self.sitting:
            yield from self.play("stand_up", range(self.frames.count["stand_up"])[::-1])
            self.sitting = True

    def stand(self):
        if self.sitting:
            yield from self.play("stand_up")
            self.sitting = False

    def travel(self, shelf, right, spots):
        yield from self.stand()
        yield from self.leave(self.x + self.ahead)
        self.ahead = spots[2] - spots[1]
        yield from self.wait(0.5)
        yield from self.arrive(shelf, right, spots)

    def somewhere(self):
        """Another shelf, and which way he will face there."""
        others = [i for i in range(len(self.shelves)) if i != self.shelf] or [self.shelf]
        return random.choice(others), random.random() < 0.5

    # -- voice control --
    def can(self):
        return {"wakeup"} if self.resting else {"juggle", "stab", "flip", "wheel", "portal", "rest"}

    def attend(self):
        """He listens as he is, sitting or standing."""
        yield from ()

    def idle(self, n):
        n = abs((n // 3 + 5) % 10 - 5)                  # a slow sway
        yield from self.play("toss" if self.sitting else "stab", [n])

    def do_juggle(self):
        yield from self.sit()
        yield from self.play("toss")

    def do_rest(self):
        """Sit there tossing the knife, in a bad mood, for as long as it takes."""
        self.resting = True
        yield from self.sit()
        yield from self.rest("toss", "angry")
        yield from self.stand()                         # something else at once, or nobody sees that he heard it
        yield from self.trick()

    def do_stab(self):
        yield from self.stand()
        yield from self.play("stab")

    def do_flip(self):
        yield from self.stand()
        yield from self.play("flip")

    def do_wheel(self):
        yield from self.stand()
        if not (yield from self.cartwheels()):
            yield from self.play("flip")

    def do_portal(self):
        where = self.somewhere()
        yield from self.travel(*where, self.spots(*where))

    def live(self):
        yield
        home = (0, True, None, self.x)
        while True:
            try:
                yield from self.show(home)
            except Called:
                yield from self.answer()

    def show(self, home):
        """One round of everything he does by himself."""
        yield from self.sit()
        for _ in range(random.randint(1, 2)):
            self.check()
            yield from self.play("toss")
        self.check()
        yield from self.stand()
        for act in random.sample([lambda: self.play("stab"), self.trick], 2):
            self.check()
            yield from act()
        self.check()
        going = self.go_home and not self.tricks        # a video shows both tricks
        shelf, right = (0, True) if going else self.somewhere()
        spots = self.spots(shelf, right)
        if going:                                       # a video ends as it began, so it can loop
            shift = home[3] - spots[1]
            spots = [x + shift for x in spots]
        yield from self.travel(shelf, right, spots)
        self.check()
        yield from self.sit()
        if going:
            self.is_home = True
            yield from self.play("toss", [0])


# ---- a new character ---------------------------------------------------------
class Newcomer(Cat):
    """Where a new character starts: it stands on a shelf, and each command plays the clip of the same name.

    So a move can be tried as soon as it is drawn. A move that needs more than its pictures, such as going to another
    shelf, gets a method do_NAME in a class of its own. See wiki/new-character.md.
    """
    HURRY = {"idle"}
    UNSURE = {}
    actions = ()                                        # what it can be told to do

    def __init__(self, shelves, size, frames, on_screen=lambda x, y: True, ball=None):
        self.shelves, self.size, self.frames, self.on_screen = shelves, size, frames, on_screen
        self.unit = size / frames.meta["body"]
        self.ball = None
        self.shelf, self.u, self.right, self.tilt = 0, 0.5, True, 0.0
        self.x, self.y = self.on_shelf(0, 0.5)
        self.still = "idle" if "idle" in frames.count else next(iter(frames.count))
        self.frame, self.left = (self.still, 0, False), 0.0
        self.sitting, self.go_home, self.is_home = False, False, False
        self.life = self.live()
        next(self.life)

    def own(self, action):
        """The method for this action, unless it is one of the cat's."""
        return next((getattr(self, "do_" + action) for c in type(self).__mro__[:type(self).__mro__.index(Newcomer) + 1]
                     if "do_" + action in vars(c)), None)

    def can(self):
        return {a for a in self.actions if a in self.frames.count or self.own(a)}

    def do(self, action):
        yield from (self.own(action) or (lambda: self.play(action)))()

    def attend(self):
        yield from ()

    def idle(self, n):
        """Stand there: one picture for each n. Without an idle clip it holds the first picture it has."""
        yield from self.play(self.still, [n % self.frames.count[self.still] if self.still == "idle" else 0])

    def live(self):
        yield
        while True:
            try:
                for n in range(self.frames.count[self.still]):
                    if self.still != "idle":
                        self.check()
                    yield from self.idle(n)
                self.check()
            except Called:
                yield from self.answer()


# ---- app ------------------------------------------------------------------
class App:
    HELP = {
        "shelves": ["SETUP: drag each line onto the top edge of a real shelf",
                    "Square: moves the whole shelf    Circles: change its length    F: make it level",
                    "Hold Alt (Option on a Mac) and drag a circle to tilt a shelf",
                    "Tab: next point    Arrows: nudge (Shift = faster)    A: add shelf    Delete: remove shelf",
                    "+ / -: cat size    [ / ]: shelf thickness    L: light level    K: straighten the picture",
                    "Yarn: drag its dot along a shelf    , / .: ball size    B: no yarn / yarn",
                    "Space: save and play    Esc: save and quit    H: hide this text"],
        "measured": ["SETUP: drag the four circles onto the ends of your lowest and highest shelves",
                     "The other shelves follow from your measurements, and so does the cat's size.",
                     "The pink ring shows where to put the ball of yarn.",
                     "Tab: next point    Arrows: nudge (Shift = faster)    R: start over    L: light level",
                     "Space: save and play    Esc: save and quit    H: hide this text"],
        "corners": ["STRAIGHTEN: drag the four corners until the grid looks square on the wall",
                    "and the circle looks round. Skip this if they already do.",
                    "Tab: next corner    Arrows: nudge (Shift = faster)    R: reset corners",
                    "K: back to shelves    Space: save and play    Esc: save and quit"],
    }
    INK, HOT = (0, 70, 170), (220, 0, 90)

    def __init__(self, screen, setup=False, config=CONFIG, layout=None, frames=None, project=False,
                 inverted=False, yarn=False, side=None, percent=PERCENT, ears=None, seconds=6):
        self.ears, self.seconds = ears, seconds     # voice control, and how long it waits for a command
        self.asleep, self.open, self.fade, self.sign = False, 0.0, None, None
        self.switch = None                          # called with (mode, dark), one of them None, for "hey projector"
        self.ready = None                           # seconds left to show that it can hear you now; None until then
        self.order, self.heeding, self.settle = None, 0.0, 0.0      # what the projector was told, and seconds left to say and correct it
        self.clock, self.comics = 0.0, {}           # for what is drawn over a resting character's head
        self.project = project              # draw the shelves too, for a wall without any
        self.inverted = inverted            # a black wall and a white cat, for a dark room
        self.yarn, self.most = yarn, None
        self.whole, self.left, normal = screen, 0, DEFAULTS
        if side:                            # all below happens in one part; the rest stays black
            w, h = screen.get_size()
            wide = round(w * percent / 100)
            self.left, self.most = w - wide if side == "right" else 0, 1 if percent <= 40 else 2
            normal = {**DEFAULTS, **part_setup(percent)}
            screen.fill((0, 0, 0))
            screen = screen.subsurface((self.left, 0, wide, h))
        self.normal = json.dumps(normal)
        self.screen, self.config, self.layout = screen, config, layout
        self.w, self.h = screen.get_size()
        self.data = json.loads(self.normal)
        if config.exists():
            self.data.update(json.loads(config.read_text()))
        if self.most:
            del self.data["shelves"][self.most:]
        if layout and len(self.data["handles"] or []) != len(layout.anchors()):
            self.data["handles"] = layout.first_guess(self.w, self.h)
        self.edit = "measured" if layout else "shelves"
        room = min(1, self.w / (0.45 * self.whole.get_width()))         # a narrow part gets smaller letters
        self.font = pygame.font.Font(None, max(18, int(self.h / 28 * room)))
        self.frames = frames or Frames()
        self.show_help = True
        self.selected, self.dragging, self.grab = 0, False, (0, 0)
        self.dirty = []
        self.make_light()
        self.set_mode(self.edit if setup else "play")

    def save(self):
        self.config.write_text(json.dumps(self.data, indent=2))

    def quit(self):
        if self.mode != "play":             # playing changes nothing, and must not store the defaults as a setup
            self.save()

    def make_light(self):
        """The lit wall: even light that fades out before the picture's edge."""
        sw, sh = 160, 90
        small = pygame.Surface((sw, sh))
        level = self.data["light"]
        for y in range(sh):
            fy = smooth(min(y + 0.5, sh - y - 0.5) / (0.10 * sh))
            for x in range(sw):
                k = level * fy * smooth(min(x + 0.5, sw - x - 0.5) / (0.07 * sw))
                small.set_at((x, y), tuple(int(c * k) for c in LIGHT))
        self.light = pygame.transform.smoothscale(small, (self.w, self.h)).convert()

    def shelf_parts(self):
        """The pictures that make up the wooden shelves: (picture, shadow, scale, lean, middle x and y, board thickness)."""
        c = self.cat
        wood, iron = (pygame.image.load(str(SHELF / f)) for f in
                      ("board.png", "bracket_light.png" if self.inverted else "bracket.png"))
        shade = iron.copy()                                 # the bracket's outline, in the colour of a soft shadow
        shade.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
        shade.fill((150, 143, 156, 0), special_flags=pygame.BLEND_RGBA_ADD)
        px = wood.get_height()                              # both pictures are measured in board thicknesses
        boards = []
        for i, (a, b) in enumerate(c.shelves):
            t = self.layout.thick[i] if self.layout else 0
            usual = 0.06 * c.size
            (ax, ay), (bx, by), (_, cy), (_, dy) = (mat_apply(self.to_screen, x, y) for x, y in
                                                    (a, b, (b[0], b[1] + (t or usual)), (a[0], a[1] + (t or usual))))
            deep = (cy - by + dy - ay) / 2
            unit = deep * usual / (t or usual)              # brackets go with the cat, however thick the board is
            if not self.layout and self.data["shelf_thickness"] > 0:        # set on the screen, not on the wall
                deep = self.data["shelf_thickness"] * self.h
            boards.append((ax, ay, bx, by, deep, unit, math.dist(a, b) / c.size))
        parts = []
        for i, (ax, ay, bx, by, deep, unit, long) in enumerate(boards):
            length, lean = math.dist((ax, ay), (bx, by)), math.atan2(by - ay, bx - ax)
            below = [min(q[1], q[3]) - max(ay, by) - deep for q in boards if q[0] < bx and q[2] > ax and q[1] > ay + 2 * deep]
            unit = min([unit] + [gap / 9 for gap in below if gap > 0])      # leave the shelf underneath some room
            down = (-math.sin(lean), math.cos(lean))
            count = 3 if long >= LONG_SHELF else 2
            first = min(max(0.14 * length, 2.6 * unit), length / 3)
            for n in range(count):
                along = lerp(first, length - first, n / (count - 1))
                # The bracket's picture is 4.4 by 5.4 units; its middle belongs under this spot of the board.
                x = ax + along * math.cos(lean) + down[0] * (deep + 2.6 * unit)
                y = ay + along * math.sin(lean) + down[1] * (deep + 2.6 * unit)
                parts.append((iron, shade, unit / px, lean, x, y, deep))
            strip = min(wood.get_width(), max(px, round(length / deep * px)))
            start = random.Random(i).randrange(wood.get_width() - strip + 1)    # no two boards alike
            plank = pygame.Surface((max(1, round(length)) + 2, max(1, round(deep)) + 2), pygame.SRCALPHA)
            plank.fill((110, 70, 48, 0))                    # a clear rim keeps the edges smooth when it is turned
            plank.blit(pygame.transform.smoothscale(wood.subsurface((start, 0, strip, px)).convert_alpha(),
                                                    (plank.get_width() - 2, plank.get_height() - 2)), (1, 1))
            parts.append((plank, None, 1, lean, (ax + bx) / 2 + down[0] * deep / 2, (ay + by) / 2 + down[1] * deep / 2, deep))
        return parts

    def paint_shelves(self):
        """The lit wall with wooden shelves on it, and the yarn: --shelves project."""
        c = self.cat
        near = pygame.Surface((self.w, self.h))             # all is drawn on white, then the light colours it
        near.fill((0, 0, 0) if self.inverted else (255, 255, 255))
        parts = self.shelf_parts()
        dim = pygame.Surface((self.w // 2, self.h // 2))
        dim.fill((255, 255, 255))
        for img, shadow, k, lean, x, y, deep in parts:      # a soft shadow on the wall
            if shadow:
                put(dim, shadow, k / 2, lean, x / 2 + 0.2 * deep, y / 2 + 0.3 * deep)
            else:
                grey = pygame.Surface(img.get_size(), pygame.SRCALPHA)
                grey.fill((150, 143, 156))
                put(dim, grey, 0.5, lean, x / 2 + 0.1 * deep, y / 2 + 0.45 * deep)
        if not self.inverted:
            for part in (4, 8, 12, 8, 5, 3, 2, 1):                # blurred by shrinking and growing in small steps
                dim = pygame.transform.smoothscale(dim, (max(1, self.w // part), max(1, self.h // part)))
            dim.fill((6, 6, 6), special_flags=pygame.BLEND_RGB_ADD)     # plain white again where there is no shadow
            near.blit(dim, (0, 0))
        for img, _, k, lean, x, y, _ in parts:
            put(near, img, k, lean, x, y)
        if c.ball:
            ring = self.ball_ring()
            near.blit(*yarn_picture(ring))
        if self.inverted:                                   # no light on the wall: things keep their full colours
            return near.convert()
        back = self.light.copy()
        back.blit(near, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        return back

    def loading(self, part):
        bar = pygame.Rect(self.w // 4, self.h // 2, int(self.w / 2 * part), 6)
        pygame.draw.rect(self.screen, (200, 200, 200), bar)
        pygame.display.update(bar.move(self.left, 0))
        pygame.event.pump()

    def set_mode(self, mode):
        self.mode, self.selected, self.dragging = mode, 0, False
        self.asleep, self.fade, self.sign = False, None, None
        self.order, self.heeding = None, 0.0
        pygame.mouse.set_visible(mode != "play")
        self.build()
        self.paint()

    def paint(self):
        """Make the background, and read the pictures of who is in front of it."""
        self.back = self.light
        if self.mode == "play" and self.inverted:           # setup keeps its light, to see the lines by
            self.back = pygame.Surface((self.w, self.h)).convert()
        if self.mode == "play" and self.cat:
            self.screen.fill((0, 0, 0))
            pygame.display.flip()
            gc.collect()                                    # whoever was here before holds many pictures
            self.frames.load(max(self.local(*c.on_shelf(i, 0.5))[0]
                                 for c in [self.cat] for i in range(len(c.shelves))), self.loading)
            if self.project:
                self.back = self.paint_shelves()
        self.screen.blit(self.back, (0, 0))
        pygame.display.flip()
        self.dirty = []

    def show(self, folder, dark):
        """Somebody else, or the same one in dark mode or out of it, while the program runs."""
        same = self.frames.folder == folder
        self.asleep, self.fade, self.sign, self.inverted = False, None, None, dark
        if not same:
            old, self.frames = self.frames.meta, Frames(folder)
            same = {**old, "clips": 0} == {**self.frames.meta, "clips": 0} and \
                {k: len(v) for k, v in old["clips"].items()} == self.frames.count
        if same and self.mode == "play" and self.cat:       # only its colour changes, so it stays where it is, asleep or not
            self.cat.frames = self.frames
            self.paint()
        else:
            self.set_mode(self.mode)

    def build(self):
        """Recompute the wall mapping and restart the cat from the settings."""
        px = lambda p: (p[0] * self.w, p[1] * self.h)
        if self.layout:
            wall, seen = self.layout.anchors(), [px(c) for c in self.data["handles"]]
            if len(wall) == 2:                              # one shelf: the picture is as straight as the shelf is
                for ends in (wall, seen):
                    (ax, ay), (bx, by) = ends
                    ends += [(bx + by - ay, by - bx + ax), (ax + by - ay, ay - bx + ax)]
            self.to_screen = quad_to_quad(wall, seen)
            shelves, size, ball = self.layout.shelves, self.layout.cat, self.layout.ball if self.yarn else None
        else:
            full = [(0, 0), (self.w, 0), (self.w, self.h), (0, self.h)]
            self.to_screen = quad_to_quad(full, [px(c) for c in self.data["corners"]])
            back = mat_inverse(self.to_screen)
            shelves = [tuple(sorted((mat_apply(back, *px(a)), mat_apply(back, *px(b)))))
                       for a, b in self.data["shelves"]]
            size, ball = self.data["cat_size"] * self.w, None
            if self.ball():
                ball = mat_apply(back, *px(self.data["ball"]["pos"])), self.data["ball"]["size"] * size
        def seen(x, y):
            x, y = mat_apply(self.to_screen, x, y)
            return y > 0 and 0 < x < self.w

        if self.frames.meta.get("kind") == "goblin":
            ball = None                                     # he brings a knife, not a ball of yarn
        self.cat = self.character(shelves, size, seen, ball) if shelves else None
        if ball and not self.layout and self.cat:           # the handle sticks to its shelf
            x, y = mat_apply(self.to_screen, *self.cat.on_shelf(*self.cat.ball[:2]))
            self.data["ball"]["pos"][:] = x / self.w, y / self.h

    def character(self, shelves, size, seen, ball):
        """Who lives on these shelves."""
        if (self.frames.folder / "character.json").exists():
            return characters.behaviour(self.frames.folder)(shelves, size, self.frames, seen)
        if self.frames.meta.get("kind") == "goblin":
            return Goblin(shelves, size, self.frames)
        return Cat(shelves, size, self.frames, seen, ball)

    def local(self, x, y):
        """Picture scale and lean of the wall around one spot."""
        e = self.cat.size * 0.25
        ax, ay = mat_apply(self.to_screen, x - e, y)
        bx, by = mat_apply(self.to_screen, x + e, y)
        cx, cy = mat_apply(self.to_screen, x, y)
        tx, ty = mat_apply(self.to_screen, x, y - 2 * e)
        per = self.cat.unit * self.frames.meta["units_per_px"]
        return (math.hypot(bx - ax, by - ay) / (2 * e) * per,
                math.hypot(tx - cx, ty - cy) / (2 * e) * per, math.atan2(by - ay, bx - ax))

    def ball(self):
        """The settings of the yarn, if it takes part."""
        return self.data["ball"] if self.yarn else None

    def ball_ring(self):
        """Outline of the ball of yarn on the screen."""
        i, u, width = self.cat.ball
        x, y = self.cat.on_shelf(i, u)
        return [mat_apply(self.to_screen, x + width / 2 * math.sin(a * math.pi / 20),
                          y - width / 2 * (1 + math.cos(a * math.pi / 20))) for a in range(40)]

    # -- drawing --
    def draw_portal(self, gate):
        """One still thing in its place: a portal, or the basket."""
        scale, _, _ = self.local(gate["x"], gate["y"])
        img, ax, ay = self.frames.get(gate["clip"], gate["i"], False)
        k = scale / self.frames.scale
        if abs(k - 1) > 0.015:
            img = pygame.transform.smoothscale(img, (max(1, round(img.get_width() * k)), max(1, round(img.get_height() * k))))
            ax, ay = ax * k, ay * k
        px, py = mat_apply(self.to_screen, gate["x"], gate["y"])
        box = pygame.Rect(round(px - ax), round(py - ay), *img.get_size())
        self.screen.blit(img, box, special_flags=pygame.BLEND_PREMULTIPLIED)
        return box.clip(self.screen.get_rect())

    def draw_goblin(self):
        """The portals, and as much of the goblin as is on this side of one."""
        c = self.cat
        boxes = [self.draw_portal(gate) for gate in c.portals]
        if c.seen:
            if c.cut:
                x = round(mat_apply(self.to_screen, c.cut[0], c.y)[0])
                self.screen.set_clip((0, 0, x, self.h) if c.cut[1] < 0 else (x, 0, self.w - x, self.h))
            boxes.append(self.draw_cat())
            self.screen.set_clip(None)
        return boxes

    def draw_cat(self):
        c = self.cat
        clip, i, flip = c.frame
        img, ax, ay = self.frames.get(clip, i, flip != (not c.right))
        sx, sy, lean = self.local(c.x, c.y)
        kx, ky = sx / self.frames.scale, sy / self.frames.scale
        if abs(kx - 1) > 0.015 or abs(ky - 1) > 0.015:
            size = (max(1, round(img.get_width() * kx)), max(1, round(img.get_height() * ky)))
            img, ax, ay = pygame.transform.smoothscale(img, size), ax * kx, ay * ky
        px, py = mat_apply(self.to_screen, c.x, c.y)
        turn = math.degrees(c.tilt if c.right else -c.tilt)
        if not c.tilt:
            (x0, y0), (x1, y1) = c.shelves[c.shelf]
            turn -= math.degrees(math.atan2(y1 - y0, x1 - x0))
        turn -= math.degrees(lean)
        if abs(turn) > 0.6:
            # Spin around the middle of the body in the air, or the paws on a shelf.
            up = 0.42 * c.size * sy / (c.unit * self.frames.meta["units_per_px"]) if c.tilt else 0
            hx, hy = img.get_width() / 2 - ax, img.get_height() / 2 - (ay - up)
            a = math.radians(turn)
            ox, oy = hx * math.cos(a) + hy * math.sin(a), -hx * math.sin(a) + hy * math.cos(a)
            img = pygame.transform.rotozoom(img, turn, 1.0)
            spot = (px + ox - img.get_width() / 2, py - up + oy - img.get_height() / 2)
        else:
            spot = (px - ax, py - ay)
        box = pygame.Rect(round(spot[0]), round(spot[1]), *img.get_size())
        self.screen.blit(img, box, special_flags=pygame.BLEND_PREMULTIPLIED)
        return box.clip(self.screen.get_rect())

    def fronts(self):
        """Screen outline of each shelf front, where the cat must not show."""
        out = []
        if self.layout:
            for (a, b), t in zip(self.layout.shelves, self.layout.thick):
                if t > 0:
                    pts = [a, b, (b[0], b[1] + t), (a[0], a[1] + t)]
                    out.append([mat_apply(self.to_screen, *p) for p in pts])
        elif self.data["shelf_thickness"] > 0:
            t = self.data["shelf_thickness"] * self.h
            for a, b in self.data["shelves"]:
                ax, ay, bx, by = a[0] * self.w, a[1] * self.h, b[0] * self.w, b[1] * self.h
                out.append([(ax, ay), (bx, by), (bx, by + t), (ax, ay + t)])
        return out

    def cover_fronts(self, box):
        """Put the shelf fronts back as they were, so the cat passes behind them."""
        for pts in self.fronts():
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            top = max(pts[0][1], pts[1][1])
            r = pygame.Rect(min(xs), top + 1, max(xs) - min(xs), max(ys) - top).clip(box)
            if r.w > 0 and r.h > 0:
                self.screen.blit(self.back, r, r)

    def draw_play(self):
        for r in self.dirty:
            self.screen.blit(self.back, r, r)
        new = []
        if self.cat:
            if isinstance(self.cat, Goblin):
                new = self.draw_goblin()
            else:
                if self.cat.basket:
                    x, y = self.cat.on_shelf(*self.cat.basket[:2])
                    new.append(self.draw_portal({"x": x, "y": y, "clip": "basket", "i": 0}))
                new.append(self.draw_cat())
            for box in new:
                self.cover_fronts(box)
            if self.cat.called and getattr(self.cat, "seen", True):
                new.append(self.draw_sign(new[-1]))
            else:
                self.sign = None
                if self.cat.mood:
                    new.append(self.draw_mood())
        if gear := self.gear():
            new.append(self.draw_bubble(self.w / 2, 0.09 * self.h, max(32, round(0.08 * self.h)), gear, gear=True))
        pygame.display.update([r.move(self.left, 0) for r in self.dirty + new])
        self.dirty = new

    def cat_pixels(self):
        """The cat's length on the screen, where it is now."""
        a, b = (mat_apply(self.to_screen, self.cat.x + k * self.cat.size, self.cat.y) for k in (0, 1))
        return math.dist(a, b)

    def draw_mood(self):
        """Comic signs over a character that rests: Zs for a sleeping cat, a cross scribble for the goblin."""
        c, size, screen = self.cat, self.cat_pixels(), self.screen.get_rect()
        px, py = mat_apply(self.to_screen, c.x, c.y)
        ahead = 1 if c.right else -1
        if c.mood == "angry":
            wide = round(0.88 * size)
            side = 1 if px + 1.12 * size < self.w else -1           # beside the hood, clear of the flying knife
            pictures = self.comics.get(("angry", wide, side))
            if not pictures:
                pictures = self.comics["angry", wide, side] = [angry_bubble(wide, i, side < 0) for i in range(4)]
            img = pictures[int(self.clock * 7) % 4]
            shake = 0.012 * size * math.sin(self.clock * 23) * (self.clock % 2.4 < 0.7)     # a fit of temper now and then
            at = img.get_rect(center=(round(px + side * 0.68 * size + shake), round(py - 1.06 * size))).clamp(screen)
            self.stamp(img, at)
            return at
        x, y = px + ahead * 0.22 * size, py - 0.42 * size           # just above the sleeping head
        rise = min(0.85 * size, max(0.3 * size, y - 0.15 * size))
        lean = ahead if screen.left < x + ahead * 0.6 * size < screen.right else -ahead
        box = None
        for i in range(3):
            t = (self.clock / 3.6 + i / 3) % 1
            tall = max(8, 2 * round((0.13 + 0.17 * t) * size / 2))
            img = self.comics.get(("z", tall)) or self.comics.setdefault(("z", tall), comic_z(tall))
            img.set_alpha(round(255 * min(1, 6 * t, 5 * (1 - t))))
            at = img.get_rect(center=(round(x + lean * (0.42 * t + 0.05 * math.sin(7 * t)) * size), round(y - rise * t)))
            self.stamp(img, at)
            box = at.union(box) if box else at
        return box.clip(screen)

    def draw_sign(self, box):
        """A small bubble over its head: "?" while it listens, "!" once it knows what to do."""
        size = max(24, round(0.3 * self.cat_pixels()))
        x, y = box.centerx + (0.45 if self.cat.right else -0.45) * box.w, box.top - 0.35 * size
        if self.sign:                                   # glides along, so that it does not shake with every picture
            x, y = lerp(self.sign[0], x, 0.12), lerp(self.sign[1], y, 0.12)
        self.sign = x, y
        return self.draw_bubble(x, y, size, "!" if self.cat.wish else "?")

    def gear(self):
        """What the gear at the top says: "..." while voice control starts, a check mark when it can hear you, and "?"
        or "!" after "hey projector". Most of the time there is none."""
        if self.heeding > 0:
            return "!" if self.order else "?"
        if self.ears and self.ears.state == "starting":
            return "..."
        return "ok" if self.ready and self.ready > 0 else None

    def draw_bubble(self, x, y, size, text, gear=False):
        """A sign in a circle, or in a gear when it is about the projector."""
        img = self.comics.get((text, size, gear))               # drawing it takes a slow board too long to do each time
        if not img:
            img = self.comics[text, size, gear] = self.make_bubble(size, text, gear)
        at = img.get_rect(center=(round(x), round(y))).clamp(self.screen.get_rect())
        self.stamp(img, at)
        return at

    @staticmethod
    def make_bubble(size, text, gear):
        img = pygame.Surface((size * 4, size * 4), pygame.SRCALPHA)
        rim, r = (70, 60, 80), 1.55 if gear else 2.0
        if gear:
            for i in range(8):
                out, side = pygame.Vector2(1, 0).rotate(45 * i), pygame.Vector2(0, 1).rotate(45 * i)
                corners = [(1.3, -0.42), (2.0, -0.3), (2.0, 0.3), (1.3, 0.42)]
                pygame.draw.polygon(img, rim, [(out * a + side * b + (2, 2)) * size for a, b in corners])
        for k, colour in ((r, rim), (r - 0.16, (255, 255, 255))):
            pygame.draw.circle(img, colour, (size * 2, size * 2), k * size)
        if text == "...":
            for i in (-1, 0, 1):
                pygame.draw.circle(img, rim, ((2 + 0.62 * i) * size, 2 * size), 0.2 * size)
        elif text == "ok":
            thick_line(img, (30, 140, 70), [(a * size, b * size) for a, b in ((1.35, 2.05), (1.82, 2.5), (2.65, 1.5))], round(0.17 * size))
        else:
            letter = pygame.font.Font(None, round(size * (3.1 if gear else 4))).render(text, True, rim)
            img.blit(letter, letter.get_rect(center=(size * 2, size * 2.1)))
        return pygame.transform.smoothscale(img, (size, size))

    def stamp(self, img, at):
        """Put a sign or a comic picture on the screen."""
        self.screen.blit(img, at)

    # -- voice control --
    def hear(self, word):
        """A name or a command. Commands count only for a few seconds after the name."""
        if self.mode != "play" or not self.cat:
            return
        if word == "projector":
            if self.switch:
                self.heeding, self.order = self.seconds, None
        elif word.startswith(("show-", "dark", "picture-")):
            self.take_order(word)
        elif word == "wake":
            self.open = self.seconds
            if not self.asleep:
                self.cat.call(self.seconds)
        elif self.asleep:
            if word in ("startup", "wakeup") and self.open > 0:
                self.picture_on()
                if word == "wakeup":
                    self.cat.wake()
        elif word == "shutdown":
            if self.cat.called:
                self.picture_off()
        else:
            self.cat.command(word)

    def take_order(self, word):
        """Something for the projector. A moment later it is done, unless more of the sentence follows."""
        def rank(w):                        # "cat" is the end of "cartoon cat", and "dark mode" the start of "dark mode off"
            return {None: -1, "show-normal": 0, "dark": 0, "dark-on": 1}.get(w, 2)
        if self.heeding > 0 and rank(word) >= rank(self.order):
            self.order, self.settle = word, 0.9

    def obey(self):
        """Do what the projector was told."""
        what, self.order, self.heeding = self.order, None, 0.0
        if what == "picture-on":
            self.picture_on()
        elif what == "picture-off":
            self.picture_off()
        elif what.startswith("show-"):
            self.switch(what[5:], None)
        else:
            self.switch(None, not self.inverted if what == "dark" else what == "dark-on")

    def picture_on(self):
        if self.asleep:
            self.asleep, self.fade, self.open, self.sign = False, None, 0.0, None
            self.screen.blit(self.back, (0, 0))
            pygame.display.flip()
            self.dirty = []

    def picture_off(self):
        if not self.asleep:
            self.asleep, self.open = True, 0.0
            self.cat.called, self.cat.listening, self.cat.wish = False, False, None
            self.fade = 1.0, self.screen.copy()

    def sleep(self, dt):
        """After "shut down": fade to black, and stay black until "start up"."""
        if self.fade:
            left, picture = self.fade
            left = max(0.0, left - dt)
            self.screen.blit(picture, (0, 0))
            self.screen.fill((round(255 * left),) * 3, special_flags=pygame.BLEND_RGB_MULT)
            pygame.display.flip()
            self.fade = (left, picture) if left else None

    def draw_setup(self):
        scr = self.screen
        scr.blit(self.light, (0, 0))
        m = self.to_screen
        if self.mode == "corners":
            line = lambda a, b: pygame.draw.aaline(scr, (110, 110, 110), mat_apply(m, *a), mat_apply(m, *b))
            step = self.h / 6
            for i in range(int(self.w / step) + 1):
                line((i * step, 0), (i * step, self.h))
            for i in range(7):
                line((0, i * step), (self.w, i * step))
            ring = [(self.w / 2 + self.h / 3 * math.cos(a / 30 * math.pi),
                     self.h / 2 + self.h / 3 * math.sin(a / 30 * math.pi)) for a in range(60)]
            pygame.draw.lines(scr, self.INK, True, [mat_apply(m, *p) for p in ring], 3)
        elif self.cat:
            for pts in self.fronts():
                pygame.draw.polygon(scr, (130, 130, 130), pts, 1)
            for i, (a, b) in enumerate(self.cat.shelves):
                pa, pb = mat_apply(m, *a), mat_apply(m, *b)
                whole = self.mode == "shelves" and self.part() == ("whole", i)
                pygame.draw.line(scr, self.HOT if whole else self.INK, pa, pb, 6 if whole else 4)
                tag = self.font.render(str(i + 1), True, self.INK)
                scr.blit(tag, ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2 + 18))
            # A box the size of a sitting cat, to judge its size on the wall.
            s, (x, y) = self.cat.size, self.cat.on_shelf(0, 0.5)
            box = [(x - 0.3 * s, y), (x + 0.3 * s, y), (x + 0.3 * s, y - s), (x - 0.3 * s, y - s)]
            pts = [mat_apply(m, *p) for p in box]
            pygame.draw.polygon(scr, (120, 120, 120), pts, 2)
            tag = self.font.render("cat", True, (90, 90, 90))
            scr.blit(tag, tag.get_rect(center=mat_apply(m, x, y - s / 2)))
            if self.cat.ball:
                ring = self.ball_ring()
                pygame.draw.polygon(scr, self.HOT, ring, 3)
                text = "yarn" if self.cat.spot is not None else "yarn: too little room for the cat, move it to an end"
                tag = self.font.render(text, True, self.HOT)
                scr.blit(tag, tag.get_rect(midbottom=(ring[0][0], ring[0][1] - 6)).clamp(scr.get_rect()))
        for i, p in enumerate(self.points()):
            pos = (int(p[0] * self.w), int(p[1] * self.h))
            color = self.HOT if i == self.selected else self.INK
            if self.mode == "shelves" and self.part(i)[0] == "whole":
                box = pygame.Rect(0, 0, 26, 26)
                box.center = pos
                pygame.draw.rect(scr, (255, 255, 255), box)
                pygame.draw.rect(scr, color, box, 3)
                pygame.draw.line(scr, color, (pos[0] - 7, pos[1]), (pos[0] + 7, pos[1]), 2)
                pygame.draw.line(scr, color, (pos[0], pos[1] - 7), (pos[0], pos[1] + 7), 2)
                continue
            pygame.draw.circle(scr, color, pos, 12, 3)
            pygame.draw.circle(scr, (0, 0, 0), pos, 2)
        if self.show_help:
            for i, text in enumerate(self.help_lines()):
                img = self.font.render(text, True, (0, 0, 0), (235, 235, 235))
                scr.blit(img, img.get_rect(midtop=(self.w // 2, 12 + i * self.font.get_linesize())))
        pygame.display.flip()

    def help_lines(self):
        """The help for this mode, in lines that fit the picture."""
        out = []
        lines = self.HELP[self.mode]
        if self.mode == "measured" and len(self.layout.shelves) == 1:
            lines = ["SETUP: drag the two circles onto the ends of your shelf"] + lines[2:]
        for text in lines:
            if not self.yarn and "yarn" in text.lower():
                continue
            fits = lambda t: self.font.size(t)[0] <= self.w - 20
            line = ""
            for part in [text] if fits(text) else text.split("    "):
                if fits(line + "    " + part):
                    line += "    " * bool(line) + part
                    continue
                out += [line] * bool(line)
                line = ""
                for word in part.split(" "):
                    if line and not fits(line + " " + word):
                        out.append(line)
                        line = ""
                    line += " " * bool(line) + word
            out.append(line)
        return out

    # -- editing --
    def points(self):
        if self.mode == "corners":
            return self.data["corners"]
        if self.mode == "measured":
            return self.data["handles"]
        ends = [end for shelf in self.data["shelves"] for end in shelf]
        ball = [self.data["ball"]["pos"]] if ends and self.ball() else []
        return ends + ball + [[(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] for a, b in self.data["shelves"]]

    def part(self, i=None):
        """What a point in shelf setup belongs to: ("end" or "ball" or "whole", shelf number)."""
        i, n = self.selected if i is None else i, len(self.data["shelves"])
        if i < 2 * n:
            return "end", i // 2
        i -= 2 * n + (1 if self.ball() else 0)
        return ("ball", None) if i < 0 else ("whole", i)

    def select_whole(self, shelf):
        self.selected = len(self.points()) - len(self.data["shelves"]) + shelf

    def move_shelf(self, x, y, tilt=False):
        """Move the selected shelf, or one end of it, without tilting it on the wall."""
        kind, i = self.part()
        pts, shelf = self.points(), self.data["shelves"][i]
        old = pts[self.selected]
        x, y = clamp(x, 0.0, 1.0), clamp(y, 0.0, 1.0)
        if kind == "whole":                 # stop at the picture's edge, keeping the length
            xs, ys = [p[0] for p in shelf], [p[1] for p in shelf]
            x = old[0] + clamp(x - old[0], -min(xs), 1 - max(xs))
            y = old[1] + clamp(y - old[1], -min(ys), 1 - max(ys))
        back = mat_inverse(self.to_screen)
        wall = lambda p: mat_apply(back, p[0] * self.w, p[1] * self.h)
        (x0, y0), (x1, y1) = wall(old), wall((x, y))
        ball = self.ball()
        ball = ball["pos"] if ball and self.cat.ball and self.cat.ball[0] == i and not tilt else None
        for p in shelf + ([ball] if ball else []):
            if p is old:
                p[:] = x, y
            elif not tilt:
                px, py = wall(p)
                px, py = mat_apply(self.to_screen, px + (x1 - x0 if kind == "whole" else 0), py + y1 - y0)
                p[:] = clamp(px / self.w, 0.0, 1.0), clamp(py / self.h, 0.0, 1.0)
        self.build()

    def level(self, i):
        """Make a shelf level on the wall, at its average height."""
        back, shelf = mat_inverse(self.to_screen), self.data["shelves"][i]
        ends = [mat_apply(back, p[0] * self.w, p[1] * self.h) for p in shelf]
        y = (ends[0][1] + ends[1][1]) / 2
        for p, (x, _) in zip(shelf, ends):
            px, py = mat_apply(self.to_screen, x, y)
            p[:] = clamp(px / self.w, 0.0, 1.0), clamp(py / self.h, 0.0, 1.0)
        self.build()

    def move_point(self, x, y, tilt=False):
        pts = self.points()
        if not pts:
            return
        if self.mode == "shelves" and self.part()[0] != "ball":
            return self.move_shelf(x, y, tilt)
        p = pts[self.selected]
        old = list(p)
        p[0], p[1] = clamp(x, 0.0, 1.0), clamp(y, 0.0, 1.0)
        if self.mode in ("corners", "measured") and not (math.dist(*pts) > 0.02 and pts[0][0] < pts[1][0] if len(pts) == 2 else is_convex(pts)):
            p[:] = old                     # a crossed-over shape has no valid mapping
        self.build()

    def on_key(self, e):
        k, step = e.key, 10 if e.mod & pygame.KMOD_SHIFT else 1
        if k == pygame.K_ESCAPE:
            self.quit()
            return False
        if self.mode == "play":
            if k in (pygame.K_SPACE, pygame.K_s):
                self.set_mode(self.edit)
            return True
        pts = self.points()
        moves = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0),
                 pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}
        if k == pygame.K_SPACE:
            self.save()
            self.set_mode("play")
        elif k == pygame.K_h:
            self.show_help = not self.show_help
        elif k == pygame.K_l:
            level = self.data["light"]
            self.data["light"] = 1.0 if level < 0.5 else round(level - 0.2, 2)
            self.make_light()
        elif k == pygame.K_TAB and pts:
            self.selected = (self.selected + (-1 if e.mod & pygame.KMOD_SHIFT else 1)) % len(pts)
        elif k in moves and pts:
            p, (dx, dy) = pts[self.selected], moves[k]
            self.move_point(p[0] + dx * step / self.w, p[1] + dy * step / self.h, bool(e.mod & pygame.KMOD_ALT))
        elif self.mode == "measured":
            if k == pygame.K_r:
                self.data["handles"] = self.layout.first_guess(self.w, self.h)
                self.build()
        elif k == pygame.K_k:
            self.set_mode("shelves" if self.mode == "corners" else "corners")
        elif self.mode == "corners":
            if k == pygame.K_r:
                self.data["corners"] = json.loads(json.dumps(DEFAULTS["corners"]))
                self.build()
        elif k == pygame.K_a:
            if not self.most or len(self.data["shelves"]) < self.most:
                self.data["shelves"].append([[0.38, 0.5], [0.62, 0.5]])
                self.select_whole(len(self.data["shelves"]) - 1)
                self.build()
        elif k == pygame.K_f and pts and self.part()[0] != "ball":
            self.level(self.part()[1])
        elif k == pygame.K_b or (k in (pygame.K_DELETE, pygame.K_BACKSPACE) and
                                 pts and self.part()[0] == "ball"):
            if self.yarn:
                self.data["ball"] = None if self.data["ball"] else json.loads(self.normal)["ball"]
                self.selected = 0
                self.build()
        elif k in (pygame.K_COMMA, pygame.K_PERIOD) and self.ball():
            grow = 1.05 if k == pygame.K_PERIOD else 1 / 1.05
            self.data["ball"]["size"] = clamp(self.data["ball"]["size"] * grow, 0.08, 0.4)
            self.build()
        elif k in (pygame.K_DELETE, pygame.K_BACKSPACE) and pts:
            del self.data["shelves"][self.part()[1]]
            self.selected = 0
            self.build()
        elif e.unicode and e.unicode in "+=-_":
            grow = 1.05 if e.unicode in "+=" else 1 / 1.05
            self.data["cat_size"] = clamp(self.data["cat_size"] * grow, 0.03, 0.6)
            self.build()
        elif k in (pygame.K_LEFTBRACKET, pygame.K_RIGHTBRACKET):
            d = 0.002 if k == pygame.K_RIGHTBRACKET else -0.002
            self.data["shelf_thickness"] = clamp(self.data["shelf_thickness"] + d, 0.0, 0.2)
        return True

    def pick(self, x, y):
        """Take hold of the point at the mouse, or of a whole shelf by its line."""
        near = [math.dist((p[0] * self.w, p[1] * self.h), (x, y)) for p in self.points()]
        best, self.grab = near.index(min(near)), (0, 0)
        if self.mode == "shelves":
            if near[best] > 20:
                for i, (a, b) in enumerate(self.data["shelves"]):
                    ax, ay, bx, by = a[0] * self.w, a[1] * self.h, b[0] * self.w, b[1] * self.h
                    along = ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / max((bx - ax) ** 2 + (by - ay) ** 2, 1e-6)
                    if 0 < along < 1 and math.dist((x, y), (lerp(ax, bx, along), lerp(ay, by, along))) < 15:
                        best = len(near) - len(self.data["shelves"]) + i
                        near[best] = 0
            if self.part(best)[0] == "whole":       # no jump to the mouse when taking hold
                p = self.points()[best]
                self.grab = p[0] * self.w - x, p[1] * self.h - y
        if near[best] < 60:
            self.selected, self.dragging = best, True

    def on_event(self, e):
        if e.type == pygame.QUIT:
            self.quit()
            return False
        if e.type == pygame.KEYDOWN:
            return self.on_key(e)
        if self.mode != "play":
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.points():
                self.pick(e.pos[0] - self.left, e.pos[1])
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                self.dragging = False
            elif e.type == pygame.MOUSEMOTION and self.dragging:
                self.move_point((e.pos[0] - self.left + self.grab[0]) / self.w, (e.pos[1] + self.grab[1]) / self.h,
                                bool(pygame.key.get_mods() & pygame.KMOD_ALT))
        return True

    def step(self, dt):
        self.open -= dt
        self.clock += dt
        for word in self.ears.words() if self.ears else ():
            self.hear(word)
        self.heeding -= dt
        if self.ready is not None:
            self.ready -= dt
        elif self.ears and self.ears.state == "ready":
            self.ready = 5.0
        self.settle -= dt
        if self.order and self.settle <= 0:
            self.obey()
        if self.asleep:
            self.sleep(dt)
        elif self.mode == "play":
            if self.cat:
                self.cat.update(dt)
            self.draw_play()
        else:
            self.draw_setup()

    def run(self):
        due = time.perf_counter()
        while all([self.on_event(e) for e in pygame.event.get()]):
            due += 1 / FPS
            wait = due - time.perf_counter()
            if wait > 0:
                time.sleep(wait)                # steady, equal steps look smoothest
                self.step(1 / FPS)
            else:                               # running late: catch up, but never in a leap
                self.step(1 / FPS + min(-wait, 0.05))
                due -= wait


def put(where, img, scale, lean, x, y):
    """Draw a picture around its middle, scaled and turned."""
    if scale != 1:
        img = pygame.transform.smoothscale(img, (max(1, round(img.get_width() * scale)), max(1, round(img.get_height() * scale))))
    if abs(lean) > 0.003:
        img = pygame.transform.rotozoom(img, -math.degrees(lean), 1)
    where.blit(img, (round(x - img.get_width() / 2), round(y - img.get_height() / 2)))


def comic_z(tall):
    """A fat slanted Z with a black outline, as in a comic."""
    k = 4 * tall
    img = pygame.Surface((k, k), pygame.SRCALPHA)
    shape = [(.24, .20), (.84, .14), (.82, .34), (.50, .64), (.80, .62), (.77, .83), (.17, .86), (.19, .66), (.50, .36), (.22, .38)]
    shape = [(x * k, y * k) for x, y in shape]
    for colour, r in (((255, 255, 255), 0.095), ((20, 18, 26), 0.07)):     # the white rim shows it on a black wall
        for a, b in zip(shape, shape[1:] + shape[:1]):
            thick_line(img, colour, [a, b], r * k)
    pygame.draw.polygon(img, (150, 205, 255), shape)
    return pygame.transform.smoothscale(img, (tall, tall))


def thick_line(img, colour, points, r):
    """A line with round ends and joints."""
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        n = max(1, int(math.dist((ax, ay), (bx, by)) / max(1, 0.25 * r)))
        for i in range(n + 1):
            pygame.draw.circle(img, colour, (lerp(ax, bx, i / n), lerp(ay, by, i / n)), r)


def angry_bubble(wide, turn, mirror):
    """A thought too rude to print: a lumpy bubble with a black scribble in it. Each turn wriggles a little."""
    k = 3 * wide / 100                                      # drawn 3 times too large, on a sheet of 100 by 92
    img = pygame.Surface((round(100 * k), round(92 * k)), pygame.SRCALPHA)
    bumps = 7
    edge = []
    for i in range(181):
        a = math.tau * i / 180 + 2.2                        # starts and ends where the tail is
        lump = abs(math.sin(bumps * (a - 0.35) / 2)) ** 0.7
        edge.append((50 + (38 + 5 * lump) * math.cos(a), 36 + (24.5 + 5 * lump) * math.sin(a)))
    edge = edge[4:-5] + [(16, 84)]
    edge = [(x * k, y * k) for x, y in edge + edge[:1]]
    thick_line(img, (255, 255, 255), edge, 4.6 * k)         # this rim shows the outline on a black wall
    thick_line(img, (20, 18, 26), edge, 2.4 * k)
    pygame.draw.polygon(img, (255, 255, 255), edge)
    thick_line(img, (20, 18, 26), edge, 1.5 * k)
    luck, line = random.Random(5), []
    wriggle = random.Random(turn)
    loops = [(luck.uniform(-3, 3), luck.uniform(5.5, 9), luck.uniform(8, 13), luck.uniform(-6, 6)) for _ in range(9)]
    loops = [[v + wriggle.uniform(-0.8, 0.8) for v in loop] for loop in loops]
    for i in range(9 * 24):                                 # one long line, looping across and back
        n, f = divmod(i, 24)
        here, there = loops[n], loops[(n + 1) % 9]
        dx, rx, ry, dy = (lerp(p, q, smooth(f / 24)) for p, q in zip(here, there))
        along = 50 - 25 * math.cos(math.tau * i / (9 * 24) * 1.5)
        a = math.tau * i / 24 * (1 if n % 4 else 0.8)
        line.append(((along + dx + rx * math.cos(a)) * k, (36 + dy + ry * math.sin(a)) * k))
    thick_line(img, (20, 18, 26), line, 1.25 * k)
    img = pygame.transform.smoothscale(img, (wide, round(0.92 * wide)))
    return pygame.transform.flip(img, True, False) if mirror else img


def yarn_picture(ring):
    """A ball of yarn that fills the ring, and where it goes on the screen."""
    (x0, y0), (x1, y1) = ring[0], ring[20]
    r, x, y = math.dist((x0, y0), (x1, y1)) / 2, (x0 + x1) / 2, (y0 + y1) / 2
    n, k = int(2 * r) + 5, 4
    big = pygame.Surface((n * k, n * k), pygame.SRCALPHA)
    big.fill((214, 70, 92, 0))
    left, top = math.floor(x - n / 2), math.floor(y - n / 2)
    mx, my, R = (x - left) * k, (y - top) * k, r * k
    pygame.draw.circle(big, (214, 70, 92), (mx, my), R)
    for q in range(-3, 4):
        for lean in (0.9, -0.5):
            dx, dy, off = math.cos(lean), math.sin(lean), q * R / 4
            half = math.sqrt(R * R - off * off) * 0.96
            cx, cy = mx - dy * off, my + dx * off
            if (q > 0) == (lean > 0):
                pygame.draw.line(big, (150, 36, 60), (cx - dx * half, cy - dy * half), (cx + dx * half, cy + dy * half), k)
    return pygame.transform.smoothscale(big, (n, n)), (left, top)


def mock_wall(app):
    """A pretend lilac wall with brown shelves, for previews."""
    wall = pygame.Surface((app.w, app.h))
    wall.fill((205, 188, 226))
    if app.project:                             # the program draws the shelves and the yarn itself
        return whole_wall(app, wall)
    flat = app.layout.thick if app.layout else []
    for i, (a, b) in enumerate(app.cat.shelves):
        t = (flat[i] if flat and flat[i] else 0.045 * app.cat.size)
        quad = lambda dy, h: [mat_apply(app.to_screen, x, y) for x, y in
                              ((a[0], a[1] + dy), (b[0], b[1] + dy), (b[0], b[1] + dy + h), (a[0], a[1] + dy + h))]
        pygame.draw.polygon(wall, (165, 149, 186), quad(t, 1.6 * t))
        pygame.draw.polygon(wall, (112, 74, 48), quad(0, t))
    if app.cat.ball:                            # a stand-in for the real ball
        wall.blit(*yarn_picture(app.ball_ring()))
    return whole_wall(app, wall)


def whole_wall(app, wall):
    """With --partial, the rest of the picture falls beside the wall."""
    out = pygame.Surface(app.whole.get_size())
    out.blit(wall, (app.left, 0))
    return out


def record(app, path, seconds, mock, fps=FPS):
    """Save what the projector would show, or how it would look on a wall.

    The video lasts at least `seconds`, holds every action, and ends as it began.
    """
    out = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", "%dx%d" % app.whole.get_size(), "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "19",
         "-tune", "fastdecode", "-g", str(fps * 2),             # easy to play on a small Pi
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)
    app.set_mode("play")
    wall = mock_wall(app) if mock else None
    n, told = 0, time.time()
    while True:
        app.step(1 / fps)
        n += 1
        app.cat.go_home = n >= seconds * fps
        if time.time() - told > 10:
            told = time.time()
            print(f"{n // fps // 60}:{n // fps % 60:02d} of about {seconds / 60:.0f} minutes" if n < seconds * fps else
                  "finishing the last round", flush=True)
        if app.cat.is_home:
            break
        frame = app.whole
        if mock:                            # wall colour x (room light + projector light)
            frame = app.whole.copy()
            frame.fill((215, 215, 215), special_flags=pygame.BLEND_RGB_MULT)
            frame.fill((30, 28, 32), special_flags=pygame.BLEND_RGB_ADD)
            frame.blit(wall, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        out.stdin.write(pygame.image.tostring(frame, "RGB"))
    out.stdin.close()
    if out.wait():
        raise SystemExit("ffmpeg could not write the video.")


class Switch:
    """Does what "hey projector" asks for: shows somebody else, or switches dark mode, and listens to the right name."""

    def __init__(self, app, mode, ears):
        self.app, self.mode = app, mode
        app.switch, app.ears = self, ears

    def __call__(self, mode, dark):
        app, before = self.app, (self.mode, self.app.inverted)
        there = {**MODES, **characters.find()}
        if mode == "next":
            order = list(there)
            mode = order[(order.index(self.mode) + 1) % len(order)] if self.mode in order else order[0]
        mode, dark = mode or self.mode, app.inverted if dark is None else dark
        if (mode, dark) == before:
            return app.picture_on()
        try:
            self.show(mode, dark)
        except Exception as e:                              # pictures that are gone, or a module with a mistake
            print(f"Note: {mode} can't be shown: {type(e).__name__}: {e}", flush=True)
            self.show(*before)

    def show(self, mode, dark):
        if mode in MODES and get_pictures.missing():        # it started with a module, which needs none of these
            self.app.screen.fill((0, 0, 0))
            get_pictures.get(self.app.loading)
        folder = folder_of(mode, dark)
        if mode != self.mode:
            self.app.ears.change(mode)
            self.mode = mode
        self.app.show(folder, dark)


def main():
    ap = argparse.ArgumentParser(description="Projection-map a cat onto real shelves.")
    ap.add_argument("--setup", action="store_true", help="line the picture up with your shelves first; needs a keyboard and mouse")
    modules = characters.find(quiet=False)
    ap.add_argument("--mode", choices=[*MODES, *modules], default="normal",
                    help="who to show: the normal cat, a cartoon cat, a goblin, or a module from characters/ (default: normal)")
    ap.add_argument("--shelves", choices=("real", "project"), default="real",
                    help="real: your wall has shelves; project: draw them too, where the setup has them (default: real)")
    ap.add_argument("--dark-mode", choices=("on", "off"), default="off",
                    help="on: for a dark room; a black wall with a white cat (default: off)")
    ap.add_argument("--look", choices=("normal", "inverted"), help=argparse.SUPPRESS)      # its old name
    ap.add_argument("--yarn", choices=("on", "off"), default="off",
                    help="on: the cat also plays with a ball of yarn (default: off)")
    ap.add_argument("--partial", choices=("left", "right"),
                    help="use only the left or right part of the picture and leave the rest black")
    ap.add_argument("--percent", type=int, metavar="20-80",
                    help=f"how much of the picture --partial uses: one shelf up to 40, two from 41 (default: {PERCENT})")
    ap.add_argument("--voice", choices=("on", "off"), default="off",
                    help="on: listen for \"hey cat\" and a command; run voice_setup.sh once first (default: off)")
    ap.add_argument("--windowed", action="store_true", help="run in a 1280x720 window")
    ap.add_argument("--layout", help="file of measured shelf sizes")
    ap.add_argument("--video", help="save a video instead of playing")
    ap.add_argument("--seconds", type=float, default=60, help="shortest length of the video")
    ap.add_argument("--size", default="1280x720", help="size of the video: that of the projector's picture (default: 1280x720)")
    ap.add_argument("--fps", type=int, choices=(24, 48), default=FPS, help="pictures per second in the video; 24 suits a small Pi")
    ap.add_argument("--mock-wall", action="store_true", help="show a pretend wall in the video")
    args = ap.parse_args()
    if args.percent is not None and not args.partial:
        ap.error("--percent goes with --partial left or --partial right")
    percent = PERCENT if args.percent is None else args.percent
    if not 20 <= percent <= 80:
        ap.error("--percent must be from 20 to 80")
    config_voice = {"seconds": 6}
    if args.voice == "on" and not args.video:               # a video has nobody to listen to
        import voice
        try:
            config_voice = voice.settings()
        except ValueError as e:
            ap.error(str(e))
        if voice.missing():
            own = DATA / ".venv" / "bin" / "python"         # where voice_setup.sh puts the recognizer
            if own.exists() and Path(sys.prefix).resolve() != own.parent.parent.resolve():
                os.execv(own, [str(own), "-u", *sys.argv])
            ap.error(voice.missing())
    dark = args.dark_mode == "on" or args.look == "inverted"
    config = part_config(args.partial, percent) if args.partial else CONFIG
    if not config.exists() and not args.setup:
        print(f"Note: there is no {config.name} yet, so the shelves are in their default places. Add --setup to move them.")
    layout = Layout(args.layout, (1 if percent <= 40 else 2) if args.partial else None) if args.layout else None
    for note in layout.notes() if layout else []:
        print("Note:", note)
    if layout and args.yarn == "on" and args.mode in WHITE and not layout.ball:
        print("Note: no yarn, because", args.layout, "has no ball on a shelf in use.")
    if args.mode in MODES:                 # a module has its own
        get_pictures.main()                # the first time, and when they have changed
    if sys.platform.startswith("linux") and os.environ.get("DISPLAY") and os.environ.get("SDL_VIDEODRIVER", "x11") == "x11":
        # Without this, a board that lacks a graphics driver works out the whole picture on its processor 48 times a
        # second, where only what moves has to change.
        os.environ.setdefault("SDL_FRAMEBUFFER_ACCELERATION", "0")
    ears = None
    if args.voice == "on" and not args.video:
        ears = voice.Ears(args.mode)       # first, because it takes a while too
    pygame.display.init()                  # only what is needed: no sound setup
    pygame.font.init()
    pygame.key.set_repeat(300, 40)
    if args.video:
        try:
            w, h = (int(n) // 2 * 2 for n in args.size.lower().split("x"))      # H.264 wants even numbers
            assert 320 <= w <= 3840 and 240 <= h <= 2160
        except (ValueError, AssertionError):
            ap.error("--size must look like 1280x720")
        screen = pygame.display.set_mode((w, h), pygame.HIDDEN)
    elif args.windowed:
        screen = pygame.display.set_mode((1280, 720))
    else:
        screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    pygame.display.set_caption("Cat shelf")
    try:
        app = App(screen, setup=args.setup, layout=layout, frames=Frames(folder_of(args.mode, dark)),
                  project=args.shelves == "project", inverted=dark, yarn=args.yarn == "on", side=args.partial, percent=percent,
                  config=config, seconds=config_voice["seconds"])
        if args.video:
            record(app, args.video, args.seconds, args.mock_wall, args.fps)
        else:
            if ears:
                Switch(app, args.mode, ears)
            app.run()
    finally:
        if ears:
            ears.close()
        pygame.quit()


if __name__ == "__main__":
    main()
