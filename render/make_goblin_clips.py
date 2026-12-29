"""Render every picture of the goblin.

    python make_goblin_clips.py MODEL.fbx TEXTURE_DIR OUT [--part i/n] [--only a,b] [--draft]
"""
import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goblin_rig as G
import goblin_clips as C

RES, WIDE = (720, 660), 1.44            # picture size, and how many units its width covers


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("textures")
    ap.add_argument("out")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--only")
    ap.add_argument("--draft", action="store_true")
    a = ap.parse_args(argv)
    part, parts = map(int, a.part.split("/"))
    res = tuple(v // 2 for v in RES) if a.draft else RES
    g = G.Goblin(os.path.abspath(a.model), os.path.abspath(a.textures), res=res, samples=12 if a.draft else 32, scale=WIDE)
    if parts > 1:
        g.scene.render.threads_mode = 'FIXED'
        g.scene.render.threads = max(1, (os.cpu_count() or 4) // parts)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    clips = C.clips(g)
    ppu = res[0] / WIDE
    floor = res[1] / 2 + 0.52 * math.cos(math.radians(4)) * ppu       # the row of the shelf's surface
    glow = {}
    for k, poses in clips.items():
        for i, p in enumerate(poses):
            if p["glow"][0] > 0.01:
                g.pose(p)
                at = g.glow[1]
                down = math.radians(4)
                up = (at[2] - 0.52) * math.cos(down) + at[1] * math.sin(down)
                glow[f"{k}_{i:03d}"] = [res[0] / 2 + at[0] * ppu, res[1] / 2 - up * ppu, g.glow[0]]
    if part == 0:
        with open(os.path.join(out, "clips.json"), "w") as f:
            json.dump({"kind": "goblin", "fps": C.FPS, "size": res, "units_per_px": 1 / ppu, "body": 0.84, "stride": C.STRIDE,
                       "go": C.go()[1], "stop": C.stop()[1], "off": C.off()[1], "wheel": C.wheel()[1], "anchor": [res[0] / 2, floor], "glow": glow,
                       "clips": {k: len(v) for k, v in clips.items()}}, f)
    only = a.only.split(",") if a.only else clips
    jobs = [(k, i, p) for k, v in clips.items() if k in only for i, p in enumerate(v)]
    for k, i, p in jobs[part::parts]:
        path = os.path.join(out, f"{k}_{i:03d}.png")
        if not os.path.exists(path):
            g.pose(p)
            g.render(path)
            print("done", k, i, flush=True)
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
