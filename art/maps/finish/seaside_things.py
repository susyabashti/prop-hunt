"""What stands, hangs and grows in the Coral Lido. Each piece of furniture fills the solid that the layout has for it.

What serves just as well here as in the Rivals' Baths comes from `bathhouse.py`, in the lido's own colours.
"""
import math

import numpy as np

import bathhouse as B
import parts as P
import seaside as L
from builder import FACE, bounds_any
from glacier_land import lump
from house import rug, turned
from lido import BASIN, CAFE, CEIL, CELLAR, E, HALL, LAUNDRY, LOCKERS, LOW, N, PASSAGES, PUMPS, S, SEA, SEA_BED, SHALLOW, SHORE, SHOWERS, SLAB, T, TOP, UP, W
from mesh import Mesh, metres, rot_x, rot_y, rot_z

TAU = 2 * math.pi
FLAT = B.FLAT
OURS = {"glaze:ink": "fingertile:ink", "glaze:cream": "fingertile:white", "glaze:red": "fingertile:coral", "glaze:blue": "fingertile:mint", "glaze:ochre": "fingertile:ochre", "enamel:navy": "enamel:mint", "enamel:oxblood": "enamel:coral",
        "weave:navy": "weave:mint", "weave:oxblood": "weave:coral", "weave:blue": "weave:mint", "weave:red": "weave:coral", "enamel:sage": "enamel:cream", "enamel:oven": "enamel:cream", "enamel:leaf": "enamel:deep", "enamel:sky": "enamel:mint"}


def ours(make, **more):
    """Something from another map in this one's colours."""
    names = OURS | {k.replace("_", ":"): v for k, v in more.items()}

    def made(k, w, h, d, s):
        outer, k.mesh = k.mesh, Mesh()
        make(k, w, h, d, s)
        inner, k.mesh = k.mesh, outer
        for (mat, p, n, uv, t), slack in zip(inner.pieces(), inner.slacks()):
            outer.put(names.get(mat, mat), p, n, uv, t, slack)
    return made


def mint(s):
    return s["at"][0] < 0


def furniture(f):
    done = 0
    for s in [*f.solids, *f.layout.drawn]:
        make = PYRAMID if s["shape"] == "pyramid" else MAKERS.get(s.get("part"))
        if not make:
            continue
        done += 1
        w, h, d = s["size"]
        yaw = FACE[s["face"]] if "face" in s and s["part"] != "ice counter" else 0 if w >= d else 90
        a, b = (w, d) if yaw in (0, 180) else (d, w)
        k = f.maker(f"{s.get('part')}{done}")
        with k.placed(s["at"], yaw):
            make(k, a, h, b, s)
    ramps(f)
    breakwaters(f)


# ---------------------------------------------------------------- cloth


def stripes(s):
    return ("weave:mint", "weave:cream") if mint(s) else ("weave:coral", "weave:cream")


def striped(k, grid, mats, wide, uv=1.0, slack=None):
    """Cloth sewn from stripes. `grid(u)` gives a column of points for a place across it, from 0 to 1, and `wide` is about how many stripes it has."""
    n = max(2, round(wide)) | 1
    for i in range(n):
        u = np.linspace(i / n, (i + 1) / n, 3)
        G = np.stack([grid(v) for v in u], 1)
        long = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G[:, 1], axis=0), axis=1))])
        across = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G[len(G) // 2], axis=0), axis=1))]) + k.r.random()
        P.two_sided(k, G, mats[i % 2], np.stack(np.meshgrid(across, long), -1) * uv, slack=None if slack is None else slack(u, len(G)))


def tent_side(k, w, h, d, s):
    """Striped canvas between two poles, down to the sand."""
    for x in (-1, 1):
        k.lathe([(.032, 0), (.032, h - .02), (.05, h), (.05, h + .03), (0, h + .05)], "enamel:cream", (x * (w / 2 - .02), 0, 0), 9)
    t = np.linspace(0, 1, 7)
    striped(k, lambda u: np.stack([np.full(7, (u - .5) * (w - .06)), h * (1 - t) + .01, .018 * np.sin(u * 21) * np.sin(math.pi * t) + 0 * t], 1), stripes(s), w / .19)


def pyramid_tent(k, w, h, d, s):
    """The roof of a tent: four striped slopes, a scalloped edge and a little flag."""
    mats = stripes(s)
    t = np.linspace(0, 1, 6)
    for yaw, a, b in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):
        with k.placed(yaw=yaw):
            n = 9
            for i in range(n):
                u = np.linspace(i / n, (i + 1) / n, 3) - .5
                G = np.stack([np.stack([v * a * (1 - t), h * t - .10 * np.sin(math.pi * t) * (1 - t), b / 2 * (1 - t)], 1) for v in u], 1)[::-1]
                P.two_sided(k, G, mats[i % 2], np.stack([G[..., 0], np.repeat(t[::-1, None], 3, 1) * 1.8], -1))
                lip = np.linspace(0, 1, 3)
                G = np.stack([np.stack([np.full(3, v * a), -lip * (.17 if j == 1 else .10), np.full(3, b / 2 + .004)], 1) for j, v in enumerate(u)], 1)
                P.two_sided(k, G, mats[(i + 1) % 2], np.stack([G[..., 0], G[..., 1]], -1), slack=np.repeat(lip[:, None] * .10, 3, 1))
    k.lathe([(.03, h - .10), (.05, h), (.02, h + .05), (.018, h + .55), (0, h + .57)], "enamel:cream", sides=8)
    for g in (1, -1):
        k.face([(0, h + .54, .003 * g), (0, h + .30, .003 * g), (.42, h + .42, .003 * g)], "weave:sun", normal=(0, 0, g), slack=(0, 0, .15))


PYRAMID = pyramid_tent


def awning(k, w, reach, drop, mats):
    """Striped canvas from a wall. The origin is the middle of its upper edge."""
    t = np.linspace(0, 1, 7)
    n = round(w / .20) | 1
    fall = lambda u: np.concatenate([np.stack([np.full(7, (u - .5) * w), -drop * t - .05 * np.sin(math.pi * t), .03 + reach * t], 1), [((u - .5) * w, -drop - .20 + .07 * abs(math.cos(u * n * math.pi)), reach + .035)]])
    striped(k, fall, mats, n, slack=lambda u, m: np.repeat(np.r_[np.sin(math.pi * t) * .12, .15][:, None], len(u), 1))
    k.tube([(-w / 2, -drop - .02, reach), (w / 2, -drop - .02, reach)], .016, "enamel:cream", 6, caps=True)
    for x in (-w / 2 + .04, w / 2 - .04):
        k.tube([(x, -drop - .55, .02), (x, -drop - .03, reach)], .013, "enamel:cream", 6)


def parasol(k, r, y, mats, lean=6):
    """A round sunshade on a thin pole: twelve panels that hang a little between their ribs."""
    k.tube([(0, 0, 0), (0, y + .30, 0)], .026, "enamel:cream", 8)
    t = np.linspace(0, 1, 6)
    with k.placed((0, y, 0), turn=rot_z(lean)):
        for i in range(12):
            a = [TAU * (i + e) / 12 for e in (0, .5, 1)]
            G = np.stack([np.stack([np.cos(q) * r * t * (1 if j != 1 else .975), .42 * (1 - t ** 1.7) - (.05 * t if j == 1 else 0), -np.sin(q) * r * t * (1 if j != 1 else .975)], 1) for j, q in enumerate(a)], 1)
            P.two_sided(k, G, mats[i % 2], np.stack([G[..., 0], G[..., 2]], -1), slack=np.repeat(t[:, None] * .08, 3, 1))
            e = G[-1]
            G = np.stack([e, e * (1.01, 1, 1.01) - (0, .10, 0), e * (1.015, 1, 1.015) - [(0, .12, 0), (0, .20, 0), (0, .12, 0)]])
            P.two_sided(k, G, mats[(i + 1) % 2], np.stack([G[..., 0] + G[..., 2], G[..., 1]], -1), slack=np.repeat(np.array([0, .06, .12])[:, None], 3, 1))
            k.tube([(0, .40, 0), *[(math.cos(a[0]) * r * v, .42 * (1 - v ** 1.7) - .015, -math.sin(a[0]) * r * v) for v in (.35, .7, .98)]], .007, "enamel:cream", 5)
        k.lathe([(.05, .42), (.03, .47), (.045, .52), (0, .58)], "enamel:sun", sides=10)


def pennants(k, a, b, sag, n):
    """Small flags on a line in the four colours of the house."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    t = np.linspace(0, 1, 2 * n + 1)
    p = a + (b - a) * t[:, None] - np.outer(sag * 4 * t * (1 - t), (0, 1, 0))
    k.tube(p, .008, "linen", 5)
    for i in range(n):
        c, d = p[2 * i + 1], p[2 * i + 2] - p[2 * i]
        d /= np.linalg.norm(d)
        out = np.cross(d, (0, 1, 0))
        q = np.array([c - d * .15, c + d * .15, c - (0, .36, 0) + out * k.r.uniform(-.10, .10)])
        for s in (1, -1):
            k.face((q if s > 0 else q[::-1]) - out * .002 * s, ("weave:mint", "weave:cream", "weave:coral", "weave:sun")[i % 4], slack=(0, 0, .12))


# ---------------------------------------------------------------- plants


def frond(k, long, droop, mat):
    """One leaf of a palm, growing from the origin along +Z: a bent rib with narrow leaflets on both sides."""
    t = np.linspace(0, 1, 8)
    line = lambda v: np.stack([0 * v, long * (.42 * v - droop * v ** 2.2), long * v * (1 - .18 * v)], -1)
    k.tube(line(t), .022, "leafcore:palm light", 4, radii=1.1 - t)
    n = 17
    v = np.linspace(.10, .985, n)
    p = line(v)
    reach = long * .30 * np.sin(math.pi * np.clip(v * .86 + .13, 0, 1)) ** .7
    broad = long * .026
    pts, nor, tri = [], [], []
    for i in range(n):
        for s in (-1, 1):
            tip = p[i] + (s * reach[i] * .86, -reach[i] * (.32 + k.r.uniform(-.06, .10)), reach[i] * .52)
            mid = (p[i] + tip) / 2 + (0, reach[i] * .10, 0)
            q = [p[i] - (0, 0, broad * .5), p[i] + (0, 0, broad * .7), mid + (0, .0, broad), mid - (0, 0, broad), tip]
            m = np.cross(q[2] - q[0], q[1] - q[0]) * s
            m /= np.linalg.norm(m)
            for g in (1, -1):
                j = len(pts)
                pts += [c + m * .002 * g for c in q]
                nor += [(m * g + (0, .5, 0)) / np.linalg.norm(m * g + (0, .5, 0))] * 5
                for a in ((0, 1, 2), (0, 2, 3), (3, 2, 4)):
                    e = np.cross(q[a[1]] - q[a[0]], q[a[2]] - q[a[0]])
                    tri.append([j + c for c in (a if e @ m * g > 0 else a[::-1])])
    k.mesh.put(mat, pts, nor, np.zeros((len(pts), 2)), tri)


def palm(k, h, leaves=18, sides=9):
    """A tall palm with a slightly bent trunk of rings."""
    n = round(h / .24)
    t = np.linspace(0, 1, n)
    bow = k.r.uniform(.25, .55)
    path = np.stack([bow * t ** 2, t * h, 0 * t], 1)
    foot = 1 + .55 * np.exp(-t * 14)
    P_, R = [], []
    for i in range(n - 1):
        P_ += [path[i], path[i] + (path[i + 1] - path[i]) * .82]
        R += [1.10 * foot[i], .93 * foot[i]]
    k.tube(P_, .135, "barnwood:palm", sides, radii=R)
    top = path[-1]
    with k.placed(top):
        k.lathe([(.12, -.30), (.20, -.10), (.16, .12), (0, .22)], "leafcore:palm light", sides=8)
        for i in range(leaves):
            up = i % 3
            with k.placed((0, .02, 0), turn=rot_y(i * 137.5 + k.r.uniform(-8, 8)) @ rot_x((-38, -8, 22)[up] + k.r.uniform(-6, 6))):
                frond(k, h ** .4 * k.r.uniform(.95, 1.12), (.55, .72, .60)[up], ("leafcore:palm light", "leafcore:palm", "leafcore:palm dark")[up])


def planter(k, w, h, d, s):
    """A trough with round ends and three ribs, full of flowers, with a sunshade or palms growing out of it."""
    c = "mint" if mint(s) else "coral"
    palms = s["area"] == "Palm garden"
    r = d / 2
    a = np.linspace(-math.pi / 2, math.pi / 2, 9)
    ring = lambda off: np.concatenate([np.stack([w / 2 - r + np.cos(a) * (r + off), np.sin(a) * (r + off)], 1), np.stack([-w / 2 + r - np.cos(a) * (r + off), -np.sin(a) * (r + off)], 1)])
    square = palms                                                      # The long beds in the garden have corners.
    if square:
        ring = lambda off: np.array([(x * (w / 2 + off), z * (d / 2 + off)) for x, z in ((1, -1), (1, 1), (-1, 1), (-1, -1))])
    ring = (lambda ring: lambda off: np.concatenate([ring(off), ring(off)[:1]]))(ring)

    def wall(y0, y1, off0, off1, mat):
        p, q = ring(off0), ring(off1)
        for i in range(len(p) - 1):
            u = np.array([(*p[i + 1][[0]], y0, p[i + 1][1]), (p[i][0], y0, p[i][1]), (q[i][0], y1, q[i][1]), (q[i + 1][0], y1, q[i + 1][1])])
            if np.linalg.norm(u[1] - u[0]) > .001:
                k.face(u, mat, normal=np.cross(u[1] - u[0], u[3] - u[0]) if np.linalg.norm(np.cross(u[1] - u[0], u[3] - u[0])) > 0 else None)
    wall(0, .10, 0, 0, "stucco:" + L.DARK[c]), wall(.10, h - .10, -.02, -.02, "stucco:" + c)
    for y in (h * .34, h * .50, h * .66):
        wall(y - .022, y, -.02, .0, "stucco:white"), wall(y, y + .022, .0, -.02, "stucco:white")
    wall(h - .10, h - .08, -.02, .012, "stonework"), wall(h - .08, h - .015, .012, .012, "stonework")
    o, i = ring(.012), ring(-.11)
    for j in range(len(o) - 1):                                         # Its rim, and the soil inside.
        if np.linalg.norm(o[j + 1] - o[j]) > .001:
            k.face([(*o[j][[0]], h - .015, o[j][1]), (o[j + 1][0], h - .015, o[j + 1][1]), (i[j + 1][0], h, i[j + 1][1]), (i[j][0], h, i[j][1])], "stonework", normal=(0, 1, 0))
            k.face([(i[j][0], h, i[j][1]), (i[j + 1][0], h, i[j + 1][1]), (i[j + 1][0], h - .09, i[j + 1][1]), (i[j][0], h - .09, i[j][1])], "stonework")
    k.face([(x, h - .035, z) for x, z in ring(-.10)[:-1]], "soil", normal=(0, 1, 0))
    kinds = ("geranium-red", "geranium-pink", "daisy") if c == "coral" else ("daisy", "herb", "bougainvillea-1")
    if palms:
        for x in ((-w * .36, .02, w * .42) if w > 3 else (-w * .30,)):
            with k.placed((x, h - .05, -.18), 70 * x):
                palm(k, 5.4 if abs(x) > .5 else 6.3)
        for j in range(round(w * 2)):
            x = -w / 2 + .3 + (w - .6) * j / (round(w * 2) - 1)
            if all(abs(x - e) > .34 for e in ((-.5, 1.1) if w > 3 else (0,))):
                P.bush(k, (x, h + .10, k.r.uniform(-.2, .2)), .26, .22, kinds, 20, .24)
        return
    for x in (-w / 2 + .32, w / 2 - .30):                               # The middle stays free for small things.
        P.bush(k, (x, h + .12, 0), .26, .24, kinds, 26, .24)
    with k.placed((-w / 2 + .42 if mint(s) else w / 2 - .42, h - .05, 0)):
        parasol(k, 1.45, 1.75, ("weave:" + c, "weave:cream"))


# ---------------------------------------------------------------- in the pool and by the sea


def fountain(k, w, h, d, s):
    """Three scallop bowls, one above the other, on a stem of coral. The water still runs."""
    r = w / 2
    k.lathe([(r, 0), (r, .30), (r * 1.02, .34), (r * 1.02, .42), (r * .90, .44), (r * .86, .30), (0, .28)], "stonework", sides=32)
    k.lathe([(r * .88, .36), (0, .36)], "film", sides=24)
    k.lathe([(r + .004, .10), (r + .02, .13), (r + .004, .16)], "fingertile:coral", sides=32)
    for y, q, m in ((1.02, r * .92, "enamel:coral"), (1.58, r * .62, "enamel:cream"), (2.02, r * .36, "enamel:coral")):
        a = np.linspace(0, TAU, 49)
        wave = 1 + .055 * np.cos(a * 12)
        rows = [(.16, -.24), (.50, -.17), (.84, -.05), (1.0, .06), (.94, .055), (.55, -.05), (0, -.08)]
        G = np.stack([np.stack([np.cos(a) * q * u * (wave if u > .4 else 1), 0 * a + y + v, -np.sin(a) * q * u * (wave if u > .4 else 1)], 1) for u, v in rows])
        k.grid(G, m, np.stack([np.broadcast_to(a, G.shape[:2]) * .2, G[..., 1]], -1), closed_u=True)
        k.lathe([(q * .90, y + .035), (0, y + .035)], "film", sides=24)
        for i in range(12):                                             # Water that falls from every scallop.
            b = TAU * i / 12
            c = np.array([math.cos(b), 0, -math.sin(b)]) * q * 1.04
            foot = {1.02: .37, 1.58: 1.05, 2.02: 1.61}[y]
            t = np.linspace(0, 1, 6)[:, None]
            k.tube(c * (1 + .10 * np.sqrt(t)) + np.array([0, 1, 0]) * (y + .05 - (y + .05 - foot) * t ** 1.6), .011, "fall", 5)
    k.lathe([(.20, .28), (.13, .42), (.09, .60), (.12, .80), (.07, 1.20), (.09, 1.38), (.05, 1.75), (.06, 1.85), (.03, 2.10), (.05, h - .10), (0, h)], "enamel:cream", sides=14)


def paddling(k, w, h, d, s):
    """A shallow pool of mosaic with a rounded rim in two colours."""
    n = metres("mosaic")
    k.quad((-w / 2, .010, d / 2), (w / 2, .010, d / 2), (w / 2, .010, -d / 2), (-w / 2, .010, -d / 2), "mosaic:aqua")
    k.quad((-w / 2 + .03, h - .004, d / 2 - .03), (w / 2 - .03, h - .004, d / 2 - .03), (w / 2 - .03, h - .004, -d / 2 + .03), (-w / 2 + .03, h - .004, -d / 2 + .03), "film")
    for along, at, across in ((w, d / 2, 0), (w, -d / 2, 0), (d, w / 2, 1), (d, -w / 2, 1)):
        m = round(along / .40)
        for i in range(m):
            u = -along / 2 + along / m * (i + .5)
            size, p = ((along / m - .008, .13, .16), (u, .03, at)) if not across else ((.16, .13, along / m - .008), (at, .03, u))
            k.block(size, p, ("enamel:mint", "enamel:cream", "enamel:coral", "enamel:cream")[(i + across) % 4], .045, skip="-y")


def planked(k, w, h, d, s, over=.03):
    """Boards across, each a little different, on two long bearers."""
    n = round(w / .19)
    for i in range(n):
        x = -w / 2 + w / n * (i + .5)
        k.block((w / n - .014, .05, d + over + k.r.uniform(-.03, .03)), (x, h - .025 + k.r.uniform(-.003, .003), 0), ("silver", "grey", "silver")[i % 3], .010, grain="z")
        for z in (-d / 2 + .12, d / 2 - .12):
            k.lathe([(.011, h + .002), (0, h + .005)], "iron", (x + .03, 0, z), 5)
    for z in (-1, 1):
        k.block((w - .02, h - .05, .10), (0, (h - .05) / 2, z * (d / 2 - .08)), "driftwood", .012, grain="x")


def jetty(k, w, h, d, s):
    planked(k, w, h, d, s)
    for x in np.linspace(-w / 2 + .2, w / 2 - .2, 7):                    # Beams below, and white posts with a rope at the far end.
        k.block((.12, .12, d - .1), (x, -.05, 0), "driftwood", .012, grain="z")


def raft(k, w, h, d, s):
    k.block((w - .30, .10, d - .30), (0, .08, 0), "driftwood", .01, grain="x")
    with k.placed((0, h - .16, 0)):
        planked(k, w, .16, d, s, 0)
    for z in (-d / 2 + .35, d / 2 - .35):
        for x in (-w * .30, 0, w * .30):
            k.lathe([(.12, -.36), (.17, -.20), (.18, 0), (.17, .20), (.12, .36)], "enamel:coral" if x else "enamel:cream", (x, -.06, z), 12, rot_z(90))
    for x in (-1, 1):
        for z in (-1, 1):
            k.tube(P.arc(0, 0, .07, 0, 360, 12) @ FLAT @ rot_x(90).T + (x * (w / 2 - .14), h + .01, z * (d / 2 - .14)), .014, "inox", 6)


def stage(k, w, h, d, s):
    """The lifeguard's platform: painted boards, a rail of rope, a mast with a flag and a lifebuoy."""
    n = 11
    for i in range(n):
        k.block((w - .01, .05, d / n - .012), (0, h - .025, -d / 2 + d / n * (i + .5)), "clapboard:white", .010, grain="x")
    for z in (-1, 1):
        k.block((w, h - .03, .06), (0, (h - .05) / 2, z * (d / 2 - .03)), "enamel:coral", .012, grain="x")
    for x in (-1, 1):
        k.block((.06, h - .03, d - .12), (x * (w / 2 - .03), (h - .05) / 2, 0), "enamel:coral", .012, grain="z")
    with k.placed((w / 2 - .12, h, d / 2 - .12)):
        k.lathe([(.07, 0), (.07, .05), (.045, .10), (.030, 4.4), (.06, 4.44), (0, 4.52)], "enamel:cream", sides=10)
        for top, a, b in ((4.3, "weave:coral", "weave:sun"),):           # Red over yellow: somebody is looking after the bathers.
            u, v = np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 5))
            for j, mat in enumerate((a, b)):
                G = np.stack([-.03 - 1.0 * u, top - .32 * (v + j) - .05 * u, .07 * np.sin(u * 7) * u], -1)
                P.two_sided(k, G, mat, np.stack([u, v * .32], -1), slack=u * .30)


def post(k, w, h, d, s):
    """Round posts, tarred where they stand in the sea and painted everywhere else."""
    if s["look"] == "stone":                                            # Those that carry the diving platform.
        c = "ochre"
        k.lathe([(w * .62, 0), (w * .62, .10), (w * .5, .16), (w * .5, h - .22), (w * .72, h)], "stucco:cream", sides=20)
        for y in (.9, .98, 1.06):
            k.lathe([(w * .5, y - .02), (w * .5 + .016, y), (w * .5, y + .02)], "enamel:" + c, sides=20)
    elif s["at"][1] < -1:
        k.lathe([(w * .60, 0), (w * .56, h * .6), (w * .52, h + .02)], "tar", sides=10, wobble=.03)
        if s["at"][2] > 17:
            for y in (h - .30, h - .26):
                k.tube(np.stack([np.cos(np.linspace(0, TAU, 11)) * w * .58, 0 * np.linspace(0, 1, 11) + y, np.sin(np.linspace(0, TAU, 11)) * w * .58], 1), .018, "rope", 5)
    else:
        k.lathe([(w * .60, 0), (w * .5, .06), (w * .48, h)], "enamel:cream", sides=10)


def rock(k, w, h, d, s):
    lump(k, (0, h / 2, 0), np.array([w, h + .1, d]) / 2 * 1.04, "gneiss:shore", k.r.integers(99), 18, 11, .10, .42)
    for i in range(16):                                                 # Limpets just above the water.
        a = TAU * k.r.random()
        k.lathe([(.045, 0), (.03, .02), (0, .035)], "stonework", (math.cos(a) * w * .30, h * .97 + .0, math.sin(a) * d * .28), 7)


def breakwaters(f):
    """Heaps of rock along both sides of the bay, with a wall behind them."""
    k = f.maker("breakwaters")
    for s in (-1, 1):
        for i in range(17):
            z = SHORE - .1 + i * .56
            for y, r in ((-1.9, .75), (-.7, .62), (.35, .52), (.98, .42)):
                q = k.r.uniform(-.2, .2, 3)
                lump(k, (s * (20.42 + max(0, y) * .10) + q[0] * .3, y + q[1] * .5, z + q[2]), np.array([.55, r, .52]) * k.r.uniform(.85, 1.1), "gneiss:shore", k.r.integers(999), 9, 6, .10, .42)


def ramps(f):
    """The slide, and the gangway that leads out of the water onto the raft."""
    for i, s in enumerate(s for s in f.solids if s.get("part") == "ramp"):
        k = f.maker(f"ramp{i}")
        w, t, l = s["size"]
        if s["look"] == "planks":
            with k.placed(s["at"], turn=turned(s)):
                n = 6
                for j in range(n):
                    k.block((w / n * .97, .07, l), (-w / 2 + w / n * (j + .5), t - .035, 0), ("wet", "grey")[j % 2], .012, grain="z")
                for j in range(5):
                    k.block((w - .06, .024, .06), (0, t + .008, -l / 2 + l / 5 * (j + .5)), "tar", .006, grain="x", skip="-y")
                for u in (-1, 1):
                    k.block((.07, .16, l), (u * (w / 2), t - .08, 0), "tar", .014, grain="z")
        elif s["look"] == "enamel":
            slide(k, s)


def slide(k, s):
    """The yellow slide: a smooth trough between two rounded sides, on white legs."""
    w, h, d = s["size"]
    with k.placed(s["at"], turn=turned(s)):
        u = np.linspace(-1, 1, 9)
        G = np.stack([np.stack([u * w / 2 * .93, h + .004 + .10 * np.abs(u) ** 6, np.full(9, z)], 1) for z in np.linspace(-d / 2, d / 2, 9)])
        k.grid(G, "enamel:sun", np.stack([G[..., 0], G[..., 2]], -1) / metres("enamel"), flip=True)
        k.block((w - .04, h, d), (0, h / 2 - .01, 0), "enamel:cream", .02, skip="+y", grain="z")
        for x in (-1, 1):
            k.block((.06, .24, d), (x * (w / 2 - .01), h + .04, 0), "enamel:sun", .022, grain="z")
            k.tube([(x * (w / 2 - .01), h + .17, z) for z in np.linspace(-d / 2, d / 2, 5)], .035, "enamel:coral", 9, caps=True)
        for z in np.arange(-d / 2 + .6, d / 2 - .3, 1.45):
            for x in (-1, 1):
                k.block((.05, h + .12, .10), (x * (w / 2 + .014), h / 2 + .03, z), "enamel:cream", .008, grain="y")
    foot, top = np.array([7.0, -1.1, 2.6]), np.array([12.4, UP, 2.6])
    for u in (.80, .93):
        p = foot + (top - foot) * u
        for z in (-.5, .5):
            k.lathe([(.10, 0), (.10, .04), (.05, .08), (.045, p[1] - .30), (.08, p[1] - .22)], "enamel:cream", (p[0], 0, p[2] + z), 12)
    t = np.linspace(0, math.pi, 13)                                      # Two hoops to hold on to at the top.
    for z in (1.86, 3.34):
        k.tube([(12.3, UP, z), *[(12.3 + .02 - .30 * math.sin(a) * 0 + .32 * (1 - math.cos(a)), UP + .62 + .30 * math.sin(a), z) for a in t], (12.94, UP, z)], .022, "enamel:coral", 8)


# ---------------------------------------------------------------- indoors


def panel(k, w, h, d, s):
    """A low wall beside a stair: smooth plaster with three lines and a round wooden rail."""
    c = "cream" if abs(s["at"][0]) < 4 else "mint" if mint(s) else "coral"
    k.block((w, h - .06, d * .82), (0, (h - .06) / 2, 0), "stucco:" + c, .014, skip="-y", grain="x")
    for z in (-1, 1):
        for y in (.50, .57, .64):
            k.block((w - .02, .028, .016), (0, y, z * (d * .41 + .004)), "enamel:" + L.DARK[c] if c != "coral" else "enamel:cream", .006, grain="x")
        k.block((w, .12, .012), (0, .06, z * (d * .41 + .004)), "stucco:" + L.DARK[c], .004, skip="-y", grain="x")
    k.block((w + .02, .07, d + .02), (0, h - .035, 0), "cherrywood", .030, grain="x")


def notice_board(k, w, h, d, s):
    """A pillar for posters, closed all round, with a roof that keeps the rain off."""
    k.block((w - .10, h - .10, d - .16), (0, (h - .10) / 2, 0), "enamel:cream", .06, skip="-y", grain="x")
    k.block((w, .16, d - .04), (0, .08, 0), "stucco:ochre", .02, skip="-y", grain="x")
    k.block((w, .08, d), (0, h - .04, 0), "enamel:coral", .035, grain="x")
    for yaw, names in ((0, ("cleaning", "rules", "swim")), (180, ("dance", "cleaning", "hours"))):
        with k.placed(yaw=yaw):
            for i, name in enumerate(names):
                with k.placed(((i - 1) * .60, h * .50, d / 2 - .078)):
                    L.picture(k, name, .54, z=.010)
                    k.block((.58, .54 / .58 * .58 * 1.387 + .04, .010), (0, 0, .004), "oakwood", .003, skip="-z+z")


def sofa(k, w, h, d, s):
    """A deep sofa with round arms, in stripes."""
    k.block((w - .10, .34, d - .06), (0, .19, .02), "cherrywood", .03, skip="-y", grain="x")
    k.block((w - .30, h - .10, .26), (0, (h - .10) / 2 + .10, -d / 2 + .14), "weave:mint", .10, grain="x")
    for x in (-1, 1):
        k.block((.26, .50, d - .02), (x * (w / 2 - .13), .32, 0), "weave:mint", .12, skip="-y", grain="z")
        k.lathe([(.10, d / 2 - .012), (0, d / 2 - .002)], "brassy", (x * (w / 2 - .13), .46, 0), 14, rot_x(90))
    for i in range(3):
        k.block(((w - .54) / 3 - .01, .16, d - .30), ((i - 1) * (w - .54) / 3, .43, .10), ("weave:cream", "weave:mint", "weave:cream")[i], .06, grain="z")
        k.block(((w - .54) / 3 - .03, .34, .14), ((i - 1) * (w - .54) / 3, .62, -d / 2 + .32), ("weave:mint", "weave:cream", "weave:mint")[i], .06, rot_x(-10), grain="x")


def stall_things(f):
    """Shower heads in the four stalls, and a striped curtain drawn back at each."""
    for x in (-10.9, -9.0, -7.0, -5.0):
        k = f.maker(f"shower{x}")
        with k.placed((x, 0, N + T)):
            B.shower(k)
    for i, (a, b) in enumerate(((-11.7, -10.08), (-9.92, -8.08), (-7.92, -6.08), (-5.92, -4.3))):
        k = f.maker(f"curtain{i}")
        k.tube([(a, 2.06, -14.68), (b, 2.06, -14.68)], .014, "brassy", 6)
        t = np.linspace(0, 1, 6)
        x0, x1 = (a + .02, a + .44) if i % 2 else (b - .44, b - .02)
        striped(k, lambda u: np.stack([np.full(6, x0 + (x1 - x0) * u), 2.05 - 1.80 * t, -14.68 + .055 * np.sin(u * 26) + 0 * t], 1), ("weave:mint", "weave:cream"), 7, slack=lambda u, m: np.repeat(t[:, None] * .10, len(u), 1))


def cabin_wall(k, w, h, d, s):
    """Painted boards between two cabins, with a shelf-like cap and hooks."""
    n = round(w / .16)
    for i in range(n):
        k.block((w / n - .006, h - .04, d * .62), (-w / 2 + w / n * (i + .5), (h - .04) / 2, 0), "clapboard:lido" if i % 2 else "clapboard:white", .008, skip="-y", grain="y")
    k.block((w, .06, d), (0, h - .03, 0), "enamel:cream", .014, grain="x")
    k.block((w, .12, d * .9), (0, .06, 0), "enamel:deep", .010, skip="-y", grain="x")


def cabin_front(k, w, h, d, s):
    """The closed half of a cabin's front: slats, a number in brass and a round peephole."""
    k.block((w - .03, h - .02, d * .55), (0, h / 2 - .01, 0), "enamel:coral", .014, skip="-y", grain="y")
    for z in (-1, 1):
        for i in range(9):
            k.block((w - .20, .055, .022), (0, .30 + i * .085, z * (d * .275 + .004)), "enamel:coral", .008, rot_x(24 * z), grain="x")
        k.block((w - .10, .04, .02), (0, 1.14, z * d * .29), "enamel:cream", .006, grain="x")
        with k.placed((0, 1.62, z * d * .27), 0 if z > 0 else 180):
            k.lathe([(.15, 0), (.15, .02), (.12, .03), (.11, .012), (0, .012)], "brassy", (0, 0, 0), 20, rot_x(90))
            k.lathe([(.108, .014), (0, .016)], "frosted", (0, 0, 0), 20, rot_x(90))
    for x in (-1, 1):
        k.block((.07, h, d), (x * (w / 2 - .035), h / 2, 0), "enamel:cream", .012, skip="-y", grain="y")
    k.block((w, .08, d), (0, h - .04, 0), "enamel:cream", .012, grain="x")


def cafe_table(k, w, h, d, s):
    """Round, under a striped cloth that hangs to the floor."""
    r = np.array([w, d]) / 2
    a = np.linspace(0, TAU, 49)
    k.lathe([(1, h - .004), (.72, h + .001), (0, h + .002)], "weave:cream", sides=32, turn=np.diag([r[0], 1, r[1]]))
    t = np.linspace(0, 1, 5)
    for i in range(16):
        b = TAU * np.array([i, i + .5, i + 1]) / 16
        G = np.stack([np.stack([np.cos(q) * r[0] * (1 + .05 * t * (j != 1)), h - .004 - (h - .03) * t, -np.sin(q) * r[1] * (1 + .05 * t * (j != 1))], 1) for j, q in enumerate(b)], 1)[::-1]
        k.grid(G, ("weave:coral", "weave:cream")[i % 2], np.stack([np.broadcast_to(b * r[0], G.shape[:2]), np.repeat(t[::-1, None] * h, 3, 1)], -1))
    k.lathe([(.05, h), (.055, h + .01), (.03, h + .03), (.035, h + .12), (.02, h + .13)], "enamel:mint", (-.30, 0, -.20), 12)
    P.bush(k, (-.30, h + .20, -.20), .08, .08, "geranium-pink", 7, .13)


def bandstand(k, w, h, d, s):
    """A low stage with a rounded front in gold and coral."""
    k.block((w, h - .04, d), (0, (h - .04) / 2, 0), "enamel:coral", .02, skip="-y+y", grain="x")
    n = round(d / .13)
    for i in range(n):
        k.block((w + .03, .04, d / n - .004), (0, h - .02, -d / 2 + d / n * (i + .5)), "oakwood", .006, grain="x")
    for yaw, a, b in ((0, w, d), (270, d, w)):
        with k.placed(yaw=yaw):
            for i in range(round(a / .25)):
                x = -a / 2 + a / round(a / .25) * (i + .5)
                k.lathe([(.10, 0), (.10, .012), (.085, .024), (0, .026)], "brassy", (x, h * .46, b / 2), 16, rot_x(90))


def ice_counter(k, w, h, d, s):
    """Twelve tubs of ice cream under glass, in a counter with coral ribs."""
    n = round(w / .14)
    k.block((w - .06, .62, d - .06), (0, .31 + .10, 0), "enamel:cream", .02, skip="-y+y", grain="x")
    k.block((w - .10, .12, d - .10), (0, .06, 0), "fingertile:wine", .008, skip="-y", grain="x")
    for z in (-1, 1):
        for i in range(n):
            x = -w / 2 + w / n * (i + .5)
            k.lathe([(.055, .13), (.060, .15), (.060, .66), (.055, .68)], "enamel:coral" if i % 2 else "enamel:cream", (x, 0, z * (d / 2 - .06)), 10)
    k.block((w, .05, d), (0, .725, 0), "inox", .014, grain="x")
    y = h - .20
    k.quad((-w / 2 + .04, .752, d / 2 - .04), (w / 2 - .04, .752, d / 2 - .04), (w / 2 - .04, .752, -d / 2 + .04), (-w / 2 + .04, .752, -d / 2 + .04), "crushed ice")
    tones = ("cream", "coral", "leaf", "sun", "clay", "mint", "ember", "blue", "ice", "ochre", "red", "sky")
    for i in range(12):
        x, z = -w / 2 + w / 6 * (i % 6 + .5), (i // 6 - .5) * (d * .44)
        k.lathe([(.145, 0), (.155, .12), (.150, .12), (.140, .07), (0, .07)], "inox", (x, .755, z), 16)
        k.lathe([(.140, .08), (.12, .13), (.07, .17 + .02 * (i % 3)), (0, .175 + .02 * (i % 3))], "enamel:" + tones[i], (x, .755, z), 14, wobble=.07)
    for z in (-1, 1):
        k.quad(*[(x * z, q, z * (d / 2 - .012)) for x, q in ((-w / 2, .75), (w / 2, .75), (w / 2, h - .03), (-w / 2, h - .03))], "clear", normal=(0, 0, z))
        k.block((w, .035, .05), (0, h - .0175, z * (d / 2 - .025)), "brassy", .010, grain="x")
    for x in (-1, 1):
        k.quad(*[(x * (w / 2 - .012), q, x * z) for z, q in ((d / 2, .75), (-d / 2, .75), (-d / 2, h - .03), (d / 2, h - .03))], "clear", normal=(x, 0, 0))
        k.block((.05, .035, d - .10), (x * (w / 2 - .025), h - .0175, 0), "brassy", .010, grain="z")
        for z in (-1, 1):
            k.block((.035, h - .78, .035), (x * (w / 2 - .02), .75 + (h - .78) / 2, z * (d / 2 - .02)), "brassy", .008, skip="-y+y", grain="y")
    k.quad((-w / 2 + .05, h - .004, d / 2 - .05), (w / 2 - .05, h - .004, d / 2 - .05), (w / 2 - .05, h - .004, -d / 2 + .05), (-w / 2 + .05, h - .004, -d / 2 + .05), "clear")


def ice_blocks(k, w, h, d, s):
    """Blocks of ice as they came from the cart, with sawdust between them."""
    n, rows = round(w / .62), 2
    for j in range(rows):
        for i in range(n):
            q = k.r.uniform(-.02, .02, 2)
            k.block((w / n - .03, h / rows - .02, d - .06), (-w / 2 + w / n * (i + .5) + q[0], h / rows * (j + .5), q[1]), "ice", .045, rot_y(k.r.uniform(-1.6, 1.6)), skip="-y" if j == 0 else "")
    k.block((w, .02, d), (0, .01, 0), "straw", .004, skip="-y")


def larder(k, w, h, d, s):
    """Shelves of sorbet moulds and tin boxes, white with frost."""
    def fill(k, w, h, d):
        x = -w / 2 + .10
        while x < w / 2 - .10:
            if k.r.random() < .5:
                k.lathe([(.075, 0), (.085, .02), (.070, .12), (.045, .18), (.02, .21), (0, .21)], "coppery" if k.r.random() < .5 else "silvery", (x, 0, 0), 12, wobble=.05)
                x += .20
            else:
                a = k.r.uniform(.16, .24)
                k.block((a, min(h * .8, k.r.uniform(.12, .26)), d * .7), (x + a / 2 - .08, 0, 0), ("enamel:mint", "enamel:cream", "enamel:coral", "enamel:sun")[k.r.integers(4)], .015, foot=True)
                x += a + .05
    P.shelves(k, w, h, d, fill, "honey")


def folding_table(k, w, h, d, s):
    """For folding towels: thick boards on a closed chest, with piles that are done."""
    k.block((w, .07, d), (0, h - .035, 0), "oakwood", .016, grain="x")
    k.block((w - .10, h - .07, d - .10), (0, (h - .07) / 2, 0), "enamel:cream", .012, skip="-y+y", grain="x")
    for z in (-1, 1):
        for x in (-1, 0, 1):
            k.block((w / 3 - .10, h * .62, .02), (x * w * .31, h * .46, z * (d / 2 - .045)), "enamel:mint", .010, grain="y")
            k.lathe([(.022, 0), (.03, .014), (0, .024)], "brassy", (x * w * .31, h * .62, z * (d / 2 - .035)), 10, rot_x(90 * z))
    for i in range(5):
        k.block((.42, .05, .30), (w / 2 - .32, h + .026 + i * .05, -d / 2 + .28), ("weave:mint", "weave:cream", "weave:coral")[i % 3], .022, rot_y(k.r.uniform(-4, 4)), grain="x")


def sun_bed(k, w, h, d, s):
    ours(B.sun_bed)(k, w, h, d, s)


MAKERS = {"bandstand": bandstand, "bench": ours(B.bench), "boiler": ours(B.boiler), "cabin front": cabin_front, "cabin wall": cabin_wall, "café table": cafe_table, "counter": ours(B.counter), "fountain": fountain, "ice blocks": ice_blocks,
          "ice counter": ice_counter, "jetty": jetty, "lockers": ours(B.lockers), "notice board": notice_board, "paddling water": paddling, "panel": panel, "planter": planter, "post": post, "pump": ours(B.pump), "raft": raft, "rock": rock,
          "shelves": larder, "skylight": ours(B.skylight), "sofa": sofa, "stage": stage, "sun bed": sun_bed, "table": folding_table, "tank": ours(B.tank), "tent back": tent_side, "tent side": tent_side, "ticket desk": ours(B.ticket_desk),
          "towel stand": ours(B.towel_stand), "towels": ours(B.towels), "wash tubs": ours(B.wash_tubs)}


# ---------------------------------------------------------------- what hangs, stands and shines elsewhere


STROKES = {  # The letters of the name, in strokes: lines from point to point and arcs (middle, radius, from, to), one high and as wide as the number says.
    "C": (.80, [("arc", .46, .5, .42, 48, 312)]), "O": (.94, [("arc", .47, .5, .42, 0, 360)]), "R": (.72, [(.10, .06, .10, .94), ("arc", .32, .71, .22, -90, 90), (.10, .93, .32, .93), (.10, .49, .32, .49), (.34, .49, .62, .06)]),
    "A": (.86, [(.06, .06, .43, .94), (.43, .94, .80, .06), (.20, .34, .66, .34)]), "L": (.58, [(.10, .94, .10, .07), (.10, .07, .52, .07)]), "I": (.22, [(.11, .06, .11, .94)]), "D": (.80, [(.10, .06, .10, .94), ("arc", .28, .5, .43, -90, 90), (.10, .93, .28, .93), (.10, .07, .28, .07)]), " ": (.45, [])}


def big_letters(f):
    """The name of the house on its roof, taller than a child, with a glass tube along every stroke."""
    k = f.maker("letters")
    high, gap = 1.25, .12
    text = "CORAL LIDO"
    total = sum(STROKES[c][0] * high + gap for c in text) - gap
    y = TOP + .4 + .28
    x = -total / 2
    z = -10.35
    for c in text:
        wide, strokes = STROKES[c]
        for st in strokes:
            if st[0] == "arc":
                _, mx, my, r, a, b = st
                n = max(4, round(abs(b - a) / 15))
                t = np.radians(np.linspace(a, b, n + 1))
                line = np.stack([x + (mx + np.cos(t) * r) * high, y + (my + np.sin(t) * r) * high, 0 * t + z], 1)
            else:
                line = np.array([(x + st[0] * high, y + st[1] * high, z), (x + st[2] * high, y + st[3] * high, z)])
            for u, v in zip(line, line[1:]):
                d = (v - u) / np.linalg.norm(v - u) * .03
                k.beam(u - d, v + d, .16, .17, "enamel:coral", .02, up=np.cross((0, 0, 1), v - u))
            k.tube(line + (0, 0, .105), .020, "opal", 6, caps=True)
        if c != " ":
            for u in (.25, .75):
                k.beam((x + wide * high * u, TOP + .4, z - .04), (x + wide * high * u, y + .12, z - .04), .035, .035, "enamel:iron", .004)
        x += wide * high + gap
    for h in (.10, .22):
        k.tube([(-total / 2 - .1, TOP + .4 + h, z - .04), (total / 2 + .1, TOP + .4 + h, z - .04)], .022, "enamel:iron", 6, caps=True)


def dressing(f):
    stall_things(f)
    mk = lambda name, p: f.maker(f"{name}{p}")
    for p, face, w, reach, mats in (((18.2, 3.02, 8.0), "+z", 2.4, 1.0, ("weave:coral", "weave:cream")), ((-6.2, 3.02, -10.0), "+z", 2.1, .8, ("weave:mint", "weave:cream")), ((6.2, 3.02, -10.0), "+z", 2.1, .8, ("weave:coral", "weave:cream"))):
        k = mk("awning", p)
        with k.placed(p, FACE[face]):
            awning(k, w, reach, .42, mats)
    for p, face in (((-14, 1.30, -7.2), "+x"), ((13.5, 1.40, 7.45), "-x"), ((2.2, 1.35, -10.0), "+z"), ((-2.2, 1.35, -10.0), "+z"), ((E, 1.45, 8.9), "-x"), ((W, 1.45, 8.8), "+x")):
        k = mk("buoy", p)
        with k.placed(p, FACE[face]):
            ours(lambda k, *_: B.lifebuoy(k))(k, 0, 0, 0, None)
            k.block((.05, .10, .10), (0, .30, .05), "brassy", .010)
    for i, (p, face, n) in enumerate((((-14.3, 1.62, -1.4), "-x", 4), ((-4.3 + .15, 1.62, -12.9), "-x", 3), ((11.7, 1.62, -16.0), "-x", 3), ((-14.4, -1.35, 2.2), "-x", 4))):
        k = mk("hooks", p)
        with k.placed(p, FACE[face]):
            ours(lambda k, *_: B.robes(k, n, i))(k, 0, 0, 0, None)
    # Sunshades beside the sun beds and on the tea terrace.
    for x, y, z, mats in ((-18.9, UP, -4.4, ("weave:mint", "weave:cream")), (-18.9, UP, 1.0, ("weave:mint", "weave:cream")), (-15.2, UP, 5.6, ("weave:sun", "weave:cream")), (18.6, UP, 5.6, ("weave:coral", "weave:cream")), (16.2, UP, 6.6, ("weave:sun", "weave:cream"))):
        k = mk("parasol", (x, z))
        with k.placed((x, y, z)):
            k.lathe([(.24, 0), (.24, .06), (.10, .10), (.05, .12)], "stonework", sides=16)
            parasol(k, 1.35, 2.25, mats, 5)
    # Flags from the great letters to the beach, on two white masts that stand in the sand.
    k = f.maker("masts")
    for x in (-8.9, 7.9):
        k.lathe([(.16, 0), (.16, .10), (.07, .18), (.045, 6.4), (.09, 6.45), (0, 6.58)], "enamel:cream", (x, 0, 10.1), 12)
        for y in (1.0, 1.1, 1.2):
            k.lathe([(.066, y - .03), (.075, y), (.066, y + .03)], "enamel:coral" if x > 0 else "enamel:mint", (x, 0, 10.1), 12)
    pennants(k, (-3.6, TOP + .5, -10.1), (-8.9, 6.4, 10.1), 1.4, 34), pennants(k, (3.6, TOP + .5, -10.1), (7.9, 6.4, 10.1), 1.4, 34), pennants(k, (-8.9, 6.3, 10.1), (7.9, 6.3, 10.1), .9, 28)
    # A clock over the entrance arch, seen from the whole pool.
    k = f.maker("clock")
    with k.placed((0, UP + 2.36, -9.94)):
        clock(k, .40)
    with k.placed((2.75, 2.45, N + T)):
        clock(k, .26)
    # Pipes along the cellars, warm ones in copper.
    k = f.maker("pipes")
    x0, z0, x1, z1 = PASSAGES[2]
    for y, r, m in ((-.62, .07, "coppery"), (-.80, .045, "enamel:coral"), (-.93, .035, "enamel:mint")):
        k.tube([(PUMPS[0] + .3, y, PUMPS[1] + .12), (x0 - .12, y, PUMPS[1] + .12), (x0 - .12, y, z0 + .12), (x1 - .4, y, z0 + .12)], r, m, 10)
        k.tube([(LAUNDRY[0] + .12, y, LAUNDRY[1] + .3), (LAUNDRY[0] + .12, y, 4.1)], r, m, 10)
        for x in np.arange(x0 + .8, x1 - .5, 2.2):
            a = np.linspace(0, TAU, 11)
            k.tube(np.stack([0 * a + x, y + np.cos(a) * (r + .008), z0 + .12 + np.sin(a) * (r + .008)], 1), .010, "enamel:iron", 5)
    # Bougainvillea over the wall of the garden and beside the stairs.
    for i, (path, kinds, back) in enumerate(((((12.6, 0, N), (12.9, 1.4, N), (12.5, 2.5, N), (13.8, 2.85, N), (14.6, 2.75, N)), ("bougainvillea-0", "bougainvillea-1"), (0, 0, 1)), (((E, 0, -8.2), (E, 1.3, -7.9), (E, 2.6, -8.4), (E, 2.85, -10.4)), ("bougainvillea-0", "bougainvillea-1"), (-1, 0, 0)),
                                             (((W, 0, -9.0), (W, 1.5, -9.3), (W, 2.7, -9.0), (W, 2.8, -11.0)), ("bougainvillea-1", "ivy"), (1, 0, 0)), (((W, 0, 13.6), (W, 1.6, 13.5), (W, 2.8, 13.2)), ("bougainvillea-0", "ivy"), (1, 0, 0)), (((E, 0, 13.4), (E, 1.6, 13.3), (E, 2.8, 13.0)), ("bougainvillea-0", "bougainvillea-1"), (-1, 0, 0)))):
        P.climber(f.maker(f"climber{i}"), path, .035, kinds, 46, .5, .10, back)
    # Flat pillars and a cornice along the inside of the sea wall.
    k = f.maker("wall")
    for axis, at, sign, a, b in ((0, W, 1, N, SHORE), (0, E, -1, N, SHORE), (2, N, 1, W, E)):
        n = round((b - a) / 2.05)
        for i in range(n + 1):
            u = min(max(a + (b - a) * i / n, a + .13), b - .13)
            c = "coral" if axis == 0 and at > 0 or axis == 2 and u > 0 else "mint"
            hidden = axis == 0 and at < 0 and -8 < u < 9 or axis == 0 and at > 0 and -7 < u < 8 or axis == 2 and -12 < u < 12
            if hidden:
                continue
            size, p = ((.10, 2.44, .24), (at + sign * .05, 1.22, u)) if axis == 0 else ((.24, 2.44, .10), (u, 1.22, at + sign * .05))
            k.block(size, p, "stucco:" + c, .020, skip="-y", grain="y")
        for y, high, deep, mat in ((2.52, .12, .13, "stucco:white"), (2.79, .10, .10, "stonework")):
            for c0, c1 in (((N, -8), (9, SHORE)) if at == W and axis == 0 else ((N, -7), (8, SHORE)) if axis == 0 else ((W, -12), (12, E))):
                m, l = (c0 + c1) / 2, c1 - c0
                k.block((deep, high, l) if axis == 0 else (l, high, deep), (at + sign * deep / 2, y, m) if axis == 0 else (m, y, at + sign * deep / 2), mat, .025, skip=("-" if sign > 0 else "+") + "xyz"[axis], grain="z" if axis == 0 else "x")
    # A line of floats that says how far out one may swim.
    k = f.maker("floats")
    x = np.linspace(-19.5, 19.5, 40)
    k.tube(np.stack([x, 0 * x + SEA - .02, 22.4 + .10 * np.sin(x)], 1), .014, "rope", 5)
    for i, u in enumerate(x):
        if abs(u + 12.6) > 1.3:
            k.lathe([(0, -.13), (.07, -.10), (.10, 0), (.07, .10), (0, .13)], "enamel:coral" if i % 2 else "enamel:cream", (u, SEA, 22.4 + .10 * math.sin(u)), 9, rot_z(90))
    rooms(f)


# ---------------------------------------------------------------- what makes each room a place of its own


def ceiling_lines(k, x0, z0, x1, z1, y, mat):
    """Two raised lines round a ceiling, like the plaster of a ship's saloon."""
    for inset, wide in ((.34, .07), (.50, .03)):
        a, b, c, d = x0 + inset, z0 + inset, x1 - inset, z1 - inset
        for z in (b, d):
            k.block((c - a + wide, .022, wide), ((a + c) / 2, y - .010, z), mat, .006, skip="+y", grain="x")
        for x in (a, c):
            k.block((wide, .022, d - b - wide), (x, y - .010, (b + d) / 2), mat, .006, skip="+y", grain="z")


def rose(k, r, mat):
    """The plaster rings above a lamp. The origin is on the ceiling."""
    k.lathe([(0, -.03), (r * .30, -.03), (r * .34, -.012), (r * .56, -.012), (r * .60, -.028), (r * .74, -.028), (r * .78, -.010), (r * .94, -.010), (r, 0)], mat, sides=36)


def fan_light(k, r=.24):
    """A wall light like an open fan, of glass between brass ribs."""
    a = np.radians(np.linspace(12, 168, 9))
    out = lambda q: np.array([math.cos(q) * r, math.sin(q) * r, .05 + .05 * math.sin(q)])
    for p, q in zip(a, a[1:]):
        k.face([(0, 0, .07), out(p), out(q)], "opal", normal=(0, 0, 1))
    for p in a:
        k.beam((0, 0, .072), out(p) + (0, 0, .004), .012, .010, "brassy", .002)
    k.tube([out(p) for p in np.radians(np.linspace(12, 168, 17))], .008, "brassy", 5)
    k.lathe([(.055, -.05), (.06, .05), (.04, .09), (0, .10)], "brassy", (0, 0, 0), 14, rot_x(90))


def wall_mirror(k, w, h, mat="brassy"):
    """A mirror with cut corners. The origin is its middle, on the wall."""
    c = min(w, h) * .16
    p = [(-w / 2 + c, -h / 2), (w / 2 - c, -h / 2), (w / 2, -h / 2 + c), (w / 2, h / 2 - c), (w / 2 - c, h / 2), (-w / 2 + c, h / 2), (-w / 2, h / 2 - c), (-w / 2, -h / 2 + c)]
    k.face([(x, y, .018) for x, y in p], "mirror", normal=(0, 0, 1))
    for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
        k.beam((x0, y0, .015), (x1, y1, .015), .03, .035, mat, .008, up=(0, 0, 1))


def wall_shelf(k, w, fill, depth=.20):
    """A glass-edged board on two brackets, with things in a row on it."""
    k.block((w, .028, depth), (0, 0, depth / 2), "oakwood", .008, grain="x")
    for x in (-w * .38, w * .38):
        k.tube([(x, -.16, .012), (x, -.13, .10), (x, -.018, depth - .04)], .010, "brassy", 6)
    x = -w / 2 + .07
    while x < w / 2 - .06:
        x += fill(k, x, .014, depth / 2) + k.r.uniform(.02, .05)


def syrup(k, x, y, z):
    r, h = k.r.uniform(.034, .042), k.r.uniform(.24, .31)
    k.lathe([(r, 0), (r, h * .56), (r * .36, h * .76), (r * .36, h * .94), (0, h * .95)], ("enamel:coral", "enamel:mint", "enamel:sun", "enamel:deep", "enamel:wine")[k.r.integers(5)], (x, y, z), 10)
    k.lathe([(r + .002, h * .16), (r + .003, h * .44)], "enamel:cream", (x, y, z), 10)
    k.lathe([(r * .45, h * .93), (r * .45, h), (0, h)], "brassy", (x, y, z), 8)
    return r * 2


def sweets(k, x, y, z):
    """A jar of sweets with a brass lid."""
    r, h, tone = .075, k.r.uniform(.17, .22), ("coral", "mint", "sun", "cream", "clay", "ember")[k.r.integers(6)]
    k.lathe([(r * .94, .006), (r * .94, h * .72), (r * .5, h * .80), (0, h * .78)], "enamel:" + tone, (x + r - .04, y, z), 12, wobble=.05)
    k.lathe([(r, 0), (r, h * .9), (r * .8, h)], "clear", (x + r - .04, y, z), 14)
    k.lathe([(r * .86, h), (r * .86, h + .03), (.02, h + .04), (.02, h + .06), (0, h + .065)], "brassy", (x + r - .04, y, z), 14)
    return r * 2 + .02


def soap(k, x, y, z):
    a, h = k.r.uniform(.13, .19), k.r.uniform(.17, .27)
    k.block((a, h, .11), (x + a / 2 - .03, y + h / 2, z), ("enamel:mint", "enamel:cream", "enamel:sun", "enamel:coral")[k.r.integers(4)], .008, rot_y(k.r.uniform(-8, 8)), skip="-y")
    return a


def gauges(k, n):
    """Round dials on an enamelled board, with a valve below each."""
    w = n * .34 + .10
    k.block((w, .74, .04), (0, 0, .02), "enamel:deep", .016, skip="-z", grain="x")
    for i in range(n):
        x = -w / 2 + .05 + .34 * (i + .5)
        k.lathe([(.125, .03), (.125, .075), (.105, .085), (.100, .072)], "brassy", (x, .16, 0), 20, rot_x(90))
        k.lathe([(.102, .070), (0, .070)], "dial", (x, .16, 0), 20, rot_x(90))
        a = k.r.uniform(-2.0, 1.4)
        k.beam((x, .16, .076), (x + math.sin(a) * .08, .16 + math.cos(a) * .08, .076), .012, .005, "enamel:wine", .001)
        k.tube([(x, .04, .05), (x, -.52, .05)], .018, "coppery", 7)
        ring = np.linspace(0, TAU, 15)
        k.tube(np.stack([x + np.cos(ring) * .085, -.20 + np.sin(ring) * .085, 0 * ring + .13], 1), .013, "enamel:coral" if i % 2 else "enamel:sun", 6)
        for q in (0, 60, 120):
            c, s_ = math.cos(math.radians(q)) * .085, math.sin(math.radians(q)) * .085
            k.tube([(x - c, -.20 - s_, .13), (x + c, -.20 + s_, .13)], .008, "enamel:iron", 5)
        k.tube([(x, -.20, .05), (x, -.20, .14)], .014, "brassy", 6, caps=True)


def drying(k, a, b, n):
    """Striped towels on a line under the ceiling."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    long = np.linalg.norm(b - a)
    way = (b - a) / long
    out = np.cross(way, (0, 1, 0))
    dip = lambda s: a + (b - a) * s - np.array([0, .10 * 4 * s * (1 - s), 0])
    k.tube([dip(s) for s in np.linspace(0, 1, 13)], .008, "linen", 5)
    for i in range(n):
        mats = (("weave:mint", "weave:cream"), ("weave:coral", "weave:cream"), ("weave:sun", "weave:cream"))[i % 3]
        w, h, mid = .62 / long, k.r.uniform(.46, .58), (i + .5) / n
        v = np.linspace(0, 1, 5)
        striped(k, lambda u: np.stack([dip(mid + (u - .5) * w) - (0, h * q, 0) + out * (.014 + .03 * q * math.sin(u * 8 + i)) for q in v]), mats, 5, slack=lambda u, m: np.repeat(v[:, None] * .22, len(u), 1))


def mirror_ball(k, r=.24):
    """Hung over the dancers: little flat mirrors all round."""
    k.tube([(0, .40 + r, 0), (0, r, 0)], .010, "brassy", 5)
    k.lathe([(.06, r + .01), (.06, r - .02), (0, r + .04)], "brassy", sides=10)
    t = np.linspace(-82, 82, 10)
    for lo, hi in zip(t, t[1:]):
        n = max(6, round(18 * math.cos(math.radians((lo + hi) / 2))))
        for i in range(n):
            p = [np.array([math.cos(math.radians(e)) * math.cos(q), math.sin(math.radians(e)), -math.cos(math.radians(e)) * math.sin(q)]) * r for e, q in ((lo, TAU * i / n), (lo, TAU * (i + 1) / n), (hi, TAU * (i + 1) / n), (hi, TAU * i / n))]
            k.face(p, "silvery" if (i * 7 + n) % 3 else "mirror", normal=sum(p))


def basket(k, colours):
    """Flowers in a hanging basket on a curled bracket. The origin is on the wall."""
    k.tube([(0, .34, .01), (0, .42, .10), (0, .40, .30), (0, .34, .34)], .012, "enamel:iron", 6)
    k.tube([(0, .10, .01), (0, .24, .10), (0, .40, .22)], .009, "enamel:iron", 5)
    for q in (0, 120, 240):
        c = np.array([math.cos(math.radians(q)) * .15, 0, .34 + math.sin(math.radians(q)) * .15])
        k.tube([(0, .34, .34), c], .004, "enamel:iron", 4)
    k.lathe([(0, -.15), (.08, -.13), (.14, -.05), (.16, 0), (.15, 0)], "straw", (0, 0, .34), 12)
    P.bush(k, (0, .05, .34), .20, .15, colours, 22, .20)


def great_cone(k):
    """An ice cream cone as long as an arm, on a bracket over the door."""
    k.tube([(0, .20, .01), (0, .20, .42)], .016, "enamel:iron", 7)
    with k.placed((0, 0, .40)):
        k.lathe([(0, -.66), (.05, -.58), (.17, -.02), (.19, 0), (.19, .05), (.16, .06)], "enamel:ochre", sides=16)
        for i in range(8):
            for way in (-1, 1):
                t = np.linspace(.04, 1, 6)
                k.tube([(math.cos(TAU * i / 8 + way * v * 1.5) * (.175 * v + .006), -.62 + .60 * v, math.sin(TAU * i / 8 + way * v * 1.5) * (.175 * v + .006)) for v in t], .006, "enamel:clay", 4)
        for y, r, tone in ((.12, .19, "coral"), (.32, .165, "cream"), (.49, .13, "mint")):
            a = np.radians(np.linspace(-50, 90, 9))
            k.lathe([(max(0, r * math.cos(q)), y + r * .82 * math.sin(q)) for q in a], "enamel:" + tone, sides=16, wobble=.025)
        k.lathe([(0, .56), (.04, .58), (.05, .62), (.03, .665), (0, .67)], "enamel:red", sides=10)


def curtain(k, w, h, mats, gather=.6):
    """A heavy curtain that is drawn to one side. The origin is the middle of its rail, on the wall."""
    t = np.linspace(0, 1, 7)
    striped(k, lambda u: np.stack([np.full(7, (u - .5) * w) * (1 - (1 - gather) * np.exp(-((t - .62) / .16) ** 2)), -h * t, .09 + .045 * np.sin(u * w * 26) * (1 - .3 * np.exp(-((t - .62) / .16) ** 2))], 1), mats, w / .11, slack=lambda u, m: np.repeat(t[:, None] * .08, len(u), 1))
    k.tube([(-w / 2 - .06, .02, .09), (w / 2 + .06, .02, .09)], .016, "brassy", 7, caps=True)
    k.block((w * gather + .02, .05, .14), (0, -h * .62, .09), "enamel:sun", .02, grain="x")


def rooms(f):
    mk = lambda name, p: f.maker(f"{name}{p}")

    def on(make, p, face, *a, **b):
        k = mk(make.__name__, p)
        with k.placed(p, FACE[face]):
            make(k, *a, **b)
    dark = dict(hall="enamel:ochre", showers="enamel:mint", lockers="enamel:coral", cabins="enamel:mint", cafe="enamel:coral", parlour="enamel:coral", lounge="enamel:ochre", ballroom="brassy")
    for x0, z0, x1, z1, lo, hi, _, name in L.ROOMS:
        if name in dark:
            k = mk("ceiling", name)
            right = {"hall": 2.36, "cafe": 18.36}.get(name, x1)          # Stairs go up beside it.
            ceiling_lines(k, x0, z0, right, z1, hi, dark[name])
            for lamp in f.layout.lamps:
                p = lamp["at"] if isinstance(lamp, dict) else lamp[0]
                if x0 < p[0] < x1 and z0 < p[2] < z1 and lo < p[1] < hi:
                    with k.placed((p[0], hi, p[2])):
                        rose(k, .40, dark[name] if name != "ballroom" else "brassy")
    flat = lambda k, name, w: (k.block((w + .06, w * L.prints.shape(name) + .06, .022), (0, 0, .011), "oakwood", .006, skip="-z", grain="x"), L.picture(k, name, w, z=.026))
    # Entrance hall and sun lounge.
    for x in (-1.72, 1.72):
        on(basket, (x, 2.05, -10.0), "+z", ("geranium-red", "geranium-pink"))
    for x in (-3.0, 0.15):
        on(fan_light, (x, 2.15, N + T), "+z")
    rug(mk("rug", "lounge"), (-.9, UP, -13.5), 2.5, 1.7, "velvet")
    on(flat, (-1.5, UP + 1.72, N + T), "+z", "sunrise", 2.0)
    for x in (-3.0, .1):
        on(fan_light, (x, UP + 1.80, N + T), "+z")
    for x in (-3.5, -1.92, 1.92, 3.5):
        on(curtain, (x, UP + 2.38, -10.0 - T), "-z", .30, 1.9, ("weave:sun", "weave:cream"))
    on(flat, (-3.7, UP + 1.62, -15.3), "+x", "diver", .74)
    # Showers and lockers.
    for x in (-10.9, -9.0, -7.0, -5.0):                                  # The floors of the stalls are always wet.
        k = mk("wet", x)
        k.face([(x + math.cos(a) * r, .007, -15.7 - math.sin(a) * r * 1.05) for a, r in zip(np.linspace(0, TAU, 17)[:-1], k.r.uniform(.42, .62, 16))], "film", normal=(0, 1, 0))
    for x in (-7.9, -5.0 + .25):
        on(wall_mirror, (x, 1.50, -10.0 - T), "-z", .46, .74)
    on(wall_shelf, (-11.7, 1.35, -12.2), "+x", 1.1, soap)
    on(flat, (4.3, 1.55, -11.5), "+x", "fish", .86)
    on(wall_mirror, (4.3, 1.50, -14.0), "+x", .80, 1.10)
    on(lambda k: ours(lambda k, *_: B.robes(k, 4, 2))(k, 0, 0, 0, None), (4.3, 1.62, -12.8), "+x")
    # Cabins: a mirror and a towel in every one.
    for i, z in enumerate((-6.55, -4.25, -1.95, .35, 2.4)):
        on(wall_mirror, (-19.7, 1.52, z + .42), "+x", .36, .52, "enamel:cream")
        k = mk("towel", z)
        with k.placed((-19.7, 1.55, z - .35), 90):
            ours(lambda k, *_: B.robes(k, 2, i))(k, 0, 0, 0, None)
    # Café, parlour and ballroom.
    on(wall_mirror, (17.2, 1.95, 1.7), "-z", 1.7, .80)
    for y in (1.40, 1.08):
        on(wall_shelf, (17.2, y, 1.7), "-z", 1.7, syrup)
    on(clock, (15.6, 2.72, 1.7), "-z", .15)
    on(flat, (18.0, 1.90, -6.7), "+z", "fish", .72)
    on(basket, (13.8, 2.10, -3.2), "+x", ("herb", "daisy")), on(basket, (13.8, 2.10, -6.0), "+x", ("herb", "daisy"))
    on(wall_shelf, (18.72, 1.78, 2.3), "+z", 1.75, sweets), on(wall_shelf, (18.72, 2.16, 2.3), "+z", 1.75, sweets)
    on(great_cone, (13.5, 2.28, 6.72), "-x")
    on(mirror_ball, (16.4, TOP - .64, -4.6), "+z")
    k = mk("bulbs", 0)
    x0, z0, x1, z1 = 13.92, -6.58, 19.58, 1.58
    for a, b in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
        n = round(math.dist(a, b) / 1.15)
        a, b = np.array([a[0], 0, a[1]]), np.array([b[0], 0, b[1]])
        for i in range(n):
            t = np.linspace(0, 1, 7)
            p = a + (b - a) * ((i + t) / n)[:, None] + np.stack([0 * t, TOP - .13 - .16 * 4 * t * (1 - t), 0 * t], 1)
            k.tube(p, .006, "enamel:iron", 4)
            for q in p[[1, 3, 5]]:
                k.lathe([(0, -.085), (.026, -.066), (.032, -.045), (.018, -.015), (.014, 0)], "opal", q, 7)
    for z in (-3.9, -1.4, .9):
        on(fan_light, (19.7, UP + 1.80, z), "-x")
    on(fan_light, (16.7, UP + 1.80, -6.7), "+z")
    on(flat, (13.8 + 3.9, UP + 1.65, 1.7), "-z", "dance", .74)
    for z in (-6.55, -4.75):
        on(curtain, (19.7, UP + 2.45, z), "-x", .34, 2.05, ("weave:coral", "weave:sun"))
    k = mk("stars", 0)
    for i in range(70):
        x, z = k.r.uniform(14.4, 19.1), k.r.uniform(-6.1, 1.1)
        if math.hypot(x - 16.6, z + 2.4) > .5:
            r = k.r.uniform(.03, .075)
            a = np.arange(8) * TAU / 8 + k.r.uniform(0, 1)
            k.face([(x + math.cos(q) * r * (1 if j % 2 else .32), TOP - .005, z + math.sin(q) * r * (1 if j % 2 else .32)) for j, q in enumerate(a)], "brassy", normal=(0, -1, 0))
    # Below: gauges, a tile border along the pipes' passage, towels on lines and tongs for the ice.
    on(gauges, (5.5, LOW + 1.55, -14.4), "-x", 4), on(gauges, (-3.4, LOW + 1.55, -8.2), "-z", 3)
    on(flat, (PUMPS[2], LOW + 1.6, -9.5), "-x", "cleaning", .6)
    k = mk("border", 0)
    for a, b, name in (((5.5, -12.4), (17.2, -12.4), "waves coral"), ((15.4, -10.6), (5.5, -10.6), "waves coral"), ((-14.4, -3.4), (-9.35, -3.4), "waves mint"), ((-9.35, -1.7), (-14.4, -1.7), "waves mint")):
        d = np.sign(np.array([b[0] - a[0], 0]))
        z = a[1] + (.008 if d[0] > 0 else -.008)
        L.strip(k, (a[0], LOW + 1.11, z), (b[0], LOW + 1.11, z), name, .21)
    for x, name in ((7.4, "swim"), (12.8, "dance"), (10.1, "dive")):
        on(flat, (x, LOW + 1.78, -10.6), "-z", name, .5)
    on(flat, (-12.0, LOW + 1.75, -1.7), "-z", "cleaning", .5)
    for z in (-4.9, -3.0, 2.6):
        k = mk("line", z)
        drying(k, (-19.68, LOW + 2.50, z), (-14.42, LOW + 2.50, z), 6)
    on(wall_shelf, (-19.7, LOW + 1.72, -1.2), "+x", 1.6, soap)
    on(clock, (-17.0, LOW + 2.05, -6.0), "+z", .20)
    on(flat, (-15.4, LOW + 1.6, -6.0), "+z", "swim", .5)
    k = mk("tongs", 0)
    with k.placed((14.4, LOW + 1.75, -1.5), 90):
        k.block((1.0, .10, .03), (0, .12, .015), "oakwood", .008, skip="-z", grain="x")
        for i, x in enumerate((-.30, .02, .32)):
            k.tube([(x, .12, .03), (x, .10, .07), (x, .13, .09)], .008, "enamel:iron", 5)
            for s in (-1, 1):
                k.tube([(x + s * .02, .10, .05), (x - s * .035, -.10, .05), (x + s * .13, -.28, .05), (x + s * .11, -.42, .05), (x + s * .03, -.47, .05)], .010, "enamel:iron", 6)
    on(flat, (19.7, LOW + 1.65, 2.9), "-x", "flavours", .72)


def clock(k, r):
    k.lathe([(r * 1.16, 0), (r * 1.16, .05), (r * 1.08, .07), (r, .05)], "enamel:coral", (0, 0, 0), 32, rot_x(90))
    k.lathe([(r * 1.01, .045), (0, .045)], "dial", (0, 0, 0), 32, rot_x(90))
    for i in range(12):
        a = TAU * i / 12
        c = np.array([math.sin(a), math.cos(a), 0])
        k.beam(c * r * .74 + (0, 0, .05), c * r * .92 + (0, 0, .05), .03 if i % 3 == 0 else .014, .006, "enamel:iron", .001)
    for a, l, w in ((TAU * .31, .52, .036), (TAU * .70, .80, .022)):
        k.beam((0, 0, .056), (math.sin(a) * l * r, math.cos(a) * l * r, .056), w, .006, "enamel:iron", .001)
    k.lathe([(.03, .05), (.03, .066), (0, .07)], "brassy", (0, 0, 0), 12, rot_x(90))
