"""The bare hand every glove is cut on, and its skeleton.

The surface is the generic hand from the WebXR input profiles (MIT, see base/LICENSE.md), which has
normal adult proportions: 19 cm from the wrist to the middle fingertip. It is smoothed here, given a
proper bone hierarchy, and read in the hand's own axes, in millimetres from the wrist joint:
+x towards the little finger, +y out of the back of the hand, +z along the fingers (left hand).
"""
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
AXES = np.array([[0, -1, 0], [-1, 0, 0], [0, 0, -1.0]])  # Blender axes to hand axes
FINGERS = ["thumb", "index", "middle", "ring", "pinky"]
LINKS = {"thumb": ["thumb-metacarpal", "thumb-phalanx-proximal", "thumb-phalanx-distal", "thumb-tip"],
         **{f: [f"{f}-finger-metacarpal", f"{f}-finger-phalanx-proximal", f"{f}-finger-phalanx-intermediate",
                f"{f}-finger-phalanx-distal", f"{f}-finger-tip"] for f in FINGERS[1:]}}


def unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


class Joint:
    def __init__(self, name, parent, pos, frame):
        self.name, self.parent, self.pos, self.frame = name, parent, pos, frame  # frame columns: x flex axis, y back, z along


def load(levels=2):
    """Returns the smoothed surface and the skeleton."""
    import bpy
    import bmesh  # only there once bpy is loaded
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "base", "left.glb"))
    objs = bpy.context.scene.objects
    rig = next(o for o in objs if o.type == "ARMATURE")
    ob = next(o for o in objs if o.type == "MESH" and "hand" in o.name.lower())
    at = {b.name: AXES @ np.array(rig.matrix_world @ b.head_local) * 1000 for b in rig.data.bones}
    wrist = at["wrist"].copy()
    at = {k: v - wrist for k, v in at.items()}

    for m in list(ob.modifiers):
        ob.modifiers.remove(m)
    me = ob.data
    world = ob.matrix_world.copy()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.transform(bm, matrix=world, verts=bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    # open the wrist: the cap is the only group of faces that points straight back up the arm
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z > .8 and f.calc_center_median().z > .06], context="FACES")
    bm.to_mesh(me)
    ob.matrix_world.identity()
    if levels:
        s = ob.modifiers.new("smooth", "SUBSURF")
        s.levels = s.render_levels = levels
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
    out.calc_loop_triangles()
    V = np.array([v.co for v in out.vertices]) @ AXES.T * 1000 - wrist
    N = np.array([v.normal for v in out.vertices]) @ AXES.T
    corner = np.array([t.loops for t in out.loop_triangles])
    vert = np.array([l.vertex_index for l in out.loops])
    uv = np.array([l.uv for l in out.uv_layers[0].data])
    names = [g.name for g in ob.vertex_groups]
    W = np.zeros((len(V), len(names)))
    for i, v in enumerate(out.vertices):
        for g in v.groups:
            W[i, g.group] = g.weight
    # one vertex per corner position and texture coordinate, so seams split cleanly
    key = np.concatenate([vert[:, None], np.round(uv * 1e5).astype(int)], 1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    pick = vert[first]
    mesh = dict(v=V[pick], n=unit(N[pick]), uv=uv[first], f=inv.reshape(-1)[corner], w=W[pick], same=pick, names=names)

    joints = skeleton(at)
    J = [j.name for j in joints]
    own = np.zeros((len(pick), len(joints)))
    for i, n in enumerate(names):
        f = n.split("-")[0]
        if n == "wrist":
            k = "wrist"
        elif n.endswith("tip"):
            k = LINKS[f][-2]
        else:
            k = n
        own[:, J.index(k)] += mesh["w"][:, i]
    # the last centimetres above the wrist joint follow the forearm
    z = mesh["v"][:, 2]
    arm = np.clip((4 - z) / 22, 0, 1) ** 1.0 * .85
    own *= (1 - arm)[:, None]
    own[:, J.index("forearm")] += arm
    mesh["w"] = own / own.sum(1, keepdims=True)
    return mesh, joints, at


def skeleton(at):
    joints = [Joint("wrist", None, np.zeros(3), np.eye(3)), Joint("forearm", "wrist", np.zeros(3), np.eye(3))]
    for f in FINGERS:
        ch = [at[n] for n in LINKS[f]]
        # the plane the finger curls in
        a, b, c = ch[-4 if f != "thumb" else 0], ch[-3 if f != "thumb" else 1], ch[-1]
        bend = np.cross(b - a, c - b) if f == "thumb" else np.zeros(3)
        for k in range(len(ch) - 1):
            z = unit(ch[k + 1] - ch[k])
            back = np.array([0, 1.0, 0]) if f != "thumb" else unit(np.array([.35, 1.0, .75]))
            if f != "thumb":
                x = unit(np.cross(back, z))
            else:
                x = unit(np.cross(back, z))
            y = np.cross(z, x)
            joints.append(Joint(LINKS[f][k], "wrist" if k == 0 else LINKS[f][k - 1], ch[k], np.stack([x, y, z], 1)))
    return joints


def pose(joints, angles):
    """World matrices of every joint for a set of angles in degrees: {joint: (flex, spread, twist)}."""
    from math import cos, radians, sin
    out = {}
    by = {j.name: j for j in joints}
    for j in joints:
        fx, sp, tw = [radians(a) for a in angles.get(j.name, (0, 0, 0))]
        Rx = np.array([[1, 0, 0], [0, cos(fx), -sin(fx)], [0, sin(fx), cos(fx)]])
        Ry = np.array([[cos(sp), 0, sin(sp)], [0, 1, 0], [-sin(sp), 0, cos(sp)]])
        Rz = np.array([[cos(tw), -sin(tw), 0], [sin(tw), cos(tw), 0], [0, 0, 1]])
        R = Ry @ Rx @ Rz
        M = np.eye(4)
        if j.parent is None:
            M[:3, :3], M[:3, 3] = j.frame @ R, j.pos
        else:
            p = by[j.parent]
            L = np.eye(4)
            L[:3, :3] = p.frame.T @ j.frame @ R
            L[:3, 3] = p.frame.T @ (j.pos - p.pos)
            M = out[j.parent] @ L
        out[j.name] = M
    return out


def rest(joints):
    out = {}
    for j in joints:
        M = np.eye(4)
        M[:3, :3], M[:3, 3] = j.frame, j.pos
        out[j.name] = M
    return out


def deform(mesh, joints, angles):
    """Bend the surface: linear skinning, as the engine does it."""
    P, R = pose(joints, angles), rest(joints)
    v = np.concatenate([mesh["v"], np.ones((len(mesh["v"]), 1))], 1)
    out, nor = np.zeros((len(v), 3)), np.zeros((len(v), 3))
    for i, j in enumerate(joints):
        w = mesh["w"][:, i]
        on = w > 0
        M = P[j.name] @ np.linalg.inv(R[j.name])
        out[on] += w[on, None] * (v[on] @ M.T)[:, :3]
        nor[on] += w[on, None] * (mesh["n"][on] @ M[:3, :3].T)
    return out, unit(nor)
