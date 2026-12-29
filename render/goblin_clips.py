"""The goblin's movements, as lists of poses: 24 a second."""
import math

import numpy as np
from mathutils import Vector

import goblin_rig as G
from goblin_rig import SIT, STAND, arm, leg

FPS = 24
SIDE = 72               # how far he turns to the side to stab, cast and walk


# -- poses as rows of numbers, so that they can be eased --
def flat(p):
    out = []
    for k in sorted(p):
        v = p[k]
        if k in ("knife", "plant"):
            continue
        if isinstance(v, dict):
            out += flat(v)
        elif isinstance(v, (tuple, list)):
            out += list(v)
        else:
            out.append(v)
    return out


def unflat(row, like):
    row = iter(row)

    def go(p):
        q = {}
        for k in sorted(p):
            v = p[k]
            if k in ("knife", "plant"):
                q[k] = v
            elif isinstance(v, dict):
                q[k] = go(v)
            elif isinstance(v, (tuple, list)):
                q[k] = tuple(next(row) for _ in v)
            else:
                q[k] = next(row)
        return q
    return go(like)


def curve(marks, xs, loop=0):
    """A smooth line through (x, values) marks that never swings past them."""
    if loop:
        marks = [(x - loop, v) for x, v in marks] + marks + [(x + loop, v) for x, v in marks]
    X = np.array([m[0] for m in marks], float)
    Y = np.array([m[1] for m in marks], float).reshape(len(marks), -1)
    h = np.diff(X)[:, None]
    d = np.diff(Y, axis=0) / h
    m = np.zeros_like(Y)
    if len(X) > 2:
        a, b = d[:-1], d[1:]
        w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
        with np.errstate(divide='ignore', invalid='ignore'):
            m[1:-1] = np.where(a * b > 0, (w1 + w2) / (w1 / a + w2 / b), 0)
    out = []
    for x in xs:
        i = int(np.clip(np.searchsorted(X, x, side='right') - 1, 0, len(X) - 2))
        t = min(1, max(0, (x - X[i]) / h[i, 0]))
        t2, t3 = t * t, t * t * t
        out.append((2 * t3 - 3 * t2 + 1) * Y[i] + (t3 - 2 * t2 + t) * h[i, 0] * m[i] + (3 * t2 - 2 * t3) * Y[i + 1] + (t3 - t2) * h[i, 0] * m[i + 1])
    return np.array(out)


def keys(n, *marks, loop=False):
    like = marks[0][1]
    rows = curve([(f, flat({**like, **p})) for f, p in marks], range(n), n if loop else 0)
    return [unflat(r, like) for r in rows]


def change(p, **new):
    """A copy of a pose with parts replaced; dicts such as armL are merged."""
    q = dict(p)
    for k, v in new.items():
        q[k] = {**p[k], **v} if isinstance(v, dict) else v
    return q


def grip(at, blade, palm=(-1, 0, 0), elbow=(0.5, 0.8, -0.6), fist=0.9):
    """An arm whose hand holds the knife so that the blade points that way."""
    return arm(at, elbow, tuple(Vector(blade).cross(Vector(palm))), palm, fist)


# -- sitting: the knife goes up and from hand to hand --
TOSS = 144
#        let go, from, to, height, pictures in the air, spins
THROWS = [(12, "R", "L", .26, 12, 1), (36, "L", "R", .30, 13, 1), (60, "R", "L", .34, 14, 2), (86, "L", "L", .46, 16, 2), (114, "L", "R", .28, 12, 1)]


def toss(g):
    n = TOSS
    off = {"L": [], "R": []}
    fist = {"L": [], "R": []}
    lean = []
    for f, a, b, h, air, _ in THROWS:
        c = f + air
        off[a] += [(f - 6, (0, .01, -.045)), (f, (0, 0, .055)), (f + 5, (0, 0, .010)), (f + 12, (0, 0, 0))]
        fist[a] += [(f - 1, (.85,)), (f + 1, (.12,)), (f + 7, (.30,))]
        if a == b:
            off[a] = off[a][:-2]
            fist[a] = fist[a][:-1]
        off[b] += [(c, (0, 0, .045)), (c + 4, (0, .01, -.030)), (c + 9, (0, 0, 0))]
        fist[b] += [(c - 4, (.15,)), (c - 1, (.20,)), (c + 2, (.85,))]
        sx = {"L": 1, "R": -1}
        lean += [(f, (sx[a],)), (c, (sx[b],))]
    xs = range(n)
    offs = {s: curve(sorted(off[s]), xs, n) for s in "LR"}
    fists = {s: curve(sorted(fist[s]), xs, n) for s in "LR"}
    leans = curve(lean, xs, n)[:, 0]
    poses = []
    for i in xs:
        p = dict(SIT)
        for s in "LR":
            c = SIT["arm" + s]
            p["arm" + s] = {**c, "at": tuple(np.array(c["at"]) + offs[s][i]), "fist": float(fists[s][i, 0])}
        breath = math.sin(2 * math.pi * i / 72)
        p["chest"] = (8 + 1.0 * breath, 3.0 * leans[i], 1.5 * leans[i])
        poses.append(p)
    # Work out where the hands are, then the knife's way through the air.
    held = {}
    for f, a, b, _, air, _ in THROWS:
        for k, s in ((f, a), (f + air, b)):
            g.pose({**poses[k], "knife": s})
            held[k] = g.held(s)
    look = []
    hand = "R"
    flying = {}
    for f, a, b, h, air, spins in THROWS:
        (p0, b0, e0), (p1, b1, e1) = held[f], held[f + air]
        q0, q1 = (G.turn(((0, 0, 1), (1, 0, 0)), x) for x in ((b0, e0), (b1, e1)))
        if q0.dot(q1) < 0:
            q1.negate()
        for k in range(1, air):
            t = k / air
            flat_on = 90 * ease(min(t, 1 - t) / 0.3)               # shows the flat of the blade while it spins
            q = (G.Quaternion((0, 1, 0), 2 * math.pi * spins * t * (1 if b == "L" else -1)) @ q0.slerp(q1, t)
                 @ G.Quaternion((0, 0, 1), math.radians(flat_on)))
            flying[f + k] = (tuple(p0.lerp(p1, t) + Vector((0, 0, 4 * h * t * (1 - t)))), tuple(q @ Vector((0, 0, 1))), tuple(q @ Vector((1, 0, 0))))
    for i in xs:
        for f, a, b, _, air, _ in THROWS:
            if i >= f + air:
                hand = b
        poses[i]["knife"] = flying.get(i, hand)
    # His eyes follow the knife.
    for i in xs:
        g.pose(poses[i])
        m = g.knife.matrix_world.translation
        look.append((m.x, m.z))
    look = np.array(look)
    ker = np.hanning(9)
    ker /= ker.sum()
    soft = np.stack([np.convolve(np.r_[look[-4:, j], look[:, j], look[:4, j]], ker, 'valid') for j in (0, 1)], 1)
    for i in xs:
        x, z = soft[i]
        p = poses[i]
        p["head"] = (8 - 75 * (z - 0.20), 75 * x - 6, 0)
        p["head"] = (max(-30, min(10, p["head"][0])), max(-24, min(24, p["head"][1])), 0)
        w = ease(min(i, n - 1 - i) / 11)                # the clip starts and ends in the plain sitting pose
        for k in ("head", "chest"):
            p[k] = tuple(a + (b - a) * w for a, b in zip(SIT[k], p[k]))
    return poses


# -- on his feet --
READY = change(
    STAND, yaw=SIDE - 14, hips=(0, 0.02, 0.325), waist=(10, -8, 0), chest=(10, -12, 0), neck=(2, 8, 0), head=(-16, 10, 0),
    armR=grip((0.21, -0.05, 0.43), (0.05, -1, 0.10)),
    armL=arm((0.17, -0.24, 0.50), elbow=(0.9, 0.2, -0.7), point=(-0.1, -0.6, 0.8), palm=(-0.6, -0.7, -0.2), fist=0.35),
    legL=leg((0.085, -0.11, 0.043), knee=(0.25, -1, 0)), legR=leg((0.10, 0.12, 0.048), knee=(0.55, -1, 0), toe=(0.55, -1, 0)))


def stand_up():
    lean = change(SIT, hips=(0, 0.09, 0.10), waist=(26, 0, 0), chest=(16, 0, 0), head=(-18, 0, 0),
                  armL=arm((0.17, -0.20, 0.36), elbow=(0.9, 0.3, 0), point=(0.1, -0.8, -0.6), palm=(-0.3, -0.2, -0.9), fist=0.2),
                  armR=grip((0.21, -0.14, 0.37), (-0.1, -0.9, 0.3)),
                  legL=leg((0.075, -0.075, 0.048), knee=(1, -0.8, 0.5), toe=(-0.1, -1, 0), sole=(-0.1, 0.1, -1)),
                  legR=leg((0.06, -0.10, 0.050), knee=(1, -0.8, 0.5), toe=(-0.2, -1, 0), sole=(-0.1, 0.15, -1)))
    squat = change(STAND, yaw=22, hips=(0, 0.075, 0.185), waist=(30, 0, 0), chest=(14, 0, 0), head=(-26, 0, 0),
                   armL=arm((0.20, -0.22, 0.38), elbow=(0.9, 0.3, -0.3), point=(0, -0.8, -0.5), palm=(-0.5, 0, -0.8), fist=0.25),
                   armR=grip((0.22, -0.16, 0.38), (0, -1, 0.2)),
                   legL=leg((0.10, -0.03, 0.043), knee=(0.6, -1, 0)), legR=leg((0.10, -0.03, 0.043), knee=(0.6, -1, 0)))
    rise = change(STAND, yaw=36, hips=(0, 0.01, 0.335), waist=(12, 0, 0), chest=(10, 0, 0))
    out = keys(44, (0, SIT), (11, lean), (19, squat), (31, rise), (43, READY))
    lift(out, 5, 13, "legL", .02)
    lift(out, 9, 18, "legR", .03)
    lift(out, 27, 35, "legL", .035)
    lift(out, 34, 42, "legR", .035)
    return out


def lift(poses, a, b, leg_, high):
    for i in range(a, b + 1):
        x, y, z = poses[i][leg_]["at"]
        poses[i][leg_] = {**poses[i][leg_], "at": (x, y, z + high * math.sin(math.pi * (i - a) / (b - a)) ** 2)}


def stab():
    """Two quick thrusts, then a wind-up and a big lunge."""
    back = change(READY, hips=(0, 0.05, 0.315), waist=(8, -20, 0), chest=(6, -24, 0), head=(-14, 30, 0),
                  armR=grip((0.22, 0.06, 0.47), (0.05, -1, 0.05)))
    jab = change(READY, hips=(0, -0.045, 0.300), waist=(15, 14, 0), chest=(14, 22, 0), neck=(0, -10, 0), head=(-20, -14, 0), jaw=8,
                 armR=grip((0.055, -0.27, 0.56), (-0.05, -1, 0.02), elbow=(0.6, 0.6, -0.7)),
                 armL=arm((0.24, -0.02, 0.46), elbow=(0.8, 0.6, -0.3), point=(0.4, -0.5, -0.4), palm=(-0.6, -0.3, -0.7), fist=0.6))
    jab2 = change(jab, hips=(0, -0.055, 0.285), armR=grip((0.07, -0.265, 0.50), (-0.05, -1, -0.12), elbow=(0.6, 0.6, -0.7)))
    wind = change(READY, hips=(0, 0.055, 0.335), waist=(-4, -22, 0), chest=(-8, -28, 0), neck=(4, 10, 0), head=(-4, 34, 0),
                  armR=grip((0.24, 0.07, 0.72), (0.1, -0.75, 0.65), elbow=(1, 0.5, 0)))
    lunge = change(jab, hips=(0, -0.115, 0.255), waist=(20, 18, 0), chest=(18, 24, 0), jaw=14,
                   armR=grip((0.03, -0.275, 0.55), (-0.05, -1, -0.10), elbow=(0.6, 0.5, -0.6)),
                   legL=leg((0.085, -0.21, 0.043), knee=(0.2, -1, 0)), legR=leg((0.10, 0.12, 0.055), knee=(0.5, -1, 0), toe=(0.5, -1, -0.12), sole=(0, 0.15, -1), bend=10))
    out = keys(82, (0, READY), (8, back), (12, jab), (15, jab), (22, back), (26, jab2), (29, jab2), (38, READY), (49, wind), (54, wind), (59, lunge), (66, lunge), (81, READY))
    lift(out, 54, 59, "legL", .035)
    lift(out, 69, 78, "legL", .03)
    return out


CAST = change(
    STAND, yaw=SIDE, hips=(0, 0.02, 0.330), waist=(4, 10, 0), chest=(2, 14, 0), neck=(2, -10, 0), head=(-12, -8, 0), jaw=10, glow=(1.0,),
    armL=arm((0.10, -0.27, 0.62), elbow=(0.8, 0.3, -0.8), point=(0.1, -0.35, 1), palm=(-0.05, -1, -0.3), fist=0.02),
    armR=grip((0.24, 0.05, 0.41), (0.25, -0.8, -0.5)),
    legL=leg((0.085, -0.10, 0.043), knee=(0.25, -1, 0)), legR=leg((0.10, 0.10, 0.045), knee=(0.5, -1, 0), toe=(0.45, -1, 0)))


def cast():
    """The left hand gathers a green light, draws a circle and pushes it forward."""
    low = change(CAST, hips=(0, 0.03, 0.315), waist=(12, -6, 0), chest=(8, -8, 0), head=(4, 6, 0), jaw=0, glow=(0.0,),
                 armL=arm((0.15, -0.18, 0.40), elbow=(0.9, 0.3, -0.7), point=(-0.3, -0.9, 0.2), palm=(-0.1, 0.1, 1), fist=0.5))
    orb = change(low, glow=(0.45,), head=(2, 4, 0), armL={"at": (0.13, -0.19, 0.45), "fist": 0.25})
    side = change(orb, glow=(0.6,), waist=(4, 8, 0), chest=(2, 10, 0), head=(-10, 0, 0),
                  armL=arm((0.30, -0.10, 0.58), elbow=(0.8, 0.5, -0.6), point=(0.5, -0.4, 0.7), palm=(0, -0.6, 0.6), fist=0.15))
    top = change(side, glow=(0.75,), hips=(0, 0.035, 0.350), waist=(-4, 4, 0), chest=(-6, 4, 0), head=(-20, 0, 0),
                 armL=arm((0.17, -0.10, 0.80), elbow=(1, 0.4, -0.2), point=(0, -0.2, 1), palm=(0, -1, 0.1), fist=0.1))
    out = keys(60, (0, READY), (12, low), (22, orb), (31, side), (40, top), (48, CAST), (59, CAST))
    lift(out, 2, 10, "legR", .025)
    return out


def hold(n=48):
    """Keeps pushing while the portal grows: a loop with a strained tremble."""
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        p = change(CAST, glow=(1.0 + 0.18 * math.sin(5 * a),), hips=(0, 0.02 - .004 * math.sin(a), 0.330 + .003 * math.sin(2 * a)))
        x, y, z = CAST["armL"]["at"]
        p["armL"] = {**CAST["armL"], "at": (x + .002 * math.sin(11 * a), y + .0025 * math.sin(7 * a), z + .003 * math.sin(9 * a) + .004 * math.sin(a))}
        out.append(p)
    return out


STEP, STRIDE = 24, 0.33         # pictures and distance of one walk loop, which is two steps
PROWL = change(
    STAND, yaw=SIDE + 6, hips=(0, 0, 0.325), waist=(14, 0, 0), chest=(12, 0, 0), neck=(2, 0, 0), head=(-20, -10, 0),
    armR=grip((0.20, -0.13, 0.44), (0.0, -1, 0.35)),
    armL=arm((0.21, -0.10, 0.42), elbow=(0.6, 0.7, -0.6), point=(0.05, -0.7, -0.6), palm=(-0.8, 0, -0.5), fist=0.45))


def walk_at(t, w=1.0, base=PROWL):
    """The sneaky walk at time t, in loops; w fades it in from standing still."""
    p = dict(base)
    ground = 0.60
    half = STRIDE * ground / 2
    for s, start in (("L", 0.0), ("R", 0.5)):
        u = (t + start) % 1
        if u < ground:
            k = u / ground
            y, z = -half + 2 * half * k, 0
            pitch = 14 * max(0, 1 - k / 0.18) - 34 * max(0, (k - 0.72) / 0.28) ** 1.3
        else:
            k = (u - ground) / (1 - ground)
            e = k * k * (3 - 2 * k)
            y, z = half - 2 * half * e, 0.062 * math.sin(math.pi * k ** 0.85)
            pitch = -34 + 48 * min(1, k * 1.25)
        pitch *= w
        a = math.radians(pitch)                     # over 0 the toes point up
        x0, y0, _ = base["leg" + s]["at"]
        raise_ = 0.075 * max(0, -math.sin(a)) + 0.028 * max(0, math.sin(a))
        p["leg" + s] = dict(at=(0.075 * w + x0 * (1 - w), y * w + y0 * (1 - w), 0.043 + z * w + raise_), knee=(0.22, -1, 0),
                            toe=(0.12, -math.cos(a), math.sin(a)), sole=(0, -math.sin(a), -math.cos(a)), bend=max(0, -pitch) * 0.8)
    c = 2 * math.pi * t
    p["hips"] = (0.010 * w * math.cos(c - 1.6), base["hips"][1], base["hips"][2] + w * 0.010 * math.cos(2 * c - 1.9))
    p["hip_turn"] = (0, -7 * w * math.cos(c), 2.5 * w * math.cos(c - 1.6))
    p["waist"] = (base["waist"][0], 5 * w * math.cos(c), 0)
    p["chest"] = (base["chest"][0] + 1.5 * w * math.cos(2 * c), 8 * w * math.cos(c), 0)
    for s, sg in (("L", 1), ("R", -1)):
        x, y, z = base["arm" + s]["at"]
        p["arm" + s] = {**base["arm" + s], "at": (x, y + sg * 0.050 * w * math.cos(c) * (1 if s == "L" else 0.5), z + 0.012 * w * math.cos(2 * c))}
    return p


def mix(a, b, w):
    q = unflat((1 - w) * np.array(flat(a)) + w * np.array(flat(b)), a)
    return q


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


GO, STOP = 18, 16


def go():
    """From casting into the walk. Returns poses and how far each picture moves him on."""
    out, move = [], []
    for i in range(GO):
        w = ease((i + 1) / GO)
        out.append(mix(CAST, walk_at((i - GO) / STEP), w))
        move.append(STRIDE / STEP * w)
    return out, move


def stop():
    out, move = [], []
    for i in range(STOP):
        w = 1 - ease((i + 1) / STOP)
        out.append(mix(READY, walk_at(i / STEP), w))
        move.append(STRIDE / STEP * w)
    return out, move


def off():
    """From standing ready into the walk."""
    out, move = [], []
    for i in range(GO):
        w = ease((i + 1) / GO)
        out.append(mix(READY, walk_at((i - GO) / STEP), w))
        move.append(STRIDE / STEP * w)
    return out, move


# -- tricks --
def flip():
    """A backflip that lands on one knee and a fist, and ends with the knife held up high."""
    turn = SIDE + 2
    crouch = change(READY, yaw=turn, hips=(0, 0.075, 0.200), waist=(34, 0, 0), chest=(16, 0, 0), neck=(0, 0, 0), head=(-34, 0, 0),
                    armL=arm((0.19, 0.17, 0.42), elbow=(0.8, 0.8, 0.3), point=(0.1, 0.9, -0.3), palm=(-0.8, 0, 0.3), fist=0.5),
                    armR=grip((0.20, 0.17, 0.42), (0.1, 0.9, -0.35), elbow=(0.8, 0.8, 0.3)),
                    legL=leg((0.085, -0.02, 0.043), knee=(0.35, -1, 0)), legR=leg((0.085, 0.02, 0.043), knee=(0.35, -1, 0)))
    spring = change(crouch, hips=(0, 0.02, 0.385), waist=(-8, 0, 0), chest=(-12, 0, 0), head=(-14, 0, 0),
                    armL=arm((0.16, -0.10, 0.86), elbow=(1, -0.2, 0), point=(0, -0.2, 1), palm=(-1, 0, 0), fist=0.5),
                    armR=grip((0.17, -0.10, 0.86), (0, -1, 0.2), elbow=(1, -0.2, 0)),
                    legL={"at": (0.085, 0.00, 0.085), "toe": (0.15, -0.55, -0.8), "sole": (0, 0.8, -0.55)},
                    legR={"at": (0.085, 0.03, 0.085), "toe": (0.15, -0.55, -0.8), "sole": (0, 0.8, -0.55)})
    tuck = change(crouch, hips=(0, 0.02, 0.365), waist=(34, 0, 0), chest=(20, 0, 0), head=(-6, 0, 0),
                  armL=arm((0.20, -0.20, 0.42), elbow=(0.9, 0.2, -0.4), point=(-0.2, -0.6, -0.7), palm=(-0.8, 0.5, 0), fist=0.6),
                  armR=grip((0.21, -0.20, 0.42), (0.1, -0.3, -1), elbow=(0.9, 0.2, -0.4)),
                  legL=leg((0.09, -0.12, 0.26), knee=(0.3, -1, 0.5), toe=(0.1, -0.8, -0.5), sole=(0, 0.4, -0.9)),
                  legR=leg((0.09, -0.10, 0.25), knee=(0.3, -1, 0.5), toe=(0.1, -0.8, -0.5), sole=(0, 0.4, -0.9)))
    reach = change(tuck, hips=(0, 0.02, 0.360), waist=(18, 0, 0), chest=(10, 0, 0), head=(-14, 0, 0),
                   armL={"at": (0.26, -0.12, 0.60)}, armR={"at": (0.28, 0.02, 0.62)},
                   legL=leg((0.085, -0.10, 0.075), knee=(0.3, -1, 0)), legR=leg((0.10, 0.08, 0.085), knee=(0.4, -1, 0), toe=(0.3, -0.8, -0.5), sole=(0, 0.5, -0.85)))
    # Down on one knee: the left foot flat ahead, the right knee and the left fist on the shelf.
    hero = change(READY, yaw=turn - 22, hips=(0, 0.06, 0.150), waist=(44, 0, 0), chest=(16, -6, 6), neck=(4, 0, 0), head=(6, 0, 0),
                  armL=arm((0.13, -0.20, 0.33), elbow=(0.9, 0.3, 0.3), point=(-0.1, -0.1, -1), palm=(-0.2, 1, 0), fist=1.0),
                  armR=grip((0.33, 0.13, 0.60), (0.6, 0.4, 0.8), palm=(0, -1, 0.3), elbow=(0.5, 1, 0.2)),
                  legL=leg((0.13, -0.08, 0.043), knee=(0.45, -1, 0.4)), legR=leg((0.13, 0.17, 0.070), knee=(0.75, -0.8, -0.8), toe=(0.3, -0.5, -0.9), sole=(0.2, 0.9, -0.4), bend=-40))
    glare = change(hero, hips=(0, 0.06, 0.160), waist=(38, 0, 0), head=(-34, 0, 0), jaw=8)
    # Up on his feet: chest out, fist on the hip, knife to the sky.
    proud = change(READY, yaw=30, hips=(0, 0, 0.350), waist=(-2, 0, 0), chest=(-8, 6, 0), neck=(0, 0, 0), head=(-10, 14, 4), jaw=12,
                   armR=grip((0.20, -0.06, 0.88), (0.12, -0.1, 1), palm=(-0.2, -1, 0.1), elbow=(1, 0.1, 0)),
                   armL=arm((0.16, -0.02, 0.40), elbow=(1, 0.25, 0.1), point=(-0.9, -0.3, -0.4), palm=(-0.3, 0.9, -0.2), fist=0.9),
                   legL=leg((0.15, -0.03, 0.043), knee=(0.4, -1, 0)), legR=leg((0.15, 0.03, 0.043), knee=(0.5, -1, 0), toe=(0.45, -1, 0)))
    up, down = 18, 35
    out = keys(116, (0, READY), (11, crouch), (14, crouch), (up, spring), (up + 5, tuck), (down - 6, tuck), (down, reach), (down + 4, hero), (down + 9, hero),
               (down + 16, glare), (down + 26, glare), (down + 37, proud), (down + 60, proud), (115, READY))
    air = down - up
    for i in range(up, down + 1):
        t = (i - up) / air
        out[i]["lift"] = (0, 0, 4 * 0.21 * t * (1 - t))
        turned = t + 0.045 * math.sin(2 * math.pi * (t - 0.5))            # quickest while he is tucked
        out[i]["spin"] = (-360 * turned if i < down else 0, 0)
    lift(out, down + 27, down + 35, "legL", .02)
    lift(out, down + 27, down + 36, "legR", .03)
    lift(out, 97, 107, "legL", .02)
    lift(out, 101, 112, "legR", .02)
    return out


ACROSS = 0.90               # how far a cartwheel takes him
WHEEL, OVER, UPRIGHT = 60, 12, 40


def wheel():
    """A cartwheel to his left, facing us. Played backwards it is one to his right."""
    T = ACROSS
    big = change(READY, yaw=0, hips=(0, 0, 0.335), waist=(0, 0, 0), chest=(0, 0, 0), neck=(0, 0, 0), head=(-6, 0, 0), jaw=10,
                 armL=arm((0.27, -0.03, 0.80), elbow=(1, 0.3, -0.2), point=(0.4, 0, 1), palm=(0.2, -1, 0), fist=0.1),
                 armR=grip((0.27, -0.03, 0.80), (0.3, -0.2, 1), palm=(-0.3, -1, 0.1), elbow=(1, 0.3, -0.2)),
                 legL=leg((0.15, 0, 0.043), knee=(0.6, -1, 0), toe=(0.5, -1, 0)), legR=leg((0.15, 0, 0.043), knee=(0.6, -1, 0), toe=(0.5, -1, 0)))
    over = change(big, waist=(0, 0, 0), head=(-20, 0, 0),
                  armL={"at": (0.13, -0.03, 0.86), "fist": 0.02}, armR={"at": (0.13, -0.03, 0.86)},
                  legL=leg((0.27, 0, 0.17), knee=(0.7, -1, 0), toe=(0.7, -0.5, -0.6), sole=(-0.6, 0, -0.8)),
                  legR=leg((0.27, 0, 0.17), knee=(0.7, -1, 0), toe=(0.7, -0.5, -0.6), sole=(-0.6, 0, -0.8)))
    a, b = OVER, UPRIGHT
    out = keys(WHEEL, (0, READY), (a - 2, big), (a + 9, over), (b - 9, over), (b + 2, big), (b + 7, big), (WHEEL - 1, READY))
    xs = list(range(WHEEL))
    roll = curve([(a - 3, 0), (a + 4, 45), (a + 9, 105), ((a + b) / 2, 180), (b - 9, 255), (b - 4, 315), (b + 3, 360)], xs)[:, 0]
    x = curve([(a - 4, 0), (a + 4, .15 * T), (a + 8, .31 * T), ((a + b) / 2, .5 * T), (b - 8, .69 * T), (b - 4, .85 * T), (b + 4, T)], xs)[:, 0]
    high = curve([(0, .435), (45, .425), (90, .335), (180, .44), (270, .335), (315, .425), (360, .435)], list(roll))[:, 0]
    floor, down, toes = (0, 0, -1), .034, (.5, -1, 0)

    def held(i, t0, t1, soft=3):
        return min(ease((i - t0 + soft) / soft), ease((t1 + soft - i) / soft))
    for i, p in enumerate(out):
        w = ease(min(i - (a - 5), (b + 5) - i) / 4)
        z = (high[i] - (p["hips"][2] + 0.10)) * w
        p["lift"] = (0, 0, z)
        p["spin"] = (0, float(roll[i]) if a - 3 < i < b + 3 else 0)
        put = {}
        for limb, at, t0, t1, *ways in (("legL", (.15, 0, .043), a - 4, a + 6, toes, floor), ("legR", (-.15, 0, .043), a - 4, a + 1, (-.5, -1, 0), floor),
                                        ("armL", (T / 2 - .11, -.03, down), a + 7, b - 11, (0, -1, 0), floor),
                                        ("armR", (T / 2 + .11, -.03, .138), a + 11, b - 7, floor, (0, -1, 0)),
                                        ("legR", (T - .15, 0, .043), b - 6, b + 4, (-.5, -1, 0), floor), ("legL", (T + .15, 0, .043), b - 1, b + 4, toes, floor)):
            k = held(i, t0, t1)
            if k > 0:
                put[limb] = ((at[0] - float(x[i]), at[1], at[2]), k, *ways)
        p["plant"] = put
    lift(out, 2, 8, "legL", .02)
    lift(out, 4, 10, "legR", .02)
    lift(out, b + 8, b + 14, "legL", .02)
    lift(out, b + 12, b + 18, "legR", .02)
    return out, [float(v) for v in np.diff(x, prepend=0)]


def clips(g):
    c = {"toss": toss(g), "stand_up": stand_up(), "stab": stab(), "cast": cast(), "hold": hold()}
    c["walk"] = [walk_at(i / STEP) for i in range(STEP)]
    c["go"], c["stop"] = go()[0], stop()[0]
    c["off"], c["flip"], c["wheel"] = off()[0], flip(), wheel()[0]
    return c
