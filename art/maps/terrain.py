"""Uneven ground for map layouts: snow, rock, ice and caves, as heights at the corners of a grid.

    land = Terrain((-27, -22), (27, 22))
    land.y = ...                               an array of heights, land.x and land.z say where
    land.cover[land.steep() > 50] = "r"        a letter for each square, "" is a hole
    land.cave(m, [(x, z, floor, radius, height), ...])

Only the surface is solid. A cave has a floor and a ceiling of its own, which meet at its sides. Where a cave comes out
of a slope the slope gets a hole, and what is missing above the mouth is filled with blocks.
"""
import math

import numpy as np

CELL = 0.5
SEAM = 0.95           # How high above the floor of a cave its floor and its ceiling meet.


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def dunes(x, z, seed, size):
    """Soft bumps between -1 and 1, about `size` metres from one to the next."""
    rng = np.random.default_rng(seed)
    out = np.zeros_like(x)
    for k in range(5):
        a, f = rng.uniform(0, 2 * np.pi), 2 * np.pi / (size * rng.uniform(.7, 1.6))
        out += np.sin((x * math.cos(a) + z * math.sin(a)) * f + rng.uniform(0, 6.28)) / 5
    return out * 1.6


class Terrain:
    def __init__(self, lo, hi, cell=CELL):
        self.lo, self.cell = lo, cell
        self.across, self.deep = round((hi[0] - lo[0]) / cell) + 1, round((hi[1] - lo[1]) / cell) + 1
        self.x, self.z = np.meshgrid(lo[0] + np.arange(self.across) * cell, lo[1] + np.arange(self.deep) * cell)
        self.y = np.zeros((self.deep, self.across))
        self.cover = np.full((self.deep - 1, self.across - 1), "s")
        self.cx, self.cz = self.x[:-1, :-1] + cell / 2, self.z[:-1, :-1] + cell / 2      # The middles of the squares.

    def corners(self, a=None):
        a = self.y if a is None else a
        return np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, :-1], a[1:, 1:]])

    def steep(self):
        """The slope of each square in degrees."""
        a, b, c, d = self.corners()
        return np.degrees(np.arctan(np.hypot(b + d - a - c, c + d - a - b) / 2 / self.cell))

    def at(self, x, z):
        """The height at a point, on the very triangles that the game walks on."""
        fx, fz = (x - self.lo[0]) / self.cell, (z - self.lo[1]) / self.cell
        i, j = min(max(int(fx), 0), self.across - 2), min(max(int(fz), 0), self.deep - 2)
        u, v = fx - i, fz - j
        a, b, d, e = self.y[j, i], self.y[j, i + 1], self.y[j + 1, i], self.y[j + 1, i + 1]
        if abs(a - e) <= abs(b - d):
            return float(a + (d - a) * v + (e - d) * u if v >= u else a + (b - a) * u + (e - b) * v)
        return float(a + (b - a) * u + (d - a) * v if u + v <= 1 else e + (d - e) * (1 - u) + (b - e) * (1 - v))

    def slope(self, x, z, r=.5):
        h = [self.at(x + r * math.cos(a), z + r * math.sin(a)) for a in (0, 1.57, 3.14, 4.71)]
        return math.degrees(math.atan(math.hypot(h[0] - h[2], h[1] - h[3]) / 2 / r))

    def hole(self, x0, z0, x1, z1):
        self.cover[(self.cx > x0) & (self.cx < x1) & (self.cz > z0) & (self.cz < z1)] = " "

    def piece(self, name, materials, ceiling=False, **more):
        """What goes in map.json, cut down to where there is something."""
        rows, cols = np.where(self.cover != " ")
        a, b, c, d = rows.min(), rows.max() + 1, cols.min(), cols.max() + 1
        y, low = self.y[a:b + 1, c:d + 1], float(self.y[a:b + 1, c:d + 1].min())
        used = set("".join(self.cover[a:b, c:d].flatten()))
        return dict(name=name, at=[self.lo[0] + c * self.cell, round(low, 3), self.lo[1] + a * self.cell], cell=self.cell, **(dict(ceiling=True) if ceiling else {}),
                    materials=[dict(letter=k, material=v[0], look=v[1]) for k, v in materials.items() if k in used],
                    heights=[[round(float(h) - low, 3) + 0.0 for h in row] for row in y], cover=["".join(row) for row in self.cover[a:b, c:d]], **more)


def tube(land, spine):
    """How far each corner is from the middle of a passage, as a share of its radius, with the floor and the room above it.

    `spine` is a list of (x, z, floor, radius, height).
    """
    best, floor, high = np.full_like(land.x, 9.0), np.zeros_like(land.x), np.full_like(land.x, 2.6)
    for a, b in zip(spine, spine[1:]):
        dx, dz = b[0] - a[0], b[1] - a[1]
        k = np.clip(((land.x - a[0]) * dx + (land.z - a[1]) * dz) / (dx * dx + dz * dz), 0, 1)
        mix = lambda i: a[i] + (b[i] - a[i]) * k
        t = np.hypot(land.x - a[0] - k * dx, land.z - a[1] - k * dz) / mix(3)
        near = t < best
        best, floor, high = np.where(near, t, best), np.where(near, mix(2), floor), np.where(near, mix(4), high)
    return best, floor, high


def hollow(land, spines):
    """The passages at each corner of a grid, how near the middle of one it is, and how low and high it is there."""
    parts = [tube(land, s) for s in spines]
    t = np.minimum.reduce([p[0] for p in parts])
    # Where passages meet, the lowest floor and the highest ceiling win, faded in from the sides.
    low, top = np.full_like(land.x, 1e9), np.full_like(land.x, -1e9)
    for near, floor, high in parts:
        inside = np.clip(near, 0, 1)
        seam = floor + SEAM
        f = floor + SEAM * inside ** 5
        c = seam + (high - SEAM) * np.sqrt(np.clip(1 - inside ** 3, 0, 1))
        on = near < 1
        low, top = np.where(on, np.minimum(low, f), low), np.where(on, np.maximum(top, c), top)
    outside = low > 1e8
    nearest = np.argmin(np.stack([p[0] for p in parts]), 0)
    seam = np.take_along_axis(np.stack([p[1] for p in parts]), nearest[None], 0)[0] + SEAM
    return t, np.where(outside, seam, low), np.where(outside, seam, top), outside


def cave(land, m, name, spines, floor_cover="s", wall_cover="r", materials=None, lintel="stone:rock", rough=.12, seed=1, mouths=True):
    """Cuts a cave with one or more passages into the land, and adds its floor and its ceiling to the layout."""
    t, low, top, outside = hollow(land, spines)
    bumps = dunes(land.x, land.z, seed, 3.2) * rough * np.clip(1.4 - 1.4 * t, 0, 1)
    low, top = np.where(outside, low, low + bumps * .6), np.where(outside, top, top + bumps)
    some = (land.corners(t) < 1).any(0)

    # Where the land already lies below the ceiling, the passage is out in the open, and is dug into the slope down to its floor.
    if mouths:
        land.y = np.where((t < 1) & (land.y < top - .25), np.minimum(land.y, low), land.y)
    y = land.corners()
    lows, tops = land.corners(low), land.corners(top)
    open_air = (y < tops - .25)
    out = open_air.all(0)
    inner = (land.corners(t) < .97).any(0)
    mouth = some & open_air.any(0) & ~out & inner & (y.max(0) > lows.min(0) + .3)
    keep = some & ~out
    F, C = Terrain(land.lo, (land.lo[0] + (land.across - 1) * land.cell, land.lo[1] + (land.deep - 1) * land.cell), land.cell), None
    C = Terrain(F.lo, (F.lo[0] + (F.across - 1) * F.cell, F.lo[1] + (F.deep - 1) * F.cell), F.cell)
    F.y, C.y = low, top
    F.spines = C.spines = spines
    F.cover[:], C.cover[:] = " ", " "
    steep = F.steep()
    F.cover[keep] = np.where(steep[keep] > 52, wall_cover, floor_cover)
    C.cover[keep & ~mouth] = wall_cover
    if mouths:
        land.cover[mouth] = " "
        # Join the floor to the land outside: the corners that both have lie at the same height.
        for j, i in zip(*np.where(mouth)):
            for dj in (0, 1):
                for di in (0, 1):
                    q = (j + dj, i + di)
                    if land.y[q] < top[q] - .25:
                        F.y[q] = land.y[q] if t[q] < 1.2 else F.y[q]
            a, b = tops[:, j, i].min() - .12, y[:, j, i].max() + .05
            around = land.y[max(j - 1, 0):j + 3, max(i - 1, 0):i + 3].max()
            b = max(b, min(around, b + 1.5))
            if b - a > .1:
                x0, z0 = land.lo[0] + i * land.cell, land.lo[1] + j * land.cell
                m.box((x0, a, z0), (x0 + land.cell, b, z0 + land.cell), lintel, part="lintel")
        # Where the land beside a mouth is lower than the seam, the floor comes down to it, or one could slip in below the floor.
        for j, i in zip(*np.where(mouth)):
            for dj, di, ends in ((0, 1, ((0, 1), (1, 1))), (0, -1, ((0, 0), (1, 0))), (1, 0, ((1, 0), (1, 1))), (-1, 0, ((0, 0), (0, 1)))):
                if land.cover[j + dj, i + di] != " ":
                    for a, b in ends:
                        q = (j + a, i + b)
                        F.y[q] = min(F.y[q], land.y[q])
        # Where it is higher, narrow blocks close the step below its edge.
        for j, i in zip(*np.where(mouth)):
            roof = tops[:, j, i].min() - .10
            for dj, di, ends in ((0, 1, ((0, 1), (1, 1))), (0, -1, ((0, 0), (1, 0))), (1, 0, ((1, 0), (1, 1))), (-1, 0, ((0, 0), (0, 1)))):
                if land.cover[j + dj, i + di] == " " or F.cover[j + dj, i + di] != " ":
                    continue
                a, b = [(j + e[0], i + e[1]) for e in ends]
                for k in range(5):
                    lo, hi = [pick(g[a] * (1 - s) + g[b] * s for s in (k / 5, (k + 1) / 5)) for g, pick in ((F.y, min), (land.y, max))]
                    step = max((land.y[a] - F.y[a]) * (1 - s) + (land.y[b] - F.y[b]) * s for s in (k / 5, (k + 1) / 5))
                    if step > .03 and min(hi, roof) - lo > .03:
                        x, z = [g[a] * (1 - k / 5) + g[b] * k / 5 for g in (land.x, land.z)]
                        size = (land.cell / 5 if dj else .08), (land.cell / 5 if di else .08)
                        x, z = x - (.08 if di < 0 else 0), z - (.08 if dj < 0 else 0)
                        m.box((x, lo - .1, z), (x + size[0], min(hi, roof), z + size[1]), lintel, part="lintel")
    m.grounds.append((name + " floor", F, False))
    m.grounds.append((name + " ceiling", C, True))
    return F, C, t


def shaft(land, C, m, x, z, r, look="ice:blue"):
    """A hole from the land down through the ceiling of a cave, with a wall round it."""
    gone = np.hypot(land.cx - x, land.cz - z) < r
    land.cover[gone] = " "
    C.cover[gone] = " "
    for j, i in zip(*np.where(gone)):
        for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            q = (j + dj, i + di)
            if gone[q]:
                continue
            x0, z0 = land.lo[0] + q[1] * land.cell, land.lo[1] + q[0] * land.cell
            a, b = C.corners()[:, q[0], q[1]].min() - .1, land.corners()[:, q[0], q[1]].min() - .02
            if b > a:
                m.box((x0, a, z0), (x0 + land.cell, b, z0 + land.cell), look, part="shaft")
            # A narrow rim, as the land may slope along the edge.
            ends = ((j + max(dj, 0), i + max(di, 0)), (j + (1 if dj >= 0 else 0), i + (1 if di >= 0 else 0)))
            top = max(land.y[e] for e in ends) - .02
            if top > max(a, b) + .03:
                ex, ez = land.x[ends[0]], land.z[ends[0]]
                lo, hi = (min(ex, ex + di * .06), min(ez, ez + dj * .06)), (max(ex, ex + di * .06), max(ez, ez + dj * .06))
                hi = (hi[0] if di else ex + land.cell, hi[1] if dj else ez + land.cell)
                m.box((lo[0], max(a, b - .1), lo[1]), (hi[0], top, hi[1]), look, part="shaft")


def gaps(m):
    """Where somebody could get below the ground: beside a step between two squares that nothing covers.

    A square is open from its floor up to its ceiling. Whoever crosses to the next square has to find it open there too, or
    a solid in the way. Looks only at the edges of caves. A hole for a cellar has floors and walls of its own.
    """
    grounds = {name: g for name, g, _ in m.grounds}
    land = next(g for name, g in grounds.items() if name + " floor" not in grounds and not name.endswith((" floor", " ceiling")))
    caves = [(g, grounds[name[:-6] + " ceiling"]) for name, g in grounds.items() if name.endswith(" floor")]
    boxes = [(np.array(s["at"]) - [s["size"][0] / 2, 0, s["size"][2] / 2], np.array(s["at"]) + [s["size"][0] / 2, s["size"][1], s["size"][2] / 2])
             for s in m.solids if s["shape"] == "box" and abs(s.get("turn", (0, 0, 0, 1))[3]) > .9999]
    found, c = [], land.cell
    heights = np.arange(land.y.min() - .5, land.y.max() + .5, .02)

    def air(j, i, corners, k):
        """Which heights are open in a square, at a share k of the way between two of its corners."""
        y = lambda g: g.y[corners[0]] * (1 - k) + g.y[corners[1]] * k
        free = (heights > y(land)) if land.cover[j, i] != " " else np.zeros(len(heights), bool)
        for F, C in caves:
            if F.cover[j, i] != " ":
                free = free | ((heights > y(F)) & (heights < y(C) if C.cover[j, i] != " " else True))
        return free

    for dj, di in ((0, 1), (1, 0)):
        for j in range(land.deep - 1 - dj):
            for i in range(land.across - 1 - di):
                ends = ((j, i + 1), (j + 1, i + 1)) if di else ((j + 1, i), (j + 1, i + 1))
                if all(F.cover[j, i] == " " and F.cover[j + dj, i + di] == " " for F, _ in caves):
                    continue
                for k in (.1, .5, .9):
                    a, b = air(j, i, ends, k), air(j + dj, i + di, ends, k)
                    x = land.x[ends[0]] * (1 - k) + land.x[ends[1]] * k
                    z = land.z[ends[0]] * (1 - k) + land.z[ends[1]] * k
                    for open_here, side in ((a & ~b, 1), (b & ~a, -1)):  # On the far side there is only the back of a surface.
                        px, pz = x + di * side * .03, z + dj * side * .03
                        for lo, hi in boxes:
                            if lo[0] <= px <= hi[0] and lo[2] <= pz <= hi[2]:
                                open_here = open_here & ~((heights >= lo[1] - .02) & (heights <= hi[1] + .02))
                            if lo[0] <= x - di * side * .03 <= hi[0] and lo[2] <= z - dj * side * .03 <= hi[2]:
                                open_here = open_here & ~((heights >= lo[1] - .02) & (heights <= hi[1] + .02))
                        if open_here.sum() > 2:
                            y = heights[open_here]
                            found.append((round(float(x), 2), round(float(z), 2), round(float(y.min()), 2), round(float(y.max()), 2)))
    return found
