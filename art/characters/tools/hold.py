"""Stand a Hunter with a weapon in both hands."""
import bpy
import numpy as np
from mathutils import Matrix, Vector

import rig as ch

unit = lambda v: np.asarray(v, float) / np.linalg.norm(v)


def triple(a, b):
    """A frame from a main direction and a second one."""
    a = unit(a)
    b = unit(np.asarray(b, float) - a * (np.asarray(b, float) @ a))
    return np.stack([a, b, np.cross(a, b)], 1)


def put(pb, R, head):
    """Turn a pose bone by R away from its rest direction and stand it at head (all in the skeleton's space)."""
    m = Matrix((R @ np.array(pb.bone.matrix_local.to_3x3())).tolist()).to_4x4()
    m.translation = Vector(head)
    pb.matrix = m
    bpy.context.view_layer.update()


def hand_frame(b, s):
    """Rest directions of a hand: along it, index to little finger, and out of the back."""
    at = lambda n: np.array(b[f"{n}_{s}"].bone.head_local)
    al, kn = unit(at("middle_01") - at("hand")), unit(at("pinky_01") - at("index_01"))
    back = unit(np.cross(al, kn))
    if back[0] * (1 if s == "l" else -1) < 0:
        back = -back
    return al, kn, back


def reach(ao, s, palm, along, back, elbow, grip=0.078, thick=0.022):
    """Bring a hand to a point: palm = where the middle of the palm goes, along = wrist to knuckles, back = out of the back of the hand."""
    b = ao.pose.bones
    bpy.context.view_layer.update()
    al, kn, bk = hand_frame(b, s)
    Rh = triple(along, back) @ triple(al, bk).T
    fwd, out = Rh @ al, Rh @ bk
    wrist = np.asarray(palm, float) - fwd * grip + out * thick
    up, lo, hd = b["upperarm_" + s], b["lowerarm_" + s], b["hand_" + s]
    S = np.array(up.matrix.translation)
    r = lambda q: np.array(q.bone.head_local)
    u0, l0 = r(lo) - r(up), r(hd) - r(lo)
    a, c = np.linalg.norm(u0), np.linalg.norm(l0)
    d = wrist - S
    n = np.linalg.norm(d)
    if n > (a + c) * 0.995:
        print(f"arm {s} is {100 * (n - a - c):.1f} cm short")
        d *= (a + c) * 0.995 / n
        n = (a + c) * 0.995
        wrist = S + d
    x = (a * a - c * c + n * n) / (2 * n)
    y = np.sqrt(max(a * a - x * x, 0))
    e = np.asarray(elbow, float) - S
    side = unit(e - d * (e @ d) / (d @ d))
    E = S + d / n * x + side * y
    h0 = np.cross(u0, l0)
    ht = np.cross(E - S, wrist - E)
    Ru = triple(E - S, ht) @ triple(u0, h0).T
    Rl = triple(wrist - E, ht) @ triple(l0, h0).T
    # the forearm takes half of the hand's twist, as in a real arm
    ax = unit(wrist - E)
    T = Rh @ Rl.T
    q = Matrix(T.tolist()).to_quaternion()
    tw = 2 * np.arctan2(np.dot(np.array(q.axis) * np.sin(q.angle / 2), ax), np.cos(q.angle / 2))
    tw = (tw + np.pi) % (2 * np.pi) - np.pi
    Rl = np.array(Matrix.Rotation(tw * 0.55, 3, Vector(ax))) @ Rl
    put(up, Ru, S)
    put(lo, Rl, E)
    put(hd, Rh, wrist)
    return dict(wrist=wrist, elbow=E, twist=np.degrees(tw))


def fingers(ao, s, bends, thumb=(20, 20, 10), spread=0):
    """bends: finger -> three angles towards the palm."""
    b = ao.pose.bones
    al, kn, bk = hand_frame(b, s)
    f = unit(np.array(b["middle_02_" + s].bone.head_local) - np.array(b["middle_01_" + s].bone.head_local))
    k = 1 if np.cross(kn, f) @ -bk > 0 else -1
    t = {}
    for n, a in bends.items():
        for j, d in enumerate(a):
            t[f"{n}_0{j + 1}_{s}"] = [(kn, k * d)]
    for j, d in enumerate(thumb):
        t[f"thumb_0{j + 1}_{s}"] = [(kn, k * d * 0.6), (al, (1 if s == "l" else -1) * d * 0.5)]
    ch.pose(ao, t)


def rifle(ao, gun, grip, muzzle, roll=0.0):
    """gun: root object whose own space has +Z (glTF) forward, that is -Y here. Hands go to its sockets."""
    f = unit(muzzle)
    up = unit(np.array([0, 0, 1.0]) - f * f[2])
    right = np.cross(f, up)
    a = np.radians(roll)
    up, right = up * np.cos(a) + right * np.sin(a), right * np.cos(a) - up * np.sin(a)
    # columns: where the gun's x, y, z go; its forward is -y
    R = np.stack([np.cross(-f, up), -f, up], 1)
    sg, ss = (np.array(next(o for o in gun["parts"] if o.name.startswith(n)).matrix_world.translation) for n in ("socket-grip", "socket-support"))
    root = gun["root"]
    t = np.asarray(grip, float) - R @ sg
    M = Matrix(R.tolist()).to_4x4()
    M.translation = Vector(t)
    root.matrix_world = M @ root.matrix_world
    bpy.context.view_layer.update()
    support = R @ ss + t
    return dict(f=f, up=up, right=right, grip=np.asarray(grip, float), support=support)


def zones(path):
    """Mesh name -> zone number per point, straight from the file (the importer squeezes them into a colour)."""
    import json
    import struct
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    g, blob = json.loads(b[20:20 + n]), b[28 + n:]
    out = {}
    for m in g["meshes"]:
        a = m["primitives"][0]["attributes"]
        if "_ZONE" in a:
            q = g["accessors"][a["_ZONE"]]
            v = g["bufferViews"][q["bufferView"]]
            t = np.dtype({5121: "u1", 5123: "<u2", 5126: "<f4"}[q["componentType"]])
            o = v.get("byteOffset", 0) + q.get("byteOffset", 0)
            w = v.get("byteStride", t.itemsize)
            out[m["name"]] = np.ndarray((q["count"],), t, blob, o, (w,)).astype(np.float32)
    return out


def bring_gun(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    root = next(o for o in new if o.name.startswith("AK-47"))
    keep, stack = [], [root]
    while stack:
        q = stack.pop()
        keep.append(q)
        stack += list(q.children)
    root.parent = None
    root.matrix_world = Matrix()
    for o in new:
        if o not in keep:
            bpy.data.objects.remove(o)
    Z = zones(path)
    for o in keep:
        o.animation_data_clear()
        if o.type == "MESH":
            z = Z[o.name.split(".")[0]]
            assert len(z) == len(o.data.vertices), o.name
            o.data.attributes.new("zone", "FLOAT", "POINT").data.foreach_set("value", z)
    bpy.context.view_layer.update()
    return dict(root=root, parts=keep)


def ready(ao, gunfile):
    """The rifle across the chest, muzzle low and to his left."""
    g = bring_gun(gunfile)
    gun_material(g["parts"])
    p = rifle(ao, g, (-0.115, -0.265, 1.215), (0.78, -0.42, -0.36), roll=0)
    f, up, right = p["f"], p["up"], p["right"]
    # right hand: palm against the right side of the grip, knuckles forward
    a = reach(ao, "r", p["grip"], f * 0.86 - up * 0.30 + right * 0.0, right, (-0.42, 0.10, 1.10), grip=0.075, thick=0.030)
    # left hand: palm under the fore-end
    b = reach(ao, "l", p["support"] - up * 0.020, right * 0.80 + f * 0.42 + up * 0.15, -up * 0.92 - right * 0.35, (0.42, -0.10, 1.02), grip=0.080, thick=0.024)
    print("twist", round(a["twist"]), round(b["twist"]))
    fingers(ao, "r", {"index": (25, 30, 10), "middle": (62, 68, 35), "ring": (66, 70, 35), "pinky": (68, 70, 35)}, (25, 30, 20))
    fingers(ao, "l", {k: (38 + 3 * i, 48, 28) for i, k in enumerate(("index", "middle", "ring", "pinky"))}, (10, 15, 10))
    return g


def gun_material(parts):
    """Blued steel and lacquered wood, by the zone numbers in the weapon file (1 = furniture, 3 = grip)."""
    m = bpy.data.materials.new("rifle")
    m.use_nodes = True
    t = m.node_tree
    N, L = t.nodes.new, t.links.new
    b = t.nodes["Principled BSDF"]
    z = N("ShaderNodeAttribute")
    z.attribute_name = "zone"
    wood = N("ShaderNodeMath")
    wood.operation = "COMPARE"
    wood.inputs[1].default_value, wood.inputs[2].default_value = 1, 0.4
    L(z.outputs["Fac"], wood.inputs[0])
    co = N("ShaderNodeTexCoord")
    mp = N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (26, 2.2, 26)
    L(co.outputs["Object"], mp.inputs[0])
    w = N("ShaderNodeTexWave")
    w.inputs["Scale"].default_value, w.inputs["Distortion"].default_value, w.inputs["Detail"].default_value = 1.4, 5, 3
    L(mp.outputs[0], w.inputs[0])
    r = N("ShaderNodeValToRGB")
    lin = lambda h: tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)) + (1,)
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = lin("#7a3a18"), lin("#b4642c")
    L(w.outputs[1], r.inputs[0])
    n = N("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 40, 5
    L(co.outputs["Object"], n.inputs[0])
    s = N("ShaderNodeValToRGB")
    s.color_ramp.elements[0].color, s.color_ramp.elements[1].color = lin("#1c1c1f"), lin("#3b3735")
    s.color_ramp.elements[0].position, s.color_ramp.elements[1].position = 0.40, 0.75
    L(n.outputs[0], s.inputs[0])
    mix = N("ShaderNodeMix")
    mix.data_type = "RGBA"
    L(wood.outputs[0], mix.inputs["Factor"])
    L(s.outputs[0], mix.inputs[6])
    L(r.outputs[0], mix.inputs[7])
    L(mix.outputs[2], b.inputs["Base Color"])
    me = N("ShaderNodeMapRange")
    me.inputs[3].default_value, me.inputs[4].default_value = 0.85, 0.0
    L(wood.outputs[0], me.inputs[0])
    L(me.outputs[0], b.inputs["Metallic"])
    ro = N("ShaderNodeMapRange")
    ro.inputs[3].default_value, ro.inputs[4].default_value = 0.34, 0.62
    L(n.outputs[0], ro.inputs[0])
    L(ro.outputs[0], b.inputs["Roughness"])
    for o in parts:
        if o.type == "MESH":
            o.data.materials.clear()
            o.data.materials.append(m)
