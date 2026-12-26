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


# Teeth from the middle outward: width at the widest place and height of the crown, in millimetres.
UPPER = ((8.6, 10.2), (6.6, 8.8), (7.6, 10.0), (7.0, 8.4), (6.8, 8.0), (10.2, 7.4), (9.6, 7.0), (9.0, 6.6))
LOWER = ((5.3, 8.6), (5.9, 9.0), (6.8, 10.2), (7.0, 8.6), (7.1, 8.2), (11.0, 7.4), (10.4, 7.0), (10.0, 6.6))
# The row of teeth seen from above: millimetres to the side, and the way along the row to there.
ARCH = ((0, 8.5, 17.0, 21.5, 25.0, 28.3, 29.4, 31.2, 32.0), (0, 8.6, 18.4, 27.3, 35.8, 45.0, 51.5, 58.5, 65.5))


def teeth(x, z, row, lower=False):
    """One row of teeth and its gum. x = millimetres to the side, z = millimetres from the tips toward the gum.
    Returns how much of each point is enamel, gum or a gap one looks through, the height of the relief in millimetres and how near the tip it is."""
    from skinpaint import step
    s = np.interp(np.abs(x), *ARCH)
    ends = np.cumsum([0] + [w for w, _ in row])
    k = np.clip(np.searchsorted(ends, s, "right") - 1, 0, len(row) - 1)
    wide, high = np.moveaxis(np.array(row)[k], -1, 0)
    t = np.clip((s - ends[k]) / wide * 2 - 1, -1, 1)  # -1 toward the middle, 1 toward the ear
    side = np.abs(t)
    round_ = (0.9 if lower else 1.4) * step(0.45, 1.05, side) + 0.35 * step(0.3, 1.0, t)  # the corners of the tips
    point = 0.95 * side ** 1.4  # canines, and the outer cusps behind them
    from_tip = np.array([0.0, 0.6, -0.1, 0.4, 0.7, 0.9, 1.0, 1.1])[k] * (0.4 if lower else 1.0)
    tip = 0.35 + from_tip + np.where(k < 2, round_, np.where(k < 5, point, 0.7 * point + 0.5 * np.cos(t * 2 * np.pi) * (k > 4)))
    line = tip.min() + high - (2.0 if lower else 2.4) * side ** 3.4 - 0.3 * t  # the gum climbs between the teeth
    line = np.maximum(line, tip + 2)
    up = z - tip
    gum = step(-0.22, 0.22, z - line)
    # crowns touch about a third of the way up and stand apart toward the gum
    gap = step(0.30, 0.02, (1 - side) * wide / 2 - 0.10)
    away = step(0.15, -0.15, up)
    crown = 0.9 * (1 - side ** 3.2) * step(-1.2, 2.6, up) + 0.45 * step(0, 4.5, up) - 0.25 * step(4.5, 9, up)
    ridges = 0.05 * np.cos(t * 3 * np.pi) * step(6, 1, up) * (k < 3)
    relief = np.where(z > line, 1.25 + 0.55 * step(1.0, 0.0, side) + 0.35 * step(3.5, 0.0, z - line) - 0.45 * step(0.8, 0.0, z - line), crown + ridges) - 0.5 * gap * (1 - gum)
    return dict(gum=gum, gap=gap * (1 - gum), away=away, relief=relief, up=np.maximum(up, 0), to_gum=np.maximum(line - z, 0), k=k)


def sheet(eye, enamel=("#d3c5aa", "#bfb095"), gum="#96504b"):
    """Eye on the left, teeth on the right: the upper row, then the lower row. Returns the colours and the normals.
    What lies behind a gap or past the tips is painted as the dark of the mouth, so every tooth has its own outline."""
    import skinpaint
    import tex
    n = eye.shape[0]
    out = np.zeros((2 * n, 2 * n, 3), np.float32)
    out[n:, :n] = eye
    flat = np.zeros((2 * n, 2 * n, 3), np.float32)
    flat[:] = 0.5, 0.5, 1
    y, x = (np.mgrid[0:2 * n, 0:2 * n].astype(np.float32) + 0.5) / (2 * n)
    v = 1 - y
    c = lambda h: skinpaint.rgb(h).astype(np.float32)
    P = np.stack([x * 60, v * 60, 0 * x], -1)
    soft, fine = tex.noise(P, 1.5, 1, 3), tex.noise(P, 6, 4, 2)
    t = c(gum) * (1 + 0.06 * soft)[..., None]
    for v0, row, white, tall, lower in zip((0.55, 0.78), (UPPER, LOWER), enamel, (16.7, 19.4), (False, True)):
        e = (v - v0) / 0.18
        inn = (e > -0.1) & (e < 1.1) & (x > 0.51)
        i = np.nonzero(inn.any(1))[0]
        cut = np.s_[i[0]:i[-1] + 1, n:]
        mm, z = ((x[cut] - 0.55) / 0.40 - 0.5) * 64, e[cut] * tall
        T = teeth(mm, z, row, lower)
        # yellower toward the gum and on the canines, a little glassy at the tips
        warm = skinpaint.step(4.5, 0.0, T["to_gum"]) * 0.5 + 0.35 * (T["k"] == 2) + 0.15 * (T["k"] > 2)
        q = c(white) * (1 + 0.010 * soft[cut] + 0.008 * fine[cut])[..., None] * (1 - warm[..., None] * np.array([0.05, 0.11, 0.22], np.float32))
        q = q * (1 - 0.13 * skinpaint.step(1.6, 0.0, T["up"]) * (T["k"] < 3))[..., None]
        q = q + (c("#5b4334") - q) * (0.75 * T["gap"])[..., None]
        g = c(gum) * (1 + 0.06 * soft[cut])[..., None]
        q = q + (g - q) * T["gum"][..., None]
        q = q + (c("#1d0b0a") - q) * T["away"][..., None]
        keep = inn[cut][..., None]
        t[cut] = np.where(keep, q, t[cut])
        # slopes per millimetre of the real row, which turns away from the front
        along = np.gradient(np.sign(mm) * np.interp(np.abs(mm), *ARCH), axis=1)
        h = skinpaint.blur(T["relief"].astype(np.float32), 1.2)
        a, b = -np.gradient(h, axis=1) / np.maximum(along, 1e-3), np.gradient(h, axis=0) / (tall / 0.18 / (2 * n))
        N = np.stack([0.75 * a, 0.75 * b, np.ones_like(a)], -1)
        N = N / np.linalg.norm(N, axis=-1, keepdims=True) * 0.5 + 0.5
        flat[cut] = np.where(keep & (e[cut] > 0)[..., None], N, flat[cut])
    return np.where((x > 0.51)[..., None], t, out), flat


def carried(H, d, roots):
    """How far hair rooted at these points moves with the skin."""
    f, _ = human.part("body")
    i = np.unique(np.concatenate(f))
    i = i[H.x[i][:, 2] > H.joint("neck")[2] - 0.053]
    q, k = cKDTree(H.x[i]).query(roots, k=4)
    w = 1 / np.maximum(q, 1e-5) ** 2
    w /= w.sum(1, keepdims=True)
    return np.einsum("nk,nkj->nj", w, d[i][k])
