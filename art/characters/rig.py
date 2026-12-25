"""Put a Hunter together: skeleton, skin weights, materials. Works for every person made with this kit."""
import bpy
import numpy as np
from mathutils import Matrix, Vector

import head as game


def skeleton(name, B, eyes=None):
    arm = bpy.data.armatures.new(name + "-rig")
    ao = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ao)
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (par, a, b) in B.items():
        e = arm.edit_bones.new(n)
        e.head, e.tail = Vector(a), Vector(b)
        if (e.tail - e.head).length < 1e-4:
            e.tail = e.head + Vector((0, 0, 0.02))
        e.roll = 0
        if par:
            e.parent = arm.edit_bones[par]
    for s, c in (eyes or {}).items():
        e = arm.edit_bones.new("eye_" + s)
        e.head, e.tail = Vector(c), Vector(c) + Vector((0, -0.02, 0))
        e.parent = arm.edit_bones["head"]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ao


def weigh(o, ao, W, names):
    """At most four bones per point."""
    W = np.asarray(W, float).copy()
    top = np.sort(W, 1)[:, -4][:, None]
    W[W < np.maximum(top, 0.01)] = 0
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    W = np.round(W, 2)
    for i, n in enumerate(names):
        c = W[:, i]
        if not c.any():
            continue
        g = o.vertex_groups.new(name=n)
        for v in np.unique(c):
            if v > 0:
                g.add(np.nonzero(c == v)[0].tolist(), float(v), "REPLACE")
    o.parent = ao
    o.modifiers.new("rig", "ARMATURE").object = ao


def fixed(o, ao, bone):
    g = o.vertex_groups.new(name=bone)
    g.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    o.parent = ao
    o.modifiers.new("rig", "ARMATURE").object = ao


def remove(o, points):
    """Delete points and their faces. Returns the numbers of the points that stay."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    n = len(bm.verts)
    lay = bm.verts.layers.int.new("old")
    for v in bm.verts:
        v[lay] = v.index
    bm.verts.ensure_lookup_table()
    nr = np.empty(n * 3, np.float32)
    o.data.vertices.foreach_get("normal", nr)
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in points], context="VERTS")
    keep = np.array([v[lay] for v in bm.verts])
    bm.verts.layers.int.remove(bm.verts.layers.int["old"])
    bm.to_mesh(o.data)
    bm.free()
    o.data.normals_split_custom_set_from_vertices(nr.reshape(-1, 3)[keep].tolist())
    return keep


def material(name, color=None, normal=None, rough=None, metal=None, ao_=None, skin=False, hair=False, coat=0.0, value=0.5, one_sided=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]

    def tex(key, a, srgb=False):
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = game.image(f"{name}-{key}", a, srgb)
        return n
    c = tex("color", color, True)
    t.links.new(c.outputs[0], b.inputs["Base Color"])
    if hair:
        t.links.new(c.outputs[1], b.inputs["Alpha"])
        b.inputs["Specular IOR Level"].default_value = 0.35
    b.inputs["Roughness"].default_value = value
    m.use_backface_culling = one_sided
    if rough is not None:
        orm = np.stack([np.ones_like(rough) if ao_ is None else ao_, rough, np.zeros_like(rough) if metal is None else metal], -1)
        r = tex("orm", orm)
        s = t.nodes.new("ShaderNodeSeparateColor")
        t.links.new(r.outputs[0], s.inputs[0])
        t.links.new(s.outputs[1], b.inputs["Roughness"])
        t.links.new(s.outputs[2], b.inputs["Metallic"])
    if normal is not None:
        n = tex("normal", normal)
        k = t.nodes.new("ShaderNodeNormalMap")
        t.links.new(n.outputs[0], k.inputs["Color"])
        t.links.new(k.outputs[0], b.inputs["Normal"])
    if skin:
        b.inputs["Subsurface Weight"].default_value = 1
        b.inputs["Subsurface Radius"].default_value = (1, .42, .26)
        b.inputs["Subsurface Scale"].default_value = .0012
        b.inputs["IOR"].default_value = 1.4
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.03
    return m


def pose(ao, turns):
    """turns: bone -> [(axis, degrees), …] about world axes, parents first."""
    for n, list_ in turns.items():
        pb = ao.pose.bones[n]
        pb.rotation_mode = "QUATERNION"
        R = pb.bone.matrix_local.to_3x3()
        q = Matrix.Identity(3)
        for ax, d in list_:
            q = Matrix.Rotation(np.radians(d), 3, Vector(ax)) @ q
        pb.rotation_quaternion = (R.inverted() @ q @ R).to_quaternion()


def piece_weights(pieces, names):
    """Weights of a joined sheet, piece by piece."""
    out = []
    for p in pieces:
        if p.bone:
            w = np.zeros((len(p.x), len(names)))
            w[:, names.index(p.bone)] = 1
        else:
            w = p.W
        out.append(w)
    return np.concatenate(out)


def curl(ao, amount, sides="lr", thumb=0.5):
    """Bend the fingers towards the palm. amount in degrees per joint."""
    b = ao.pose.bones
    out = {}
    for s in sides:
        at = lambda n: np.array(b[f"{n}_{s}"].bone.head_local)
        kn = at("pinky_01") - at("index_01")
        kn /= np.linalg.norm(kn)
        f = at("middle_02") - at("middle_01")
        al = at("middle_01") - at("hand")
        back = np.cross(al, kn)
        if back[0] * (1 if s == "l" else -1) < 0:
            back = -back
        k = 1 if np.cross(kn, f) @ -back > 0 else -1
        for i, n in enumerate(("index", "middle", "ring", "pinky")):
            for j in (1, 2, 3):
                out[f"{n}_0{j}_{s}"] = [(kn, k * amount * (0.8 + 0.15 * i) * (1.0 if j < 3 else 0.7))]
        for j in (2, 3):
            out[f"thumb_0{j}_{s}"] = [(kn, k * amount * thumb)]
    pose(ao, out)


def occlusion(objects, size=1024, spp=24, reach=0.22, floor=0.28, both=False):
    """How much each spot is shut off from open air, by everything the person wears. Returns material name -> (size, size).
    floor: the darkest it may get, as shade is never fully black. both: cloth seen from its back, such as a turned-up cuff, counts too."""
    import tex
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = spp
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.light_settings.distance = reach
    out = {}

    def bake(o):
        """Every material has its own sheet, so each bakes to its own picture."""
        got = []
        for m in o.data.materials:
            im = bpy.data.images.new("ao-" + m.name, size, size, float_buffer=True)
            im.colorspace_settings.name = "Non-Color"
            n = m.node_tree.nodes.new("ShaderNodeTexImage")
            n.image = im
            m.node_tree.nodes.active = n
            got.append((m, n, im))
        for q in bpy.context.view_layer.objects:
            q.select_set(q is o)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.bake(type="AO", margin=6, use_clear=True)
        r = {}
        for m, n, im in got:
            a = np.empty(size * size * 4, np.float32)
            im.pixels.foreach_get(a)
            r[m.name] = a.reshape(size, size, 4)[::-1, :, 0].copy()
            m.node_tree.nodes.remove(n)
            bpy.data.images.remove(im)
        return r

    for o in objects:
        r = bake(o)
        if both:
            k = o.copy()
            k.data = o.data.copy()
            k.data.flip_normals()
            bpy.context.scene.collection.objects.link(k)
            o.hide_render = True
            for n, a in bake(k).items():
                r[n] = np.maximum(r[n], 0.9 * a)
            o.hide_render = False
            bpy.data.objects.remove(k)
        for n, a in r.items():
            out[n] = floor + (1 - floor) * np.clip(tex.blur(a, 0.8), 0, 1)
    return out


def add_occlusion(m, a):
    """Store it in the red channel, where the game expects it."""
    t = m.node_tree
    im = bpy.data.images[m.name + "-orm"]
    n = im.size[0]
    p = np.empty(n * n * 4, np.float32)
    im.pixels.foreach_get(p)
    p = p.reshape(n, n, 4)
    from PIL import Image
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) / 255
    p[..., 0] = a[::-1]
    im.pixels.foreach_set(p.ravel())
    im.pack()
    name = "glTF Material Output"
    g = bpy.data.node_groups.get(name)
    if not g:
        g = bpy.data.node_groups.new(name, "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    gn = t.nodes.new("ShaderNodeGroup")
    gn.node_tree = g
    s = next(q for q in t.nodes if q.type == "SEPARATE_COLOR")
    t.links.new(s.outputs[0], gn.inputs["Occlusion"])


def join(name, objects):
    """One mesh out of several, points in the given order."""
    for q in bpy.context.view_layer.objects:
        q.select_set(q in objects)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    o = objects[0]
    o.name = o.data.name = name
    return o


def points(o):
    x = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", x)
    return x.reshape(-1, 3)


def expressions(o, D):
    """D: name -> offsets per point."""
    X = points(o)
    o.shape_key_add(name="Basis")
    for n, d in D.items():
        k = o.shape_key_add(name=n)
        k.data.foreach_set("co", (X + d).astype(np.float32).ravel())
        k.value = 0.0


def lift(ao, objects, dz):
    """Stand on the floor: boots raise the person."""
    m = Matrix.Translation((0, 0, dz))
    for o in objects:
        o.data.transform(m, shape_keys=True)
    ao.data.transform(m)


FPS = 30
AX = dict(X=(1, 0, 0), Y=(0, 1, 0), Z=(0, 0, 1))


def idle(ao, stand, seconds=4.0, energy=1.0, faces=()):
    """Breathing, a slow shift of weight, a small look around and two blinks, on top of the way the person stands."""
    X, Y, Z = AX["X"], AX["Y"], AX["Z"]
    n = int(seconds * FPS)
    k = energy
    bpy.context.scene.render.fps = FPS
    for f in range(0, n + 1, 5):
        a = 2 * np.pi * f / n
        br, sh = np.sin(2 * a), np.sin(a)
        add = {
            "pelvis": [(Y, 0.6 * sh * k)], "spine_01": [(X, 0.6 * br), (Y, -0.6 * sh * k)], "spine_03": [(X, -1.2 * br), (Z, -1.2 * sh * k)],
            "neck_01": [(X, 0.6 * br)], "head": [(X, 0.7 * np.sin(2 * a - 0.6)), (Z, 3.0 * np.sin(a - 0.5) * k), (Y, 0.9 * np.cos(a) * k)],
            "thigh_l": [(Y, -0.6 * sh * k)], "thigh_r": [(Y, -0.6 * sh * k)],
        }
        for s, sx in (("l", 1), ("r", -1)):
            add["clavicle_" + s] = [(Y, -sx * 0.7 * br)]
            add["upperarm_" + s] = [(Y, -sx * (0.4 + 0.9 * br)), (X, 1.0 * np.sin(2 * a - 0.8))]
            add["lowerarm_" + s] = [(X, 1.6 * np.sin(2 * a - 1.2))]
            add["hand_" + s] = [(X, 1.5 * np.sin(2 * a - 1.7))]
        t = {q: stand.get(q, []) + add.get(q, []) for q in {**stand, **add}}
        pose(ao, t)
        for q in t:
            ao.pose.bones[q].keyframe_insert("rotation_quaternion", frame=f + 1)
    push(ao, "idle")
    for o in faces:
        sk = o.data.shape_keys
        for kb in sk.key_blocks[1:]:
            # every expression is written, resting at 0, so nothing is left hanging
            for f in (1, n + 1):
                kb.value = 0
                kb.keyframe_insert("value", frame=f)
        kb = sk.key_blocks["blink"]
        for f0 in (int(n * 0.30), int(n * 0.82)):
            for df, v in ((-3, 0), (0, 1), (1, 1), (5, 0)):
                kb.value = v
                kb.keyframe_insert("value", frame=f0 + df)
        kb.value = 0
        push(sk, "idle")


def push(owner, name):
    tr = owner.animation_data.nla_tracks.new()
    tr.name = name
    tr.strips.new(name, 1, owner.animation_data.action)
    owner.animation_data.action = None


def export(path, objects):
    for o in bpy.context.view_layer.objects:
        o.select_set(o in objects)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
                              export_image_format="AUTO", export_image_quality=92, export_animations=True, export_extras=True,
                              export_morph=True, export_morph_normal=True, export_animation_mode="NLA_TRACKS", export_skins=True,
                              export_force_sampling=True, export_optimize_animation_size=True, export_tangents=False)


def pack(path, cut=0.35):
    """Last touches the exporter cannot do: hair cut out by its alpha, colour pictures as JPEG."""
    import io
    import json
    import struct
    from PIL import Image
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    g = json.loads(b[20:20 + n])
    blob = b[28 + n:]
    for m in g["materials"]:
        if m["name"].endswith("-hair"):
            m["alphaMode"], m["alphaCutoff"] = "MASK", cut
        elif not m["name"].endswith("-body"):
            m.pop("doubleSided", None)
        m.pop("extensions", None) if m["name"].endswith("-hair") else None
    views = [bytes(blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]) for v in g["bufferViews"]]
    for im in g["images"]:
        if im["name"].endswith(("-color", "-orm")) and "-hair" not in im["name"]:
            p = Image.open(io.BytesIO(views[im["bufferView"]])).convert("RGB")
            f = io.BytesIO()
            p.save(f, "JPEG", quality=93, subsampling=0)
            views[im["bufferView"]], im["mimeType"] = f.getvalue(), "image/jpeg"
    out = bytearray()
    for v, d in zip(g["bufferViews"], views):
        v["byteOffset"], v["byteLength"] = len(out), len(d)
        out += d + bytes(-len(d) % 4)
    g["buffers"][0]["byteLength"] = len(out)
    j = json.dumps(g, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(out)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(out), b"BIN\0") + out)
