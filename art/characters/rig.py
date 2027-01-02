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


def export(path, objects):
    for o in bpy.context.view_layer.objects:
        o.select_set(o in objects)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
                              export_image_format="AUTO", export_image_quality=92, export_animations=True, export_extras=True,
                              export_morph=True, export_morph_normal=True, export_animation_mode="NLA_TRACKS", export_skins=True,
                              export_force_sampling=True, export_optimize_animation_size=True, export_tangents=False)


def pack(path, cut=0.35, fabrics=None):
    """Last touches the exporter cannot do: hair cut out by its alpha, colour pictures as JPEG, and which fabric is where.
    fabrics: material name -> picture of art/fabrics/sheet.py."""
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
        elif not m["name"].endswith(("-body", "-legs", "-gear")):
            m.pop("doubleSided", None)
        m.pop("extensions", None) if m["name"].endswith("-hair") else None
    views = [bytes(blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]) for v in g["bufferViews"]]
    for im in g["images"]:
        if im["name"].endswith(("-color", "-orm")) and "-hair" not in im["name"]:
            p = Image.open(io.BytesIO(views[im["bufferView"]])).convert("RGB")
            f = io.BytesIO()
            p.save(f, "JPEG", quality=93, subsampling=0)
            views[im["bufferView"]], im["mimeType"] = f.getvalue(), "image/jpeg"
    for m in g["materials"]:
        if (a := (fabrics or {}).get(m["name"])) is not None:
            f = io.BytesIO()
            Image.fromarray(a).save(f, "PNG", optimize=True)
            m.setdefault("extras", {})["fabric"] = dict(index=len(g["textures"]))
            g["textures"].append(dict(source=len(g["images"]), sampler=len(g["samplers"])))
            g["samplers"].append(dict(magFilter=9728, minFilter=9728))  # never blended
            g["images"].append(dict(name=m["name"] + "-fabric", mimeType="image/png", bufferView=len(g["bufferViews"])))
            g["bufferViews"].append(dict(buffer=0))
            views.append(f.getvalue())
    out = bytearray()
    for v, d in zip(g["bufferViews"], views):
        v["byteOffset"], v["byteLength"] = len(out), len(d)
        out += d + bytes(-len(d) % 4)
    g["buffers"][0]["byteLength"] = len(out)
    j = json.dumps(g, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(out)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(out), b"BIN\0") + out)
