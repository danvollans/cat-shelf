"""Render the shelf that --shelves project draws: python draw_shelf.py OUT_DIR

A strip of wood, seen from the front, and one curved iron bracket: dark for a lit wall, and lighter
for --look inverted, where black would not show. All measures are in board thicknesses.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

LONG, PX = 40, 48                   # length of the strip, and pixels per thickness
TURN = math.radians(38)             # the brackets are seen a little from the side, or they would be plain bars

out = os.path.abspath(sys.argv[-1])
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.engine, S.cycles.samples, S.cycles.use_denoising = 'CYCLES', 96, True
S.render.film_transparent = True
S.render.image_settings.file_format, S.render.image_settings.color_mode = 'PNG', 'RGBA'
S.view_settings.view_transform = 'Standard'
S.world = bpy.data.worlds.new("w")
S.world.color = (0.30, 0.30, 0.31)


def link(ob):
    S.collection.objects.link(ob)
    return ob


def extrude(name, outline, a, b, place):
    """A solid with this outline, from a to b along the third direction."""
    n = len(outline)
    V = [place(u, v, w) for w in (a, b) for u, v in outline]
    F = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    F += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    ob = link(bpy.data.objects.new(name, me))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent()
    bpy.ops.object.mode_set(mode='OBJECT')
    ob.select_set(False)
    return ob


def material(name, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    return m, m.node_tree, b


def sun(x, y, z, power, soft=0.3):
    d = bpy.data.lights.new("sun", 'SUN')
    d.energy, d.angle = power, soft
    o = link(bpy.data.objects.new("sun", d))
    o.rotation_euler = Vector((x, y, z)).to_track_quat('Z', 'Y').to_euler()
    return o


def shoot(name, x, z, w, h):
    cam = S.camera
    cam.location = (x, -60, z)
    cam.data.ortho_scale = max(w, h)
    S.render.resolution_x, S.render.resolution_y = round(w * PX), round(h * PX)
    S.render.filepath = os.path.join(out, name)
    bpy.ops.render.render(write_still=True)


S.camera = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")))
S.camera.data.type = 'ORTHO'
S.camera.data.clip_end = 200
S.camera.rotation_euler = (math.pi / 2, 0, 0)

# -- the board: the front edge has a shaped profile, as cut with a router --
edge = [(0.10, 0.0), (0.03, -0.03), (0.0, -0.10), (0.0, -0.30), (0.05, -0.33), (0.10, -0.36)]
edge += [(0.10 + 0.22 * math.sin(t), -0.36 - 0.34 * (1 - math.cos(t)) / 1.0) for t in (0.3, 0.6, 0.9, 1.2, 1.5)]
edge += [(0.36, -0.72), (0.36, -0.78), (0.30, -0.82), (0.30, -0.95), (0.36, -1.0), (4, -1.0), (4, 0)]
board = extrude("board", edge, -LONG / 2 - 1, LONG / 2 + 1, lambda y, z, x: (x, y, z))
wood, t, b = material("wood", 0.42)
new = t.nodes.new
co = new("ShaderNodeTexCoord")


def noise(scale, size, detail, warp=0.0):
    mp, no = new("ShaderNodeMapping"), new("ShaderNodeTexNoise")
    mp.inputs["Scale"].default_value = scale
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = size, detail
    no.inputs["Distortion"].default_value = warp
    t.links.new(co.outputs["Object"], mp.inputs[0])
    t.links.new(mp.outputs[0], no.inputs["Vector"])
    return no.outputs["Fac"]


def ramp(fac, *stops):
    r = new("ShaderNodeValToRGB")
    while len(r.color_ramp.elements) < len(stops):
        r.color_ramp.elements.new(0.5)
    for e, (at, c) in zip(r.color_ramp.elements, stops):
        e.position, e.color = at, (*c, 1)
    t.links.new(fac, r.inputs[0])
    return r.outputs[0]


def times(a, c):
    m = new("ShaderNodeMix")
    m.data_type, m.blend_type = 'RGBA', 'MULTIPLY'
    m.inputs["Factor"].default_value = 1
    t.links.new(a, m.inputs[6])
    t.links.new(c, m.inputs[7])
    return m.outputs[2]


bands = ramp(noise((0.10, 1.2, 2.6), 1.5, 4, 0.8), (0.30, (0.14, 0.060, 0.027)), (0.48, (0.30, 0.145, 0.066)), (0.68, (0.43, 0.225, 0.110)))
streaks = ramp(noise((0.22, 5, 13), 2.0, 7, 0.3), (0.34, (0.42, 0.36, 0.32)), (0.52, (1, 1, 1)))
pores = ramp(noise((0.9, 20, 42), 2.2, 3), (0.36, (0.50, 0.44, 0.40)), (0.46, (1, 1, 1)))
t.links.new(times(times(bands, streaks), pores), b.inputs["Base Color"])
board.data.materials.append(wood)
lamps = [sun(-0.5, -0.9, 1.3, 4.2), sun(0.6, -1, 0.1, 2.0)]
shoot("board.png", 0, -0.5, LONG, 1)
board.hide_render = True

# -- the bracket: a leg on the wall, an arm under the board and a curved brace --
arc = lambda cx, cz, r, a0, a1, n=24: [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cz + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
                                       for i in range(n + 1)]
DEEP, TALL, THICK, WIDE = 3.5, 5.0, 0.42, 1.0
# y runs from the wall (0) to the room, z down from the board
brace = arc(DEEP - 0.35, -3.1, 2.55, 90, 180) + [(0.2, -3.1), (0.2, -0.2), (DEEP - 0.35, -0.2)]
# seen from the side this is a filled corner with a round cut-out
iron, t, b = material("iron", 0.40)
b.inputs["Specular IOR Level"].default_value = 0.5
axis = bpy.data.objects.new("axis", None)
link(axis)


def piece(name, outline, wide):
    ob = extrude(name, outline, -wide / 2, wide / 2, lambda y, z, x: (x, -y, z))
    ob.data.materials.append(iron)
    ob.parent = axis
    bev = ob.modifiers.new("soft edges", 'BEVEL')
    bev.width, bev.segments, bev.limit_method = 0.07, 3, 'ANGLE'
    return ob


leg = [(0, 0), (THICK, 0), (THICK, -TALL + 0.35)] + arc(0.07, -TALL + 0.35, 0.35, 0, -90, 6) + [(0, -TALL)]
arm = [(0, 0), (DEEP, 0)] + arc(DEEP, -0.21, 0.21, 90, -90, 8) + [(0, -THICK)]
piece("leg", leg, WIDE)
piece("arm", arm, WIDE)
piece("brace", brace, WIDE * 0.62)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.17, location=(0, -THICK, 0.75 - TALL), segments=24, ring_count=12)
screw = bpy.context.object
screw.scale.y = 0.35
screw.data.materials.append(iron)
screw.parent = axis
bpy.ops.object.shade_smooth()
axis.rotation_euler.z = -TURN
for o in lamps:
    bpy.data.objects.remove(o)
sun(-0.9, -0.8, 0.9, 2.2)
sun(1.0, -0.6, 0.2, 1.2)
for name, colour in (("bracket.png", 0.020), ("bracket_light.png", 0.22)):
    b.inputs["Base Color"].default_value = (colour, colour, colour * 1.06, 1)
    shoot(name, -1.0, -2.6, 4.4, 5.4)
