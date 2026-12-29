"""Render every clip of the cat.

    blender -b --disable-autoexec --python-exit-code 1 --python make_clips.py -- Cat1.blend OUT_DIR
        [--part 0/4]  render every 4th frame, starting with the first (to share the work)
        [--only sit,lick]  [--quick]  third size, few samples  [--draft]  two thirds of the size, for previews
        [--gpu HIP]   use the graphics card (HIP for AMD, OPTIX or CUDA for NVIDIA)

Also runs with plain Python where the bpy package is installed. Frames that
already exist are skipped, so a stopped render can simply be started again.
Clips face right. The player mirrors them for the other direction.
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import cat_rig as R

FPS = 24
RATES = {"sit_down": 48, "lie_down": 48}      # these move a lot, so they get twice the frames
YAW, SIT_YAW = 15.0, 45.0
STRIDE = R.STRIDE                 # model units covered by one walk loop
SHORT = 2.84                      # the same for the small steps taken on short shelves
YARN = 4.45                       # where the near side of the ball of yarn is
RES, SCALE = (810, 630), 18.0
WIDE = 360                        # extra picture width for a turn, whose tail ends up on the other side


def ease(t):
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    out = dict(a)
    for k in set(a) | set(b):
        x, y = a.get(k, 0), b.get(k, 0)
        out[k] = tuple(i + (j - i) * t for i, j in zip(x, y)) if isinstance(x, tuple) else x + (y - x) * t
    out["floor"] = min(a.get("floor", 1), b.get("floor", 1))
    return out


def keys(frames, *marks):
    """Pose at each frame from (frame, pose) marks, eased between them."""
    out = []
    for f in range(frames):
        for (f0, a), (f1, b) in zip(marks, marks[1:]):
            if f0 <= f <= f1:
                out.append(mix(a, b, ease((f - f0) / (f1 - f0))))
                break
    return out


def track(f, *marks):
    for (f0, a), (f1, b) in zip(marks, marks[1:]):
        if f0 <= f <= f1:
            return a + (b - a) * ease((f - f0) / (f1 - f0))
    return marks[-1][1]


# Where each paw stands during a turn: (from, to, how far forward).
TURN_STEPS = {"HL": [(0, .12, -3.1), (.30, .46, -3.3), (.64, .80, -3.3), (.96, 1, -3.7)],
              "HR": [(0, .29, -3.7), (.47, .63, -3.3), (.80, 1, -3.1)],
              "FL": [(0, .03, 3.05), (.20, .36, 3.1), (.54, .70, 3.1), (.87, 1, 3.45)],
              "FR": [(0, .19, 3.45), (.37, .53, 3.1), (.71, 1, 3.05)]}


# The same for turning away from the room to the wall, and from there on to the other side.
TO_WALL = {"HL": [(0, .18, -3.1), (.42, .60, -3.2), (.82, 1, -3.1)], "HR": [(0, .38, -3.7), (.62, 1, -3.7)],
           "FL": [(0, .04, 3.05), (.24, .44, 3.1), (.66, 1, 3.05)], "FR": [(0, .24, 3.45), (.46, .66, 3.2), (.88, 1, 3.45)]}
FROM_WALL = {"HL": [(0, .38, -3.1), (.62, 1, -3.7)], "HR": [(0, .18, -3.7), (.42, .60, -3.2), (.82, 1, -3.1)],
             "FL": [(0, .24, 3.05), (.46, .66, 3.2), (.88, 1, 3.45)], "FR": [(0, .04, 3.45), (.24, .44, 3.1), (.66, 1, 3.05)]}
WALL_YAW = -90.0


def solve(cat, p):
    t = p.get("turn", 0)
    if "wall" in p:                                # 0 to 1: turning to the wall; 1 to 2: and on to the other side
        w = p["wall"]
        cat.mirror_light(w / 2, 0.92)
        if w < 1:
            return cat.solve_turn(p, w, WALL_YAW - YAW, TO_WALL)
        out = cat.solve(p) if w == 1 else cat.solve_turn(p, w - 1, WALL_YAW - YAW, FROM_WALL)
        out["spot"] = True
        return out
    if "basket" in p:
        cat.mirror_light(0)
        out = cat.solve(p)
        out.update((k, p[k]) for k in ("basket", "pivot", "alone", "inside") if k in p)
        return out
    cat.mirror_light(t)
    if p.get("curl", 0) > 0:
        return cat.solve_curl(p)
    return cat.solve_turn(p, t, 180 - 2 * YAW, TURN_STEPS) if t else cat.solve(p)


def steps(poses, frm, to, legs, height=0.45):
    """Lift each paw in turn between two frames, so that paws step and don't slide."""
    n = len(legs)
    for i in range(frm, to + 1):
        t = (i - frm) / (to - frm) * n
        for k, leg in enumerate(legs):
            up = math.sin(math.pi * max(0, min(1, t - k)))
            f, h, a, b = poses[i][leg]
            poses[i][leg] = (f, h + height * up, a, b)
    return poses


def flow(n, *marks):
    """Poses along one unbroken movement through (time 0..1, pose) marks.

    Unlike keys(), it does not brake at the marks in between, and never overshoots.
    """
    ts = [t for t, _ in marks]

    def curve(vs):
        d = [(b - a) / (u - t) for a, b, t, u in zip(vs, vs[1:], ts, ts[1:])]
        m = [0] + [2 * a * b / (a + b) if a * b > 0 else 0 for a, b in zip(d, d[1:])] + [0]

        def at(t):
            k = next(i for i in range(len(d)) if t <= ts[i + 1] or i == len(d) - 1)
            w = ts[k + 1] - ts[k]
            q = (t - ts[k]) / w
            return (vs[k] * (1 + 2 * q) * (1 - q) ** 2 + vs[k + 1] * q * q * (3 - 2 * q)
                    + w * m[k] * q * (1 - q) ** 2 - w * m[k + 1] * q * q * (1 - q))
        return at

    names = set().union(*(p for _, p in marks))
    lines = {}
    for k in names:
        vs = [p.get(k, 0) for _, p in marks]
        lines[k] = [curve(c) for c in zip(*vs)] if isinstance(vs[0], tuple) else curve(vs)
    out = []
    for i in range(n):
        t = i / (n - 1)
        out.append({k: tuple(c(t) for c in v) if isinstance(v, list) else v(t) for k, v in lines.items()})
    return out


def tread(poses, **legs):
    """Keep each paw planted, and move it only in its steps: (from time, to time, to place, lift)."""
    n = len(poses)
    start = {leg: poses[0][leg][0] for leg in legs}
    for i, p in enumerate(poses):
        t = i / (n - 1)
        for leg, moves in legs.items():
            f, up = start[leg], 0
            for a, b, to, lift in moves:
                q = max(0, min(1, (t - a) / (b - a)))
                f += (to - f) * ease(q)
                up += lift * math.sin(math.pi * q) ** 2
            p[leg] = (f, p[leg][1] + up, *p[leg][2:])
    return poses


def yarn(S):
    """Playing with a real ball that lies still in front of the cat.

    The ball touches the point YARN units ahead. Paws only pat and tap it, since
    a real ball will not roll away when a projected cat hits it.
    """
    n = 176
    watch = dict(S, pf=-2.75, ph=4.25, pp=-6, cf=2.0, ch=3.75, cp=-8, arch=0.1, n1=30, hp=-24, hy=0, hr=0,
                 t0=-10, t1=85, FL=(3.0, 0, 26, 0), FR=(3.2, 0, 26, 0))
    sniff = dict(watch, cf=2.35, ch=3.4, FL=(3.2, 0, 40, 0), FR=(3.4, 0, 40, 0), n1=2, hp=-26)
    back = dict(watch, cf=1.7, ch=4.0, n1=48, hp=-20, ear=-6)
    out = keys(n, (0, S), (16, watch), (104, watch), (114, sniff), (124, sniff), (129, back), (136, watch),
               (160, watch), (175, S))
    hover, touch = (4.5, 1.95, 48, 5), (4.80, 0.95, 40, 24)

    def paw(i, start, hits, end, rest):
        """Paw up at start, down on the ball at each hit, back on the shelf at end."""
        if not start < i < end:
            return rest
        marks = [(start, rest), (start + 7, hover)]
        for k, h in enumerate(hits):
            marks += [(h, touch), (h + 1, touch)]
            nxt = hits[k + 1] if k + 1 < len(hits) else end
            marks.append(((h + 1 + nxt) / 2, hover if k + 1 < len(hits) else (3.9, 1.0, 30, 0)))
        marks.append((end, rest))
        for (a, u), (b, v) in zip(marks, marks[1:]):
            if a <= i <= b:
                q = (i - a) / max(b - a, 1e-6)
                q = q * q if v is touch else ease(q)      # speeds up into the hit
                return tuple(x + (y - x) * q for x, y in zip(u, v))
        return rest

    for i, p in enumerate(out):
        p["FR"] = paw(i, 32, (43, 51, 58), 68, p["FR"])
        p["FL"] = paw(i, 80, (91, 98), 106, p["FL"])
        p["FR"] = paw(i, 137, (147, 153), 162, p["FR"])
        up = max(p["FR"][1], p["FL"][1]) / 1.95
        p["cf"] -= 0.15 * up                               # leans back a little to free the paw
        p["hp"] += 5 * up
        wig = max(0, min(1, (i - 16) / 4, (32 - i) / 4))
        p["pf"] += 0.13 * wig * math.sin(i * 1.15)
        p["ph"] += 0.08 * wig * math.sin(i * 1.15)
        p["ts"] = 24 * math.sin(i * 0.23) * ease(max(0, min(1, i / 16, (175 - i) / 15)))
        p["t2"] = 25 * math.sin(i * 0.17) * ease(max(0, min(1, i / 16, (175 - i) / 15)))
        p["hr"] = track(i, (0, 0), (68, 0), (74, 20), (84, 20), (90, 0), (n, 0))
        p["ear"] = p.get("ear", 0) + track(i, (0, 0), (20, 0), (23, -5), (30, 0), (n, 0))
    return out


def moved(p, f, h=0.0, **new):
    """The same pose somewhere else: f ahead and h up."""
    q = dict(p, pf=p["pf"] + f, cf=p["cf"] + f, ph=p["ph"] + h, ch=p["ch"] + h, **new)
    for leg in ("HL", "HR", "FL", "FR"):
        a, b, *rest = p[leg]
        q[leg] = (a + f, b + h, *rest)
    return q


def hide(S):
    """The basket: climbing in, step by careful step, and springing out again."""
    X, rim = R.BASKET, 3.45
    c = {"basket": [(dict(S, basket=0, alone=True), YAW)]}

    # In: creeps up, puts its paws on the rim and peers in, lets itself down inside, looks
    # out at the room and sinks out of sight.
    n = 186
    stalk = dict(S, pf=-2.85, ph=3.75, cf=2.95, ch=4.05, cp=2, arch=0.15, n1=30, hp=6, t0=-32, t1=30, t2=0)
    peer = dict(S, pf=-2.5, ph=4.35, pp=20, cf=2.7, ch=6.3, cp=32, n1=42, hp=-22, t0=-30, t1=60,
                HL=(-2.6, 0, 0, 0), HR=(-3.1, 0, 0, 0), FL=(4.45, rim, 25, 0), FR=(4.55, rim, 25, 0))
    reach = dict(S, pf=-0.7, ph=4.8, pp=6, cf=4.7, ch=6.0, cp=-4, arch=0.25, n1=36, hp=-20, t0=-5, t1=40,
                 HL=(-1.0, 0, -10, 0), HR=(-1.5, 0, -10, 0), FL=(6.2, 1.2, 10, 0), FR=(6.6, 1.0, 10, 0))
    over = dict(S, pf=2.6, ph=5.6, pp=-4, cf=6.9, ch=5.1, cp=2, arch=0.55, n1=50, hp=-8, t0=2, t1=50,
                HL=(4.2, rim, 35, 0), HR=(1.4, 1.6, 40, -20), FL=(7.4, 0.3, 10, 0), FR=(7.6, 0.3, 10, 0))
    inside = moved(R.SIT, X - 0.9, 0.2, t0=62, t1=45, t2=40, ts=0, floor=0, glide=0)
    poses = keys(n, (0, S), (16, stalk), (26, stalk), (44, peer), (56, peer), (76, reach), (94, over), (112, inside), (124, inside), (n - 1, inside))
    for i, p in enumerate(poses):
        def step(leg, a, b, high):                 # an extra arc while a paw changes place
            if a < i < b:
                f, h, l, r = p[leg]
                p[leg] = (f, h + high * math.sin(math.pi * (i - a) / (b - a)), l, r)
        step("FR", 26, 37, 0.7), step("FL", 34, 44, 0.7), step("FR", 57, 68, 1.3), step("FL", 65, 76, 1.3)
        step("HL", 57, 67, 0.3), step("HR", 66, 76, 0.3), step("HL", 76, 94, 1.0), step("HR", 90, 108, 2.6)
        p["ts"] = p.get("ts", 0) + track(i, (0, 0), (16, 0), (18, 1), (26, 1), (30, 0), (n, 0)) * 16 * math.sin(i * 0.9)
        if i > 76:                                 # over the rim, and the front paws stay inside the weave
            up = 1.1 * math.sin(math.pi * min(1, max(0, (i - 90) / 22)))
            p["ph"], p["ch"] = p["ph"] + up, p["ch"] + up * 0.5
            for leg in ("FL", "FR"):
                p[leg] = (min(p[leg][0], X + 0.9), max(p[leg][1], 0.6), *p[leg][2:])
        # Down to the eyes first, one more look around, then gone.
        down = 2.3 * track(i, (0, 0), (124, 0), (142, 1), (n, 1)) + 5.0 * track(i, (0, 0), (152, 0), (n - 1, 1))
        turn = track(i, (0, 0), (104, 0), (120, 1), (n, 1))
        q = moved(p, 0, -down, basket=X, pivot=X, floor=0 if i >= 76 else 1, inside=i >= 106)
        q["hy"] = -24 * track(i, (0, 0), (140, 0), (145, 1), (147, 1), (152, -0.6), (156, -0.6), (162, 0), (n, 0))
        q["ear"] = 10 * track(i, (0, 0), (16, 1), (100, 1), (110, 0), (n, 0))
        poses[i] = (q, YAW + 66 * turn)
    c["climb"] = poses

    # Out: up in one leap, over the rim, down on something nobody else can see.
    n = 92
    deep = moved(R.SIT, -X - 2.0, -7.6, floor=0, t0=60, t1=30, glide=0)
    burst = dict(R.LEAP, pf=-X - 0.4, ph=3.3, pp=56, cf=-X + 2.3, ch=6.8, cp=44, n1=50, hp=8, t0=-88, t1=8, floor=0,
                 FL=(-X + 4.4, 6.4, 50, -10), FR=(-X + 4.1, 5.9, 45, -10), HL=(-X - 0.5, 0.4, 0, -20), HR=(-X, 0.4, 0, -20))
    fly = moved(R.TUCK, -2.9, 2.4)
    rise = moved(burst, -2.8, -3.6)
    fall = moved(dict(R.REACH, hp=-16, t0=-12, t1=40), 0.0, 1.5)
    pounce = dict(S, pf=-2.4, ph=4.75, pp=-14, cf=2.6, ch=3.3, cp=-20, arch=0.1, n1=24, hp=-22, t0=10, t1=60, t2=30,
                  HL=(-2.6, 0, 0, 0), HR=(-3.2, 0, 0, 0), FL=(4.9, 0, 40, 0), FR=(5.1, 0, 40, 0))
    alert = dict(S, ph=4.3, ch=4.7, n1=60, hp=6, t0=0, t1=70)
    marks = ((0, deep), (3, rise), (6, burst), (12, fly), (16, fall), (19, pounce), (50, pounce), (60, alert), (78, alert), (91, S))
    poses = keys(n, *marks)
    for i, p in enumerate(poses):
        if i < 19:                                 # one unbroken flight, not a stop at every pose
            k = next(j for j in range(len(marks)) if marks[j + 1][0] > i or marks[j + 1][0] == 19)
            p = mix(marks[k][1], marks[k + 1][1], (i - marks[k][0]) / (marks[k + 1][0] - marks[k][0]))
        on = track(i, (0, 0), (22, 0), (25, 1), (46, 1), (50, 0), (n, 0))
        for leg, phase in (("FR", 0.0), ("FL", math.pi)):               # quick swats, left and right
            hit = max(0, math.sin((i - 23) * 2 * math.pi / 10 + phase)) * on
            f, h, l, r = p[leg]
            p[leg] = (f - 0.7 * hit, h + 1.5 * hit, l + 12 * hit, r - 25 * hit)
        p["hy"] = 9 * on * math.sin((i - 23) * 2 * math.pi / 10) + track(i, (0, 0), (58, 0), (63, -40), (69, -40), (76, 24), (82, 24), (91, 0))
        p["ts"] = 30 * track(i, (0, 0), (20, 0), (26, 1), (60, 1), (74, 0), (n, 0)) * math.sin(i * 0.55)
        p["floor"] = 0 if i < 19 else 1
        poses[i] = (dict(p, basket=-X, pivot=-X, inside=i < 8), YAW + 66 * (1 - ease(min(1, i / 3))))
    c["spring"] = poses
    return c


def clips(cat):
    S, walk = R.STAND, R.walk_poses()
    c = {"walk": [(p, YAW) for p in walk],
         "start": [(mix(S, walk[0], ease(i / 8)), YAW) for i in range(8)]}

    small = R.walk_poses(SHORT)
    c["pace"] = [(p, YAW) for p in small]
    c["pace_start"] = [(mix(S, small[0], ease(i / 8)), YAW) for i in range(8)]

    stay = []                                      # breathing and a slow tail
    for i in range(24):
        a = 2 * math.pi * i / 24
        stay.append((dict(S, ch=S["ch"] + 0.03 * math.sin(a), ts=14 * math.sin(a)), YAW))
    c["stand"] = stay

    # Sitting down: chest and front paws stay where they are, the hind feet step in
    # and the hips slide down and forward under one arched back.
    n = 48
    half = dict(S, pf=-1.9, ph=3.0, pp=24, cf=2.85, ch=5.1, cp=12, arch=0.2, n1=60, t0=-5, t1=30, t2=5,
                HL=(0, 0, 40, 0), HR=(0, 0, 40, 0))
    down = tread(flow(n, (0, S), (0.48, half), (1, R.SIT)),
                 HL=[(.04, .36, -1.1, .45), (.46, .78, R.SIT["HL"][0], .25)],
                 HR=[(.22, .56, -0.9, .45), (.62, .92, R.SIT["HR"][0], .25)], FL=[], FR=[])
    c["sit_down"] = [(p, YAW + (SIT_YAW - YAW) * ease(i / (n - 1))) for i, p in enumerate(down)]

    # Sitting: looks at the room, looks along the shelf, flicks an ear, sways its tail.
    idle, n = [], 96
    for i in range(n):
        a = 2 * math.pi * i / n
        p = dict(R.SIT)
        p["ch"] += 0.045 * math.sin(3 * a)
        p["hy"] = track(i, (0, 0), (10, 0), (20, -42), (52, -42), (62, 26), (82, 26), (95, 0))
        p["hr"] = track(i, (0, 0), (24, 0), (32, 9), (46, 9), (54, 0), (95, 0))
        p["hp"] += track(i, (0, 0), (60, 0), (68, 10), (80, 10), (92, 0), (95, 0))
        p["ear"] = track(i, (0, 0), (36, 0), (38, 20), (41, 0), (43, 15), (46, 0), (95, 0))
        p["ts"] = 38 * math.sin(2 * a)
        p["t2"] = 25 * math.sin(2 * a)
        idle.append((p, SIT_YAW))
    c["sit"] = idle

    # Sitting and washing a front paw: strokes, a glance around, more strokes.
    n, wash = 120, []
    look = dict(R.LICK, n1=66, hp=-6, tongue=0, FR=(5.25, 2.6, 42, 10), cp=26, ch=5.0)
    base = keys(n, (0, R.SIT), (16, R.LICK), (56, R.LICK), (64, look), (74, look), (82, R.LICK),
                (104, R.LICK), (119, R.SIT))
    for i, p in enumerate(base):
        on = max(track(i, (0, 0), (12, 0), (18, 1), (52, 1), (58, 0), (n, 0)),
                 track(i, (0, 0), (78, 0), (84, 1), (100, 1), (105, 0), (n, 0)))
        a = 2 * math.pi * i / 11                   # one stroke
        f, h, lift, pitch = p["FR"]
        p["FR"] = (f, h + 0.05 * on * math.sin(a + 2), lift, pitch + 7 * on * math.sin(a + 2))
        p["hp"] += on * 8 * math.sin(a)
        p["n1"] += on * 2.5 * math.sin(a)
        p["tongue"] = on * (0.5 - 0.5 * math.sin(a + 0.6))
        p["hy"] = track(i, (0, 0), (56, 0), (64, -38), (74, -38), (82, 0), (n, 0))
        p["ear"] = track(i, (0, 0), (30, 0), (32, 16), (35, 0), (n, 0))
        wash.append((p, track(i, (0, SIT_YAW), (16, 30), (104, 30), (119, SIT_YAW))))
    c["lick"] = wash

    # A long stretch: the front paws step far out past the head until the legs are
    # straight, the chest sinks between them, the rump stays high and the tail curls over.
    n = 90
    deep = dict(R.STRETCH, ch=R.STRETCH["ch"] - 0.12, pf=R.STRETCH["pf"] - 0.12, n1=70, hp=54, t1=235)
    reach = keys(n, (0, S), (20, dict(R.STRETCH, n1=46, hp=12)), (34, deep), (62, deep), (70, R.STRETCH), (89, S))
    near, far = R.STRETCH["FL"][0], R.STRETCH["FR"][0]
    tread(reach, FR=[(.025, .12, far, .45), (.87, .96, S["FR"][0], .45)], FL=[(.105, .20, near, .45), (.79, .88, S["FL"][0], .45)])
    for i, p in enumerate(reach):
        w = track(i, (0, 0), (20, 0), (30, 1), (62, 1), (72, 0), (n, 0))
        p["pp"] += 0.5 * w * math.sin(i * 1.9)     # the little shiver
        p["hp"] += 1.5 * w * math.sin(i * 0.35)
        p["shut"] = track(i, (0, 0), (22, 0), (29, 1), (66, 1), (71, 0), (n, 0))
        p["ear"] = track(i, (0, 0), (24, 0), (32, 14), (62, 14), (70, 0), (n, 0))
        # At the end of the stretch the tail sways, and its tip flicks.
        q = track(i, (0, 0), (42, 0), (50, 1), (74, 1), (86, 0), (n, 0))
        p["ts"] = 24 * q * math.sin((i - 42) * 0.42)
        p["t2"] += 45 * q * math.sin((i - 42) * 0.42 - 0.8)
    c["stretch"] = [(p, YAW) for p in reach]

    c["yarn"] = [(p, YAW) for p in yarn(S)]

    # Lying down: sinks onto its folded legs, curls up, then lowers its head and
    # shuts its eyes. The player runs it backwards for waking up.
    n = 160
    low = dict(S, pf=-2.75, ph=3.1, pp=-2, cf=2.75, ch=3.4, cp=-2, arch=0.15, n1=36, hp=-4, hy=-10, curl=0.28,
               shut=0, lie=0.1, roll=12, glide=0.6, t0=-22, t1=25, HL=(-1.9, 0, 45, 0), HR=(-2.3, 0, 45, 0),
               FL=(3.1, 0, 25, 0), FR=(3.4, 0, 25, 0))
    down = dict(R.CURL, ph=1.5, ch=2.4, curl=0.68, roll=42, shut=0, lie=0.8, n1=30, hp=-4, hy=-16, hr=4,
                t0=-30, t1=0)
    ring = dict(R.CURL, n1=34, hp=-6, hy=-24, hr=6, shut=0.25)
    lie = tread(flow(n, (0, S), (0.24, low), (0.50, down), (0.76, ring), (1, R.CURL)),
                HL=[(.02, .16, -1.9, .3), (.36, .85, R.CURL["HL"][0], 0)],
                HR=[(.14, .28, -2.3, .3), (.36, .85, R.CURL["HR"][0], 0)],
                FR=[(.08, .22, 3.4, .3), (.36, .85, R.CURL["FR"][0], 0)],
                FL=[(.20, .34, 3.1, .3), (.36, .85, R.CURL["FL"][0], 0)])
    c["lie_down"] = [(p, YAW) for p in lie]

    # Asleep: slow breaths, one twitch of the ear and of the tail tip.
    n, nap = 96, []
    for i in range(n):
        p = dict(R.CURL, breath=0.045 * (0.5 - 0.5 * math.cos(4 * math.pi * i / n)))
        p["ear"] = track(i, (0, 0), (60, 0), (62, 18), (65, 0), (67, 12), (70, 0), (n, 0))
        p["ts"] = track(i, (0, 0), (20, 0), (26, 9), (34, 0), (n, 0))
        nap.append((p, YAW))
    c["sleep"] = nap

    # Turning round: a tight half circle on foot. It ends as the mirror image of
    # standing, so near and far paws have traded places.
    turn, n = [], 34
    for i in range(1, n + 1):
        t = i / n
        dip = math.sin(math.pi * t)
        turn.append((dict(S, turn=t, ph=S["ph"] - 0.25 * dip, ch=S["ch"] - 0.2 * dip,
                          n1=S["n1"] - 8 * dip, hp=-8 * dip), YAW))
    c["turn"] = turn

    # Scratching: turns its back to the room, sits back on its hind feet, stretches up and
    # drags its claws down the wall, one paw after the other. Then on round to the other side.
    n = 22
    for name, base, yaw in (("to_wall", 0, YAW), ("from_wall", 1, WALL_YAW)):
        c[name] = []
        for i in range(1, n + 1):
            t = i / n
            dip = math.sin(math.pi * t)
            c[name].append((dict(S, wall=base + t if i < n or base else 1, ph=S["ph"] - 0.25 * dip, ch=S["ch"] - 0.2 * dip,
                                 n1=S["n1"] - 8 * dip, hp=-8 * dip), YAW if i < n and not base else WALL_YAW))
    n, W = 132, dict(S, wall=1)
    sink = dict(W, pf=-1.9, ph=2.5, pp=38, cf=2.1, ch=6.0, cp=42, arch=0.1, n1=80, hp=30, t0=-30, t1=20, t2=0, ts=40,
                HL=(-0.6, 0, 40, 0), HR=(-1.0, 0, 40, 0), FL=(4.2, 4.2, 40, -40), FR=(4.3, 4.6, 40, -40))
    tall = dict(sink, pf=-1.1, ph=1.35, pp=66, cf=1.15, ch=6.2, cp=62, n1=78, hp=48, ts=62, splay=15,
                HL=(0.7, 0, 78, 0), HR=(0.5, 0, 78, 0), FL=(3.6, 9.9, 110, 58), FR=(3.6, 9.9, 110, 58))
    up = tread(flow(30, (0, W), (0.5, sink), (1, tall)), HL=[(.12, .40, -0.6, .35), (.52, .80, 0.7, .25)],
               HR=[(.30, .58, -1.0, .35), (.68, .96, 0.5, .25)])
    scratch = up + [dict(tall) for _ in range(72)] + up[::-1]
    for i in range(24, 108):                       # slow pulls, left and right in turn
        on = ease(max(0, min(1, (i - 24) / 6, (107 - i) / 6)))
        a = 2 * math.pi * (i - 30) / 24
        p = scratch[i]
        for leg, shift in (("FL", 0.0), ("FR", 0.5)):
            q = (a / (2 * math.pi) + shift) % 1
            # Three quarters of a stroke is the pull down, then a quick reach back up.
            drop = ease(q / 0.72) if q < 0.72 else 1 - ease((q - 0.72) / 0.28)
            off = math.sin(math.pi * max(0, (q - 0.72) / 0.28))
            f, h, l, r = p[leg]
            p[leg] = (f - 0.5 * on * off, h - 2.0 * on * drop, l, r)
        p["ch"] += 0.16 * on * math.cos(2 * a)
        p["hy"] = 7 * on * math.sin(a)
        p["hr"] = 5 * on * math.sin(a)
        p["ear"] = 12 * on
        p["ts"] += 8 * on * math.sin(a / 2)
    c["scratch"] = [(p, WALL_YAW) for p in scratch]

    c.update(hide(S))

    crouch = steps(keys(26, (0, S), (12, R.CROUCH), (25, R.CROUCH)), 1, 11, ("HL", "HR"), 0.2)
    for i, p in enumerate(crouch):                 # the wiggle before the jump
        w = max(0, min(1, (i - 10) / 4)) * math.sin((i - 10) * 1.15)
        p["ph"] += 0.09 * w
        p["pf"] += 0.10 * w
        p["ts"] = 22 * w
        p["hp"] += 10 * ease(min(i / 12, 1))
        p["ph"] -= 0.35 * ease(max(0, i - 21) / 4)     # a last dip loads the legs
        p["ch"] -= 0.25 * ease(max(0, i - 21) / 4)
    c["crouch"] = [(p, YAW) for p in crouch]

    # Push-off: hind paws stay planted while the body drives up and forward.
    push = dict(R.LEAP, pf=-1.5, ph=4.4, pp=32, cf=2.3, ch=7.2, cp=34, n1=48, hp=20, t0=-10, t1=10,
                HL=(-2.1, 0, -28, -12), HR=(-2.6, 0, -28, -12), FL=(5.2, 3.9, 34, -30), FR=(4.95, 3.5, 30, -34))
    # Each frame covers more than the one before, so the cat is already fast at take-off.
    c["launch"] = [(mix(crouch[-1], push, (i / 5) ** 1.8), YAW) for i in range(1, 5)]
    c["fly"] = [(p, YAW) for p in keys(16, (0, push), (3, R.LEAP), (8, R.TUCK), (14, R.REACH), (15, R.REACH))]
    # Front paws take the weight, the body drops fast, then rises slowly.
    c["land"] = [(mix(R.REACH, R.LANDED, 1 - (1 - (i + 1) / 4) ** 2), YAW) for i in range(4)]
    c["land"] += [(mix(R.LANDED, S, ease(i / 11)), YAW) for i in range(1, 12)]
    return c


def use_gpu(scene, kind):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = kind
    prefs.get_devices()
    # Skip the small graphics chip built into the processor; it slows the card down.
    found = [d for d in prefs.devices if d.type == kind]
    cards = [d for d in found if "(TM) Graphics" not in d.name] or found
    for d in prefs.devices:
        d.use = d in cards
    if not cards:
        sys.exit(f"no {kind} graphics card found")
    scene.cycles.device = 'GPU'
    print("rendering on", ", ".join(d.name for d in cards), flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("blend")
    ap.add_argument("out")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--only")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--gpu")
    ap.add_argument("--white", action="store_true", help="a white coat, for --look inverted")
    a = ap.parse_args(argv)
    part, parts = map(int, a.part.split("/"))
    out = os.path.abspath(a.out)
    res = (RES[0] // 3, RES[1] // 3) if a.quick else (RES[0] * 2 // 3, RES[1] * 2 // 3) if a.draft else RES
    cat = R.Cat(os.path.abspath(a.blend), res=res,
                samples=8 if a.quick else 20 if a.draft else 64, scale=SCALE)
    if a.gpu:
        use_gpu(cat.scene, a.gpu)
    elif parts > 1:
        cat.scene.render.threads_mode = 'FIXED'
        cat.scene.render.threads = max(1, (os.cpu_count() or 4) // parts)
    os.makedirs(out, exist_ok=True)
    c = clips(cat)
    if part == 0:
        ppu = res[0] / SCALE
        # Where the shelf surface under the middle of the cat lands in the frame.
        drop = (1.55 - R.GROUND) * math.cos(math.radians(3)) * ppu
        with open(os.path.join(out, "clips.json"), "w") as f:
            json.dump({"basket": R.BASKET * math.cos(YAW * R.D), "basket_wide": R.basket.WIDE + 0.15, "basket_foot": 2.1, "fps": FPS, "rates": RATES, "size": res, "units_per_px": 1 / ppu, "stride": STRIDE, "pace_stride": SHORT,
                       "body": 8.5, "yarn": YARN, "anchor": [res[0] / 2 + 2.0 * ppu, res[1] / 2 + drop],
                       "clips": {k: len(v) for k, v in c.items()}}, f, indent=1)
    only = a.only.split(",") if a.only else c
    jobs = [(k, i, p, y) for k, v in c.items() if k in only for i, (p, y) in enumerate(v)]
    for k, i, p, y in jobs[part::parts]:
        path = os.path.join(out, f"{k}_{i:03d}.png")
        if not os.path.exists(path):
            cat.apply(solve(cat, p), y)
            more = WIDE if k in ("turn", "to_wall", "from_wall") else int(28 * RES[0] / SCALE) - RES[0] if k in ("climb", "spring") else 0
            wide = res[0] + more * res[0] // RES[0]
            cat.scene.render.resolution_x = wide
            cat.scene.camera.data.ortho_scale = SCALE * wide / res[0]
            cat.render(path)
            print("done", k, i, flush=True)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
