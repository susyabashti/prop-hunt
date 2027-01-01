"""What the American Sniper's clothes and gear show from a hand's breadth away: seams, hems, bar tacks, buttons and zips.

Studied on close-up photos of a real desert uniform and real combat trousers:
  - a seam is no dark line. One cloth lies on the other, 1 mm higher, with a thin shadow under its edge and two rows of pale thread beside it;
  - edges and seams rub pale first, and the cloth beside a row of stitches is drawn together in small waves;
  - every end that is pulled at has a bar tack: a pale bar of dense thread, about 9 mm long;
  - buttons are dull sand-coloured plastic, 15 mm wide, with four holes and a raised rim;
  - zips have tape of the colour of the gear, teeth every 2.5 mm and a slider with a long puller.

The weave itself is not painted here. Each material says which cloth it is, and the close-up of that cloth is laid over it."""
import numpy as np

import assemble as a
import mounts as mt
import sew
import stuff as st
from ink import Ink as Plain
from skinpaint import step

CLOTH = dict(nylon="cordura", web="webbing", velcro="felt", twill="cotton twill", jersey="jersey", suede="suede", sailcloth="cordura", hide="leather", netting="rib knit")


def broad(t, seed, f=60, g=9):
    """Uneven fading, from a thumb's to a hand's breadth."""
    P = t.Q if hasattr(t, "Q") else t.P
    return st.n_(P, f, seed, 3), st.n_(P, g, seed + 1, 3)


class Ink(Plain):
    """Ink without drawn threads, and with finer sewing."""

    def __init__(self, t, pal, kind="nylon", col=None, **how):
        self.names = []
        super().__init__(t, pal, kind, col, **how)
        if kind in CLOTH:
            self.names.append((CLOTH[kind], np.ones(len(t.P), np.float32)))

    # -------- materials without their threads

    def calm(self, col, seed, rough, much=(0.025, 0.04), dirt=0.0):
        mid, big = broad(self.t, seed)
        C = st.shade(st.base(self.t, col), 1 + much[0] * mid + much[1] * big)
        if dirt:
            C = st.mix(C, self.pal["dirt"], np.clip(dirt * (0.5 + big), 0, 0.25))
        return C, np.zeros(len(mid), np.float32), np.clip(rough + 0.03 * mid, 0.3, 0.97).astype(np.float32)

    def nylon(self, col=None, seed=401):
        return self.calm(col or self.pal["nylon"], seed, 0.80, dirt=0.10)

    def web(self, col=None, across=None, seed=411):
        return self.calm(col or self.pal["web"], seed, 0.74)

    def velcro(self, col=None, seed=421):
        """Loops: a soft pile that lies every way, pressed flat in places."""
        C, h, r = self.calm(col or self.pal["velcro"], seed, 0.95)
        f = st.n_(self.t.P, 420, seed + 5, 2)
        return st.shade(C, 1 + 0.07 * f), h + 0.00016 * f, r

    def twill(self, col=None, seed=601):
        C, h, r = self.calm(col or self.pal["cloth"], seed, 0.88)
        return self.folds(C, 70, 0.20, 80, 0.20), h, r

    def jersey(self, col=None, seed=611):
        C, h, r = self.calm(col or self.pal["jersey"], seed, 0.82, (0.015, 0.03))
        return self.folds(C, 30, 0.08, 70, 0.20), h, r

    def suede(self, col=None, seed=631):
        """The rough side of leather: patches where the fur was brushed the other way, and scuffs."""
        C, h, r = self.calm(col or self.pal["suede"], seed, 0.95, (0.05, 0.05))
        sc = step(0.5, 1.4, st.n_(self.t.P, 75, seed + 7, 4, 0.6))
        return st.mix(C, self.pal["pale"], 0.20 * sc), h, r

    def sailcloth(self, col=None, seed=641):
        return self.calm(col or self.pal["suede"], seed, 0.86)

    def hide(self, col=None, worn=None, seed=661, wear=0.15):
        """Thin leather: rubbed patches, and creases where it bends. Its grain comes from the close-up."""
        C, h, r = self.calm(col or self.pal["glove"], seed, 0.60, (0.05, 0.06))
        mid, big = broad(self.t, seed + 3, 90, 24)
        sc = step(0.3, 1.5, st.n_(self.t.P, 130, seed + 7, 4, 0.65)) * step(-0.2, 0.9, big)
        C = st.mix(C, worn or self.pal["pale"], np.clip(wear * (0.5 + 0.5 * big) + 0.28 * sc, 0, 0.6))
        return C, h + 0.00005 * mid, np.clip(r + 0.10 * sc, 0.3, 0.95).astype(np.float32)

    def folds(self, C, pale, most, dark, least):
        """Ridges of the folds fade, the valleys keep their colour."""
        if "ridge" in self.t.piece.hi:
            r = self.t.get("ridge")
            C = st.mix(C, np.clip(C * 1.28 + 0.02, 0, 0.9), np.clip(0.02 + r * pale, 0, most))
            C = st.mix(C, C * 0.72, np.clip(-r * dark, 0, least))
        return C

    def over(self, k, kind, col=None, **how):
        k = np.clip(np.asarray(k, np.float32), 0, 1)
        self.names.append((CLOTH.get(kind), k))
        return super().over(k, kind, col, **how)

    # -------- sewing

    def fade(self, d, much=0.20, w=0.0030):
        """Cloth rubbed pale along an edge: the print goes, the weave stays."""
        k = much * step(w, 0.0, np.abs(d)) * (0.65 + 0.35 * st.n_(self.t.P, 110, 463, 2))
        self.C = st.mix(self.C, np.clip(self.C * 1.22 + 0.05, 0, 0.9), k)
        return self

    def cut(self, d, w=0.0012, deep=0.0006, much=0.45):
        """A crease or the shadow under an edge: narrow, and no darker than in life."""
        k = np.exp(-(d / max(w * 0.55, 0.00055)) ** 2)
        return self.dim(0.62 * much * k).up(-0.8 * deep * k)

    def sew(self, d, along, at=0.0030, gap=0.0034, w=0.0008, much=0.65):
        """A row of stitches. The thread lies in a shallow furrow and draws the cloth together in small waves."""
        e = d - at
        k = np.exp(-(e / (w * 0.62)) ** 2) * step(0.40, 0.30, np.abs(np.mod(along / gap, 1) - 0.5))
        g = np.exp(-(e / (w * 1.7)) ** 2)
        pull = np.exp(-(e / 0.0042) ** 2) * st.n_(np.stack([along * 1.0, 0 * along, 0 * along + at], 1), 150, 467, 1)
        self.dim(0.07 * g * (1 - k)).up(-0.00022 * g + 0.00030 * k + 0.00022 * pull)
        return self.tint(self.pal["thread"], much * k)

    def lap(self, d, along, high=0.0009, rows=(0.0024, 0.0078), much=0.60, shadow=0.26):
        """One cloth sewn on another: it lies where d is below 0. A soft step, a thin shadow beside it, a pale edge, and rows of stitches."""
        self.up(high * step(0.0007, -0.0009, d))
        self.dim(shadow * np.exp(-((d - 0.0006) / 0.0008) ** 2) + 0.10 * np.where(d > 0, np.exp(-(d / 0.0035) ** 2), 0))
        self.fade(np.where(d < 0.0003, d + 0.0008, 9), 0.34, 0.0022)
        for q in rows:
            self.sew(-d, along, q, much=much)
        return self

    def crumple(self, much=1.0, seed=481):
        """Worn cloth is never flat: shallow dents and soft creases stay in it after it was folded, sat on and washed."""
        P = self.t.Q if hasattr(self.t, "Q") else self.t.P
        where = np.clip(0.6 + 0.6 * st.n_(P, 7, seed, 2), 0.15, 1.3)
        q = P @ np.float32([[0.9, 0.3, 0.2], [-0.35, 0.9, 0.1], [-0.15, -0.2, 0.55]])  # longer than wide
        a_, b_ = st.n_(q, 26, seed + 1, 2), st.n_(q, 70, seed + 2, 2)
        top = np.clip(a_, 0, 2) ** 1.5
        self.C = st.mix(self.C, np.clip(self.C * 1.16 + 0.03, 0, 0.9), 0.14 * np.clip(top - 0.3, 0, 1) * where)
        return self.up(much * where * (0.0015 * top + 0.0005 * a_ + 0.00022 * b_))

    def tack(self, u, v, at, long=0.0090, turn=0.0):
        """A bar tack: zigzag thread over a bar of thread. u, v = where each spot lies."""
        q = np.radians(turn)
        x, y = (u - at[0]) * np.cos(q) + (v - at[1]) * np.sin(q), -(u - at[0]) * np.sin(q) + (v - at[1]) * np.cos(q)
        k = step(long / 2 + 0.0003, long / 2 - 0.0005, np.abs(x)) * step(0.0015, 0.0008, np.abs(y))
        self.dim(0.16 * step(0.0026, 0.0012, np.abs(y)) * (np.abs(x) < long / 2 + 0.001) * (1 - k))
        self.tint(self.pal["thread"], 0.80 * k * (0.8 + 0.2 * np.sin(x * 2 * np.pi / 0.0016)))
        return self.up(0.0006 * k)

    def slit(self, u, v, at, long=0.0200, turn=0.0):
        """A buttonhole: two bars of dense thread and the slit between them."""
        q = np.radians(turn)
        x, y = (u - at[0]) * np.cos(q) + (v - at[1]) * np.sin(q), -(u - at[0]) * np.sin(q) + (v - at[1]) * np.cos(q)
        d = np.hypot(np.maximum(np.abs(x) - long / 2, 0), y)
        k = step(0.0030, 0.0022, d)
        self.tint(self.pal["thread"], 0.70 * k).up(0.0005 * k)
        return self.dim(0.70 * step(0.0010, 0.0004, d)).up(-0.0012 * step(0.0011, 0.0003, d))

    def patch(self, d, high=0.0012, kind=None, col=None, sewn=0.0026, along=None, soft=0.0012, **how):
        if kind:
            self.over(step(0.0003, -0.0003, d), kind, col, **how)
        return self.lap(d, st.run(self.t.P) if along is None else along, high, (sewn,) if sewn else ())

    def rows(self, u, v, at, lo, hi, high=0.0250, pitch=0.0381, off=0.0, lift=0.0016, col=None):
        """Webbing for hanging pouches on. It bows between the bar tacks that hold it every 38 mm."""
        y = np.min([np.abs(v - q) for q in at], 0)
        d = np.where((u > lo) & (u < hi), y - high / 2, 9)
        near = np.abs(np.mod((u - off) / pitch + 0.5, 1) - 0.5) * pitch
        on = step(0.0003, -0.0003, d)
        self.over(on, "web", col, across=u)
        bow = np.sin(np.clip(near / pitch * 2, 0, 1) * np.pi / 2) ** 0.7
        self.up(lift * step(0.0004, -0.0010, d) * (0.35 + 0.65 * bow))
        self.dim(0.34 * np.where(d > 0, np.exp(-(d / 0.0016) ** 2), 0) + 0.22 * np.exp(-(near / 0.0045) ** 2) * on)
        k = step(0.0016, 0.0009, near) * step(-0.0006, -0.0018, d)
        self.tint(self.pal["thread"], 0.62 * k * (0.75 + 0.25 * np.sin(v * 2 * np.pi / 0.0016))).up(0.0004 * k)
        return self.tint(self.pal["pale"], 0.30 * step(0.0014, 0.0, np.abs(d + 0.0007)))

    def zip(self, d, along, cloth=0.0085, col=None, teeth="#8b7c5e", wide=0.0027, pitch=0.0025, shine=0.0):
        """A closed zip: tape between two welts and, in the middle, teeth that reach into each other from both sides. d = signed distance to its line."""
        e = np.abs(d)
        tape = step(cloth, cloth - 0.0006, e)
        self.over(tape, "web", col or self.pal["nylon"]).up(-0.0014 * tape)
        self.dim(0.46 * tape * step(cloth - 0.0022, cloth, e))  # in the shadow of the welts
        row = step(wide + 0.0003, wide - 0.0003, e)
        left = np.where(d > 0, 0.0, 0.5)
        w = np.abs(np.mod(along / pitch + left, 1) - 0.5) * 2  # 0 in the middle of a tooth
        tooth = row * step(0.72, 0.50, w)
        gap = row * (1 - step(0.72, 0.50, w))
        self.tint(teeth, 0.95 * row).dim(0.62 * gap).up(0.0013 * tooth * (1 - 0.35 * (e / wide) ** 2).clip(0, 1))
        self.dim(0.45 * row * np.exp(-(e / 0.00035) ** 2))
        self.r = (self.r * (1 - row) + 0.38 * row).astype(np.float32)
        self.m = np.maximum(self.m, shine * tooth).astype(np.float32)
        self.names.append((None, row))
        return self.fade(np.where(e > cloth, e - cloth - 0.0008, 9), 0.35, 0.0020).sew(np.where(e > cloth, e - cloth, 9), along, 0.0022)

    def done(self):
        return {**super().done(), "cloth": self.names}


# ---------------------------------------------------------------- small things with a shape of their own

def steel(pal, col="#7f7256", rough=0.38, metal=0.0):
    def paint(t):
        k = Ink(t, pal, "polymer", col, rough=rough).worn(t.e, 0.40, 0.0010)
        k.m = np.full(len(t.P), metal, np.float32)
        return k.done()
    return paint


def slider(name, m, W, pal, size=1.0, long=0.0230, col="#7f7256", metal=0.0, cord=None):
    """The slider of a zip, its bridge, and the puller that hangs from it along -v of the mount."""
    s, p = size, steel(pal, col, metal=metal)

    def pull(t):
        k = Ink(t, pal, "polymer", cord or col, rough=0.5 if cord else 0.36).worn(t.e, 0.40, 0.0010)
        k.hole(np.hypot(t.u, t.v + long * s * 0.84) - 0.0016 * s, 0.0012, 0.6)
        k.m = np.full(len(t.P), 0.0 if cord else metal, np.float32)
        return k.done()
    return [mt.pad(name + " slider", m, np.array([(-0.0036, -0.0052), (0.0036, -0.0052), (0.0052, 0.0052), (-0.0052, 0.0052)]) * s, [(0, -0.0020), (0, 0.0016 * s), (0.0010 * s, 0.0026 * s)], p, W=W, scale=1.6),
            mt.pad(name + " puller", m, mt.box(0.0054 * s, long * s, 0.0018 * s, 1, (0.0006, -long * s * 0.44)), [(0, 0.0010 * s), (0, 0.0034 * s), (0.0008 * s, 0.0042 * s)], pull, W=W, scale=1.6)]


def button(name, m, W, pal, r=0.0075, at=(0.0, 0.0), lift=0.0):
    """A dull plastic button with a raised rim and four holes, sewn on with pale thread."""
    v, f = sew.lathe([(r * 0.90, -0.0030), (r, 0.0024), (r * 0.66, 0.0024), (0.0003, 0.0020)], 9)
    x = m(v[:, 0] + at[0], v[:, 1] + at[1], v[:, 2] + lift)
    mid = m(np.array(at[0]), np.array(at[1]), np.array(lift))
    e1 = m(np.array(at[0] + 0.001), np.array(at[1]), np.array(lift)) - mid
    e2 = m(np.array(at[0]), np.array(at[1] + 0.001), np.array(lift)) - mid
    e1, e2 = e1 / np.linalg.norm(e1), e2 / np.linalg.norm(e2)

    def paint(t):
        k = Ink(t, pal, "polymer", "#a8977a", rough=0.44)
        u, w = (t.P - mid) @ e1, (t.P - mid) @ e2
        q = np.hypot(np.abs(u) - 0.0014, np.abs(w) - 0.0014)
        k.dim(0.65 * step(0.0010, 0.0006, q)).tint(pal["thread"], 0.8 * step(0.0006, 0.0003, np.abs(np.abs(u) - 0.0014)) * (np.abs(w) < 0.0014))
        return k.dim(0.25 * step(0.0009, 0.0, np.abs(np.hypot(u, w) - r * 0.62))).done()
    o = sew.solid(name, x, sew.outward(x, f), paint, 1.8, None)
    o.W = W(x)
    return o


def spot(x, F, W, at, where, up, names=None):
    """A flat mount on cloth, where the pattern has the spot `where`, and the weights of the cloth there. at = the place of each point on the pattern, 9 where it doesn't count."""
    import cloth as c
    from scipy.spatial import cKDTree
    d, i = cKDTree(at).query(where, k=24)
    w = np.exp(-(d / 0.007) ** 2) + 1e-9
    w /= w.sum()
    n = (c.normals(x, F)[i] * w[:, None]).sum(0)
    V = (W[i] * w[:, None]).sum(0)
    return mt.Flat((x[i] * w[:, None]).sum(0), n / np.linalg.norm(n), up), lambda y: np.repeat(V[None], len(y), 0)
