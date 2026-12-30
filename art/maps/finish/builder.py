"""Turns a layout into finished art, piece by piece, following what each solid is meant to be.

What is general lives here: walls, floors, steps, railings, openings, lamps and stone along the walls. What only
one map has lives in that map's own file, such as plaza.py.
"""
import math

import numpy as np
from scipy.spatial.transform import Rotation

import parts as P
import puddles
from mesh import Maker, Mesh, rot_x, rot_y
from surfaces import Surfaces, bounds, picture_shift

YAW = {(2, 1): 0, (2, -1): 180, (0, 1): 90, (0, -1): 270}      # Which way a wall faces.
FACE = {"+z": 0, "-z": 180, "+x": 90, "-x": 270}
CORNER = {(1, 1): 0, (1, -1): 90, (-1, -1): 180, (-1, 1): 270}   # How to turn what is made for a corner that faces +X and +Z.


class Finish:
    fine = 0.0  # See `Maker.fine`.

    def __init__(self, layout, rooms, paint):
        """`rooms` are (x0, z0, x1, z1, floor height, ceiling height, look of the floor). `paint` names each area's painted wood."""
        self.layout, self.rooms, self.paint = layout, rooms, paint
        self.mesh = Mesh()
        self.wet = []  # The middle and the size of each puddle.
        self.solids = [s for s in layout.solids if s["look"] != "unseen"]
        self.boxes = [(bounds(s), s) for s in self.solids if bounds(s) and not s.get("seeThrough")]

    def maker(self, seed):
        k = Maker(seed)
        k.mesh, k.fine = self.mesh, self.fine
        return k

    def room_at(self, p):
        for r in self.rooms:
            if r[0] < p[0] < r[2] and r[1] < p[2] < r[3] and r[4] - .1 < p[1] < r[5] + .1:
                return r
        return None

    def solid_at(self, p):
        return any((lo < p).all() and (p < hi).all() for (lo, hi), _ in self.boxes)

    def height_above(self, p):
        """How far the ceiling is above a point."""
        above = [lo[1] - p[1] for (lo, hi), _ in self.boxes if lo[0] < p[0] < hi[0] and lo[2] < p[2] < hi[2] and lo[1] > p[1]]
        return min(above, default=None)

    def braces(self, post):
        """The ways, as turns about Y, in which something lies on a post for half a metre, so that a brace has something to hold up."""
        ways = []
        for yaw in (0, 90, 180, 270):
            p = np.array(post["at"]) + rot_y(yaw) @ (0, post["size"][1], .5)
            for s in self.solids:
                turn = Rotation.from_quat(s["turn"]).as_matrix()
                half = np.abs(turn) @ np.array(s["size"]) / 2
                mid = np.array(s["at"]) + turn[:, 1] * s["size"][1] / 2
                if s.get("part") != "post" and (np.abs(p - mid)[[0, 2]] < half[[0, 2]]).all() and mid[1] - half[1] - .5 < p[1] < mid[1] + half[1]:
                    ways.append(yaw)
                    break
        return ways

    # ---------------------------------------------------------------- walls and floors

    def surfaces(self, look, more=(), covers=lambda s: True, bands=()):
        """`bands` are cuts through the walls, see `Surfaces`."""
        cuts = [*bands, *[(i, v) for r in self.rooms for i, v in ((0, r[0]), (0, r[2]), (2, r[1]), (2, r[3]))]]
        self.surface = Surfaces([*self.solids, *more], look, cuts, covers)
        self.surface.draw(self.mesh)

    def along_walls(self, outside):
        """Rough stones along the foot of plastered walls, and up their outer corners. `outside(point)` says where."""
        plaster = lambda c: c[7].startswith("plaster") and outside(np.array(_middle(c)))
        runs = [r for r in self.surface.runs(plaster) if r[4] - r[3] > .12]
        k = self.maker("foot")
        standing = []
        for axis, sign, at, a, b, foot, top, s in runs:
            if top - foot < .5 or not self._on_floor(axis, sign, at, (a + b) / 2, foot):
                continue
            standing.append((axis, sign, at, a, b, foot, top))
            here, yaw = _on_wall(axis, sign, at, a, b, foot)
            with k.placed(here, yaw):
                P.foot_stones(k, b - a)
        k = self.maker("corner")
        for x, z, sx, sz, low, high in outer_corners(runs):
            with k.placed((x, low, z), CORNER[sx, sz]):
                P.corner_stones(k, high - low, .38 if self._on_floor(0, sx, x, z - sz * .3, low) else .02)

    def _on_floor(self, axis, sign, at, along, foot):
        p = np.zeros(3)
        p[axis], p[2 - axis], p[1] = at + sign * .15, along, foot - .04
        return self.solid_at(p)

    def copings(self, wanted, mat="trim"):
        """Flat stones on every low wall whose top is open to the sky."""
        k = self.maker("coping")
        rows = {}
        for axis, sign, at, a0, a1, b0, b1, _, s in self.surface.cells:
            if axis == 1 and sign > 0 and wanted(s):
                (lo, hi) = bounds(s)
                w, d = hi[0] - lo[0], hi[2] - lo[2]
                if min(w, d) <= .52:
                    way = 0 if w > d else 2
                    key = (way, round(at, 3), round(float(lo[2 - way]), 3), round(float(hi[2 - way]), 3))
                    rows.setdefault(key, []).append((a0, a1) if way == 0 else (b0, b1))
        for (way, y, c0, c1), spans in rows.items():
            for a, b in _joined(spans):
                if b - a < .1:
                    continue
                at = (a, y, (c0 + c1) / 2) if way == 0 else ((c0 + c1) / 2, y, b)
                with k.placed(at, 0 if way == 0 else 90):
                    P.coping(k, b - a, c1 - c0, mat)

    def puddles(self, part):
        """Water on the ground. Its picture, which says where it stands and where stone is only damp, is drawn by puddles.py."""
        for i, s in enumerate(s for s in self.solids if s.get("part") == part):
            w, h, d = s["size"]
            left, top, wide = puddles.cell(i)
            t = np.array([[0, 1], [0, 1]]), np.array([[0, 0], [1, 1]])
            p = np.stack([(t[0] - .5) * w * puddles.WIDER, 0 * t[0] + h, (t[1] - .5) * d * puddles.WIDER], -1) + s["at"]
            self.maker(f"puddle{i}").grid(p, "puddle", np.stack([left + t[0] * wide, top + t[1] * wide], -1), flip=True)
            self.wet.append((s["at"], (w, d)))

    def shallows(self, part, mat):
        """Wet ground, a little smaller than the solid that makes it splash."""
        for i, s in enumerate(s for s in self.solids if s.get("part") == part):
            k = self.maker(f"puddle{i}")
            w, h, d = s["size"]
            t = np.linspace(0, 2 * math.pi, 29)
            edge = 1 + .10 * np.sin(t * 3 + i) + .06 * np.sin(t * 5 + 2 * i)
            p = np.stack([np.stack([np.cos(t) * edge * r * w / 2, 0 * t + h, np.sin(t) * edge * r * d / 2], 1) for r in (.94, .5, 0)]) + s["at"]
            k.grid(p, mat, p[..., [0, 2]] / P.metres(mat), flip=True)

    # ---------------------------------------------------------------- steps, ramps and railings

    def steps(self, wood=lambda s: ("oak", "timber")):
        """Treads for every flight. `wood` names what the treads of a wooden one are made of, and what carries them.

        A tread runs in under the next step, so that its rounded back edge leaves no gap there.
        """
        for i, s in enumerate(s for s in self.solids if s.get("part") == "step"):
            k = self.maker(f"step{i}")
            (lo, hi), down = bounds(s), s["down"]
            wide, deep = (hi[0] - lo[0], hi[2] - lo[2]) if down[1] == "z" else (hi[2] - lo[2], hi[0] - lo[0])
            with k.placed(((lo[0] + hi[0]) / 2, hi[1], (lo[2] + hi[2]) / 2), FACE[down]):  # Facing down the flight.
                if s["look"] == "wood":
                    top, under = wood(s)
                    k.block((wide, .045, deep + .047), (0, -.0225, .0115), top, .012, grain="x")
                    k.block((wide - .01, .185, .03), (0, -.135, deep / 2 - .014), top, .004, skip="-z", grain="x")
                    k.block((wide - .06, .05, deep + .1), (0, -.22, -.02), under, .01, grain="z")
                else:
                    n = max(1, round(wide / 1.05))
                    edge = np.linspace(-wide / 2, wide / 2, n + 1)
                    edge[1:-1] += k.r.uniform(-.16, .16, n - 1)
                    for a, b in zip(edge, edge[1:]):
                        k.block((b - a - .008 + (.024 if n == 1 else 0), .24, deep + .055), ((a + b) / 2, -.12 + k.r.uniform(-.003, .003), .0075), "stone", .020, skip="-z-y", wonk=.012, grain="x")
                    k.block((wide - .012, .22, deep - .012), (0, -.13, 0), "mossy", .003, skip="-y")  # Something dark behind the joints.

    def rails(self):
        k = self.maker("rails")
        for s in self.solids:
            if s.get("part") != "rail":
                continue
            w, h, d = s["size"]
            if bounds_any(s) is not None:
                lo, hi = bounds_any(s)
                y = lo[1]
                a, b = ((lo[0], y, (lo[2] + hi[2]) / 2), (hi[0], y, (lo[2] + hi[2]) / 2)) if w > d else (((lo[0] + hi[0]) / 2, y, lo[2]), ((lo[0] + hi[0]) / 2, y, hi[2]))
            else:
                x, y, z, q = s["turn"]
                along = np.array([2 * (x * z + y * q), 2 * (y * z - x * q), 1 - 2 * (x * x + y * y)])
                a, b = np.array(s["at"]) - along * d / 2, np.array(s["at"]) + along * d / 2
            P.rail(k, a, b, .95)

    # ---------------------------------------------------------------- openings

    def openings(self, plan):
        """Frames every opening. `plan` gives special wishes for some of them, by area, kind and place along the wall.

        A wish to `draw` is given the width, height and depth of the opening, and where the pictures of both faces of the wall begin.
        """
        for o in self.layout.openings:
            axis = 2 if o["axis"] == "x" else 0
            mid = np.zeros(3)
            mid[2 - axis], mid[axis], mid[1] = o["along"], o["across"], (o["sill"] + o["head"]) / 2
            sides = []
            for sign in (1, -1):
                p = mid.copy()
                p[axis] += sign * (o["thick"] / 2 + .3)
                sides.append(self.room_at(p) is None)
            if o["kind"] == "gap":
                continue
            sign = 1 if sides[0] or not sides[1] else -1
            front = mid.copy()
            front[axis] += sign * o["thick"] / 2
            front[1] = o["sill"]
            k = self.maker(f"opening{o['area']}{o['along']}{o['across']}")
            wish = plan(o, sign, any(sides))
            wall = wish.get("wall", "plaster:cream")
            size = P.metres(wall)
            u0 = (front[0] if axis == 2 else -front[2]) * sign
            f, b = picture_shift(axis, sign, front[axis], wall), picture_shift(axis, -sign, front[axis] - sign * o["thick"], wall)
            with k.placed(front, YAW[axis, sign]):
                w, h, t = o["width"], o["head"] - o["sill"], o["thick"]
                if wish.get("draw"):  # The map has its own way.
                    wish["draw"](k, w, h, t, (u0 / size + f[0], 1 - o["sill"] / size + f[1]), (-u0 / size + b[0], 1 - o["sill"] / size + b[1]))
                elif o["kind"] == "window":
                    P.open_window(k, w, h, t, wish.get("paint", "teal"), wish.get("flowers"), wish.get("shutters", True) and any(sides), wish.get("side", 0))
                elif any(sides) or o["kind"] == "arch" or wish.get("stones"):
                    P.arch(k, w, h, t, wall, wish.get("rise", .26 if o["kind"] == "door" else .5), True,
                           (u0 / size + f[0], 1 - o["sill"] / size + f[1]), (-u0 / size + b[0], 1 - o["sill"] / size + b[1]))
                else:
                    timber_frame(k, w, h, t)
                if wish.get("leaf"):  # The door itself, folded back flat against the wall.
                    side = wish["leaf"]
                    with k.placed((side * (w + .06), .01, .035)):
                        P.door_leaf(k, w * .96, h - .06, wish["paint"], round_top=False)

    # ---------------------------------------------------------------- light

    def lamps(self, fires=(), kinds=None, roof=lambda p: .5):
        """A lantern wherever the map has a lamp: on the nearest wall, or hanging. `fires` are colours of lamps that are fires.

        `kinds(at)` gives the two shapes, on a wall and hanging. `roof(at)` is how far away the roof is where there is no ceiling.
        """
        for i, l in enumerate(self.layout.lamps):
            if l["colour"] in fires:
                continue
            on_wall, hanging = kinds(l["at"]) if kinds else (P.lantern, P.hanging_lantern)
            k = self.maker(f"lamp{i}")
            p = np.array(l["at"])
            near = []
            for (axis, sign), yaw in YAW.items():
                for d in np.arange(.12, .72, .02):
                    q = p.copy()
                    q[axis] -= sign * d
                    if self.solid_at(q):
                        near.append((d, axis, sign, yaw))
                        break
            if near:
                d, axis, sign, yaw = min(near)
                q = p.copy()
                q[axis] = self._face(p, axis, sign)
                with k.placed(q, yaw):
                    on_wall(k, abs(p[axis] - q[axis]))
            else:
                up = self.height_above(p)
                with k.placed(p):
                    hanging(k, up or roof(p))

    def _face(self, p, axis, sign):
        faces = []
        for (lo, hi), _ in self.boxes:
            o = [i for i in range(3) if i != axis]
            if all(lo[i] < p[i] < hi[i] for i in o):
                v = hi[axis] if sign > 0 else lo[axis]
                if (p[axis] - v) * sign > 0:
                    faces.append(v)
        return max(faces) if sign > 0 else min(faces)

    # ---------------------------------------------------------------- ceilings and roofs

    def beams(self, rect, y, way="x", every=1.15, size=(.14, .17), mat="timber", holes=()):
        """Timber beams under a ceiling at height y, running along `way`. They stop at `holes`, given as x0, z0, x1, z1."""
        k = self.maker(f"beams{rect}{y}")
        x0, z0, x1, z1 = rect
        a, b = (z0, z1) if way == "x" else (x0, x1)
        n = max(1, round((b - a) / every))
        for i in range(n):
            c = a + (b - a) * (i + .5) / n
            spans = [(x0, x1) if way == "x" else (z0, z1)]
            for h in holes:
                (u0, u1), (v0, v1) = ((h[0], h[2]), (h[1], h[3])) if way == "x" else ((h[1], h[3]), (h[0], h[2]))
                if v0 - size[0] / 2 < c < v1 + size[0] / 2:
                    spans = [part for p, q in spans for part in ((p, min(q, u0)), (max(p, u1), q)) if part[1] - part[0] > .05]
            for p, q in spans:
                m = ((p + q) / 2, y - size[1] / 2, c) if way == "x" else (c, y - size[1] / 2, (p + q) / 2)
                k.block((q - p, size[1], size[0]) if way == "x" else (size[0], size[1], q - p), m, mat, .018, skip="+y", wonk=.02, grain=way)

    def gable(self, piece, wall="plaster:cream", inset=.35, unseen=()):
        """A pitched roof of clay tiles, with plastered ends that stand `inset` back from its sides.

        `unseen` names the slopes that nobody in the map can see, 0 for the front and 180 for the back. They get a plain sheet.
        """
        (w, rise, d), (x, y, z) = piece["size"], piece["at"]
        k = self.maker(f"gable{x}{z}")
        long, span = (w, d) if piece["ridge"] == "x" else (d, w)
        with k.placed((x, y, z), 0 if piece["ridge"] == "x" else 90):
            slope = math.hypot(span / 2, rise)
            pitch = math.degrees(math.atan2(rise, span / 2))
            for yaw in (0, 180):
                with k.placed((0, 0, 0), yaw):
                    with k.placed((0, 0, span / 2), turn=rot_y(180) @ rot_x(-pitch)):
                        if yaw in unseen:
                            k.quad((-long / 2, .05, 0), (-long / 2, .05, slope), (long / 2, .05, slope), (long / 2, .05, 0), "far:roof")
                        else:
                            P.tiles(k, long, slope)
            P.ridge(k, (-long / 2, rise + .05, 0), (long / 2, rise + .05, 0))
            for s in (-1, 1):
                e = long / 2 - inset
                half = span / 2 - inset
                k.face([(s * e, -.35, s * half), (s * e, -.35, -s * half), (s * e, .10, -s * half), (s * e, rise - .06, 0), (s * e, .10, s * half)], wall)

    def pyramid(self, piece):
        (w, rise, d), (x, y, z) = piece["size"], piece["at"]
        k = self.maker(f"pyramid{x}{z}")
        with k.placed((x, y, z)):
            for yaw, wide, deep in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):
                slope, pitch = math.hypot(deep / 2, rise), math.degrees(math.atan2(rise, deep / 2))
                with k.placed((0, 0, 0), yaw):
                    with k.placed((0, 0, deep / 2), turn=rot_y(180) @ rot_x(-pitch)):
                        P.tiles(k, wide, slope, narrow=wide, eave=False)
                    k.face([(-wide / 2, -.02, deep / 2), (wide / 2, -.02, deep / 2), (0, rise - .02, 0)], "bark")
                    k.block((wide, .09, .05), (0, -.03, deep / 2 - .03), "timber", .01, grain="x")
            for sx in (-1, 1):
                for sz in (-1, 1):
                    P.ridge(k, (sx * w / 2, .06, sz * d / 2), (0, rise + .06, 0))
            k.lathe([(.05, 0), (.10, .06), (.04, .14), (.07, .22), (0, .36)], "clay:pot", (0, rise + .05, 0), 12)


def outer_corners(runs):
    """Where two stretches of wall from `Surfaces.runs` meet in an outer corner: x, z, the way it faces along both, foot and top."""
    for ax, sx, x, z0, z1, f0, t0, _ in runs:
        for az, sz, z, x0, x1, f1, t1, _ in runs:
            if ax != 0 or az != 2 or min(t0, t1) - max(f0, f1) < 1 or z1 - z0 < .7 or x1 - x0 < .7:
                continue
            if abs((z1 if sz > 0 else z0) - z) < .02 and abs((x1 if sx > 0 else x0) - x) < .02:
                yield x, z, sx, sz, max(f0, f1), min(t0, t1)


def timber_frame(k, w, h, t):
    """Plain posts and a beam round a doorway indoors."""
    for z, yaw in ((0, 0), (-t, 180)):
        with k.placed((0, 0, z), yaw):
            for s in (-1, 1):
                k.block((.13, h, .05), (s * (w / 2 + .055), h / 2, .01), "oak", .010, skip="-z-y", grain="y")
            k.block((w + .36, .17, .06), (0, h + .075, .012), "oak", .012, skip="-z", grain="x")
    for s in (-1, 1):
        k.block((.03, h, t), (s * (w / 2 - .005), h / 2, -t / 2), "oak", .004, grain="y", skip="-y")


def boxed_in(s, axis, sign):
    """Whether a face of a step is closed with boards or stone. That is its sides, its back and what hangs over a room.

    `Finish.steps` makes the treads and what stands under their front edge, which can only be seen from the front.
    """
    run = 0 if s["down"][1] == "x" else 2
    if axis == run:
        return sign == (1 if s["down"][0] == "-" else -1)
    return axis != 1 or sign < 0


def bounds_any(s):
    if any(abs(v) > 1e-6 for v in s["turn"][:3]):
        return None
    (w, h, d), (x, y, z) = s["size"], s["at"]
    return np.array([x - w / 2, y, z - d / 2]), np.array([x + w / 2, y + h, z + d / 2])


def _middle(c):
    axis, sign, at, a0, a1, b0, b1 = c[:7]
    p = [0, 0, 0]
    a, b = [i for i in range(3) if i != axis]
    p[axis], p[a], p[b] = at + sign * .1, (a0 + a1) / 2, (b0 + b1) / 2
    return p


def _on_wall(axis, sign, at, a, b, foot):
    """Where a row along a wall starts, seen from its front, and which way it faces."""
    yaw = YAW[axis, sign]
    if axis == 2:
        return (a if sign > 0 else b, foot, at), yaw
    return (at, foot, b if sign > 0 else a), yaw


def _joined(spans, gap=.02):
    spans = sorted(spans)
    out = [list(spans[0])]
    for a, b in spans[1:]:
        if a - out[-1][1] > gap:
            out.append([a, b])
        else:
            out[-1][1] = max(out[-1][1], b)
    return out
