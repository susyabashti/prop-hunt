"""Modelling kit for the weapons.

Every weapon is assembled from a few rounded primitives whose edges are beveled as they are
built, so highlights always trace the silhouette. Units are millimetres. While modelling, x
points along the barrel, y is up and z is sideways (the ejection side is +z).

Each primitive returns a Part: vertices, exact normals, triangles, and UVs in millimetres
split into islands. `Weapon` collects parts by material zone.
"""
from dataclasses import dataclass, field
import copy
import math

import mapbox_earcut as earcut
import numpy as np

# Material zones. Finishes decide what each zone is made of.
ZONES = ["body", "furniture", "magazine", "grip", "steel", "dark", "accent", "bright", "copper", "bare"]


@dataclass
class Part:
    v: list = field(default_factory=list)
    n: list = field(default_factory=list)
    f: list = field(default_factory=list)
    uv: list = field(default_factory=list)
    isl: list = field(default_factory=list)  # island index per vertex
    islands: int = 0
    inside: object = False  # what is seen only when the weapon is opened, see build.py: all of it, or f(points, normals)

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


# How far, in millimetres, a flat facet may stray from the true curve. Small parts get few
# triangles and large ones enough to look round up close.
TOLERANCE = 0.075


def arc_step(r, lo=.16, hi=.8):
    """Angle between points along a curve of radius r."""
    return min(hi, max(lo, 2 * math.acos(max(0.0, 1 - TOLERANCE / max(r, TOLERANCE * 1.01)))))


def round_seg(r, lo=8, hi=44):
    return int(min(hi, max(lo, math.ceil(2 * math.pi / arc_step(r) / 2) * 2)))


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


def fillet(pts, r=2.0, closed=True, most=99):
    """Round the corners of a polyline. Returns points, unit normals and the local radius.

    Normals point to the right of travel, which is outward for a counter-clockwise loop.
    The local radius is positive where the corner is convex, and infinite elsewhere. most: into how many pieces a
    corner may be cut.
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
        k = min(most, max(1, int(math.ceil(abs(turn) / arc_step(rr)))))
        a0 = math.atan2(*(start - c)[::-1])
        for j in range(k + 1):
            ang = a0 + turn * j / k
            e = np.array([math.cos(ang), math.sin(ang)])
            out.append(c + e * rr); nor.append(e * s); rad.append(rr if s > 0 else np.inf)
    return np.array(out), np.array(nor), np.array(rad)


def thin(P, N, R, closed=True):
    """Drop points that sit on an almost straight line between their neighbours."""
    n = len(P)
    if n < 12:
        return P, N, R
    keep = np.zeros(n, bool)
    a = 0
    b = int(np.argmax(np.linalg.norm(P - P[0], axis=1))) if closed else n - 1
    keep[[a, b]] = True
    todo = [(a, b)] + ([(b, n)] if closed else [])
    while todo:
        i, j = todo.pop()
        if j - i < 2:
            continue
        p, q = P[i], P[j % n]
        d = q - p
        l = np.linalg.norm(d)
        e = P[i + 1:j] - p
        dist = np.abs(e[:, 0] * d[1] - e[:, 1] * d[0]) / l if l > 1e-9 else np.linalg.norm(e, axis=1)
        k = int(np.argmax(dist))
        if dist[k] > TOLERANCE * .8:
            keep[i + 1 + k] = True
            todo += [(i, i + 1 + k), (i + 1 + k, j)]
    return P[keep], N[keep], R[keep]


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


def _crossing(loops):
    """For every point of some closed loops, whether a side next to it crosses another side."""
    A = np.concatenate(loops)
    B = np.concatenate([np.roll(p, -1, 0) for p in loops])
    ends = np.cumsum([len(p) for p in loops])
    nxt = np.concatenate([np.roll(np.arange(e - len(p), e), -1) for p, e in zip(loops, ends)])
    i, j = np.triu_indices(len(A), 1)
    apart = (nxt[i] != j) & (nxt[j] != i)
    i, j = i[apart], j[apart]
    turn = lambda p, q, r: (q[:, 0] - p[:, 0]) * (r[:, 1] - p[:, 1]) - (q[:, 1] - p[:, 1]) * (r[:, 0] - p[:, 0])
    hit = (turn(A[i], B[i], A[j]) * turn(A[i], B[i], B[j]) <= 0) & (turn(A[j], B[j], A[i]) * turn(A[j], B[j], B[i]) <= 0)
    out = np.zeros(len(A), bool)
    for k in (i[hit], j[hit]):
        out[k] = out[nxt[k]] = True
    return np.split(out, ends[:-1])


def _insets(loops, bevel):
    """How far each point of a plate's loops moves in for the bevel: less where the plate is too narrow for all of
    it, because a face whose sides cross cannot be filled."""
    inset = [np.minimum(bevel, .94 * R) for _, _, R in loops]
    for _ in range(20):
        hits = _crossing([P - N * b[:, None] for (P, N, _), b in zip(loops, inset)])
        if not any(h.any() for h in hits):
            break
        inset = [np.where(h, b * .6, b) for h, b in zip(hits, inset)]
    return inset


def rect(x0, x1, y0, y1, r=2.0):
    return [(x0, y0, r), (x1, y0, r), (x1, y1, r), (x0, y1, r)]


# --- Primitives ------------------------------------------------------------------------------

def plate(outline, z0, z1, bevel=3.0, r=2.0, holes=(), segs=None, depth=None, back=True):
    """A flat shape with thickness from z0 to z1 and rounded rims.

    `bevel` is how far the rounding eats into the face, `depth` how far it eats into the rim. The back is like the
    front, or "flat", or left open when it is False, for a plate that lies on something.
    """
    h = (z1 - z0) / 2
    zc = (z1 + z0) / 2
    bd = min(depth or bevel, h * 0.98)
    segs = segs or max(1, int(math.ceil(math.pi / 2 / arc_step(max(bevel, bd) * .55))))
    loops = []
    for k, loop in enumerate([outline, *holes]):
        pts = list(loop)
        if (area([q[:2] for q in pts]) > 0) != (k == 0):
            pts = pts[::-1]
        loops.append(thin(*fillet(pts, r)))
    insets = _insets(loops, bevel)
    part = Part()

    def fill(verts, norms, faces, uvs, rings, sgn):
        """Close the face between rings of points, each given by where it starts in `verts` and how many it has."""
        flat = np.concatenate([[verts[b + i][:2] for i in range(m)] for b, m in rings])
        idx = np.concatenate([np.arange(b, b + m) for b, m in rings])
        ends = np.cumsum([m for _, m in rings]).astype(np.uint32)
        for t in earcut.triangulate_float64(flat.astype(np.float64), ends).reshape(-1, 3):
            a_, b_, c_ = (int(idx[k]) for k in t)
            pa, pb, pc = flat[t[0]], flat[t[1]], flat[t[2]]
            ccw = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0]) > 0
            faces.append((a_, b_, c_) if ccw == (sgn > 0) else (a_, c_, b_))
        part.add(verts, norms, faces, uvs)

    for sgn in (1, -1) if back is True else (1,):
        ring_pts = []
        verts, norms, uvs, faces = [], [], [], []
        for (P, N, _), bi in zip(loops, insets):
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
        fill(verts, norms, faces, uvs, ring_pts, sgn)
    if back == "flat":
        P = np.concatenate([p for p, _, _ in loops])
        sizes = [len(p) for p, _, _ in loops]
        fill([(x, y, z0) for x, y in P], [(0, 0, -1)] * len(P), [], [(-x, y) for x, y in P], list(zip(np.cumsum([0, *sizes]), sizes)), -1)
    # rim
    za, zb = zc - (h - bd if back is True else h), zc + h - bd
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


def lathe(profile, origin=(0, 0, 0), axis="x", r=1.2, seg=None, scallop=0, scallop_depth=0.0, corners=99):
    """Spin a profile of (distance along axis, radius[, corner radius]) around an axis. corners=1 cuts every corner off
    in one piece, which is enough for small or half hidden parts."""
    P, N, _ = fillet([(p[0], p[1], *(p[2:] or (r,))) for p in profile], r, closed=False, most=corners)
    # travel is +axis, so the outward normal is to the left
    N = -N
    to = _revolve_map(axis, origin)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    rmax = max(P[:, 1].max(), 0.1)
    seg = seg or round_seg(rmax)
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
    other = copy.copy(part)
    other.v = [(x, y, -z) for x, y, z in part.v]
    other.n = [(x, y, -z) for x, y, z in part.n]
    other.f = [(a, c, b) for a, b, c in part.f]
    return other


def pin(x, y, z0, z1, r, bevel=1.0, seg=None):
    """A round pin, button or knob across the weapon."""
    b = min(bevel, r * 0.6, abs(z1 - z0) * 0.45)
    return lathe([(z0, 0), (z0, r, b), (z1, r, b), (z1, 0)], (x, y, 0), "z", seg=seg)


def rod(x0, x1, y, r, z=0.0, bevel=1.2, seg=None):
    return lathe([(x0, 0), (x0, r, bevel), (x1, r, bevel), (x1, 0)], (0, y, z), "x", seg=seg)


def tube(x0, x1, y, r, bore, z=0.0, bevel=1.5, deep=40, seg=None):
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


def loft(sections, steps=6, cap=4.0, k=None, smooth=True, capseg=None, zc=0.0):
    """A soft body through sections of (x, y, half height, half width, top radius, bottom radius,
    tilt in degrees). Tilt turns the section's plane; 0 faces along x."""
    S = np.array([[*s, *([0] * (7 - len(s)))] for s in sections], float)
    k = k or max(2, math.ceil(math.pi / 2 / arc_step(S[:, 4:6].max(), lo=.2)))
    capseg = capseg or max(2, math.ceil(math.pi / 2 / arc_step(max(cap if isinstance(cap, (tuple, list)) else (cap,)) * 1.6)))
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


def skin(rings, crease=38.0, caps=(True, True), closed=True, inward=False):
    """A surface through a stack of rings with the same number of points each.

    Takes any cross-section, so it suits pressed sheet metal. Edges sharper than `crease`
    degrees stay crisp and get their own normals. `inward` is for the wall of a hole, which is seen from inside.
    """
    G = np.array(rings, float)
    n, m = G.shape[:2]
    cols = m if closed else m - 1
    nxt = lambda j: (j + 1) % m
    fn = np.zeros((n - 1, cols, 3))
    for i in range(n - 1):
        for j in range(cols):
            c = np.cross(G[i + 1, nxt(j)] - G[i, j], G[i + 1, j] - G[i, nxt(j)])
            fn[i, j] = c / (np.linalg.norm(c) + 1e-12)
    mid = G.mean(1)
    out = sum(float(fn[i, j] @ (G[i, j] + G[i, nxt(j)] - 2 * mid[i])) for i in range(n - 1) for j in range(cols))
    sign = 1.0 if (out >= 0) != inward else -1.0
    fn *= sign
    lim = math.cos(math.radians(crease))

    def normal(i, j, qi, qj):
        """Normal of corner (qi, qj) as seen from the face (i, j)."""
        me, acc = fn[i, j], np.zeros(3)
        for a in (qi - 1, qi):
            for b in (qj - 1, qj):
                if closed:
                    b %= m
                if 0 <= a < n - 1 and 0 <= b < cols and fn[a, b] @ me > lim:
                    acc += fn[a, b]
        return acc / (np.linalg.norm(acc) + 1e-12)

    per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(G, -1, 1) - G, axis=2).max(0))])
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).max(1))])
    part = Part()
    # faces are grouped into runs that share normals, so a crease also starts a new texture island
    cuts = [0] + [j for j in range(1, cols) if (fn[:, j - 1] * fn[:, j]).sum(1).min() < lim] + [cols]
    for c0, c1 in zip(cuts[:-1], cuts[1:]):
        r0 = 0
        while r0 < n - 1:
            r1 = r0 + 1
            while r1 < n - 1 and along[r1 + 1] - along[r0] < 280 and (fn[r1 - 1, c0:c1] * fn[r1, c0:c1]).sum(1).min() > lim:
                r1 += 1
            v, nn, uv, f = [], [], [], []
            for i in range(r0, r1 + 1):
                for j in range(c0, c1 + 1):
                    v.append(G[i, j % m])
                    nn.append(normal(min(i, r1 - 1) if i > r0 else r0, min(j, c1 - 1), i, j))
                    uv.append((along[i], per[j]))
            w = c1 - c0 + 1
            for i in range(r1 - r0):
                for j in range(c1 - c0):
                    a, b = i * w + j, i * w + j + 1
                    p, q, r_, s_ = (np.array(v[k]) for k in (a, b, b + w, a + w))
                    # a bent quad folds over itself along the wrong diagonal
                    folds = np.cross(q - p, r_ - p) @ np.cross(r_ - p, s_ - p) < 0
                    f += [(a, b, a + w), (b, b + w, a + w)] if folds else [(a, b, b + w), (a, b + w, a + w)]
            part.add(v, nn, f if sign > 0 else [(x, z, y) for x, y, z in f], uv)
            r0 = r1
    for on, g, way in ((caps[0], G[0], -sign), (caps[1], G[-1], sign)):
        if not on:
            continue
        c0 = g.mean(0)
        k = way * sum(np.cross(g[j] - c0, g[nxt(j)] - c0) for j in range(m))
        k /= np.linalg.norm(k) + 1e-12
        e = g[0] - c0
        e -= k * (e @ k); e /= np.linalg.norm(e) + 1e-12
        flat = np.stack([(g - c0) @ e, (g - c0) @ np.cross(k, e)], 1)
        tri = earcut.triangulate_float64(flat.astype(np.float64), np.array([m], np.uint32)).reshape(-1, 3)
        end = Part()
        end.add(g, [k] * m, [tuple(int(q) for q in t) for t in tri], flat)
        _fix_winding(end)
        part.add(end.v, end.n, end.f, end.uv)
    part.f = [t for t in part.f if np.linalg.norm(np.cross(np.subtract(part.v[t[1]], part.v[t[0]]), np.subtract(part.v[t[2]], part.v[t[0]]))) > 1e-9]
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
        self.marks = []      # shallow surface detail, see detail.py
        self.rides = {}      # groups that go along with another one when it moves
        self.inner_light = 1.0  # below 1, what is seen only in the opened weapon is lit more evenly, see build.py
        self.opened = {}     # how far each group is moved away to see what is inside (mm)
        self.stands = []     # (group, Part): the plain shapes that stand for what is tucked away, while hands are kept out of a closed weapon

    def add(self, zone, *parts, group="base", inside=False):
        assert zone in ZONES, zone
        for p in parts:
            p.inside = inside
            self.parts.append((zone, group, p))

    def mark(self, kind, side, *args, **opts):
        """Engrave or raise something on the surface. side is +1, -1 or "top"."""
        self.marks.append((kind, side, args, opts))

    def both(self, zone, fn, group="base"):
        """Add the same part on both sides. fn(side) gets +1 or -1."""
        self.add(zone, fn(1), fn(-1), group=group)

    def mesh(self):
        """Merge to arrays, with islands packed into the unit square."""
        V, N, F, U, I, Z, G, P, D = [], [], [], [], [], [], [], [], []
        isl = 0
        groups = []
        for zone, group, p in self.parts:
            if group not in groups:
                groups.append(group)
            base = sum(len(a) for a in V)
            V.append(np.array(p.v)); N.append(np.array(p.n)); U.append(np.array(p.uv, float))
            F.append(np.array(p.f) + base); I.append(np.array(p.isl) + isl)
            Z.append(np.full(len(p.v), ZONES.index(zone))); G.append(np.full(len(p.v), groups.index(group)))
            P.append(np.full(len(p.v), len(P))); D.append(p.inside(V[-1], N[-1]) if callable(p.inside) else np.full(len(p.v), p.inside))
            isl += p.islands
        V, N, F, U, I, Z, G, P, D = map(np.concatenate, (V, N, F, U, I, Z, G, P, D))
        n = np.linalg.norm(N, axis=1)[:, None]
        N = N / np.maximum(n, 1e-9)
        U, texel = pack(U, I)
        return dict(texel=texel, v=V * self.scale, n=N, f=F, uv=U, zone=Z, group=G, groups=groups, part=P, inside=D)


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
    return (q * a + pos[I]) / size, a
