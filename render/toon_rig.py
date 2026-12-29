"""The cartoon cat: the same body and movements as cat_rig.py, with a big round head,
large eyes and tall ears, drawn in two flat tones with black outlines."""
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for d in (HERE, os.path.join(HERE, "..", "render")):
    sys.path.insert(0, d)
import cat_rig as R
from cat_rig import D, K, rx

BODY, SHADE, LINE = (28, 50, 60), (11, 23, 28), (3, 6, 8)       # screen colours, 0 to 255
EAR, EAR_SHADE, NOSE, TONGUE = (92, 86, 116), (62, 58, 84), (122, 84, 82), (198, 92, 106)
WHISKERS, FACE = LINE, "face"
if R.WHITE:                                 # for --look inverted
    BODY, SHADE, LINE = (243, 244, 248), (178, 186, 206), (22, 24, 32)
    EAR, EAR_SHADE, NOSE = (240, 172, 184), (206, 138, 154), (232, 132, 146)
    WHISKERS, FACE = (150, 154, 166), "face_white"
HEAD = Vector((0, -3.95, 6.30))             # middle of the head in the standing pose, in pose units
NECK_CUT, NECK_R = Vector((0, -2.45, 4.95)), (0.62, 0.66)       # where the new neck starts, and its half width and height at the head
SIZE = Vector((1.50, 1.36, 1.24))           # half its width, depth and height
EYE_AT, EYE_R = (34.0, 6.0), 0.60           # degrees to the side and up; radius
MOUTH_AT, MOUTH_R = (0.0, -27.0), 0.80
OUTLINE = 0.055
FRAME_BACK = 1.4                            # the picture's middle is this far behind the cat's


def flat_colour(c):
    return tuple(((v / 255 + 0.055) / 1.055) ** 2.4 if v > 10 else v / 255 / 12.92 for v in c) + (1,)


class Toon(R.Cat):
    def prepare(self):
        super().prepare()
        self.simplify()
        g = self.mesh.vertex_groups.new(name="nape")
        for i, q in self.nape:
            g.add([i], q, 'REPLACE')
        m = self.mesh.modifiers.new("nape", 'SMOOTH')              # no folds, however the neck bends
        m.factor, m.iterations, m.vertex_group = 0.5, 30, "nape"
        self.build_head()
        self.mouth = (HEAD + self.skull(self.way(0, -30))) / K

    # -- shape --
    def simplify(self):
        """Take off the real head, claws and whiskers, and smooth and slim the body."""
        me = self.mesh.data
        names = {g.index: g.name for g in self.mesh.vertex_groups}
        head = {i for i, n in names.items() if self.part.get(n) == "head"}
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        w = bm.verts.layers.deform.active
        seen, gone = set(), []
        for v in bm.verts:
            if v.index in seen:
                continue
            todo, piece = [v], []
            seen.add(v.index)
            while todo:
                a = todo.pop()
                piece.append(a)
                for e in a.link_edges:
                    o = e.other_vert(a)
                    if o.index not in seen:
                        seen.add(o.index)
                        todo.append(o)
            if len(piece) < 20000:
                gone += piece
            else:
                gone += [a for a in piece if sum(q for i, q in a[w].items() if i in head) > 0.6]
        bmesh.ops.delete(bm, geom=gone, context='VERTS')
        # The open end of the neck goes to the middle of the new head.
        bm.verts.ensure_lookup_table()
        for v in bm.verts:
            if v.is_boundary:
                v.co = HEAD / K
        toes = {i for i, n in names.items() if "Toe" in n or "Claw" in n or "Paw" in n}
        # Smooth away the muscles; the paws a little less, so that they keep their shape.
        co = np.array([v.co[:] for v in bm.verts])
        ends = np.array([(e.verts[0].index, e.verts[1].index) for e in bm.edges])
        count = np.bincount(ends.ravel(), minlength=len(co))[:, None]
        soft = np.array([0.25 if sum(q for i, q in v[w].items() if i in toes) > 0.5 else 1.0 for v in bm.verts])[:, None]
        soft[[v.index for v in bm.verts if v.is_boundary]] = 0
        for k in range(120):
            s = np.zeros_like(co)
            np.add.at(s, ends[:, 0], co[ends[:, 1]])
            np.add.at(s, ends[:, 1], co[ends[:, 0]])
            co += (s / count - co) * soft * (0.55 if k % 2 == 0 else -0.52)      # smooths without shrinking
        part = {i: self.part.get(n, "") for i, n in names.items()}
        for v, c in zip(bm.verts, co):
            share = {}
            for i, q in v[w].items():
                share[part[i]] = share.get(part[i], 0) + q
            y, z = c[1] * K, c[2] * K
            trunk = share.get("spine", 0) + share.get("hips", 0) + share.get("chest", 0)
            neck = share.get("neck", 0) + share.get("head", 0)
            mid = float(np.interp(y, (-3.4, -1.9, 0, 4.2), (5.55, 4.75, 4.35, 4.75)))
            thin = 1 - 0.14 * trunk - 0.30 * neck
            z = mid + (z - mid) * thin
            x = c[0] * thin
            tail = share.get("tail", 0)
            if tail > 0.05:                        # an even, round tail
                u = max(0.0, min(1.0, (y - 4.85) / 6.3))
                grow = 1 + tail * (1.10 / (1 - 0.38 * u ** 1.3) - 1)
                x, z = x * grow, self.fine[0].z + (z - self.fine[0].z) * grow
            v.co = (x, c[1], z / K)
        self.build_neck(bm, w)
        bm.to_mesh(me)
        bm.free()

    def build_neck(self, bm, w):
        """Swap what is left of the real throat for a plain smooth neck that ends inside the head."""
        ids = {g.name: g.index for g in self.mesh.vertex_groups}
        at, way = NECK_CUT / K, (HEAD - NECK_CUT).normalized()
        cut = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=at, plane_no=way, clear_outer=True)
        ring = [v for v in cut["geom_cut"] if isinstance(v, bmesh.types.BMVert)]
        # Put the cut's points in order around the neck.
        loop, left = [ring[0]], set(ring[1:])
        while left:
            near = [e.other_vert(loop[-1]) for e in loop[-1].link_edges if e.is_boundary]
            step = next((o for o in near if o in left), None)
            if step is None:
                break
            loop.append(step)
            left.discard(step)
        mid = sum((v.co for v in loop), Vector()) / len(loop)
        goal, side = HEAD / K, Vector((1, 0, 0))
        up = way.cross(side)
        if up.z < 0:
            up.negate()
        was = [dict(v[w].items()) for v in loop]
        rows, last = 14, loop
        for k in range(1, rows + 1):
            t = k / rows
            ease = t * t * (3 - 2 * t)
            row = []
            for v, old in zip(loop, was):
                d = v.co - mid
                a = math.atan2(d.dot(up), d.dot(side))
                end = goal + (side * math.cos(a) * NECK_R[0] + up * math.sin(a) * NECK_R[1]) / K
                n = bm.verts.new(v.co.lerp(end, t) + (end - v.co - (goal - mid)) * (ease - t))
                share = {i: q * (1 - ease) for i, q in old.items()}
                for name, q in (("neck3", ease * (1 - t)), ("head", ease * t)):
                    share[ids[name]] = share.get(ids[name], 0) + q
                for i, q in share.items():
                    n[w][i] = q
                row.append(n)
            m = len(loop)
            for j in range(m):
                bm.faces.new((last[j], last[(j + 1) % m], row[(j + 1) % m], row[j])).smooth = True
            last = row
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        # Blend the joint, both its shape and which bones it follows.
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()
        zone = []
        for v in bm.verts:
            far = (v.co - at).dot(way) * K
            if v.co.z * K > 2.2 and far > -1.7:
                zone.append((v, min(1, (far + 1.7) / 1.1)))
        stay = set(last)
        zone = [(v, q) for v, q in zone if v not in stay]
        for _ in range(60):
            new = [(v, v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges), 0.5 * q)) for v, q in zone]
            for v, c in new:
                v.co = c
        names = sorted({i for v, _ in zone for i in v[w].keys()})
        W = np.zeros((len(bm.verts), len(names)))
        for v in bm.verts:
            for i, q in v[w].items():
                if i in names:
                    W[v.index, names.index(i)] = q
        ends = np.array([(e.verts[0].index, e.verts[1].index) for e in bm.edges])
        count = np.bincount(ends.ravel(), minlength=len(W))[:, None]
        hold = np.zeros((len(W), 1))
        for v, q in zone:
            hold[v.index] = 0.5 * q
        for _ in range(60):
            s = np.zeros_like(W)
            np.add.at(s, ends[:, 0], W[ends[:, 1]])
            np.add.at(s, ends[:, 1], W[ends[:, 0]])
            W += (s / count - W) * hold
        for v, _ in zone:
            for i, q in zip(names, W[v.index]):
                if q > 1e-4:
                    v[w][i] = q
                elif i in v[w]:
                    del v[w][i]
        self.nape = [(v.index, q) for v, q in zone]

    def build_head(self):
        """A round head with ears, nose and whiskers, and flat patches for the eyes and mouth."""
        V, F, M, W = [], [], [], []

        def add(points, faces, mat, bone):
            n = len(V)
            V.extend(Vector(p) / K for p in points)
            F.extend(tuple(i + n for i in f) for f in faces)
            M.extend([mat] * len(faces))
            W.extend([bone] * len(points))

        def ball(mid, size, mat, bone, rings=40, around=64, shape=None):
            pts, faces = [], []
            for i in range(rings + 1):
                a = math.pi * i / rings
                for j in range(around):
                    b = 2 * math.pi * j / around
                    d = Vector((math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)))
                    pts.append(mid + (shape(d) if shape else Vector(d * s for d, s in zip(d, size))))
            for i in range(rings):
                for j in range(around):
                    k = (j + 1) % around
                    faces.append((i * around + j, (i + 1) * around + j, (i + 1) * around + k, i * around + k))
            add(pts, faces, mat, bone)

        # Whiskers: three thin lines on each cheek.
        for side in (1, -1):
            for up, rise in ((-15, 0.30), (-21, 0.0), (-27, -0.28)):
                a = HEAD + self.skull(self.way(side * 58, up)) * 0.98
                b = a + Vector((side * 1.15, 0.42, rise))
                self.line(add, a, b, 0.03, 0)
        self.whiskers = self.object("whiskers", V, F, W)
        for q in (V, F, M, W):
            q.clear()
        ball(HEAD, SIZE, 0, "head", shape=self.skull)
        nose = HEAD + self.skull(self.way(0, -9)) * 1.0
        ball(nose, (0.15, 0.10, 0.10), 2, "head", 12, 20)
        for side, bone in ((1, "lEar"), (-1, "rEar")):
            self.ear(add, side, bone)
        self.tufts(add)
        ob = self.object("head", V, F, W)
        for p, m in zip(ob.data.polygons, M):
            p.material_index = m
        self.head = ob

        V, F, M, W = [], [], [], []
        uv = []
        for k, (side, up, r) in enumerate(((EYE_AT[0], EYE_AT[1], EYE_R), (-EYE_AT[0], EYE_AT[1], EYE_R), (*MOUTH_AT, MOUTH_R))):
            n = 30
            mid = self.skull(self.way(side, up))
            out = self.way(side, up)
            right = Vector((0, 0, 1)).cross(out).normalized()
            over = out.cross(right)
            pts = []
            for i in range(n + 1):
                for j in range(n + 1):
                    x, y = 2 * j / n - 1, 2 * i / n - 1
                    flat = mid + (right * x + over * y) * r
                    d = Vector(q / s for q, s in zip(flat, SIZE)).normalized()
                    pts.append(HEAD + self.skull(d) + out * (0.035 if k < 2 else 0.02))
                    uv.append((0.5 + 0.5 * x, 0.5 + 0.5 * y))
            add(pts, [(i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j + 1, (i + 1) * (n + 1) + j)
                      for i in range(n) for j in range(n)], 0 if k < 2 else 1, "head")
        ob = self.object("face", V, F, W)
        for p, m in zip(ob.data.polygons, M):
            p.material_index = m
        layer = ob.data.uv_layers.new(name="uv")
        for lp in ob.data.loops:
            layer.data[lp.index].uv = uv[lp.vertex_index]
        self.face = ob

    @staticmethod
    def way(side, up):
        """The direction so many degrees to the side of straight ahead, and up."""
        s, u = side * D, up * D
        return Vector((math.sin(s) * math.cos(u), -math.cos(s) * math.cos(u), math.sin(u)))

    @staticmethod
    def skull(d):
        """Where the head's surface is in direction d: an egg with a small muzzle."""
        p = Vector(q * s for q, s in zip(d, SIZE))
        low = max(0, -d.z)
        p.x *= 1 + 0.10 * low * (1 - low)          # fuller cheeks
        near = (d - Toon.way(0, -20)).length
        p.y -= 0.17 * math.exp(-(near / 0.42) ** 2)
        return p

    def ear(self, add, side, bone):
        root = HEAD + Vector((side * 0.86, 0.10, 0.72))
        up = Vector((side * 0.36, 0.10, 1)).normalized()
        front = Vector((side * 0.42, -1, 0))
        front = (front - up * front.dot(up)).normalized()
        across = up.cross(front).normalized() * side
        tall, n, m = 2.35, 24, 24

        def half(t):
            return 0.66 * (1 - t) ** 0.62 * (1 + 0.42 * t) + 0.012

        def lean(t):                                # the outer edge is rounder than the inner one
            return across * side * 0.0 + Vector((side * 0.10 * math.sin(math.pi * t), 0, 0))
        pts, faces = [], []
        for i in range(n + 1):
            t = i / n
            for j in range(m):
                a = 2 * math.pi * j / m
                x, y = math.cos(a), math.sin(a)
                depth = (0.34 if y < 0 else 0.10) * (1 - t) ** 0.8 + 0.01      # y > 0 is the open front
                pts.append(root + up * (tall * t) + lean(t) + across * (x * half(t)) + front * (y * depth))
        for i in range(n):
            for j in range(m):
                k = (j + 1) % m
                faces.append((i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j))
        faces.append(tuple(range(m))[::-1])
        faces.append(tuple(n * m + j for j in range(m)))
        add(pts, faces, 0, bone)
        # The inside of the ear, a flat purple leaf just in front.
        pts, faces = [], []
        for i in range(n + 1):
            t = 0.03 + 0.85 * i / n
            for j in range(9):
                x = j / 4 - 1
                bulge = 0.10 * (1 - t) ** 0.8 * math.sqrt(max(0, 1 - (0.76 * x) ** 2)) + 0.045
                pts.append(root + up * (tall * t) + lean(t) + across * (x * 0.76 * half(t)) + front * bulge)
        for i in range(n):
            for j in range(8):
                a = i * 9 + j
                faces.append((a, a + 1, a + 10, a + 9))
        add(pts, faces, 1, bone)

    @staticmethod
    def line(add, a, b, r, mat):
        d = (b - a).normalized()
        u = d.orthogonal().normalized()
        w = d.cross(u)
        pts, faces, n = [], [], 8
        for i in range(n + 1):
            t = i / n
            mid = a.lerp(b, t) + Vector((0, 0, -0.10 * t * t))
            for j in range(6):
                c = 2 * math.pi * j / 6
                pts.append(mid + (u * math.cos(c) + w * math.sin(c)) * r * (1 - 0.6 * t))
        for i in range(n):
            for j in range(6):
                k = (j + 1) % 6
                faces.append((i * 6 + j, i * 6 + k, (i + 1) * 6 + k, (i + 1) * 6 + j))
        add(pts, faces, mat, "head")

    def tufts(self, add):
        """Small spikes of fur: at the ears, on the chest and at the end of the tail."""
        def spike(at, way, long, wide, bone):
            way = way.normalized()
            u = way.orthogonal().normalized()
            w = way.cross(u)
            n = 10
            ring = [at + (u * math.cos(2 * math.pi * j / n) + w * math.sin(2 * math.pi * j / n)) * wide for j in range(n)]
            add(ring + [at + way * long], [(j, (j + 1) % n, n) for j in range(n)], 0, bone)

        for side, bone in ((1, "lEar"), (-1, "rEar")):
            for k in range(3):
                spike(HEAD + Vector((side * (0.50 + 0.17 * k), -0.52 + 0.05 * k, 0.94 - 0.10 * k)),
                      Vector((side * (0.45 - 0.05 * k), -0.35, 1)), 0.42 - 0.05 * k, 0.09, bone)
        end = self.t0[R.TAIL[-1]]
        for k in range(6):
            a = 2 * math.pi * k / 6
            spike(end + Vector((math.cos(a) * 0.12, -0.16, math.sin(a) * 0.12)),
                  Vector((math.cos(a) * 0.35, 1, math.sin(a) * 0.35)), 0.42 + 0.08 * (k % 2), 0.10, R.TAIL[-1])

    def object(self, name, V, F, W):
        me = bpy.data.meshes.new(name)
        me.from_pydata([v[:] for v in V], [], F)
        me.polygons.foreach_set("use_smooth", [True] * len(F))
        ob = bpy.data.objects.new(name, me)
        self.scene.collection.objects.link(ob)
        for n in sorted(set(W)):
            ob.vertex_groups.new(name=n).add([i for i, b in enumerate(W) if b == n], 1, 'REPLACE')
        ob.parent = self.arm
        ob.matrix_parent_inverse = Matrix()
        ob.modifiers.new("bones", 'ARMATURE').object = self.arm
        return ob

    # -- colour --
    def paint(self):
        self.suns = []

        def material(name):
            m = bpy.data.materials.new(name)
            m.use_nodes = True
            t = m.node_tree
            t.nodes.clear()
            return m, t, t.nodes.new("ShaderNodeOutputMaterial")

        def plain(name, colour):
            m, t, out = material(name)
            e = t.nodes.new("ShaderNodeEmission")
            e.inputs[0].default_value = flat_colour(colour)
            t.links.new(e.outputs[0], out.inputs[0])
            return m

        def two_tone(name, light, dark, edge):
            """The light colour where the surface faces the light, the dark one elsewhere."""
            m, t, out = material(name)
            g, dot = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeVectorMath")
            dot.operation = 'DOT_PRODUCT'
            t.links.new(g.outputs["Normal"], dot.inputs[0])
            self.suns.append(dot.inputs[1])
            cut, mix, e = t.nodes.new("ShaderNodeMath"), t.nodes.new("ShaderNodeMix"), t.nodes.new("ShaderNodeEmission")
            cut.operation, cut.inputs[1].default_value = 'GREATER_THAN', edge
            mix.data_type = 'RGBA'
            mix.inputs[6].default_value, mix.inputs[7].default_value = flat_colour(dark), flat_colour(light)
            t.links.new(dot.outputs["Value"], cut.inputs[0])
            t.links.new(cut.outputs[0], mix.inputs[0])
            t.links.new(mix.outputs[2], e.inputs[0])
            t.links.new(e.outputs[0], out.inputs[0])
            return m

        def ink():
            """The outline: a slightly larger black copy that only shows its far side."""
            m, t, out = material("ink")
            g, mix = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeMixShader")
            e = t.nodes.new("ShaderNodeEmission")
            e.inputs[0].default_value = flat_colour(LINE)
            t.links.new(g.outputs["Backfacing"], mix.inputs[0])
            t.links.new(e.outputs[0], mix.inputs[1])
            t.links.new(t.nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[2])
            t.links.new(mix.outputs[0], out.inputs[0])
            return m

        def picture(name, files):
            m, t, out = material(name)
            im, mix, e = t.nodes.new("ShaderNodeTexImage"), t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeEmission")
            im.extension = 'CLIP'
            pics = [bpy.data.images.load(os.path.join(HERE, FACE, f)) for f in files]
            im.image = pics[0]
            t.links.new(im.outputs["Color"], e.inputs[0])
            t.links.new(im.outputs["Alpha"], mix.inputs[0])
            t.links.new(t.nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
            t.links.new(e.outputs[0], mix.inputs[2])
            t.links.new(mix.outputs[0], out.inputs[0])
            return m, im, pics

        self.two_tone, self.ink = two_tone, ink
        coat, line = two_tone("coat", BODY, SHADE, -0.02), ink()
        me = self.mesh.data
        me.materials.clear()
        for m in (coat, line):
            me.materials.append(m)
        me.polygons.foreach_set("material_index", [0] * len(me.polygons))
        eye, self.eye_node, self.eyes = picture("eyes", [f"eye_{i}.png" for i in range(5)])
        mouth, self.mouth_node, self.mouths = picture("mouth", [f"mouth_{i}.png" for i in range(4)])
        for m in (coat, plain("ear", EAR), plain("nose", NOSE), line):
            self.head.data.materials.append(m)
        self.whiskers.data.materials.append(plain("whiskers", WHISKERS))
        for m in (eye, mouth):
            self.face.data.materials.append(m)
        self.tongue.data.materials.append(plain("tongue", TONGUE))
        for ob in (self.mesh, self.head):
            hull = ob.modifiers.new("ink", 'SOLIDIFY')
            hull.thickness, hull.offset = OUTLINE / K, 1
            hull.use_flip_normals, hull.use_rim = True, False
            hull.material_offset = hull.material_offset_rim = 9
        self.lid = bpy.data.materials.new("unused")
        self.lid.use_nodes = True
        self.lid = self.lid.node_tree.nodes.new("ShaderNodeValue")

    def body(self):
        return [self.mesh, self.head, self.face, self.whiskers]

    def paint_basket(self):
        for ob, light, dark in zip(self.basket, ((176, 122, 66), (150, 98, 50), (62, 40, 24)), ((128, 82, 42), (108, 66, 32), (62, 40, 24))):
            ob.data.materials.append(self.two_tone(ob.name, light, dark, 0.30 if ob.name == "weave" else 0.0))
            if ob.name != "lining":
                ob.data.materials.append(self.ink())
                hull = ob.modifiers.new("ink", 'SOLIDIFY')
                hull.thickness, hull.offset = OUTLINE * 0.8, 1
                hull.use_flip_normals, hull.use_rim = True, False
                hull.material_offset = hull.material_offset_rim = 9

    def studio(self, res, samples, scale):
        super().studio(res, samples, scale)
        for o, _, _ in self.lights:
            o.hide_render = True
        c = self.scene.cycles
        c.use_denoising = False
        c.max_bounces, c.transparent_max_bounces = 0, 24
        self.scene.render.film_transparent = True
        self.scene.camera.location.y += FRAME_BACK - 2.0           # the big head needs more room in front

    def mirror_light(self, t, dim=0.7):
        self.turned = t

    # -- posing --
    def solve(self, p):
        out = super().solve(self.fit(p))
        out["shut"], out["smile"] = p.get("shut", 0), p.get("smile", 0)
        return out

    def fit(self, p):
        """Small changes to the poses that a big head needs."""
        p = dict(p)
        if p.get("tongue") is not None and p["hp"] < -20:          # washing: the paw comes up to the mouth
            f, h, lift, pitch = p["FR"]
            q = min(1, max(0, (-p["hp"] - 20) / 26))
            p["FR"] = (f + 0.85 * q, h + 0.25 * q, lift, pitch)
        if p.get("splay"):                                         # scratching: the paws show beside the wider head
            p["splay"] *= 1.75
        return p

    def apply(self, mats, yaw=15.0):
        super().apply(mats, yaw)
        light = Vector((-0.55, -0.42 * (1 - 2 * getattr(self, "turned", 0)), 0.72)).normalized()
        for s in self.suns:
            s.default_value = light
        shut, smile = mats.get("shut", 0), mats.get("smile", 0)
        self.eye_node.image = self.eyes[min(4, int(round(shut * 4)))]
        self.mouth_node.image = self.mouths[min(3, int(round(smile * 3)))]


def clips(cat, plain=None):
    """The cat's clips, with a smile, a few blinks and more room for the head."""
    import make_clips as M
    c = (plain or M.clips)(cat)
    ease, track = M.ease, M.track

    def blink(i, *at):
        return max(max(0, 1 - abs(i - a) / 2.5) for a in at)

    for name, blinks in (("stand", (9,)), ("sit", (15, 57, 88)), ("yarn", (12, 72, 128)), ("lick", (62, 78))):
        for i, (p, _) in enumerate(c[name]):
            p["shut"] = max(p.get("shut", 0), blink(i, *blinks))
    for i, (p, _) in enumerate(c["sit"]):
        p["smile"] = track(i, (0, 0), (22, 0), (27, 1), (46, 1), (52, 0), (95, 0))
    for i, (p, _) in enumerate(c["yarn"]):
        p["smile"] = track(i, (0, 0), (68, 0), (73, 0.8), (84, 0.8), (89, 0), (164, 0), (168, 0.6), (171, 0.6), (175, 0))
    return c
