"""Makes what is solid follow what is drawn, so that bullets and players meet the surface that they see.

A layout stands for a kettle with a box, and says nothing about a board under a sill. This looks at the finished art and
gives back the solids of the game:

  1. Whatever is drawn and sticks out of all solids gets a solid of its own, unless it is thin, tiny or soft.
  2. A solid that its drawing does not fill gives way to solids of the shape that is drawn.

The new ones are `hull` solids: the corners of a shape without dents. Things with dents become several of them.
"""
import math
import multiprocessing
import os
import time
from collections import defaultdict

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, QhullError, cKDTree
from scipy.spatial.transform import Rotation

OUT = .07         # Metres that something may stick out of a solid before it needs one of its own.
LOOSE = .08       # Metres of air that a solid may have around what is drawn in it.
CLOSE = .06       # How far a new solid may be from what it stands for, where it has dents.
HIDDEN = .08      # Dents closer to a solid than this do not count: most things have no back where they meet a wall.
STEP = .05        # Between the points that stand for a surface.
THIN = .07        # Whatever is thinner than this in two directions is left to be shot through, such as wires and twigs.
VERBOSE, BEGAN = 'FIT_VERBOSE' in os.environ, time.time()
LARGE = 12.0      # Solids longer than this are walls and floors, which are drawn as they are.
HEADROOM = 1.9    # Above a ramp.
SMALL = .28       # And so is whatever is shorter than this, such as crumbs.
SOFT = ("Grass", "foliage", "leafcore", "net", "clear", "water", "Water", "sea", "fall", "film", "puddle", "foam", "far", "haystraw", "flame", "daylight", "skyglass")
GROUND = ("snow", "trodden", "riverice", "gneiss")  # What uneven ground is drawn with. Large pieces that follow it are the land itself.
MADE_OF = dict(wood="wood", metal="metal", stone="stone", plaster="plaster stucco", fabric="fabric", ceramic="ceramic", glass="glass", rubber="rubber")
KINDS = dict(  # What the sheets and plain colours of `make.py` are made of, for sounds and marks.
    stone="terrazzo cobbles flags masonry paving stone sand dirt redrock stonework soil", ceramic="fingertile mosaic lidoprints brick clay enamel glaze pooltile dial opal", plaster="plaster stucco",
    metal="metal inox brassy coppery silvery hot hotter mirror", fabric="fabric cloth weave linen canvas haystack straw", glass="ice frost pane frosted")
MATERIAL = {name: kind for kind, names in KINDS.items() for name in names.split()}
STRIP_KIND = dict(iron="metal", brass="metal", trim="stone")


UNDER_LAND = ("lintel", "shaft")  # What terrain.py puts between the land and its caves. Without it small Props would fall in between. Where the ice drawn there is thinner, bullets pass it.


def _directions():
    """Evenly spread, for choosing the corners that matter."""
    a = np.array([(x, y, z) for x in range(-2, 3) for y in range(-2, 3) for z in range(-2, 3) if max(abs(x), abs(y), abs(z)) == 2], float)
    return a / np.linalg.norm(a, axis=1, keepdims=True)


DIRECTIONS = _directions()


# ---------------------------------------------------------------- solids

class Solid:
    def __init__(self, s):
        self.s, self.at, self.half = s, np.array(s["at"], float), np.array(s["size"], float) / 2
        self.turn = Rotation.from_quat(s["turn"]).as_matrix()
        self.mid = self.at + self.turn[:, 1] * self.half[1]
        reach = np.abs(self.turn) @ self.half
        self.lo, self.hi = self.mid - reach, self.mid + reach

    def out(self, p):
        """How far each point is outside, 0 for those inside."""
        q = (p - self.mid) @ self.turn
        if self.s["shape"] == "box":
            return np.linalg.norm(np.maximum(np.abs(q) - self.half, 0), axis=1)
        flat = np.hypot(q[:, 0], q[:, 2])
        edge = flat / np.maximum(np.hypot(q[:, 0] / self.half[0], q[:, 2] / self.half[2]), 1e-9)
        return np.hypot(np.maximum(flat - edge, 0), np.maximum(np.abs(q[:, 1]) - self.half[1], 0))

    def surface(self, step=.10):
        """Points spread over it, and which way it faces there."""
        h, P, N = self.half, [], []
        spread = lambda a: np.linspace(-a, a, max(2, math.ceil(2 * a / step)) + 1)
        if self.s["shape"] == "box":
            for i in range(3):
                a, b = [k for k in range(3) if k != i]
                u, v = (g.ravel() for g in np.meshgrid(spread(h[a]), spread(h[b])))
                for sign in (-1, 1):
                    q, n = np.zeros((len(u), 3)), np.zeros((len(u), 3))
                    q[:, a], q[:, b], q[:, i], n[:, i] = u, v, sign * h[i], sign
                    P.append(q), N.append(n)
        else:
            t = np.linspace(0, 2 * math.pi, max(12, math.ceil(2 * math.pi * max(h[0], h[2]) / step)), endpoint=False)
            a, y = (g.ravel() for g in np.meshgrid(t, spread(h[1])))
            P.append(np.stack([h[0] * np.cos(a), y, h[2] * np.sin(a)], 1)), N.append(np.stack([np.cos(a), 0 * a, np.sin(a)], 1))
            a, r = (g.ravel() for g in np.meshgrid(t, np.arange(step, 1 + step, step / max(h[0], h[2])).clip(0, 1)))
            for sign in (-1, 1):
                P.append(np.stack([h[0] * r * np.cos(a), 0 * a + sign * h[1], h[2] * r * np.sin(a)], 1)), N.append(np.tile((0, sign, 0), (len(a), 1)))
        return np.concatenate(P) @ self.turn.T + self.mid, np.concatenate(N) @ self.turn.T


class Crowd(list):
    """Many solids or hulls whose boxes are looked through at once."""

    def __init__(self, solids):
        super().__init__(solids)
        self.lo, self.hi = (np.array([getattr(s, k) for s in solids]).reshape(-1, 3) for k in ("lo", "hi"))


class Land:
    """Uneven ground, solid from one side only. The art of its rocks and drifts may stand out a little, and stays as it is."""
    LOOSELY, DEEP = .20, .80

    def __init__(self, terrain, ceiling):
        self.t, self.way = terrain, -1 if ceiling else 1
        rows, cols = np.where(terrain.cover != " ")
        self.lo = np.array([terrain.lo[0] + cols.min() * terrain.cell, terrain.y.min() - self.DEEP, terrain.lo[1] + rows.min() * terrain.cell])
        self.hi = np.array([terrain.lo[0] + (cols.max() + 1) * terrain.cell, terrain.y.max() + self.DEEP, terrain.lo[1] + (rows.max() + 1) * terrain.cell])
        self.flat = np.cos(np.radians(terrain.steep()))

    def out(self, p):
        t = self.t
        x, z = (p[:, 0] - t.lo[0]) / t.cell, (p[:, 2] - t.lo[1]) / t.cell
        i, j = np.clip(x.astype(int), 0, t.across - 2), np.clip(z.astype(int), 0, t.deep - 2)
        u, v = np.clip(x - i, 0, 1), np.clip(z - j, 0, 1)
        a, b, d, e = t.y[j, i], t.y[j, i + 1], t.y[j + 1, i], t.y[j + 1, i + 1]
        falling = np.where(v >= u, a + (d - a) * v + (e - d) * u, a + (b - a) * u + (e - b) * v)
        rising = np.where(u + v <= 1, a + (b - a) * u + (d - a) * v, e + (d - e) * (1 - u) + (b - e) * (1 - v))
        off = (p[:, 1] - np.where(abs(a - e) <= abs(b - d), falling, rising)) * self.way
        here = (t.cover[j, i] != " ") & (off > -self.DEEP) & (x > -.5) & (x < t.across - .5) & (z > -.5) & (z < t.deep - .5)
        return np.where(here, np.maximum(off * self.flat[j, i] - self.LOOSELY, 0), 9.)


def close_to(solids, lo, hi, reach):
    if isinstance(solids, Crowd):
        return [solids[i] for i in np.flatnonzero(((solids.lo < hi + reach) & (solids.hi > lo - reach)).all(1))]
    return [s for s in solids if s.lo[0] < hi[0] + reach and s.hi[0] > lo[0] - reach and s.lo[2] < hi[2] + reach and s.hi[2] > lo[2] - reach and s.lo[1] < hi[1] + reach and s.hi[1] > lo[1] - reach]


def outside(solids, p, reach):
    """How far each point is from the nearest solid, no more than `reach`."""
    far = np.full(len(p), reach)
    order = np.argsort(p[:, 0])
    x = p[order, 0]
    for s in close_to(solids, p.min(0), p.max(0), reach):
        some = order[np.searchsorted(x, s.lo[0] - reach):np.searchsorted(x, s.hi[0] + reach)]
        q = p[some]
        some = some[((q[:, 1:] > s.lo[1:] - reach) & (q[:, 1:] < s.hi[1:] + reach)).all(1)]
        if len(some):
            far[some] = np.minimum(far[some], s.out(p[some]))
    return far


# ---------------------------------------------------------------- what is drawn

class Drawn:
    """Every connected piece of the art that is hard enough to stop somebody."""

    def __init__(self, mesh, lo, hi):
        self.material, self.points, self.box = [], [], []
        for (mat, p, _, _, tri), slack in zip(mesh.pieces(), mesh.slacks()):
            if not len(tri) or slack.any() or mat.split(":")[0] in SOFT:
                continue
            if (p.max(0) < lo).any() or (p.min(0) > hi).any():
                continue
            for t in _apart(p, tri):
                c = p[t]
                self.material.append(mat)
                self.points.append(c)
                self.box.append((c.min((0, 1)), c.max((0, 1))))
        self.lo, self.hi = np.array([b[0] for b in self.box]), np.array([b[1] for b in self.box])

    def linings(self):
        """For pieces such as the outside of a bowl, those that are the inside. Alone, the outside would look like something solid that was drawn without its top."""
        found = defaultdict(list)
        self.lines = set()
        size = np.prod(self.hi - self.lo + .01, axis=1)
        for i, t in enumerate(self.points):
            if np.linalg.norm(self.hi[i] - self.lo[i]) < SMALL:
                continue
            c = t - t.mean((0, 1))
            if np.einsum("ij,ij->i", c[:, 0], np.cross(c[:, 1], c[:, 2])).sum() > -.02 * 6 * size[i]:  # The volume within it, below 0 for something seen from the inside.
                continue
            around = np.flatnonzero(((self.lo < self.lo[i] + .08) & (self.hi > self.hi[i] - .08)).all(1) & (size < 5 * size[i]) & (size >= size[i] * .9))
            around = [j for j in around if j != i and j not in self.lines]
            if around:  # Rather one of the same material than the label on it.
                found[min(around, key=lambda j: (self.material[j] != self.material[i], size[j]))].append(i)
                self.lines.add(i)
        return found

    def whole(self, pieces):
        """Each piece with its lining, as lists."""
        if not hasattr(self, "lining"):
            self.lining = self.linings()
        some = set(pieces)
        outer = {i: j for j, inner in self.lining.items() if j in some for i in inner}
        return [[j, *self.lining.get(j, ())] for j in pieces if j not in outer]

    def cloud(self, some):
        """Points all over some pieces, each with the way it faces, and the distance from one to the next. Large things need fewer."""
        step = float(np.clip((self.hi[some].max(0) - self.lo[some].min(0)).max() / 40, .03, .10))
        return spread(np.concatenate([self.points[i] for i in some]), step, True), step

    def around(self, some, lo, hi):
        """Points on the pieces `some`, but only inside a box."""
        t = np.concatenate([self.points[i] for i in some])
        t = t[((t.min(1) < hi) & (t.max(1) > lo)).all(1)]
        if not len(t):
            return np.zeros((0, 3))
        p = spread(t, STEP)
        return p[((p < hi) & (p > lo)).all(1)]


def _apart(p, tri):
    """The triangles of each part that hangs together."""
    _, same = np.unique(np.round(p, 3), axis=0, return_inverse=True)
    t = same.ravel()[tri]
    n = int(same.max()) + 1
    count, label = connected_components(coo_matrix((np.ones(2 * len(t)), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), (n, n)), False)
    if count == 1:
        return [tri]
    own = label[t[:, 0]]
    order = np.argsort(own, kind="stable")
    return np.split(tri[order], np.flatnonzero(np.diff(own[order])) + 1)


def spread(tri, step, facing=False):
    """Points no further apart than `step` on triangles, with all their corners. If wanted, also three numbers for the way that each faces."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    if facing:
        normal = np.cross(b - a, c - a)
        size = np.linalg.norm(normal, axis=1, keepdims=True)
        normal = normal / np.maximum(size, 1e-12)
    n = np.ceil(np.maximum.reduce([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - a, axis=1), np.linalg.norm(c - b, axis=1)]) / step).clip(1, 400).astype(int)
    out = []
    for k in np.unique(n):
        i, j = (g.ravel() for g in np.meshgrid(np.arange(k + 1), np.arange(k + 1)))
        keep = i + j <= k
        u, v = i[keep] / k, j[keep] / k
        some = n == k
        p = (a[some][:, None] * (1 - u - v)[:, None] + b[some][:, None] * u[:, None] + c[some][:, None] * v[:, None]).reshape(-1, 3)
        out.append(np.concatenate([p, np.repeat(normal[some], len(u), axis=0)], 1) if facing else p)
    return np.concatenate(out)


# ---------------------------------------------------------------- shapes without dents

class Hull:
    def __init__(self, cloud):
        """Around a cloud of points. Flat ones get a little thickness."""
        mid = cloud.mean(0)
        _, size, axes = np.linalg.svd((cloud - mid)[:: max(1, len(cloud) // 2000)], full_matrices=False)
        local = (cloud - mid) @ axes.T
        self.extent = np.sort(np.ptp(local, axis=0))[::-1]
        thin = [axes[i] * .012 for i in range(3) if np.ptp(local[:, i]) < .02]
        for t in thin:
            cloud = np.concatenate([cloud - t, cloud + t])
        corners = np.unique(np.argmax(cloud @ np.concatenate([DIRECTIONS, axes, -axes]).T, axis=0))
        q = np.round(cloud[corners], 3)
        hull = ConvexHull(q, qhull_options="QJ" if thin else "Qt")
        self.corners = q[hull.vertices]
        self.planes = hull.equations
        self.faces = q[hull.simplices]
        around = np.einsum("ij,ij->i", np.cross(self.faces[:, 1] - self.faces[:, 0], self.faces[:, 2] - self.faces[:, 0]), self.planes[:, :3]) < 0
        self.faces[around] = self.faces[around][:, ::-1]  # Now all are seen from outside.
        self.cuts = ()
        self.lo, self.hi = self.corners.min(0), self.corners.max(0)

    def depth(self, p):
        """About how far each point is outside, below 0 for inside."""
        return (p @ self.planes[:, :3].T + self.planes[:, 3]).max(1)

    def out(self, p):
        return self.depth(p).clip(0)


def dents(hull, step, cloud, tree, gap, solids):
    """Whether some points on a hull, `step` apart, hang in the air, too far in front of what is drawn for a mark on them to look right.

    Things are often drawn without the side that nobody sees, such as the back of a board. That is not a dent."""
    skin = spread(hull.faces, step, True) if step else np.concatenate([hull.faces.mean(1), hull.planes[:, :3]], 1)
    for axis, at in hull.cuts:  # What was cut goes on behind the cut.
        skin = skin[(abs(skin[:, axis] - at) > gap) | (abs(skin[:, 3 + axis]) < .95)]
    if not len(skin):
        return False
    far, which = tree.query(skin[:, :3], k=min(12, len(cloud)))
    some = far[:, 0] - gap / 2 > CLOSE
    if not some.any():
        return False
    skin, far, which = skin[some], far[some], which[some]
    way = skin[:, None, :3] - cloud[which, :3]
    front = (((way * cloud[which, 3:]).sum(2) > .2 * far) & (far < far[:, :1] + .01)).any(1)
    # Dents only count where somebody can get to them.
    free = outside(solids, skin[:, :3], HIDDEN + .02) > HIDDEN
    if (free & front).any():
        return True
    # The nearest thing faces away. Then this is a missing side if there is something behind it, and a hole if not.
    rest = skin[free & ~front]
    for q in rest[:: math.ceil(len(rest) / 24)] if len(rest) else ():
        way = cloud[:, :3] - q[:3]
        deep = way @ q[3:]
        if not ((deep < .02) & ((way * way).sum(1) - deep * deep < (gap + .02) ** 2)).any():
            return True
    return False


def shapes(cloud, step, solids, cuts=()):
    """Hulls that together follow a cloud of points."""
    if len(cloud) < 4:
        return []
    lo, hi = cloud[:, :3].min(0), cloud[:, :3].max(0)
    size = hi - lo
    solids = close_to(solids, lo, hi, .1)
    smallest = .1 if cuts else SMALL
    if np.linalg.norm(size) < smallest:
        return []
    try:
        hull = Hull(cloud[:, :3])
    except (QhullError, ValueError):
        return []
    if hull.extent[0] < smallest or hull.extent[1] < THIN:
        return []
    hull.cuts = cuts
    if len(cuts) > 9 or not dents(hull, max(.05, size.max() / 25), cloud, cKDTree(cloud[:, :3]), step, solids):
        return [hull]
    axis = int(np.argmax(size))
    if size[axis] < .2:
        return [hull]
    # Cut at the middle, or a little off it where that leaves the least of the dents.
    best = None
    for part in (.5, .38, .62):
        for i in {axis, int(np.argsort(size)[1])} if part == .5 else {axis}:
            if size[i] < .2:
                continue
            at = cloud[:, i].min() + size[i] * part
            halves = cloud[cloud[:, i] <= at + step / 2], cloud[cloud[:, i] >= at - step / 2]
            volume = sum(np.prod(np.ptp(h[:, :3], axis=0) + .02) for h in halves if len(h))
            if best is None or volume < best[0] * .97:
                best = volume, halves, (i, at)
    return [s for h in best[1] for s in shapes(h, step, solids, (*cuts, best[2]))]


def joined(hulls, cloud, step, solids):
    """Puts together what was cut up for nothing: two hulls become one wherever that still follows the cloud."""
    if len(hulls) < 2:
        return hulls
    tree, solids = cKDTree(cloud[:, :3]), Crowd(close_to(solids, cloud[:, :3].min(0), cloud[:, :3].max(0), .1))
    hulls, tried = dict(enumerate(hulls)), set()
    volume = lambda lo, hi: np.prod(hi - lo + .02)
    while True:
        ids = list(hulls)
        lo, hi = (np.array([getattr(hulls[i], k) for i in ids]) for k in ("lo", "hi"))
        pairs = []
        for n, i in enumerate(ids):
            for k in np.flatnonzero(((lo[n + 1:] < hi[n] + .03) & (hi[n + 1:] > lo[n] - .03)).all(1)) + n + 1:
                if (i, ids[k]) not in tried:
                    pairs.append((volume(np.minimum(lo[n], lo[k]), np.maximum(hi[n], hi[k])) - volume(lo[n], hi[n]) - volume(lo[k], hi[k]), i, ids[k]))
        some = False
        for _, a, b in sorted(pairs):
            if a not in hulls or b not in hulls:
                continue
            tried.add((a, b))
            try:
                both = Hull(np.concatenate([hulls[a].corners, hulls[b].corners]))
            except (QhullError, ValueError):
                continue
            both.cuts = tuple({c for c in hulls[a].cuts + hulls[b].cuts if both.lo[c[0]] > c[1] - step or both.hi[c[0]] < c[1] + step})
            # A rough look first, because most pairs do not fit together.
            if dents(both, 0, cloud, tree, step, solids) or dents(both, max(.05, np.ptp(both.corners, axis=0).max() / 25), cloud, tree, step, solids):
                continue
            del hulls[a], hulls[b]
            hulls[max(max(ids), max(hulls, default=0)) + 1] = both
            some = True
        if not some:
            return list(hulls.values())


def _call(i):
    return _job(i)


def at_once(job, many, chunk=4):
    """[job(0), job(1), ...], on all processors."""
    global _job
    _job = job  # The other processes are copies of this one, so they have it too.
    with multiprocessing.get_context("fork").Pool() as pool:
        return pool.map(_call, range(many), chunksize=chunk)


def all_shapes(drawn, jobs, solids):
    """shapes() of many groups of pieces at once."""
    solids = Crowd(solids)

    def job(i):
        began = time.time()
        cloud, step = drawn.cloud(jobs[i])
        made = joined(shapes(cloud, step, solids), cloud, step, solids)
        if time.time() - began > 2:
            tell("   slow:", drawn.material[jobs[i][0]], len(jobs[i]), "pieces", drawn.lo[jobs[i]].min(0).round(1), drawn.hi[jobs[i]].max(0).round(1), len(made), "shapes", round(time.time() - began, 1))
        return made
    return at_once(job, len(jobs))


def kind_of(mat, near):
    name = mat.split(":")[0]
    return MATERIAL.get(name) or near or "wood"


def solid(hull, material, part, see_through=False):
    """A hull as an entry of the map file. Like everything else it stands on the middle of its base."""
    foot = np.array([(hull.lo[0] + hull.hi[0]) / 2, hull.lo[1], (hull.lo[2] + hull.hi[2]) / 2])
    at = np.round(foot, 4)
    entry = dict(shape="hull", size=[round(float(v), 4) for v in hull.hi - hull.lo], at=[float(v) for v in at], turn=[0, 0, 0, 1], material=material, look="fitted", part=part,
                 corners=[round(float(v), 3) for c in hull.corners for v in c - at])
    if see_through:
        entry["seeThrough"] = True
    return entry


# ---------------------------------------------------------------- the two steps

def tell(*words):
    if VERBOSE:
        print(*words, round(time.time() - BEGAN, 1), "s", flush=True)


def fit(f, keep=(), quiet=False):
    """The solids of a finished map. `keep` are parts whose solid stays as it is."""
    layout = f.layout
    lo, hi = np.array(layout.lo, float) - 1, np.array(layout.hi, float) + 1
    drawn = Drawn(f.mesh, lo, hi)
    solids = [Solid(s) for s in layout.solids]
    land = [Land(t, ceiling) for _, t, ceiling in getattr(layout, "grounds", ())]

    # Solids with air in them.
    out = []

    def airy(i):
        """How much of a solid's surface has nothing drawn at it, and the pieces that are drawn for it."""
        s = solids[i]
        name = s.s.get("part")
        if s.s.get("seeThrough") or s.s["look"] in ("unseen", "water") or s.s["material"] == "water" or name in keep or name in ("ramp", "step"):
            return None
        if s.half.max() > LARGE / 2 or not name:  # Those without a part name are walls and floors, drawn as plain blocks.
            return None
        p, n = s.surface()
        inside = (p > lo + .9).all(1) & (p < hi - .9).all(1)
        p, n = p[inside], n[inside]
        others = [o for o in solids + land if o is not s and (o.lo < s.hi + .1).all() and (o.hi > s.lo - .1).all()]
        if len(p):
            p = p[outside(others, p + n * .03, .05) > .001]
        if not len(p):
            return None
        near = np.flatnonzero((drawn.lo < s.hi + .3).all(1) & (drawn.hi > s.lo - .3).all(1))
        there = drawn.around(near, s.lo - .3, s.hi + .3) if len(near) else ()
        air = cKDTree(there).query(p, distance_upper_bound=.3)[0] if len(there) else np.full(len(p), 9.)
        share = float((air > LOOSE + STEP / 2).mean())
        if share < (.02 if s.half.max() <= 4 else .05):
            return None
        # What is drawn for it: whatever lies mostly within it.
        return share, [i for i in near if (s.out(drawn.points[i].reshape(-1, 3)) < .12).mean() > .6 and np.prod(np.maximum(drawn.hi[i] - drawn.lo[i], .02)) <= np.prod(2 * s.half + .3)]
    given_up = [(s, *found) for s, found in zip(solids, at_once(airy, len(solids))) if found]
    gone = {id(s) for s, _, _ in given_up}
    tell(len(drawn.points), "pieces.", len(given_up), "solids do not match,", sum(len(o) for *_, o in given_up), "pieces in them")
    for s, share, own in given_up:
        tell("  ", s.s.get("part"), s.s["look"], [round(float(v), 1) for v in s.s["size"]], round(share, 2), len(own))
    left = [s for s in solids if id(s) not in gone] + land
    done, taken = [], set()  # Something drawn within several solids, such as all that is under one stair, is made once.
    for s, share, own in given_up:
        done.append((s, share, drawn.whole([i for i in own if i not in taken])))
        taken.update(own)
    given_up = done
    done = iter(all_shapes(drawn, [group for _, _, own in given_up for group in own], left))
    for s, share, own in given_up:
        made = [(h, drawn.material[group[0]]) for group in own for h in next(done)]
        made = _without_hidden([h for h, _ in made], dict((id(h), m) for h, m in made))
        if land and s.s.get("part") in UNDER_LAND:
            s.new = [solid(h, kind_of(m, s.s["material"]), s.s["part"]) for h, m in made]
            s.stays = [{**s.s, "seeThrough": True}]
            continue
        if not made:  # Then the next step finds what is there instead.
            out.append(("nothing drawn in it", s, share, 0))
            s.new = []
            continue
        new = [solid(h, kind_of(m, s.s["material"]), s.s.get("part") or "") for h, m in made]
        core = _core(s, [h for h, _ in made])
        out.append(("follows its drawing", s, share, len(new)))
        tell("  ", s.s.get("part"), "now", len(new), "core" if core else "")
        s.new = new + ([core] if core else [])

    # Drawn things that stick out.
    everything = Crowd([s for s in solids if id(s) not in gone] + [_Fitted(e) for s, _, _ in given_up for e in getattr(s, "new", [s.s])] + land)
    sizes = drawn.hi - drawn.lo
    order = np.sort(sizes, axis=1)
    maybe = np.flatnonzero(order[:, 2] > .05)

    def sticks_out(k):
        some = maybe[k::200]
        rough = [np.unique(np.round(spread(drawn.points[i], .3), 3), axis=0) for i in some]
        far = outside(everything, np.concatenate(rough), OUT + .05)
        return np.maximum.reduceat(far, np.r_[0, np.cumsum([len(r) for r in rough])[:-1]])
    worst = np.zeros(len(maybe))
    for k, w in enumerate(at_once(sticks_out, min(200, len(maybe)))):
        worst[k::200] = w
    sticks = maybe[worst > OUT]
    if land:
        def is_land(i):  # Or the hills far around it.
            return order[i, 2] > 40 or order[i, 2] >= 2 and drawn.material[i].split(":")[0] in GROUND and np.median(outside(land, spread(drawn.points[i], .3), 1.)) < .5
        sticks = sticks[[not is_land(i) for i in sticks]]
    tell(len(sticks), "pieces stick out")
    crowds = defaultdict(list)
    for i, *lining in drawn.whole(list(sticks)):
        if order[i, 2] < 1.0:  # Small ones that lie together, such as roof tiles, may make one shape.
            mid = (drawn.lo[i] + drawn.hi[i]) / 2
            crowds[drawn.material[i], *(int(v) for v in mid // 1.6)] += [i, *lining]
        else:
            crowds[drawn.material[i], i] += [i, *lining]
    extra = [(h, mat) for (mat, *_), hulls in zip(crowds, all_shapes(drawn, list(crowds.values()), everything)) for h in hulls]
    tell(len(extra), "shapes for them in", len(crowds), "groups")
    needed = at_once(lambda i: (outside(everything, spread(extra[i][0].faces, .25), OUT + .05) > OUT * .8).any(), len(extra), 32)
    extra = [e for e, yes in zip(extra, needed) if yes]
    extra = _without_hidden([h for h, _ in extra], dict((id(h), m) for h, m in extra))
    tell(len(extra), "of them needed")
    # Nothing new may hang over a stair or across a doorway and catch somebody's head. Whoever looks at that place finds a drawing to put right.
    stairs, doors = [s for s in solids if s.s.get("part") == "ramp"], _doorways(layout)
    blocks = [any(_hangs_over(h, s) for s in close_to(stairs, h.lo - (0, HEADROOM, 0), h.hi, 0)) or any(_crosses(h, *d) for d in doors) for h, _ in extra]
    for (h, m), yes in zip(extra, blocks):
        if yes and not quiet and np.ptp(h.corners, axis=0).max() > .5:
            print(f"  {m} is in the way of a stair or a door at {[round(float(v), 1) for v in (h.lo + h.hi) / 2]} and stays as air")
    extra = [e for e, yes in zip(extra, blocks) if not yes]
    found = []
    for s in solids:
        found += getattr(s, "new", [s.s]) + getattr(s, "stays", [])
    found += [solid(h, kind_of(m, None), "drawn " + m) for h, m in extra]
    if not quiet:
        print(f"{layout.id}: {len(solids)} solids in the layout, {len(given_up)} of them did not match what is drawn. {len(extra)} new ones for what sticks out. {len(found)} in all, "
              f"{sum(len(s.get('corners', ())) for s in found) // 3:,} corners")
    fit.report = out
    return found


class _Fitted(Solid):
    """A solid that this file made, for the question how far something is outside of it."""

    def __init__(self, s):
        super().__init__(s)
        if s["shape"] == "hull":
            hull = ConvexHull(np.array(s["corners"]).reshape(-1, 3) + s["at"], qhull_options="QJ")
            self.planes = hull.equations
            self.out = lambda p: (p @ self.planes[:, :3].T + self.planes[:, 3]).max(1).clip(0)


def _hangs_over(hull, way):
    """Whether a hull is in the way of somebody who walks on a ramp. What lies on it is not, such as treads."""
    p = (spread(hull.faces, .15) - way.mid) @ way.turn  # The ramp is flat there, and up is nearly up.
    p = p[(abs(p[:, 0]) < min(way.half[0] - .1, .6)) & (abs(p[:, 2]) < way.half[2])]
    return bool(((p[:, 1] > way.half[1] + .35) & (p[:, 1] < way.half[1] + HEADROOM)).any())


def _doorways(layout):
    """The part of every doorway that has to stay free, as two corners."""
    found = [(np.array(a, float), np.array(b, float)) for a, b in layout.ways]
    for o in layout.openings:
        if o["head"] - o["sill"] > 1.6:
            a, b = np.array((o["along"] - o["width"] / 2, o["sill"], o["across"] - o["thick"] / 2)), np.array((o["along"] + o["width"] / 2, o["head"], o["across"] + o["thick"] / 2))
            found.append((a, b) if o["axis"] == "x" else (a[::-1], b[::-1]))
    free = []
    for a, b in found:
        side = 0 if b[0] - a[0] > b[2] - a[2] else 2
        a, b = a.copy(), b.copy()
        a[side] += .3
        b[side] -= .3
        a[1], b[1] = a[1] + .35, min(b[1] - .1, a[1] + 1.8)
        free.append((a, b))
    return free


def _crosses(hull, lo, hi):
    if (hull.hi < lo).any() or (hull.lo > hi).any():
        return False
    p = spread(hull.faces, .15)
    return bool(((p > lo) & (p < hi)).all(1).any())


def _without_hidden(hulls, material):
    """Leaves out hulls that lie within another one."""
    if not hulls:
        return []
    hulls = Crowd(sorted(hulls, key=lambda h: -np.prod(h.hi - h.lo)))
    kept = np.zeros(len(hulls), bool)
    for i, h in enumerate(hulls):
        around = np.flatnonzero(kept[:i] & ((hulls.lo[:i] < h.lo + .03) & (hulls.hi[:i] > h.hi - .03)).all(1))
        kept[i] = not any(hulls[k].out(h.corners).max() < .02 for k in around)
    return [(h, material[id(h)]) for h, k in zip(hulls, kept) if k]


def _core(s, hulls):
    """The largest box that fits into the new shapes, so that a thing put together from boards is not hollow, and still hides what is behind it."""
    if s.s["shape"] != "box":
        return None
    hulls = Crowd(hulls)
    lo, hi = -s.half + .05, s.half - .05

    def covered(axis, at, way):
        """Whether one side of the box lies in the new shapes, or behind them."""
        a, b = [k for k in range(3) if k != axis]
        u, v = (g.ravel() for g in np.meshgrid(*(np.linspace(lo[k], hi[k], max(3, math.ceil((hi[k] - lo[k]) / .15))) for k in (a, b))))
        q = np.zeros((len(u), 3))
        q[:, a], q[:, b], q[:, axis] = u, v, at
        open_ones = q
        for out in np.arange(0, s.half[axis] + .1 - way * at, .04):
            open_ones = open_ones[outside(hulls, (open_ones + np.eye(3)[axis] * out * way) @ s.turn.T + s.mid, .05) > .02]
            if len(open_ones) < .01 * len(q):
                return True
        return False
    for _ in range(3):  # Each side goes inwards until it is covered. That may help the others, which are shorter then.
        before = lo.copy(), hi.copy()
        for axis in range(3):
            for side in (lo, hi):
                start, way = side[axis], 1 if side is lo else -1
                for step in np.arange(0, hi[axis] - lo[axis], .04):
                    side[axis] = start + way * step
                    if covered(axis, side[axis], -way):
                        break
                else:
                    side[axis] = start
        if (before[0] == lo).all() and (before[1] == hi).all():
            break
    if (hi - lo).min() < .06 or not all(covered(axis, side[axis], way) for axis in range(3) for side, way in ((lo, -1), (hi, 1))):
        return None
    base = s.mid + s.turn @ np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
    return {**s.s, "size": [round(float(v), 4) for v in hi - lo], "at": [round(float(v), 4) for v in base]}
