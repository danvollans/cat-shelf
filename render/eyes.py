"""Where the cat's eyes are in every picture, worked out from the poses, for flat_look.py.

    blender -b --disable-autoexec --python-exit-code 1 --python render/eyes.py -- riggedcat.blend eyes.json
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BLEND, OUT = [os.path.abspath(a) for a in sys.argv[sys.argv.index("--") + 1:]]
import make_sleek_clips as M, sleek_rig as R, numpy as np, bpy
from mathutils import Vector
cat = R.Sleek(BLEND, os.path.join(HERE, "gait.json"), res=M.RES, samples=1, scale=M.SCALE)
to_arm = cat.arm.matrix_world.inverted() @ cat.mesh.matrix_world
me = cat.mesh.data; look = me.attributes["look"].data; eyes = {-1: [], 1: []}
for p in me.polygons:
    if p.material_index == 1:
        for v in p.vertices:
            l = look[v].vector
            if l.x**2 + l.z**2 < 1.1: eyes[1 if me.vertices[v].co.x > 0 else -1].append((v, l.x, l.z))
B = "DEF-spine.006"; inv = cat.rest[B].inverted(); spec = {}
for s, vs in eyes.items():
    mid = min(vs, key=lambda e: e[1]**2 + e[2]**2)
    c = me.vertices[mid[0]].co.copy(); n = sum((me.vertices[v].normal for v, x, z in vs if x*x+z*z < .3), Vector()).normalized()
    n = Vector((0.45 * s, 0.89, 0.05)).normalized()      # outward: the eyeball itself is hollow
    # directions across and up the eye, on its surface
    f = np.array([[x, z] for _, x, z in vs]); P = np.array([me.vertices[v].co[:] for v, _, _ in vs])
    sol = np.linalg.lstsq(np.c_[f, np.ones(len(f))], P, rcond=None)[0]
    spec[s] = [to_arm @ c, to_arm @ (c + Vector(sol[0])), to_arm @ (c + Vector(sol[1])), to_arm @ (c + n * .1)]
    print(s, len(vs), c, n, sol[:2].round(3).tolist(), file=sys.stderr)
cat.shell = lambda m: None
cam = cat.scene.camera; look_at = (cam.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized(); ci = cam.matrix_world.inverted()
out = {}
for k, v in M.clips(cat).items():
    W = M.RES[0] + (M.WIDE if k == "turn" else 0); ppu = M.RES[0] / M.SCALE
    for i, (p, y) in enumerate(v):
        m = M.solve(cat, p); cat.apply(m, y); T = cat.arm.matrix_world @ m[B] @ inv; e = []
        for s, pts in spec.items():
            w = [T @ q for q in pts]; face = (w[3] - w[0]).normalized().dot(look_at)
            q = [ci @ a for a in w[:3]]; e.append([[round(W/2 + a.x*ppu, 2), round(M.RES[1]/2 - a.y*ppu, 2)] for a in q] + [round(face, 3)])
        out[f"{k}_{i:03d}"] = {"eyes": e, "shut": round(m.get("shut", 0) or 0, 3)}
json.dump(out, open(OUT, "w"))
