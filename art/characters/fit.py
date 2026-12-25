"""Fitting clothes on a body: how far along a limb, a smooth torso, pressing one garment under another, thin gloves."""
import numpy as np

import cloth as c
import skel
import tex
from skinpaint import step


def lived(m, size=0.075, much=0.03, seed=0):
    """Worn cloth is never even: some patches have a little more length than others."""
    return much * np.clip(tex.noise(m[None], 1 / size, seed, 2)[0], -0.6, 1.4)


def frac(x, B, bone):
    a, b = B[bone][1], B[bone][2]
    return (x - a) @ (b - a) / ((b - a) @ (b - a))


def torso(H, B):
    """A smooth stand-in for the shirt when something is worn over it."""
    n, w = B["neck_01"][1], B["pelvis"][1]
    x, F, W = c.surface(H, 1, lambda p, q: abs(p[0]) < 0.24 and w[2] - 0.12 < p[2] < n[2] + 0.03)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    return c.relax(x, F, 50, 0.6), F, W


def tuck(x, F, over, gap=0.0035, reach=0.06, only=None):
    """Press a garment flat where another one lies on top of it."""
    tr = c.bvh(over["x"], over["F"])
    from mathutils import Vector
    N = c.normals(over["x"], over["F"])
    push = np.zeros_like(x)
    k = np.zeros(len(x))
    b = c.border(over["F"], len(over["x"]))
    from scipy.spatial import cKDTree
    edge = cKDTree(over["x"][b > 0])
    for i, p in enumerate(x):
        if only is not None and not only[i]:
            continue
        q, nr, f, d = tr.find_nearest(Vector(p), reach)
        if q is None:
            continue
        nn = N[over["F"][f]].mean(0)
        h = (p - np.array(q)) @ nn
        if h > -gap and np.linalg.norm(p - np.array(q) - nn * h) < 0.006:
            push[i] = -nn * (h + gap)
            k[i] = 1
    return x + push, k


def gloves(H, B, thick=0.0021, loose=0.0040, start=0.86, full=(1.02, 0.88)):
    """Gloves of a thin material. start = how far down the forearm they begin; `loose` is added at the cuff, fading in over `full`."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    hand = {s: [i for i, k in enumerate(names) if k.endswith("_" + s) and k.split("_")[0] in ("hand", "thumb", "index", "middle", "ring", "pinky")] for s in "lr"}

    def keep(p, q):
        w = skel.weights()[0][q].mean(0)
        for s in "lr":
            if w[hand[s]].sum() > 0.5 or (w[n["lowerarm_" + s]] > 0.3 and frac(p, B, "lowerarm_" + s) > start):
                return True
        return False
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, F, W)
    x = c.hem(x, F, 20)
    t = np.where(x[:, 0] > 0, frac(x, B, "lowerarm_l"), frac(x, B, "lowerarm_r"))
    y = c.relax(x, F, 2, 0.5)
    N = c.normals(y, F)
    cuff = step(*full, t)
    return dict(x=y + N * (thick + loose * cuff)[:, None], F=F, W=W, rest=y, t=t)
