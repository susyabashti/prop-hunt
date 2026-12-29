"""The land of Frozen Layover: snow, rock and ice over the uneven ground of the layout, its caves, and the mountains around.

The ground is the very surface that people walk on. Only where nobody can walk, on steep rock and ice, does it get a
rough shape of its own. Where two materials meet, the border wanders instead of following the squares of the layout.
"""
import math
from types import SimpleNamespace

import numpy as np
from scipy.ndimage import binary_dilation, gaussian_filter, label, map_coordinates
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from mesh import metres, rot_x, rot_y, rot_z
from parts import SPRIGS, unit_rows
from terrain import hollow

TAU = 2 * math.pi
FINE = 5                       # Parts that a side of a square is cut into, where the surface is rough or changes.
LOOKS = dict(s="snow", r="gneiss", i="riverice", b="blueice", g="trodden")
ROUGH = dict(r=.17, b=.10)     # How far steep rock and carved ice stand out or in, in metres.


def lumps(p, size, seed, octaves=3):
    """Soft noise between about -1 and 1 at points in space."""
    r, out, amp = np.random.default_rng(seed), np.zeros(p.shape[:-1]), 1.0
    for o in range(octaves):
        for _ in range(4):
            way = r.normal(size=3)
            way /= np.linalg.norm(way)
            f = TAU / (size * r.uniform(.7, 1.5))
            out += amp * np.sin(p @ way * f + r.uniform(0, TAU) + 1.3 * np.sin(p @ np.roll(way, 1) * f * .6 + r.uniform(0, TAU)))
        size, amp = size / 2.1, amp * .55
    return out / 4


def spread(a):
    """Corner values, straight between the corners, on the fine grid."""
    j, i = (np.arange((n - 1) * FINE + 1) / FINE for n in a.shape[:2])
    j0, i0 = np.minimum(j.astype(int), a.shape[0] - 2), np.minimum(i.astype(int), a.shape[1] - 2)
    v, u = (j - j0)[:, None], (i - i0)[None]
    if a.ndim == 3:
        v, u = v[..., None], u[..., None]
    q = lambda dj, di: a[np.ix_(j0 + dj, i0 + di)]
    return (q(0, 0) * (1 - u) + q(0, 1) * u) * (1 - v) + (q(1, 0) * (1 - u) + q(1, 1) * u) * v


def heights(y):
    """Heights on the fine grid, on the same two triangles in each square that the game walks on (see `Terrain.at`)."""
    j, i = (np.arange((n - 1) * FINE + 1) / FINE for n in y.shape)
    j0, i0 = np.minimum(j.astype(int), y.shape[0] - 2), np.minimum(i.astype(int), y.shape[1] - 2)
    v, u = np.broadcast_arrays((j - j0)[:, None], (i - i0)[None])
    a, b, d, e = (y[np.ix_(j0 + dj, i0 + di)] for dj, di in ((0, 0), (0, 1), (1, 0), (1, 1)))
    one = np.where(v >= u, a + (d - a) * v + (e - d) * u, a + (b - a) * u + (e - b) * v)
    two = np.where(u + v <= 1, a + (b - a) * u + (d - a) * v, e + (d - e) * (1 - u) + (b - e) * (1 - v))
    return np.where(np.abs(a - e) <= np.abs(b - d), one, two), np.abs(a - e) <= np.abs(b - d)


def split(flat, N, tri, score):
    """Gives each triangle the material that leads at its corners. `score` has a number for each corner and material."""
    # One that two materials share is cut where one takes over from the other, so that the border is a soft line.
    best = score.argmax(1)[tri]
    alone = np.where(best[:, 0] == best[:, 1], 2, np.where(best[:, 0] == best[:, 2], 1, 0))
    mixed = (best != best[:, :1]).any(1)
    old = np.take_along_axis(tri, (alone[:, None] + np.arange(3)) % 3, 1)[mixed]                   # The odd corner first.
    one, two = score[old[:, 0]].argmax(1), score[old[:, 1]].argmax(1)
    row = np.arange(len(old))
    ahead = lambda c: score[old[:, c]][row, one] - score[old[:, c]][row, two]
    ends = []
    for c in (1, 2):
        d0, d1 = ahead(0), ahead(c)
        t = np.clip(d0 / np.maximum(d0 - d1, 1e-9), .04, .96)[:, None]
        ends.append((flat[old[:, 0]] * (1 - t) + flat[old[:, c]] * t, unit_rows(N[old[:, 0]] * (1 - t) + N[old[:, c]] * t)))
    Q, R = len(flat) + row, len(flat) + len(old) + row
    flat, N = np.concatenate([flat, ends[0][0], ends[1][0]]), np.concatenate([N, ends[0][1], ends[1][1]])
    tri = np.concatenate([tri[~mixed], np.stack([old[:, 0], Q, R], 1), np.stack([Q, old[:, 1], old[:, 2]], 1), np.stack([Q, old[:, 2], R], 1)])
    which = np.concatenate([best[~mixed][:, 0], one, two, two])
    return flat, N, tri, which


def ground(k, land, ceiling, seed, looks=LOOKS):
    cover = land.cover
    letters = [c for c in LOOKS if (cover == c).any()]
    there = cover != " "
    pad = np.pad(cover, 1, constant_values=" ")
    around = np.stack([pad[1:, 1:], pad[1:, :-1], pad[:-1, 1:], pad[:-1, :-1]])           # The four squares at each corner.
    share = np.stack([(around == c).mean(0) for c in letters], -1)
    whole = (around != " ").all(0)
    # Squares that need the fine grid: rough ones, and those where two materials meet.
    kinds = share > 0
    many = kinds.sum(-1) > 1
    rough_corner = sum((share[..., i] > 0) for i, c in enumerate(letters) if c in ROUGH) > 0 if any(c in ROUGH for c in letters) else np.zeros_like(many)
    corner = many | rough_corner
    fine = there & (corner[:-1, :-1] | corner[:-1, 1:] | corner[1:, :-1] | corner[1:, 1:])
    if getattr(land, "spines", None):
        fine = there                                                                       # All of it bends, and large squares beside small ones would leave cracks.

    y, diagonal = heights(land.y)
    step = land.cell / FINE
    x, z = np.meshgrid(land.lo[0] + np.arange(y.shape[1]) * step, land.lo[1] + np.arange(y.shape[0]) * step)
    shape = spread(land.y)
    if getattr(land, "spines", None):                                                      # A cave is round, not a row of squares.
        t, *exact = hollow(SimpleNamespace(x=x, z=z), land.spines)
        more = exact[ceiling] - heights(hollow(land, land.spines)[1 + ceiling])[0]
        if not ceiling:
            more *= np.clip((t - .7) / .15, 0, 1)                                          # People walk on the middle of it.
        y, shape = y + more, shape + more
    gz, gx = np.gradient(shape, step)
    n = unit_rows(np.stack([-gx, np.ones_like(gx), -gz], -1).reshape(-1, 3)).reshape(*gx.shape, 3)
    P = np.stack([x, y, z], -1)
    # Rough shapes, which fade out before whatever people walk on, and at the rims of holes.
    w = spread(share)
    hold = spread(whole.astype("f8")) > .999
    for i, c in enumerate(letters):
        if c in ROUGH:
            strong = np.clip((w[..., i] - .55) / .4, 0, 1) * hold * np.clip((.80 - n[..., 1] * (not ceiling)) / .2, 0, 1)
            if getattr(land, "spines", None):                                              # Where ceiling and floor meet neither may break through the other.
                strong = strong * np.clip((.97 - t) / .22, 0, 1)
            if c == "r":                                                                   # Broken ledges, larger on the high walls at the rim.
                q = P * (1, 1.5, 1)
                shape = np.abs(lumps(q, 1.9, seed)) * 1.5 - .75 + .45 * lumps(q, .5, seed + 1, 2) + np.clip(P[..., 1] - 4.2, 0, 1.5) * (.9 * np.abs(lumps(q, 4.2, seed + 5, 2)) - .35)
            else:                                                                          # Scallops: hollows with sharp rims between them.
                shape = .5 - np.abs(lumps(P, 1.3, seed + 2, 2)) * 1.1 + .25 * lumps(P, .45, seed + 3, 1)
            P = P + n * (shape * strong * ROUGH[c])[..., None] * (-1 if ceiling else 1)
    # Which material each fine triangle has.
    wander = np.stack([lumps(P, 1.1, seed + 20 + i, 3) for i in range(len(letters))], -1)
    score = w + (.22 * wander + .0) * (w > 0) - 9 * (w <= 0)

    rows, cols = y.shape
    index = np.arange(rows * cols).reshape(rows, cols)
    side = lambda a: np.repeat(np.repeat(a, FINE, 0), FINE, 1)
    use = side(fine)
    a, b, d, e = index[:-1, :-1], index[:-1, 1:], index[1:, :-1], index[1:, 1:]
    dia = diagonal[:-1, :-1]
    first = np.where(dia[..., None], np.stack([a, d, e], -1), np.stack([a, d, b], -1))
    second = np.where(dia[..., None], np.stack([a, e, b], -1), np.stack([b, d, e], -1))
    tri = np.concatenate([first[use], second[use]])
    # The other squares are two triangles each.
    big = np.argwhere(there & ~fine)
    J, I = big[:, 0] * FINE, big[:, 1] * FINE
    A, B, D, E = index[J, I], index[J, I + FINE], index[J + FINE, I], index[J + FINE, I + FINE]
    dia = (np.abs(land.y[:-1, :-1] - land.y[1:, 1:]) <= np.abs(land.y[:-1, 1:] - land.y[1:, :-1]))[big[:, 0], big[:, 1]][:, None]
    tri = np.concatenate([tri, np.where(dia, np.stack([A, D, E], -1), np.stack([A, D, B], -1)), np.where(dia, np.stack([A, E, B], -1), np.stack([B, D, E], -1))])
    flat = P.reshape(-1, 3)
    cross = np.cross(flat[tri[:, 1]] - flat[tri[:, 0]], flat[tri[:, 2]] - flat[tri[:, 0]])
    N = np.zeros_like(flat)
    for c in range(3):
        np.add.at(N, tri[:, c], cross)
    N = unit_rows(np.where(np.linalg.norm(N, axis=1, keepdims=True) > 1e-12, N, (0, 1, 0)))
    score = score.reshape(-1, len(letters)).copy()
    if not ceiling and "g" in letters:                                                         # Nobody leaves footprints on a wall.
        score[:, letters.index("g")] -= np.clip(.93 - N[:, 1], 0, .5) * 9
    # Snow lies where it is flat enough, and the wind has plastered it onto parts of the rock. Elsewhere the rock is bare.
    if not ceiling and "s" in letters and "r" in letters:
        plaster = np.clip(lumps(flat * (1, 1.5, 1), 3.4, seed + 41, 3) - .30, 0, .5) * 1.3
        plaster += np.clip(flat[:, 1] - 3.5, 0, 2.5) * .10 * (1 + np.clip(lumps(flat * (1, 2.2, 1), 5.5, seed + 43, 3), -1, 1))  # More of it high up.
        lying = N[:, 1] + .09 * lumps(flat, .7, seed + 40, 3) + plaster - .70
        S, B = letters.index("s"), letters.index("r")
        for _ in range(4):                                                                 # Not each bump by itself, or the snow gets a ragged edge.
            mean, times = np.zeros(len(flat)), np.full(len(flat), 1e-9)
            for c in range(3):
                np.add.at(mean, tri[:, c], lying[tri].mean(1))
                np.add.at(times, tri[:, c], 1)
            lying = np.where(times > .5, mean / times, lying)
        lying += np.clip(.5 - w[..., B].reshape(-1), 0, .5) * 2.4                          # Snow wins where the layout has little or no rock.
        both = np.maximum(score[:, S], score[:, B])
        score[:, S], score[:, B] = both + np.minimum(lying, 0) * 4, both - np.maximum(lying, 0) * 4
        # Small patches look like scraps of paper on a wall, so each of them goes to what is around it.
        for mine, other, least in ((S, B, 3.0), (B, S, 4.0 if getattr(land, "spines", None) else .5)):
            on = score.argmax(1) == mine
            inner = tri[on[tri].all(1)]
            _, patch = connected_components(coo_matrix((np.ones(len(inner) * 2), (inner[:, :2].T.ravel(), inner[:, 1:].T.ravel())), (len(flat),) * 2), False)
            area = np.zeros(patch.max() + 1)
            np.add.at(area, patch[inner[:, 0]], np.linalg.norm(np.cross(flat[inner[:, 1]] - flat[inner[:, 0]], flat[inner[:, 2]] - flat[inner[:, 0]]), axis=1) / 2)
            small = on & (area[patch] < least) & (w[..., B].reshape(-1) > 0)
            score[small, mine] = score[small, other] - .05
        # On a wall it has some thickness.
        thick = np.clip((score[:, S] - score[:, B]) * .12, 0, .07) * np.clip((.62 - N[:, 1]) / .2, 0, 1) * hold.reshape(-1)
        flat = flat + N * thick[:, None]
    flat, N, tri, which = split(flat, N, tri, score)
    if ceiling:
        N, tri = -N, tri[:, ::-1]
    # The picture lies on along the way the whole slope faces, not each bump of it. So it breaks in few places.
    mid, wide = flat[tri].mean(1), .75
    low = mid.min(0) - 3 * wide
    cell = np.floor((mid - low) / wide).astype(int)
    field = np.zeros((*(cell.max(0) + 4), 3))
    np.add.at(field, tuple(cell.T), np.cross(flat[tri[:, 1]] - flat[tri[:, 0]], flat[tri[:, 2]] - flat[tri[:, 0]]))
    field = np.stack([gaussian_filter(field[..., c], 1.7) for c in range(3)], -1)
    at = ((mid - low) / wide - .5).T
    slope = unit_rows(np.stack([map_coordinates(field[..., c], at, order=1, mode="nearest") for c in range(3)], 1) + 1e-12)
    facing = np.abs(slope)
    facing[:, 1] = facing[:, 1] * .7 + np.abs(N[tri].mean(1)[:, 1]) * .3
    ways = np.array([(1, 0, 0), (0, 1, 0), (0, 0, 1), (.7071, 0, .7071), (.7071, 0, -.7071)])       # Along x, y and z, and between x and z.
    flatly = np.abs(slope @ ways.T)
    flatly[:, 1] = -1
    axis = np.where(facing[:, 1] > .62, 1, flatly.argmax(1))
    # Where that would smear it into streaks, as round a corner or in a narrow gorge, the ground close by decides.
    crossed = np.cross(flat[tri[:, 1]] - flat[tri[:, 0]], flat[tri[:, 2]] - flat[tri[:, 0]])
    true = np.abs(unit_rows(crossed + 1e-15) @ ways.T)                                     # 1 where a triangle faces that way, 0 where it would be smeared.
    size = np.linalg.norm(crossed, axis=1)
    near = crossed
    for _ in range(4):
        mean = np.zeros_like(flat)
        for c in range(3):
            np.add.at(mean, tri[:, c], near)
        near = unit_rows(mean[tri].mean(1) + 1e-15) * size[:, None]
    near = np.abs(unit_rows(near + 1e-15) @ ways.T)
    axis = np.where(near[np.arange(len(tri)), axis] < .70, near.argmax(1), axis)
    for _ in range(6):                                                                     # Neighbours agree, or the borders would be ragged.
        votes = np.zeros((len(flat), len(ways)))
        for c in range(3):
            np.add.at(votes, (tri[:, c], axis), size)
        axis = (votes[tri].sum(1) * (.25 + np.clip(true - .35, 0, .5))).argmax(1)
    square = np.stack([np.floor((flat[tri].mean(1)[:, c] + 60) / 8) for c in (0, 2)], -1).astype(int)
    group = which * 1000000 + axis * 100000 + square[:, 0] * 100 + square[:, 1]
    for g in np.unique(group):
        mine = tri[group == g]
        ids, back = np.unique(mine, return_inverse=True)
        p, ax, mat = flat[ids], g % 1000000 // 100000, looks[letters[g // 1000000]]
        size = metres(mat)
        u, v = (p[:, 0], p[:, 2]) if ax == 1 else (p @ np.cross(ways[ax], (0, 1, 0)), -p[:, 1])
        k.mesh.put(mat, p, N[ids], np.stack([u, v], 1) / size, back.reshape(-1, 3))


def lands(f):
    k = f.maker("land")
    for i, (name, land, ceiling) in enumerate(f.layout.grounds):
        ground(k, land, ceiling, 11 + i * 50)


# ---------------------------------------------------------------- pieces of ice, rock and snow


def lump(k, at, half, mat, seed=0, sides=14, rows=9, rough=.16, square=.55, foot=None, flat=.0):
    """A boulder, a block of ice or a heap of snow, as one closed skin. `square` near 0 is a box and 1 is an egg."""
    a, half = np.asarray(at, "f8"), np.asarray(half, "f8")
    t, s = np.meshgrid(np.linspace(-math.pi / 2, math.pi / 2, rows), np.linspace(0, TAU, sides + 1), indexing="ij")
    e = lambda c: np.sign(c) * np.abs(c) ** square
    d = np.stack([e(np.cos(t)) * e(np.cos(s)), e(np.sin(t)), -e(np.cos(t)) * e(np.sin(s))], -1)
    p = d * half
    r = 1 + rough * lumps(p + a * 1.7, max(half) * 1.1, 70 + seed, 3)
    r[:, -1] = r[:, 0]
    p = p * r[..., None]
    if foot is not None:                                                                   # Nothing is drawn below its foot.
        p[..., 1] = np.maximum(p[..., 1], foot - a[1])
    size = metres(mat)
    round_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[rows // 2], axis=0), axis=1))])
    uv = np.stack([np.broadcast_to(round_ / size, p.shape[:2]), -(p[..., 1] + a[1]) / size], -1)
    top = np.abs(np.sin(t)) > .85
    uv[top] = (np.stack([p[..., 0], p[..., 2]], -1) / size)[top]
    k.grid(p + a, mat, uv, closed_u=True)


def boulder(k, w, h, d, s):
    q = k.r
    half = np.array([w, h + .1, d]) / 2
    lump(k, (0, h / 2 - .05, 0), half * 1.06, "gneiss", q.integers(99), 18, 11, .10, .42)
    cap(k, w * .92, d * .92, h - .02, .16)


def cap(k, w, d, y, deep, mat="snow", round_=.5):
    """Snow that lies on something: thick in the middle, rounded off at its rim, and a little beyond the edge."""
    n = 16
    a = np.linspace(0, TAU, n * 2 + 1)
    e = lambda c: np.sign(c) * np.abs(c) ** round_
    rim = 1 + .05 * np.sin(a * 3 + k.r.uniform(0, 6)) + .04 * np.sin(a * 5 + k.r.uniform(0, 6))
    rows = []
    for share, high in ((1.0, -.35), (1.05, .10), (1.0, .55), (.86, .88), (.5, 1.0), (.0, 1.04)):
        rows.append(np.stack([e(np.cos(a)) * w / 2 * rim * share, 0 * a + y + deep * high, -e(np.sin(a)) * d / 2 * rim * share], 1))
    P = np.array(rows)
    k.grid(P, mat, P[..., [0, 2]] / metres(mat) + k.r.uniform(0, 1, 2), closed_u=True)


def snow_strip(k, a, b, wide, deep, up=(0, 1, 0), mat="snow"):
    """Snow along a ledge, a rail or a beam, from a to b."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    way = b - a
    long = np.linalg.norm(way)
    way, up = way / long, np.asarray(up, "f8")
    side = np.cross(way, up)
    side /= np.linalg.norm(side)
    n = max(3, round(long / .35))
    t = np.linspace(0, 1, n + 1)
    fat = 1 + .28 * np.sin(t * long * 2.3 + k.r.uniform(0, 6)) * .6 + k.r.uniform(-.18, .18, n + 1)
    fat[[0, -1]] *= .55
    c = np.linspace(0, math.pi, 7)
    P = np.stack([a + way * (long * u) + side * (np.cos(c) * wide / 2)[:, None] + up * (np.sin(c) * deep * q)[:, None] for u, q in zip(t, fat)])
    uv = np.stack([np.broadcast_to((t * long)[:, None], P.shape[:2]), np.broadcast_to(np.linspace(0, wide + deep, 7), P.shape[:2])], -1) / metres(mat)
    k.grid(P, mat, uv, flip=np.dot(np.cross(P[0, 3] - P[0, 2], P[1, 2] - P[0, 2]), up) < 0)
    for end, s in ((0, -1), (-1, 1)):
        k.face(P[end], mat, normal=way * s)


def icicles(k, a, b, longest=.5, every=.13, mat="blueice"):
    """A row of them, hanging from the line from a to b. Long ones stand apart, with small ones between."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    long = np.linalg.norm(b - a)
    n = max(1, round(long / every))
    for i in range(n):
        if k.r.random() < .22:
            continue
        p = a + (b - a) * min(1, max(0, (i + k.r.uniform(.2, .8)) / n))
        h = longest * k.r.uniform(.18, 1) ** 1.8 + .05
        r = .011 + h * .030
        k.lathe([(0, -h), (r * .30, -h * .72), (r * .62, -h * .40), (r, -h * .08), (r * 1.25, .02)], mat, p, 6)


def ice_block(k, w, h, d, s):
    lump(k, (0, h / 2 - .05, 0), np.array([w, h + .1, d]) / 2 * 1.05, "blueice", k.r.integers(99), 16, 10, .07, .34)
    cap(k, w * .86, d * .86, h - .03, .09)


def snow_heap(k, w, h, d, mat="snow"):
    lump(k, (0, 0, 0), (w / 2, h, d / 2), mat, k.r.integers(99), 18, 9, .10, .9)


# ---------------------------------------------------------------- caves


def net(d, lo, step):
    """The surface where a field of numbers on a grid goes through 0, above 0 inside, as points and triangles (a surface net)."""
    solid = d > 0
    c = [solid[i:solid.shape[0] - 1 + i, j:solid.shape[1] - 1 + j, m:solid.shape[2] - 1 + m] for i in (0, 1) for j in (0, 1) for m in (0, 1)]
    n = sum(q.astype(int) for q in c)
    cells = np.argwhere((n > 0) & (n < 8))
    number = np.full(n.shape, -1)
    number[tuple(cells.T)] = np.arange(len(cells))
    total, count = np.zeros((len(cells), 3)), np.zeros(len(cells))
    corner = np.array([(i, j, m) for i in (0, 1) for j in (0, 1) for m in (0, 1)])
    for p in range(8):
        for ax in range(3):
            if corner[p][ax]:
                continue
            q = corner[p] + np.eye(3, dtype=int)[ax]
            u, v = d[tuple((cells + corner[p]).T)], d[tuple((cells + q).T)]
            on = (u > 0) != (v > 0)
            total[on] += corner[p] + np.eye(3)[ax] * (u / np.where(on, u - v, 1))[:, None][on]
            count[on] += 1
    points = lo + (cells + total / count[:, None]) * step
    tri = []
    for ax in range(3):
        o1, o2 = (ax + 1) % 3, (ax + 2) % 3
        e1, e2 = np.eye(3, dtype=int)[o1], np.eye(3, dtype=int)[o2]
        a, b = np.moveaxis(solid, ax, 0)[:-1], np.moveaxis(solid, ax, 0)[1:]
        edge = np.moveaxis(a != b, 0, ax)
        at = np.argwhere(edge)
        at = at[(at[:, o1] > 0) & (at[:, o2] > 0) & (at[:, o1] < n.shape[o1]) & (at[:, o2] < n.shape[o2])]
        quad = np.stack([number[tuple((at - x).T)] for x in (e1 + e2, e2, 0 * e1, e1)], 1)
        out = solid[tuple(at.T)]                                                          # Its inside is on the lower side, so it faces up the axis.
        quad = np.where(out[:, None], quad, quad[:, ::-1])
        tri += [quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]]
    return points, np.concatenate(tri)


def lintels(f):
    """The rock, ice or snow around the mouth of each cave: whatever lies below the land and is not the passage, as one rounded piece."""
    land, step = f.layout.land, .15
    boxes = [s for s in f.solids if s.get("part") == "lintel" and min(s["size"][0], s["size"][2]) > .2]       # The narrow ones only close gaps that nobody sees.
    done = 0
    for name, floor, ceiling in f.layout.grounds:
        if ceiling or name == "land":
            continue
        mouth = (land.cover == " ") & (floor.cover != " ")
        spots, n = label(binary_dilation(mouth, iterations=1), np.ones((3, 3)))
        for i in range(1, n + 1):
            js, is_ = np.where((spots == i) & mouth)
            if not len(js):
                continue
            done += 1
            k = f.maker(f"mouth{done}")
            near = binary_dilation((spots == i) & mouth, np.ones((3, 3)))
            x0, z0 = land.lo[0] + (is_.min() - 1.6) * land.cell, land.lo[1] + (js.min() - 1.6) * land.cell
            x1, z1 = land.lo[0] + (is_.max() + 2.6) * land.cell, land.lo[1] + (js.max() + 2.6) * land.cell
            here = [s for s in boxes if x0 < s["at"][0] < x1 and z0 < s["at"][2] < z1]
            xs, zs = np.arange(x0, x1, step), np.arange(z0, z1, step)
            X, Z = np.meshgrid(xs, zs, indexing="ij")
            t, low, top, _ = hollow(SimpleNamespace(x=X, z=Z), floor.spines)
            top = np.where(t < 1, top, low)
            surface = map_coordinates(land.y, [(Z - land.lo[1]) / land.cell, (X - land.lo[0]) / land.cell], order=1, mode="nearest")
            y0 = low.min() - .6
            y1 = max([s["at"][1] + s["size"][1] for s in here] + [surface.min() + 1]) + .5
            ys = np.arange(y0, y1, step)
            X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
            up = lambda a: a[:, None, :]
            solid = np.minimum(up(surface) - .05 - Y, .4)
            for s in here:
                (w, h, d), (x, y, z) = s["size"], s["at"]
                solid = np.maximum(solid, np.minimum.reduce([w / 2 + .06 - np.abs(X - x), d / 2 + .06 - np.abs(Z - z), h / 2 + .10 - np.abs(Y - y - h / 2)]))
            open_ = np.minimum.reduce([up(1 - t) * 1.4 + .02 + 0 * Y, up(top) + .05 - Y, Y - up(low) + .06])
            field = gaussian_filter(np.minimum(solid, -open_), 1.0)
            P, tri = net(field, np.array([x0, y0, z0]), step)
            mid = P[tri].mean(1)
            c = np.stack([(mid[:, 2] - land.lo[1]) / land.cell, (mid[:, 0] - land.lo[0]) / land.cell]).astype(int)
            tri = tri[near[np.clip(c[0], 0, near.shape[0] - 1), np.clip(c[1], 0, near.shape[1] - 1)]]
            _, piece = connected_components(coo_matrix((np.ones(len(tri) * 2), (tri[:, :2].T.ravel(), tri[:, 1:].T.ravel())), (len(P),) * 2), False)
            area = np.bincount(piece[tri[:, 0]], np.linalg.norm(np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]), axis=1) / 2)
            tri = tri[area[piece[tri[:, 0]]] > 1.5]                                            # Crumbs would hang in the air.
            kind = here[0]["look"].split(":")[0] if here else "stone"
            mat = "gneiss" if kind == "stone" else "blueice" if kind == "frozen" and low.min() < -1.5 else "snow"         # Up on the bank the ice lies under snow.
            N = np.zeros_like(P)
            for q in range(3):
                np.add.at(N, tri[:, q], np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]))
            N = unit_rows(N + 1e-12)
            P = P + N * (lumps(P, 1.0, 60, 3) * (.03 if mat == "snow" else .07))[:, None]
            facing = N[tri].mean(1)
            white = facing[:, 1] > .62
            axis = np.where(np.abs(facing[:, 1]) > .62, 1, np.where(np.abs(facing[:, 0]) > np.abs(facing[:, 2]), 0, 2))
            for m in {mat, "snow"}:
                for ax in range(3):
                    mine = tri[((white | (mat == "snow")) == (m == "snow")) & (axis == ax)]
                    if len(mine):
                        ids, back = np.unique(mine, return_inverse=True)
                        p = P[ids]
                        u, v = (p[:, 0], p[:, 2]) if ax == 1 else (p[:, 2], -p[:, 1]) if ax == 0 else (p[:, 0], -p[:, 1])
                        k.mesh.put(m, p, N[ids], np.stack([u, v], 1) / metres(m), back.reshape(-1, 3))
            under = np.argwhere(facing[:, 1] < -.55)[:, 0]
            if kind != "snow" and len(under):
                for q in k.r.choice(under, min(16, len(under)), replace=False):
                    at = P[tri[q]].mean(0) + (0, .03, 0)
                    h = .42 * k.r.uniform(.2, 1) ** 1.6 + .06
                    r = .012 + h * .034
                    k.lathe([(0, -h), (r * .30, -h * .72), (r * .62, -h * .40), (r, -h * .08), (r * 1.25, .02)], "blueice", at, 6)


def shaft(f, x, z, low, high, r=1.15):
    """The hole over the ice cave: a round chimney that water made, with a lip of snow."""
    k = f.maker("shaft")
    a = np.linspace(0, TAU, 29)
    y = np.linspace(low - .30, high + .10, 9)
    R = np.array([[r * (1.04 + .07 * math.sin(3 * t + v * 1.3) + .05 * math.sin(5 * t - v * 2.1)) for t in a[:-1]] for v in y])
    R = np.concatenate([R, R[:, :1]], 1)
    P = np.stack([x + R * np.cos(a), np.broadcast_to(y[:, None], R.shape), z + R * np.sin(a)], -1)
    uv = np.stack([np.broadcast_to(a * r / 4, R.shape), np.broadcast_to(-y[:, None] / 4, R.shape)], -1)
    k.grid(P, "blueice", uv, closed_u=True, flip=not _inward(P, x, z))
    for y0, lift, mat, up in ((high, .22, "snow", 1), (low, -.18, "blueice", -1)):
        rows = [(1.03, -.22 * up), (1.10, lift), (1.32, lift * 1.1), (1.62, lift * .25), (1.86, -.30 * up)]
        Q = np.array([[(x + math.cos(t) * r * q * (1 + .05 * math.sin(3 * t + 1)), _over(f, x + math.cos(t) * r * q, z + math.sin(t) * r * q, y0, up) + v, z + math.sin(t) * r * q * (1 + .05 * math.sin(3 * t + 1))) for t in a] for q, v in rows])
        k.grid(Q, mat, Q[..., [0, 2]] / 4, closed_u=True, flip=up < 0)
    for i in range(10):
        t = TAU * i / 10 + .2
        icicles(k, (x + math.cos(t) * r * .98, low - .16, z + math.sin(t) * r * .98), (x + math.cos(t + .4) * r * .98, low - .16, z + math.sin(t + .4) * r * .98), .8, .16)


def _over(f, x, z, y, up):
    land = f.layout.land if up > 0 else next(t for name, t, c in f.layout.grounds if name == "ice cave ceiling")
    return land.at(x, z)


def _inward(P, x, z):
    n = np.cross(P[0, 1] - P[0, 0], P[1, 0] - P[0, 0])
    return np.dot(n, (x - P[0, 0, 0], 0, z - P[0, 0, 2])) > 0


def waterfall(f, x, z0, z1, low, high):
    """The frozen waterfall: curtains of ice columns, thick ones behind and thin ones in front, over the steep end of the river."""
    k, q = f.maker("waterfall"), f.maker("waterfall").r
    land = f.layout.land
    n = 46
    for i in range(n):
        z = z0 + (z1 - z0) * (i + q.uniform(.1, .9)) / n
        edge = min(1, 1.15 - abs(2 * (i + .5) / n - 1) ** 3 * .75)                         # Shorter towards both sides.
        depth = q.uniform(0, 1)
        top = low + (high - low) * q.uniform(.62, 1.0) * edge
        drop = (top - low) * (q.uniform(.55, 1.0) if i % 3 else 1.02)
        r = q.uniform(.12, .34) * (.6 + .6 * depth)
        t = np.linspace(0, 1, 9)
        y = top - drop * t
        # Each hangs down the slope: its middle stays just in front of the ground at every height.
        px = np.array([_face(land, z, v, x) for v in y]) - r * .35 - .12 * q.random()
        px = np.minimum.accumulate(px)
        path = np.stack([px, y, z + .05 * np.sin(t * 7 + i)], 1)
        thick = (.55 + .6 * np.sin(np.clip(t * 1.1, 0, 1) * math.pi * .6)) * (1 - .75 * np.clip((t - .75) / .25, 0, 1) * (drop < (top - low)))
        k.tube(path, r, "blueice", 9, radii=thick * (1 + .14 * np.sin(t * 19 + i)), caps=True)
    for i in range(9):
        z = z0 + (z1 - z0) * (i + .5) / 9
        lump(k, (_face(land, z, low + .25, x) - .25, low + .02, z), (q.uniform(.4, .7), q.uniform(.25, .5), q.uniform(.4, .7)), "blueice", i, 12, 7, .12, .8)


def _face(land, z, y, start):
    """How far east one gets on the slope at z before it is higher than y."""
    x = start
    while x < land.x.max() - .3 and land.at(x, z) < y:
        x += .06
    return x


# ---------------------------------------------------------------- firs, and what is around


def fir(k, w, h, d, s=None, far=False):
    """A fir under snow: rings of branches that hang, each with its load. The origin is where the needles begin."""
    q = k.r
    rings = max(6, round(h / (.52 if not far else .8)))
    prof = lambda t: w / 2 * (1 - t) ** .9
    skirts = []                                                                            # Inside, each ring of branches hangs over the next.
    for r in range(rings):
        u = (r + .35) / rings
        skirts += [(prof(u) * .46, u * h * 1.02 - .16 * prof(u) - .10), (prof(u) * .84, u * h * 1.02 - .20 * prof(u) - .06), (prof(u) * .40, u * h * 1.02 + .20)]
    k.lathe(skirts + [(.0, h * 1.02)], "leafcore", sides=11)
    stems, ups, outs, sizes = [], [], [], []
    for r in range(rings):
        u = (r + .35) / rings
        reach, y = prof(u) * 1.06, u * h * 1.02
        n = max(5, round(11 * (1 - u) + 4))
        turn = q.uniform(0, TAU)
        for i in range(n):
            a = turn + TAU * i / n + q.uniform(-.12, .12)
            out = np.array([math.cos(a), 0, math.sin(a)])
            long = reach * q.uniform(.86, 1.12)
            sag = .20 * long + .05
            m = max(2, round(long / (.28 if not far else .6)))
            for j in range(m):
                e = (j + .7) / m
                p = out * long * e * .86 + (0, y + .12 - sag * e * e, 0)
                side = np.cross(out, (0, 1, 0))
                for v in (-1, 0, 1) if e > .3 else (0,):
                    stems.append(p), ups.append(out + side * v * .75 + (0, -.22 - .2 * e, 0)), outs.append((0, 1, 0) + out * .2 + q.normal(0, .12, 3)), sizes.append(q.uniform(.34, .48) * (1.7 if far else 1) * (1.12 - .45 * u))
            if q.random() < .80:
                e0, e1 = q.uniform(.30, .45), q.uniform(.80, 1.02)
                P = [out * long * e * .9 + np.array([0, y + .165 - sag * e * e, 0]) for e in np.linspace(e0, e1, 4)]
                side = np.cross(out, (0, 1, 0)) * long * .30
                fat = np.array([.35, 1, .95, .35])
                G = np.array([[p + side * c * z + np.array([0, .10 * (1 - c * c) * z, 0]) for c in (-1, -.5, 0, .5, 1)] for p, z in zip(P, fat)])
                k.grid(G, "snow", G[..., [0, 2]] / 4 + q.uniform(0, 1, 2), flip=np.cross(G[0, 1] - G[0, 0], G[1, 0] - G[0, 0])[1] < 0)
    ups = np.array(ups)
    n = len(stems)
    k.cards(np.array(stems) - unit_rows(ups) * np.array(sizes)[:, None] * .3, ups, np.array(outs), sizes, [SPRIGS[f"cypress-{i % 2}"] for i in range(n)], "foliage:fir",
            shade=unit_rows(np.array(stems) * (1, .1, 1) + (0, .5, 0)))
    k.lathe([(w * .075, h * .90), (w * .06, h * .97), (w * .02, h * 1.04), (0, h * 1.06)], "snow", sides=8)


def ridge(x, z, seed):
    """Mountains as a height for each place: folds with sharp crests."""
    r, out, amp, size = np.random.default_rng(seed), 0, 1.0, 150.0
    for _ in range(6):
        a = r.uniform(0, TAU)
        c, s = math.cos(a), math.sin(a)
        u, v = (x * c - z * s) / size + r.uniform(0, 9), (x * s + z * c) / size + r.uniform(0, 9)
        fold = 1 - np.abs(np.sin(u * 2.2 + .9 * np.sin(v * 1.7)) * np.cos(v * 1.9 + .8 * np.sin(u * 1.3)))
        out, amp, size = out + amp * fold ** 2, amp * .48, size / 2.05
    return out / 1.9


def mountains(f, lo, hi):
    """From the rim of the map outwards: slopes of snow, then peaks with bare rock, all round."""
    k, land = f.maker("mountains"), f.layout.land
    n = 256
    # The rim, along the sides of the map, at the height of the ground there.
    x0, z0, x1, z1 = lo[0], lo[1], hi[0], hi[1]
    around = 2 * (x1 - x0 + z1 - z0)
    rim = []
    for i in range(n):
        d = around * i / n
        for (ax, az), (bx, bz) in zip(((x0, z0), (x1, z0), (x1, z1), (x0, z1)), ((x1, z0), (x1, z1), (x0, z1), (x0, z0))):
            long = abs(bx - ax) + abs(bz - az)
            if d <= long:
                rim.append((ax + (bx - ax) * d / long, az + (bz - az) * d / long))
                break
            d -= long
    rim = np.array(rim)
    base = np.array([land.at(min(max(x, x0 + .02), x1 - .02), min(max(z, z0 + .02), z1 - .02)) for x, z in rim])
    out = np.concatenate([[0, .012, .03, .06, .10], np.geomspace(.15, 7.0, 66)])
    rows = []
    for e in out:
        far = 1 + e
        a = np.arctan2(rim[:, 1], rim[:, 0])
        circle = np.stack([np.cos(a), np.sin(a)], 1) * 34
        mix = min(1, e / 1.2)
        p = (rim * (1 - mix) + circle * mix) * far
        dist = np.hypot(p[:, 0], p[:, 1])
        grow = np.clip((dist - 40) / 170, 0, 1) ** 1.25
        y = base * (1 - min(1, e * 2.5)) + 6.0 * min(1, e * 2.5) + (ridge(p[:, 0], p[:, 1], 5) ** 1.5 * 112 - 12) * grow
        rows.append(np.stack([p[:, 0], y - (.02 if e == 0 else 0), p[:, 1]], 1))
    P = np.array(rows)
    P[-1, :, 1] = -5                                                                       # Nothing is seen behind the last peaks.
    P = np.concatenate([P, P[:, :1]], 1)
    R, C = P.shape[:2]
    i = np.arange(R * C).reshape(R, C)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    tri = np.concatenate([np.stack([a, b, c], -1), np.stack([a, c, d], -1)])
    flat = P.reshape(-1, 3)
    cross = np.cross(flat[tri[:, 1]] - flat[tri[:, 0]], flat[tri[:, 2]] - flat[tri[:, 0]])
    if cross[:, 1].sum() < 0:
        tri, cross = tri[:, ::-1], -cross
    N = np.zeros_like(flat)
    for q in range(3):
        np.add.at(N, tri[:, q], cross)
    N = unit_rows(N)
    # The very crest looks half away from the map, and would be as dark as the back of it.
    here = unit_rows(-flat * (1, 0, 1))
    N = unit_rows(N + here * np.clip(.25 - (N * here).sum(1), 0, 2)[:, None])
    rocky = .64 - N[:, 1] + .16 * lumps(flat, 17, 3, 4)
    corners = flat
    flat, N, tri, which = split(flat, N, tri, np.stack([-rocky, rocky], 1))
    away = np.hypot(flat[tri].mean(1)[:, 0], flat[tri].mean(1)[:, 2]) > 62
    for mat, mine in (("snow", (which == 0) & ~away), ("gneiss", (which == 1) & ~away), ("far:snow", (which == 0) & away), ("far:rock", (which == 1) & away)):
        if mine.any():
            ids, back = np.unique(tri[mine], return_inverse=True)
            k.mesh.put(mat, flat[ids], N[ids], flat[ids][:, [0, 2]] / 8, back.reshape(-1, 3))
    flat = corners
    q = k.r
    for j in range(26):                                                                    # Firs on the slopes nearby.
        a, r = q.uniform(0, TAU), q.uniform(34, 62)
        x, z = math.cos(a) * r, math.sin(a) * r
        if x0 - 2 < x < x1 + 2 and z0 - 2 < z < z1 + 2:
            continue
        at = np.argmin(np.hypot(flat[:, 0] - x, flat[:, 2] - z))
        with k.placed((x, flat[at, 1] + .5, z), q.uniform(0, 360)):
            h = q.uniform(5, 9)
            fir(k, h * .44, h, h * .44, far=True)
