"""Bare skin of the body: chest, back, shoulders and arms, for Hunters without a shirt or with a sleeveless one. It gets a sheet of its own.

    skin = bare.Skin(H, B)                                   # in sheets.py; body.person() must be flexed (muscle.py)
    skin.piece(keep, bare.painter(skin, **look.SKIN, ...))   # the piece for the sheet named `skin`
    H.bare = skin                                            # then the head ends at the neck and meets it there"""
from types import SimpleNamespace

import numpy as np
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import headmesh
import human
import muscle
import sew
import skel
import skinpaint
import stuff as st
from skinpaint import rgb, step


class Skin:
    def __init__(self, H, B, level=3):
        self.H, self.B, self.level = H, B, level
        self.x, self.F, self.W = muscle.surface(H, level)
        self.N = c.normals(self.x, self.F)
        f, ft = human.part("body")
        self.used = np.unique(np.concatenate(f))
        self.of = np.full(human.N, -1)
        self.of[self.used] = np.arange(len(self.used))
        isl = headmesh.islands(f, ft)
        self.quads = self.of[np.array(f)]
        self.head = np.array([(isl[t] < 3).all() for t in ft]) & (self.x[self.quads][:, :, 2].min(1) > B["neck_01"][1][2] - 0.10)
        self.chart = muscle.Chart(*c.surface(H, 1)[:2], B)
        # the line on the neck where head and body meet
        mine = np.zeros(len(self.used), bool)
        mine[self.quads[~self.head].ravel()] = True
        E = np.stack([self.quads[self.head], np.roll(self.quads[self.head], -1, 1)], 2).reshape(-1, 2)
        E = E[mine[E].all(1) & (self.x[E][:, :, 2].min(1) > B["neck_01"][1][2] - 0.10)]
        t = np.linspace(0, 1, 9)[:, None, None]
        self.seam = (self.x[E[:, 0]] * (1 - t) + self.x[E[:, 1]] * t).reshape(-1, 3)
        self.line = cKDTree(self.seam)

    def look(self, P, *vals, k=8):
        """Values of the fine skin at places near it."""
        if not hasattr(self, "tree"):
            self.tree = cKDTree(self.x)
        d, i = self.tree.query(P, k=k, workers=4)
        w = np.exp(-(d / np.maximum(0.62 * d[:, 4:5], 1e-5)) ** 2) + 1e-9
        w /= w.sum(1, keepdims=True)
        return [np.einsum("nk,nk...->n...", w, v[i]).astype(np.float32) for v in vals]

    def meet(self, P, N, mask):
        """Near the seam the head takes the shape of the body's skin."""
        near = mask & (np.abs(P[..., 2] - self.seam[:, 2].mean()) < 0.12)
        k = step(0.055, 0.020, self.line.query(P[near], workers=4)[0])[:, None]
        N[near] = N[near] * (1 - k) + self.look(P[near], self.N)[0] * k

    def fit(self, o, used):
        """The points of the head's game mesh, on the same surface as those of the body."""
        i = self.of[used]
        o.data.vertices.foreach_set("co", self.x[i].astype(np.float32).ravel())
        o.data.update()
        o.data.normals_split_custom_set_from_vertices(self.N[i].tolist())

    def piece(self, keep, paint, scale=1.0, name="skin"):
        """keep(middle of a face, its weights) says which part shows."""
        names = skel.weights()[1]
        m, w = self.x[self.quads].mean(1), self.W[self.quads].mean(1)
        on = ~self.head & np.array([bool(keep(p, q)) for p, q in zip(m, w)])
        Q = self.quads[on]
        y, F, W, N, idx = c.compact(self.x, Q, self.W, self.N, np.arange(len(self.x)))
        T = a.tris(F)
        near = np.zeros(len(self.x), bool)
        near[Q.ravel()] = True
        for _ in range(2):  # a little more than what shows, so that the edges are found too
            more = near[self.quads].any(1)
            near[self.quads[more].ravel()] = True
        n = 4 ** self.level  # so many small faces came from each large one
        G = self.F[np.repeat(near[self.quads].any(1), n)]
        hx, hF, hN = c.compact(self.x, G, self.N)
        hi = dict(x=hx, F=hF, N=hN, ridge=sew.ridges(hx, hF, 60))
        m = y[T].mean(1)
        tw = W[T].mean(1)
        lab = np.where(m[:, 1] < self.B["neck_01"][1][1] - 0.012, 0, 1)
        an = self.angle(m)
        for s, k in (("l", 2), ("r", 5)):
            arm = tw[:, [i for i, q in enumerate(names) if q in ("upperarm_" + s, "lowerarm_" + s, "hand_" + s)]].sum(1) > 0.5
            lab = np.where(arm, k + np.where((an > -90) & (an <= 30), 0, np.where((an > 30) & (an <= 150), 1, 2)), lab)  # cut open along the inside
        return a.Piece(name, y, T, hi, a.tidy(lab, T, 4, 12), paint, scale, [(0, 2), (0, 5), (2, 3), (3, 4), (5, 6), (6, 7)], W=W, N=N)

    def arms(self, P):
        """For places on either arm: how far along (0..1 upper arm, 1..2 forearm), the angle as in muscle.py, and the distance from the bone."""
        p = P * (1, 1, 1)
        p[:, 0] = np.abs(p[:, 0])
        out = []
        for k in "ul":
            o, d, L, f, side = self.chart.arm[k]
            q = p - o
            out.append((q @ d / L, np.degrees(np.arctan2(q @ side, q @ f)), np.linalg.norm(np.cross(q, d), axis=1)))
        (s, a0, r0), (t, a1, r1) = out
        low = (t > 0) & (s > 0.8) & (r1 < 0.085)
        s = np.clip(s, None, 1.05) * step(0.125, 0.098, r0)  # the trunk is not an arm, however near it is
        return np.where(low, 1 + t, s), np.where(low, a1, a0), np.where(low, r1, r0)

    def angle(self, P):
        return self.arms(P)[1]


def nipples(H):
    """Where they are, from the shape in the base mesh that changes their size."""
    i, d = human.target("breast/nipple-size-incr")
    w = np.linalg.norm(d, axis=1)
    return [(H.x[i[m]] * w[m, None]).sum(0) / w[m].sum() for m in (H.x[i][:, 0] > 0, H.x[i][:, 0] < 0)]


def painter(skin, base="#c99274", like=None, red=1.0, sun=1.0, freckles=0.4, hair=(), veins=1.0, marks=(), scars=(), dirt=0.2, sweat=0.3, seed=3, **_):
    """Skin that goes on from the neck of skinpaint.paint() without a visible change.
    hair: (colour, strands, strength) as for the scalp. marks: tattoos, dict(at=place, side=1 left or -1 right, size=metres, picture=square array, turn=degrees, ink=colour).
    scars: lines of places with a side, as (side, places)."""
    H, B, ch = skin.H, skin.B, skin.chart

    def p(t):
        P = np.asarray(t.P, np.float32)
        f = {k: (v[0][0], v[1][0]) if isinstance(v, tuple) else v[0] for k, v in skinpaint.flesh(P[None]).items()}
        n1, n2, pore, lines, mott, mot2 = (f[k] for k in ("n1", "n2", "pore", "lines", "mott", "mot2"))
        c0 = rgb(base)
        own = c0 / rgb(like) if like else np.ones(3)
        C = np.broadcast_to(c0, P.shape).astype(np.float32).copy()
        tone = lambda col: np.clip(rgb(col) * own, 0, 1).astype(np.float32)
        s, an, _ = skin.arms(P)
        arm = step(0.10, 0.30, s)
        outer = arm * np.clip(0.5 - 0.5 * np.cos(np.radians(an + 60)), 0, 1)  # what the sun reaches on hanging arms
        neck = step(0.10, 0.02, skin.line.query(P, workers=4)[0])  # 1 where the head goes on
        up = (P[:, 2] - ch.hip) / (ch.neck - ch.hip)
        tan = np.clip(0.30 + 0.35 * step(-0.1, 0.8, t.N[:, 2]) + 0.45 * outer + 0.20 * step(0.70, 0.95, up) * (1 - arm), 0, 1)
        tan = tan + (1 - tan) * neck
        C = st.mix(C, tone("#d9ab86"), 0.15 * np.clip(mott, 0, 1) + 0.12 * (1 - tan))
        big = st.n_(P, 9, 17, 3, 0.6)
        flush = 0.10 * step(0.55, 0.85, up) * (1 - arm) + 0.10 * arm * outer + 0.05 * np.clip(big, 0, 1.5)
        C = st.mix(C, tone("#b5604c"), red * (0.10 * np.clip(-mott, 0, 1.5) + 0.07 * np.clip(mot2, 0, 1.5) + flush * (1 - neck)))
        C = st.mix(C, tone("#c0785f"), 0.35 * sun * tan * (0.8 + 0.3 * mott))
        a1, r1 = f["spots"]
        C = st.mix(C, tone("#8a5638"), freckles * 0.75 * step(0.30, 0.12, a1 + 0.10 * mot2) * (r1 > 0.72) * (0.35 + 0.4 * tan * (1 - neck)))
        a2, r2 = f["dots"]
        C = st.mix(C, tone("#93603f"), freckles * 0.55 * step(0.32, 0.10, a2) * (r2 > 0.62))
        b1, _, q1 = st.c_(P, 26, 58)  # a few moles
        C = st.mix(C, tone("#5a3524"), 0.75 * step(0.075, 0.045, b1) * (q1 > 0.80) * (1 - neck))
        h = 0.001 * (-0.034 * pore - 0.022 * lines + 0.055 * n1 + 0.016 * n2)
        # furrows between the muscles are a little redder, ridges a little paler
        rd = t.get("ridge")
        C = st.mix(C, tone("#9c5a47"), np.clip(-rd * 55, 0, 0.22) * (1 - neck))
        C = st.mix(C, tone("#dcae8c"), np.clip(rd * 40, 0, 0.12) * (1 - neck))
        # elbows
        el = np.exp(-((s - 1.02) / 0.10) ** 2 - ((np.abs(an) - 180) / 55) ** 2)
        fold = np.exp(-(np.abs(np.sin(s * 95 + 1.6 * st.n_(P, 90, 23, 2))) / 0.30) ** 2) * el
        C = st.mix(C, tone("#8f5646"), 0.42 * el + 0.25 * fold)
        h = h - 0.00035 * fold
        pit = np.exp(-(np.abs(s - 1.0) / 0.012) ** 2) * step(70, 40, np.abs(an))
        C = st.mix(C, tone("#9c5a47"), 0.30 * pit)
        h = h - 0.0004 * pit
        Q = P * np.float32([1, 1, 1])
        Q[:, 0] = np.abs(Q[:, 0])
        # nipples
        for q in nipples(H):
            d = np.linalg.norm(P - q, axis=1)
            r = d * (1 + 0.10 * st.n_(P, 260, 41, 2))
            C = st.mix(C, tone("#8c4c3e"), 0.62 * step(0.0150, 0.0105, r) + 0.18 * step(0.0055, 0.0035, r))
            h = h + 0.0004 * step(0.0150, 0.0110, r) + 0.0002 * n2 * step(0.0150, 0.0110, r)
        # veins under the skin of the arms
        if veins:
            for k, pts in enumerate(muscle.VEINS):
                L = ch.line(pts, gap=0.0006)[:, :3]  # Close together: the dent is measured from the points, and wider steps make a cord of beads.
                L = L + 0.0035 * np.stack([st.n_(L, 34, 60 + k + 7 * j, 2) for j in range(3)], 1)
                d = cKDTree(L).query(Q, workers=4, distance_upper_bound=0.02)[0]
                ends = np.minimum(1, 0.3 + step(0, 0.03, cKDTree(L[[0, -1]]).query(Q, workers=4)[0]))
                v = np.where(np.isfinite(d), np.exp(-(d / 0.0032) ** 2), 0) * ends
                h = h + 0.0007 * veins * v
                C = st.mix(C, np.clip(c0 * (0.78, 0.88, 0.93), 0, 1).astype(np.float32), 0.28 * veins * v)
        for side, pts in scars:
            L = ch.line(pts, gap=0.0004)[:, :3]
            d = cKDTree(L).query(P * np.float32([side, 1, 1]), workers=4, distance_upper_bound=0.02)[0]
            d = np.where(np.isfinite(d), d, 9) * (1 + 0.25 * st.n_(P, 220, 71, 2))
            C = st.mix(C, tone("#e2b79e"), 0.60 * step(0.0024, 0.0008, d))
            C = st.mix(C, tone("#a85f4e"), 0.25 * step(0.0050, 0.0024, d) * step(0.0008, 0.0024, d))
            h = h + 0.0004 * step(0.0024, 0.0008, d) - 0.0003 * np.exp(-((d - 0.0028) / 0.0008) ** 2)
        for m in marks:
            k = ink(skin, P, t.N, **{k: v for k, v in m.items() if k != "ink"})
            C = st.mix(C, m.get("ink", "#26343a"), 0.80 * k * (0.86 + 0.14 * np.clip(mott, -1, 1)) * (1 - 0.35 * pore))
        # hair
        if hair:
            where = hairy(skin, P, up, s, an)
            img = np.zeros((t.res, t.res, 3), np.float32)
            img[t.at] = P
            S = SimpleNamespace(P=img, mask=t.at, res=t.res)
            den = np.zeros((t.res, t.res), np.float32)
            den[t.at] = where
            way = np.zeros((t.res, t.res, 3), np.float32)
            way[t.at] = combed(skin, P, s)
            for j, (col, n, k) in enumerate(hair, 81):
                # A hair is much finer than a dot of the picture, so it only tints it. On the arms it is short and lies flat.
                limb = np.zeros_like(den)
                limb[t.at] = s > 1.0
                for d, long_, loose, much, more in ((den * (1 - limb), 0.014, 0.36, 0.72, 0), (den * limb, 0.009, 0.24, 0.34, 40)):
                    got = skinpaint.strands(S, d, n, long_, j + more, way, spread=loose)[t.at]
                    C = st.mix(C, col, k * much * got)
                    h = h + 0.00004 * got
        # dust and grease, in smears
        g = dirt * step(0.25, 1.5, st.n_(P * np.float32([1, 1, 0.6]), 13, 91, 4, 0.62) + 0.25 * mot2) * (1 - neck)
        C = st.mix(C, "#4d3a2c", 0.50 * g)
        wet = sweat * step(-0.4, 1.0, big + 0.6 * np.clip(-rd * 60, -1, 1))
        r = 0.56 + 0.05 * neck + 0.05 * np.clip(n1, -1, 1) + 0.16 * pore + 0.10 * lines + 0.04 * np.clip(n2, -1, 1) - (0.05 + 0.16 * wet) * (1 - neck) + 0.12 * g
        return dict(color=np.clip(C, 0.02, 0.92), rough=np.clip(r, 0.25, 0.8), height=h)
    return p


def ink(skin, P, N, at, picture, side=1, size=0.1, turn=0, band=False):
    """How dark a tattoo is at each place. at = its middle, as in muscle.py. size = its height; a band goes all the way round the arm."""
    ch = skin.chart
    p = P * np.float32([side, 1, 1])
    n = N * np.float32([side, 1, 1])
    m = ch.at(at)
    pic = np.asarray(picture, np.float32)
    H_, W_ = pic.shape[:2]
    if at[0] in "ul":
        o, d, L, f, out = ch.arm[at[0]]
        q = p - o
        al = (q @ d) - at[1] * L
        r = np.linalg.norm(np.cross(m - o, d))
        an = np.radians((np.degrees(np.arctan2(q @ out, q @ f)) - at[2] + 180) % 360 - 180)
        ok = (np.linalg.norm(np.cross(q, d), axis=1) < 0.085) & (p[:, 0] > 0.10)
        x, y = an * r, -al
        if band:
            x = an / np.pi / 2 * W_ / H_ * size * round(2 * np.pi * r / size * H_ / W_)
    else:
        nr = ch.tree.find_nearest(m)[1]
        e2 = np.array([0, 0, 1.0]) - np.array(nr) * nr[2]
        e2 /= np.linalg.norm(e2)
        q = p - m
        x, y, ok = q @ np.cross(e2, nr), q @ e2, (n @ np.array(nr)) > 0.1
    if turn:
        t = np.radians(turn)
        x, y = x * np.cos(t) + y * np.sin(t), y * np.cos(t) - x * np.sin(t)
    if side < 0:
        x = -x  # a picture is not mirrored on the other arm
    u, v = x / size * H_ / W_ + 0.5, 0.5 - y / size
    ok = ok & (v > 0) & (v < 1)
    if band:
        u = u % 1
    else:
        ok = ok & (u > 0) & (u < 1)
    out = np.zeros(len(P), np.float32)
    i, j = v[ok] * H_ - 0.5, u[ok] * W_ - 0.5
    i0, j0 = np.floor(i).astype(int), np.floor(j).astype(int)
    a_, b_ = (i - i0).astype(np.float32), (j - j0).astype(np.float32)
    at_ = lambda y, x: pic[np.clip(y, 0, H_ - 1), x % W_ if band else np.clip(x, 0, W_ - 1)]
    out[ok] = (at_(i0, j0) * (1 - b_) + at_(i0, j0 + 1) * b_) * (1 - a_) + (at_(i0 + 1, j0) * (1 - b_) + at_(i0 + 1, j0 + 1) * b_) * a_
    return out


def hairy(skin, P, up, s, an):
    """Where a man's body is hairy: across the chest, down to the navel, and on the forearms."""
    X = np.abs(P[:, 0]) / skin.chart.wide
    front = P[:, 1] < skin.B["neck_01"][1][1] - 0.03
    arm = step(0.08, 0.20, s)
    chest = np.exp(-(X / 0.62) ** 2 - ((up - 0.72) / 0.13) ** 2) * (1 - 0.35 * np.exp(-((X - 0.5) / 0.16) ** 2 - ((up - 0.60) / 0.03) ** 2))
    line = np.exp(-(X / 0.11) ** 2) * step(0.62, 0.52, up) + np.exp(-(X / 0.30) ** 2) * step(0.26, 0.10, up)
    fore = step(1.08, 1.40, s) * step(2.02, 1.88, s) * (0.10 + 0.90 * step(35, 100, np.abs(an)))
    return np.clip(0.75 * np.maximum(chest, 0.8 * line) * front * (1 - arm) + 0.34 * fore, 0, 1)


def combed(skin, P, s):
    """Which way it lies: towards the middle and down on the chest, down and outwards on the arms."""
    out = np.stack([-np.sign(P[:, 0]) * 0.7, 0 * P[:, 0], np.full(len(P), -0.8)], 1)
    d = skin.chart.arm["l"][1]
    arm = np.stack([np.sign(P[:, 0]) * d[0], np.full(len(P), d[1]), np.full(len(P), d[2])], 1) + (0, 0.6, 0)
    return np.where((s > 1.0)[:, None], arm, out).astype(np.float32)
