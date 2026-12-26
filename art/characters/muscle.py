"""The muscles of bare skin. The base mesh is smooth, so what a strong person shows without a shirt is laid on it here.

A muscle is a line on the skin with a width and a height along it; where two of them meet, a furrow is left.
body.py calls flex() on the finished person, so clothes, skeleton and skin all fit the same body; surface() gives the fine skin for the sheet."""
import numpy as np
from mathutils import Vector
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree

import cloth as c
import human
import skel

# Where a point lies: f, b = seen from the front or the back (sideways in lengths from the middle to the shoulder joint, up from hip 0 to neck 1);
# a = round the trunk (degrees, 0 in front, 90 at the side); u, l = upper arm and forearm (along the bone, degrees: 0 biceps and inside of the elbow, 90 outside).
# Every muscle: points, half widths in millimetres, height in millimetres. The left side; the right one mirrors it.
MUSCLES = {
    "chest": [
        ([("f", .13, .845), ("f", .50, .825), ("f", .86, .80), ("u", .24, 18)], (22, 30, 26, 14), 5.0),
        ([("f", .12, .755), ("f", .50, .740), ("f", .86, .745), ("u", .24, 2)], (28, 34, 28, 13), 6.0),
        ([("f", .14, .665), ("f", .48, .640), ("f", .84, .690), ("u", .22, -14)], (28, 36, 28, 13), 7.0),
        ([("f", .18, .608), ("f", .46, .598), ("f", .74, .632)], (20, 26, 20), 7.0)],
    "belly": [
        ([("f", .150, .508), ("f", .32, .500)], (21, 19), 6.5), ([("f", .150, .432), ("f", .33, .426)], (21, 19), 6.5), ([("f", .150, .354), ("f", .33, .350)], (22, 20), 6.0),
        ([("f", .19, .262), ("f", .19, .160), ("f", .13, .03)], (30, 30, 20), 4.5),
        ([("a", 47, .50), ("a", 43, .37), ("a", 40, .22), ("f", .60, .10)], (18, 26, 28, 18), 4.0), ([("a", 72, .42), ("a", 68, .30), ("a", 62, .18)], (18, 32, 26), 4.0),
        ([("b", .42, .13), ("a", 118, .165), ("a", 82, .155), ("a", 55, .105), ("f", .45, .02)], (12, 22, 25, 20, 12), 5.0),
        ([("a", 78, .610), ("a", 60, .565)], (15, 11), 4.5), ([("a", 80, .550), ("a", 60, .500)], (15, 11), 4.5), ([("a", 82, .490), ("a", 62, .440)], (14, 10), 4.0)],
    "neck": [
        ([("f", .10, .885), ("f", .42, .912), ("f", .80, .930)], (8, 9, 9), 5.0), ([("f", .07, .900), ("a", 38, .985), ("a", 78, 1.09)], (7, 13, 13), 4.5),
        ([("a", 140, 1.08), ("b", .42, .985), ("b", .78, .945)], (20, 28, 20), 5.0)],
    "back": [
        ([("b", .10, .93), ("b", .45, .895), ("b", .84, .885)], (24, 26, 18), 4.0), ([("b", .10, .52), ("b", .30, .70), ("b", .66, .850)], (14, 24, 17), 5.0),
        ([("b", .20, .80), ("b", .46, .760)], (22, 20), 3.0),
        ([("b", .60, .775), ("b", .86, .790), ("u", .08, 165)], (24, 28, 16), 7.0), ([("b", .62, .690), ("b", .88, .715), ("u", .16, 200)], (17, 21, 14), 7.0),
        ([("b", .34, .34), ("b", .62, .47), ("a", 118, .60), ("a", 104, .69)], (24, 38, 40, 24), 8.0), ([("b", .24, .22), ("b", .46, .38), ("b", .66, .56)], (16, 28, 30), 5.0),
        ([("b", .17, .06), ("b", .19, .25), ("b", .18, .45), ("b", .15, .62)], (22, 27, 24, 14), 6.5)],
    "shoulder": [
        ([("f", .84, .900), ("u", .06, 32), ("u", .28, 52), ("u", .52, 80)], (20, 29, 23, 9), 7.0), ([("u", -.10, 90), ("u", .10, 90), ("u", .32, 90), ("u", .55, 88)], (22, 31, 24, 9), 7.0),
        ([("b", .86, .880), ("u", .06, 148), ("u", .28, 128), ("u", .52, 98)], (20, 29, 23, 9), 7.0)],
    "arm": [
        ([("u", .30, 20), ("u", .60, 16), ("u", .86, 8), ("u", 1.0, 2)], (14, 28, 19, 8), 8.5), ([("u", .32, -20), ("u", .60, -18), ("u", .86, -8)], (14, 25, 15), 8.0),
        ([("u", .58, 62), ("u", .76, 56), ("u", .95, 46)], (11, 17, 11), 5.0),
        ([("u", .20, 142), ("u", .45, 136), ("u", .72, 142)], (15, 29, 13), 8.0), ([("u", .16, 208), ("u", .46, 203), ("u", .74, 192)], (18, 31, 15), 8.0), ([("u", .55, 252), ("u", .78, 236), ("u", .92, 222)], (12, 17, 11), 4.0),
        ([("u", .78, 74), ("l", .04, 66), ("l", .26, 44), ("l", .56, 24)], (12, 23, 21, 9), 8.0), ([("u", .93, 100), ("l", .12, 98), ("l", .36, 74), ("l", .62, 56)], (10, 18, 16, 8), 6.0),
        ([("l", .05, 132), ("l", .30, 124), ("l", .68, 104)], (13, 19, 9), 5.0), ([("l", .06, 172), ("l", .30, 172), ("l", .72, 160)], (12, 16, 8), 4.0),
        ([("u", .96, -62), ("l", .25, -44), ("l", .58, -26)], (12, 25, 11), 7.0), ([("l", .04, -100), ("l", .30, -98), ("l", .68, -84)], (14, 22, 10), 6.0), ([("u", 1.01, 180), ("l", .035, 180)], (11, 11), 3.0)],
}
VEINS = [
    [("u", .12, 46), ("u", .36, 34), ("u", .62, 40), ("u", .88, 36), ("l", .16, 26), ("l", .38, 40), ("l", .62, 30), ("l", .90, 36)], [("l", .10, -22), ("l", .28, -8), ("l", .46, -14), ("l", .70, 2), ("l", .92, -6)],
    [("l", .16, 26), ("l", .30, 8), ("l", .46, -14)], [("l", .34, 90), ("l", .52, 66), ("l", .74, 74), ("l", .94, 60)], [("l", .38, 40), ("l", .50, 58), ("l", .62, 68)], [("u", .60, -30), ("u", .80, -34), ("l", .10, -22)]]


class Chart:
    """Finds places on a body by where they are, not by numbers of points."""

    def __init__(self, x, F, B):
        self.tree, self.B = c.bvh(x, F), B
        self.hip, self.neck, self.wide = B["thigh_l"][1][2], B["neck_01"][1][2], B["upperarm_l"][1][0]
        self.x = x
        unit = lambda v: v / np.linalg.norm(v)
        s, e, w = B["upperarm_l"][1], B["lowerarm_l"][1], B["lowerarm_l"][2]
        up, lo = unit(e - s), unit(w - e)
        self.arm = {}
        for k, a, d, L, f in (("u", s, up, np.linalg.norm(e - s), lo), ("l", e, lo, np.linalg.norm(w - e), -up)):
            f = unit(f - d * (f @ d))  # the side that the elbow folds towards
            o = np.cross(d, f)
            self.arm[k] = a, d, L, f, o * np.sign(o[0] + o[2])

    def _hit(self, a, d):
        for off in (0, 1e-4, -1e-4):  # a ray may slip through exactly between two faces
            h = self.tree.ray_cast(Vector(np.asarray(a, float) + off), Vector(d))[0]
            if h is not None:
                return np.array(h)

    def at(self, p):
        k, a, b = p
        if k in "ul":
            o, d, L, f, side = self.arm[k]
            t = np.radians(b)
            return self._hit(o + d * L * a, f * np.cos(t) + side * np.sin(t))
        z = self.hip + (self.neck - self.hip) * b
        if k == "a":
            t = np.radians(a)
            trunk = np.interp(z, [self.hip, self.hip + 0.2, self.neck], [0.0, -0.03, -0.03])
            return self._hit((0, trunk, z), (np.sin(t), -np.cos(t), 0))
        s = -1 if k == "f" else 1
        return self._hit((a * self.wide, s, z), (0, -s, 0))

    def line(self, pts, *vals, gap=0.004):
        """A smooth line through the places, with other values along it."""
        P = [self.at(p) for p in pts]
        assert all(p is not None for p in P), f"not on the skin: {[q for q, p in zip(pts, P) if p is None]}"
        A = np.column_stack([P, *vals])
        n = max(2, int(np.linalg.norm(np.diff(A[:, :3], axis=0), axis=1).max() / gap))
        t = np.linspace(0, len(A) - 1, (len(A) - 1) * n + 1)
        i = np.clip(t.astype(int), 0, len(A) - 2)
        f = (t - i)[:, None]
        q = lambda k: A[np.clip(i + k, 0, len(A) - 1)]
        Q = 0.5 * (2 * q(0) + (q(1) - q(-1)) * f + (2 * q(-1) - 5 * q(0) + 4 * q(1) - q(2)) * f ** 2 + (3 * q(0) - q(-1) - 3 * q(1) + q(2)) * f ** 3)
        Q[:, :3] = [self.tree.find_nearest(Vector(p))[0] for p in Q[:, :3]]
        return Q


def bumps(ch, x, much):
    """Height of the muscles over the plain skin, for points of the left side."""
    out = np.zeros(len(x))
    k = ch.neck / 1.60
    for part, list_ in MUSCLES.items():
        m = much.get(part, 1.0) if isinstance(much, dict) else much
        if not m:
            continue
        for pts, wide, high in list_:
            L = ch.line(pts, np.array(wide) * 0.001 * k)
            r = L[:, 3]
            d, i = cKDTree(L[:, :3]).query(x, k=min(6, len(L)), distance_upper_bound=r.max() * 1.05, workers=4)
            ok = np.isfinite(d)
            q = np.where(ok, d / r[np.minimum(i, len(L) - 1)], 9).min(1)
            out = np.maximum(out, m * high * 0.001 * k * np.clip(1 - q ** 2, 0, 1) ** 0.62)
    return out


def _spread(F, n):
    E = np.unique(np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1), axis=0)
    A = coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (n, n)).tocsr()
    A.setdiag(1)
    return A.multiply(1 / np.asarray(A.sum(1))).tocsr()


def relief(H, much, level):
    """The plain skin at this fineness, its faces and weights, and how far the muscles lift each point."""
    B = skel.bones(H.plain)
    x, F, W = c.surface(H, level)
    ch = Chart(*c.surface(H, 1)[:2], B)
    y = x * (1, 1, 1)
    left = y[:, 0] >= 0
    y[:, 0] = np.abs(y[:, 0])
    names = skel.weights()[1]
    on = (x[:, 2] > ch.hip - 0.06) & (W[:, [i for i, k in enumerate(names) if k.split("_")[0] in ("hand", "thumb", "index", "middle", "ring", "pinky")]].sum(1) < 0.9)
    h = np.zeros(len(x))
    h[on] = bumps(ch, y[on], much)
    S = _spread(F, len(x))
    for _ in range(2 * 4 ** (level - 1) // 2):
        h = S @ h
    low = h
    for _ in range(12 * 4 ** (level - 1)):  # the girth stays as it was measured
        low = S @ low
    return x, F, W, h - 0.75 * low


def flex(H, much=1.0):
    """Give the person these muscles. much = one number, or one for each part in MUSCLES."""
    H.plain, H.much = H.x.copy(), much
    x, F, W, h = relief(H, much, 1)
    d = c.normals(x, F) * h[:, None]
    used = np.unique(np.concatenate(human.part("body")[0]))
    H.x = H.x.copy()
    H.x[used] += d[:len(used)]
    return H


def surface(H, level=3):
    """The fine skin of a flexed person, standing as H stands now. Returns points, faces, weights."""
    now, H.x = H.x, H.plain
    x, F, W, h = relief(H, H.much, level)
    H.x = now
    x = x + c.normals(x, F) * h[:, None]
    bend = getattr(H, "bend", None)
    return (x if bend is None else skel.skin(x, W, skel.weights()[1], bend)), F, W
