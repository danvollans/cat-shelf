"""The goblin: loads the model, takes the knife off its belt, and poses it.

Units are metres in the model's own size: it is 0.855 tall and faces -y; +x is its left.
"""
import math
import os

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Quaternion, Vector

D = math.radians
B = "CC_Base_"
TALL = 0.855


def load(fbx, texture):
    """Import the model and put the mesh and the bones into plain world units."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx, use_anim=False)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    ob = next(o for o in bpy.data.objects if o.type == 'MESH')
    for o in (arm, ob):
        o.animation_data_clear()
    if ob.data.shape_keys:
        ob.shape_key_clear()
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    arm.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    world = ob.matrix_world.copy()
    ob.parent = None
    ob.matrix_world = world
    # The file keeps the bones lying down and stands them up with a pose; stand them up for good.
    arm.matrix_world = Matrix.Rotation(D(-90), 4, 'X') @ arm.matrix_world
    bpy.context.view_layer.update()
    for o in (arm, ob):
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    arm.data.pose_position = 'POSE'
    bpy.context.view_layer.update()
    return arm, ob


# -- the knife on the belt --
POMMEL, TIP = Vector((.105, -.09, .485)), Vector((.117, .162, .205))
AX = (TIP - POMMEL).normalized()
SIDE = AX.cross(Vector((1, 0, 0))).normalized()
OUT = SIDE.cross(AX)


def cut_knife(ob, image):
    """Delete the knife from the belt and close the holes behind it."""
    w, h = image.size
    px = np.array(image.pixels[:], np.float32).reshape(h, w, 4)[..., :3]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv = bm.loops.layers.uv.active

    def colour(f):
        a = sum((l[uv].uv for l in f.loops), Vector((0, 0))) / len(f.loops)
        return px[int(a.y % 1 * (h - 1)), int(a.x % 1 * (w - 1))]

    def knife(f):
        d = f.calc_center_median() - POMMEL
        u, v, o = d.dot(AX), d.dot(SIDE), d.dot(OUT)
        r, g, b = colour(f)
        green = g > r * 1.12 and g > 0.16
        if green:
            return False
        if 0.10 < u < 0.175 and o > -0.04 and abs(v) < 0.06 and r > 0.42 and g > 0.33 and b > 0.17 and r > b * 1.2:
            return True                                             # every bit of the pale guard
        if u < 0.012:
            return u > -0.03 and abs(v) < 0.02 and o > -0.018
        if u < 0.122:
            return abs(v + 0.002) < 0.019 and o > -0.016 - 0.0 * u
        if u < 0.152:
            return -0.052 < v < 0.056 and o > -0.019 and (r > 0.25 or o > -0.006)
        grey = abs(r - b) < 0.10 and r > 0.28
        return u < 0.4 and abs(v) < 0.055 and o > -0.022 and (grey or o > -0.007)

    todo = [min(bm.faces, key=lambda f: (f.calc_center_median() - TIP).length)]
    gone = set(todo)
    while todo:
        f = todo.pop()
        for e in f.edges:
            for g in e.link_faces:
                if g not in gone and knife(g):
                    gone.add(g)
                    todo.append(g)
    print("knife faces", len(gone))
    bmesh.ops.delete(bm, geom=list(gone), context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    # Drop loose crumbs, then close the holes with faces coloured like their edge.
    seen = set()
    for v in list(bm.verts):
        if v in seen:
            continue
        piece, todo = [v], [v]
        seen.add(v)
        while todo:
            a = todo.pop()
            for e in a.link_edges:
                o = e.other_vert(a)
                if o not in seen:
                    seen.add(o)
                    piece.append(o)
                    todo.append(o)
        if len(piece) < 2000:
            print("crumb", len(piece))
            bmesh.ops.delete(bm, geom=piece, context='VERTS')
    edges = [e for e in bm.edges if e.is_boundary]
    print("open edges", len(edges))
    out = bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    faces = bmesh.ops.triangulate(bm, faces=out["faces"])["faces"]
    # The patch gets the plain brown of the tunic beside it.
    near = [f for f in bm.faces if f not in set(faces)]
    want = Vector((0.115, -0.035, 0.315))
    near.sort(key=lambda f: (f.calc_center_median() - want).length)
    cloth = next(f for f in near[:400] if 0.22 < colour(f)[0] < 0.45 and colour(f)[0] > colour(f)[1] * 1.1 > colour(f)[2])
    spot = sum((l[uv].uv for l in cloth.loops), Vector((0, 0))) / 3
    for f in faces:
        f.material_index = 1
        for l in f.loops:
            l[uv].uv = spot
    rim = {v for f in faces for v in f.verts}
    for _ in range(6):
        new = {v: v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges), 0.5) for v in rim}
        for v, c in new.items():
            v.co = c
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()


# -- a knife to hold, in the style of the one on the belt --
def knife(collection):
    """The handle runs along +z from the pommel, the edge faces +x, the grip's middle is at 0."""
    V, F, M = [], [], []

    def rings(rows, mats, sides):
        base = len(V)
        for z, rx, ry, cx in rows:
            for k in range(sides):
                a = 2 * math.pi * (k + 0.5) / sides
                V.append((cx + rx * math.cos(a), ry * math.sin(a), z))
        for i in range(len(rows) - 1):
            for k in range(sides):
                a, b = base + i * sides + k, base + i * sides + (k + 1) % sides
                F.append((a, b, b + sides, a + sides))
                M.append(mats[i])
        F.append(tuple(base + k for k in range(sides))[::-1])
        F.append(tuple(base + (len(rows) - 1) * sides + k for k in range(sides)))
        M.extend((mats[0], mats[-1]))

    rings([(-.075, .009, .009, 0), (-.068, .015, .015, 0), (-.050, .013, .013, 0)], [0, 0], 8)
    wraps, z = [], -.050
    for i in range(9):
        wraps += [(z, .0125, .0115, 0), (z + .0085, .0125, .0115, 0), (z + .0085, .0108, .0100, 0), (z + .0115, .0108, .0100, 0)]
        z += .0115
    rings(wraps, [1, 1, 2, 2] * 9, 8)
    s = 2 ** 0.5
    rings([(.053, .044 * s, .014 * s, 0), (.068, .048 * s, .012 * s, 0)], [0], 4)
    # The blade: a straight back, a bellied edge and a ridge along each side.
    prof = [(.068, -.022, .026), (.10, -.024, .034), (.15, -.024, .038), (.20, -.022, .034), (.245, -.016, .022), (.275, -.008, .009), (.295, 0, .0005)]
    base = len(V)
    for z, back, edge in prof:
        mid = back + (edge - back) * 0.38
        t = .0065 * min(1, (.30 - z) / .10)
        V.extend([(back, 0, z), (mid, t, z), (edge, 0, z), (mid, -t, z)])
    for i in range(len(prof) - 1):
        for k in range(4):
            a, b = base + i * 4 + k, base + i * 4 + (k + 1) % 4
            F.append((a, b, b + 4, a + 4))
            M.append(4 if k in (1, 2) else 3)
    me = bpy.data.meshes.new("knife")
    me.from_pydata(V, [], F)
    me.polygons.foreach_set("material_index", M)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for name, c, rough, metal in (("bone", (.62, .44, .22), .6, 0), ("wrap", (.075, .035, .015), .8, 0), ("gap", (.01, .006, .004), .9, 0),
                                  ("steel", (.085, .095, .12), .45, 0), ("edge", (.30, .33, .38), .4, 0)):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        b.inputs["Base Color"].default_value = (*c, 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        me.materials.append(m)
    ob = bpy.data.objects.new("knife", me)
    collection.objects.link(ob)
    return ob


# -- posing --
def frame(a, b):
    """The turn whose x axis is a and whose y axis is b, as nearly as can be."""
    x = Vector(a).normalized()
    y = Vector(b)
    y = (y - x * y.dot(x)).normalized()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed()


def turn(rest, now):
    """The rotation that takes one pair of directions to another."""
    return (frame(*now) @ frame(*rest).transposed()).to_quaternion()


def euler(pitch=0, yaw=0, roll=0):
    """Lean forward, turn to its left, tip to its left; in degrees."""
    return Quaternion((0, 0, 1), D(yaw)) @ Quaternion((1, 0, 0), D(pitch)) @ Quaternion((0, 1, 0), D(roll))


def reach(root, goal, pole, l1, l2):
    """Two-bone reach: where the elbow or knee and the end go."""
    d = goal - root
    n = min(max(d.length, abs(l1 - l2) * 1.05 + 1e-4), (l1 + l2) * 0.998)
    d.normalize()
    side = (pole - d * pole.dot(d)).normalized()
    a = (l1 * l1 + n * n - l2 * l2) / (2 * n)
    return root + d * a + side * math.sqrt(max(0, l1 * l1 - a * a)), root + d * n


V3 = Vector


class Goblin:
    def __init__(self, fbx, textures, res=(700, 700), samples=24, scale=1.4):
        self.arm, self.mesh = load(fbx, None)
        self.scene = bpy.context.scene
        self.image = bpy.data.images.load(os.path.join(textures, "Material_Pbr_Diffuse.png"))
        cut_knife(self.mesh, self.image)
        bumps = bpy.data.images.load(os.path.join(textures, "Material_Pbr_Normal.png"))
        bumps.colorspace_settings.name = 'Non-Color'
        for im in (self.image, bumps):
            im.scale(1536, 1536)                    # plenty for this size, and quicker
        self.paint(bumps)
        self.knife = knife(self.scene.collection)
        bones = self.arm.data.bones
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.order = [b.name for b in bones]
        self.up = {b.name: b.parent.name if b.parent else None for b in bones}
        self.at = {b.name: b.head_local.copy() for b in bones}
        self.studio(res, samples, scale)

    def paint(self, bumps):
        patch = bpy.data.materials.new("patch")
        patch.use_nodes = True
        b = next(n for n in patch.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        b.inputs["Base Color"].default_value = (0.085, 0.052, 0.031, 1)
        b.inputs["Roughness"].default_value = 0.8
        for m in self.mesh.data.materials:
            m.use_nodes = True
            t = m.node_tree
            t.nodes.clear()
            out, b = t.nodes.new("ShaderNodeOutputMaterial"), t.nodes.new("ShaderNodeBsdfPrincipled")
            c, n, nm = (t.nodes.new(k) for k in ("ShaderNodeTexImage", "ShaderNodeTexImage", "ShaderNodeNormalMap"))
            c.image, n.image = self.image, bumps
            nm.inputs["Strength"].default_value = 0.6
            t.links.new(c.outputs[0], b.inputs["Base Color"])
            t.links.new(n.outputs[0], nm.inputs["Color"])
            t.links.new(nm.outputs[0], b.inputs["Normal"])
            b.inputs["Roughness"].default_value = 0.75
            t.links.new(b.outputs[0], out.inputs[0])
        self.mesh.data.materials.append(patch)
        self.shelf()

    def shelf(self):
        """Cloth that would hang through the shelf lies on it instead, spread away from the hips."""
        g = bpy.data.node_groups.new("shelf", 'GeometryNodeTree')
        g.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
        g.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
        n = lambda kind, op=None: (lambda k: (setattr(k, "operation", op) if op else None, k)[1])(g.nodes.new(kind))
        i, o, put, pos = n("NodeGroupInput"), n("NodeGroupOutput"), n("GeometryNodeSetPosition"), n("GeometryNodeInputPosition")
        cut = n("ShaderNodeSeparateXYZ")
        deep = n("ShaderNodeMath", 'SUBTRACT')          # how far below the shelf
        deep.inputs[0].default_value = 0.004
        self.spread = n("ShaderNodeVectorMath", 'DOT_PRODUCT')     # behind the hips or before them
        self.hipline = n("ShaderNodeMath", 'SUBTRACT')
        sign = n("ShaderNodeMath", 'SIGN')
        far = n("ShaderNodeMath", 'MULTIPLY')
        way = n("ShaderNodeVectorMath", 'SCALE')
        up = n("ShaderNodeCombineXYZ")
        lift = n("ShaderNodeMath", 'MULTIPLY')
        lift.inputs[1].default_value = 1.04
        add = n("ShaderNodeVectorMath", 'ADD')
        test = n("FunctionNodeCompare")
        test.data_type, test.operation = 'FLOAT', 'GREATER_THAN'
        test.inputs[1].default_value = 0
        L = g.links.new
        L(pos.outputs[0], cut.inputs[0]); L(cut.outputs[2], deep.inputs[1]); L(pos.outputs[0], self.spread.inputs[0])
        L(self.spread.outputs["Value"], self.hipline.inputs[0]); L(self.hipline.outputs[0], sign.inputs[0])
        L(sign.outputs[0], far.inputs[0]); L(deep.outputs[0], far.inputs[1])
        L(far.outputs[0], way.inputs["Scale"]); L(deep.outputs[0], lift.inputs[0]); L(lift.outputs[0], up.inputs[2])
        L(way.outputs[0], add.inputs[0]); L(up.outputs[0], add.inputs[1]); L(deep.outputs[0], test.inputs[0])
        L(i.outputs[0], put.inputs[0]); L(test.outputs[0], put.inputs["Selection"]); L(add.outputs[0], put.inputs["Offset"]); L(put.outputs[0], o.inputs[0])
        self.lay = way
        self.mesh.modifiers.new("shelf", 'NODES').node_group = g

    def studio(self, res, samples, scale):
        s = self.scene
        s.render.engine = 'CYCLES'
        s.cycles.samples, s.cycles.use_denoising = samples, True
        s.cycles.max_bounces = 3
        s.render.use_persistent_data = True
        s.render.film_transparent = True
        s.render.resolution_x, s.render.resolution_y = res
        s.view_settings.view_transform = 'Standard'
        s.render.image_settings.file_format = 'PNG'
        s.render.image_settings.color_mode = 'RGBA'
        w = bpy.data.worlds.new("room")
        s.world = w
        w.use_nodes = True
        w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.72, 0.85, 1)
        w.node_tree.nodes["Background"].inputs[1].default_value = 0.75
        cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
        s.collection.objects.link(cam)
        s.camera = cam
        cam.data.type, cam.data.ortho_scale = 'ORTHO', scale
        d = Vector((0, -math.cos(D(4)), math.sin(D(4))))
        cam.location = Vector((0, 0, 0.52)) + d * 6
        cam.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        for name, way, power, size, colour in (("key", (-0.6, -1, 1.1), 85, 1.6, (1, .95, .88)), ("rim", (0.9, 0.9, 1.0), 95, 1.2, (.8, .85, 1))):
            l = bpy.data.lights.new(name, 'AREA')
            l.energy, l.size, l.color = power, size, colour
            o = bpy.data.objects.new(name, l)
            s.collection.objects.link(o)
            v = Vector(way).normalized()
            o.location = Vector((0, 0, 0.45)) + v * 3
            o.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
        l = bpy.data.lights.new("magic", 'POINT')
        l.energy, l.color, l.shadow_soft_size = 0, (.35, 1, .25), 0.12
        self.magic = bpy.data.objects.new("magic", l)
        s.collection.objects.link(self.magic)

    def pose(self, p):
        """Pose the goblin. Every key of p is optional; see STAND for their meaning."""
        p = {**STAND, **p}
        at, Q, P = self.at, {}, {}
        yaw = Quaternion((0, 0, 1), D(p["yaw"]))
        hips = V3(p["hips"])
        base = at[B + "Pelvis"]
        Q["hip"] = yaw @ euler(*p["hip_turn"])
        world = lambda v: yaw @ V3(v)
        P[B + "Hip"] = world(hips)
        waist, chest, neck, head = (euler(*p[k]) for k in ("waist", "chest", "neck", "head"))
        q = {B + "Hip": Q["hip"], B + "Pelvis": Q["hip"]}
        q["root"], P["root"] = Quaternion(), Vector()
        q[B + "Waist"] = Q["hip"] @ euler(*(a * 0.4 for a in p["waist"]))
        q[B + "Spine01"] = Q["hip"] @ waist
        q[B + "Spine02"] = q[B + "Spine01"] @ chest
        q[B + "NeckTwist01"] = q[B + "Spine02"] @ euler(*(a * 0.5 for a in p["neck"]))
        q[B + "NeckTwist02"] = q[B + "Spine02"] @ neck
        q[B + "Head"] = q[B + "Spine02"] @ neck @ head
        q[B + "JawRoot"] = q[B + "Head"] @ Quaternion((1, 0, 0), D(p["jaw"]))

        def place(name):
            """Follow the chain up to find where a joint has moved to."""
            if name in P:
                return P[name]
            up = self.up[name]
            P[name] = place(up) + turned(up) @ (at[name] - at[up])
            return P[name]

        def turned(name):
            if name not in q:
                q[name] = turned(self.up[name])
            return q[name]

        # The whole body can tumble around its middle, and then rise or move.
        spin = yaw @ euler(p["spin"][0], 0, p["spin"][1]) @ yaw.inverted()
        core = world(hips + V3((0, 0, 0.10)))
        whole = Matrix.Translation(V3(p["lift"]) + core) @ spin.to_matrix().to_4x4() @ Matrix.Translation(-core)
        back_in, unspin = whole.inverted(), spin.inverted()
        plant = p.get("plant", {})

        def planted(limb, spot, *ways):
            """Pull a hand or foot towards a spot on the shelf. plant: limb -> (spot, how much, direction, direction)."""
            if limb not in plant:
                return (spot, *ways)
            to, w, *new = plant[limb]
            return (spot.lerp(back_in @ V3(to), w), *(a.normalized().lerp(unspin @ V3(b), w) for a, b in zip(ways, new)))

        self.ends = {}
        for side, x in (("L", 1), ("R", -1)):
            n = f"{B}{side}_"
            # -- arm --
            sh = p["shrug" + side]
            q[n + "Clavicle"] = q[B + "Spine02"] @ Quaternion((0, 1, 0), D(-x * sh[0])) @ Quaternion((0, 0, 1), D(-x * sh[1]))
            place(n + "Clavicle")
        # Arms are aimed from between the shoulders, level with the ground however far he leans.
        ahead = q[B + "Spine02"] @ V3((0, -1, 0))
        body = Quaternion((0, 0, 1), math.atan2(ahead.x, -ahead.y))
        joints = [place(f"{B}{side}_Upperarm") for side in "LR"]
        middle, was = (joints[0] + joints[1]) / 2, (at[B + "L_Upperarm"] + at[B + "R_Upperarm"]) / 2
        for side, x in (("L", 1), ("R", -1)):
            n = f"{B}{side}_"
            root = place(n + "Upperarm")
            c = p["arm" + side]
            mirror = lambda v: V3((x * v[0], v[1], v[2]))
            goal = middle + body @ (mirror(c["at"]) - was)
            pole = body @ mirror(c["elbow"])
            goal, point, palm = planted("arm" + side, goal, body @ mirror(c["point"]), body @ mirror(c["palm"]))
            l1, l2 = (at[n + "Forearm"] - at[n + "Upperarm"]).length, (at[n + "Hand"] - at[n + "Forearm"]).length
            mid, end = reach(root, goal, pole, l1, l2)
            fold = (mid - root).cross(end - mid)
            if fold.length < 1e-6:
                fold = V3((0, 0, 1))
            axis = V3((0, 0, -x))                       # the elbow's hinge while the arms are spread
            full = turn(((x, 0, 0), axis), (mid - root, fold))
            q[n + "Upperarm"] = full
            swing = (q[n + "Clavicle"] @ V3((x, 0, 0))).rotation_difference(mid - root) @ q[n + "Clavicle"]
            q[n + "UpperarmTwist01"] = swing.slerp(full, 0.35)
            q[n + "UpperarmTwist02"] = swing.slerp(full, 0.8)
            fore = turn(((x, 0, 0), axis), (end - mid, fold))
            q[n + "Forearm"] = fore
            hand = turn(((x, 0, 0), (0, 0, -1)), (point, palm))
            q[n + "Hand"] = hand
            lay = (fore @ V3((x, 0, 0))).rotation_difference(hand @ V3((x, 0, 0))).inverted() @ hand      # its roll alone
            q[n + "ForearmTwist01"] = fore.slerp(lay, 0.35)
            q[n + "ForearmTwist02"] = fore.slerp(lay, 0.75)
            P[n + "Forearm"], P[n + "Hand"] = mid, end
            curl = c["fist"]
            for k, amount in (("Index1", 62), ("Index2", 80), ("Index3", 60)):
                up = self.up[n + k]
                q[n + k] = turned(up) @ Quaternion((0, 1, 0), D(x * amount * curl))
            for k, amount in (("Thumb1", 22), ("Thumb2", 34), ("Thumb3", 34)):
                up = self.up[n + k]
                q[n + k] = turned(up) @ Quaternion(V3((0.45, x * 0.6, 0.65)).normalized(), D(amount * curl))
            across = hand @ V3((0, -1, 0))                # towards the thumb
            grip = end + hand @ V3((x * 0.083, 0.004, -0.030))
            self.ends[side] = (grip, across, hand @ V3((x, 0, 0)), hand @ V3((0, 0, -1)))
            # -- leg --
            c = p["leg" + side]
            root = place(n + "Thigh")
            goal, toe, sole = planted("leg" + side, world(mirror(c["at"])), world(mirror(c["toe"])), world(mirror(c["sole"])))
            l1, l2 = (at[n + "Calf"] - at[n + "Thigh"]).length, (at[n + "Foot"] - at[n + "Calf"]).length
            mid, end = reach(root, goal, world(mirror(c["knee"])), l1, l2)
            r1, r2 = at[n + "Calf"] - at[n + "Thigh"], at[n + "Foot"] - at[n + "Calf"]
            hinge = (mid - root).cross(end - mid)
            if hinge.length < 1e-6:
                hinge = world((1, 0, 0))
            q[n + "Thigh"] = turn((r1, r1.cross(r2)), (mid - root, hinge))
            q[n + "Calf"] = turn((r2, r1.cross(r2)), (end - mid, hinge))
            swing = (Q["hip"] @ r1).rotation_difference(mid - root) @ Q["hip"]
            q[n + "ThighTwist01"] = swing.slerp(q[n + "Thigh"], 0.4)
            q[n + "ThighTwist02"] = swing.slerp(q[n + "Thigh"], 0.85)
            foot = turn(((0, -1, 0), (0, 0, -1)), (toe, sole))
            q[n + "Foot"] = foot
            q[n + "CalfTwist02"] = q[n + "Calf"].slerp(foot, 0.25)
            q[n + "ToeBase"] = foot @ Quaternion((1, 0, 0), D(-c.get("bend", 0)))
            P[n + "Calf"], P[n + "Foot"] = mid, end
        done = {}
        for name in self.order:
            m = turned(name).to_matrix().to_4x4() @ self.rest[name].to_3x3().to_4x4()
            m.translation = place(name)
            done[name] = m
            up = self.up[name]
            local = self.rest[up].inverted() @ self.rest[name] if up else self.rest[name]
            self.arm.pose.bones[name].matrix_basis = local.inverted() @ (done[up].inverted() @ m if up else m)
        self.set_knife(p["knife"])
        for o in (self.arm, self.mesh):
            o.matrix_world = whole
        self.knife.matrix_world = whole @ self.knife.matrix_world
        self.mesh.modifiers["shelf"].show_render = not any(p["spin"]) and not any(p["lift"])
        back = yaw @ V3((0, 1, 0))
        self.spread.inputs[1].default_value = back
        self.lay.inputs[0].default_value = back * 0.12
        self.hipline.inputs[1].default_value = back.dot(P[B + "Hip"]) - 0.02
        g = p["glow"]
        self.magic.data.energy = g[0] * 4
        palm = self.ends["L"]
        self.magic.location = palm[0] + palm[3] * 0.075 if g[0] else V3((0, 0, -9))
        self.glow = (g[0], tuple(self.magic.location))

    def held(self, side, grip=0.0):
        """Where the knife is when that hand holds it: middle of the grip, blade way, edge way."""
        at, across, point, palm = self.ends[side]
        return at + across * grip, (across + point * 0.12).normalized(), point

    def set_knife(self, k):
        """k: 'L' or 'R' for a hand, or (place, blade way, edge way) in the air, or None to hide it."""
        self.knife.hide_render = k is None
        if k is None:
            return
        at, blade, edge = self.held(k) if isinstance(k, str) else (V3(v) for v in k)
        m = turn(((0, 0, 1), (1, 0, 0)), (blade, edge)).to_matrix().to_4x4()
        m.translation = at
        self.knife.matrix_world = m

    def render(self, path):
        self.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)


# Poses. Arm and leg places are for the left side, and are mirrored for the right one: +x is
# outwards, -y is ahead, z is up. Arm places move with the chest; leg places stay on the ground.
def arm(at, elbow=(0.5, 0.8, -0.6), point=(0.1, -1, -0.3), palm=(-1, 0, 0), fist=0.35):
    return dict(at=at, elbow=elbow, point=point, palm=palm, fist=fist)


def leg(at, knee=(0.15, -1, 0), toe=(0.18, -1, 0), sole=(0, 0, -1), bend=0):
    return dict(at=at, knee=knee, toe=toe, sole=sole, bend=bend)


STAND = dict(
    yaw=0, hips=(0, 0, 0.365), hip_turn=(0, 0, 0),      # turns are (lean forward, turn left, tip left)
    waist=(6, 0, 0), chest=(8, 0, 0), neck=(4, 0, 0), head=(-12, 0, 0), jaw=0,
    shrugL=(0, 0), shrugR=(0, 0),
    armL=arm((0.21, -0.07, 0.37), point=(0.15, -0.35, -1), palm=(-1, 0, 0.1)),
    armR=arm((0.21, -0.07, 0.37), point=(0.15, -0.35, -1), palm=(-1, 0, 0.1)),
    legL=leg((0.095, 0.0, 0.043)), legR=leg((0.095, 0.0, 0.043)),
    knife="R", glow=(0,), spin=(0, 0), lift=(0, 0, 0))   # spin: head over heels forward, sideways to its left
SIT = dict(
    STAND, yaw=12, hips=(0, 0.10, 0.085), hip_turn=(-6, 0, 0), waist=(14, 0, 0), chest=(8, 0, 0), neck=(2, 0, 0), head=(-10, 0, 0),
    armL=arm((0.13, -0.20, 0.42), elbow=(0.9, 0.3, -0.8), point=(-0.25, -1, 0.15), palm=(0, 0.1, 1), fist=0.35),
    armR=arm((0.13, -0.20, 0.42), elbow=(0.9, 0.3, -0.8), point=(-0.25, -1, 0.15), palm=(0, 0.1, 1), fist=0.85),
    legL=leg((0.02, -0.085, 0.045), knee=(1, -0.6, 0.25), toe=(-0.9, -0.45, 0.0), sole=(-0.2, 0.5, -0.8)),
    legR=leg((0.02, -0.145, 0.040), knee=(1, -0.6, 0.25), toe=(-0.9, -0.45, 0.0), sole=(-0.2, 0.5, -0.8)))
