"""Shapes for finished maps, already laid out on the surface sheets.

Metres, +Y up. A `Mesh` keeps one list of triangles for each material. Long thin things take their picture from
a strip (see sheets.py) with the grain along their length, and their bevels from the strip's worn edge.
"""
import math
from contextlib import contextmanager

import numpy as np

# Where each strip lies on its sheet: sheet, bottom and height as parts of the sheet's height, and the sheet's width in metres.
SHEET_METRES = dict(cobbles=4, flags=2.4, masonry=4, brick=2, planks=2.4, boards=4, paving=4, plaster=4, details=2, toys=2, metal=2, fabric=2, stone=2, clay=1, cloth=2, foliage=2, siding=4, pier=4, sand=4, wharf=2, net=1,
                    linodark=4, linolight=4, inox=4, frost=4, oakwood=4, cherrywood=4, paint=4, wallpaper=4, enamel=2, cardboard=2, corkboard=2, weave=1, prints=8,
                    clapboard=4, barnwood=4, dirt=8, redrock=8, signs=8, canvas=2, haystack=1.5,
                    glaze=4, pooltile=4, deckblue=3, deckred=3, bathprints=8, stonework=2, clubpaper=2,
                    snow=4, trodden=4, snowblock=4, riverice=8, blueice=4, alclad=4, gneiss=8, seatcloth=1, airline=1,
                    stucco=4, fingertile=4, mosaic=2, terrazzo=4, parquet=4, lidoprints=8)
ROWS = dict(  # The names and heights of the rows on each sheet of strips, from the bottom up.
    details=(("teal", .24), ("olive", .24), ("blue", .24), ("red", .24), ("timber", .24), ("oak", .24), ("trim", .30), ("iron", .05), ("brass", .04)),
    toys=(("sage", .24), ("cherry", .24), ("sun", .24), ("cobalt", .24), ("leaf", .24), ("hewn", .34), ("honey", .24)),
    metal=(("gold", .62), ("bronze", .40), ("copper", .50), ("black", .34)),
    fabric=(("velvet", .70), ("plush", .48), ("felt", .48), ("paper", .24)),
    wharf=(("grey", .30), ("silver", .24), ("shake", .24), ("tar", .24), ("driftwood", .24), ("wet", .24), ("white", .24), ("rope", .08)))
STRIPS = {}


def _strips():
    for sheet, rows in ROWS.items():
        y = 0
        for name, height in rows:
            STRIPS[name] = (sheet, y, height, .02)
            y += height + .02
    STRIPS["stone"], STRIPS["mossy"] = ("stone", 0, 1.38, .03), ("stone", 1.41, .56, .03)
    for i, name in enumerate(("red", "green", "yellow", "blue")):
        STRIPS["cloth:" + name] = ("cloth", i * .5, .5, 0)


_strips()
STRIPS["bark"] = STRIPS["timber"]
STRIPS["white"] = (*STRIPS["white"][:3], -.03)  # The rope above it hangs over its edge, so edges are taken from the board itself.
CELLS = {"clay:pot": range(8), "brickred": (0, 2, 4, 6)}  # Things that take their picture from one of the eight tones of fired clay.

def sheet_of(mat):
    return STRIPS[mat][0] if mat in STRIPS else "clay" if mat in CELLS else mat.split(":")[0]


def metres(mat):
    return SHEET_METRES.get(sheet_of(mat), 1)


class Mesh:
    def __init__(self):
        self.parts = {}  # material: [positions, normals, uvs, triangles, count, slack]
        self.wheels = []  # What turns for ever: its own mesh, where its axle is, how it is turned at first, and seconds for one turn.

    def put(self, mat, p, n, uv, tri, slack=None):
        """`slack` marks cloth that the wind moves: for each corner, how many metres hang free of what holds it.

        It moves along its normals, and less than its slack. Below zero is cloth against a wall, which only moves away from that.
        """
        p, n, uv = np.asarray(p, "f8").reshape(-1, 3), np.asarray(n, "f8").reshape(-1, 3), np.asarray(uv, "f8").reshape(-1, 2)
        l = self.parts.setdefault(sheet_of(mat) if mat in STRIPS or mat in CELLS else mat, [[], [], [], [], 0, []])
        l[0].append(p)
        l[1].append(n)
        l[2].append(uv)
        l[3].append(np.asarray(tri, "i8").reshape(-1, 3) + l[4])
        l[4] += len(p)
        l[5].append(np.zeros(len(p)) if slack is None else np.broadcast_to(np.asarray(slack, "f8").ravel(), len(p)))
        return self

    def add(self, other, at=(0, 0, 0), turn=None, scale=None):
        """Put another mesh into this one, turned by a 3 x 3 matrix."""
        m = np.eye(3) if turn is None else np.asarray(turn, "f8")
        s = np.ones(3) if scale is None else np.asarray(scale, "f8")
        flip = np.linalg.det(m) * s.prod() < 0
        for (mat, p, n, uv, t), slack in zip(other.pieces(), other.slacks()):
            k = n / s @ m.T
            self.put(mat, p * s @ m.T + at, k / np.maximum(np.linalg.norm(k, axis=1, keepdims=True), 1e-9), uv, t[:, ::-1] if flip else t, slack * abs(s.prod()) ** (1 / 3))
        assert not other.wheels or not flip and np.allclose(s, 1), "a wheel cannot be stretched"
        self.wheels += [(w, m @ np.asarray(a, "f8") + at, m @ t, seconds) for w, a, t, seconds in other.wheels]
        return self

    def arrays(self, mat):
        p, n, uv, tri = self.parts[mat][:4]
        return np.concatenate(p), np.concatenate(n), np.concatenate(uv), np.concatenate(tri)

    def pieces(self):
        """Every piece as it was put in: material, positions, normals, uvs, triangles."""
        for mat, (p, n, uv, tri, _, _) in self.parts.items():
            first = 0
            for a, b, c, t in zip(p, n, uv, tri):
                yield mat, a, b, c, t - first
                first += len(a)

    def slacks(self):
        """The slack of every piece, in the same order."""
        for part in self.parts.values():
            yield from part[5]

    @property
    def triangles(self):
        return sum(len(t) for l in self.parts.values() for t in l[3])


def rot_x(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def unit(v):
    v = np.asarray(v, "f8")
    return v / np.linalg.norm(v)


class Maker:
    """Makes parts of one mesh, with its own repeatable random numbers."""

    fine = 0.0  # Edges rounded by less than this stay sharp, which saves three quarters of a box.

    def __init__(self, seed=0):
        self.mesh = Mesh()
        self.r = np.random.default_rng(abs(hash_text(str(seed))) % 2**32)

    @contextmanager
    def placed(self, at=(0, 0, 0), yaw=0.0, turn=None, scale=None):
        """Everything made inside is made round the origin, facing +Z, and then put in its place."""
        outer, self.mesh = self.mesh, Mesh()
        yield self
        inner, self.mesh = self.mesh, outer
        outer.add(inner, at, rot_y(yaw) if turn is None else turn, scale)

    @contextmanager
    def turning(self, seconds, at=(0, 0, 0), turn=None):
        """Everything made inside turns round its own Z, once in so many seconds. Below zero it turns clockwise, seen from +Z."""
        outer, self.mesh = self.mesh, Mesh()
        yield self
        inner, self.mesh = self.mesh, outer
        outer.wheels.append((inner, np.asarray(at, "f8"), np.eye(3) if turn is None else np.asarray(turn, "f8"), seconds))

    # ---------------------------------------------------------------- where a surface lies on its sheet

    def _on_strip(self, mat, along, across, wrap=False):
        """UVs for a face that is `along` metres long (0 to 1 in s) and `across` wide (0 to 1 in t). `wrap` meets itself in s."""
        if mat in CELLS:
            c = self.r.choice(CELLS[mat])
            x, y = c % 4 / 4 + .015, c // 4 / 2 + .02
            w, h = min(.22, max(across, .03)), .46 if wrap else min(.46, max(along, .03))
            back = (lambda s: 1 - np.abs(2 * s - 1)) if wrap else (lambda s: s)
            return lambda s, t: np.stack([x + t * w, y + back(s) * h], -1)
        if mat in STRIPS:
            sheet, y, height, _ = STRIPS[mat]
            size = SHEET_METRES[sheet]
            fit = min(1, height * .96 / max(across, 1e-6))
            free = height * .98 - across * fit
            u0, v0 = self.r.uniform(0, size), y + height * .01 + self.r.uniform(0, max(free, 0))
            return lambda s, t: (np.stack([(u0 + s * along) / size, 1 - (v0 + t * across * fit) / size], -1))
        size = metres(mat)
        u0, v0 = self.r.uniform(0, size, 2)
        return lambda s, t: np.stack([(u0 + s * along) / size, 1 - (v0 + t * across) / size], -1)

    def _on_edge(self, mat, along):
        if mat in STRIPS and STRIPS[mat][3]:
            sheet, y, height, edge = STRIPS[mat]
            size = SHEET_METRES[sheet]
            u0 = self.r.uniform(0, size)
            return lambda s, t: np.stack([(u0 + s * along) / size, 1 - (y + height + edge * (.25 + .5 * t)) / size], -1)
        return self._on_strip(mat, along, .02)

    # ---------------------------------------------------------------- blocks

    def block(self, size, at=(0, 0, 0), mat="stone", bevel=.015, turn=None, wonk=0.0, grain=None, skip="", foot=False, taper=1.0):
        """A box with rounded edges, `at` its middle, or the middle of its base with `foot`.

        `grain` is the axis its picture runs along: the longest, unless given. `skip` leaves out hidden faces, such as "-y".
        `taper` is how wide the top is, as a part of the base: one number, or one for X and one for Z.
        """
        size = np.asarray(size, "f8")
        b = min(bevel, size.min() * .45)
        sharp = b < self.fine
        b *= not sharp
        h = size / 2
        grain = int(np.argmax(size)) if grain is None else "xyz".index(grain)
        corner = {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    c = np.array([sx, sy, sz]) * h + self.r.uniform(-1, 1, 3) * wonk * size.min()
                    if sy > 0 and taper != 1:
                        c[[0, 2]] *= taper
                    corner[sx, sy, sz] = c
        m = np.eye(3) if turn is None else np.asarray(turn)
        at = np.asarray(at, "f8") + (m @ [0, h[1], 0] if foot else 0)
        P, N, U, T = [], [], [], []
        count = 0
        inner = {}
        for axis in range(3):
            for sign in (-1, 1):
                name = "-+"[sign > 0] + "xyz"[axis]
                a, c = [i for i in range(3) if i != axis]
                if grain == c:
                    a, c = c, a
                n = np.zeros(3)
                n[axis] = sign
                quad = []
                for sa, sc in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    k = [0, 0, 0]
                    k[axis], k[a], k[c] = sign, sa, sc
                    q = corner[tuple(k)].copy()
                    q[a] -= sa * b
                    q[c] -= sc * b
                    inner[tuple(k), axis] = q
                    quad.append(q)
                if name in skip:
                    continue
                f = self._on_strip(mat, size[a], size[c])
                P += quad
                N += [n] * 4
                U.append(f(np.array([0, 1, 1, 0.]), np.array([0, 0, 1, 1.])))
                u, v = quad[1] - quad[0], quad[3] - quad[0]
                T += [[count, count + 1, count + 2], [count, count + 2, count + 3]] if np.dot(np.cross(u, v), n) > 0 else [[count, count + 2, count + 1], [count, count + 3, count + 2]]
                count += 4
        # Rounded edges: a strip between two faces, whose normals turn from one to the other.
        for along in range(0 if sharp else 3):
            a, c = [i for i in range(3) if i != along]
            for sa in (-1, 1):
                for sc in (-1, 1):
                    if "-+"[sa > 0] + "xyz"[a] in skip or "-+"[sc > 0] + "xyz"[c] in skip:
                        continue
                    k0, k1 = [0, 0, 0], [0, 0, 0]
                    k0[a] = k1[a] = sa
                    k0[c] = k1[c] = sc
                    k0[along], k1[along] = -1, 1
                    q = [inner[tuple(k0), a], inner[tuple(k1), a], inner[tuple(k1), c], inner[tuple(k0), c]]
                    na, nc = np.zeros(3), np.zeros(3)
                    na[a], nc[c] = sa, sc
                    P += q
                    N += [na, na, nc, nc]
                    U.append(self._on_edge(mat, size[along])(np.array([0, 1, 1, 0.]), np.array([0, 0, 1, 1.])))
                    out = np.cross(q[1] - q[0], q[3] - q[0])
                    T += [[count, count + 1, count + 2], [count, count + 2, count + 3]] if np.dot(out, na + nc) > 0 else [[count, count + 2, count + 1], [count, count + 3, count + 2]]
                    count += 4
        for k in () if sharp else corner:
            names = ["-+"[k[i] > 0] + "xyz"[i] for i in range(3)]
            if any(n in skip for n in names):
                continue
            q = [inner[k, i] for i in range(3)]
            n = [np.eye(3)[i] * k[i] for i in range(3)]
            P += q
            N += n
            U.append(self._on_edge(mat, .02)(np.array([0, 1, .5]), np.array([0, 0, 1.])))
            T.append([count, count + 1, count + 2] if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), np.asarray(k)) > 0 else [count, count + 2, count + 1])
            count += 3
        self.mesh.put(mat, np.array(P) @ m.T + at, np.array(N) @ m.T, np.concatenate(U), T)
        return self

    def beam(self, a, b, w, d, mat, bevel=.01, up=(0, 1, 0), **k):
        """A bar from a to b, `w` wide and `d` deep in the direction of `up`."""
        a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
        z = unit(b - a)
        side = np.cross(np.asarray(up, "f8"), z)
        side = unit(side) if np.linalg.norm(side) > 1e-6 else np.array([1., 0, 0])
        turn = np.stack([side, np.cross(z, side), z], 1)
        return self.block((w, d, np.linalg.norm(b - a)), (a + b) / 2, mat, bevel, turn, grain="z", **k)

    # ---------------------------------------------------------------- round things

    def grid(self, P, mat, uv, closed_u=False, sharp=False, flip=False, slack=None):
        """A surface through a grid of points, P[row][column], with smooth normals. `uv` is an array of the same shape, and so is `slack` (see Mesh.put)."""
        P = np.asarray(P, "f8")
        rows, cols = P.shape[:2]
        du = np.gradient(P, axis=1) if not closed_u else (np.roll(P[:, :-1], -1, 1) - np.roll(P[:, :-1], 1, 1))
        if closed_u:
            du = np.concatenate([du, du[:, :1]], 1)
        dv = np.gradient(P, axis=0) if rows > 2 else np.broadcast_to(P[1] - P[0], P.shape)
        n = np.cross(du, dv)
        l = np.linalg.norm(n, axis=2, keepdims=True)
        n = np.where(l > 1e-9, n / np.maximum(l, 1e-9), 0)
        for r, near in ((0, 1), (rows - 1, rows - 2)):  # Where a round thing closes to a point.
            bad = np.linalg.norm(n[r], axis=1) < .5
            if bad.any():
                mid = n[near].mean(0)
                n[r][bad] = mid / max(np.linalg.norm(mid), 1e-9) if np.linalg.norm(mid) > 1e-3 else (0, 1, 0)
        i = np.arange(rows * cols).reshape(rows, cols)
        a, b, c, d = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]
        tri = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
        if flip:
            tri, n = tri[:, ::-1], -n
        flat = P.reshape(-1, 3)
        area = np.linalg.norm(np.cross(flat[tri[:, 1]] - flat[tri[:, 0]], flat[tri[:, 2]] - flat[tri[:, 0]]), axis=1)
        self.mesh.put(mat, flat, n.reshape(-1, 3), np.asarray(uv).reshape(-1, 2), tri[area > 1e-10], slack)
        return self

    def tube(self, points, r, mat, sides=8, radii=None, caps=False):
        P = np.asarray(points, "f8")
        t = np.gradient(P, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        side = np.cross(t[0], (0, 1, 0) if abs(t[0][1]) < .9 else (1, 0, 0))
        rows, dist = [], np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        radii = np.full(len(P), 1.) if radii is None else np.asarray(radii)
        angle = np.linspace(0, 2 * math.pi, sides + 1)
        for p, d, k in zip(P, t, radii):
            side = unit(side - d * np.dot(side, d))
            up = np.cross(d, side)
            rows.append(p + (np.cos(angle)[:, None] * side + np.sin(angle)[:, None] * up) * r * k)
        f = self._on_strip(mat, dist[-1], 2 * math.pi * r)
        s, w = np.meshgrid(dist / max(dist[-1], 1e-6), np.linspace(0, 1, sides + 1), indexing="ij")
        self.grid(rows, mat, f(s, w), closed_u=True)
        if caps:
            for end, d in ((0, -t[0]), (-1, t[-1])):
                self._cap(np.asarray(rows[end])[:-1], d, mat)
        return self

    def _cap(self, ring, normal, mat):
        c = ring.mean(0)
        n = len(ring)
        P = np.concatenate([ring, [c]])
        reach = np.linalg.norm(ring - c, axis=1).max()
        x = unit(ring[0] - c)
        y = np.cross(normal, x)
        f = self._on_strip(mat, 2 * reach, 2 * reach)
        uv = f(((P - c) @ x / reach + 1) / 2, ((P - c) @ y / reach + 1) / 2)
        T = [[i, (i + 1) % n, n] for i in range(n)]
        a = np.cross(P[T[0][1]] - P[T[0][0]], P[T[0][2]] - P[T[0][0]])
        self.mesh.put(mat, P, np.tile(normal, (n + 1, 1)), uv, T if np.dot(a, normal) > 0 else [t[::-1] for t in T])

    def lathe(self, profile, mat, at=(0, 0, 0), sides=24, turn=None, wobble=0.0, arc=1.0):
        """A round thing from (radius, height) points, listed from the bottom up on the outside."""
        prof = np.asarray(profile, "f8")
        angle = np.linspace(0, 2 * math.pi * arc, sides + 1)
        bump = 1 + wobble * np.sin(angle * 3 + 1) if wobble else np.ones(sides + 1)
        P = np.stack([np.stack([r * np.cos(angle) * bump, np.full_like(angle, y), -r * np.sin(angle) * bump], -1) for r, y in prof])
        dist = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
        size = metres(mat)
        around = max(1, round(2 * math.pi * prof[:, 0].max() * arc / size)) if mat not in STRIPS and mat not in CELLS else 2 * math.pi * prof[:, 0].max() * arc / size
        f = self._on_strip(mat, around * size, dist[-1], wrap=arc == 1)
        s, w = np.meshgrid(np.linspace(0, 1, sides + 1), dist / dist[-1])
        P = P @ (np.eye(3) if turn is None else np.asarray(turn)).T + np.asarray(at)
        return self.grid(P, mat, f(s, w), closed_u=arc == 1)

    def turned(self, points, mat, sharp=(), **k):
        """A lathe shape with crisp breaks at the listed points, by their place in the profile."""
        cuts = [0, *sharp, len(points) - 1]
        for a, b in zip(cuts, cuts[1:]):
            if b > a:
                self.lathe(points[a:b + 1], mat, **k)
        return self

    # ---------------------------------------------------------------- flat things

    def face(self, corners, mat, uv=None, normal=None, slack=None):
        """A flat outline of three or more corners, listed anticlockwise from the front, or in any order if its `normal` is given."""
        P = np.asarray(corners, "f8")
        n = unit(np.cross(P[1] - P[0], P[2] - P[0])) if normal is None else unit(normal)
        if uv is None:
            x = unit(P[1] - P[0])
            y = np.cross(n, x)
            s, t = (P - P[0]) @ x, (P - P[0]) @ y
            f = self._on_strip(mat, np.ptp(s), np.ptp(t))
            uv = f((s - s.min()) / max(np.ptp(s), 1e-6), (t - t.min()) / max(np.ptp(t), 1e-6))
        back = np.dot(np.cross(P[1] - P[0], P[2] - P[0]), n) < 0
        self.mesh.put(mat, P, np.tile(n, (len(P), 1)), uv, [[0, i + 1, i] if back else [0, i, i + 1] for i in range(1, len(P) - 1)], slack)
        return self


    def quad(self, a, b, c, d, mat, normal=None):
        return self.face([a, b, c, d], mat, normal=normal)

    def stamp(self, base, mat, turns, places, shift=None):
        """Many copies of one small shape at once. `base` is positions, normals, uvs, triangles. `shift` moves each copy's picture."""
        p, n, uv, tri = base
        turns, places = np.asarray(turns, "f8"), np.asarray(places, "f8")
        k = len(places)
        P = np.einsum("kij,vj->kvi", turns, p) + places[:, None]
        N = np.einsum("kij,vj->kvi", turns, n)
        N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
        U = np.broadcast_to(uv, (k, *uv.shape)) if shift is None else uv[None] + np.asarray(shift)[:, None]
        T = tri[None] + (np.arange(k) * len(p))[:, None, None]
        self.mesh.put(mat, P, N, U, T)
        return self

    def cards(self, stems, ups, outs, sizes, cells, mat="foliage", shade=None):
        """Sprays of leaves. Each stands on its stem, grows along `ups` and shows its face to `outs`.

        `cells` are places on the foliage sheet. `shade` is the direction each is lit from, so that a bush is lit as one round thing.
        """
        stems, ups, outs = (np.asarray(v, "f8") for v in (stems, ups, outs))
        ups = ups / np.linalg.norm(ups, axis=1, keepdims=True)
        side = np.cross(ups, outs)
        side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
        face = np.cross(side, ups)
        shade = face if shade is None else np.asarray(shade, "f8")
        s = np.asarray(sizes, "f8")[:, None]
        # Folded a little along the stem, so that a spray is never quite edge-on.
        P = np.stack([stems - side * s / 2 - face * s * .12, stems, stems + side * s / 2 - face * s * .12,
                      stems - side * s / 2 + ups * s - face * s * .12, stems + ups * s, stems + side * s / 2 + ups * s - face * s * .12], 1)
        c = np.asarray(cells, "f8")
        u = np.stack([c[:, 0] + c[:, 2] * a for a in (.02, .5, .98)] * 2, 1)
        v = np.stack([1 - (c[:, 1] + c[:, 3] * b) for b in (.02, .02, .02, .98, .98, .98)], 1)
        N = np.repeat(shade[:, None], 6, 1) + face[:, None] * .35
        N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
        T = np.array([[0, 1, 4], [0, 4, 3], [1, 2, 5], [1, 5, 4]])[None] + (np.arange(len(stems)) * 6)[:, None, None]
        self.mesh.put(mat, P, N, np.stack([u, v], -1), T)
        return self


def hash_text(text):
    """The same number for the same text on every run."""
    h = 2166136261
    for c in text.encode():
        h = (h ^ c) * 16777619 % 2**32
    return h
