"""Folds where clothes bend, painted on a finished Hunter: python folds.py <model.glb> [<out.glb>]

A bent sleeve creases inside the elbow, trousers fold behind the knee, pull at the crotch and pile up on the shoe. This writes such folds into
the normal, colour and occlusion pictures of the clothes. Shapes, texture space and weights stay as they are. Every place comes from the bones
and from where the cloth ends, so run it last, after any change of shape. CLOTH says what each Hunter wears."""
import io
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "moves"))
import gltf
import tex

# depth: how deep the folds are, 1 for a cotton shirt. width: how wide, more for stiff cloth. Anything not named here is left alone.
CLOTH = {
    "marshal": dict(sleeves=dict(depth=1.0, width=1.0), legs=dict(depth=0.95, width=1.15)),
    "nonna": dict(sleeves=dict(depth=0.7, width=0.9)),
    "tinker": dict(sleeves=dict(depth=1.0, width=1.0), legs=dict(depth=1.0, width=1.15)),
    "harbormaster": dict(sleeves=dict(depth=1.0, width=1.5), legs=dict(depth=1.15, width=1.3)),
    "gatecrasher": dict(sleeves=dict(depth=0.9, width=0.95), legs=dict(depth=0.9, width=1.0)),
    "detective": dict(sleeves=dict(depth=1.0, width=1.0), legs=dict(depth=1.0, width=1.1)),
    "strongman": dict(legs=dict(depth=1.1, width=1.2)),
    "lookout": dict(legs=dict(depth=1.1, width=1.1)),
    "blackbeard": dict(sleeves=dict(depth=1.1, width=1.5), legs=dict(depth=0.9, width=1.1)),
    "oldcrow": dict(sleeves=dict(depth=0.9, width=1.6), legs=dict(depth=1.1, width=1.25), coat=True, boots=0.35),  # the boots are on another sheet
    "noname": dict(sleeves=dict(depth=0.9, width=0.9), legs=dict(depth=1.0, width=1.1)),
    "sniper": dict(sleeves=dict(depth=1.4, width=1.15), legs=dict(depth=1.6, width=1.25)),
}
DEEP = 0.0064  # metres, where a fold is deepest
UP, FRONT = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])


def unit(v):
    return v / np.linalg.norm(v)


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Cloth:
    """The texels of one garment and the height the folds give them. P: where they are in the rest, N: which way they face."""

    def __init__(self, P, N, depth, width, seed):
        self.P, self.N, self.depth, self.width = P, N, depth, width
        self.h = np.zeros(len(P), np.float32)
        self.r = np.random.default_rng(seed)
        self.sway = [tex.noise(P, 16, seed + k) * 0.0035 + tex.noise(P, 45, seed + 7 + k) * 0.0010 for k in (0, 1)]  # no fold is a clean curve

    def limb(self, at, along, inner):
        """A chart round a limb: metres along it and metres round it, 0 on the inner side."""
        along = unit(along)
        inner = unit(inner - along * (inner @ along))
        q = self.P - at
        t = q @ along
        x, y = q @ inner, q @ np.cross(along, inner)
        near = np.abs(t) < 0.03
        r = float(np.median(np.hypot(x, y)[near])) if near.sum() > 50 else 0.07
        return Chart(self, t, np.arctan2(y, x) * r, r)

    def flat(self, at, facing):
        """A chart seen from the front (facing 1) or from behind (-1): metres to the side and up from a point."""
        seen = ease(self.N @ FRONT * facing, 0.05, 0.45)
        return Chart(self, self.P[:, 1] - at[1], self.P[:, 0] - at[0], None, seen)


class Chart:
    def __init__(self, cloth, t, s, r, seen=None):
        self.c, self.t, self.s, self.r, self.seen = cloth, t + cloth.sway[0], s + cloth.sway[1], r, seen

    def fold(self, path, wide, deep, ends=(0.25, 0.45), where=None):
        """One crease along `path`, points (t, s): a sharp valley between two soft ridges. ends: how much of its length fades in and out."""
        c = self.c
        p = np.asarray(path, float)
        k = np.linspace(0, len(p) - 1, 7 * (len(p) - 1) + 1)
        i = np.minimum(k.astype(int), len(p) - 2)
        f = (k - i)[:, None]
        g = lambda j: p[np.clip(i + j, 0, len(p) - 1)]
        q = 0.5 * (2 * g(0) + (g(1) - g(-1)) * f + (2 * g(-1) - 5 * g(0) + 4 * g(1) - g(2)) * f ** 2 + (3 * g(0) - g(-1) - 3 * g(1) + g(2)) * f ** 3)
        w, top = wide * c.width, wide * c.width * 4.2
        s = self.s
        if self.r:  # the way round may cross the back of the chart
            turn = 2 * np.pi * self.r
            s = s - np.round((s - q[:, 1].mean()) / turn) * turn
        use = (self.t > q[:, 0].min() - top) & (self.t < q[:, 0].max() + top) & (s > q[:, 1].min() - top) & (s < q[:, 1].max() + top)
        if where is not None:
            use &= where
        n = np.nonzero(use)[0]
        if not len(n):
            return
        X = np.stack([self.t[n], s[n]], 1)
        step = np.linalg.norm(np.diff(q, axis=0), axis=1)
        far = np.concatenate([[0], np.cumsum(step)]) / step.sum()
        best, at = np.full(len(n), 1e9), np.zeros(len(n))
        for a, b, fa, fb in zip(q, q[1:], far, far[1:]):
            d = b - a
            m = np.clip((X - a) @ d / (d @ d), 0, 1)
            e = np.hypot(*(X - a - m[:, None] * d).T)
            nearer = e < best
            best, at = np.where(nearer, e, best), np.where(nearer, fa + (fb - fa) * m, at)
        fade = ease(at, 0, ends[0]) * (1 - ease(at, 1 - ends[1], 1)) if ends[0] else 1 - ease(at, 1 - ends[1], 1)
        w = w * (0.55 + 0.45 * fade) * (0.85 + 0.5 * at)  # narrow where the cloth is pinched, wider where the fold runs out
        d = np.sqrt((best / w) ** 2 + 0.06)
        shape = -np.exp(-(d ** 1.25)) + 0.42 * np.exp(-((best / w - 1.9) / 0.95) ** 2)
        if self.seen is not None:
            fade = fade * self.seen[n]
        c.h[n] += (DEEP * c.depth * deep * fade * shape).astype(np.float32)

    def crumple(self, a, b, much):
        """Shallow unrest between two places along the limb, pulled out round it."""
        c, r = self.c, self.r
        q = np.stack([self.t * 30, np.cos(self.s / r) * r * 13, np.sin(self.s / r) * r * 13], 1) @ np.linalg.qr(np.random.default_rng(5).normal(size=(3, 3)))[0]
        k = ease(self.t, a, a + 0.06) * (1 - ease(self.t, b - 0.06, b))
        c.h += (tex.noise(q, 1.0, int(c.r.integers(1 << 20)), 2) * k * much * DEEP * c.depth * 0.20).astype(np.float32)


def fan(q, creases, wide):
    """Creases that meet on the inner side of a joint and spread on their way round. creases: (where along the limb, how much it runs away
    from the joint, from and to which angle, depth). Some split in two."""
    r, some = q.r, q.c.r
    for k, (at, away, left, right, deep) in enumerate(creases):
        f = np.linspace(left * some.uniform(0.85, 1.15), right * some.uniform(0.85, 1.15), 7)
        lean = some.normal(0, 0.005)
        t = at + some.normal(0, 0.003) + away * np.abs(f) ** 1.4 + lean * f + some.normal(0, 0.0022, 7)
        q.fold(np.stack([t, f * r], 1), wide, deep, (0.30, 0.30))
        if k % 2 == 0:
            i, way = (4, 1) if right > -left else (2, -1)
            off = np.sign(away) * some.uniform(0.020, 0.032)
            q.fold([(t[i], f[i] * r), (t[i] + off * 0.6, (f[i] + way * 0.45) * r), (t[i] + off, (f[i] + way * 1.0) * r)], wide * 0.9, deep * 0.6, (0.1, 0.6))


def pile(q, rows, wide, dip):
    """Cloth pushed together from below: arcs that lie on each other and never close to a ring. rows: (height, middle and half width of the arc, depth)."""
    r, some = q.r, q.c.r
    for up, middle, half, deep in rows:
        half *= some.uniform(0.85, 1.15)
        f = np.linspace(-half, half, 7)
        t = up + dip * (0.5 - np.cos(f * 1.1)) + some.normal(0, 0.006) * f + some.normal(0, 0.0025, 7)
        q.fold(np.stack([t, (middle + some.normal(0, 0.2) + f) * r], 1), wide, deep, (0.35, 0.35))


def elbow(c, p, s):
    """Creases that fan out from the inside of the elbow, and long pulls along the forearm and round the upper arm."""
    a, j, b = p["upperarm_" + s], p["lowerarm_" + s], p["hand_" + s]
    up, low = unit(j - a), unit(b - j)
    q = c.limb(j, up + low, low - up)
    r = q.r
    fan(q, ((-0.050, -0.020, -1.9, 0.6, 0.8), (-0.022, -0.012, -0.7, 2.3, 1.0), (0.001, 0.003, -2.0, 1.7, 1.15), (0.022, 0.013, -2.4, 0.6, 1.0), (0.046, 0.020, -0.5, 2.0, 0.8)), 0.0052)
    for way in (1, -1):
        q.fold([(0.055, way * 0.9 * r), (0.095, way * 1.6 * r), (0.150, way * 2.1 * r)], 0.0062, 0.6, (0.3, 0.5))
        q.fold([(-0.040, way * 1.3 * r), (-0.095, way * 2.0 * r), (-0.150, way * 2.7 * r)], 0.0074, 0.7, (0.3, 0.5))
    q.crumple(-0.13, 0.17, 1.0)


def armpit(c, p, s, end):
    """Pulls from the armpit round the sleeve and over the chest and the back. end: where the sleeve stops, along the upper arm."""
    a, j = p["upperarm_" + s], p["lowerarm_" + s]
    x = np.sign(a[0])
    q = c.limb(a, j - a, np.array([-x, 0, 0]))
    r = 0.062
    q.s, q.r = q.s * (r / q.r), r
    arm = (c.P[:, 0] - a[0]) * x > -0.03  # only the sleeve
    for way in (1, -1):
        for at, rise, far, deep in ((0.098, 0.050, 2.1, 0.9), (0.130, 0.060, 2.8, 1.0), (0.168, 0.030, 1.9, 0.8)):
            if at < end - 0.02:
                rise, far = rise * c.r.uniform(0.8, 1.2), far * c.r.uniform(0.85, 1.1)
                q.fold([(at, way * 0.2 * r), (at - rise * 0.35, way * far * 0.45 * r), (at - rise, way * far * r)], 0.0066, deep, (0.15, 0.5), arm)
    q.crumple(0.03, max(end, 0.14), 0.7)
    pit = a + unit(j - a) * 0.085 + np.array([-x * 0.035, 0, 0])
    for facing in (1, -1):
        q = c.flat(pit, facing)
        for up, over, deep in ((0.075, 0.050, 0.6), (0.030, 0.095, 0.85), (-0.030, 0.105, 0.7), (-0.085, 0.080, 0.5)):
            q.fold([(up * 0.12, -x * 0.018), (up * 0.45, -x * over * 0.5), (up, -x * over)], 0.0068, deep, (0.12, 0.6), ~arm)


def cuff(c, p, s, end):
    """Cloth pushed together above a rolled sleeve or a cuff. end: where that begins, metres from the elbow along the arm."""
    a, j, b = p["upperarm_" + s], p["lowerarm_" + s], p["hand_" + s]
    along = j - a if end < 0 else b - j
    q = c.limb(j + unit(along) * end, -along, FRONT)
    pile(q, ((0.014, 0.5, 1.5, 0.8), (0.031, 2.9, 1.7, 0.9), (0.052, -0.6, 1.5, 0.7), (0.076, 2.3, 1.3, 0.5)), 0.0058, 0.010)


def knee(c, p, s):
    """Creases behind the knee that run out to the sides, cloth that sags over and under the kneecap, and long pulls down the thigh."""
    a, j, b = p["thigh_" + s], p["calf_" + s], p["foot_" + s]
    q = c.limb(j, b - a, -FRONT)
    r = q.r
    fan(q, ((-0.052, -0.036, -0.6, 2.1, 0.85), (-0.024, -0.024, -2.3, 0.9, 1.15), (0.002, 0.005, -1.3, 2.2, 1.2), (0.026, 0.024, -2.2, 0.7, 1.0), (0.056, 0.034, -0.4, 1.9, 0.75)), 0.0074)
    pile(q, ((-0.105, np.pi + 0.4, 1.0, 0.45), (-0.062, np.pi - 0.3, 1.3, 0.7), (0.064, np.pi + 0.3, 1.2, 0.65)), 0.0098, -0.030)
    for way in (1, -1):  # from the inside of the thigh to the outside of the knee, and the other way below
        q.fold([(-0.250, way * 1.0 * r), (-0.170, way * 1.7 * r), (-0.095, way * 2.2 * r)], 0.0105, 0.6, (0.4, 0.4))
        q.fold([(0.080, way * 1.2 * r), (0.140, way * 0.7 * r), (0.200, way * 0.2 * r)], 0.0090, 0.5, (0.3, 0.5))
    q.crumple(-0.20, 0.18, 1.0)


def crotch(c, at):
    """Pulls that spread from between the legs, over the front of the thigh and under the seat."""
    front, back = c.flat(at, 1), c.flat(at, -1)
    for x in (1, -1):
        for q, rays in ((front, ((0.028, 0.012, 0.075, 0.085, 0.7), (0.010, 0.014, 0.034, 0.115, 1.0), (-0.012, 0.018, -0.026, 0.125, 1.05), (-0.040, 0.022, -0.090, 0.100, 0.8), (-0.080, 0.026, -0.155, 0.075, 0.55))),
                        (back, ((0.020, 0.010, 0.060, 0.070, 0.5), (-0.004, 0.014, -0.014, 0.115, 1.0), (-0.032, 0.018, -0.060, 0.110, 0.95), (-0.070, 0.022, -0.125, 0.085, 0.65)))):
            for y0, x0, y1, x1, deep in rays:
                y1, x1 = y1 + c.r.normal(0, 0.007), x1 * c.r.uniform(0.8, 1.15)
                q.fold([(y0, x * x0), ((y0 + y1) * 0.5 + (y1 - y0) * 0.10 + c.r.normal(0, 0.003), x * (x0 + x1) * 0.45), (y1, x * x1)], 0.0074, deep, (0.10, 0.6))


def ankle(c, p, s, end):
    """Trousers piled up above the shoe or the boot. end: the height at which they stop being seen."""
    j, b = p["calf_" + s], p["foot_" + s]
    along = j - b
    q = c.limb(b + along * ((end - b[1]) / along[1]), along, FRONT)
    pile(q, ((0.018, 0.1, 1.5, 1.0), (0.036, 3.0, 1.7, 1.0), (0.060, -0.4, 1.6, 1.05), (0.084, 2.6, 1.5, 0.85), (0.114, 0.5, 1.4, 0.7), (0.152, -2.6, 1.2, 0.5)), 0.0086, 0.014)
    q.crumple(-0.02, 0.20, 1.2)


def parts(x, F):
    """Which of the unconnected pieces every triangle belongs to."""
    at = np.unique(np.round(x * 1e5).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    G = at[F]
    e = coo_matrix((np.ones(G.size), (G.ravel(), np.roll(G, -1, 1).ravel())), shape=(at.max() + 1,) * 2)
    return connected_components(e, False)[1][G[:, 0]]


class Model:
    """A finished file: the mesh with the clothes, the bones in the rest and the pictures of the material."""

    def __init__(self, path):
        self.g, self.blob = gltf.read(path)
        g, b = self.g, self.blob
        skin = g["skins"][0]
        self.names = [g["nodes"][j]["name"] for j in skin["joints"]]
        self.who = g["nodes"][g["scenes"][0]["nodes"][0]]["name"]
        binds = gltf.numbers(g, b, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
        self.bones = {n: np.linalg.inv(m)[:3, 3] for n, m in zip(self.names, binds)}
        p = next(m for m in g["meshes"] if m["name"] == self.who + "-body")["primitives"][0]
        x, n, uv, j, w = (gltf.numbers(g, b, p["attributes"][k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "JOINTS_0", "WEIGHTS_0"))
        self.x, self.n, self.uv, self.F = x.astype(float), n.astype(float), uv.astype(float), gltf.numbers(g, b, p["indices"]).reshape(-1, 3).astype(int)
        self.W = np.zeros((len(x), len(self.names)))
        for k in range(4):
            np.add.at(self.W, (np.arange(len(x)), j[:, k].astype(int)), w[:, k])
        self.part = parts(self.x, self.F)
        self.material = g["materials"][p["material"]]
        pbr = self.material["pbrMetallicRoughness"]
        self.image = {k: g["textures"][t["index"]]["source"] for k, t in dict(normal=self.material["normalTexture"], color=pbr["baseColorTexture"], orm=pbr["metallicRoughnessTexture"]).items()}

    def held(self, *bones):
        return self.W[:, [i for i, n in enumerate(self.names) if n.startswith(bones)]].sum(1)

    def picture(self, k):
        v = self.g["bufferViews"][self.g["images"][self.image[k]]["bufferView"]]
        at = v.get("byteOffset", 0)
        return np.asarray(Image.open(io.BytesIO(self.blob[at:at + v["byteLength"]])).convert("RGB")).astype(np.float32) / 255

    def save(self, path, pictures):
        """Everything as it was, with these pictures in place of the old ones."""
        g = self.g
        views = [bytes(self.blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]) for v in g["bufferViews"]]
        for k, a in pictures.items():
            im, f = g["images"][self.image[k]], io.BytesIO()
            Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(f, "PNG") if k == "normal" else \
                Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(f, "JPEG", quality=93, subsampling=0)
            im["mimeType"] = "image/png" if k == "normal" else "image/jpeg"
            views[im["bufferView"]] = f.getvalue()
        blob = bytearray()
        for v, d in zip(g["bufferViews"], views):
            v["byteOffset"], v["byteLength"] = len(blob), len(d)
            blob += d + bytes(-len(d) % 4)
        w = gltf.Writer.__new__(gltf.Writer)
        w.g, w.blob = g, blob
        w.save(path)


def garments(m, coat=False):
    """The pieces with sleeves and with trouser legs: the ones that reach furthest down the arm and the leg, shoes and cuffs left out.
    coat: the piece with the sleeves hangs down over the legs, and is not taken for the trousers."""
    big = [k for k in np.unique(m.part) if (m.part == k).sum() > 1000]
    points = {k: np.unique(m.F[m.part == k]) for k in big}
    arm, leg = m.held("upperarm", "elbow", "lowerarm", "forearm"), m.held("calf", "knee", "thigh")
    down = lambda i, a, b: ((m.x[i] - m.bones[a]) @ unit(m.bones[b] - m.bones[a])).max()
    sleeves = [k for k in big if (arm[points[k]] > 0.8).sum() > 60]
    sleeve = max(sleeves, key=lambda k: down(points[k][m.x[points[k], 0] > 0], "upperarm_l", "hand_l")) if sleeves else None
    legs = [k for k in big if (leg[points[k]] > 0.8).sum() > 200 and not (coat and k == sleeve)]
    return (sleeve,
            max(legs, key=lambda k: np.ptp(m.x[points[k], 1])) if legs else None)


def over_cloth(m, shoe, legs):
    """How high a boot or a rolled hem covers the trousers, or None where the trousers fall over it."""
    top = m.x[shoe, 1].max()
    ring, inside = (m.x[i][np.abs(m.x[i, 1] - top + 0.015) < 0.02] for i in (shoe, legs))
    middle = ring.mean(0)
    size = lambda v: np.median(np.hypot(*(v - middle)[:, [0, 2]].T))
    inside = inside[np.hypot(*(inside - middle)[:, [0, 2]].T) < 0.13]
    return top if len(inside) < 3 or size(inside) < size(ring) else None


def fold(m, P, N, piece):
    """Heights for the texels at P, in metres. piece: which garment each is on."""
    how, p, out = CLOTH[m.who], m.bones, np.zeros(len(P), np.float32)
    sleeve, legs = garments(m, how.get("coat"))
    seed = sum(map(ord, m.who))
    if "sleeves" in how and sleeve is not None:
        on = piece == sleeve
        c = Cloth(P[on], N[on], **how["sleeves"], seed=seed)
        mine = np.unique(m.F[m.part == sleeve])
        for s, x in dict(l=1, r=-1).items():
            a, j, b = (p[n + s] for n in ("upperarm_", "lowerarm_", "hand_"))
            v = m.x[mine]
            v = v[(v[:, 0] * x > a[0] * x) & (m.held("upperarm", "elbow", "lowerarm", "forearm")[mine] > 0.5)]
            end = ((v - j) @ unit(b - j)).max() if len(v) else 0  # metres past the elbow
            rolls = [i for i in (np.unique(m.F[m.part == k]) for k in np.unique(m.part[m.part != sleeve])) if len(i) > 80 and m.x[i, 0].mean() * x > 0 and m.held("upperarm", "elbow")[i].mean() > 0.6]
            if rolls:
                end = min(end, min(((m.x[i] - j) @ unit(j - a)).min() for i in rolls))
            armpit(c, p, s, np.linalg.norm(j - a) + min(end, 0))
            if end > 0.04:
                elbow(c, p, s)
            cuff(c, p, s, end - 0.045 if end > 0.04 else end)
        out[on] = c.h
    if "legs" in how and legs is not None:
        on = piece == legs
        c = Cloth(P[on], N[on], **how["legs"], seed=seed + 50)
        T = m.x[m.F[m.part == legs]]
        middle = p["pelvis"][0]
        over = (T[:, :, 0].min(1) < middle) & (T[:, :, 0].max(1) > middle) & (T[:, :, 1].min(1) > p["calf_l"][1] + 0.15)
        low = T[over][:, :, 1].min(1)
        crotch(c, np.array([middle, np.quantile(low, 0.03), 0]))
        shoes = [i for i in (np.unique(m.F[m.part == k]) for k in np.unique(m.part[m.part != legs])) if len(i) > 80 and m.held("calf", "foot", "ball")[i].mean() > 0.9]
        for s, x in dict(l=1, r=-1).items():
            knee(c, p, s)
            hem = T[(T[:, :, 0].mean(1) - middle) * x > 0][:, :, 1].min()
            ankle(c, p, s, max([hem, how.get("boots", 0), *(top for top in (over_cloth(m, i, np.unique(m.F[m.part == legs])) for i in shoes if m.x[i, 0].mean() * x > 0) if top)]))
        out[on] = c.h
    return out


def paint(path, out=None):
    m = Model(path)
    if m.material.get("extras", {}).get("folds"):
        raise SystemExit(f"{path} has its folds already")
    if m.who not in CLOTH:
        raise SystemExit(f"folds.py does not know what {m.who} wears")
    old = {k: m.picture(k) for k in m.image}
    res = old["normal"].shape[0]
    corner = m.F.ravel()
    uv = m.uv[corner] * [1, -1] + [0, 1]
    vals = np.concatenate([m.x[corner], m.n[corner], np.repeat(m.part, 3)[:, None]], 1).astype(np.float32)
    img, mask = tex.raster(uv, np.arange(len(corner)).reshape(-1, 3), vals, res)
    P, N, piece = img[..., :3], img[..., 3:6], np.rint(img[..., 6]).astype(int)
    N = N / np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-6)
    h = np.zeros((res, res), np.float32)
    h[mask] = fold(m, P[mask].astype(float), N[mask].astype(float), piece[mask])
    slope = np.clip(tex.gradient(P, h, mask), -1.6, 1.6)
    # The frame of the texture: which way it runs to the right and up on the surface.
    right = tex.gradient(P, np.broadcast_to(np.arange(res, dtype=np.float32), (res, res)), mask)
    right -= N * (right * N).sum(-1, keepdims=True)
    right /= np.maximum(np.linalg.norm(right, axis=-1, keepdims=True), 1e-9)
    up = tex.gradient(P, -np.broadcast_to(np.arange(res, dtype=np.float32)[:, None], (res, res)), mask)
    side = np.cross(N, right)
    up = side * np.where((side * up).sum(-1, keepdims=True) < 0, -1, 1)
    n = old["normal"] * 2 - 1
    n[..., 0] -= n[..., 2] * (slope * right).sum(-1)
    n[..., 1] -= n[..., 2] * (slope * up).sum(-1)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    deep = np.clip(-h / DEEP, 0, 1)[..., None]
    high = np.clip(h / DEEP, 0, 1)[..., None]
    new = dict(normal=n * 0.5 + 0.5, color=old["color"] * (1 - 0.13 * deep ** 1.5) * (1 + 0.05 * high), orm=old["orm"] * (1 - np.array([0.45, 0, 0]) * deep))
    # Only the texels that changed, and the margin round their islands.
    far, near = distance_transform_edt(~mask, return_indices=True)
    changed = (np.abs(h) > 2e-5)[tuple(near)] & (far < 9)
    for k in new:
        new[k] = np.where(changed[..., None], new[k][tuple(near)], old[k])
    m.material.setdefault("extras", {})["folds"] = 1
    m.save(out or path, new)
    print(m.who, f"folds on {changed.sum() / mask.sum():.0%} of the clothes, up to {-h.min() * 1000:.1f} mm deep")
    return h, mask


if __name__ == "__main__":
    paint(*sys.argv[1:])
