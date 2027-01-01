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


class Ink:
    """`pal` = the colours of one soldier's gear: nylon, web, velcro, thread, hard, dark, pale, dirt."""

    def __init__(self, t, pal, kind="nylon", col=None, **how):
        self.t, self.pal, n = t, pal, len(t.P)
        self.C, self.h, self.r = getattr(self, kind)(col, **how)
        self.m = np.zeros(n, np.float32)

    # -------- what things are made of: colour, height and roughness

    def nylon(self, col=None, seed=401):
        """Cordura: coarse, a little furry, rubbed pale where it bends."""
        P = self.t.P
        slub, mid, big = st.n_(P, 820, seed, 2), st.n_(P, 70, seed + 1, 3), st.n_(P, 13, seed + 2, 3)
        C = st.shade(st.base(self.t, col or self.pal["nylon"]), 1 + 0.11 * slub + 0.05 * mid + 0.07 * big)
        C = st.mix(C, self.pal["dirt"], np.clip(0.06 + 0.10 * big + 0.05 * mid, 0, 0.3))
        return C, 0.00012 * slub, np.clip(0.84 + 0.05 * mid, 0.6, 0.95).astype(np.float32)

    def web(self, col=None, across=None, seed=411):
        """Woven webbing: fine ribs across it."""
        P = self.t.P
        q = across if across is not None else P[:, 2]
        rib = np.sin(q * 2 * np.pi / 0.0026)
        slub, big = st.n_(P, 700, seed, 2), st.n_(P, 24, seed + 1, 3)
        C = st.shade(st.base(self.t, col or self.pal["web"]), 1 + 0.07 * rib + 0.07 * slub + 0.06 * big)
        return C, 0.00013 * rib + 0.00006 * slub, np.clip(0.76 + 0.05 * big, 0.5, 0.95).astype(np.float32)

    def velcro(self, col=None, seed=421):
        P = self.t.P
        f, g, big = st.n_(P, 620, seed, 2), st.n_(P, 300, seed + 1, 2), st.n_(P, 30, seed + 2, 3)
        C = st.shade(st.base(self.t, col or self.pal["velcro"]), 1 + 0.20 * f + 0.14 * g + 0.06 * big)
        return C, 0.00030 * f + 0.00022 * g, np.full(len(P), 0.97, np.float32)

    def polymer(self, col=None, seed=431, rough=0.52):
        """Moulded plastic: fine grain, a few rubbed patches."""
        P = self.t.P
        f, mid, big = st.n_(P, 900, seed, 2), st.n_(P, 120, seed + 1, 3), st.n_(P, 18, seed + 2, 3)
        C = st.shade(st.base(self.t, col or self.pal["dark"]), 1 + 0.04 * f + 0.05 * mid + 0.05 * big)
        C = st.mix(C, "#8c8a86", 0.10 * step(0.5, 1.5, mid + 0.6 * big))
        return C, 0.00004 * f, np.clip(rough + 0.07 * mid + 0.06 * big, 0.25, 0.9).astype(np.float32)

    def coat(self, col=None, seed=441):
        """Painted hard shell: matt, sanded, chipped at the edges."""
        C, h, r = self.polymer(col or self.pal["hard"], seed, 0.68)
        return C, h * 1.6, r

    def twill(self, col=None, seed=601):
        """Tough cotton and nylon cloth, a little faded along its folds."""
        t, P = self.t, self.t.Q
        slub, mid, big = st.n_(P * np.float32([1, 1, 0.10]), 800, seed, 2), st.n_(P, 60, seed + 1, 3), st.n_(P, 9, seed + 2, 3)
        C = st.shade(st.base(t, col or self.pal["cloth"]), 1 + 0.065 * slub + 0.04 * mid + 0.055 * big)
        if "ridge" in t.piece.hi:
            r = t.get("ridge")
            C = st.mix(C, np.clip(C * 1.35 + 0.03, 0, 0.9), np.clip(0.03 + r * 70, 0, 0.20))
            C = st.mix(C, C * 0.68, np.clip(-r * 80, 0, 0.26))
        return C, 0.00006 * slub, np.full(len(P), 0.90, np.float32)

    def jersey(self, col=None, seed=611):
        """Thin stretch cloth: smooth, a fine rib."""
        t, P = self.t, self.t.Q
        f, big = st.n_(P, 900, seed, 2), st.n_(P, 10, seed + 1, 3)
        rib = np.sin(P[:, 0] * 2 * np.pi / 0.0024)
        C = st.shade(st.base(t, col or self.pal["jersey"]), 1 + 0.035 * f + 0.02 * rib + 0.035 * big)
        if "ridge" in t.piece.hi:
            r = t.get("ridge")
            C = st.mix(C, C * 0.74, np.clip(-r * 70, 0, 0.25))
        return C, 0.00003 * f + 0.00003 * rib, np.full(len(P), 0.82, np.float32)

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
        C = st.shade(st.base(self.t, col or self.pal["suede"]), 1 + 0.10 * f + 0.07 * mid + 0.07 * big)
        return C, 0.00016 * f, np.full(len(P), 0.96, np.float32)

    def sailcloth(self, col=None, seed=641):
        """Coarse woven cloth on the shaft of a boot."""
        P = self.t.P
        u, v = (P[:, 0] + P[:, 1]) * 2 * np.pi / 0.0030, P[:, 2] * 2 * np.pi / 0.0026
        w = np.sin(u) * np.sin(v)
        C = st.shade(st.base(self.t, col or self.pal["suede"]), 1 + 0.10 * w + 0.07 * st.n_(P, 500, seed, 2) + 0.05 * st.n_(P, 24, seed + 1, 3))
        return C, 0.00020 * w, np.full(len(P), 0.92, np.float32)

    def gum(self, col=None, seed=651):
        """Soft rubber of a sole."""
        C, h, r = st.rubber(self.t, col or self.pal["gum"], "#d8c49a", seed, 0.66)
        return C, h, r

    def hide(self, col=None, worn=None, seed=661, wear=0.15):
        C, h, r = st.leather(self.t, col or self.pal["glove"], worn or self.pal["pale"], wear, 0.8, 0.62, seed)
        return C, h, r

    # -------- what is done to it

    def over(self, k, kind, col=None, **how):
        """Another material where k is 1."""
        C, h, r = getattr(self, kind)(col, **how)
        k = np.clip(k, 0, 1).astype(np.float32)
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
        self.tint(self.pal["thread"], 0.40 * k * (0.6 + 0.4 * np.sin(v * 2 * np.pi / 0.0016)))
        self.dim(0.30 * step(0.0030, 0.0012, near) * (1 - k) * (d < 0))
        return self.tint(self.pal["pale"], 0.20 * step(0.0014, 0.0, np.abs(d + 0.0007)))

    def zip(self, d, along, cloth=0.0085, col=None):
        """A zip: two rows of teeth on a dark tape between two welts. d = distance to its line, along = metres along it."""
        d = np.abs(d)
        tape = step(cloth, cloth - 0.0008, d)
        self.over(tape, "web", col or self.pal["dark"])
        self.up(-0.0012 * tape)
        teeth = step(0.0026, 0.0022, d)
        k = 0.5 + 0.5 * np.sin(along * 2 * np.pi / 0.0026)
        self.up(0.0012 * teeth * (0.4 + 0.6 * k)).dim(0.5 * teeth * (1 - k))
        self.r = np.where(teeth > 0.5, 0.45, self.r).astype(np.float32)
        return self.tint(self.pal["pale"], 0.25 * step(0.0014, 0.0, np.abs(d - cloth - 0.0008)))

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
        return dict(color=self.C.astype(np.float32), rough=np.asarray(self.r, np.float32), metal=np.asarray(self.m, np.float32), height=np.asarray(self.h, np.float32))
