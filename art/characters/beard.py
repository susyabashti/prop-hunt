"""Beards, moustaches and stubble out of single hairs that can be told apart.

What makes a beard look real close up, seen in photographs: a dark, soft coat near the skin; over it locks in which every hair has its
own colour, bend and end; on top lighter hairs that cross the others and stand off at the rim; and where the beard begins, a few short
ones alone on the skin. Each of these is a layer of its own here, and has its own pictures on the sheet.

The sheet has the same places as hair.atlas(), so a Hunter changes over with STRANDS instead of HAIR in body.py, and every function of hair.py still fits."""
import numpy as np
from PIL import Image

import skinpaint
import hair
from skinpaint import blur, step

UNDER = hair.DENSE[:2]  # the soft coat below
LOCK = hair.DENSE[2:]   # hairs that lie together
WISP = hair.THIN        # a few lighter ones over them
SHORT = hair.BROW       # short ones, each alone: brows, stubble, where a beard begins


class Strands:
    """A picture of hairs, drawn one after the other from the back to the front. Each is round: it has a light middle, turned sides and a shadow on those behind it."""

    def __init__(self, res, fine=2, seed=4):
        self.res, self.R, self.fine, self.rng = res, res * fine, fine, np.random.default_rng(seed)
        self.round = 0.42  # how dark a hair's sides are
        self.C, self.A, self.N = np.zeros((self.R, self.R, 3), np.float32), np.zeros((self.R, self.R), np.float32), np.zeros((self.R, self.R, 2), np.float32)

    def hair(self, cell, a, b, way, wide, root, tip, shade=0.5, thin=0.35):
        """a, b = where it begins and ends from root to tip of the cell (0 to 1), way = its middle across the cell at 24 places, wide = texels, root and tip = colours."""
        x0, x1, y0, y1 = cell[0] * self.R, cell[2] * self.R, (1 - cell[3]) * self.R, (1 - cell[1]) * self.R
        rows = np.arange(int(y0 + a * (y1 - y0)), int(min(y0 + b * (y1 - y0), y1 - 2)))
        if len(rows) < 4:
            return
        t = np.linspace(0, 1, len(rows))
        mid = x0 + np.clip(np.interp(t, np.linspace(0, 1, len(way)), way), 0.03, 0.97) * (x1 - x0)
        lean = np.gradient(mid)
        half = 0.5 * wide * self.fine * self.res / 1024 * np.sqrt(1 + lean ** 2) * (1 - (1 - thin) * step(0.35, 1.0, t)) * np.clip((1 - t) * 14, 0.3, 1) * np.clip(0.35 + t * 7, 0, 1)
        m = int(half.max() * 2.6 + 3)
        cols = np.floor(mid).astype(int)[:, None] + np.arange(-m, m + 1)[None]
        ok = (cols >= x0 + 1) & (cols < x1 - 1)
        cols = np.clip(cols, int(x0), int(x1) - 1)
        s = (cols + 0.5 - mid[:, None]) / half[:, None]
        on = np.clip((1 - np.abs(s)) * half[:, None] + 0.5, 0, 1) * ok
        k = (rows[:, None], cols)
        self.C[k] *= (1 - shade * np.exp(-(s / 1.5) ** 2) * ok)[..., None]  # its shadow
        s = np.clip(s, -1, 1)
        c = (np.asarray(root) + (np.asarray(tip) - np.asarray(root)) * t[:, None])[:, None] * (1 - self.round * s ** 2)[..., None]
        self.C[k] = self.C[k] * (1 - on[..., None]) + c * on[..., None]
        self.N[k] = self.N[k] * (1 - on[..., None]) + np.stack([0.80 * s, -0.80 * s * np.clip(lean, -1, 1)[:, None]], -1) * on[..., None]
        self.A[k] = np.maximum(self.A[k], on)

    def way(self, a, b, wave, turns, hook=0.0):
        """A middle line from a to b across the cell with a wave and a bend at its end."""
        t, r = np.linspace(0, 1, 24), self.rng
        return a + (b - a) * t ** 1.3 + wave * np.sin(2 * np.pi * (turns * t + r.random())) * np.clip(t * 4, 0.1, 1) + hook * t ** 3

    def done(self):
        small = lambda q: np.stack([np.asarray(Image.fromarray(q[..., i]).resize((self.res, self.res), Image.BOX)) for i in range(q.shape[2])], -1)
        a = small(self.A[..., None])
        C, N = small(self.C * self.A[..., None]) / np.maximum(a, 1e-3), small(self.N * self.A[..., None]) / np.maximum(a, 1e-3)
        # between the hairs lies the colour of those next to them, so that no edge is light or dark
        near, far = blur(a[..., 0], 5)[..., None], blur(a[..., 0], 40)[..., None]
        around = lambda r, w: np.stack([blur((C * a)[..., i], r) for i in range(3)], -1) / np.maximum(w, 1e-4)
        fill = np.where(near > 0.02, around(5, near), around(40, far))
        f = np.clip(a * 3, 0, 1)
        C, N = C * f + fill * (1 - f), N * f
        z = np.sqrt(np.clip(1 - (N ** 2).sum(-1, keepdims=True), 0.05, 1))
        return np.concatenate([np.clip(C, 0.008, 0.95), np.clip(a * 1.1, 0, 1)], 2), np.concatenate([N, z], 2) * 0.5 + 0.5


LONG, LONG_WISP = hair.DENSE[5:7], hair.THIN[5:]  # with sheet(long=…): hair that falls to the shoulders, and may have another colour


def sheet(res=1024, dark="#2b1d13", light="#a08763", grey="#cfc6ba", greys=0.12, seed=4, wave=1.0, lash="#1c120c", long=None, plait=False):
    """Paint the hairs. dark and light = the range of one head's hairs, greys = the share without colour, wave = how much they bend.
    long = (dark, light) of long hair on the head: LONG and LONG_WISP are for it then, and LOCK[:3] and WISP[:5] for the beard. plait = hair.SOLID is a plait, for braids.
    Returns colour with opacity, and the relief."""
    S = Strands(res, seed=seed)
    r = S.rng
    d, l, g = (skinpaint.rgb(q).astype(np.float32) for q in (dark, light, grey))
    pale = float(np.clip((d.mean() - 0.08) / 0.22, 0, 1))  # light shines through white hair, so its shadows are weak
    deep = lambda k: k + (1 - k) * 0.85 * pale
    shade = lambda k: k * (1 - 0.70 * pale)
    S.round = shade(S.round)

    def tone(t):
        """A colour between dark and light, and now and then a grey hair."""
        c = d + (l - d) * np.clip(t, -0.25, 1.4)
        if r.random() < greys:
            c = g * deep(0.45 + 0.5 * np.clip(t, 0, 1))
        return np.clip(c * (1 + r.normal(0, 0.06) + r.normal(0, 0.012, 3)), 0.006, 0.95)

    def leaf(x, rough):
        """Where a hair of a lock begins: later at its sides, so that no lock has corners."""
        return np.clip(1.1 * abs(x - 0.5) ** 1.5 * r.uniform(0.6, 1.4) + rough * r.random() ** 2, 0, 0.6)

    for c in UNDER:  # fine and dark, thinning out toward every side
        for i in range(85):
            f = i / 85
            x, t = np.clip(r.normal(0.5, 0.20), 0.04, 0.96), r.normal(0.12 + 0.25 * f, 0.18)
            S.hair(c, leaf(x, 0.20), r.uniform(0.45, 1.0) * (1 - 0.35 * abs(x - 0.5)), S.way(x, 0.5 + (x - 0.5) * r.uniform(0.9, 1.6) + r.normal(0, 0.07), 0.05 * wave, r.uniform(0.6, 1.6), r.normal(0, 0.08) * wave),
                   r.uniform(3.2, 5.2), tone(t) * deep(0.8), tone(t) * 1.05, shade(0.22))
    for c in LOCK:
        if (long and c in LONG) or (plait and c == hair.SOLID):
            continue
        lean = r.normal(0, 0.10)
        for i in range(36):
            f = i / 36  # 0 at the back, 1 in front
            x = np.clip(r.normal(0.5, 0.17), 0.05, 0.95)
            t = r.normal(0.10 + 0.70 * f ** 1.5, 0.25)
            S.hair(c, leaf(x, 0.25), r.uniform(0.45, 1.0) if r.random() < 0.75 else r.uniform(0.9, 1.0),
                   S.way(x, 0.5 + lean + (x - 0.5) * r.uniform(0.6, 2.0) + r.normal(0, 0.08), 0.06 * wave, r.uniform(0.5, 1.5), r.normal(0, 0.14) * wave),
                   r.uniform(4.0, 6.5), tone(t - 0.1) * deep(0.60 + 0.25 * f), tone(t) * (1.0 + 0.15 * f), shade(0.42))
    for c in WISP:
        if long and c in LONG_WISP:
            continue
        for i in range(r.integers(6, 9)):
            x = r.uniform(0.15, 0.85)
            t = r.normal(0.80, 0.30)
            S.hair(c, r.uniform(0, 0.10), r.uniform(0.60, 1.0), S.way(x, np.clip(x + r.normal(0, 0.20), 0.08, 0.92), 0.04 * wave, r.uniform(0.4, 1.0), r.normal(0, 0.12) * wave),
                   r.uniform(5.0, 7.0), tone(t - 0.2) * deep(0.7), tone(t) * 1.15, shade(0.5))
    for c in SHORT:
        for i in range(r.integers(9, 13)):
            x, b = r.uniform(0.10, 0.90), r.uniform(0, 0.35)
            t = r.normal(0.38, 0.22)
            S.hair(c, b, min(b + r.uniform(0.45, 0.85), 1), S.way(x, x + r.normal(0, 0.09), 0.02 * wave, 0.6, r.normal(0, 0.06)), r.uniform(4.5, 6.5), tone(t) * deep(0.75), tone(t), shade(0.4), 0.15)
    if long:
        d, l = (skinpaint.rgb(q).astype(np.float32) for q in long)
        for c in (*LONG, *LONG_WISP):
            thin = c in LONG_WISP
            bow = r.uniform(0, 1), r.uniform(1.4, 2.2)  # hairs of one lock wave together
            for i in range(9 if thin else 46):
                f = i / 46
                x, t = np.clip(r.normal(0.5, 0.24 if thin else 0.19), 0.06, 0.94), r.normal(0.55 if thin else 0.12 + 0.65 * f ** 1.5, 0.26)
                q = np.linspace(0, 1, 24)
                way = x + (0.5 - x) * 0.35 * q + 0.055 * wave * np.sin(2 * np.pi * (bow[0] + bow[1] * r.uniform(0.75, 1.25) * q) + r.normal(0, 0.7)) * np.clip(q * 4, 0, 1) + 0.02 * np.sin(2 * np.pi * (r.random() + r.uniform(2, 4) * q)) + r.normal(0, 0.06) * q ** 2
                S.hair(c, leaf(x, 0.10), r.uniform(0.60, 1.0), way, r.uniform(3.2, 5.0), tone(t - 0.1) * (0.60 + 0.25 * f), tone(t), 0.35)
    if plait:  # locks that come from the outside in turn and dive under each other in the middle
        d, l = (skinpaint.rgb(q).astype(np.float32) for q in (dark, light))
        c, n = hair.SOLID, hair.PLAITS
        box = slice(int((1 - c[3]) * S.R), int((1 - c[1]) * S.R)), slice(int(c[0] * S.R), int(c[2] * S.R))
        S.A[box], S.C[box] = 1, d * 0.35
        for k in range(-2, 2 * n + 1):
            left = k % 2 == 0
            for i in r.permutation(26):
                f, t = (i + r.random()) / 26, r.normal(0.42, 0.30)  # f = place across the lock, from its upper to its lower edge
                a, b = k / 2 + 0.02 + 0.92 * f, k / 2 + 0.72 + 0.50 * f + r.normal(0, 0.03)
                q = np.linspace(0, 1, 24)
                way = 0.5 * q ** 0.8 * (1.02 + 0.10 * f) + 0.012 * np.sin(2 * np.pi * (r.random() + q))
                if a < 0:
                    continue
                high = np.sin(np.pi * np.clip(f, 0.03, 0.97)) ** 0.8
                S.hair(c, a / n, b / n, way if left else 1 - way, r.uniform(2.4, 3.6), tone(t + 0.15) * (0.40 + 1.0 * high), tone(t + 0.15) * (0.15 + 0.60 * high), 0.35, 0.8)
    e = skinpaint.rgb(lash)
    for i, c in enumerate(hair.LASH):
        for x in np.linspace(0.18, 0.82, 3 + i % 2) + r.normal(0, 0.03, 3 + i % 2):
            S.hair(c, 0, r.uniform(0.85, 1), S.way(x, x + r.normal(0, 0.12), 0, 1, r.normal(0, 0.05)), 7, e, e * 1.2, 0.2, 0.15)
    return S.done()


def painted(look):
    """The hair of a Hunter's body.py: colour with opacity, and its relief if it is of the new kind."""
    return sheet(**look.STRANDS) if hasattr(look, "STRANDS") else (hair.atlas(1024, **look.HAIR), None)


def one_way():
    """Blender turns the relief of hair round where a strand is seen from behind, which makes it black. The game does not, so neither do pictures."""
    import bpy
    for m in bpy.data.materials:
        b = m.use_nodes and m.node_tree.nodes.get("Principled BSDF")
        if not b or "hair" not in m.name or not b.inputs["Normal"].links or b.inputs["Normal"].links[0].from_node.type == "VECT_MATH":
            continue
        t, relief = m.node_tree, b.inputs["Normal"].links[0].from_socket
        side, sign, turn = (t.nodes.new(q) for q in ("ShaderNodeNewGeometry", "ShaderNodeMath", "ShaderNodeVectorMath"))
        sign.operation, sign.inputs[1].default_value, sign.inputs[2].default_value, turn.operation = "MULTIPLY_ADD", -2, 1, "SCALE"
        t.links.new(side.outputs["Backfacing"], sign.inputs[0])
        t.links.new(relief, turn.inputs[0])
        t.links.new(sign.outputs[0], turn.inputs["Scale"])
        t.links.new(turn.outputs[0], b.inputs["Normal"])


# ---------------------------------------------------------------- growing

def even(H, dens, n, seed):
    """Places for roots, as scatter(), but at even distances, so that neither holes nor tufts form by chance."""
    u, v = hair.scatter(H, dens, n * 7, seed)
    p = H.at(u, v)[0]
    near, take = np.full(len(p), 9.0), [0]
    r = np.random.default_rng(seed).uniform(0.75, 1.25, len(p))  # not a grid either
    for _ in range(n - 1):
        near = np.minimum(near, np.linalg.norm(p - p[take[-1]], axis=1))
        take.append(int((near * r).argmax()))
    return u[take], v[take]


def flow(p, n, u, w):
    """Which way a beard falls: down the cheeks, forward under the jaw, and together at the chin."""
    front, under = step(0.200, 0.040, w), step(0.630, 0.700, u)
    d = np.stack([0.10 * np.sign(p[:, 0]) * (1 - front) - 0.7 * p[:, 0] * front, -0.18 - 0.85 * under * (0.4 + 0.6 * front), np.full(len(p), -1.0) + 0.25 * under], 1)
    return d / np.linalg.norm(d, axis=1, keepdims=True), front, under


def walk(H, u, v, d, length, lay, seg, flare=0.5, stray=0.15, bend=0.3, gravity=0.3, seed=0):
    """Hairs from their roots. lay = how far from the skin each comes to lie, flare = how steeply it leaves the skin, stray = how far from the
    common way it points, bend = how much it turns on its way."""
    rng = np.random.default_rng(seed)
    p, n, *_ = H.at(u, v)
    m = len(p)
    off, turn = rng.normal(0, 1, (m, 3)) * stray, rng.normal(0, 1, (m, 3)) * bend
    off, turn = (q - n * (q * n).sum(1, keepdims=True) * 0.6 for q in (off, turn))
    x = p + n * 0.0002
    C, N = [x], [n]
    for s in range(1, seg + 1):
        t = (s - 0.5) / seg
        q = d + off + turn * (t - 0.35) + n * np.reshape(flare, (-1, 1)) * (1 - t) + np.array([0, 0, -1.0]) * gravity * t
        q /= np.linalg.norm(q, axis=1, keepdims=True)
        x = x + q * (length / seg)[:, None]
        x, k = H.outside(x, lay * min(1, 0.35 + 0.75 * s / seg))
        C.append(x), N.append(k)
    return np.stack(C, 1), np.stack(N, 1)


def full(H, eyes, n=(320, 400, 380, 240), chin=0.034, cheek=0.020, thick=0.011, width=(0.0125, 0.0080, 0.0066, 0.0060), seed=5, seg=(1, 2, 2, 1), stray=1.0, area=None, point=0.0, side=0.30):
    """A full beard in four layers: coat, locks, single hairs over them, and short hairs on the skin where it begins. n and width go by layer.
    chin and cheek = lengths in metres, thick = how far it stands off the chin, point = how much shorter it is at the sides of the chin,
    side = how far it stands off in front of the ears, as a share of thick. Returns for each layer its strands, normals, widths and cells."""
    S = skinpaint.Sheet(H.P, H.N, H.mask)
    grows = skinpaint.beard_area(S, eyes).astype(np.float32)
    grows = np.maximum(grows, step(0.030, 0.016, S.w) * step(0.552, 0.562, S.u) * step(0.60, 0.59, S.u) * S.mask)  # the tuft under the lip
    if area:
        grows = grows * area(S)
    soft = blur(grows, S.res / 130)  # 1 well inside, 0.5 at the line
    out = []
    for i, cells in enumerate((UNDER, LOCK, WISP, SHORT)):
        if not n[i]:
            continue
        rng = np.random.default_rng(seed + i)
        if i == 3:
            dens = step(0.02, 0.30, soft) * step(0.96, 0.60, soft) * (0.3 + 0.7 * step(0.0, 0.4, soft))
        else:
            dens = step((0.40, 0.30, 0.35)[i], 0.75, soft) * step(0.2, 0.5, grows)
        u, v = even(H, dens, n[i], seed + i)
        p, nr, *_ = H.at(u, v)
        y = np.clip(((1 - v) * S.res).astype(int), 0, S.res - 1), np.clip((u * S.res).astype(int), 0, S.res - 1)
        inside = step(0.30, 0.95, soft[y])
        d, front, under = flow(p, nr, u, np.abs(v - 0.5))
        L = (cheek + (chin - cheek) * front ** 1.2) * np.interp(u, [0.42, 0.55, 0.64, 0.73], [0.70, 0.95, 1.0, 0.75]) * (0.45 + 0.55 * inside) * (1 - point * step(0.010, 0.065, np.abs(v - 0.5)))
        T = thick * (side + (1 - side) * front) * (0.25 + 0.75 * inside)
        if i == 0:
            q = walk(H, u, v, d, L * rng.uniform(0.70, 1.0, n[0]), T * rng.uniform(0.10, 0.60, n[0]), seg[0], 0.5, 0.20 * stray, 0.25 * stray, seed=seed)
        elif i == 1:
            q = walk(H, u, v, d, L * rng.uniform(0.85, 1.05, n[1]), T * rng.uniform(0.25, 0.90, n[1]), seg[1], 0.7, 0.20 * stray, 0.40 * stray, seed=seed + 1)
        elif i == 2:
            q = walk(H, u, v, d, L * rng.uniform(0.75, 1.12, n[2]), T * rng.uniform(0.70, 1.10, n[2]), seg[2], 0.9, 0.28 * stray, 0.40 * stray, seed=seed + 2)
        else:
            q = walk(H, u, v, d, rng.uniform(0.0055, 0.0095, n[3]), np.full(n[3], 0.0006), seg[3], 0.12, 0.30, 0.1, seed=seed + 3)
        w = width[i] * rng.uniform(0.75, 1.2, n[i]) * (1 if i == 3 else 0.65 + 0.35 * inside)
        ok = (skinpaint.from_ear(q[0], eyes) > 1.10).all(1)
        out.append((q[0][ok], q[1][ok], w[ok], cells))
    return out


def moustache(H, n=(140, 180, 140, 80), length=0.021, half=0.070, top=0.426, low=0.468, thick=0.0036, width=(0.0060, 0.0052, 0.0056, 0.0050), seed=2, droop=1.0, seg=(1, 2, 2, 1)):
    """A moustache in the same four layers. It starts under the nose, parts in the middle and runs over the corners of the mouth.
    half = its half width on the sheet, top and low = between which lines it grows."""
    out = []
    for i, cells in enumerate((UNDER, LOCK, WISP, SHORT)):
        rng = np.random.default_rng(seed + 10 * i)
        m = n[i]
        side = np.where(np.arange(m) % 2, 1, -1)
        k = np.arange(m) + rng.random(m) * 0.5  # spread evenly: one number runs along the lip, the other up and down
        t = np.mod(k * 0.7548776662, 1) ** 0.9 * (1.06 if i == 3 else 1)
        w = t * half
        up, lo = top + 0.022 * t ** 2.2 + 0.005 * np.exp(-(w / 0.010) ** 2), low + 0.026 * t ** 2
        h = np.mod(k * 0.5698402910, 1) ** (1.5 if i == 3 else 1.0) * (1 if i != 3 else 0.5)
        u, v = up + (lo - up) * h - (0.006 if i == 3 else 0), 0.5 + side * w
        d = H.direction(u, v, 1.0 - 0.10 * t, side * (0.20 + 0.80 * t * (1 - 0.35 * h)))
        rim = np.clip(h * 4, 0.45, 1)
        L = length * (0.65 + 0.55 * t) * (1 - 0.40 * h) * rng.uniform(0.75, 1.1, m)
        lay = thick * np.clip(h * 2.2, 0.15, 1) * (1 - 0.4 * t ** 3)
        if i == 3:
            C, N = walk(H, u, v, d, rng.uniform(0.005, 0.008, m), np.full(m, 0.0006), 1, 0.15, 0.25, 0.1, seed=seed + i)
        else:
            k, stray, bend, flare = ((0.15, 0.55), (0.35, 0.95), (0.85, 1.25))[i], (0.10, 0.14, 0.26)[i], (0.10, 0.18, 0.35)[i], (0.25, 0.35, 0.50)[i]
            C, N = walk(H, u, v, d, L, lay * rng.uniform(*k, m), seg[i], flare * rim ** 2, stray, bend, 0.35 * droop, seed=seed + i)
        out.append((C, N, width[i] * rng.uniform(0.75, 1.2, m) * (1 if i == 3 else np.clip(0.45 + 1.6 * h, 0, 1)), cells))
    return out


def short(q):
    """Short locks need only half of the joints."""
    C, N, w = q
    return C[:, ::2], N[:, ::2], w


def ribbons(name, layers, seed=0, twist=(0.20, 0.30, 0.45, 0.10), puff=0.9, taper=(0.10, 0.20, 0.10, 0.0)):
    """Every layer as an object of hair cards."""
    return [hair.ribbons(f"{name} {i}", C, N, w, cells, seed=seed + i, twist=twist[i], taper=taper[i], puff=puff) for i, (C, N, w, cells) in enumerate(layers)]
