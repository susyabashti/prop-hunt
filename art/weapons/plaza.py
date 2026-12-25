"""Render the sunlit plaza that weapons are inspected in.

python plaza.py env out.hdr       360 degree light map, without the sun itself
python plaza.py backdrop out.png  the soft-focus view behind the weapon

World axes match the viewer: Blender +X is towards the player, +Y is screen right, +Z is up.
The sun, sky and paint colours come from the shared art foundations.
"""
import math
import random
import sys

import bpy
import mathutils

mode, out = sys.argv[1], sys.argv[2]
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
random.seed(7)
NEAR = 0.62 if mode == "env" else 1.0  # closer walls give the metal more to reflect
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]


def mat(name, color, rough=0.8, noise=0.12, scale=3.0, metal=0.0, emit=0.0, cobble=False, stripes=None):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    c = lin(color)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.3, 0.7
    r.color_ramp.elements[0].color = [v * (1 - noise * 2) for v in c] + [1]
    r.color_ramp.elements[1].color = [min(1, v * (1 + noise)) for v in c] + [1]
    nt.links.new(n.outputs["Fac"], r.inputs[0])
    col = r.outputs[0]
    if cobble:
        v = nt.nodes.new("ShaderNodeTexVoronoi")
        v.feature = "DISTANCE_TO_EDGE"
        v.inputs["Scale"].default_value = 4.2
        nt.links.new(tc.outputs["Object"], v.inputs["Vector"])
        k = nt.nodes.new("ShaderNodeValToRGB")
        k.color_ramp.elements[0].color = (.35, .3, .28, 1)
        k.color_ramp.elements[1].position = .12
        nt.links.new(v.outputs["Distance"], k.inputs[0])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs[0].default_value = 1
        nt.links.new(col, mx.inputs[6]); nt.links.new(k.outputs[0], mx.inputs[7])
        col = mx.outputs[2]
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .6
        nt.links.new(k.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
    if stripes:
        w = nt.nodes.new("ShaderNodeTexWave")
        w.bands_direction = "Y"
        w.inputs["Scale"].default_value = stripes
        nt.links.new(tc.outputs["Object"], w.inputs["Vector"])
        k = nt.nodes.new("ShaderNodeValToRGB")
        k.color_ramp.interpolation = "CONSTANT"
        k.color_ramp.elements[1].position = .5
        k.color_ramp.elements[0].color = [*c, 1]
        k.color_ramp.elements[1].color = [*lin("#f2e2c4"), 1]
        nt.links.new(w.outputs["Fac"], k.inputs[0])
        col = k.outputs[0]
    nt.links.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = [*c, 1]
        b.inputs["Emission Strength"].default_value = emit
    return m


M = dict(
    plaster=[mat("p1", "#e6d5b8"), mat("p2", "#e0b48c"), mat("p3", "#dcae9a"), mat("p4", "#ead9a8")],
    roof=mat("roof", "#bf7450", .85, .2, 6), cobble=mat("cobble", "#a0978a", .7, .2, 2, cobble=True),
    stone=mat("stone", "#b9ae9c", .8), dark=mat("dark", "#3a2c28", .6), teal=mat("teal", "#1f8f88", .55),
    cobalt=mat("cobalt", "#2b63c6", .5), olive=mat("olive", "#8b9560", .8, .35, 8), wood=mat("wood", "#a9835c", .7, .2, 5),
    red=mat("red", "#c5352b", .8, stripes=1.15), blue=mat("blue", "#2b63c6", .8, stripes=1.0),
    glass=mat("glass", "#4a6fa5", .08), brass=mat("brass", "#e2a93b", .25, metal=1), lamp=mat("lamp", "#ffc46a", .5, emit=5),
    water=mat("water", "#7fa3a8", .04), flower=mat("flower", "#e4502b", .8, .4, 20))


def box(cx, cy, cz, sx, sy, sz, m, bevel=0.05, rot=0.0, piv=(0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width, b.segments = bevel, 3
    o.data.materials.append(m)
    p = mathutils.Matrix.Rotation(rot, 4, "Z") @ mathutils.Vector((cx, cy, cz))
    o.location = (p.x, p.y, p.z)
    o.rotation_euler = (0, 0, rot)
    return o


def ball(x, y, z, r, m, squash=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z), segments=24, ring_count=12)
    o = bpy.context.object
    o.scale.z = squash
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def cyl(x, y, z, r, h, m, bevel=.04):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=(x, y, z), vertices=40)
    o = bpy.context.object
    b = o.modifiers.new("b", "BEVEL"); b.width, b.segments = bevel, 3
    o.data.materials.append(m)
    return o


def house(ang, dist, width, height, paint, awn=None, arch=True):
    """A facade facing the centre of the plaza, at an angle around it."""
    a = math.radians(ang)
    dist *= NEAR
    B = lambda dx, y, z, sx, sy, sz, m, bv=.05: box(-(dist + dx), y, z, sx, sy, sz, m, bv, a)
    B(2, 0, height / 2, 4, width, height, paint, .12)
    B(1.9, 0, height + .16, 4.8, width + .5, .32, M["roof"], .12)
    n = int(width / .42)
    for i in range(n):
        B(-.55, -width / 2 + (i + .5) * width / n, height + .28, .9, .3, .3, M["roof"], .12)
    B(-.03, 0, .35, .2, width + .1, .7, M["stone"], .06)
    bays = max(2, int(width / 2.1))
    for i in range(bays):
        y = -width / 2 + (i + .5) * width / bays
        for z in ([3.6, 6.0] if height > 6.5 else [3.6]):
            B(-.02, y, z, .16, 1.0, 1.35, M["stone"], .06)
            B(-.08, y, z, .12, .78, 1.12, M["glass"], .02)
            sh = M[random.choice(["teal", "cobalt", "olive"])]
            for s in (-1, 1):
                B(-.12, y + s * .74, z, .1, .5, 1.25, sh, .03)
            if random.random() < .6:
                B(-.3, y, z - .8, .4, 1.1, .22, M["wood"], .04)
                for k in range(5):
                    p = mathutils.Matrix.Rotation(a, 4, "Z") @ mathutils.Vector((-(dist - .32), y - .45 + k * .22, z - .6))
                    ball(p.x, p.y, p.z, .16, M["flower" if k % 2 else "olive"])
        if arch and i % 2 == 0:
            B(-.04, y, 1.15, .2, 1.3, 2.3, M["stone"], .1)
            B(-.1, y, 1.05, .16, .98, 2.05, M["teal" if i else "wood"], .06)
        else:
            B(-.05, y, 1.5, .16, 1.3, 1.2, M["dark"], .05)
    if awn:
        o = B(-.75, 0, 2.75, 1.7, width * .62, .09, M[awn], .03)
        o.rotation_euler = mathutils.Euler((0, math.radians(-22), a), "ZYX").to_matrix().to_euler()
        for s in (-1, 1):
            B(-1.45, s * width * .29, 1.2, .09, .09, 2.4, M["wood"], .02)


bpy.ops.mesh.primitive_plane_add(size=80)
bpy.context.object.data.materials.append(M["cobble"])
P = M["plaster"]
house(0, 13, 8.5, 6.2, P[0], "red")
house(-36, 13.5, 7, 7.6, P[1])
house(37, 13.5, 7, 5.6, P[3], "blue")
house(-72, 12, 8, 6.0, P[2], "blue")
house(75, 11.5, 8, 7.8, P[0], "red")
house(112, 11, 7.5, 5.4, P[1])
house(-112, 11, 7.5, 5.2, P[3])
house(150, 12, 7.5, 5.8, P[2], "red")
house(-150, 12, 7.5, 4.4, P[0], "blue")
house(180, 15, 6, 7.2, P[3])
# fountain, pots, trees, barrels
cyl(-7.4, 2.7, .35, 1.7, .7, M["stone"], .12); cyl(-7.4, 2.7, .66, 1.5, .12, M["water"], .02)
cyl(-7.4, 2.7, 1.0, .28, 1.5, M["stone"], .08); cyl(-7.4, 2.7, 1.7, .75, .2, M["stone"], .08); ball(-7.4, 2.7, 2.0, .25, M["stone"])
for x, y in ((-9.5, -3.4), (-8, -5.2), (-5.5, 6.6), (5, -7.2), (7, 5.5), (-10.4, 6.2)):
    x, y = x * NEAR, y * NEAR
    cyl(x, y, .4, .42, .8, M["roof"], .12)
    cyl(x, y, 1.2, .07, 1.0, M["wood"])
    for k in range(6):
        ball(x + random.uniform(-.4, .4), y + random.uniform(-.4, .4), 1.9 + random.uniform(-.25, .5), random.uniform(.35, .55), M["olive"])
for x, y in ((-10.2, -1.6), (-9.6, -1.0), (6, -4), (-7.9, 5.4)):
    x, y = x * NEAR, y * NEAR
    cyl(x, y, .5, .42, 1.0, M["wood"], .1)
    for z in (.2, .8):
        cyl(x, y, z, .435, .1, M["brass"], .02)
for x, y in ((-10.8, .6), (-6, -7), (3, 8), (8, -2)):
    x, y = x * NEAR, y * NEAR
    box(x, y, .35, .8, .8, .7, M["wood"], .05, random.random())
for ang in range(20, 360, 40):
    a, q = math.radians(ang), 10.6 * NEAR * .92
    cyl(-q * math.cos(a), -q * math.sin(a), 1.5, .06, 3.0, M["dark"], .02)
    ball(-q * math.cos(a), -q * math.sin(a), 3.1, .2, M["lamp"], 1.2)

# light: 4800 K sun, 34 degrees up, front left of the player's view
el, az = math.radians(34), math.radians(40)
sun = bpy.data.lights.new("sun", "SUN")
sun.energy, sun.angle = 5.2, math.radians(1.2)
sun.color = lin("#ffe0c5")
so = bpy.data.objects.new("sun", sun)
sc.collection.objects.link(so)
to_sun = mathutils.Vector((math.cos(az) * math.cos(el), -math.sin(az) * math.cos(el), math.sin(el)))
so.rotation_euler = to_sun.to_track_quat("Z", "Y").to_euler()
w = bpy.data.worlds.new("w")
sc.world = w
nt = w.node_tree
bg = nt.nodes.get("Background") or nt.nodes.new("ShaderNodeBackground")
tc = nt.nodes.new("ShaderNodeTexCoord")
sx = nt.nodes.new("ShaderNodeSeparateXYZ")
cr = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(tc.outputs["Generated"], sx.inputs[0])
nt.links.new(sx.outputs[2], cr.inputs[0])
nt.links.new(cr.outputs[0], bg.inputs[0])
e = cr.color_ramp
e.elements[0].color = [*[v * 1.25 for v in lin("#f3dcbc")], 1]
e.elements[1].color = [*lin("#5f7db8"), 1]
m1 = e.elements.new(.22); m1.color = [*[v * 1.1 for v in lin("#cbc9d2")], 1]
m2 = e.elements.new(.5); m2.color = [*lin("#88a2d2"), 1]
bg.inputs[1].default_value = 1.15
# warm glow in the sky around the sun, so glossy finishes get a broad soft highlight
dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
dot.inputs[1].default_value = to_sun
nt.links.new(tc.outputs["Generated"], dot.inputs[0])
glow = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(dot.outputs["Value"], glow.inputs[0])
g = glow.color_ramp
g.interpolation = "EASE"
g.elements[0].position, g.elements[0].color = .80, (0, 0, 0, 1)
g.elements[1].position, g.elements[1].color = .985, (*lin("#ffe0c5"), 1)
bg2 = nt.nodes.new("ShaderNodeBackground"); bg2.inputs[1].default_value = 7.0 if mode == "env" else 1.0
nt.links.new(glow.outputs[0], bg2.inputs[0])
add = nt.nodes.new("ShaderNodeAddShader")
nt.links.new(bg.outputs[0], add.inputs[0]); nt.links.new(bg2.outputs[0], add.inputs[1])
nt.links.new(add.outputs[0], nt.nodes["World Output"].inputs[0] if "World Output" in nt.nodes else nt.nodes.new("ShaderNodeOutputWorld").inputs[0])

cam = bpy.data.cameras.new("cam")
co = bpy.data.objects.new("cam", cam)
sc.collection.objects.link(co)
sc.camera = co
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 6
if mode == "env":
    cam.type = "PANO"
    cam.panorama_type = "EQUIRECTANGULAR"
    co.location = (0, 0, 1.5)
    co.rotation_euler = (math.radians(90), 0, 0)
    sc.render.resolution_x, sc.render.resolution_y = int(1024 * scale), int(512 * scale)
    sc.cycles.samples = 64
    sc.render.image_settings.file_format = "HDR"
else:
    cam.lens = 50
    co.location = (2.2, 0, 1.55)
    co.rotation_euler = (math.radians(91.5), 0, math.radians(90))
    cam.dof.use_dof = True
    cam.dof.focus_distance = 1.6
    cam.dof.aperture_fstop = .8
    sc.render.resolution_x, sc.render.resolution_y = int(1920 * scale), int(1200 * scale)
    sc.cycles.samples = 48
    sc.view_settings.view_transform = "AgX"
    sc.render.image_settings.file_format = "PNG"
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
