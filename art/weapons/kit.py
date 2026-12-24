"""Modelling kit for the weapons.

Every weapon is assembled from a few rounded primitives whose edges are beveled as they are
built, so highlights always trace the silhouette. Units are millimetres. While modelling, x
points along the barrel, y is up and z is sideways (the ejection side is +z).

Each primitive returns a Part: vertices, exact normals, triangles, and UVs in millimetres
split into islands. `Weapon` collects parts by material zone.
"""
from dataclasses import dataclass, field
import math

import mapbox_earcut as earcut
import numpy as np

# Material zones. Finishes decide what each zone is made of.
ZONES = ["body", "furniture", "magazine", "grip", "steel", "dark", "accent"]


@dataclass
class Part:
    v: list = field(default_factory=list)
    n: list = field(default_factory=list)
    f: list = field(default_factory=list)
    uv: list = field(default_factory=list)
    isl: list = field(default_factory=list)  # island index per vertex
    islands: int = 0

    def add(self, v, n, f, uv):
        base = len(self.v)
        self.v += [tuple(p) for p in v]
        self.n += [tuple(p) for p in n]
        self.uv += [tuple(p) for p in uv]
        self.isl += [self.islands] * len(v)
        self.f += [(a + base, b + base, c + base) for a, b, c in f]
        self.islands += 1

    def moved(self, fn, nfn=None):
        """Apply a rigid transform given as functions on points and normals."""
        nfn = nfn or fn
        self.v = [tuple(fn(np.array(p))) for p in self.v]
        self.n = [tuple(nfn(np.array(p))) for p in self.n]
        return self


# --- 2D outlines -----------------------------------------------------------------------------

def spl(pts, n=10):
    """Smooth curve through points (Catmull-Rom). Returned points carry no corner radius."""
    p = [np.array(q[:2], float) for q in pts]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        for k in range(n):
            t = k / n
            a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
            out.append(tuple(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                                    + (3 * b - a - 3 * c + d) * t ** 3)))
    out.append(tuple(p[-2]))
    return [(x, y, None) for x, y in out]


def area(p):
    p = np.asarray(p)
    q = np.roll(p, -1, 0)
    return 0.5 * float(np.sum(p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]))


def fillet(pts, r=2.0, closed=True, step=0.28):
    """Round the corners of a polyline. Returns points, unit normals and the local radius.

    Normals point to the right of travel, which is outward for a counter-clockwise loop.
    The local radius is positive where the corner is convex, and infinite elsewhere.
    """
    n = len(pts)
    P = [np.array(p[:2], float) for p in pts]
    R = [(p[2] if len(p) > 2 else r) for p in pts]
    out, nor, rad = [], [], []
    right = lambda d: np.array([d[1], -d[0]])
    for i in range(n):
        p = P[i]
        if not closed and i in (0, n - 1):
            d = P[1] - P[0] if i == 0 else P[-1] - P[-2]
            d = d / np.linalg.norm(d)
            out.append(p); nor.append(right(d)); rad.append(np.inf)
            continue
        a, b = P[i - 1], P[(i + 1) % n]
        d0, d1 = p - a, b - p
        l0, l1 = np.linalg.norm(d0), np.linalg.norm(d1)
        if l0 < 1e-6 or l1 < 1e-6:
            continue
        d0, d1 = d0 / l0, d1 / l1
        turn = math.atan2(d0[0] * d1[1] - d0[1] * d1[0], float(d0 @ d1))
        if R[i] is None or abs(turn) < 0.02:
            m = right(d0) + right(d1)
            out.append(p); nor.append(m / np.linalg.norm(m))
            rad.append(np.inf if turn <= 0 else min(l0, l1) / max(turn, 1e-3))
            continue
        t = min(max(R[i], 0.05) * math.tan(abs(turn) / 2), 0.49 * l0, 0.49 * l1)
        rr = t / math.tan(abs(turn) / 2)
        s = 1 if turn > 0 else -1
        start = p - d0 * t
        c = start - right(d0) * rr * s
        k = max(2, int(math.ceil(abs(turn) / step)))
        a0 = math.atan2(*(start - c)[::-1])
        for j in range(k + 1):
            ang = a0 + turn * j / k
            e = np.array([math.cos(ang), math.sin(ang)])
            out.append(c + e * rr); nor.append(e * s); rad.append(rr if s > 0 else np.inf)
    return np.array(out), np.array(nor), np.array(rad)


def band(path, w, r=2.0):
    """A strip of width w along a path, as an outline for plate()."""
    p = np.array([q[:2] for q in path], float)
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    nn = np.stack([d[:, 1], -d[:, 0]], 1)
    w = np.broadcast_to(np.asarray(w, float), (len(p),))[:, None] / 2
    a, b = p + nn * w, (p - nn * w)[::-1]
    tag = lambda q: [(x, y, r if i in (0, len(q) - 1) else None) for i, (x, y) in enumerate(q)]
    return tag(a) + tag(b)


def rect(x0, x1, y0, y1, r=2.0):
    return [(x0, y0, r), (x1, y0, r), (x1, y1, r), (x0, y1, r)]


# --- Primitives ------------------------------------------------------------------------------

def plate(outline, z0, z1, bevel=3.0, r=2.0, holes=(), segs=3, depth=None, back=True):
    """A flat shape with thickness from z0 to z1 and rounded rims.

    `bevel` is how far the rounding eats into the face, `depth` how far it eats into the rim.
    """
    h = (z1 - z0) / 2
    zc = (z1 + z0) / 2
    bd = min(depth or bevel, h * 0.98)
    loops = []
    for k, loop in enumerate([outline, *holes]):
        pts = list(loop)
        if (area([q[:2] for q in pts]) > 0) != (k == 0):
            pts = pts[::-1]
        loops.append(fillet(pts, r))
    part = Part()
    for sgn in (1, -1) if back else (1,):
        ring_pts, ring_uv, sizes = [], [], []
        verts, norms, uvs, faces = [], [], [], []
        for P, N, R in loops:
            bi = np.minimum(bevel, 0.94 * R)
            base = len(verts)
            m = len(P)
            for s in range(segs + 1):
                a = math.pi / 2 * s / segs
                ins = bi * (1 - math.cos(a))
                q = P - N * ins[:, None]
                z = h - bd + bd * math.sin(a)
                arc = (1 - s / segs) * math.pi / 2 * 0.5 * (bi + bd)
                cap = P - N * bi[:, None]
                nn = np.stack([N[:, 0] * math.cos(a) / np.maximum(bi, .01),
                               N[:, 1] * math.cos(a) / np.maximum(bi, .01),
                               np.full(m, math.sin(a) / bd)], 1)
                nn /= np.linalg.norm(nn, axis=1)[:, None]
                uvq = cap + N * arc[:, None]
                for i in range(m):
                    verts.append((q[i, 0], q[i, 1], zc + sgn * z))
                    norms.append((nn[i, 0], nn[i, 1], sgn * nn[i, 2]))
                    uvs.append((uvq[i, 0] * sgn, uvq[i, 1]))
            for s in range(segs):
                for i in range(m):
                    j = (i + 1) % m
                    a_, b_ = base + s * m + i, base + s * m + j
                    c_, d_ = a_ + m, b_ + m
                    faces += [(a_, b_, d_), (a_, d_, c_)] if sgn > 0 else [(a_, d_, b_), (a_, c_, d_)]
            ring_pts.append((base + segs * m, m))
        flat = np.concatenate([[verts[b + i][:2] for i in range(m)] for b, m in ring_pts])
        idx = np.concatenate([np.arange(b, b + m) for b, m in ring_pts])
        ends = np.cumsum([m for _, m in ring_pts]).astype(np.uint32)
        tri = earcut.triangulate_float64(flat.astype(np.float64), ends).reshape(-1, 3)
        for t in tri:
            a_, b_, c_ = (int(idx[k]) for k in t)
            pa, pb, pc = flat[t[0]], flat[t[1]], flat[t[2]]
            ccw = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0]) > 0
            faces.append((a_, b_, c_) if ccw == (sgn > 0) else (a_, c_, b_))
        part.add(verts, norms, faces, uvs)
    # rim
    za, zb = zc - (h - bd if back else h), zc + h - bd
    if zb - za > 1e-3:
        for P, N, _ in loops:
            m = len(P)
            _strip(part, [(P[i], N[i]) for i in range(m)] + [(P[0], N[0])], za, zb)
    return part


def _strip(part, pn, za, zb, maxlen=260.0):
    run, dist, prev = [], 0.0, None
    def flush():
        if len(run) < 2:
            return
        v, n, uv, f = [], [], [], []
        for p, nn, d in run:
            v += [(p[0], p[1], za), (p[0], p[1], zb)]
            n += [(nn[0], nn[1], 0)] * 2
            uv += [(d, 0), (d, zb - za)]
        for i in range(len(run) - 1):
            a = 2 * i
            f += [(a, a + 2, a + 3), (a, a + 3, a + 1)]
        part.add(v, n, f, uv)
    for p, nn in pn:
        if prev is not None:
            dist += float(np.linalg.norm(p - prev))
        run.append((p, nn, dist))
        prev = p
        if dist > maxlen:
            flush()
            run, dist = [(p, nn, 0.0)], 0.0
    flush()


def _revolve_map(axis, origin):
    ox, oy, oz = origin
    if axis == "x":
        return (lambda a, u, w: (ox + a, oy + u, oz + w))
    if axis == "z":
        return (lambda a, u, w: (ox + u, oy - w, oz + a))
    if axis == "y":
        return (lambda a, u, w: (ox + w, oy + a, oz + u))
    ang = float(axis)  # any direction in the xy plane, in degrees from +x
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return (lambda a, u, w: (ox + a * c - u * s, oy + a * s + u * c, oz + w))


def lathe(profile, origin=(0, 0, 0), axis="x", r=1.2, seg=36, scallop=0, scallop_depth=0.0):
    """Spin a profile of (distance along axis, radius[, corner radius]) around an axis."""
    P, N, _ = fillet([(p[0], p[1], *(p[2:] or (r,))) for p in profile], r, closed=False)
    # travel is +axis, so the outward normal is to the left
    N = -N
    to = _revolve_map(axis, origin)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    rmax = max(P[:, 1].max(), 0.1)
    part = Part()
    start = 0
    rows = len(P)
    while start < rows - 1:
        end = start + 1
        while end < rows - 1 and d[end + 1] - d[start] < 280:
            end += 1
        v, n, uv, f = [], [], [], []
        rm = max(P[start:end + 1, 1].max(), 0.1)
        for i in range(start, end + 1):
            for j in range(seg + 1):
                a = 2 * math.pi * j / seg
                c, s = math.cos(a), math.sin(a)
                rr = P[i, 1]
                if scallop:
                    rr = rr - scallop_depth * max(0.0, math.cos(a * scallop)) ** 2 * min(1, rr / rmax)
                v.append(to(P[i, 0], rr * c, rr * s))
                nn = np.array(to(N[i, 0], N[i, 1] * c, N[i, 1] * s)) - np.array(to(0, 0, 0))
                n.append(tuple(nn))
                uv.append((d[i], a * rm))
        w = seg + 1
        for i in range(end - start):
            for j in range(seg):
                a_, b_ = i * w + j, i * w + j + 1
                c_, d_ = a_ + w, b_ + w
                f += [(a_, d_, c_), (a_, b_, d_)]
        part.add(v, n, f, uv)
        start = end
    _fix_winding(part)
    return part


def _fix_winding(part):
    v, n = np.array(part.v), np.array(part.n)
    out = []
    for a, b, c in part.f:
        g = np.cross(v[b] - v[a], v[c] - v[a])
        if np.linalg.norm(g) < 1e-9:
            continue
        out.append((a, b, c) if g @ (n[a] + n[b] + n[c]) >= 0 else (a, c, b))
    part.f = out


def mirror_z(part):
    """The same part on the other side of the weapon."""
    part.v = [(x, y, -z) for x, y, z in part.v]
    part.n = [(x, y, -z) for x, y, z in part.n]
    part.f = [(a, c, b) for a, b, c in part.f]
    return part


def pin(x, y, z0, z1, r, bevel=1.0, seg=20):
    """A round pin, button or knob across the weapon."""
    b = min(bevel, r * 0.6, abs(z1 - z0) * 0.45)
    return lathe([(z0, 0), (z0, r, b), (z1, r, b), (z1, 0)], (x, y, 0), "z", seg=seg)


def rod(x0, x1, y, r, z=0.0, bevel=1.2, seg=32):
    return lathe([(x0, 0), (x0, r, bevel), (x1, r, bevel), (x1, 0)], (0, y, z), "x", seg=seg)


def tube(x0, x1, y, r, bore, z=0.0, bevel=1.5, deep=40, seg=40):
    """A barrel end: open at x1 with a visible bore."""
    return lathe([(x0, 0), (x0, r, bevel), (x1, r, bevel), (x1, bore, 0.8), (x1 - deep, bore, 0.2),
                  (x1 - deep, 0)], (0, y, z), "x", seg=seg)


def _section(hy, hz, rt, rb, k=6):
    """Rounded rectangle with top radius rt and bottom radius rb. Points and normals."""
    rt, rb = min(rt, hy * .999, hz * .999), min(rb, hy * .999, hz * .999)
    pts, nor = [], []
    for cx, cz, r0, a0 in ((hy - rt, hz - rt, rt, 0), (-hy + rb, hz - rb, rb, 90),
                           (-hy + rb, -hz + rb, rb, 180), (hy - rt, -hz + rt, rt, 270)):
        for j in range(k + 1):
            a = math.radians(a0 + 90 * j / k)
            pts.append((cx + r0 * math.cos(a), cz + r0 * math.sin(a)))
            nor.append((math.cos(a), math.sin(a)))
    return np.array(pts), np.array(nor)


def loft(sections, steps=6, cap=4.0, k=6, smooth=True, capseg=5, zc=0.0):
    """A soft body through sections of (x, y, half height, half width, top radius, bottom radius,
    tilt in degrees). Tilt turns the section's plane; 0 faces along x."""
    S = np.array([[*s, *([0] * (7 - len(s)))] for s in sections], float)
    if smooth and len(S) > 2:
        p = np.vstack([2 * S[0] - S[1], S, 2 * S[-1] - S[-2]])
        rows = []
        for i in range(1, len(p) - 2):
            for q in range(steps):
                t = q / steps
                a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
                rows.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                                   + (3 * b - a - 3 * c + d) * t ** 3))
        rows.append(S[-1])
        S = np.array(rows)
    # rounded ends
    def ends(s0, s1, cp):
        ax = np.array([math.cos(math.radians(s0[6])), math.sin(math.radians(s0[6]))])
        if (s0[:2] - s1[:2]) @ ax < 0:
            ax = -ax
        rows = []
        for j in range(1, capseg + 1):
            a = math.pi / 2 * j / capseg
            q = s0.copy()
            ins = cp * (1 - math.cos(a))
            q[:2] = s0[:2] + ax * cp * math.sin(a)
            q[2:4] = np.maximum(s0[2:4] - ins, 0.4)
            q[4:6] = np.maximum(s0[4:6] - ins, 0.3)
            rows.append(q)
        return rows
    caps = cap if isinstance(cap, (tuple, list)) else (cap, cap)
    if caps[0]:
        S = np.vstack([ends(S[0], S[1], caps[0])[::-1], S])
    if caps[1]:
        S = np.vstack([S, ends(S[-1], S[-2], caps[1])])
    rings, tang = [], []
    for s in S:
        p, n = _section(s[2], s[3], s[4], s[5], k)
        c, q = math.cos(math.radians(s[6])), math.sin(math.radians(s[6]))
        up = np.array([-q, c, 0.0]); side = np.array([0.0, 0.0, 1.0])
        o = np.array([s[0], s[1], zc])
        rings.append(o + p[:, :1] * up + p[:, 1:] * side)
        tang.append(-n[:, 1:] * up + n[:, :1] * side)  # direction of travel around the ring
    G, T = np.array(rings), np.array(tang)
    m = G.shape[1]
    L = np.zeros_like(G)
    for i in range(len(G)):
        a, b = max(i - 1, 0), min(i + 1, len(G) - 1)
        if a == i:
            L[i] = G[b] - G[i]
        elif b == i:
            L[i] = G[i] - G[a]
        else:
            d0, d1 = G[i] - G[a], G[b] - G[i]
            l0 = np.linalg.norm(d0, axis=1)[:, None] + 1e-6
            l1 = np.linalg.norm(d1, axis=1)[:, None] + 1e-6
            L[i] = d0 / l0 * l1 + d1 / l1 * l0
    N = np.cross(T, L)
    ax0 = G[-1].mean(0) - G[0].mean(0)
    nn = np.linalg.norm(N, axis=2)[..., None]
    N = N / np.maximum(nn, 1e-9)
    cent = G.mean(1)[:, None, :]
    if np.sum(N * (G - cent)) < 0:
        N = -N
    if caps[0]:
        N[0] = -ax0 / np.linalg.norm(ax0) if abs(S[0][6]) < 1 else N[0]
    part = Part()
    per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([G[len(G) // 2], G[len(G) // 2][:1]]), axis=0), axis=1))])
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1))])
    start = 0
    while start < len(G) - 1:
        end = start + 1
        while end < len(G) - 1 and along[end + 1] - along[start] < 280:
            end += 1
        v, n, uv, f = [], [], [], []
        for i in range(start, end + 1):
            for j in range(m + 1):
                v.append(G[i, j % m]); n.append(N[i, j % m]); uv.append((along[i], per[j]))
        w = m + 1
        for i in range(end - start):
            for j in range(m):
                a_, b_ = i * w + j, i * w + j + 1
                f += [(a_, b_ + w, a_ + w), (a_, b_, b_ + w)]
        part.add(v, n, f, uv)
        start = end
    for g, i in ((G[0], 1), (G[-1], -2)):
        cn = np.cross(g[k + 1] - g[0], g[2 * k + 2] - g[0])
        cn /= np.linalg.norm(cn) + 1e-9
        if cn @ (g.mean(0) - G[i].mean(0)) < 0:
            cn = -cn
        c0 = g.mean(0)
        e = g[k] - g[0]
        e = e - cn * (e @ cn); e /= np.linalg.norm(e) + 1e-9
        e2 = np.cross(cn, e)
        v = [c0, *g]
        f = [(0, 1 + j, 1 + (j + 1) % m) for j in range(m)]
        part.add(v, [cn] * len(v), f, [((p - c0) @ e, (p - c0) @ e2) for p in v])
    _fix_winding(part)
    return part


def blade(spine, edge, half=4.6, grind=0.42, thin=0.35, false_edge=0.12):
    """A ground knife blade between two curves that run from the guard to the tip.

    The cross-section is a rounded spine, a flat, then a long bevel down to the edge.
    """
    A, B = np.array([p[:2] for p in spine], float), np.array([p[:2] for p in edge], float)
    n = len(A)
    taper = np.clip(np.linspace(6.0, 0.0, n), 0, 1) ** 0.6
    rows = [(0.0, 0.35), (0.03, 0.72), (false_edge, 1.0), (grind, 1.0), (1.0, thin / half)]
    part = Part()
    for sgn in (1, -1):
        grid = np.array([[(*(A[i] * (1 - t) + B[i] * t), sgn * half * h * max(taper[i], .06)) for i in range(n)]
                         for t, h in rows])
        for r in range(len(rows) - 1):
            a, b = grid[r], grid[r + 1]
            along = np.gradient((a + b) / 2, axis=0)
            nn = np.cross(along, b - a)
            nn[-1] = nn[-2]
            nn /= np.linalg.norm(nn, axis=1)[:, None] + 1e-9
            nn *= np.sign(nn[:, 2:3]) * sgn
            v = np.concatenate([a, b]); nm = np.concatenate([nn, nn])
            uv = [(p[0] * sgn, p[1] + (r * .01)) for p in v]
            f = [(i, i + 1, n + i + 1) for i in range(n - 1)] + [(i, n + i + 1, n + i) for i in range(n - 1)]
            if r == 0:
                blk = [[], [], [], []]
            o = len(blk[0])
            blk[0] += v.tolist(); blk[1] += nm.tolist(); blk[2] += [(x + o, y + o, z + o) for x, y, z in f]; blk[3] += uv
        part.add(*blk)
    # close the spine and the edge
    for row, C, D in ((0, A, B), (len(rows) - 1, B, A)):
        hh = half * rows[row][1] * np.maximum(taper, .06)
        d = np.linalg.norm(np.diff(C, axis=0), axis=1); d = np.concatenate([[0], np.cumsum(d)])
        nn = C - D; nn[-1] = nn[-2]; nn = nn / (np.linalg.norm(nn, axis=1)[:, None] + 1e-9)
        v = [(*C[i], s * hh[i]) for s in (1, -1) for i in range(n)]
        nm = [(*nn[i], 0) for _ in (0, 1) for i in range(n)]
        f = [(i, i + 1, n + i + 1) for i in range(n - 1)] + [(i, n + i + 1, n + i) for i in range(n - 1)]
        part.add(v, nm, f, [(d[i % n], (i // n) * 2 * hh[i % n]) for i in range(2 * n)])
    _fix_winding(part)
    return part


# --- Assembly --------------------------------------------------------------------------------

class Weapon:
    def __init__(self, name, title, scale=1.0):
        self.name, self.title, self.scale = name, title, scale
        self.parts = []      # (zone, group, Part)
        self.sockets = {}    # named points, mm

    def add(self, zone, *parts, group="base"):
        assert zone in ZONES, zone
        for p in parts:
            self.parts.append((zone, group, p))

    def both(self, zone, fn, group="base"):
        """Add the same part on both sides. fn(side) gets +1 or -1."""
        self.add(zone, fn(1), fn(-1), group=group)

    def mesh(self):
        """Merge to arrays, with islands packed into the unit square."""
        V, N, F, U, I, Z, G, P = [], [], [], [], [], [], [], []
        isl = 0
        groups = []
        for zone, group, p in self.parts:
            if group not in groups:
                groups.append(group)
            base = sum(len(a) for a in V)
            V.append(np.array(p.v)); N.append(np.array(p.n)); U.append(np.array(p.uv, float))
            F.append(np.array(p.f) + base); I.append(np.array(p.isl) + isl)
            Z.append(np.full(len(p.v), ZONES.index(zone))); G.append(np.full(len(p.v), groups.index(group)))
            P.append(np.full(len(p.v), len(P)))
            isl += p.islands
        V, N, F, U, I, Z, G, P = map(np.concatenate, (V, N, F, U, I, Z, G, P))
        n = np.linalg.norm(N, axis=1)[:, None]
        N = N / np.maximum(n, 1e-9)
        U = pack(U, I)
        return dict(v=V * self.scale, n=N, f=F, uv=U, zone=Z, group=G, groups=groups, part=P)


def pack(U, I, size=2048, pad=5):
    """Shelf-pack UV islands into the unit square at one texel density."""
    k = I.max() + 1
    lo = np.full((k, 2), np.inf); hi = np.full((k, 2), -np.inf)
    np.minimum.at(lo, I, U); np.maximum.at(hi, I, U)
    wh = hi - lo
    rot = wh[:, 1] > wh[:, 0]
    dims = np.where(rot[:, None], wh[:, ::-1], wh)
    order = np.argsort(-dims[:, 1])

    def attempt(s):
        pos = np.zeros((k, 2)); shelves = []  # [y, height, x]
        top = pad
        for i in order:
            w, h = dims[i] * s + pad
            best = None
            for sh in shelves:
                if sh[1] >= h and sh[2] + w <= size - pad and (best is None or sh[1] < best[1]):
                    best = sh
            if best is None:
                if top + h > size - pad or w > size - 2 * pad:
                    return None
                best = [top, h, pad]; shelves.append(best); top += h
            pos[i] = best[2], best[0]
            best[2] += w
        return pos
    a, b = 0.2, 12.0
    for _ in range(26):
        m = (a + b) / 2
        if attempt(m) is None: b = m
        else: a = m
    pos = attempt(a)
    q = (U - lo[I])
    # turn tall islands a quarter turn (keeps orientation, so normal maps stay right-handed)
    r = np.stack([q[:, 1], wh[I, 0] - q[:, 0]], 1)
    q = np.where(rot[I][:, None], r, q)
    print(f"  texel density {a:.2f} px/mm, {k} islands")
    return (q * a + pos[I]) / size
