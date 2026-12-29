"""The big flat surfaces of a map: walls, floors and ceilings, without the parts that nobody can see.

Every upright box of the layout gives up to six faces. A face is cut where another solid touches it, faces in one
plane are joined on a shared grid so that no cracks open between them, and the picture runs on across all of them.
"""
from collections import defaultdict

import numpy as np

from mesh import hash_text, metres, sheet_of

EPS = 1e-3            # More than the rounding of a plane, or a solid would hide its own side.
SIDE = 8.0            # Nothing is wider than this, so that the game can skip what is out of view.
CUTS = np.arange(-60, 61, SIDE)


def bounds(s):
    """Lowest and highest corner of an upright solid, or nothing if it leans."""
    if s["shape"] != "box" or any(abs(v) > 1e-6 for v in s["turn"][:3]):
        return None
    (w, h, d), (x, y, z) = s["size"], s["at"]
    return np.array([x - w / 2, y, z - d / 2]), np.array([x + w / 2, y + h, z + d / 2])


class Surfaces:
    def __init__(self, solids, look, cuts=(), covers=lambda s: True):
        """`look(solid, axis, sign, middle)` names the material of a piece of a face, or None to leave it out.

        `cuts` are places on X and Z where the look of a floor may change, as (axis, place). With a third value, such as
        (1, 1.2, "walls"), the look of walls may change there too, which bands of tiles need. What stands against a solid is left out if
        the solid `covers` it, which furniture does not: it never quite fills its box. Steps cover "loosely": thin lines
        stay free beside the treads, so what stands against them is drawn, but nothing is put along it.
        """
        self.boxes = [(bounds(s), s) for s in solids if bounds(s) and not s.get("seeThrough")]
        self.covering = [(*b, covers(s) == "loosely") for b, s in self.boxes if covers(s)]
        self.planes = defaultdict(list)
        for (lo, hi), s in self.boxes:
            for axis in range(3):
                self.planes[axis, 1, round(float(hi[axis]), 3)].append((lo, hi, s))
                self.planes[axis, -1, round(float(lo[axis]), 3)].append((lo, hi, s))
        self.cells = []  # axis, sign, plane, a0, a1, b0, b1, material, solid
        self.behind = []  # The same, for what is loosely covered.
        for (axis, sign, at), faces in self.planes.items():
            self._plane(axis, sign, at, faces, look, cuts)

    def _plane(self, axis, sign, at, faces, look, cuts):
        a, b = [i for i in range(3) if i != axis]
        near = [(lo, hi, loose) for lo, hi, loose in self.covering if (lo[axis] < at + EPS < hi[axis] if sign > 0 else lo[axis] < at - EPS < hi[axis])]
        us, vs = {v for lo, hi, _ in faces for v in (lo[a], hi[a])}, {v for lo, hi, _ in faces for v in (lo[b], hi[b])}
        for lo, hi, _ in near:
            us |= {lo[a], hi[a]}
            vs |= {lo[b], hi[b]}
        extra = {0: CUTS, 1: [], 2: CUTS}
        tidy = lambda values, i: _merge(sorted([*values, *extra[i], *[c[1] for c in cuts if c[0] == i and (axis == 1 or len(c) > 2)]]),
                                        min(lo[i] for lo, _, _ in faces), max(hi[i] for _, hi, _ in faces))
        us, vs = tidy(us, a), tidy(vs, b)
        mu, mv = (us[:-1] + us[1:]) / 2, (vs[:-1] + vs[1:]) / 2
        owner = np.full((len(mu), len(mv)), -1)
        for i, (lo, hi, _) in enumerate(faces):
            owner[np.ix_((mu > lo[a]) & (mu < hi[a]), (mv > lo[b]) & (mv < hi[b]))] = i
        loosely = np.zeros(owner.shape, bool)
        for lo, hi, loose in near:
            there = np.ix_((mu > lo[a]) & (mu < hi[a]), (mv > lo[b]) & (mv < hi[b]))
            if loose:
                loosely[there] = True
            else:
                owner[there] = -1
        for i, j in np.argwhere(owner >= 0):
            s = faces[owner[i, j]][2]
            mid = np.zeros(3)
            mid[axis], mid[a], mid[b] = at + sign * .05, mu[i], mv[j]
            mat = look(s, axis, sign, mid)
            if mat and not (loosely[i, j] and s.get("part") == "step"):
                (self.behind if loosely[i, j] else self.cells).append((axis, sign, at, us[i], us[i + 1], vs[j], vs[j + 1], mat, s))

    def draw(self, mesh, finest=2.0):
        """Put every visible piece into a mesh, with pictures that run on from one to the next."""
        for axis, sign, at, a0, a1, b0, b1, mat, _ in self.cells + self.behind:
            size = metres(mat)
            slide = picture_shift(axis, sign, at, mat)
            n = np.zeros(3)
            n[axis] = sign
            corners = np.array([(a0, b0), (a1, b0), (a1, b1), (a0, b1)], "f8")
            P = np.zeros((4, 3))
            a, b = [i for i in range(3) if i != axis]
            P[:, axis], P[:, a], P[:, b] = at, corners[:, 0], corners[:, 1]
            # Upright faces have the picture's top up. The picture runs to the right as seen from the front.
            if axis == 0:
                u, v = -P[:, 2] * sign, P[:, 1]
            elif axis == 2:
                u, v = P[:, 0] * sign, P[:, 1]
            elif mat.endswith(":z"):                               # Boards that lie along Z.
                u, v = P[:, 2], P[:, 0] * sign
            else:
                u, v = P[:, 0], -P[:, 2] * sign
            uv = np.stack([u / size + slide[0], 1 - v / size + slide[1]], 1)
            mesh.put(mat, P, np.tile(n, (4, 1)), uv, _facing(P, n))

    def runs(self, wanted, gap=.05):
        """Stretches of wall whose foot stands at a floor: axis, sign, plane, from, to, height of the foot, height of the top, solid.

        `wanted(cell)` picks the pieces to follow.
        """
        rows = defaultdict(list)
        for c in self.cells:
            if c[0] != 1 and wanted(c):
                axis, sign, at, a0, a1, b0, b1, mat, s = c
                along, up = ((b0, b1), (a0, a1)) if axis == 0 else ((a0, a1), (b0, b1))
                rows[axis, sign, at, round(float(up[0]), 2)].append((*along, up[1], s))
        for (axis, sign, at, foot), pieces in rows.items():
            pieces.sort(key=lambda p: p[0])
            start, end, top, s = pieces[0]
            for p in pieces[1:]:
                if p[0] - end > gap:
                    yield axis, sign, at, start, end, foot, top, s
                    start, top, s = p[0], p[2], p[3]
                end = max(end, p[1])
            yield axis, sign, at, start, end, foot, top, s


def picture_shift(axis, sign, at, mat):
    """Each wall starts somewhere else in the picture. Courses of stone and brick stay level."""
    if axis == 1:
        return np.zeros(2)
    return np.array([hash_text(f"{axis}{sign}{at:.3f}") % 97 / 97, hash_text(f"{at:.3f}{axis}") % 89 / 89 if sheet_of(mat) == "plaster" else 0])


def _merge(values, lo, hi):
    out = [lo]
    for v in values:
        if lo + 1e-3 < v < hi - 1e-3 and v - out[-1] > 1e-3:
            out.append(v)
    return np.array(out + [hi])


def _facing(P, n):
    return [[0, 1, 2], [0, 2, 3]] if np.dot(np.cross(P[1] - P[0], P[2] - P[0]), n) > 0 else [[0, 2, 1], [0, 3, 2]]
