"""A round woven basket for the cat to hide in. Sizes are in pose units, like the cat's."""
import math

import bpy
from mathutils import Vector

TALL, WIDE = 3.35, 2.45                 # height, and half the width at its widest


def radius(z):
    """The side of the basket: narrow foot, round belly, slightly drawn in at the rim."""
    t = max(0.0, min(1.0, z / TALL))
    return 1.92 + 0.95 * t - 0.52 * t * t


def tube(V, F, points, r, sides=8, closed=True):
    """A round strand along points."""
    n, base = len(points), len(V)
    for i, p in enumerate(points):
        a, b = points[(i - 1) % n], points[(i + 1) % n]
        if not closed:
            a, b = points[max(0, i - 1)], points[min(n - 1, i + 1)]
        d = (b - a).normalized()
        out = Vector((p.x, p.y, 0)).normalized()
        out = (out - d * out.dot(d)).normalized()
        up = d.cross(out)
        for k in range(sides):
            c = 2 * math.pi * k / sides
            V.append(p + (out * math.cos(c) + up * math.sin(c)) * r)
    for i in range(n if closed else n - 1):
        for k in range(sides):
            j, q = (i + 1) % n, (k + 1) % sides
            F.append((base + i * sides + k, base + i * sides + q, base + j * sides + q, base + j * sides + k))


def mesh(name, V, F):
    me = bpy.data.meshes.new(name)
    me.from_pydata([v[:] for v in V], [], F)
    me.polygons.foreach_set("use_smooth", [True] * len(F))
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def build(rows=11, stakes=26):
    """Returns (weave, rim, inside): three objects whose origin is the middle of the basket's foot."""
    step = (TALL - 0.30) / rows
    r = step * 0.54
    V, F = [], []
    around = stakes * 8
    for k in range(rows):
        z = 0.16 + (k + 0.5) * step
        points = []
        for i in range(around):
            a = 2 * math.pi * i / around
            q = radius(z) + 0.55 * r * math.sin(a * stakes / 2 + math.pi * k)
            points.append(Vector((q * math.cos(a), q * math.sin(a), z)))
        tube(V, F, points, r)
    weave = mesh("weave", V, F)
    V, F = [], []
    for z, thick, turns in ((TALL - 0.10, 0.17, 34), (0.13, 0.14, 30)):        # a twisted edge, top and bottom
        for phase in (0, math.pi):
            points = []
            for i in range(turns * 8):
                a = 2 * math.pi * i / (turns * 8)
                q = radius(z) + 0.5 * thick * math.cos(a * turns / 2 * 2 + phase)
                points.append(Vector((q * math.cos(a), q * math.sin(a), z + 0.6 * thick * math.sin(a * turns + phase))))
            tube(V, F, points, thick * 0.72)
    rim = mesh("rim", V, F)
    V, F = [], []
    n, m = 64, 10                       # a dark lining, so that nothing shows through
    for i in range(m + 1):
        z = 0.05 + (TALL - 0.15) * i / m
        for j in range(n):
            a = 2 * math.pi * j / n
            V.append(Vector(((radius(z) - r * 0.5) * math.cos(a), (radius(z) - r * 0.5) * math.sin(a), z)))
    for i in range(m):
        for j in range(n):
            k = (j + 1) % n
            F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
    F.append(tuple(range(n)))
    return weave, rim, mesh("lining", V, F)
