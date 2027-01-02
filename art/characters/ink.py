"""Painting soldiers' gear: one state for colour, height, roughness and metal, and the things that are sewn, pressed or screwed on it."""
import numpy as np

import stuff as st
from skinpaint import rgb, step


def slab(u, v, w, h, r=0.004, at=(0.0, 0.0), turn=0.0):
    """Distance to a rectangle with round corners: below 0 inside."""
    x, y = u - at[0], v - at[1]
    if turn:
        q = np.radians(turn)
        x, y = x * np.cos(q) + y * np.sin(q), -x * np.sin(q) + y * np.cos(q)
    dx, dy = np.abs(x) - w / 2 + r, np.abs(y) - h / 2 + r
    return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - r


# What art/fabrics calls each of the materials below. What has no weave is not in the list.
WOVEN = dict(nylon="cordura", web="webbing", twill="cotton twill", jersey="jersey", suede="suede", sailcloth="sailcloth", hide="leather")


class Ink:
    """`pal` = the colours of one soldier's gear: nylon, web, velcro, thread, hard, dark, pale, dirt."""

    def __init__(self, t, pal, kind="nylon", col=None, **how):
        self.t, self.pal, n = t, pal, len(t.P)
        self.C, self.h, self.r = getattr(self, kind)(col, **how)
        self.cloth = []
        self.weave(kind, 1.0)
        self.m = np.zeros(n, np.float32)

    # -------- what things are made of: colour, height and roughness

    def nylon(self, col=None, seed=401):
        """Cordura: coarse, a little furry, rubbed pale where it bends."""
        P = self.t.P
        slub, mid, big = st.n_(P, 820, seed, 2), st.n_(P, 70, seed + 1, 3), st.n_(P, 13, seed + 2, 3)
        C = st.shade(st.base(self.t, col or self.pal["nylon"]), 1 + 0.05 * slub + 0.045 * mid + 0.06 * big)
        C = st.mix(C, self.pal["dirt"], np.clip(0.06 + 0.10 * big + 0.05 * mid, 0, 0.3))
        return C, 0.00006 * slub, np.clip(0.80 + 0.05 * mid, 0.6, 0.95).astype(np.float32)

    def web(self, col=None, across=None, seed=411):
        """Woven webbing: fine ribs across it."""
        P = self.t.P
        q = across if across is not None else P[:, 2]
        rib = np.sin(q * 2 * np.pi / 0.0026)
        slub, big = st.n_(P, 700, seed, 2), st.n_(P, 24, seed + 1, 3)
        C = st.shade(st.base(self.t, col or self.pal["web"]), 1 + 0.03 * rib + 0.03 * slub + 0.06 * big)
        return C, 0.00007 * rib, np.clip(0.76 + 0.05 * big, 0.5, 0.95).astype(np.float32)

    def velcro(self, col=None, seed=421):
        P = self.t.P
        f, g, big = st.n_(P, 620, seed, 2), st.n_(P, 300, seed + 1, 2), st.n_(P, 30, seed + 2, 3)
        C = st.shade(st.base(self.t, col or self.pal["velcro"]), 1 + 0.13 * f + 0.06 * g + 0.05 * big)
        return C, 0.00034 * f + 0.00012 * g, np.full(len(P), 0.97, np.float32)

    def polymer(self, col=None, seed=431, rough=0.52):
        """Moulded plastic: fine grain, a few rubbed patches."""
        P = self.t.P
        f, mid, big = st.n_(P, 900, seed, 2), st.n_(P, 120, seed + 1, 3), st.n_(P, 18, seed + 2, 3)
        C = st.shade(st.base(self.t, col or self.pal["dark"]), 1 + 0.04 * f + 0.02 * mid + 0.03 * big)
        C = st.mix(C, "#8c8a86", 0.03 * step(0.5, 1.5, mid + 0.6 * big))
        return C, 0.00004 * f, np.clip(rough + 0.03 * mid + 0.04 * big, 0.25, 0.9).astype(np.float32)

    def coat(self, col=None, seed=441):
        """Painted hard shell: matt, sanded, chipped at the edges."""
        C, h, r = self.polymer(col or self.pal["hard"], seed, 0.68)
        return C, h * 1.6, r

    def twill(self, col=None, seed=601):
        """Tough cotton and nylon cloth, a little faded along its folds."""
        t, P = self.t, self.t.Q
        slub, mid, big = st.n_(P, 800, seed, 2), st.n_(P, 60, seed + 1, 3), st.n_(P, 9, seed + 2, 3)
        C = st.shade(st.base(t, col or self.pal["cloth"]), 1 + 0.025 * slub + 0.03 * mid + 0.05 * big)
        if "ridge" in t.piece.hi:
            r = t.get("ridge")
            q = self.pal.get("folds", 1.0)  # how much paler the ridges and darker the hollows have become
            C = st.mix(C, np.clip(C * 1.35 + 0.03, 0, 0.9), np.clip(0.03 + r * 70 * q, 0, 0.20 * q))
            C = st.mix(C, C * 0.68, np.clip(-r * 80 * q, 0, 0.26 * q))
        return C, 0.00006 * slub, np.full(len(P), 0.90, np.float32)

    def jersey(self, col=None, seed=611):
        """Thin stretch cloth: smooth, a fine rib."""
        t, P = self.t, self.t.Q
        f, big = st.n_(P, 900, seed, 2), st.n_(P, 10, seed + 1, 3)
        C = st.shade(st.base(t, col or self.pal["jersey"]), 1 + 0.02 * f + 0.035 * big)
        if "ridge" in t.piece.hi:
            r = t.get("ridge")
            C = st.mix(C, C * 0.74, np.clip(-r * 70, 0, 0.25))
        return C, 0.00003 * f, np.full(len(P), 0.82, np.float32)

    def netting(self, col=None, u=None, v=None):
        """A knitted mesh with small holes, for air."""
        t = self.t
        u, v = (t.P[:, 0] + t.P[:, 1], t.P[:, 2]) if u is None else (u, v)
        g = 0.0042
        row = np.floor(v / (g * 0.87))
        x, y = np.mod(u / g + 0.5 * np.mod(row, 2), 1) - 0.5, np.mod(v / (g * 0.87), 1) - 0.5
        hole = step(0.34, 0.20, np.hypot(x, y))
        C = st.shade(st.base(t, col or self.pal["mesh"]), (1 + 0.07 * st.n_(t.P, 600, 621, 2)) * (1 - 0.48 * hole))
        return C, -0.0005 * hole, np.full(len(u), 0.90, np.float32)

    def suede(self, col=None, seed=631):
        """The rough side of leather: short fur, darker where it was brushed the other way."""
        P = self.t.P
        f, mid, big = st.n_(P, 700, seed, 3, 0.7), st.n_(P, 85, seed + 1, 3), st.n_(P, 20, seed + 2, 3)
        C = st.shade(st.base(self.t, col or self.pal["suede"]), 1 + 0.075 * f + 0.035 * mid + 0.05 * big)
        return C, 0.00014 * f, np.full(len(P), 0.96, np.float32)

    def sailcloth(self, col=None, seed=641):
        """Coarse woven cloth on the shaft of a boot."""
        P = self.t.P
        C = st.shade(st.base(self.t, col or self.pal["suede"]), 1 + 0.03 * st.n_(P, 500, seed, 2) + 0.05 * st.n_(P, 24, seed + 1, 3))
        return C, np.zeros(len(P), np.float32), np.full(len(P), 0.92, np.float32)

    def gum(self, col=None, seed=651):
        """Soft rubber of a sole."""
        C, h, r = st.rubber(self.t, col or self.pal["gum"], "#d8c49a", seed, 0.66)
        return C, h, r

    def hide(self, col=None, worn=None, seed=661, wear=0.15):
        C, h, r = st.leather(self.t, col or self.pal["glove"], worn or self.pal["pale"], wear, 0.8, 0.62, seed)
        return C, h, r

    # -------- what is done to it

    def weave(self, kind, k):
        """Which fabric shows its threads where k is 1. `pal["woven"]` gives a soldier's own names."""
        self.cloth.append(({**WOVEN, **self.pal.get("woven", {})}.get(kind), k))
        return self

    def over(self, k, kind, col=None, **how):
        """Another material where k is 1."""
        C, h, r = getattr(self, kind)(col, **how)
        k = np.clip(k, 0, 1).astype(np.float32)
        self.weave(kind, k)
        self.C, self.h, self.r = self.C + (C - self.C) * k[:, None], self.h + (h - self.h * 0.5) * k, self.r + (r - self.r) * k
        return self

    def tint(self, col, k):
        self.C = st.mix(self.C, col, k)
        return self

    def dim(self, k):
        self.C = st.shade(self.C, 1 - np.clip(k, 0, 1).astype(np.float32))
        return self

    def up(self, k):
        self.h = self.h + k
        return self

    def cut(self, d, w=0.0012, deep=0.0006, much=0.45):
        """A groove or a seam where d is 0."""
        k = step(w, w * 0.25, np.abs(d))
        return self.dim(much * k).up(-deep * k)

    def sew(self, d, along, at=0.0030, gap=0.0040, w=0.0009, much=0.65):
        """A row of stitches at the distance `at` from a line."""
        k, g = st.stitch(d, along, at, gap, w)
        self.dim(0.20 * g).up(-0.0002 * g + 0.0002 * k)
        return self.tint(self.pal["thread"], much * k)

    def seam(self, d, along, rows=(0.0030, 0.0070), deep=0.0009, roll=0.0006, pucker=0.00032, much=0.45, gap=0.0040):
        """Two pieces of cloth sewn together, as on real trousers: the one where d is above 0 lies on top with a folded edge,
        two rows of thread hold it down, and the thread draws the cloth into small waves that run away from the seam."""
        on = (d > -0.030) & (d < 0.030)
        d = np.where(on, d, 9)
        self.cut(d, 0.0013, deep, much)
        up = np.where(d > -0.0002, d, 9)
        fold = np.exp(-((up - 0.0017) / 0.0012) ** 2)
        wave = np.sin(along * 2 * np.pi / 0.0088 + 2.4 * st.n_(self.t.P, 60, 491, 2)) * np.exp(-((np.abs(d) - 0.0042) / 0.0062) ** 2) * (0.65 + 0.5 * st.n_(self.t.P, 30, 492, 2))
        self.up(roll * fold + pucker * wave).tint(self.C * 1.28 + 0.02, 0.34 * fold).dim(0.10 * np.clip(-wave, 0, 1))
        for q in rows:
            self.sew(up, along, q, gap)
        return self

    def tack(self, u, v, at, long=0.013, turn=0.0, wide=0.0026):
        """A bar tack: a short, dense bar of zigzag thread where a pocket or a loop pulls hardest. u, v, at = in metres, turn = degrees."""
        d = slab(u, v, long, wide, 0.0008, at, turn)
        q = np.radians(turn)
        x = (u - at[0]) * np.cos(q) + (v - at[1]) * np.sin(q)
        k = step(0.0003, -0.0004, d)
        self.dim(0.30 * step(0.0020, 0.0, np.where(d > 0, d, 9))).weave(None, k)
        return self.up((0.00042 + 0.00016 * np.sin(x * 2 * np.pi / 0.0021)) * k).tint(self.pal["thread"], (0.78 + 0.12 * np.sin(x * 2 * np.pi / 0.0021)) * k)

    def creased(self, much=1.0, on=1.0, seed=771):
        """Cloth that has been worn for weeks: short slanting pulls that start and run out, over soft swells. A little dark in their depth and pale beside it."""
        P = self.t.Q
        side, z = P[:, 0] + 0.8 * P[:, 1], P[:, 2]
        lo, pale = np.zeros(len(P), np.float32), np.zeros(len(P), np.float32)
        for i, (slant, wave) in enumerate(((0.75, 0.052), (-0.60, 0.047), (0.15, 0.036))):
            q = (z + slant * side) / wave + 0.55 * st.n_(P, 8, seed + i, 2)
            d = np.abs(np.mod(q, 1) - 0.5) * 2  # 0 on a pull
            run = np.clip(1.25 * st.n_(P * np.float32([0.55, 0.55, 1.0]), 15, seed + 5 + i, 2) - 0.25, 0, 1)  # where it shows, and how deep
            lo = np.maximum(lo, np.exp(-(d / 0.30) ** 2) * run)
            pale = np.maximum(pale, np.exp(-((d - 0.55) / 0.22) ** 2) * run)
        k = much * on
        self.up((-0.0024 * lo + 0.0009 * pale + 0.0014 * st.n_(P, 10, seed + 9, 2)) * k)
        return self.dim(0.15 * lo * k).tint(np.clip(self.C * 1.30 + 0.02, 0, 0.9), 0.14 * pale * k)

    def button(self, u, v, at, r=0.0056, col="#8c7a62", turn=0.4):
        """A sewn-on button: a dished disc with a rim, four holes and a cross of thread."""
        x, y = u - at[0], v - at[1]
        q = np.hypot(x, y)
        x, y = x * np.cos(turn) + y * np.sin(turn), -x * np.sin(turn) + y * np.cos(turn)
        k = step(r, r - 0.0006, q)
        self.dim(0.5 * step(r + 0.0016, r, q) * (1 - k)).tint(col, 0.96 * k).weave(None, k)
        self.r = (self.r * (1 - k) + 0.42 * k).astype(np.float32)
        self.up(0.0015 * k - 0.0006 * step(r * 0.70, r * 0.60, q)).dim(0.22 * step(0.0005, 0.0, np.abs(q - r * 0.66)))
        holes = np.hypot(np.abs(x) - r * 0.21, np.abs(y) - r * 0.21)
        self.dim(0.7 * step(0.0008, 0.0004, holes))
        return self.tint(self.pal["thread"], 0.85 * step(0.0005, 0.0002, np.abs(np.abs(x) - r * 0.21)) * (np.abs(y) < r * 0.24)).up(0.0004 * (holes < 0.0005))

    def patch(self, d, high=0.0012, kind=None, col=None, sewn=0.0032, along=None, soft=0.0012, **how):
        """Something sewn on top: inside where d is below 0."""
        k = step(soft * 0.3, -soft, d)
        if kind:
            self.over(step(0.0003, -0.0003, d), kind, col, **how)
        self.dim(0.38 * step(0.0022, 0.0002, np.where(d > 0, d, 9)) + 0.0)
        self.up(high * k)
        self.tint(self.pal["pale"], 0.16 * step(0.0016, 0.0, np.abs(d + 0.0008)))
        if sewn:
            self.sew(-d, st.run(self.t.P) if along is None else along, sewn)
        return self

    def rows(self, u, v, at, lo, hi, high=0.0250, pitch=0.0381, off=0.0, lift=0.0016, col=None):
        """Rows of webbing, sewn down every 38 mm, for hanging pouches on: PALS. at = the heights of their middles."""
        d = np.min([np.abs(v - q) for q in at], 0) - high / 2
        on = (u > lo) & (u < hi)
        d = np.where(on, d, 9)
        near = np.abs(np.mod((u - off) / pitch + 0.5, 1) - 0.5) * pitch
        self.over(step(0.0003, -0.0003, d), "web", col, across=u)
        bow = np.sqrt(np.clip(np.sin(np.clip(near / pitch * 2, 0, 0.5) * np.pi), 0, 1))  # it stands off between the stitches
        self.up(lift * step(0.0003, -0.0010, d) * (0.45 + 0.55 * bow))
        self.dim(0.45 * step(0.0026, 0.0002, np.where(d > 0, d, 9)))
        k = step(0.0013, 0.0007, near) * step(-0.0012, -0.0020, d)
        self.tint(self.pal["thread"], 0.62 * k * (0.75 + 0.25 * np.sin(v * 2 * np.pi / 0.0022))).up(0.0005 * k)
        self.dim(0.30 * step(0.0030, 0.0012, near) * (1 - k) * (d < 0))
        return self.tint(self.pal["pale"], 0.20 * step(0.0014, 0.0, np.abs(d + 0.0007)))

    def zip(self, d, along, cloth=0.0085, col=None, pitch=0.0030, half=0.0027, teeth=None):
        """A zip: two rows of coiled teeth that grip each other on a woven tape, between two folded edges of cloth.
        d = distance to its line, below 0 on one side, along = metres along it, pitch = from tooth to tooth, half = half the width of both rows."""
        s, d = np.where(d < 0, 0.5, 0.0), np.abs(d)
        tape = step(cloth, cloth - 0.0008, d)
        tape_col = col or self.pal.get("zip", self.pal["dark"])
        self.over(tape, "web", tape_col, across=along)
        self.up(-0.0014 * tape).dim(0.42 * tape * step(cloth - 0.0026, cloth, d))
        on = step(half + 0.0003, half - 0.0003, d)
        q = np.abs(np.mod(along / pitch + s + 0.30 * d / half, 1) - 0.5) * 2  # 0 in the middle of a tooth
        tooth = np.sqrt(np.clip(1 - (q / 0.78) ** 2, 0, 1)) * np.clip(1.15 - 0.45 * np.abs(d / half - 0.55), 0, 1)
        self.tint(teeth or self.pal.get("teeth", "#4a4a48"), 0.9 * on).dim(on * 0.72 * (1 - tooth)).up(0.0012 * on * tooth)
        self.weave(None, on)
        self.tint("#a5a29a", 0.20 * on * np.clip(tooth - 0.7, 0, 1) * 3)
        self.r = (self.r * (1 - on) + on * (0.36 + 0.3 * (1 - tooth))).astype(np.float32)
        lip = np.exp(-((d - cloth - 0.0014) / 0.0011) ** 2)  # the cloth folded back beside it
        self.up(0.0007 * lip).tint(self.C * 1.25 + 0.02, 0.35 * lip)
        return self.sew(np.where(d > cloth, d - cloth, 9), along, 0.0042, 0.0036)

    def hole(self, d, deep=0.0016, much=0.80):
        k = step(0.0006, -0.0006, d)
        return self.dim(much * k).up(-deep * k).tint(self.pal["pale"], 0.20 * step(0.0011, 0.0002, np.abs(d - 0.0006)))

    def screw(self, u, v, at, r=0.0035, col="#5d5b57"):
        """A flat round screw head with a hexagonal socket."""
        x, y = u - at[0], v - at[1]
        q = np.hypot(x, y)
        k = step(r, r - 0.0005, q)
        a_ = np.arctan2(y, x)
        hexa = q * np.cos(np.mod(a_, np.pi / 3) - np.pi / 6)
        self.tint(col, 0.85 * k).dim(0.45 * step(r + 0.0011, r, q) * (1 - k) + 0.7 * step(r * 0.50, r * 0.42, hexa))
        self.m = np.maximum(self.m, 0.8 * k).astype(np.float32)
        self.r = (self.r * (1 - k) + 0.42 * k).astype(np.float32)
        return self.up(0.0007 * k - 0.0011 * step(r * 0.50, r * 0.42, hexa))

    def worn(self, d, k=0.35, w=0.0030):
        """Rubbed pale along an edge."""
        return self.tint(self.pal["pale"], k * step(w, 0.0, d) * (0.55 + 0.45 * st.n_(self.t.P, 90, 461, 2)))

    def dust(self, k, seed=471):
        return self.tint(self.pal["dirt"], np.clip(k * (0.6 + 0.6 * st.n_(self.t.P, 26, seed, 3)), 0, 0.6))

    def done(self):
        return dict(color=self.C.astype(np.float32), rough=np.asarray(self.r, np.float32), metal=np.asarray(self.m, np.float32), height=np.asarray(self.h, np.float32), cloth=self.cloth)
