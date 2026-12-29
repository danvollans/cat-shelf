"""Pose, colour and render the new cat (Cat1.blend, a bought model: use renders,
don't share the model).

Every bone is placed directly from a small set of numbers, a "pose", so that
poses can blend into one another. Units: f = forward, h = height above the shelf. Angles are degrees.
"""
import math
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

import basket

D = math.pi / 180
GROUND = -2.76                 # height of the shelf's surface in the scene
K = 22.5                       # pose units per metre of the model
Y0 = 0.4                       # shift so the paws' middle sits at the origin
TAIL_N = 18
AHEAD = 0.22                   # the body stands this much further forward over its paws
FRONT = 3.25                   # where the front paws stand
TURN_LAG = 0.42                # how far the hips trail the head in a turn
CURL_BODY, CURL_MID, CURL_TAIL = 33.0, 0.4, 75.0   # bend of the body per unit, its middle, and of the tail's base
EYE, IRIS, OUT = (0.01456, -0.2028, 0.2466), 0.0106, 0.40   # middle of an eyeball, size of its iris, and how far it looks outward
HIND = ("Thigh", "Shin", "RearFoot", "RearPaw")
FORE = ("Shldr", "ForeArm", "FrontFoot", "FrontPaw")
SPINE = ("abdomen", "abdomen2", "abdomen3", "chest", "chest2")
NECK = ("neck", "neck2", "neck3")
TAIL = ["tail"] + ["tail%d" % i for i in range(2, TAIL_N + 1)]


def rx(a):
    return Matrix.Rotation(a, 3, 'X')


def studio(self, res, samples, scale):
    """Lights, camera and render settings."""
    s = self.scene
    s.world = bpy.data.worlds.new("w")
    s.world.color = (0.62, 0.61, 0.64) if WHITE else (0.16, 0.15, 0.18)
    self.target = bpy.data.objects.new("aim", None)
    self.target.location = (0, 0, 1)
    s.collection.objects.link(self.target)

    def area(loc, energy, size, colour):
        d = bpy.data.lights.new("area", 'AREA')
        d.energy, d.size, d.color = energy, size, colour
        o = bpy.data.objects.new("area", d)
        o.location = loc
        s.collection.objects.link(o)
        c = o.constraints.new('TRACK_TO')
        c.target, c.track_axis, c.up_axis = self.target, 'TRACK_NEGATIVE_Z', 'UP_Y'

    area((-16, -8, 13), 5200, 7, (1.0, 0.96, 0.92))     # key, over the viewer's shoulder
    area((9, -9, 13), 6500, 5, (0.88, 0.86, 1.0))       # rim from behind, lilac like the wall
    area((9, 11, 10), 5200, 5, (0.88, 0.86, 1.0))
    cam = s.camera
    cam.animation_data_clear()
    cam.constraints.clear()
    cam.data.type, cam.data.ortho_scale = 'ORTHO', scale
    cam.data.shift_x = cam.data.shift_y = 0
    el = 3 * D
    aim = Vector((0, 2.0, 1.55))      # two units behind the middle: room for the hind legs
    cam.location = aim + Vector((-40 * math.cos(el), 0, 40 * math.sin(el)))
    cam.rotation_euler = (math.pi / 2 - el, 0, -math.pi / 2)
    r = s.render
    r.engine = 'CYCLES'
    s.cycles.samples, s.cycles.use_denoising = samples, True
    s.cycles.max_bounces = 6
    r.use_persistent_data = True
    r.film_transparent = True
    r.resolution_x, r.resolution_y, r.resolution_percentage = res[0], res[1], 100
    r.use_compositing = r.use_sequencer = False
    if hasattr(r.image_settings, "media_type"):       # Blender 5
        r.image_settings.media_type = 'IMAGE'
    r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGBA'
    s.view_settings.view_transform = 'Standard'
    s.view_settings.look = 'None'


WHITE = "--white" in sys.argv    # a white coat, for --look inverted
BASKET = 6.5                   # how far ahead the middle of the basket stands


class Cat:
    def __init__(self, path, res=(720, 560), samples=48, scale=16.0):
        self.base = None
        bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
        self.scene = bpy.context.scene
        self.arm, self.mesh = bpy.data.objects["Armature"], bpy.data.objects["Cat"]
        for o in bpy.data.objects:
            if o.type == 'LIGHT':
                o.hide_render = True
        self.prepare()
        self.paint()
        self.studio(res, samples, scale)

    def prepare(self):
        arm, mesh, vl = self.arm, self.mesh, bpy.context.view_layer
        arm.animation_data_clear()
        for pb in arm.pose.bones:
            for c in list(pb.constraints):
                pb.constraints.remove(c)
            pb.rotation_mode = 'QUATERNION'
            pb.matrix_basis = Matrix()
        # Metres, z up, for both the skin and the bones.
        to = mesh.matrix_world.copy()
        up = arm.matrix_world.copy()
        mesh.parent = None
        mesh.data.transform(to)
        mesh.matrix_world = Matrix()
        arm.data.transform(up)
        arm.matrix_world = Matrix()
        mesh.parent = arm
        mesh.matrix_parent_inverse = Matrix()
        vl.objects.active = arm
        bpy.ops.object.mode_set(mode='EDIT')
        for b in arm.data.edit_bones:
            b.use_connect = False
        for b in arm.data.edit_bones:
            b.parent = None
        bpy.ops.object.mode_set(mode='OBJECT')
        self.groups()
        me = mesh.data
        for p in me.polygons:
            p.use_smooth = True
        self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
        self.h0 = {b.name: b.head_local * K for b in arm.data.bones}
        self.t0 = {b.name: b.tail_local * K for b in arm.data.bones}
        self.order = [b.name for b in arm.data.bones]
        self.fine = [self.h0[n] for n in TAIL] + [self.t0[TAIL[-1]]]
        # What the poses call the hips and the chest, fixed to the hip and shoulder joints.
        self.H0 = Vector((0, *self.h0["lThigh"].yz)) + Vector((0, 0.05, -0.53))
        self.C0 = Vector((0, *self.h0["lShldr"].yz)) + Vector((0, 0.20, 1.11))
        self.slim_tail()
        # Remember where each point was before posing, for the coat and the pupils.
        still = me.attributes.new("still", 'FLOAT_VECTOR', 'POINT')
        look = me.attributes.new("look", 'FLOAT_VECTOR', 'POINT')
        for v in me.vertices:
            still.data[v.index].vector = v.co * 10
        pink = me.attributes.new("pink", 'FLOAT', 'POINT')
        for v, normal in zip(me.vertices, [v.normal.copy() for v in me.vertices]):
            x, y, z = v.co
            nose = 1.12 - math.hypot(x / 0.0062, (y + 0.2297) / 0.006, (z - 0.2262) / 0.0048)
            ear = min((z - 0.274) / 0.008, (abs(x) - 0.0255 - 0.12 * (z - 0.274)) / 0.004, (-normal.y - 0.35) / 0.3, 0.8) if y < -0.15 else 0
            pink.data[v.index].value = min(1, max(0, 3 * nose, ear))
            side = 1 if v.co.x > 0 else -1
            across = (v.co.x * side - EYE[0]) * math.cos(OUT) + (v.co.y - EYE[1]) * math.sin(OUT)
            look.data[v.index].vector = (across / IRIS, 0, (v.co.z - EYE[2]) / IRIS)
        # A small tongue for licking.
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1)
        self.tongue = t = bpy.context.object
        for p in t.data.polygons:
            p.use_smooth = True
        t.parent = arm
        self.mouth = Vector((0, -0.2105, 0.2185))
        for m in list(mesh.modifiers):
            if m.type != 'ARMATURE':
                mesh.modifiers.remove(m)
        c = mesh.modifiers.new("relax", 'CORRECTIVE_SMOOTH')
        c.iterations, c.factor, c.smooth_type = 12, 0.6, 'LENGTH_WEIGHTED'

    def groups(self):
        """Sort the bones by the part of the body they move with."""
        self.part = {}
        for b in self.arm.data.bones:
            n = b.name
            if n in ("Root", "hip", "pelvis"):
                self.part[n] = "hips"
            elif n in SPINE:
                self.part[n] = "spine"
            elif n in NECK:
                self.part[n] = "neck"
            elif n in TAIL:
                self.part[n] = "tail"
            elif "Collar" in n:
                self.part[n] = "chest"
            elif any(k in n for k in ("Shldr", "ForeArm", "Front")):
                self.part[n] = "F" + n[0].upper()
            elif any(k in n for k in ("Thigh", "Shin", "Rear")):
                self.part[n] = "H" + n[0].upper()
            else:
                self.part[n] = "head"

    def slim_tail(self):
        """The tail is one thick tube with a blunt end: taper it."""
        a, b = self.fine[0] / K, self.fine[-1] / K
        ids = {g.index for g in self.mesh.vertex_groups if g.name in TAIL}
        for v in self.mesh.data.vertices:
            if sum(g.weight for g in v.groups if g.group in ids) < 0.05:
                continue
            u = max(0, min(1, (v.co.y - a.y) / (b.y - a.y)))
            mid = a.lerp(b, u)
            s = 1 - 0.38 * u ** 1.3
            v.co = Vector((v.co.x * s, v.co.y, mid.z + (v.co.z - mid.z) * s))

    def paint(self):
        """All black, with a short-coat sheen, and green eyes."""
        def new(name):
            m = bpy.data.materials.new(name)
            m.use_nodes = True
            return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]

        coat, nt, b = new("coat")
        fur = (0.5, 0.495, 0.5, 1) if WHITE else (0.011, 0.010, 0.012, 1)
        b.inputs["Base Color"].default_value = fur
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

        if WHITE:                                   # a pink nose and pink inside the ears
            blush, tint = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeMix")
            blush.attribute_name, tint.data_type = "pink", 'RGBA'
            tint.inputs[6].default_value, tint.inputs[7].default_value = fur, (0.52, 0.22, 0.23, 1)
            nt.links.new(blush.outputs["Fac"], tint.inputs["Factor"])
            nt.links.new(tint.outputs[2], b.inputs["Base Color"])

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
        skin.inputs["Base Color"].default_value = fur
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
        # Teeth, whiskers and claws are loose pieces of the same mesh.
        fang, _, b = new("teeth")
        b.inputs["Base Color"].default_value = (0.7, 0.66, 0.58, 1)
        gum, _, b = new("gums")
        b.inputs["Base Color"].default_value = (0.16, 0.05, 0.055, 1)
        horn, _, b = new("whiskers and claws")
        b.inputs["Base Color"].default_value = (0.05, 0.05, 0.055, 1)
        if WHITE:
            b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (0.5, 0.5, 0.52, 1), 1
            horn.cycles.emission_sampling = 'NONE'              # they glow, but light nothing
        b.inputs["Roughness"].default_value = 0.4
        me = self.mesh.data
        me.materials.clear()
        for m in (coat, eye, gum, fang, horn):
            me.materials.append(m)
        self.sort_pieces()

    def sort_pieces(self):
        """Give every loose piece of the mesh its material."""
        me = self.mesh.data
        names = {g.index: g.name for g in self.mesh.vertex_groups}
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        seen, kind = set(), np.zeros(len(me.vertices), np.int32)
        for v in bm.verts:
            if v.index in seen:
                continue
            todo, piece = [v], []
            seen.add(v.index)
            while todo:
                a = todo.pop()
                piece.append(a.index)
                for e in a.link_edges:
                    o = e.other_vert(a)
                    if o.index not in seen:
                        seen.add(o.index)
                        todo.append(o)
            on = {names[g.group] for g in me.vertices[piece[0]].groups if g.weight > 0.3}
            if len(piece) > 20000:
                k = 0
            elif on & {"lEye", "rEye"}:
                k = 1
            elif len(piece) in (1521, 1441, 765):          # gums and the model's own tongue
                k = 2
            elif len(piece) == 255 or (on & {"head", "lowerJaw"} and self.inside(me, piece)):
                k = 3
            else:
                k = 4
            kind[piece] = k
        bm.free()
        for p in me.polygons:
            p.material_index = int(kind[p.vertices[0]])

    @staticmethod
    def inside(me, piece):
        """Small front teeth: near the middle of the mouth."""
        return all(abs(me.vertices[i].co.x) < 0.011 and me.vertices[i].co.z < 0.236 for i in piece) and len(piece) > 60

    def studio(self, res, samples, scale):
        studio(self, res, samples, scale)
        self.arm.rotation_mode = 'XYZ'
        self.arm.scale = (K, K, K)
        self.arm.location = (0, Y0, GROUND)
        self.lights = [(o, o.location.copy(), o.data.energy) for o in self.scene.objects if o.name.startswith("area")]

        # The basket. In the cat's own pictures it is only a hole: the player draws the basket itself.
        self.basket = basket.build()
        self.paint_basket()
        bpy.ops.mesh.primitive_cube_add(size=1)
        self.pit = bpy.context.object                       # hides all below the rim while the cat is inside
        self.pit.scale = (0.2, 40, 30)
        for o in (*self.basket, self.pit):
            o.hide_render = True

        # Hides whatever a lying cat's folded elbows would push through the shelf.
        bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, GROUND - 0.02))
        self.floor = f = bpy.context.object
        f.is_holdout, f.hide_render = True, True
        f.visible_shadow = f.visible_diffuse = f.visible_glossy = False

    def paint_basket(self):
        for ob, colour, rough in zip(self.basket, ((0.36, 0.19, 0.075), (0.27, 0.13, 0.05), (0.05, 0.025, 0.012)), (0.6, 0.6, 1)):
            m = bpy.data.materials.new(ob.name)
            m.use_nodes = True
            t = m.node_tree
            b = t.nodes["Principled BSDF"]
            b.inputs["Roughness"].default_value = rough
            b.inputs["Specular IOR Level"].default_value = 0.25
            no, ramp, co = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeMix"), t.nodes.new("ShaderNodeTexCoord")
            no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = 3.5, 6
            ramp.data_type = 'RGBA'
            ramp.inputs[6].default_value = (*(v * 0.55 for v in colour), 1)
            ramp.inputs[7].default_value = (*(v * 1.5 for v in colour), 1)
            t.links.new(co.outputs["Object"], no.inputs["Vector"])
            t.links.new(no.outputs["Fac"], ramp.inputs[0])
            t.links.new(ramp.outputs[2], b.inputs["Base Color"])
            ob.data.materials.append(m)

    def show_basket(self, at, alone, inside):
        """Put the basket ahead of the cat (at > 0), behind it, or nowhere (None). alone: a picture of just the basket."""
        for o in (*self.basket, self.pit):
            o.hide_render = at is None or (o is self.pit and not inside)
            o.is_holdout = not alone
        for o in self.body():
            o.hide_render = alone
        if at is None:
            return
        spot = self.base + Matrix.Rotation(-15 * D, 3, 'Z') @ Vector((0, -at, 0))
        # Nearer or farther than the picture of the basket itself, but at the same place in the frame.
        up = -spot.x * math.tan(3 * D)
        for o in self.basket:
            o.location = (spot.x, spot.y, GROUND + up)
        near = self.scene.camera.matrix_world.to_quaternion() @ Vector((0, 0, 1))      # towards the camera
        flat = Vector((near.x, near.y, 0)).normalized()
        self.pit.rotation_euler = (0, 0, math.atan2(flat.y, flat.x))
        self.pit.location = (Vector((spot.x, spot.y, GROUND + up + basket.TALL - 0.05)) + flat * basket.radius(basket.TALL)
                             + near * 9 - Vector((0, 0, 15)))

    def body(self):
        return [self.mesh]

    def mirror_light(self, t, dim=0.7):
        """Slide the lights over to their mirror image, 0 to 1. The player shows a cat
        facing left as a flipped picture, so a turn has to end in flipped light."""
        for o, at, power in self.lights:
            o.location = (at.x, at.y * (1 - 2 * t), at.z)
            # Halfway, the rim lights meet right behind the back: dim them there.
            o.data.energy = power * (1 - dim * math.sin(math.pi * t)) if at.x > 0 else power

    def render(self, path):
        self.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)

    # -- posing --
    def spine(self, H, C, pp, cp, arch):
        """The curve from hips to chest as a function of t (0 to 1): point and direction."""
        span = (C - H).length
        d0, d1 = rx(-pp * D) @ self.dir0 * span, rx(-cp * D) @ self.dir1 * span

        def at(t):
            a, b, c = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, t**3 - t**2
            v = H * a + d0 * b + C * (1 - a) + d1 * c
            v.z += arch * math.sin(math.pi * t)
            return v

        def way(t):
            v = at(min(1, t + 0.01)) - at(max(0, t - 0.01))
            return math.atan2(v.z, v.y)
        return at, way

    dir0, dir1 = Vector((0, -1, 0.05)), Vector((0, -1, 0.16))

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

        H, C, H0, C0 = P(p["pf"] + AHEAD, p["ph"]), P(p["cf"] + AHEAD, p["ch"]), self.H0, self.C0
        rp, rc = rx(-p["pp"] * D), rx(-p["cp"] * D)
        for n in self.order:
            if self.part[n] == "hips":
                carry(n, H0, H, rp)
            elif self.part[n] == "chest":
                carry(n, C0, C, rc)
        at0, way0 = self.spine(H0, C0, 0, 0, 0)
        at, way = self.spine(H, C, p["pp"], p["cp"], p.get("arch", 0))
        for n in SPINE:
            t = (H0.y - h0[n].y) / (H0.y - C0.y)
            mid = (H0.y - (h0[n].y + t0[n].y) / 2) / (H0.y - C0.y)
            place(n, at(t) + rx(way(t) - way0(t)) @ (h0[n] - at0(t)), rx(way(mid) - way0(mid)))
        carry("chest2", C0, C, rc)

        # Neck: bends bone by bone, then the head with every face bone.
        pos, bend = C + rc @ (h0["neck"] - C0), p["n1"] - 50
        for n, q in zip(NECK, (0.55, 0.9, 1.15)):
            r = rx(-(bend * q + p["cp"] * (1 - q) * 0.6) * D)
            place(n, pos, r)
            nxt = h0[NECK[NECK.index(n) + 1]] if n != NECK[-1] else h0["head"]
            pos = pos + r @ (nxt - h0[n])
        neck, N0 = pos, h0["head"]
        rh = (Matrix.Rotation(p.get("hy", 0) * D, 3, 'Z') @ Matrix.Rotation(p.get("hr", 0) * D, 3, 'Y')
              @ rx(-p["hp"] * D))
        lick = p.get("tongue", 0)
        for n in self.order:
            if self.part[n] != "head":
                continue
            if "Ear" in n:
                carry(n, h0[n], neck + rh @ (h0[n] - N0), rh @ rx(0.75 * p.get("ear", 0) * D))     # large ears: a small tilt shows
            elif n == "lowerJaw" or n.startswith("tongue"):
                j = h0["lowerJaw"]
                carry(n, j, neck + rh @ (j - N0), rh @ rx(14 * lick * D))
            else:
                carry(n, N0, neck, rh)
        # A turned head takes the top of the neck along.
        if p.get("hy", 0) or p.get("hr", 0):
            for n, q in zip(NECK, (0.12, 0.3, 0.55)):
                m = Matrix.Rotation(p.get("hy", 0) * q * D, 3, 'Z') @ out[n].to_3x3()
                head = out[n].translation.copy()
                out[n] = m.to_4x4()
                out[n].translation = head

        # Tongue: 0 hidden, 1 fully out, tipped down from the mouth.
        tip = rx(35 * D)
        m = (rh @ tip).to_4x4()
        m.translation = (neck + rh @ (self.mouth * K - N0 + tip @ Vector((0, -0.24 * lick, 0)))) / K
        out["tongue"] = out.pop("tongue")
        out["lick"] = m @ Matrix.Diagonal((0.13 / K, 0.30 / K, 0.045 / K, 1)) if lick > 0.05 else None
        out["shut"] = p.get("shut", 0)

        out.update(self.lay_tail(p, H + rp @ (self.fine[0] - H0)))

        def leg(bones, joint, spec, bend, side, key):
            f, h, lift, pitch = spec
            T, M, F, W = (side + n for n in bones)
            A0, B0, K0, W0 = h0[T], h0[M], h0[F], h0[W]
            ball = Vector((W0.x, -f, h + W0.z))
            hock = ball + rx(-lift * D) @ (K0 - W0)
            l1, l2 = Vector((B0 - A0).yz).length, Vector((K0 - B0).yz).length
            if key[0] == "F":                      # the shoulder blade swings and slides along with a long reach
                v = Vector((0, *(hock - joint).yz))
                over = max(0, v.length - 0.94 * (l1 + l2))
                over = over / (1 + over / 2.2)
                joint = joint + v.normalized() * min(over, 1.3)
                c = side + "Collar"
                top = out[c].translation * K
                r = turn(h0[c], A0, top, Vector((0, *joint.yz)))
                place(c, top + (joint - top) * 0.15 * min(1, over), r)
            v = Vector((0, *(hock - joint).yz))
            d, least = v.length, abs(l1 - l2) * 1.01
            if key[0] == "F":                      # a folding elbow never snaps shut
                least *= 1.2
                d = least + 0.15 * math.log1p(math.exp(min(60, (d - least) / 0.15)))
            d = max(min(d, (l1 + l2) * 0.997), least)
            u = v.normalized()
            x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
            y = math.sqrt(max(l1 * l1 - x * x, 0))
            E = joint + u * x + Vector((0, -u.z, u.y)) * bend * y
            if p.get("lie", 0):
                E.z = max(E.z, (0.36 if key[0] == "F" else 0.6) * p["lie"] + E.z * (1 - p["lie"]))
            K2 = E + Vector((0, *(hock - E).yz)).normalized() * l2
            ball = K2 + (ball - hock)
            J = joint.copy()
            J.x, E.x, K2.x, ball.x = A0.x, B0.x, K0.x, W0.x
            for n, a0, b0, a1, b1 in ((T, A0, B0, J, E), (M, B0, K0, E, K2), (F, K0, W0, K2, ball)):
                place(n, a1, turn(a0, b0, a1, b1))
            rt = rx(-pitch * D)
            for n in self.order:
                if self.part[n] == key and n not in (T, M, F) and "Thumb" not in n:
                    carry(n, W0, ball, rt)
                elif self.part[n] == key and "Thumb" in n:
                    carry(n, K0, K2, turn(K0, W0, K2, ball))

        hip = H + rp @ (Vector((0, *h0["lThigh"].yz)) - H0)
        sho = C + rc @ (Vector((0, *h0["lShldr"].yz)) - C0)
        for s in "LR":
            leg(HIND, hip, p["H" + s], -1, s.lower(), "H" + s)
            leg(FORE, sho, p["F" + s], 1, s.lower(), "F" + s)
            if p.get("splay", 0):                  # raised front legs spread apart, from the shoulder
                at = out[s.lower() + FORE[0]].translation.copy()
                r = Matrix.Rotation(p["splay"] * D * (1 if at.x > 0 else -1), 3, 'Y')
                for n in self.order:
                    if self.part[n] == "F" + s:
                        m = (r @ out[n].to_3x3()).to_4x4()
                        m.translation = at + r @ (out[n].translation - at)
                        out[n] = m
        return out

    def lay_tail(self, p, pos):
        """The tail as a chain from its root at pos, resting on the shelf where it gets there."""
        out, a = {}, p["t0"]
        total = (self.fine[-1] - self.fine[0]).length
        gone = 0
        for i, n in enumerate(TAIL):
            r = self.fine[i + 1] - self.fine[i]
            q = gone / total
            if i:
                a += (p["t1"] + p.get("t2", 0) * (2 * q - 1)) * step
            step = r.length / total
            gone += r.length
            side = p.get("ts", 0) * D * q**1.4
            d = Vector((math.sin(side), math.cos(a * D) * math.cos(side), math.sin(a * D) * math.cos(side)))
            low = (0.27 - 0.08 * q - pos.z) * (1 - 0.68 * p.get("glide", 0))     # glide: comes down to the shelf in a soft curve
            if p.get("floor", 1) and d.z * r.length < low:
                d.z = max(-1, min(1, low / r.length))
                flat = Vector((d.x, d.y, 0))
                flat = (flat if flat.length > 1e-3 else Vector((0, 1, 0))).normalized() * math.sqrt(max(0, 1 - d.z**2))
                d = Vector((flat.x, flat.y, d.z))
            out[n] = (Matrix.Rotation(math.atan2(d.z, d.y), 3, 'X') @ Matrix.Rotation(-math.asin(max(-1, min(1, d.x))), 3, 'Z') @ rx(-math.atan2(r.z, r.y)) @ self.rest[n].to_3x3()).to_4x4()
            out[n].translation = pos / K
            pos = pos + d * r.length
        return out

    def solve_turn(self, p, t, total, plants):
        """Walk round a tight half circle. t runs 0..1; total is the angle turned.

        The straight pose p is bent along the spine: each part of the body has its
        own heading, the head first and the tail last. Paws stand still on the
        shelf between steps; plants gives, for each paw, (t0, t1, f) stances.
        """
        side_x = {leg: self.h0[b].x for leg, b in (("HL", "lRearPaw"), ("HR", "rRearPaw"),
                                                    ("FL", "lFrontPaw"), ("FR", "rFrontPaw"))}

        def heading(f, t):
            u = t * (1 + TURN_LAG) - TURN_LAG * (5.5 - max(-7.5, min(5.5, f))) / 8.5
            u = max(0, min(1, u))
            return total * D * u * u * (3 - 2 * u)

        ground = lambda f, t, x=0.0: self.ground(lambda q: heading(q, t), f, x)
        spin = lambda a: Matrix.Rotation(-a, 3, 'Z')

        p, paws = dict(p), {}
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
            j = first[leg[1].lower() + (HIND if leg[0] == "H" else FORE)[0]].translation * K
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
        neck = flat["head"].translation * K
        neck_to, neck_a = bent(neck), heading(-neck.y)
        for n in self.order:
            m, part = flat[n], self.part[n]
            head = m.translation * K
            if part in ("spine", "neck", "tail"):
                way = (m.to_3x3() @ self.rest[n].to_3x3().inverted()) @ (self.t0[n] - self.h0[n])
                tail = head + way
                a0, a1 = bent(head), bent(tail)
                flat0, flat1 = Vector((*(tail - head).xy, 0)), Vector((*(a1 - a0).xy, 0))
                if flat0.length > 0.05 * way.length and flat1.length > 1e-4:
                    a = flat0.normalized().to_2d().angle_signed(flat1.normalized().to_2d())
                else:
                    a = heading(-head.y)
                out[n] = move(m, head, a, a0)
            elif part in paws:
                side = n[0]
                phi, dx, twist, tall = paws[part]
                root = side + (HIND if part[0] == "H" else FORE)[0]
                j = first[root].translation * K
                m = m.copy()
                foot = (HIND if part[0] == "H" else FORE)[3]
                if n not in [side + b for b in (HIND if part[0] == "H" else FORE)[:3]] and "Thumb" not in n:
                    ball = flat[side + foot].translation * K
                    r = (spin(twist) @ m.to_3x3()).to_4x4()
                    r.translation = (ball + spin(twist) @ (m.translation * K - ball)) / K
                    m = r
                lean = Matrix.Rotation(-math.atan2(dx, tall), 3, 'Y')
                r = (lean @ m.to_3x3()).to_4x4()
                r.translation = (j + lean @ (m.translation * K - j)) / K
                g = ground(-j.y)
                out[n] = move(r, Vector((0, j.y, j.z)), phi, Vector((g.x, g.y, j.z)))
            elif part in ("hips", "chest"):
                pivot = (flat["lThigh"].translation + flat["rThigh"].translation) * K / 2 if part == "hips" else head
                out[n] = move(m, pivot, heading(-pivot.y), bent(pivot))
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
        for leg, b in (("H", HIND[0]), ("F", FORE[0])):
            for side in "LR":
                j = flat[side.lower() + b].translation * K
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

        mid = flat["abdomen"].translation.z * K - 0.15
        for n, share in zip(SPINE, (0.95, 0.85, 0.65, 0.40, 0.12)):
            tip([n], share, flat[n].translation.z * K)
        tip([n for n in self.order if self.part[n] == "hips"], 1, mid)
        tip([n for n in self.order if self.part[n][0] == "H" and self.part[n] != "head"], 1, mid, legs, room)
        # The tail starts where the tipped hips have taken its root.
        at = flat["tail"].translation * K
        pivot = Vector((0, at.y, mid))
        out.update(self.lay_tail(p, pivot + Matrix.Rotation(a, 3, 'Y') @ (at - pivot)))
        # The upper leg does not float over the lower one: it sinks at the hip until it rests on it.
        hip = out["rThigh"].translation * K
        apart = (hip - out["lThigh"].translation * K).length
        sink = Matrix.Rotation(-math.asin(min(0.7, p.get("rest", 0.8) * apart * math.sin(a) / (p["ph"] + room))), 3, 'Y')
        for n in self.order:
            if self.part[n] == "HR":
                m = (sink @ out[n].to_3x3()).to_4x4()
                m.translation = (hip + sink @ (out[n].translation * K - hip)) / K
                out[n] = m
        return out

    def apply(self, mats, yaw=15.0):
        for n in self.order:
            m = self.rest[n].inverted() @ mats[n]
            if n in SPINE and mats.get("breath"):      # asleep: the flanks rise and fall a little
                q = 1 + mats["breath"] * (0.5, 0.9, 1, 1, 0.5)[SPINE.index(n)]
                m = m @ Matrix.Diagonal((q, 1, q, 1))
            self.arm.pose.bones[n].matrix_basis = m
        t = mats.get("lick")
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
        if "pivot" in mats:                        # turns about a point that far ahead
            paw = Vector((0, -mats["pivot"], 0))
            shift = Matrix.Rotation(-15 * D, 3, 'Z') @ paw - Matrix.Rotation(-yaw * D, 3, 'Z') @ paw
        self.arm.location = self.base + (shift if yaw != 15.0 and not mats.get("spot") else Vector((0, 0, 0)))
        self.show_basket(mats.get("basket"), mats.get("alone", False), mats.get("inside", False))
        bpy.context.view_layer.update()
        self.floor.hide_render = not mats.get("flat")
        shut = mats.get("shut", 0)
        self.lid.outputs[0].default_value = 2 if shut < 0.02 else 1 - 2.1 * shut


# -- key poses ---------------------------------------------------------------
STAND = dict(pf=-2.75, ph=4.45, pp=0, cf=3.0, ch=5.05, cp=0, arch=0.0,
             n1=52, hp=0, t0=-38, t1=110, t2=20,
             HL=(-3.1, 0, 0, 0), HR=(-3.7, 0, 0, 0), FL=(3.05, 0, 4, 0), FR=(3.45, 0, 4, 0))
SIT = dict(STAND, pf=-0.75, ph=0.98, pp=52, cf=2.75, ch=5.1, cp=30, arch=0.12,
           n1=70, hp=0, t0=-28, t1=20, t2=0, glide=0.9, HL=(1.0, 0, 82, 0), HR=(0.7, 0, 82, 0))
CROUCH = dict(STAND, pf=-2.7, ph=3.0, pp=-3, cf=2.9, ch=3.65, cp=2, arch=0.25,
              n1=30, hp=2, t0=-30, t1=35, t2=0,
              HL=(-2.1, 0, 42, 0), HR=(-2.6, 0, 42, 0), FL=(3.5, 0, 32, 0), FR=(3.9, 0, 32, 0))
LEAP = dict(STAND, pf=-2.8, ph=4.6, pp=4, cf=3.1, ch=5.0, cp=0, arch=0.0, floor=0,
            n1=28, hp=4, t0=6, t1=-14, t2=0,
            HL=(-6.5, 2.1, -56, -92), HR=(-6.1, 1.7, -54, -90), FL=(6.45, 1.55, 54, -10), FR=(6.15, 1.05, 47, -12))
TUCK = dict(STAND, pf=-2.6, ph=4.7, pp=0, cf=3.0, ch=4.9, cp=-4, arch=0.35, floor=0,
            n1=34, hp=0, t0=0, t1=35, t2=0,
            HL=(-2.2, 1.35, 32, -28), HR=(-2.75, 1.15, 28, -30), FL=(5.55, 0.95, 38, -14), FR=(5.2, 0.65, 32, -16))
REACH = dict(STAND, pf=-2.4, ph=5.0, pp=-8, cf=2.9, ch=4.7, cp=-12, arch=0.2, floor=0,
             n1=42, hp=0, t0=15, t1=65, t2=0,
             HL=(-2.6, 0.8, 24, -14), HR=(-3.2, 0.65, 22, -16), FL=(3.45, 0.2, 14, -4), FR=(3.75, 0.05, 14, 0))
LANDED = dict(STAND, pf=-2.4, ph=3.75, pp=-6, cf=2.75, ch=3.25, cp=-6, arch=0.25,
              n1=38, hp=0, t0=0, t1=75, t2=0,
              HL=(-3.1, 0, 22, 0), HR=(-3.7, 0, 18, 0), FL=(3.05, 0, 34, 0), FR=(3.45, 0, 36, 0))
STRETCH = dict(STAND, pf=-3.45, ph=4.80, pp=-24, cf=1.85, ch=2.95, cp=-20, arch=-0.35,
               n1=36, hp=0, t0=48, t1=215, t2=60,
               HL=(-3.1, 0, -8, 0), HR=(-3.7, 0, -8, 0), FL=(6.05, 0, 61, 0), FR=(6.2, 0, 61, 0))

LICK = dict(SIT, cf=2.85, ch=4.85, cp=18, arch=0.35, n1=44, hp=-46, hr=0, ts=70,
            FR=(5.45, 3.3, 45, 15), tongue=1)
# Curled up asleep. curl bends the body into a ring.
CURL = dict(STAND, pf=-2.75, ph=0.72, pp=8, cf=2.35, ch=1.95, cp=-4, arch=0.15, curl=1, roll=80, legs=1.0, glide=0.7, shut=1, lie=1,
            n1=16, hp=-8, hy=-24, hr=20, t0=-20, t1=0, t2=0, ts=0,
            HL=(-1.4, 0, 60, 0), HR=(-1.7, 0, 60, 0), FL=(4.9, 0.0, 84, 0), FR=(5.3, 0.0, 84, 0))
STRIDE = 6.0                   # how far one walk loop carries the cat, in units
LOOP = 28                      # pictures in one walk loop

# The walk, after a reference film of a walking cat. For each pair of legs:
# down, the share of the loop its paw is on the shelf; at, the middle of the paw's path;
# and curves over the loop, from the moment the paw lands (0) round to the next landing (1):
# lift, the lean of the foot (hock or wrist behind the paw is +); pitch, the curl of the
# paw (toes hanging down is -); up, its height while it swings forward.
GAIT = {"H": dict(down=0.68, at=-2.60,
                  lift=((0, 40), (.12, 27), (.34, 10), (.55, 1), (.68, -13), (.76, 4), (.86, 32), (.95, 45)),
                  pitch=((0, 0), (.62, 0), (.70, -22), (.77, -52), (.86, -28), (.94, 0)),
                  up=((0, 0), (.66, 0), (.72, .16), (.80, .42), (.88, .36), (.95, .12))),
        "F": dict(down=0.68, at=3.50,
                  lift=((0, 36), (.12, 26), (.34, 8), (.52, -5), (.67, -26), (.75, -54), (.82, -48), (.90, -4), (.96, 28)),
                  pitch=((0, 0), (.60, 0), (.69, -28), (.76, -66), (.83, -62), (.91, -20), (.97, 0)),
                  up=((0, 0), (.65, 0), (.70, .14), (.79, .62), (.86, .60), (.94, .24)))}
# When each paw lands. A hind paw is followed by the front paw on its own side.
LANDS = {"HL": 0.0, "FL": 0.25, "HR": 0.5, "FR": 0.75}


def loop_curve(marks, t):
    """A smooth closed curve through (time 0..1, value) marks."""
    t %= 1
    n = len(marks)
    pts = [(a - 1, v) for a, v in marks[-2:]] + list(marks) + [(a + 1, v) for a, v in marks[:3]]
    k = max(i for i in range(1, n + 3) if pts[i][0] <= t)
    (t0, a), (t1, b), (t2, c), (t3, d) = pts[k - 1:k + 3]

    def slope(x, y, z, u, v, w):               # never overshoots a mark
        p, q = (y - x) / (v - u), (z - y) / (w - v)
        return 2 * p * q / (p + q) if p * q > 0 else 0

    m, o = slope(a, b, c, t0, t1, t2), slope(b, c, d, t1, t2, t3)
    w = t2 - t1
    q = (t - t1) / w
    return (b * (1 + 2 * q) * (1 - q) ** 2 + c * q * q * (3 - 2 * q)
            + w * m * q * (1 - q) ** 2 - w * o * q * q * (1 - q))


def walk_poses(stride=STRIDE):
    """One walk loop covering stride units. Paws on the shelf move back at an even pace,
    so that they stand still on the wall while the cat moves on."""
    small = min(1, stride / STRIDE) ** 0.6     # short steps bend and lift the paws less
    out = []
    for i in range(LOOP):
        t = i / LOOP + 0.17
        a = 2 * math.pi * t
        p = dict(STAND, pf=-2.75 + 0.03 * small * math.sin(2 * a), ph=4.40 - 0.05 * small * math.cos(2 * a + 0.4),
                 cf=3.0, ch=4.88 - 0.05 * small * math.cos(2 * a - 2.6), n1=42, hp=-2 + 1.0 * small * math.sin(2 * a),
                 t0=22, t1=62, t2=30, ts=12 * math.sin(a))
        for leg, land in LANDS.items():
            g = GAIT[leg[0]]
            q = (t - land) % 1
            sweep = g["down"] * stride
            if q < g["down"]:
                f = 0.5 - q / g["down"]
            else:                              # swings forward, leaving and landing at the shelf's own pace
                w = 1 - g["down"]
                r = (q - g["down"]) / w
                m = -w / g["down"]
                f = -0.5 + r * r * (3 - 2 * r) + m * (r * (1 - r) ** 2 - r * r * (1 - r))
            up = loop_curve(g["up"], q) * (0.35 + 0.65 * small)
            p[leg] = (g["at"] + sweep * f, up, loop_curve(g["lift"], q) * small, loop_curve(g["pitch"], q) * small)
        out.append(p)
    return out
