"""Pose, colour and render the furry cat (BlendSwap 18519 by JonasDichelle, CC-BY).

The original rig's constraints are switched off. Every bone is placed directly
from a small set of numbers (a "pose") so clips can blend into one another.
Pose coordinates: f = forward, h = height above the shelf, in model units
(the cat is about 8.5 units from nose to rump). Angles are degrees.
"""
import math

import bpy
from mathutils import Matrix, Vector

GROUND = -2.76
D = math.pi / 180


def rx(a):
    return Matrix.Rotation(a, 3, 'X')


def studio(self, res, samples, scale):
    """Lights, camera and render settings, shared by both cats."""
    s = self.scene
    s.world = bpy.data.worlds.new("w")
    s.world.color = (0.16, 0.15, 0.18)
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


class Cat:
    def __init__(self, path, res=(720, 560), samples=24, scale=16.0):
        bpy.ops.wm.open_mainfile(filepath=path, use_scripts=False)
        self.scene = s = bpy.context.scene
        for n in ("Plane", "eye", "Empty"):
            bpy.data.objects[n].hide_render = True
        self.arm, self.mesh = bpy.data.objects["Armature"], bpy.data.objects["Cat"]
        self.rest = {b.name: b.matrix_local.copy() for b in self.arm.data.bones}
        self.order = []
        todo = [b for b in self.arm.data.bones if b.parent is None]
        while todo:
            b = todo.pop(0)
            self.order.append(b.name)
            todo += list(b.children)
        self.walk = self.bake_walk()
        self.arm.animation_data_clear()
        for pb in self.arm.pose.bones:
            for c in list(pb.constraints):
                pb.constraints.remove(c)
            pb.rotation_mode = 'QUATERNION'
        self.look(res, samples, scale)

    # -- the original hand-made walk, read out as bone matrices --
    def bake_walk(self):
        s, out = self.scene, []
        for f in list(range(1, 29)) * 2:           # second pass: solver has settled
            s.frame_set(f)
            out.append({b.name: b.matrix.copy() for b in self.arm.pose.bones})
        return out[28:]

    # -- fur, eyes, lights, camera --
    def look(self, res, samples, scale):
        s = self.scene

        def hair_mat():
            m = bpy.data.materials["hair"]
            nt = m.node_tree
            nt.nodes.clear()
            h = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
            h.parametrization = 'MELANIN'
            h.inputs["Melanin"].default_value = 0.985
            h.inputs["Melanin Redness"].default_value = 0.25
            h.inputs["Roughness"].default_value = 0.34
            h.inputs["Radial Roughness"].default_value = 0.4
            h.inputs["Random Roughness"].default_value = 0.2
            o = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(h.outputs[0], o.inputs[0])

        def plain(name, colour, rough):
            nt = bpy.data.materials[name].node_tree
            nt.nodes.clear()
            b = nt.nodes.new("ShaderNodeBsdfPrincipled")
            b.inputs["Base Color"].default_value = (*colour, 1)
            b.inputs["Roughness"].default_value = rough
            o = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(b.outputs[0], o.inputs[0])

        hair_mat()
        plain("skin", (0.010, 0.009, 0.010), 0.5)
        plain("Material.002", (0.35, 0.35, 0.37), 0.4)      # whiskers
        for p in self.mesh.particle_systems:
            p.use_hair_dynamics = False
        studio(self, res, samples, scale)

    # -- posing --
    def solve(self, p):
        """Turn a pose (dict of numbers) into armature-space bone matrices."""
        out = {}
        rest = self.rest
        head0 = {n: m.translation.copy() for n, m in rest.items()}
        tail0 = {b.name: b.tail_local.copy() for b in self.arm.data.bones}

        def place(name, head, rot):
            m = (rot @ rest[name].to_3x3()).to_4x4()
            m.translation = head
            out[name] = m

        def rigid(name, head, rot):
            place(name, head, rot)
            for c in self.arm.data.bones[name].children:
                rigid(c.name, head + rot @ (head0[c.name] - head0[name]), rot)

        def ang(v):
            return math.atan2(v.z, v.y)

        def along(name, head, tail):
            """Turn a bone in the side plane so that it points head -> tail."""
            a = ang(tail - head) - ang(tail0[name] - head0[name])
            place(name, head, rx(a))
            return rx(a)

        def P(f, h, x=0.0):
            return Vector((x, -f, GROUND + h))

        # Spine: a smooth curve from pelvis to chest.
        H, C = P(p["pf"], p["ph"]), P(p["cf"], p["ch"])
        rp, rc = rx(-p["pp"] * D), rx(-p["cp"] * D)
        H0, C0 = head0["Hip"], tail0["Spine.004"]
        span = (C - H).length
        t0 = rp @ Vector((0, -1, -0.17)) * span
        t1 = rc @ Vector((0, -1, -0.17)) * span

        def curve(t):
            a, b = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t
            c, d = -2 * t**3 + 3 * t**2, t**3 - t**2
            v = H * a + t0 * b + C * c + t1 * d
            v.z += p.get("arch", 0) * math.sin(math.pi * t)
            return v

        names = ["Spine", "Spine.001", "Spine.002", "Spine.003", "Spine.004"]
        ts = [(H0.y - head0[n].y) / (H0.y - C0.y) for n in names] + [1.0]
        pts = [curve(t) for t in ts]
        along("Spine", pts[0], H)
        for i in range(1, 5):
            along(names[i], pts[i], pts[i + 1])

        # Neck and head.
        neck = C.copy()
        for n, a in (("Neck", p["n1"]), ("Neck.001", p["n2"])):
            L = (tail0[n] - head0[n]).length
            tip = neck + Vector((0, -math.cos(a * D), math.sin(a * D))) * L
            along(n, neck, tip)
            neck = tip
        yaw, roll = p.get("hy", 0) * D, p.get("hr", 0) * D
        rh = Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(roll, 3, 'Y') @ rx(-p["hp"] * D)
        rigid("Neck.002", neck, rh)
        for side in ("Ear", "Ear.006"):                    # ears flick back a little
            e = rx(p.get("ear", 0) * D)
            rigid(side, out[side].translation.copy(), rh @ e)

        # Tail: angle at the base, then curl spread along eight bones.
        a, pos = p["t0"], H.copy()
        tails = ["Tail"] + ["Tail.%03d" % i for i in range(1, 8)]
        for i, n in enumerate(tails):
            L = (tail0[n] - head0[n]).length
            if i:
                a += p["t1"] / 7 + p.get("t2", 0) / 7 * (i / 3.5 - 1)
            side = p.get("ts", 0) * D * (i / 7) ** 1.5
            d = Vector((math.sin(side), math.cos(a * D) * math.cos(side), math.sin(a * D) * math.cos(side)))
            low = GROUND + 0.42 - pos.z - 0.03 * i
            if p.get("floor", 1) and d.z * L < low:       # rest on the shelf, not through it
                d.z = max(-1, min(1, low / L))
                flat = Vector((d.x, d.y, 0))
                if flat.length < 1e-3:
                    flat = Vector((0, 1, 0))
                flat = flat.normalized() * math.sqrt(max(0, 1 - d.z**2))
                d = Vector((flat.x, flat.y, d.z))
            r0 = (tail0[n] - head0[n]).normalized()
            place(n, pos, r0.rotation_difference(d).to_matrix())
            pos = pos + d * L

        # Legs.
        def leg(upper, lower, foot, paw, joint, spec, bend, dx):
            f, h, lift, pitch = spec
            W0, K0 = head0[paw], head0[foot]
            W = Vector((W0.x + dx, -f, GROUND + h + (W0.z - GROUND)))
            up = rx(-lift * D) @ (K0 - W0)                 # paw joint up to hock or wrist
            up.x = K0.x - W0.x
            K = W + up
            l1 = Vector((0, *(tail0[upper] - head0[upper]).yz)).length
            l2 = Vector((0, *(tail0[lower] - head0[lower]).yz)).length
            v = Vector((0, *(K - joint).yz))
            d = max(min(v.length, (l1 + l2) * 0.999), abs(l1 - l2) * 1.01)
            u = v.normalized()
            x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
            y = math.sqrt(max(l1 * l1 - x * x, 0))
            side = Vector((0, -u.z, u.y)) * bend
            E = joint + u * x + side * y
            E.x = tail0[upper].x + dx
            K2 = E + (Vector((0, *(K - E).yz)).normalized() * l2)
            K2.x = K.x
            j = joint.copy()
            j.x = head0[upper].x
            along(upper, j, E)
            along(lower, E, K2)
            along(foot, K2, K2 + (W - K))
            rigid(paw, K2 + (W - K), rx(-pitch * D))

        hipj = H + rp @ (head0["Thigh_Back_L"] - H0)
        place("Hip", H, rp)
        sj = C + rc @ (head0["Thigh_front_L"] - C0)
        place("Shoulder_front_L", C, rc)
        s = p.get("spread", 0)
        leg("Thigh_Back_L", "Calf_back_L", "Foot_Back_L", "Foot_Back_L2", hipj, p["HL"], -1, s)
        leg("Thigh_Back_R", "Calf_back_R", "Foot_Back_R", "Foot_Back_L2.002", hipj, p["HR"], -1, -s)
        leg("Thigh_front_L", "Calf_Front_L", "Foot_front_L2", "Foot_front_L", sj, p["FL"], 1, 0)
        leg("Thigh_front_R", "Calf_Front_R", "Foot_front_L2.002", "Foot_front_R", sj, p["FR"], 1, 0)
        # This controller also carries some skin of the right hind foot.
        paw = "Foot_Back_L2.002"
        out["Foot_Back_IK_R"] = out[paw] @ rest[paw].inverted() @ rest["Foot_Back_IK_R"]
        for n in self.order:                               # unused controllers
            out.setdefault(n, rest[n])
        return out

    def blend(self, a, b, t):
        """Mix two solved poses: rotate bones, and keep children attached."""
        out = {}
        for n in self.order:
            bone = self.arm.data.bones[n]
            q = a[n].to_quaternion().slerp(b[n].to_quaternion(), t)
            m = q.to_matrix().to_4x4()
            if bone.parent:
                pn = bone.parent.name
                oa = a[pn].inverted() @ a[n].translation
                ob = b[pn].inverted() @ b[n].translation
                m.translation = out[pn] @ oa.lerp(ob, t)
            else:
                m.translation = a[n].translation.lerp(b[n].translation, t)
            out[n] = m
        return out

    def apply(self, mats, yaw=15.0):
        for n in self.order:
            pb = self.arm.pose.bones[n]
            par = pb.bone.parent
            base = self.rest[n]
            if par:
                base = mats[par.name] @ self.rest[par.name].inverted() @ self.rest[n]
            pb.matrix_basis = base.inverted() @ mats[n]
        self.arm.rotation_mode = 'XYZ'
        self.arm.rotation_euler = (0, 0, -yaw * D)         # turn towards the viewer
        bpy.context.view_layer.update()

    def render(self, path):
        self.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)


# -- key poses -------------------------------------------------------------
# paw = (forward, height, heel or wrist tilt, paw pitch)
STAND = dict(pf=-2.95, ph=4.95, pp=2, cf=0.95, ch=4.05, cp=0, arch=0.05,
             n1=42, n2=42, hp=4, t0=-28, t1=95, t2=0,
             HL=(-2.75, 0, 0, 0), HR=(-3.3, 0, 0, 0), FL=(1.35, 0, 0, 0), FR=(1.75, 0, 0, 0))
SIT = dict(STAND, pf=-1.75, ph=2.15, pp=46, cf=0.30, ch=4.45, cp=36, arch=0.12,
           n1=70, n2=64, hp=6, t0=-20, t1=0, t2=0,
           HL=(-0.15, 0, 44, 0), HR=(-0.3, 0, 44, 0), FL=(1.0, 0, 0, 0), FR=(1.25, 0, 0, 0), spread=0.3)
CROUCH = dict(STAND, pf=-2.6, ph=3.2, pp=-2, cf=0.95, ch=2.5, cp=4, arch=0.3,
              n1=28, n2=30, hp=8, t0=-35, t1=30, t2=0,
              HL=(-1.5, 0, 30, 0), HR=(-1.9, 0, 30, 0), FL=(1.7, 0, -8, 0), FR=(2.0, 0, -8, 0))
LEAP = dict(STAND, pf=-2.9, ph=4.3, pp=4, cf=1.35, ch=4.5, cp=0, arch=0.0, floor=0,
            n1=22, n2=22, hp=4, t0=8, t1=-10, t2=0,
            HL=(-8.8, 1.4, -101, -150), HR=(-8.4, 0.9, -98, -150), FL=(4.9, 3.3, 75, 10), FR=(4.6, 2.8, 70, 10))
TUCK = dict(STAND, pf=-2.5, ph=4.6, pp=0, cf=1.2, ch=4.3, cp=-4, arch=0.35, floor=0,
            n1=26, n2=26, hp=0, t0=0, t1=30, t2=0,
            HL=(-2.6, 1.7, -5, -45), HR=(-3.0, 1.5, -5, -45), FL=(3.6, 2.4, 40, -20), FR=(3.3, 2.1, 40, -20))
REACH = dict(STAND, pf=-2.3, ph=5.0, pp=-6, cf=1.2, ch=4.1, cp=-10, arch=0.2, floor=0,
             n1=34, n2=34, hp=2, t0=20, t1=60, t2=0,
             HL=(-1.9, 1.3, 0, -20), HR=(-2.3, 1.1, 0, -20), FL=(3.0, 0.3, 14, -5), FR=(2.7, 0.1, 14, -5))
LANDED = dict(STAND, pf=-2.4, ph=4.1, pp=-4, cf=1.2, ch=2.7, cp=-6, arch=0.25,
              n1=32, n2=32, hp=2, t0=0, t1=70, t2=0,
              HL=(-1.4, 0, 20, 0), HR=(-1.8, 0, 20, 0), FL=(1.9, 0, -6, 0), FR=(2.2, 0, -6, 0))
