"""Game mesh of the head with its textures, eyes, teeth and lashes."""
import bpy
import numpy as np

import headmesh
import skinpaint
import tex


def limit(o):
    """Move the points of a coarse mesh onto the smooth surface it describes."""
    m = o.modifiers.new("s", "SUBSURF")
    m.levels = m.render_levels = 1
    m.use_limit_surface = True
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    n = len(o.data.vertices)
    x = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", x)
    nr = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", nr)
    e.to_mesh_clear()
    o.modifiers.remove(m)
    x, nr = x.reshape(-1, 3)[:n], nr.reshape(-1, 3)[:n]
    o.data.vertices.foreach_set("co", x.ravel())
    o.data.update()
    o.data.normals_split_custom_set_from_vertices(nr.tolist())
    return x, nr


def frame_maps(o, res):
    """Interpolated normal, tangent and sign of the game mesh at every texel (MikkTSpace)."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    me = o.data
    me.calc_tangents()
    nl = len(me.loops)
    T, N, S, U = (np.empty(nl * k, np.float32) for k in (3, 3, 1, 2))
    me.loops.foreach_get("tangent", T)
    me.corner_normals.foreach_get("vector", N)
    me.loops.foreach_get("bitangent_sign", S)
    me.uv_layers[0].uv.foreach_get("vector", U)
    me.calc_loop_triangles()
    L = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", L)
    bm.free()
    vals = np.concatenate([N.reshape(-1, 3), T.reshape(-1, 3), S.reshape(-1, 1)], 1)
    img, mask = tex.raster(U.reshape(-1, 2), L.reshape(-1, 3), vals, res)
    return img[..., :3], img[..., 3:6], np.sign(img[..., 6]), mask


def image(name, a, srgb=False):
    a = np.clip(a, 0, 1)
    r = a.shape[0]
    im = bpy.data.images.get(name) or bpy.data.images.new(name, r, r, alpha=a.shape[2] == 4)
    im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    out = np.ones((r, r, 4), np.float32)
    out[..., :a.shape[2]] = a
    im.pixels.foreach_set(out[::-1].ravel())
    im.pack()
    return im


def head(H, res=2048, B=None, arms=(0.23, 1.02), body=None, **look):
    """body: the bare skin of the body (bare.Skin), when no collar hides where the head ends."""
    o, used, P, N, mask = headmesh.maps(H, res, B, arms, body)
    s = skinpaint.paint(P, N, mask, eyes=(H.joint("l-eye") + H.joint("r-eye")) / 2, balls=[H.joint(f"{s}-eye") for s in "lr"], **look)
    n = N - tex.gradient(P, s["height"], mask)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    limit(o)
    if body is not None:
        body.fit(o, used)
    Nl, Tl, sg, m2 = frame_maps(o, res)
    t = skinpaint.tangents(Nl, Tl, sg, n)
    t /= np.maximum(np.linalg.norm(t, axis=-1, keepdims=True), 1e-6)
    t[..., 2] = np.maximum(t[..., 2], 0.05)
    t[~m2] = (0, 0, 1)
    k = m2 & mask
    maps = dict(color=tex.pad(s["color"], k, 6), normal=tex.pad(t * 0.5 + 0.5, k, 6), rough=tex.pad(s["rough"], k, 6))
    maps['P'], maps['N'], maps['mask'] = P, N, mask
    return o, used, maps, s


def eyeball(H, side, iris=("#5f7f93", "#8fa9b0", "#3b4a55"), look=(0, 0), r=None, seg=20):
    """One eye: a ball with a slight cornea bulge; colour painted straight to its own small texture later."""
    c = H.joint(f"{side}-eye")
    r = r or 0.01305
    v, f, uv = [], [], []
    rings = [0, 8, 16, 23, 28, 34, 44, 60, 84]
    for a in rings:
        t = np.radians(a)
        bulge = 1 + 0.052 * np.exp(-(a / 21.0) ** 4)
        for k in range(seg):
            p = 2 * np.pi * k / seg
            v.append([np.sin(t) * np.cos(p) * r, -np.cos(t) * r * bulge, np.sin(t) * np.sin(p) * r])
            uv.append([0.25 + 0.25 * a / 92 * np.cos(p), 0.25 + 0.25 * a / 92 * np.sin(p)])
    for i in range(len(rings) - 1):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            f.append([a, b, b + seg, a + seg])
    v = np.array(v)
    ya, pi = np.radians(look[0]), np.radians(look[1])
    Rz = np.array([[np.cos(ya), -np.sin(ya), 0], [np.sin(ya), np.cos(ya), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, np.cos(pi), -np.sin(pi)], [0, np.sin(pi), np.cos(pi)]])
    v = v @ (Rz @ Rx).T + c
    me = bpy.data.meshes.new("eye-" + side)
    me.from_pydata(v.tolist(), [], f)
    l = me.uv_layers.new(name="UVMap")
    l.uv.foreach_set("vector", np.array([uv[i] for q in f for i in q], np.float32).ravel())
    me.update()
    me.shade_smooth()
    o = bpy.data.objects.new("eye-" + side, me)
    bpy.context.scene.collection.objects.link(o)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return o


def eye_texture(res=512, dark="#2f3b44", mid="#5d7a86", light="#9db4b4", ring="#1d2429", seed=2, amber=0.55, white="#cabfb5"):
    """Iris with fibres, a dark rim and a natural, slightly veined white."""
    y, x = (np.mgrid[0:res, 0:res] + 0.5) / res * 2 - 1
    d, a = np.hypot(x, y) * 92, np.arctan2(y, x)  # degrees from the pupil
    I = 27.0  # iris edge in degrees: 12 mm across on a 26 mm eye
    c = lambda h: skinpaint.rgb(h)
    P = np.stack([np.cos(a) * 3, np.sin(a) * 3, d / 30], -1)
    fib = tex.noise(P, 5.0, seed, 3, 0.7)
    fib2 = tex.noise(np.stack([np.cos(a) * 3, np.sin(a) * 3, d / 9], -1), 14.0, seed + 1, 2)
    t = d / I
    col = np.empty((res, res, 3))
    m = np.clip(0.5 + 0.35 * fib + 0.25 * fib2, 0, 1)[..., None]
    iris = c(dark) * (1 - m) + c(mid) * m
    warm = amber * skinpaint.step(0.62, 0.42, t + 0.05 * fib)[..., None]
    iris = iris * (1 - warm) + c("#a9895a") * warm
    k = np.clip(fib2 * 0.9 - 0.2, 0, 1)[..., None] * skinpaint.step(0.95, 0.7, t)[..., None]
    iris = iris * (1 - 0.5 * k) + c(light) * 0.5 * k
    iris *= (1 - 0.72 * skinpaint.step(0.78, 1.0, t))[..., None]
    pup = skinpaint.step(0.36, 0.31, t + 0.01 * fib)[..., None]
    iris = iris * (1 - pup) + 0.012 * pup
    ball = np.broadcast_to(c(white), col.shape).copy()
    ve = np.abs(tex.noise(np.stack([x * 6, y * 6, 0 * x], -1), 1.6, 9, 3, 0.6))
    vk = (skinpaint.step(0.07, 0.0, ve) * skinpaint.step(34, 70, d))[..., None]
    ball = ball * (1 - 0.35 * vk) + c("#b04a40") * 0.35 * vk
    far = skinpaint.step(38, 78, d)[..., None]
    ball = ball * (1 - 0.22 * far) + c("#c2988a") * 0.22 * far
    e = skinpaint.step(I - 1.0, I + 2.6, d)[..., None]
    return (iris * (1 - e) + ball * e).astype(np.float32)
