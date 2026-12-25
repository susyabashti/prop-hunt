"""Teeth, tongue and the face's movements."""
import bpy
import numpy as np
from scipy.spatial import cKDTree

import human

LR = lambda **k: {f"{n}{s}": v for n, v in k.items() for s in ("Left", "Right")}

# Every expression is a mix of the 52 standard face movements.
EXPRESSIONS = {
    "blink": LR(eyeBlink=1.0),
    "happy": {**LR(mouthSmile=0.75, cheekSquint=0.6, eyeSquint=0.35, mouthDimple=0.3), "browInnerUp": 0.15},
    "angry": {**LR(browDown=1.0, noseSneer=0.55, eyeSquint=0.45, mouthFrown=0.55, mouthPress=0.5), "jawForward": 0.25},
    "surprised": {**LR(eyeWide=0.9, browOuterUp=0.9), "browInnerUp": 0.9, "jawOpen": 0.42, "mouthFunnel": 0.15},
    "suspicious": {"eyeSquintLeft": 0.75, "eyeBlinkLeft": 0.10, "eyeSquintRight": 0.45, "browDownLeft": 0.9, "browOuterUpRight": 0.65, "mouthLeft": 0.35, "mouthPressLeft": 0.5, "mouthPressRight": 0.4},
    "laugh": {**LR(mouthSmile=0.95, cheekSquint=0.9, eyeSquint=0.55, mouthUpperUp=0.35, eyeBlink=0.05), "browInnerUp": 0.35, "jawOpen": 0.55},
    "talk": {"jawOpen": 0.28, "mouthLowerDownLeft": 0.25, "mouthLowerDownRight": 0.25},
}


def moves(H, mix):
    """Offsets of every point of the base body for one expression."""
    d = np.zeros_like(H.x)
    for n, w in mix.items():
        d += H.moved("faceunits/" + n, w)
    return d


def mouth(H):
    """Teeth and tongue as one mesh. The teeth use the right half of the eye sheet, the tongue (second material) the inside of
    the mouth on the head sheet: with the eyes' wet coat it would mirror the sky."""
    x, F, U, use, slot = [], [], [], [], []
    m = 0
    for part, cell in (("helper-upper-teeth", (0.55, 0.55, 0.40, 0.18)), ("helper-lower-teeth", (0.55, 0.78, 0.40, 0.18)), ("helper-tongue", (0.008, 0.008, 0.032, 0.032))):
        f, _ = human.part(part)
        i = np.unique(np.concatenate(f))
        r = {k: j for j, k in enumerate(i)}
        p = H.x[i]
        lo, hi = p.min(0), p.max(0)
        q = (p - lo) / np.maximum(hi - lo, 1e-9)
        v = q[:, 2] if "teeth" in part else q[:, 1]
        if "lower-teeth" in part:
            v = 1 - v
        U.append(np.stack([cell[0] + cell[2] * q[:, 0], cell[1] + cell[3] * v], 1))
        F += [[r[k] + m for k in q_] for q_ in f]
        x.append(p), use.append(i)
        slot += [int(part == "helper-tongue")] * len(f)
        m += len(i)
    uv = np.concatenate(U)
    me = bpy.data.meshes.new("mouth")
    me.from_pydata(np.concatenate(x).tolist(), [], F)
    l = me.uv_layers.new(name="UVMap")
    l.uv.foreach_set("vector", uv[np.concatenate(F)].astype(np.float32).ravel())
    me.polygons.foreach_set("material_index", slot)
    me.update()
    me.shade_smooth()
    o = bpy.data.objects.new("mouth", me)
    bpy.context.scene.collection.objects.link(o)
    return o, np.concatenate(use)


def sheet(eye, enamel=("#cbbb9d", "#9c8d72"), gum="#8c4a46"):
    """Eye on the left, teeth on the right: the upper row, then the lower row, which always lies in the shade of the mouth."""
    import skinpaint
    import tex
    n = eye.shape[0]
    out = np.zeros((2 * n, 2 * n, 3), np.float32)
    out[n:, :n] = eye
    y, x = np.mgrid[0:2 * n, 0:2 * n].astype(np.float32) / (2 * n)
    v = 1 - y
    c = lambda h: skinpaint.rgb(h).astype(np.float32)
    P = np.stack([x * 60, v * 60, 0 * x], -1)
    t = c(gum) * (1 + 0.10 * tex.noise(P, 1.5, 1, 3))[..., None]
    for v0, white in zip((0.55, 0.78), enamel):
        e = (v - v0) / 0.18
        k = skinpaint.step(0.66, 0.50, e)[..., None]
        gap = np.abs(np.mod((x - 0.55) / 0.40 * 14, 1) - 0.5)
        dark = (0.80 + 0.20 * skinpaint.step(0.5, 0.44, gap))[..., None]
        inn = ((e > -0.1) & (e < 1.1))[..., None]
        t = np.where(inn, t * (1 - k) + c(white) * dark * k, t)
    m = (x > 0.51)[..., None]
    return np.where(m, t, out)


def carried(H, d, roots):
    """How far hair rooted at these points moves with the skin."""
    f, _ = human.part("body")
    i = np.unique(np.concatenate(f))
    i = i[H.x[i][:, 2] > H.joint("neck")[2] - 0.053]
    q, k = cKDTree(H.x[i]).query(roots, k=4)
    w = 1 / np.maximum(q, 1e-5) ** 2
    w /= w.sum(1, keepdims=True)
    return np.einsum("nk,nkj->nj", w, d[i][k])
