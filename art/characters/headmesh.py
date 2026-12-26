"""The head as a game mesh and as a fine surface, both with the same texture layout."""
import bpy
import numpy as np

import human

# the face island of the hm08 layout is turned and enlarged to fill a sheet of its own; ears and mouth go in the corner
FACE_UV = (0.630, 0.132, 1.42)  # u0, v0, scale
BELOW = 0.113  # metres under the neck joint: the bottom of the head mesh, hidden by the collar


def _ramp(t, a, b, inside, outside, soft=0.03):
    """Stretch a..b by `inside` and the rest by `outside`, with soft joins."""
    s = np.linspace(-0.1, 1.1, 2401)
    w = 1 / (1 + np.exp(-(s - a) / soft * 4)) * (1 / (1 + np.exp((s - b) / soft * 4)))
    g = outside + (inside - outside) * w
    c = np.concatenate([[0], np.cumsum((g[1:] + g[:-1]) / 2 * np.diff(s))])
    return np.interp(t, s, c - np.interp(0, s, c))


def face_uv(p):
    """hm08 UV of the face island -> head sheet UV. The face gets far more room than the scalp."""
    p = np.asarray(p, float)
    u0, v0, k = FACE_UV
    q = (p[..., :2] - [u0, v0]) * k
    U = _ramp(q[..., 0], 0.262, 0.62, 2.55, 0.62)
    V = _ramp(q[..., 1], 0.365, 0.635, 1.75, 0.78)
    mid = _ramp(0.5, 0.365, 0.635, 1.75, 0.78)
    return np.stack([U + 0.004, V - mid + 0.5], -1)


def layout(vt, isl):
    """hm08 UV -> head sheet UV."""
    out = vt.copy()
    m = isl == 0
    out[m] = face_uv(vt[m])
    r = (isl == 1) & (vt[:, 0] < 0.082)
    l = (isl == 1) & (vt[:, 0] >= 0.082)
    out[r] = (vt[r] - [0.010, 0.545]) * 1.75 + EAR[0]
    out[l] = (vt[l] - [0.085, 0.545]) * 1.75 + EAR[1]
    m = isl == 2  # inside of the mouth
    out[m] = (vt[m] - [0.755, 0.008]) * 0.60 + MOUTH_AT
    m = isl == 3  # nape: from the body island
    out[m] = (vt[m] - [0.25, 0.86]) * 0.20 + NAPE_AT
    return out


EAR = ([0.83, 0.835], [0.83, 0.005])
MOUTH_AT, NAPE_AT = [0.004, 0.004], [0.012, 0.957]  # clear of the scalp


def islands(f, ft):
    """Which UV island each uv point belongs to: 0 face, 1 ears, 2 mouth, 3 neck and body."""
    _, vt, *_ = human.base()
    isl = np.full(len(vt), 9)
    u, v = vt[:, 0], vt[:, 1]
    isl[(u > 0.635) & (v > 0.14) & (v < 0.83)] = 0
    isl[(u < 0.16) & (v > 0.54) & (v < 0.64)] = 1
    isl[(u > 0.75) & (v < 0.14)] = 2
    isl[(u > 0.2) & (u < 0.56) & (v > 0.78)] = 3
    return isl


def build(H, below=BELOW, bare=False):
    """Returns the base quads of the head: point numbers used, faces, uv points, uv faces.
    bare: the head ends high on the neck, where the base mesh has a seam, and the skin of the body goes on from there."""
    f, ft = human.part("body")
    _, vt, *_ = human.base()
    x = H.x
    cut = H.joint("neck")[2] - below
    keep = [k for k, q in enumerate(f) if x[q][:, 2].min() > cut and abs(x[q][:, 0]).max() < (0.16 if x[q][:, 2].min() > cut + below - 0.03 else 0.105)]
    isl = islands(f, ft)
    if bare:
        keep = [k for k in range(len(f)) if (isl[ft[k]] < 3).all() and x[f[k]][:, 2].min() > cut]
        return [f[k] for k in keep], [ft[k] for k in keep], layout(vt, isl)
    keep = [k for k in keep if (isl[ft[k]] != 9).all()]  # further down the skin has no room on this sheet
    return [f[k] for k in keep], [ft[k] for k in keep], layout(vt, isl)


def mesh(name, x, F, FT, uv):
    """A Blender mesh from a subset of the base mesh, with its texture coordinates."""
    used = sorted({i for q in F for i in q})
    r = {i: k for k, i in enumerate(used)}
    me = bpy.data.meshes.new(name)
    me.from_pydata(x[used].tolist(), [], [[r[i] for i in q] for q in F])
    me.update()
    l = me.uv_layers.new(name="UVMap")
    l.uv.foreach_set("vector", np.array([uv[i] for q in FT for i in q], np.float32).ravel())
    me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o, np.array(used)


def subdivide(o, level):
    """Points, normals, triangles and corner UVs of the smooth surface."""
    m = o.modifiers.new("s", "SUBSURF")
    m.levels = m.render_levels = level
    m.uv_smooth = "NONE"
    m.use_limit_surface = True
    dg = bpy.context.evaluated_depsgraph_get()
    me = o.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    x = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", x)
    n = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", n)
    nt = len(me.loop_triangles)
    T, L = np.empty(nt * 3, np.int32), np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", T)
    me.loop_triangles.foreach_get("loops", L)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].uv.foreach_get("vector", uv)
    o.evaluated_get(dg).to_mesh_clear()
    o.modifiers.remove(m)
    return x.reshape(-1, 3), n.reshape(-1, 3), T.reshape(-1, 3), uv.reshape(-1, 2)[L]


def maps(H, res, B=None, bare=(0.23, 1.02), body=None):
    """Position and normal of every texel of the head sheet. With the bones B, the bare part of the arms is on it too.
    body: the bare skin that goes on under the neck (bare.py)."""
    import tex
    F, FT, uv = build(H, bare=body is not None)
    if B is not None and body is None:
        n = len(uv)
        G, GT, uv2 = arms(H, B, *bare)
        more = uv2[len(human.base()[1]):]
        off = n - len(human.base()[1])
        uv = np.concatenate([uv, more])
        F, FT = list(F) + G, list(FT) + [[k + off for k in q] for q in GT]
    o, used = mesh("head", H.x, F, FT, uv)
    x, n, T, cuv = subdivide(o, 3)
    vals = np.concatenate([x[T.ravel()], n[T.ravel()]], 1)
    img, mask = tex.raster(cuv, np.arange(len(T) * 3).reshape(-1, 3), vals, res)
    P, N = img[..., :3], img[..., 3:]
    if body is not None:
        body.meet(P, N, mask)
    N = N / np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-6)
    return o, used, P, N, mask


# ---------------------------------------------------------------- bare forearms share the sheet with the head

def arms(H, B, start=0.23, end=1.02):
    """Faces of both arms between the sleeve and the glove, placed in the free strip on the right.
    start, end = where, in lengths of the forearm from the elbow; less than 0 is above the elbow."""
    import skel
    f, ft = human.part("body")
    _, vt, *_ = human.base()
    W, names = skel.weights()
    F, FT, uv = [], [], vt.copy()
    for s, v0 in (("l", 0.52), ("r", 0.23)):
        a, b, top = B["lowerarm_" + s][1], B["lowerarm_" + s][2], B["upperarm_" + s][1]
        L = np.linalg.norm(b - a)
        mine = W[:, [names.index(k + s) for k in ("upperarm_", "lowerarm_", "hand_")]].sum(1)
        ax = []
        for d in ((a - top) / np.linalg.norm(a - top), (b - a) / L):  # above and below the elbow
            e1 = np.cross(d, [0, -1, 0])
            e1 /= np.linalg.norm(e1)
            ax.append((d, e1, np.cross(d, e1)))
        bend = ax[0][0] + ax[1][0]
        place = {}
        for j in np.unique([i for q in f for i in q]):
            p = H.x[j] - a
            d, e1, e2 = ax[int(p @ bend > 0)]
            place[j] = p @ d / L, np.arctan2(p @ e2, p @ e1), np.linalg.norm(np.cross(p, d)), mine[j]
        new = {}
        for q, t in zip(f, ft):
            k, _, far, me = np.mean([place[j] for j in q], 0)
            if not (start < k < end) or far > 0.075 or me < 0.6:
                continue
            ang = np.array([place[j][1] for j in q])
            if np.ptp(ang) > np.pi:
                ang[ang < 0] += 2 * np.pi
            T = []
            for j, an in zip(q, ang):
                key = (j, round(float(an), 4))
                if key not in new:
                    new[key] = len(uv) + len(new)
                T.append(new[key])
            F.append(q)
            FT.append(T)
        if new:
            P = np.array([[0.845 + 0.125 * (place[j][0] - start) / (end - start), v0 + 0.25 * (an + np.pi) / (2.5 * np.pi)] for j, an in new])
            uv = np.concatenate([uv, P])
    return F, FT, uv
