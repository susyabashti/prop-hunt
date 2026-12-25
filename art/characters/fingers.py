"""Fingerless gloves and bare hands. The glove and the fingers are both part of the `gloves` mesh, so a glove skin can replace the whole hand.

clothes.py:   def gloves(H, B, body, bodies): return fingers.gloves(H, B, cut=…)
sheets.py:    hand = fingers.pieces(where.load(who, "gloves"), H, B, p_glove, lambda t: fingers.skin(t, "#b98c72"), p_edge)"""
import functools

import numpy as np
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import fit
import human
import sew
import skel
import stuff as st
from skinpaint import rgb, step

FINGERS = ("thumb", "index", "middle", "ring", "pinky")
CUT = (1.62, 0.95, 0.90, 0.95, 1.00)  # where the glove ends, in bones of the finger: 1.5 is the middle of the second one
NAIL = (9434, 8736, 8928, 9120, 9312)  # the first of the 12 points round each nail of the left hand in the base mesh


@functools.lru_cache(None)
def _mirror():
    r = [l.split() for l in open(human.MH + "/mesh_metadata/hm08.mirror") if l.strip()]
    return {int(q[0]): int(q[1]) for q in r}


def nails(H, B):
    """(side, finger) -> middle, along, across, out, half length, half width of every nail."""
    out = {}
    for s in "lr":
        for f, (g, first) in enumerate(zip(FINGERS, NAIL)):
            i = np.arange(first, first + 12)
            p = H.x[i if s == "l" else [_mirror()[k] for k in i]]
            m = p.mean(0)
            n = np.linalg.svd(p - m)[2][2]
            u = B[f"{g}_03_{s}"][2] - B[f"{g}_03_{s}"][1]
            n = n * np.sign((m - (B[f"{g}_03_{s}"][1] + u * 0.5)) @ n)
            u = u - n * (u @ n)
            u /= np.linalg.norm(u)
            w = np.cross(n, u)
            out[s, f] = m, u, w, n, np.abs((p - m) @ u).max(), np.abs((p - m) @ w).max()
    return out


def along(x, W, B, names):
    """For every point: which finger it is on (-1 for the palm), how far along it (in bones, 1.5 = the middle of the second), and the axis point next to it."""
    of = {k: i for i, k in enumerate(names)}
    left = x[:, 0] > 0
    w = np.stack([np.where(left, W[:, [of[f"{g}_0{j}_l"] for j in (1, 2, 3)]].sum(1), W[:, [of[f"{g}_0{j}_r"] for j in (1, 2, 3)]].sum(1)) for g in FINGERS], 1)
    f = np.where(w.max(1) > 0.30, w.argmax(1), -1)
    s, mid = np.zeros(len(x)), x.copy()
    for side, m in (("l", left), ("r", ~left)):
        for k, g in enumerate(FINGERS):
            q = np.nonzero(m & (f == k))[0]
            best = np.full(len(q), 9.0)
            for j in (1, 2, 3):
                p0, p1 = B[f"{g}_0{j}_{side}"][1:3]
                t = (x[q] - p0) @ (p1 - p0) / ((p1 - p0) @ (p1 - p0))
                t = np.clip(t, -1 if j == 1 else 0, 1.6 if j == 3 else 1)
                at = p0 + (p1 - p0) * t[:, None]
                d = np.linalg.norm(x[q] - at, axis=1)
                near = d < best - 1e-6
                best[near], s[q[near]], mid[q[near]] = d[near], (j - 1 + t)[near], at[near]
    return f, s, mid


def gloves(H, B, cut=CUT, thick=0.0019, loose=0.0010, start=0.86, full=(1.02, 0.90), level=2):
    """The hands and the gloves over them. cut = where the glove ends on the thumb, index, middle, ring and little finger; None = bare hands.
    start = how far down the forearm the glove begins; `loose` is added at the wrist, fading in over `full`."""
    names = skel.weights()[1]
    hand = {s: [i for i, k in enumerate(names) if k.endswith("_" + s) and k.split("_")[0] in ("hand", *FINGERS)] for s in "lr"}
    of = {k: i for i, k in enumerate(names)}

    def keep(p, q):
        w = skel.weights()[0][q].mean(0)
        return any(w[hand[s]].sum() > 0.5 or (w[of["lowerarm_" + s]] > 0.3 and fit.frac(p, B, "lowerarm_" + s) > start) for s in "lr")
    x, F, W = c.surface(H, level, keep)
    x, F, W = c.compact(x, F, W)
    x = c.hem(x, F, 20)
    t = np.where(x[:, 0] > 0, fit.frac(x, B, "lowerarm_l"), fit.frac(x, B, "lowerarm_r"))
    f, s, mid = along(x, W, B, names)
    skin = dict(x=x, F=F, W=W, f=f, s=s, mid=mid, t=t)
    if cut is None:
        return skin
    lim = np.where(f >= 0, np.take(np.r_[cut, 9.0], f), 9.0)
    bare = s > lim
    y = c.relax(x, F, 3, 0.5)
    y = y + c.normals(y, F) * (thick + loose * step(*full, t))[:, None]
    G = F[(~bare)[F].sum(1) >= 2]
    y, G, gW, gt, gf, gs, gx = c.compact(y, G, W, t, f, s, x)
    y = c.hem(y, G, 16)
    keep_ = F[(s > lim - 0.42)[F].all(1) & (f[F] >= 0).all(1)]  # the fingers go on for a little under the glove
    return {**skin, "fingers": keep_, "gx": y, "gF": G, "gW": gW, "gt": gt, "gf": gf, "gs": gs, "grest": gx}


def _back(x, B):
    """Which way the back of the hand faces, and how far a point is across and along the hand."""
    lat, al, d = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32), {}
    for s in "lr":
        kn = B["pinky_01_" + s][1] - B["index_01_" + s][1]
        up = B["middle_01_" + s][1] - B["hand_" + s][1]
        n = np.cross(up, kn)
        n /= np.linalg.norm(n)
        d[s] = n if n[0] * (1 if s == "l" else -1) > 0 else -n
        q = (x[:, 0] > 0) == (s == "l")
        lat[q], al[q] = ((x[q] - B["index_01_" + s][1]) @ kn) / (kn @ kn), ((x[q] - B["hand_" + s][1]) @ up) / (up @ up)
    return np.where((x[:, 0] > 0)[:, None], d["l"], d["r"]).astype(np.float32), lat, al


def _skin(g, H, B, F):
    """The detailed surface of bare skin, with all that its painter needs."""
    x = g["x"]
    back, lat, al = _back(x, B)
    nail, edge = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    N = c.normals(x, F)
    dorsal = (N * back).sum(1)
    for (s, f), (m, u, w, n, hl, hw) in nails(H, B).items():
        q = np.nonzero((g["f"] == f) & ((x[:, 0] > 0) == (s == "l")) & (g["s"] > 1.8))[0]
        p = x[q] - m
        r = np.maximum((np.abs(p @ u) / (hl * 1.02)) ** 3.2 + (np.abs(p @ w) / (hw * 1.00)) ** 3.2, 1e-6) ** (1 / 3.2)
        on = p @ n > -0.35 * hw
        nail[q] = np.where(on, np.maximum(nail[q], step(1.06, 0.96, r)), nail[q])
        edge[q] = np.where(on, p @ u / hl, edge[q])
        dorsal[q] = N[q] @ n
    return a.hi(x, F, back=back, lat=lat, along=al, f=g["f"].astype(np.float32), s=g["s"].astype(np.float32), nail=nail, up=edge, dorsal=dorsal.astype(np.float32), t=g["t"].astype(np.float32))


def pieces(g, H, B, p_glove, p_skin, rim, count=1500, fingers=1300):
    """The game pieces of both hands for the `gloves` sheet. p_glove also gets back, lat and along like the painters of other gloves,
    and s = how far along a finger. rim = the painter of the cut edges."""
    out = []
    if "gx" not in g:
        y, T = a.lighter(g["x"], g["F"], count + fingers)
        h = _skin(g, H, B, g["F"])
        m = y[T].mean(1)
        lab = np.where(m[:, 0] > 0, 0, 2) + (sew.nearest(g["x"], m, (h["N"] * h["back"]).sum(1))[0] < 0)
        return [a.Piece("hands", y, T, h, a.tidy(lab, T, 5, 30), p_skin, 1.0, W=sew.nearest(g["x"], y, g["W"])[0])]
    x, F = g["gx"], g["gF"]
    bk, lat, al = _back(x, B)
    smooth = c.normals(c.relax(x, F, 10, 0.6), F)
    h = a.hi(x, F, rest=g["grest"], t=g["gt"].astype(np.float32), ridge=sew.ridges(x, F, 10), back=bk, lat=lat, along=al, s=g["gs"].astype(np.float32), f=g["gf"].astype(np.float32))
    y, T = a.lighter(x, F, count)
    m = y[T].mean(1)
    lab = np.where(m[:, 0] > 0, 0, 2) + (sew.nearest(x, m, (smooth * bk).sum(1))[0] < 0)
    W = sew.nearest(x, y, g["gW"])[0]
    out.append(a.Piece("gloves", y, T, h, a.tidy(lab, T, 5, 30), p_glove, 1.0, W=W))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0026)
    out.append(a.Piece("glove rim", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), rim, 0.6, W=sew.nearest(y, v, W)[0]))
    h = _skin(g, H, B, g["F"])
    x, F, W, N, bk, f_ = c.compact(g["x"], g["fingers"], g["W"], h["N"], h["dorsal"], g["f"])
    y, T = a.lighter(x, F, fingers)
    m = y[T].mean(1)
    d, fi = sew.nearest(x, m, bk, f_)
    lab = np.where(m[:, 0] > 0, 0, 10) + fi * 2 + (d < 0)
    lab = np.unique(a.tidy(lab, T, 4, 12), return_inverse=True)[1].reshape(-1)
    out.append(a.Piece("fingers", y, T, h, lab, p_skin, 1.15, W=sew.nearest(x, y, W)[0]))
    return out


def skin(t, base="#b98c72", red=0.4, age=0.7, dirt=0.25, nail="#c9a08c", veins=0.5):
    """Skin of the hand: darker creased knuckles, paler palm, nails with a pale rim."""
    b, s, f, n, up = t.get("dorsal"), t.get("s"), t.get("f"), t.get("nail"), t.get("up")
    on = f > -0.5
    mott, fine = st.n_(t.P, 45, 3, 4, 0.6), st.n_(t.P, 420, 4, 2)
    C = st.shade(st.base(t, base), 1 + 0.05 * mott + 0.025 * fine)
    pink = np.clip(rgb(base) * (1.04, 0.80, 0.76), 0, 1).astype(np.float32)
    pale = np.clip(rgb(base) * (1.10, 1.02, 0.96), 0, 1).astype(np.float32)
    palm = step(0.05, -0.55, b)
    C = st.mix(C, pale, 0.45 * palm)
    C = st.mix(C, pink, red * (0.25 * palm + 0.45 * on * step(2.35, 2.9, s) + 0.15 * np.clip(mott, 0, 1)))
    # joints: folds across the back of the finger, and three creases on the palm side
    q = np.where(on, s, 0)
    thumb = np.abs(f) < 0.5
    k = np.maximum(np.where(thumb, 0, np.exp(-((q - 1.0) / 0.20) ** 2)), np.exp(-((q - 2.0) / 0.16) ** 2)) * on
    top = step(0.10, 0.65, b)
    C = st.mix(C, pink * 0.90, 0.50 * k * top)
    w = np.abs(np.sin(q * 38 + 2.2 * st.n_(t.P, 130, 7, 2)))
    fold = np.exp(-(w / 0.28) ** 2) * k * top
    under = np.max([np.exp(-((q - j) / 0.030) ** 2) for j in (1.02, 2.03, 0.18)], 0) * on * palm
    C = st.shade(C, 1 - (0.14 + 0.16 * age) * fold - 0.22 * under)
    f1, f2, _ = st.c_(t.P, 900, 11)
    net = step(0.12, 0.0, f2 - f1)
    C = st.shade(C, 1 - 0.05 * net)
    h = -0.00022 * fold - 0.00025 * under - 0.00003 * net + 0.00003 * fine
    vein = np.abs(st.n_(t.P * (1, 1, 0.55), 62, 21, 2))
    v = np.exp(-(vein / 0.09) ** 2) * step(0.35, 0.8, b) * step(0.25, 0.45, t.get("along")) * step(1.05, 0.85, t.get("along")) * ~on
    C = st.mix(C, rgb(base) * (0.80, 0.86, 0.92), 0.35 * veins * v)
    h = h + 0.0004 * veins * v
    grime = dirt * step(0.2, 1.3, st.n_(t.P, 70, 31, 4, 0.65) + 0.5 * k)
    C = st.mix(C, "#4a372a", 0.45 * grime)
    r = 0.52 + 0.05 * mott + 0.10 * net + 0.06 * grime
    # nails
    m = np.where(n > 0.5, 1.0, step(0.15, 0.5, n))
    tip, moon = step(0.70, 0.80, up), step(-0.50, -0.72, up)
    N = st.mix(st.base(t, nail), pink, 0.35 * step(0.6, -0.4, up))
    N = st.mix(st.mix(N, "#e3d2bf", 0.75 * tip), "#e2c6b5", 0.45 * moon)
    N = st.shade(N, 1 + 0.03 * np.sin(t.get("lat") * 900))
    C = C * (1 - m[:, None]) + N * m[:, None]
    round_ = np.exp(-((n - 0.32) / 0.22) ** 2)
    C = st.mix(C, "#6a4433", 0.38 * round_)
    return dict(color=C.astype(np.float32), rough=(r * (1 - m) + 0.30 * m).astype(np.float32), height=(h * (1 - m) + 0.00012 * m - 0.00015 * round_).astype(np.float32))


def edge(t, col="#2b2724", worn="#6b6157"):
    C, h, r = st.leather(t, col, worn, 0.45, 0.6, 0.62, 5)
    return dict(color=C, rough=r, height=h)


def leather(t, col="#22201f", worn="#5d544b", thread="#8a7f70", seed=13, studs=None):
    """A short leather glove without fingertips: hemmed cuts, a seam round the thumb, darts over the knuckles, a strap at the wrist.
    studs = the colour of a row of metal studs across the knuckles."""
    rd, lat, al, s = t.get("ridge"), t.get("lat"), t.get("along"), t.get("s")
    b = (t.N * t.get("back")).sum(1)
    palm = step(-0.1, -0.6, b)
    C, h, r = st.leather(t, col, worn, 0.12 + 0.60 * step(0.0022, 0.0, t.hem) + np.clip(rd * 200, -0.1, 0.35), 1.1, 0.50, seed, 1.4)
    C = st.mix(C, worn, 0.22 * palm * step(-0.2, 1.0, st.n_(t.P, 40, 5, 3)))
    k, g = st.stitch(t.hem, st.run(t.P), 0.0030, 0.0034, 0.0006)
    on = step(0.15, 0.45, b)
    for c0 in (0.14, 0.38, 0.62, 0.86):  # a raised line along each bone of the hand
        e = np.abs(lat - c0 - 0.10 * (c0 - 0.5) * (al - 1)) * 0.065
        w = on * step(0.42, 0.50, al) * step(0.98, 0.90, al)
        k2, g2 = st.stitch(e, al * 0.09, 0.0020, 0.0034, 0.0006)
        k, g = np.maximum(k, k2 * w), np.maximum(g, g2 * w)
        h = h + 0.0007 * np.exp(-(e / 0.0011) ** 2) * w
    C = st.mix(st.shade(C, 1 - 0.28 * g - 0.40 * step(0.0010, 0.0002, t.seam)), thread, 0.70 * k)
    h = h - 0.0002 * g + 0.0002 * k - 0.0005 * step(0.0012, 0.0002, t.seam)
    # the strap round the wrist
    z = np.abs(al + 0.02)
    strap = step(0.105, 0.098, z)
    C = st.shade(C, 1 - 0.45 * step(0.012, 0.0, np.abs(z - 0.103)))
    k, g = st.stitch(np.abs(z - 0.082) * 0.09, lat * 0.07 + 0.3 * t.P[:, 1], 0.0, 0.0034, 0.0006)
    C = st.mix(C, thread, 0.70 * k)
    h = h + 0.0011 * strap
    m = np.zeros(len(C), np.float32)
    if studs:
        for c0 in (0.0, 0.33, 0.67, 1.0):
            d = np.hypot((lat - c0) * 0.062, (al - 0.96) * 0.088) + 9 * (b < 0.2)
            q = step(0.0047, 0.0040, d)
            C, m, r = st.mix(C, studs, q), np.maximum(m, 0.95 * q), r * (1 - q) + 0.30 * q
            C = st.shade(C, 1 - 0.4 * step(0.0062, 0.0047, d) * (1 - q))
            h = h + 0.0022 * np.sqrt(np.clip(1 - (d / 0.0047) ** 2, 0, 1))
    return dict(color=C, rough=r, height=h, metal=m)
