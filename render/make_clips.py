"""Render every cat clip: python make_clips.py cat.blend OUT_DIR [worker] [workers]

Clips face right. The player mirrors them for the other direction.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cat_rig as R

FPS = 24
YAW, SIT_YAW = 15.0, 45.0
STRIDE = 7.1                      # model units covered by one walk loop
RES, SCALE = (720, 560), 16.0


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


def clips(cat):
    S, stand = R.STAND, cat.solve(R.STAND)
    c = {}
    c["walk"] = [(m, YAW) for m in cat.walk]
    c["start"] = [(cat.blend(stand, cat.walk[0], ease(i / 8)), YAW) for i in range(8)]

    # Standing still for a moment: breathing and a slow tail.
    stay = []
    for i in range(24):
        a = 2 * math.pi * i / 24
        stay.append((cat.solve(dict(S, ch=S["ch"] + 0.03 * math.sin(a), ts=14 * math.sin(a))), YAW))
    c["stand"] = stay

    half = dict(R.SIT, pf=-2.1, ph=3.3, pp=26, cf=0.7, ch=4.4, cp=20, arch=0.2, n1=58, n2=54,
                HL=(-1.3, 0, 26, 0), HR=(-1.6, 0, 26, 0))
    down = keys(22, (0, S), (10, half), (21, R.SIT))
    c["sit_down"] = [(cat.solve(p), YAW + (SIT_YAW - YAW) * ease(i / 21)) for i, p in enumerate(down)]

    # Sitting: looks at the room, looks along the shelf, flicks an ear, sways its tail.
    idle, n = [], 96
    for i in range(n):
        a = 2 * math.pi * i / n
        p = dict(R.SIT)
        p["ch"] += 0.045 * math.sin(3 * a)
        p["hy"] = track(i, (0, 0), (10, 0), (20, -42), (52, -42), (62, 26), (82, 26), (95, 0))
        p["hr"] = track(i, (0, 0), (24, 0), (32, 9), (46, 9), (54, 0), (95, 0))
        p["hp"] += track(i, (0, 0), (60, 0), (68, 12), (80, 12), (92, 0), (95, 0))
        p["ear"] = track(i, (0, 0), (36, 0), (38, 24), (41, 0), (43, 18), (46, 0), (95, 0))
        p["ts"] = 38 * math.sin(2 * a)
        p["t2"] = 25 * math.sin(2 * a + 1)
        idle.append((cat.solve(p), SIT_YAW))
    c["sit"] = idle

    # Half a turn, up to facing the room. The player mirrors it to finish.
    turn = []
    for i in range(11):
        t = i / 10
        p = dict(S)
        lift = math.sin(math.pi * t * 2)
        for leg, side in (("FL", 1), ("FR", -1), ("HL", -1), ("HR", 1)):
            f, h, a, b = p[leg]
            up = max(0, lift * side)
            p[leg] = (f, 0.55 * up, a - 12 * up, b - 20 * up)
        p["hy"] = -28 * math.sin(math.pi * t)
        turn.append((cat.solve(p), YAW + (90 - YAW) * ease(t)))
    c["turn"] = turn

    crouch = keys(26, (0, S), (12, R.CROUCH), (25, R.CROUCH))
    for i, p in enumerate(crouch):                 # the wiggle before the jump
        w = max(0, min(1, (i - 10) / 4)) * math.sin((i - 10) * 1.15)
        p["ph"] += 0.09 * w
        p["pf"] += 0.10 * w
        p["ts"] = 22 * w
        p["hp"] += 10 * ease(min(i / 12, 1))
    c["crouch"] = [(cat.solve(p), YAW) for p in crouch]

    # Push-off: hind paws stay planted while the body drives up and forward.
    push = dict(R.LEAP, pf=-1.7, ph=4.4, pp=32, cf=1.9, ch=7.0, cp=34, n1=48, n2=44, hp=20,
                HL=(-2.0, 0, -28, -30), HR=(-2.3, 0, -28, -30), FL=(4.3, 5.2, 60, 0), FR=(4.0, 4.7, 60, 0))
    last = dict(crouch[-1])
    c["launch"] = [(cat.solve(p), YAW) for p in keys(6, (0, last), (5, push))]
    fly = keys(16, (0, push), (4, R.LEAP), (9, R.TUCK), (15, R.REACH))
    c["fly"] = [(cat.solve(p), YAW) for p in fly]
    c["land"] = [(cat.solve(p), YAW) for p in keys(14, (0, R.REACH), (4, R.LANDED), (13, S))]
    return c


def main():
    blend, out = sys.argv[1], sys.argv[2]
    worker, workers = (int(v) for v in sys.argv[3:5]) if len(sys.argv) > 4 else (0, 1)
    only = sys.argv[5].split(",") if len(sys.argv) > 5 else None
    quick = os.environ.get("QUICK")
    res = (RES[0] // 3, RES[1] // 3) if quick else RES
    cat = R.Cat(blend, res=res, samples=6 if quick else 28, scale=SCALE)
    cat.scene.render.threads_mode = 'FIXED'
    cat.scene.render.threads = max(1, (os.cpu_count() or 4) // workers + (1 if workers > 1 else 0))
    os.makedirs(out, exist_ok=True)
    c = clips(cat)
    if worker == 0:
        ppu = RES[0] / SCALE
        el = math.radians(3)
        # Where the shelf surface under the middle of the cat lands in the frame.
        drop = (1.55 - R.GROUND) * math.cos(el) * ppu
        json.dump({"fps": FPS, "size": RES, "units_per_px": 1 / ppu, "stride": STRIDE,
                   "body": 8.5, "anchor": [RES[0] / 2 + 2.0 * ppu, RES[1] / 2 + drop],
                   "clips": {k: len(v) for k, v in c.items()}},
                  open(os.path.join(out, "clips.json"), "w"), indent=1)
    jobs = [(k, i, m, y) for k, v in c.items() for i, (m, y) in enumerate(v)]
    if only:
        jobs = [j for j in jobs if j[0] in only]
    for k, i, m, y in jobs[worker::workers]:
        path = os.path.join(out, f"{k}_{i:03d}.png")
        if os.path.exists(path):
            continue
        cat.apply(m, y)
        cat.render(path)
        print("done", k, i, flush=True)


if __name__ == "__main__":
    main()
