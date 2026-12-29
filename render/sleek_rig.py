"""Pose, colour and render the sleek cat ("3D Black and white Cat rigged" by
cherrsie, TurboSquid 2253779, Standard License: use renders, don't share the model).

Same idea as cat_rig.py: rig controls are dropped and every bone is placed from
a small pose. Units: f = forward, h = height above the shelf; the cat is about
8.5 units from nose to rump. Angles are degrees.
"""
import json
import math
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import cat_rig
from cat_rig import D, GROUND, rx

K = 20.0                       # pose units per armature unit
Y0 = 0.4                       # shift so the paws' middle sits at the origin
TAIL_N = 14
FRONT = 3.55                   # where the front paws stand
TURN_LAG = 0.42                # how far the hips trail the head in a turn
CURL_BODY, CURL_MID, CURL_TAIL = 33.0, 0.4, 75.0   # bend of the body per unit, its middle, and of the tail's base
FACE = ("lid", "lip", "brow", "chin", "cheek", "temple", "nose", "jaw", "forehead", "tongue", "teeth")


class Sleek(cat_rig.Cat):
    def __init__(self, path, old_path, res=(720, 560), samples=48, scale=16.0, smooth=2):
        self.gait, self.base = read_gait(old_path), None
        bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
        self.scene = bpy.context.scene
        self.arm, self.mesh = bpy.data.objects["rig"], bpy.data.objects["3"]
        for o in bpy.data.objects:
            if o.type == 'LIGHT' or o.name == "Plane.001":
                o.hide_render = True
        self.prepare(smooth)
        self.paint()
        self.studio(res, samples, scale)

    def prepare(self, smooth):
        arm, mesh, vl = self.arm, self.mesh, bpy.context.view_layer
        arm.animation_data_clear()
        arm.data.animation_data_clear()
        for pb in arm.pose.bones:
            for c in list(pb.constraints):
                pb.constraints.remove(c)
            pb.rotation_mode = 'QUATERNION'
            pb.matrix_basis = Matrix()
        arm.hide_set(False)
        vl.objects.active = arm
        bpy.ops.object.mode_set(mode='EDIT')
        eb = arm.data.edit_bones
        for b in list(eb):
            if not b.use_deform:
                continue
            b.use_connect = False
            b.parent = None
            b.bbone_segments = 1
        # Joints of the tail, base to tip, then a finer chain along them.
        self.tail_pts = [eb["DEF-tail.001"].tail.copy()] + [eb["DEF-tail.%03d" % i].head.copy() for i in (1, 2, 3, 4)]
        fine = [self.along_tail(i / TAIL_N) for i in range(TAIL_N + 1)]
        for i in range(TAIL_N):
            b = eb.new("T%02d" % i)
            b.head, b.tail, b.use_deform = fine[i], fine[i + 1], True
        b = eb.new("BELLY")
        b.head, b.tail, b.use_deform = Vector((0, 0.02, 0.17)), Vector((0, 0.02, 0.13)), True
        bpy.ops.object.mode_set(mode='OBJECT')
        # Smooth the low-poly skin before the bones move it.
        vl.objects.active = mesh
        mesh.hide_set(False)
        bpy.ops.object.select_all(action='DESELECT')
        mesh.select_set(True)
        if mesh.data.has_custom_normals:
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        for name in ("sharp_edge", "crease_edge", "crease_vert"):
            if name in mesh.data.attributes:
                mesh.data.attributes.remove(mesh.data.attributes[name])
        self.single_skin(mesh.data)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        for p in mesh.data.polygons:
            p.use_smooth = True
        m = mesh.modifiers.new("smooth", 'SUBSURF')
        m.levels = m.render_levels = smooth
        bpy.ops.object.modifier_move_to_index(modifier="smooth", index=0)
        bpy.ops.object.modifier_apply(modifier="smooth")
        # Remember where each point was before posing, for streaks and pupils.
        me = mesh.data
        still = me.attributes.new("still", 'FLOAT_VECTOR', 'POINT')
        look = me.attributes.new("look", 'FLOAT_VECTOR', 'POINT')
        for v in me.vertices:
            still.data[v.index].vector = v.co
            side = 0.546 if v.co.x > 0 else -0.546
            look.data[v.index].vector = ((v.co.x - side) / 0.29, 0, (v.co.z - 2.556) / 0.29)
        # A small tongue for licking; the model has none that shows.
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1)
        self.tongue = t = bpy.context.object
        for p in t.data.polygons:
            p.use_smooth = True
        t.parent = arm
        self.mouth = arm.matrix_world.inverted() @ mesh.matrix_world @ Vector((0, 2.22, 1.72))
        # Extra skin over the hindquarters of a sitting cat, see shell().
        def empty(name):
            o = bpy.data.objects.new(name, bpy.data.meshes.new(name))
            self.scene.collection.objects.link(o)
            return o
        self.lump, self.seat = empty("lump"), empty("seat")
        self.lump.hide_render = True
        m = self.lump.modifiers.new("melt", 'REMESH')
        m.mode, m.voxel_size, m.use_smooth_shade = 'VOXEL', 0.07, True
        m = self.lump.modifiers.new("soften", 'SMOOTH')
        m.factor, m.iterations = 0.5, 24
        self.seat.parent = arm
        self.seat.matrix_parent_inverse = Matrix()
        self.seat.matrix_basis = Matrix.Scale(1 / K, 4)
        # Hand the tail's skin over to the finer chain.
        to_arm = arm.matrix_world.inverted() @ mesh.matrix_world
        old = {mesh.vertex_groups["DEF-tail.%03d" % i].index for i in (1, 2, 3, 4)}
        new = [mesh.vertex_groups.new(name="T%02d" % i) for i in range(TAIL_N)]
        for v in mesh.data.vertices:
            w = sum(g.weight for g in v.groups if g.group in old)
            if w <= 0:
                continue
            y = (to_arm @ v.co).y
            u = max(0.0, min(1.0, (y - fine[0].y) / (fine[-1].y - fine[0].y)))
            if u > 0.88:                    # round off the blunt tip
                mid = self.along_tail(u)
                v.co = to_arm.inverted() @ (mid + (to_arm @ v.co - mid) * max(0.04, 1 - ((u - 0.88) / 0.12) ** 2.2))
            t = u * TAIL_N - 0.5
            i = max(0, min(TAIL_N - 1, math.floor(t)))
            k = max(0.0, min(1.0, t - i))
            new[i].add([v.index], w * (1 - k), 'REPLACE')
            if i + 1 < TAIL_N and k > 0:
                new[i + 1].add([v.index], w * k, 'REPLACE')
        for i in (1, 2, 3, 4):
            mesh.vertex_groups.remove(mesh.vertex_groups["DEF-tail.%03d" % i])
        # A soft hold on the underside, so the stomach can be filled out when sitting.
        hold = mesh.vertex_groups.new(name="BELLY")
        limb = {g.index for g in mesh.vertex_groups if any(k in g.name for k in ("thigh", "shin", "arm", "foot", "toe"))}
        for v in mesh.data.vertices:
            q = to_arm @ v.co * K
            f, h = -q.y, q.z
            if not (-3.0 < f < 2.4 and 2.0 < h < 4.9):
                continue
            leg = sum(g.weight for g in v.groups if g.group in limb)
            w = math.exp(-((f + 0.4) / 1.25) ** 2) * max(0, min(1, (4.9 - h) / 1.3)) * (1 - leg) ** 2
            if w < 0.01:
                continue
            for g in v.groups:
                g.weight *= 1 - w
            hold.add([v.index], w, 'REPLACE')
        c = mesh.modifiers.new("relax", 'CORRECTIVE_SMOOTH')
        c.iterations, c.factor, c.smooth_type = 12, 0.6, 'LENGTH_WEIGHTED'
        self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
        self.order = [b.name for b in arm.data.bones if b.use_deform]
        self.h0 = {b.name: b.head_local * K for b in arm.data.bones}
        self.t0 = {b.name: b.tail_local * K for b in arm.data.bones}
        self.fine = [p * K for p in fine]
        self.measure(mesh, to_arm)

    def measure(self, mesh, to_arm):
        """Take the standing cat's own measurements: the trunk, as cross-sections from
        chest to rump, and the thighs and calves. solid() rebuilds the hindquarters
        from these in every pose, so they can tilt and bend but never change size."""
        me = mesh.data
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        to = np.array(Matrix.Scale(K, 4) @ to_arm)
        co = co.reshape(-1, 3) @ to[:3, :3].T + to[:3, 3]
        me.calc_loop_triangles()
        tri = np.empty(len(me.loop_triangles) * 3, np.int32)
        mat = np.empty(len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get("vertices", tri)
        me.loop_triangles.foreach_get("material_index", mat)
        skin = BVHTree.FromPolygons(co.tolist(), tri.reshape(-1, 3)[mat == 0].tolist())

        def rings(back, mids, floors):
            """Cross-sections every 0.2 from the tail to the chest: (forward, points of the ring)."""
            out = []
            for f in np.arange(-3.2, 1.61, 0.2):
                f = max(f, back)
                mid = Vector((0, -f, float(np.interp(f, *mids))))
                floor = float(np.interp(f, *floors))
                ring = []
                for a in np.linspace(0, 2 * math.pi, 48, endpoint=False):
                    d = Vector((math.sin(a), 0, math.cos(a)))
                    hit = skin.ray_cast(mid, d)[3] or 0.3
                    if d.z < 0:
                        hit = min(hit, (mid.z - floor) / -d.z)
                    ring.append(mid + d * min(hit, 1.6))
                ring = np.array(ring)
                out.append((f, (ring + np.roll(ring, 1, 0) + np.roll(ring, -1, 0)) / 3))
            return out

        # Upright, the rump tapers into the tail. On its side it is rounder below the tail.
        self.trunk = rings(-3.2, ((-3.2, -2.8, -2.5, -1.2, 0, 1.6), (4.55, 4.45, 4.2, 4.1, 4.3, 4.35)),
                           ((-3.2, -2.9, -2.5, -1.6, -0.6, 0), (4.35, 4.15, 3.55, 3.5, 3.35, 3.3)))
        self.round = rings(-3.0, ((-3.0, -2.4, -1.2, 0, 1.6), (4.3, 4.15, 4.1, 4.3, 4.35)),
                           ((-3.0, -1.6, -0.6, 0), (3.5, 3.5, 3.35, 3.3)))
        # share: how much of each point of the skin belongs to the rebuilt hindquarters, 0 to 1.
        # gone: where its own shape is not used at all any more, the hips and thighs.
        names = {g.index: g.name for g in mesh.vertex_groups}
        head = lambda n: np.array(self.rest[n].translation * K)
        ramp = lambda v, a, b: max(0.0, min(1.0, (v - a) / (b - a)))
        ease = lambda q: q * q * (3 - 2 * q)
        tail0, tail1 = head("T00"), head("T03")
        self.gone, self.share = np.zeros(len(co)), np.zeros(len(co))
        hide = mesh.vertex_groups.new(name="HIND")
        for v in me.vertices:
            i, c = v.index, co[v.index]
            f = -c[1]
            share = ramp(f, 0.9, 0.2)
            tail = sum(g.weight for g in v.groups if names[g.group][0] == "T" and names[g.group][1:].isdigit())
            if tail > 0.02:
                along = (c - tail0) @ (tail1 - tail0) / ((tail1 - tail0) @ (tail1 - tail0))
                share = min(share, ramp(along, 0.95, 0.4))
            side = ".L" if c[0] > 0 else ".R"
            knee, hock = head("DEF-shin" + side), head("DEF-foot" + side)
            down = (c - knee) @ (hock - knee) / ((hock - knee) @ (hock - knee))
            if f < 1 and c[2] < 3:
                share = min(share, ramp(down, 0.9, 0.5))
            self.share[i] = ease(share)
            self.gone[i] = ease(ramp(f, 0.1, -0.5) * ramp(down, 0.5, 0.25) * (1 - ramp(tail, 0.3, 0.9))) if share >= 1 else 0
            if share >= 1:
                hide.add([i], 1, 'REPLACE')
        self.cut = mesh.modifiers.new("cut", 'MASK')
        self.cut.vertex_group, self.cut.invert_vertex_group = "HIND", True
        self.cut.show_render = self.cut.show_viewport = False

    def solid(self, mats):
        """Points and triangles of the hindquarters: a trunk of fixed rings along the
        spine, with a thigh and a calf of fixed size on each side."""
        V, F, n = [], [], 0

        def add(v, t):
            nonlocal n
            V.append(v)
            F.append(t + n)
            n += len(v)

        names = ["T00", "DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003"]
        at = [-3.1, -2.4, -1.0, 0.3, 1.9]            # the last rings follow the tail, so its root has no step
        go = []
        for b in names:
            m = np.array(Matrix.Scale(K, 4) @ mats[b] @ self.rest[b].inverted() @ Matrix.Scale(1 / K, 4))
            go.append((m[:3, :3], m[:3, 3]))
        rings = []
        side = mats.get("side", 0)                       # 1 when the hips lie on their side
        for (f, ring), (g, soft) in zip(self.trunk, self.round):
            f, ring = f + (g - f) * side, ring + (soft - ring) * side
            w = [float(np.interp(f, at, np.eye(5)[i])) for i in range(5)]
            w[0], w[1] = w[0] * (1 - side), w[1] + w[0] * side
            if mats.get("breath"):                 # asleep: the flanks rise and fall a little
                mid = ring.mean(0)
                ring = mid + (ring - mid) * (1 + mats["breath"] * math.exp(-((f + 0.4) / 1.4) ** 2))
            rings.append(sum(q * (ring @ a.T + b) for q, (a, b) in zip(w, go) if q))
        m, k = len(rings), len(rings[0])
        first, last = rings[0].mean(0), rings[-1].mean(0)
        away = rings[0].mean(0) - rings[3].mean(0)
        away = away / np.linalg.norm(away)
        cap = [first + (rings[0] - first) * s + away * d for s, d in ((0.42, 0.10 + 0.24 * side), (0.78, 0.07 + 0.13 * side))]
        rings = cap + rings
        m = len(rings)
        v = np.vstack(rings + [(rings[0].mean(0) + away * (0.01 + 0.03 * side))[None], last[None]])
        i, j = np.meshgrid(np.arange(m - 1), np.arange(k), indexing="ij")
        a, b = (i * k + j).ravel(), (i * k + (j + 1) % k).ravel()
        t = [np.stack([a, a + k, b + k], 1), np.stack([a, b + k, b], 1)]
        j = np.arange(k)
        t += [np.stack([np.full(k, m * k), j, (j + 1) % k], 1),
              np.stack([np.full(k, m * k + 1), (m - 1) * k + (j + 1) % k, (m - 1) * k + j], 1)]
        add(v, np.vstack(t))

        def rod(a, b, r0, r1, wide, up, down, side=Vector((1, 0, 0))):
            """An egg along a to b, reaching past the ends by up and down; wide is its thickness along side."""
            v, t = ball()
            d = (b - a).normalized()
            a, b = a - d * up, b + d * down
            size = r0 + (r1 - r0) * (v[:, 1] * 0.5 + 0.5)
            v = np.stack([v[:, 0] * size * wide, v[:, 1] * (b - a).length / 2, v[:, 2] * size], 1)
            x = (side - d * side.dot(d)).normalized()
            turn = np.array(Matrix((x, d, x.cross(d))).transposed())
            add(v @ turn.T + np.array((a + b) / 2), t)

        # The root of the tail grows out of the rump.
        rod(mats["DEF-spine"].translation * K, mats["T02"].translation * K, 0.34 + 0.08 * side, 0.16, 1.0, 0.3 - 0.1 * side, 0.05)
        pelvis = Matrix.Scale(K, 4) @ mats["DEF-spine"] @ self.rest["DEF-spine"].inverted() @ Matrix.Scale(1 / K, 4)
        for end, x in ((".L", 0.42), (".R", -0.42)):
            hip, knee, hock = (mats["DEF-%s%s" % (b, end)].translation * K for b in ("thigh", "shin", "foot"))
            # Thigh: an egg from just under the hip to the knee. Calf: tapers toward the ankle.
            out = (mats["DEF-thigh" + end] @ self.rest["DEF-thigh" + end].inverted()).to_3x3() @ Vector((1, 0, 0))
            # In a deep fold it slides toward the belly, so that it never shows above the line of the back.
            root, ahead = (mats[b].translation * K for b in ("DEF-spine", "DEF-spine.002"))
            down = (pelvis.to_3x3() @ Vector((0, 0, -1))).normalized()
            ahead = (ahead - root).normalized()
            down = (down - ahead * down.dot(ahead)).normalized()

            def under(at, least):
                gap = least - (at - root).dot(down)
                return at + down * 0.15 * math.log1p(math.exp(gap / 0.15))

            rod(under(hip, 0.1), under(knee, 0.5), 0.52, 0.74, 0.56, -0.20, 0.40, out)
            rod(knee, knee.lerp(hock, 0.6), 0.52, 0.32, 0.70, 0.30, 0.1, out)
            # The muscle from the seat bone to the calf: the back of the thigh, and what a sitting cat sits on.
            rod(pelvis @ Vector((x, 2.15, 4.0)), knee.lerp(hock, 0.4), 0.50, 0.42, 0.75, 0.15, 0.12, out)
            # The muscle behind the knee, which ties the calf to the thigh.
            rod(under(hip.lerp(knee, 0.5), 0.3), knee.lerp(hock, 0.35), 0.55, 0.42, 0.62, 0.15, 0.15, out)
        return np.vstack(V), np.vstack(F)

    def single_skin(self, me):
        """The file holds the body twice, one skin on top of the other, plus a
        wall down the middle. Both show up as dark specks, so keep one skin."""
        bm = bmesh.new()
        bm.from_mesh(me)
        seen, spare = set(), []
        for f in bm.faces:
            if f.material_index:
                continue
            key = tuple(sorted(tuple(round(x, 3) for x in v.co) for v in f.verts))
            if key in seen or all(abs(v.co.x) < 0.02 for v in f.verts):
                spare.append(f)
            seen.add(key)
        bmesh.ops.delete(bm, geom=spare, context='FACES')
        body = {v for f in bm.faces if not f.material_index for v in f.verts}
        bmesh.ops.remove_doubles(bm, verts=list(body), dist=0.002)
        bm.to_mesh(me)
        bm.free()

    def along_tail(self, t):
        pts = self.tail_pts
        total = sum((b - a).length for a, b in zip(pts, pts[1:]))
        left = t * total
        for a, b in zip(pts, pts[1:]):
            L = (b - a).length
            if left <= L + 1e-9:
                return a.lerp(b, left / L)
            left -= L
        return pts[-1].copy()

    def paint(self):
        """All black, with a short-coat sheen, and green eyes."""
        def new(name):
            m = bpy.data.materials.new(name)
            m.use_nodes = True
            return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]

        coat, nt, b = new("coat")
        b.inputs["Base Color"].default_value = (0.011, 0.010, 0.012, 1)
        b.inputs["Roughness"].default_value = 0.68
        b.inputs["Specular IOR Level"].default_value = 0.22
        b.inputs["Sheen Weight"].default_value = 0.35
        b.inputs["Sheen Roughness"].default_value = 0.35
        b.inputs["Sheen Tint"].default_value = (0.75, 0.72, 0.85, 1)
        # Fine streaks running nose to tail, like a short groomed coat.
        co = nt.nodes.new("ShaderNodeAttribute")
        co.attribute_name = "still"
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (26, 3, 17)
        no = nt.nodes.new("ShaderNodeTexNoise")
        no.inputs["Scale"].default_value = 2.2
        no.inputs["Detail"].default_value = 5
        bu = nt.nodes.new("ShaderNodeBump")
        bu.inputs["Strength"].default_value = 0.07
        bu.inputs["Distance"].default_value = 0.25
        nt.links.new(co.outputs["Vector"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], no.inputs["Vector"])
        nt.links.new(no.outputs["Fac"], bu.inputs["Height"])
        nt.links.new(bu.outputs["Normal"], b.inputs["Normal"])

        eye, nt, b = new("iris")
        b.inputs["Roughness"].default_value = 0.06
        b.inputs["Coat Weight"].default_value = 1.0
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "look"

        def ring(scale, inner, outer):
            """1 inside an ellipse around the middle of the eye, 0 outside."""
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = scale
            ln = nt.nodes.new("ShaderNodeVectorMath")
            ln.operation = 'LENGTH'
            rm = nt.nodes.new("ShaderNodeMapRange")
            rm.inputs["From Min"].default_value, rm.inputs["From Max"].default_value = inner, outer
            rm.inputs["To Min"].default_value, rm.inputs["To Max"].default_value = 1, 0
            nt.links.new(at.outputs["Vector"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], ln.inputs[0])
            nt.links.new(ln.outputs["Value"], rm.inputs["Value"])
            return rm.outputs["Result"]

        def mix(fac, a, c):
            m = nt.nodes.new("ShaderNodeMix")
            m.data_type = 'RGBA'
            nt.links.new(fac, m.inputs["Factor"])
            for k, v in ((6, a), (7, c)):
                if isinstance(v, tuple):
                    m.inputs[k].default_value = v
                else:
                    nt.links.new(v, m.inputs[k])
            return m.outputs[2]

        rim, green, lime, black = (0.01, 0.03, 0.01, 1), (0.05, 0.22, 0.05, 1), (0.30, 0.50, 0.10, 1), (0, 0, 0, 1)
        col = mix(ring((1, 1, 1), 0.80, 0.98), rim, green)
        col = mix(ring((1, 1, 1), 0.30, 0.75), col, lime)
        col = mix(ring((1 / 0.26, 1, 1 / 0.66), 0.88, 1.05), col, black)
        nt.links.new(col, b.inputs["Base Color"])
        nt.links.new(col, b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 0.55
        # A black lid that comes down over the eye: 1 open, -1 shut.
        self.lid = nt.nodes.new("ShaderNodeValue")
        self.lid.outputs[0].default_value = 2
        xyz, over = nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeMath")
        over.operation = 'GREATER_THAN'
        nt.links.new(at.outputs["Vector"], xyz.inputs[0])
        nt.links.new(xyz.outputs["Z"], over.inputs[0])
        nt.links.new(self.lid.outputs[0], over.inputs[1])
        skin = nt.nodes.new("ShaderNodeBsdfPrincipled")
        skin.inputs["Base Color"].default_value = (0.011, 0.010, 0.012, 1)
        skin.inputs["Roughness"].default_value = 0.68
        skin.inputs["Specular IOR Level"].default_value = 0.22
        both = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(over.outputs[0], both.inputs[0])
        nt.links.new(b.outputs[0], both.inputs[1])
        nt.links.new(skin.outputs[0], both.inputs[2])
        nt.links.new(both.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
        pink, _, b = new("tongue")
        b.inputs["Base Color"].default_value = (0.75, 0.22, 0.25, 1)
        b.inputs["Roughness"].default_value = 0.35
        self.tongue.data.materials.append(pink)
        # The rebuilt hindquarters wear the same coat, and fade into the cat's own skin.
        fade = coat.copy()
        nt = fade.node_tree
        show, both = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeMixShader")
        show.attribute_name = "show"
        # Where it is half see-through it must not shade the skin right under it.
        ray, solid, less = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeMix")
        solid.operation, solid.inputs[1].default_value = 'GREATER_THAN', 0.998
        nt.links.new(show.outputs["Fac"], solid.inputs[0])
        nt.links.new(ray.outputs["Is Shadow Ray"], less.inputs[0])
        nt.links.new(show.outputs["Fac"], less.inputs[2])
        nt.links.new(solid.outputs[0], less.inputs[3])
        nt.links.new(less.outputs[0], both.inputs[0])
        nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0], both.inputs[1])
        nt.links.new(nt.nodes["Principled BSDF"].outputs[0], both.inputs[2])
        nt.links.new(both.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
        self.seat.data.materials.append(fade)
        gone, nt2, b2 = new("inner disc, hidden")
        nt2.links.new(nt2.nodes.new("ShaderNodeBsdfTransparent").outputs[0], nt2.nodes["Material Output"].inputs["Surface"])
        for slot, m in zip(self.mesh.material_slots, (coat, eye, gone)):
            slot.material = m

    def studio(self, res, samples, scale):
        cat_rig.studio(self, res, samples, scale)
        self.arm.rotation_mode = 'XYZ'
        self.arm.scale = (K, K, K)
        self.arm.location = (0, Y0, GROUND)
        self.lights = [(o, o.location.copy(), o.data.energy) for o in self.scene.objects if o.name.startswith("area")]

        # Hides whatever a lying cat's folded elbows would push through the shelf.
        bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, GROUND - 0.02))
        self.floor = f = bpy.context.object
        f.is_holdout, f.hide_render = True, True
        f.visible_shadow = f.visible_diffuse = f.visible_glossy = False

    def mirror_light(self, t):
        """Slide the lights over to their mirror image, 0 to 1. The player shows a cat
        facing left as a flipped picture, so a turn has to end in flipped light."""
        for o, at, power in self.lights:
            o.location = (at.x, at.y * (1 - 2 * t), at.z)
            # Halfway, the rim lights meet right behind the back: dim them there.
            o.data.energy = power * (1 - 0.7 * math.sin(math.pi * t)) if at.x > 0 else power

    # -- posing --
    def solve(self, p):
        out, h0, t0, rest = {}, self.h0, self.t0, self.rest

        def place(name, head, rot):
            m = (rot @ rest[name].to_3x3()).to_4x4()
            m.translation = head / K
            out[name] = m

        def carry(name, pivot0, pivot, rot):
            place(name, pivot + rot @ (h0[name] - pivot0), rot)

        def ang(v):
            return math.atan2(v.z, v.y)

        def turn(a0, b0, a, b):
            return rx(ang(b - a) - ang(b0 - a0))

        def P(f, h):
            return Vector((0, -f, h))

        H, C = P(p["pf"], p["ph"]), P(p["cf"], p["ch"])
        rp, rc = rx(-p["pp"] * D), rx(-p["cp"] * D)
        H0, C0 = h0["DEF-spine"], t0["DEF-spine.003"]
        span = (C - H).length
        d0, d1 = rp @ Vector((0, -1, 0.05)) * span, rc @ Vector((0, -1, 0.22)) * span

        def curve(t):
            a, b = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t
            v = H * a + d0 * b + C * (1 - a) + d1 * (t**3 - t**2)
            v.z += p.get("arch", 0) * math.sin(math.pi * t)
            return v

        names = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003"]
        pts = [curve((H0.y - h0[n].y) / (H0.y - C0.y)) for n in names] + [C]
        rots = {}
        for i, n in enumerate(names):
            rots[n] = turn(h0[n], t0[n], pts[i], pts[i + 1])
            place(n, pts[i], rots[n])
        for n in ("DEF-pelvis.L", "DEF-pelvis.R", "DEF-pelvis.C"):
            carry(n, H0, H, rp)
        carry("DEF-belly.C", h0["DEF-spine.002"], pts[2], rots["DEF-spine.002"])
        fill = pts[2] + Vector((0, -p.get("bf", 0), p.get("bh", 0)))
        carry("BELLY", h0["DEF-spine.002"], fill, rots["DEF-spine.002"])
        for n in ("DEF-Breast.C", "DEF-shoulder.L", "DEF-shoulder.R", "DEF-breast.L", "DEF-breast.R"):
            if n in rest:
                carry(n, C0, C, rc)

        # Neck, then the head with every face bone.
        L = (t0["DEF-spine.004"] - C0).length
        neck = C + Vector((0, -math.cos(p["n1"] * D), math.sin(p["n1"] * D))) * L
        place("DEF-spine.004", C, turn(C0, t0["DEF-spine.004"], C, neck))
        rh = (Matrix.Rotation(p.get("hy", 0) * D, 3, 'Z') @ Matrix.Rotation(p.get("hr", 0) * D, 3, 'Y')
              @ rx(-p["hp"] * D))
        N0 = h0["DEF-spine.005"]
        for n in self.order:
            if n in ("DEF-spine.005", "DEF-spine.006") or any(k in n for k in FACE):
                carry(n, N0, neck, rh)
            elif "ear" in n:
                side = ".L" if ".L" in n else ".R"
                e0 = h0["DEF-ear" + side]
                carry(n, e0, neck + rh @ (e0 - N0), rh @ rx(p.get("ear", 0) * D))

        # Tongue: 0 hidden, 1 fully out, tipped down from the mouth.
        lick = p.get("tongue", 0)
        tip = rx(35 * D)
        m = (rh @ tip).to_4x4()
        m.translation = (neck + rh @ (self.mouth * K - N0 + tip @ Vector((0, -0.24 * lick, 0)))) / K
        out["tongue"] = m @ Matrix.Diagonal((0.13 / K, 0.30 / K, 0.045 / K, 1)) if lick > 0.05 else None

        out["shut"] = p.get("shut", 0)
        out["seat"] = p.get("seat", 0)

        # Tail.
        a, pos = p["t0"], H + rp @ (self.fine[0] - H0)
        for i in range(TAIL_N):
            n, r = "T%02d" % i, self.fine[i + 1] - self.fine[i]
            q = i / (TAIL_N - 1)
            if i:
                a += (p["t1"] + p.get("t2", 0) * (2 * q - 1)) / (TAIL_N - 1)
            side = p.get("ts", 0) * D * q**1.4
            d = Vector((math.sin(side), math.cos(a * D) * math.cos(side), math.sin(a * D) * math.cos(side)))
            low = (0.24 - pos.z) * (1 - 0.68 * p.get("glide", 0))     # glide: comes down to the shelf in a soft curve
            if p.get("floor", 1) and d.z * r.length < low:
                d.z = max(-1, min(1, low / r.length))
                flat = Vector((d.x, d.y, 0))
                flat = (flat if flat.length > 1e-3 else Vector((0, 1, 0))).normalized() * math.sqrt(max(0, 1 - d.z**2))
                d = Vector((flat.x, flat.y, d.z))
            place(n, pos, r.normalized().rotation_difference(d).to_matrix())
            pos = pos + d * r.length

        def leg(top, mid, foot, toe, joint, spec, bend, side):
            f, h, lift, pitch = spec
            T, M, F, W = (("DEF-%s.%s" % (n, side)) for n in (top, mid, foot, toe))
            A0, B0, K0, W0 = h0[T], h0[M], h0[F], h0[W]
            ball = Vector((W0.x, -f, h + W0.z))
            hock = ball + rx(-lift * D) @ (K0 - W0)
            l1, l2 = (B0 - A0).length, (K0 - B0).length
            v = Vector((0, *(hock - joint).yz))
            d = max(min(v.length, (l1 + l2) * 0.997), abs(l1 - l2) * 1.01)
            u = v.normalized()
            x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
            y = math.sqrt(max(l1 * l1 - x * x, 0))
            E = joint + u * x + Vector((0, -u.z, u.y)) * bend * y
            if p.get("lie", 0):
                E.z = max(E.z, 0.75 * p["lie"] + E.z * (1 - p["lie"]))
            K2 = E + Vector((0, *(hock - E).yz)).normalized() * l2
            ball = K2 + (ball - hock)
            J = joint.copy()
            J.x, E.x, K2.x, ball.x = A0.x, B0.x, K0.x, W0.x
            for n, a0, b0, a1, b1 in ((T, A0, B0, J, E), (M, B0, K0, E, K2), (F, K0, W0, K2, ball)):
                r = turn(a0, b0, a1, b1)
                place(n, a1, r)
                half = n + ".001" if n + ".001" in rest else n[:-2] + "." + side + ".001"
                place(half, a1.lerp(b1, (h0[half] - a0).length / (b0 - a0).length), r)
            rt = rx(-pitch * D)
            pre = "r_" if top == "thigh" else "f_"
            for n in self.order:
                if n.startswith("DEF-" + pre) and n.endswith("." + side):
                    carry(n, W0, ball, rt)

        hip = H + rp @ (h0["DEF-thigh.L"] - H0)
        sho = C + rc @ (h0["DEF-upper_arm.L"] - C0)
        leg("thigh", "shin", "foot", "r_toe", hip, p["HL"], -1, "L")
        leg("thigh", "shin", "foot", "r_toe", hip, p["HR"], -1, "R")
        leg("upper_arm", "forearm", "hand", "f_toe", sho, p["FL"], 1, "L")
        leg("upper_arm", "forearm", "hand", "f_toe", sho, p["FR"], 1, "R")
        # Muscle: thicken the haunches and rump, which the fold of a sitting leg thins out.
        for key, bones in (("haunch", ("DEF-thigh.L", "DEF-thigh.R", "DEF-thigh.L.001", "DEF-thigh.R.001")),
                           ("rump", ("DEF-spine", "DEF-pelvis.L", "DEF-pelvis.R", "DEF-pelvis.C"))):
            k = p.get(key, 0) + 1
            for n in bones:
                if k != 1 and n in out:
                    out[n] = out[n] @ Matrix.Diagonal((k, 1, k, 1))
        missing = [n for n in self.order if n not in out and not n.startswith("DEF-tail")]
        if missing and not getattr(self, "warned", False):
            self.warned = True
            print("bones left at rest:", missing, file=sys.stderr)
        for n in self.order:
            out.setdefault(n, rest[n])
        return out

    def solve_turn(self, p, t, total, plants):
        """Walk round a tight half circle. t runs 0..1; total is the angle turned.

        The straight pose p is bent along the spine: each part of the body has its
        own heading, the head first and the tail last. Paws stand still on the
        shelf between steps; plants gives, for each paw, (t0, t1, f) stances.
        """
        side_x = {leg: self.h0[b].x for leg, b in (("HL", "DEF-r_toe.L"), ("HR", "DEF-r_toe.R"),
                                                    ("FL", "DEF-f_toe.L"), ("FR", "DEF-f_toe.R"))}

        def heading(f, t):
            u = t * (1 + TURN_LAG) - TURN_LAG * (5.5 - max(-7.5, min(5.5, f))) / 8.5
            u = max(0, min(1, u))
            return total * D * u * u * (3 - 2 * u)

        ground = lambda f, t, x=0.0: self.ground(lambda q: heading(q, t), f, x)
        spin = lambda a: Matrix.Rotation(-a, 3, 'Z')

        p, paws = dict(p), {}
        roots = {"H": "DEF-thigh.", "F": "DEF-upper_arm."}
        first = self.solve(p)
        for leg, stances in plants.items():
            for i, (t0, t1, f) in enumerate(stances):
                spot = lambda s: (ground(s[2], s[3], side_x[leg]), heading(s[2], s[3]))
                at = lambda s: (s[0], s[1], s[2], 0 if s[0] <= 0 else 1 if s[1] >= 1 else (s[0] + s[1]) / 2)
                if t <= t1 or i == len(stances) - 1:
                    here, a, up = *spot(at(stances[i])), 0
                    if t < t0:                             # in the air, coming from the last spot
                        prev = at(stances[i - 1])
                        q = (t - prev[1]) / (t0 - prev[1])
                        up = math.sin(math.pi * q)
                        q = q * q * (3 - 2 * q)
                        was, b = spot(prev)
                        here, a = was.lerp(here, q), b + (a - b) * q
                    break
            j = first[roots[leg[0]] + leg[1]].translation * K
            phi = heading(-j.y, t)
            local = spin(-phi) @ (here - ground(-j.y, t))
            f, dx = -j.y - local.y, local.x - side_x[leg]
            tall = j.z
            _, _, lift, pitch = p[leg]
            p[leg] = (f, 0.55 * up - (math.hypot(tall, dx) - tall), lift - 10 * up, pitch - 25 * up)
            paws[leg] = (phi, dx, a - phi, tall)
        return self.bend(self.solve(p), first, lambda q: heading(q, t), paws)

    @staticmethod
    def ground(heading, f, x=0.0):
        """Where a point of the straight cat goes once the spine is bent, seen from above."""
        v, n = Vector((0, 0, 0)), max(12, int(abs(f) * 4))
        for i in range(n):
            a = heading(f * (i + 0.5) / n)
            v += Vector((-math.sin(a), -math.cos(a), 0)) * (f / n)
        a = heading(f)
        return v + Vector((math.cos(a), -math.sin(a), 0)) * x

    def bend(self, flat, first, heading, paws):
        """Bend a straight, solved pose sideways. heading(f) is the direction, in
        radians, of the body at f; paws holds (heading, sideways reach, twist, height)."""
        roots = {"H": "DEF-thigh.", "F": "DEF-upper_arm."}
        spin = lambda a: Matrix.Rotation(-a, 3, 'Z')
        ground = lambda f, x=0.0: self.ground(heading, f, x)

        def move(m, pivot, a, to):
            """Turn a bone about a point of the straight cat and carry that point along."""
            r = (spin(a) @ m.to_3x3()).to_4x4()
            r.translation = (to + spin(a) @ (m.translation * K - pivot)) / K
            return r

        def bent(pt):
            g = ground(-pt.y, pt.x)
            return Vector((g.x, g.y, pt.z))

        out = dict(flat)
        h0, t0b, rest = self.h0, self.t0, self.rest
        neck = flat["DEF-spine.005"].translation * K
        neck_to, neck_a = bent(neck), heading(-neck.y)
        chain = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-spine.004"] + \
                ["T%02d" % i for i in range(TAIL_N)]
        for n in self.order:
            if n.startswith("DEF-tail"):
                continue
            m = flat[n]
            head = m.translation * K
            L = (t0b[n] - h0[n]).length
            leg = next((k for k, b in (("H", "thigh shin foot r_"), ("F", "upper_arm forearm hand f_"))
                        if any(n.startswith("DEF-" + w) for w in b.split())), None)
            if n in chain:
                tail = head + (m.to_3x3() @ Vector((0, 1, 0))) * L
                a0, a1 = bent(head), bent(tail)
                flat0, flat1 = Vector((*(tail - head).xy, 0)), Vector((*(a1 - a0).xy, 0))
                if flat0.length > 0.05 * L and flat1.length > 1e-4:
                    a = flat0.normalized().to_2d().angle_signed(flat1.normalized().to_2d())
                else:
                    a = heading(-head.y)
                out[n] = move(m, head, a, a0)
            elif leg:
                key = leg + ("L" if ".L" in n else "R")
                phi, dx, twist, tall = paws[key]
                j = first[roots[leg] + key[1]].translation * K
                m = m.copy()
                if "toe" in n or "f_" in n[:6] or "r_" in n[:6]:
                    ball = flat["DEF-%s_toe.%s" % ("r" if leg == "H" else "f", key[1])].translation * K
                    r = (spin(twist) @ m.to_3x3()).to_4x4()
                    r.translation = (ball + spin(twist) @ (m.translation * K - ball)) / K
                    m = r
                lean = Matrix.Rotation(-math.atan2(dx, tall), 3, 'Y')
                r = (lean @ m.to_3x3()).to_4x4()
                r.translation = (j + lean @ (m.translation * K - j)) / K
                g = ground(-j.y)
                out[n] = move(r, Vector((0, j.y, j.z)), phi, Vector((g.x, g.y, j.z)))
            elif n.startswith("DEF-pelvis") or n in ("DEF-belly.C", "BELLY", "DEF-Breast.C") or \
                    n.startswith(("DEF-shoulder", "DEF-breast")):
                out[n] = move(m, head, heading(-head.y), bent(head))
            else:
                out[n] = move(m, neck, neck_a, neck_to)
        return out

    def solve_curl(self, p):
        """Lying down, bent into a ring toward the viewer. curl runs 0 to 1.

        roll tips the hips onto their side, in degrees: the belly and the hind legs
        turn to the viewer and lie on the shelf, while the chest stays upright."""
        k = p["curl"]
        rump = CURL_BODY * (-3 - CURL_MID)

        def heading(f):
            if f > -3:
                return k * D * CURL_BODY * (min(f, 3.6) - CURL_MID)
            back = -3 - f                                  # the tail bends sharply, then runs along the front
            return k * D * (rump - CURL_TAIL * (1 - math.exp(-back / 1.3)) - 9.0 * back)

        flat = self.solve(p)
        if p.get("roll", 0) > 0.01:
            flat = self.roll(p, flat)
        paws = {}
        for leg, b in (("H", "DEF-thigh."), ("F", "DEF-upper_arm.")):
            for side in "LR":
                j = flat[b + side].translation * K
                paws[leg + side] = (heading(-j.y), 0, 0, max(j.z, 0.5))
        out = self.bend(flat, flat, heading, paws)
        out["flat"], out["breath"] = True, p.get("breath", 0)
        return out

    def roll(self, p, flat):
        """Tip the hips of a straight cat onto their side, less and less toward the chest."""
        a = p["roll"] * D
        # As they tip over, the hind legs have room to unfold: they no longer stand on the shelf.
        room = (p["ph"] - 0.55 * math.sin(a)) / max(math.cos(a), 0.05) - p["ph"]
        room = max(-0.5, min(p.get("legs", 1.0), room))
        legs = self.solve(dict(p, ph=p["ph"] + room, lie=0))
        out = dict(flat)

        def tip(names, share, pivot, source=flat, drop=0.0):
            r = Matrix.Rotation(a * share, 3, 'Y')
            for n in names:
                at = source[n].translation * K - Vector((0, 0, drop))
                mid = Vector((0, at.y, pivot))
                m = (r @ source[n].to_3x3()).to_4x4()
                m.translation = (mid + r @ (at - mid)) / K
                out[n] = m

        out["side"] = min(1, p["roll"] / 60)
        z = lambda n: flat[n].translation.z * K
        for n, share in (("DEF-spine", 1), ("DEF-spine.001", 0.82), ("DEF-spine.002", 0.42)):
            tip([n], share, z(n))
        tip(["DEF-pelvis.L", "DEF-pelvis.R", "DEF-pelvis.C"], 1, z("DEF-spine"))
        tip(["DEF-belly.C", "BELLY"], 0.42, z("DEF-spine.002"))
        tip([n for n in self.order if n.startswith(("DEF-thigh", "DEF-shin", "DEF-foot", "DEF-r_"))],
            1, z("DEF-spine"), legs, room)
        # The upper leg does not float over the lower one: it sinks at the hip until it rests on it.
        hip = out["DEF-thigh.R"].translation * K
        apart = (hip - out["DEF-thigh.L"].translation * K).length
        sink = Matrix.Rotation(-math.asin(min(0.7, p.get("rest", 0.8) * apart * math.sin(a) / (p["ph"] + room))), 3, 'Y')
        for n in self.order:
            if n.startswith(("DEF-thigh", "DEF-shin", "DEF-foot", "DEF-r_")) and ".R" in n:
                m = (sink @ out[n].to_3x3()).to_4x4()
                m.translation = (hip + sink @ (out[n].translation * K - hip)) / K
                out[n] = m
        return out

    def apply(self, mats, yaw=15.0):
        for n in self.order:
            self.arm.pose.bones[n].matrix_basis = self.rest[n].inverted() @ mats[n]
        t = mats.get("tongue")
        self.tongue.hide_render = t is None
        if t is not None:
            self.tongue.matrix_parent_inverse = Matrix()
            self.tongue.matrix_basis = t
        self.arm.rotation_euler = (0, 0, -yaw * D)
        # A sitting cat turns to the room on its front paws, so these keep still.
        if self.base is None:
            self.base = self.arm.location.copy()
        paw = Vector((0, -FRONT / K * self.arm.scale.y, 0))
        shift = Matrix.Rotation(-15 * D, 3, 'Z') @ paw - Matrix.Rotation(-yaw * D, 3, 'Z') @ paw
        self.arm.location = self.base + (shift if yaw != 15.0 else Vector((0, 0, 0)))
        bpy.context.view_layer.update()
        self.floor.hide_render = not mats.get("flat")
        shut = mats.get("shut", 0)
        self.lid.outputs[0].default_value = 2 if shut < 0.02 else 1 - 2.1 * shut
        self.shell(mats)

    def haunches(self, mats):
        """Show the hindquarters made by solid(), joined to the cat's own skin at the waist."""
        self.seat.hide_render = False
        dg = bpy.context.evaluated_depsgraph_get()
        ob = self.mesh.evaluated_get(dg)
        me = ob.to_mesh()
        me.calc_loop_triangles()
        old = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", old)
        to = np.array(Matrix.Scale(K, 4) @ self.arm.matrix_world.inverted() @ ob.matrix_world)
        old = old.reshape(-1, 3) @ to[:3, :3].T + to[:3, 3]
        tri = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", tri)
        tri = tri.reshape(-1, 3)
        ob.to_mesh_clear()
        me = self.mesh.data
        mat = np.empty(len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get("material_index", mat)
        # Sink the replaced skin into the solid body, so that everything melts into one closed skin.
        V, F = self.solid(mats)
        mids = np.array(self.ring_mids(mats))
        bones = [np.array([(mats["DEF-%s%s" % (b, e)].translation * K)[:] for b in ("thigh", "shin")]) for e in (".L", ".R")]
        core = np.vstack([mids] + [a + (b - a) * np.linspace(0.1, 1, 8)[:, None] for a, b in bones])
        axis = KDTree(len(core))
        for i, c in enumerate(core):
            axis.insert(c, i)
        axis.balance()
        sunk = old.copy()
        for i in np.nonzero(self.gone > 0)[0]:
            q = self.gone[i] * mats["seat"]
            sunk[i] += (np.array(axis.find(old[i])[0]) - old[i]) * 0.75 * q
        body = tri[mat == 0]
        rebuild(self.lump.data, np.vstack([sunk, V]), np.vstack([body, F + len(sunk)]))
        self.lump.modifiers["melt"].voxel_size = 0.06
        self.lump.modifiers["soften"].iterations = 20
        self.lump.data.update()
        ob = self.lump.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ob.to_mesh()
        me.calc_loop_triangles()
        co, no = np.empty(len(me.vertices) * 3, np.float32), np.empty(len(me.vertices) * 3, np.float32)
        new = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.vertices.foreach_get("co", co)
        me.vertices.foreach_get("normal", no)
        me.loop_triangles.foreach_get("vertices", new)
        ob.to_mesh_clear()
        co, no, new = co.reshape(-1, 3), no.reshape(-1, 3), new.reshape(-1, 3)
        # How solid each point is, from the nearest points it was made of.
        own = np.nonzero(self.gone < 0.5)[0]
        ring = np.repeat([0.0, 0.0] + [1 - np.interp(f, (0.2, 0.9), (0, 1)) for f, _ in self.trunk], 48)
        ring[:96] = 1
        value = np.concatenate([self.share[own], ring * ring * (3 - 2 * ring), np.ones(len(V) - len(ring))])
        made = KDTree(len(value))
        for i, c in enumerate(np.vstack([old[own], V])):
            made.insert(c, i)
        made.balance()
        skin = BVHTree.FromPolygons(old.tolist(), body.tolist())
        w = np.zeros(len(co))
        for i, c in enumerate(co):
            found = made.find_n(c, 5)
            k = [1 / (d + 0.02) for _, _, d in found]
            w[i] = sum(value[j] * q for (_, j, _), q in zip(found, k)) / sum(k)
        for i in np.nonzero((w > 0.002) & (w < 0.998))[0]:      # lie just over the cat's own skin where the two fade
            at, normal, _, _ = skin.find_nearest(co[i])
            co[i] = np.array(at + normal * 0.012) * (1 - w[i]) + (co[i] + no[i] * 0.03) * w[i]
        full = w >= 0.998
        co[full] += no[full] * 0.03
        co[:, 2] = np.maximum(co[:, 2], 0.04)
        me = self.seat.data
        rebuild(me, co, new[(w > 0.002)[new].any(1)])
        (me.attributes.get("show") or me.attributes.new("show", 'FLOAT', 'POINT')).data.foreach_set("value", w.astype(np.float32))
        self.cut.show_render = self.cut.show_viewport = True

    def ring_mids(self, mats):
        names, at = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003"], [-2.2, -1.0, 0.3, 1.9]
        out = []
        for f, ring in self.trunk:
            c, total = Vector(ring.mean(0) / K), Vector((0, 0, 0))
            for i, b in enumerate(names):
                q = float(np.interp(f, at, np.eye(4)[i]))
                if q:
                    total += (mats[b] @ self.rest[b].inverted() @ c) * q
            out.append(total * K)
        return out

    def shell(self, mats):
        """Sitting and lying cats wear the solid hindquarters; the others their own skin."""
        self.cut.show_render = self.cut.show_viewport = False
        self.seat.hide_render = True
        if mats.get("seat"):
            bpy.context.view_layer.update()
            self.haunches(mats)


def ball(rings=20, around=32):
    """A unit sphere as points and triangles."""
    a = np.linspace(0, np.pi, rings + 1)[:, None]
    b = np.linspace(0, 2 * np.pi, around, endpoint=False)[None]
    v = np.stack([np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a) * np.ones_like(b)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(rings), np.arange(around), indexing="ij")
    p, q = (i * around + j).ravel(), (i * around + (j + 1) % around).ravel()
    return v, np.vstack([np.stack([p, p + around, q + around], 1), np.stack([p, q + around, q], 1)])


def rebuild(me, v, tri):
    me.clear_geometry()
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", np.asarray(v, np.float32).ravel())
    me.loops.add(tri.size)
    me.loops.foreach_set("vertex_index", np.asarray(tri, np.int32).ravel())
    me.polygons.add(len(tri))
    me.polygons.foreach_set("loop_start", np.arange(0, tri.size, 3, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(tri), bool))
    me.update(calc_edges=True)


def read_gait(path):
    """The furry cat's hand-made walk as paw paths, to reuse on this cat.
    Reads them from that cat's .blend, or from the saved copy, gait.json."""
    if path.endswith(".json"):
        with open(path) as f:
            return json.load(f)
    bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
    s, a = bpy.context.scene, bpy.data.objects["Armature"]
    bones = {"HL": ("Foot_Back_L", "Foot_Back_L2"), "HR": ("Foot_Back_R", "Foot_Back_L2.002"),
             "FL": ("Foot_front_L2", "Foot_front_L"), "FR": ("Foot_front_L2.002", "Foot_front_R")}
    frames = []
    for f in list(range(1, 29)) * 2:
        s.frame_set(f)
        pb = a.pose.bones
        row = {"hip": (-pb["Hip"].head.y, pb["Hip"].head.z - GROUND),
               "chest": (-pb["Spine.004"].tail.y, pb["Spine.004"].tail.z - GROUND)}
        for k, (foot, paw) in bones.items():
            w, r = pb[paw].head, a.data.bones[paw].head_local
            up = pb[foot].head - w
            q = (pb[paw].matrix @ a.data.bones[paw].matrix_local.inverted()).to_euler()
            row[k] = (-w.y, w.z - r.z, math.degrees(math.atan2(up.y, up.z)), -math.degrees(q.x))
        frames.append(row)
    return frames[28:]


# -- key poses ---------------------------------------------------------------
STAND = dict(pf=-2.75, ph=4.45, pp=0, cf=3.0, ch=5.05, cp=0, arch=0.0,
             n1=52, hp=0, t0=-38, t1=110, t2=20,
             HL=(-3.1, 0, 0, 0), HR=(-3.7, 0, 0, 0), FL=(3.35, 0, 0, 0), FR=(3.75, 0, 0, 0))
SIT = dict(STAND, pf=-0.75, ph=0.98, pp=52, cf=2.75, ch=5.1, cp=30, arch=0.12,
           n1=70, hp=0, t0=-20, t1=0, t2=0, HL=(1.0, 0, 82, 0), HR=(0.7, 0, 82, 0), seat=1)
CROUCH = dict(STAND, pf=-2.4, ph=3.0, pp=-3, cf=2.9, ch=3.65, cp=2, arch=0.25,
              n1=30, hp=2, t0=-30, t1=35, t2=0,
              HL=(-1.8, 0, 42, 0), HR=(-2.3, 0, 42, 0), FL=(3.7, 0, 0, 0), FR=(4.1, 0, 0, 0))
LEAP = dict(STAND, pf=-2.8, ph=4.6, pp=4, cf=3.1, ch=5.0, cp=0, arch=0.0, floor=0,
            n1=28, hp=4, t0=6, t1=-14, t2=0,
            HL=(-7.0, 2.2, -68, -140), HR=(-6.6, 1.8, -68, -140), FL=(6.1, 3.9, 40, 0), FR=(5.8, 3.4, 40, 0))
TUCK = dict(STAND, pf=-2.6, ph=4.7, pp=0, cf=3.0, ch=4.9, cp=-4, arch=0.35, floor=0,
            n1=34, hp=0, t0=0, t1=35, t2=0,
            HL=(-3.0, 1.4, 5, -40), HR=(-3.5, 1.2, 5, -40), FL=(5.0, 2.2, 30, -20), FR=(4.7, 1.9, 30, -20))
REACH = dict(STAND, pf=-2.4, ph=5.0, pp=-8, cf=2.9, ch=4.7, cp=-12, arch=0.2, floor=0,
             n1=42, hp=0, t0=15, t1=65, t2=0,
             HL=(-2.5, 1.2, 12, -20), HR=(-3.0, 1.0, 12, -20), FL=(4.0, 0.25, 8, -5), FR=(3.7, 0.1, 8, -5))
LANDED = dict(STAND, pf=-2.4, ph=3.75, pp=-6, cf=2.75, ch=3.25, cp=-6, arch=0.25,
              n1=38, hp=0, t0=0, t1=75, t2=0,
              HL=(-2.2, 0, 26, 0), HR=(-2.7, 0, 26, 0), FL=(3.7, 0, 0, 0), FR=(4.0, 0, 0, 0))
STRETCH = dict(STAND, pf=-2.7, ph=4.85, pp=-14, cf=2.9, ch=2.75, cp=-22, arch=-0.35,
               n1=40, hp=4, t0=48, t1=215, t2=60,
               HL=(-2.9, 0, 0, 0), HR=(-3.5, 0, 0, 0), FL=(5.6, 0, 62, 0), FR=(5.9, 0, 62, 0))
LICK = dict(SIT, cf=2.85, ch=4.85, cp=18, arch=0.35, n1=44, hp=-46, hr=0, ts=70,
            FR=(4.85, 3.1, 60, 25), tongue=1)
# Curled up asleep. curl bends the body into a ring.
CURL = dict(STAND, pf=-2.0, ph=1.15, pp=4, cf=1.9, ch=1.7, cp=-8, arch=0.3, curl=1, seat=1, roll=80, legs=1.0, glide=1, shut=1, lie=1,
            n1=-14, hp=-22, hy=-30, hr=14, t0=-20, t1=0, t2=0, ts=0,
            HL=(-1.0, 0, 60, 0), HR=(-1.3, 0, 60, 0), FL=(2.4, 0.22, 78, 0), FR=(2.7, 0.22, 78, 0))
SQUASH = 0.80                  # this cat's legs are shorter than the furry cat's


def walk_poses(cat, reach=SQUASH):
    """One walk loop; reach scales the length of the steps."""
    g = cat.gait
    mean = lambda k, i: sum(r[k][i] for r in g) / len(g)
    mid = {k: (min(r[k][0] for r in g) + max(r[k][0] for r in g)) / 2 for k in ("HL", "HR", "FL", "FR")}
    low = {k: min(r[k][1] for r in g) for k in mid}
    rest_up = {"H": 5, "F": 41}          # lean of this cat's own foot bones, from upright
    out = []
    for i, r in enumerate(g):
        a = 2 * math.pi * i / len(g)
        p = dict(STAND, pf=-2.75 + 0.5 * (r["hip"][0] - mean("hip", 0)), ph=4.35 + 0.6 * (r["hip"][1] - mean("hip", 1)),
                 cf=3.0, ch=4.75 + 0.06 * math.sin(2 * a + 1), n1=40, hp=-2,
                 t0=22, t1=62, t2=30, ts=12 * math.sin(a))
        for k in mid:
            f, h, up, pitch = r[k]
            base = -3.35 if k[0] == "H" else 3.45
            lift = up - (0 if k[0] == "H" else rest_up["F"] - 30)
            p[k] = (base + reach * (f - mid[k]), (0.3 + 0.625 * reach) * max(0, h - low[k] - 0.05), lift, pitch)
        out.append(p)
    return out
