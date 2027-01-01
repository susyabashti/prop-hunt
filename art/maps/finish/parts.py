"""Pieces of a village, made from strips and sheets: windows, doors, roofs, lanterns, furniture and plants.

Most are made round the origin with their front towards +Z and their back at Z = 0, and put in place with
`Maker.placed`. Anything a player can walk past sticks out of its solid by 8 cm at most.
"""
import math

import numpy as np

from mesh import metres, rot_x, rot_y, rot_z, unit

TAU = 2 * math.pi
# Places on the foliage sheet: from the left, from the bottom, width, height.
SPRIGS = {name: (i / 4, j / 4, .25, .25) for name, i, j in (
    ("olive-0", 0, 0), ("olive-1", 1, 0), ("vine-0", 2, 0), ("vine-1", 3, 0), ("cypress-0", 0, 1), ("cypress-1", 1, 1), ("bougainvillea-0", 2, 1), ("bougainvillea-1", 3, 1),
    ("geranium-red", 0, 2), ("geranium-pink", 1, 2), ("daisy", 2, 2), ("herb", 3, 2), ("grass", 0, 3), ("ivy", 1, 3))}


def arc(x, y, r, a0, a1, n):
    a = np.radians(np.linspace(a0, a1, n + 1))
    return np.stack([x + r * np.cos(a), y + r * np.sin(a)], 1)


# ---------------------------------------------------------------- windows and doors


def shutter(k, w, h, paint, side=1, far=False):
    """Slats in a frame, lying open against the wall. Its corner is at the origin and it reaches along +X * side."""
    with k.placed(scale=(side, 1, 1)):
        d = .042
        if far:  # Too far away for anybody to see its slats.
            k.block((w, h, d), (w / 2, h / 2, d / 2 + .012), paint, .008, skip="-z", grain="y")
            for y in (h * .28, h * .74):
                k.block((w - .14, h * .38, .02), (w / 2, y, d + .012), paint, .008, skip="-z", grain="y")
            return
        for x in (.032, w - .032):
            k.block((.064, h, d), (x, h / 2, d / 2 + .012), paint, .008, skip="-z")
        rails = (.045, h * .5, h - .045)
        for y in rails:
            k.block((w - .12, .09, d * .9), (w / 2, y, d / 2 + .010), paint, .006, skip="-z-x+x")
        for lo, hi in zip(rails, rails[1:]):
            n = max(2, round((hi - lo - .09) / .075))
            step = (hi - lo - .09) / n
            for i in range(n):
                y = lo + .045 + step * i
                x0, x1 = .06, w - .06
                k.quad((x0, y, d + .004), (x1, y, d + .004), (x1, y + step * .96, .016), (x0, y + step * .96, .016), paint)
                k.quad((x0, y, .010), (x1, y, .010), (x1, y, d + .004), (x0, y, d + .004), paint)
        for y in (h * .16, h * .84):
            k.block((.10, .03, .012), (.05, y, d + .016), "iron", .003, skip="-z")


def surround(k, w, h, sill=True, sides=False, mat="trim"):
    """Stone sill and lintel round an opening whose lower middle is the origin. They reach a little into it, past the wall's own edge."""
    if sill:
        k.block((w + .34, .11, .20), (0, -.049, -.03), mat, .022, wonk=.03, grain="x", skip="-z")
    k.block((w + .30, .17, .16), (0, h + .077, -.02), mat, .022, wonk=.03, grain="x", skip="-z")
    if sides:
        n = max(2, round(h / .34))
        for s in (-1, 1):
            for i in range(n):
                b = .24 if i % 2 else .16
                k.block((b, h / n * .97, .15), (s * (w / 2 + b / 2), h / n * (i + .5), -.015), mat, .022, wonk=.03, skip="-z")


def flower_box(k, w, colours=("geranium-red", "geranium-pink"), hang=0):
    """A clay box on the sill with flowers spilling over its edge. The origin is the middle of its back, at the sill."""
    k.block((w, .19, .20), (0, .10, .11), "clay:pot", .02, grain="x")
    r, n = k.r, max(5, round(w / .085))
    m = n * 3
    row = np.arange(m) % 3  # Upright at the back, leaning out, and hanging over the front.
    x = (np.arange(m) + .5) / m * (w - .06) - w / 2 + .03 + r.uniform(-.02, .02, m)
    size = np.array([.25, .24, .21])[row] * r.uniform(.85, 1.15, m)
    ups = np.stack([r.uniform(-.5, .5, m), np.array([1.0, .95, -.70])[row] + r.uniform(-.2, .2, m), np.array([.0, .40, .75])[row]], 1)
    outs = np.stack([r.uniform(-.5, .5, m), np.array([.25, -.1, .6])[row], np.array([1.0, 1.0, .85])[row]], 1)
    stems = np.stack([x, np.array([.17, .07, .19])[row], np.array([.08, .19, .20])[row]], 1)
    shade = np.stack([x / w + r.uniform(-.4, .4, m), .75 + 0 * x, np.array([.4, .8, 1.0])[row]], 1)
    k.cards(stems, ups, outs, size, [SPRIGS[colours[i % len(colours)]] for i in range(m)], shade=unit_rows(shade))


def closed_window(k, w, h, paint, glow=False, flowers=None, shutters=True, open_=True, far=False):
    """A window on a wall that nobody can climb through. The origin is the lower middle of the opening."""
    if open_:
        k.quad((-w / 2, 0, .012), (w / 2, 0, .012), (w / 2, h, .012), (-w / 2, h, .012), "glow" if glow else "pane")
        for x in (0,) if far else (-w / 2 + .035, 0, w / 2 - .035):
            k.block((.07 if x else .05, h, .055), (x, h / 2, .035), "timber", .007, skip="-z")
        for y in (h * .52,) if far else (.035, h * .52, h - .035):
            k.block((w - .12, .055, .045), (0, y, .032), "timber", .006, skip="-z-x+x")
    surround(k, w, h)
    if shutters and open_:
        for s in (-1, 1):
            with k.placed((s * (w / 2 + .02), .01, 0)):
                shutter(k, w * .52, h - .02, paint, s, far)
    elif shutters:
        for s in (-1, 1):
            with k.placed((s * w / 2, .005, .02)):
                shutter(k, w / 2 - .006, h - .01, paint, -s, far)
    if flowers:
        with k.placed((0, 0, .06)):
            flower_box(k, w * .96, flowers)


def open_window(k, w, h, thick, paint, flowers=None, shutters=True, side=0):
    """Round a real opening through a wall whose outer face is at Z = 0 and inner face at Z = -thick."""
    surround(k, w, h)
    with k.placed((0, 0, -thick), 180):
        surround(k, w, h, mat="timber")
    for x in (-1, 1):  # Timber lining, thin enough not to matter to anyone who climbs through.
        k.block((.03, h, thick - .06), (x * (w / 2 - .015), h / 2, -thick / 2), "timber", .005, grain="y")
    if shutters:
        for s in ((-1, 1) if not side else (side,)):
            with k.placed((s * (w / 2 + .02), .01, 0)):
                shutter(k, w * .52, h - .02, paint, s)
    if flowers:
        with k.placed((0, -.24, .035)):
            flower_box(k, w * .9, flowers)


def voussoirs(k, w, spring, rise, depth, z, mat="trim", n=None, broad=.24, proud=.05):
    """Wedge stones over a flat or round arch, on both faces if `depth` says how thick the wall is."""
    half = w / 2
    R = (half * half + rise * rise) / (2 * rise)
    cy = spring + rise - R
    a = math.degrees(math.asin(min(1, half / R)))
    n = n or max(5, int(2 * a / 360 * TAU * R / .27) | 1)
    t = np.radians(np.linspace(90 + a, 90 - a, n + 1))
    for i in range(n):
        m, da = (t[i] + t[i + 1]) / 2, abs(t[i + 1] - t[i])
        key = i == n // 2
        b = broad * (1.25 if key else 1)
        r = R + b / 2
        turn = rot_z(math.degrees(m) - 90)
        k.block(((R + b * .5) * da * .97, b, depth + 2 * proud), (r * math.cos(m), cy + r * math.sin(m), z), mat, .022, turn, wonk=.03, grain="x", taper=1 + b * da * .4 / max((R + b * .5) * da, .1))
    return R, cy, a


def arch(k, w, h, thick, wall, rise=None, stones=True, front=(0, 0), back=(0, 0), inner=None, reach=.022):
    """Rounds the top of an opening in a wall: fills its corners, and frames it in stone on both sides.

    The origin is the middle of the opening's foot on the outer face. The wall runs back to -thick. `front` and
    `back` say where the wall's picture is at the origin, so that it runs on over the filled corners. `inner` is what
    the back of the wall is made of, if that differs. `reach` is how far the stones reach into the opening.
    """
    rise = rise or min(w / 2, .45)
    spring = h - rise
    half = w / 2
    R = (half * half + rise * rise) / (2 * rise)
    cy = h - R
    x = np.linspace(-half, half, 17)
    y = cy + np.sqrt(np.maximum(R * R - x * x, 0))
    size = metres(wall)
    for z, s, (u0, v0), mat in ((0, 1, front, wall), (-thick, -1, back, inner or wall)):
        P = np.stack([np.stack([x, y, np.full_like(x, z)], 1), np.stack([x, np.full_like(x, h), np.full_like(x, z)], 1)])
        uv = np.stack([P[..., 0] * s / size + u0, v0 - P[..., 1] / size], -1)
        k.mesh.put(mat, P, np.tile((0, 0, s), (34, 1)), uv, _strip(17, s < 0))
    P = np.stack([np.stack([x, y, np.full_like(x, 0)], 1), np.stack([x, y, np.full_like(x, -thick)], 1)])
    n = np.stack([-x / R, -(y - cy) / R, 0 * x], 1)
    uv = np.stack([P[..., 2] / size, P[..., 0] / size], -1)
    k.mesh.put(wall, P, np.concatenate([n, n]), uv, _strip(17, True))
    if stones:
        voussoirs(k, w, spring, rise, thick, -thick / 2)
        jambs(k, w, spring, thick, reach=reach)


def _strip(n, flip):
    a = np.arange(n - 1)
    t = np.concatenate([np.stack([a, a + 1, a + n + 1], 1), np.stack([a, a + n + 1, a + n], 1)])
    return t[:, ::-1] if flip else t


def jambs(k, w, h, thick, mat="trim", proud=.05, reach=.022):
    """Dressed stones up both sides of an opening, right through the wall, a little proud of it on both faces."""
    n = max(2, round(h / .36))
    for s in (-1, 1):
        for i in range(n):
            b = .30 if i % 2 else .20
            k.block((b - .002 + reach, h / n * .97, thick + 2 * proud), (s * (w / 2 + b / 2 - .001 - reach / 2), h / n * (i + .5), -thick / 2), mat, .022, wonk=.025, grain="x")


def door_leaf(k, w, h, paint, boards=5, round_top=True):
    """A planked door with iron straps, its lower middle at the origin."""
    r = w / 2
    for i in range(boards):
        u = (i - (boards - 1) / 2) * w / boards
        top = h - (r - math.sqrt(max(0, r * r - u * u))) * .55 if round_top else h
        k.block((w / boards * .975, top, .045), (u, top / 2, .024), paint, .009, skip="-z-y")
    for y in (h * .20, h * .66):
        k.block((w * .94, .08, .014), (0, y, .053), "iron", .004, skip="-z")
        for i in range(boards):
            k.block((.03, .03, .012), ((i - (boards - 1) / 2) * w / boards, y, .064), "iron", .006, skip="-z")
    with k.placed((w * .30, h * .45, .058)):
        k.tube(arc(0, 0, .055, 0, 360, 14) @ np.array([[1, 0, 0], [0, 1, 0]]) + (0, -.05, .012), .009, "brass", 6)
        k.lathe([(0, 0), (.035, 0), (.03, .015), (0, .02)], "brass", sides=10, turn=rot_x(90))


def closed_door(k, w, h, paint, stones=True):
    """A shut door in the front of a house that nobody can enter."""
    door_leaf(k, w - .02, h, paint, max(4, round(w / .22)))
    if stones:
        voussoirs(k, w, h - w * .275, w * .275, 0, 0, proud=.075)
        n = 5
        for s in (-1, 1):
            for i in range(n):
                b = .30 if i % 2 else .20
                g = (h - w * .275) / n
                k.block((b, g * .97, .15), (s * (w / 2 + b / 2 - .01), g * (i + .5), 0), "trim", .022, wonk=.03, grain="x", skip="-z")


# ---------------------------------------------------------------- stone along walls


def foot_stones(k, length, mat="stone", proud=.055, high=(.30, .42)):
    """A row of rough stones along the foot of a wall, from X = 0 to `length`."""
    x, r = 0, k.r
    while x < length - .02:
        w = r.uniform(.36, .66)
        if length - x - w < .25:
            w = length - x
        h = r.uniform(*high)
        k.block((w * .975, h, proud + .04), (x + w / 2, h / 2 - .01, proud / 2 - .02), mat, .024, wonk=.05, grain="x", skip="-y-z")
        x += w


def foot_row(k, w, d):
    """Rough stones along the front of a block whose front is +Z."""
    with k.placed((-w / 2, 0, d / 2)):
        foot_stones(k, w, high=(.20, .28))


def corner_stones(k, height, foot=.4, mat="stone", proud=.05, high=.29):
    """Stones up an outer corner. The corner is the origin, the walls run along -X and -Z."""
    n = max(1, round((height - foot) / high))
    g = (height - foot) / n
    r = k.r
    for i in range(n):
        if r.random() < .10 and 0 < i < n - 1:
            continue
        a, b = (.44, .27) if i % 2 else (.27, .44)
        k.block((a, g * .965, b), (proud - a / 2, foot + g * (i + .5), proud - b / 2), mat, .024, wonk=.05, grain="x" if a > b else "z")


def band(k, length, mat="trim", high=.16, proud=.06):
    """A moulded course of stone along a wall, from X = 0 to `length`, its middle at Y = 0."""
    n = max(1, round(length / 1.1))
    g = length / n
    for i in range(n):
        k.block((g * .99, high, proud + .04), (g * (i + .5), 0, proud / 2 - .02), mat, .022, wonk=.012, grain="x", skip="-z")
        k.block((g, .05, proud * .5 + .04), (g * (i + .5), -high / 2 - .02, proud * .25 - .02), mat, .012, grain="x", skip="-z")


def coping(k, length, thick, mat="trim", over=.045, high=.10):
    """Flat stones along the top of a low wall, from X = 0 to `length`. The top of the wall is Y = 0 and its middle Z = 0."""
    n = max(1, round(length / .95))
    for i in range(n):
        g = length / n
        k.block((g * .985, high, thick + 2 * over), (g * (i + .5), .012 - high / 2, 0), mat, .024, wonk=.02, grain="x", skip="")


def bare_bricks(k, rows=(3, 4, 5, 4, 2)):
    """A patch where the plaster has come off and the bricks show."""
    r = k.r
    for j, m in enumerate(rows):
        for c in range(m):
            k.block((.215, .072, .05), ((c - (m - 1) / 2 + (j % 2) * .5) * .235 + r.uniform(-.006, .006), j * .088, .006), "brickred", .010, wonk=.05, grain="x", skip="-z")


# ---------------------------------------------------------------- roofs


def _barrel(segments, r0, r1, length, up, thick=.02):
    """One curved clay tile, lying along +Z from its lower end, with a cut edge there."""
    a = np.linspace(math.pi, 0, segments + 1)
    c, s = np.cos(a), np.sin(a) * (1 if up else -1)
    rows = [(r0, 0), (r1, length)]
    P = np.array([[(x * r, y * r * .92, z) for x, y in zip(c, s)] for r, z in rows])
    n = np.stack([c, s if up else -s * -1, 0 * c], 1)
    n = n if up else -n
    N = np.stack([n, n])
    u = np.linspace(0, 1, segments + 1)
    uv = np.stack([np.stack([u, np.full_like(u, 0)], 1), np.stack([u, np.full_like(u, 1)], 1)])
    T = _strip(segments + 1, up)
    P, N, uv = P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2)
    T = np.asarray(T)
    f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    bad = (f * N[T[:, 0]]).sum(1) < 0
    T[bad] = T[bad][:, ::-1]
    if up:  # The thick lower end, which is what people see from the street.
        i = len(P)
        inner = r0 - thick
        E = np.concatenate([np.stack([c * r0, s * r0 * .92, 0 * c], 1), np.stack([c * inner, s * inner * .92, 0 * c], 1)])
        t = np.asarray(_strip(segments + 1, False)) + i
        P = np.concatenate([P, E])
        N = np.concatenate([N, np.tile((0, 0, -1), (len(E), 1))])
        uv = np.concatenate([uv, np.stack([np.tile(u, 2), np.repeat([.0, .08], segments + 1)], 1)])
        f = np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]])
        t[f[:, 2] > 0] = t[f[:, 2] > 0][:, ::-1]
        T = np.concatenate([T, t])
    return P, N, uv, T


def _hollow(tile, segments, thick=.02):
    """The inside of a tile that is open below. It meets the outside at the long edges."""
    P, N, uv, T = tile
    n = 2 * (segments + 1)
    T = T[(T < n).all(1)]
    return P[:n] - N[:n] * thick * N[:n, 1:2], -N[:n], uv[:n], T[:, ::-1]


UP, DOWN = _barrel(6, .118, .102, .44, True), _barrel(4, .112, .112, .44, False)
HOLLOW = _hollow(UP, 6)


def tiles(k, width, length, narrow=0.0, eave=True, patch=8, lift=.0):
    """A slope of barrel tiles. It starts at the origin, is `width` wide along X and climbs along +Z of its own frame, lying flat.

    `narrow` is how much less wide it is at the top, for hipped roofs. Tilt it with `placed(turn=...)`.
    """
    r = k.r
    cols = max(2, round(width / .27))
    rows = max(1, int(np.ceil((length - .06) / .36)))
    pitch = (length - .06) / rows
    sp = width / cols
    for base, up in ((UP, True), (DOWN, False)):
        for first in range(0, cols + 1, patch):
            places, turns, shift, hollow = [], [], [], []
            for c in range(first, min(first + patch, cols + (1 if up else 0))):
                for j in range(rows):
                    x = -width / 2 + sp * (c + (0 if up else .5))
                    if narrow and abs(x) > width / 2 - narrow / 2 * (j + .3) / rows:
                        continue
                    places.append((x + r.uniform(-.007, .007), (.075 if up else .055) + r.uniform(0, .008) + lift, j * pitch + r.uniform(-.018, .018)))
                    turns.append(rot_y(r.uniform(-2, 2)) @ rot_x(2.2 + r.uniform(-.8, .8)) @ np.diag([sp / .27, 1, pitch / .36]))
                    cell = r.integers(0, 8) if r.random() < .8 else r.integers(0, 2)
                    shift.append(((cell % 4 + .06) / 4, (cell // 4 + .04) / 2))
                    hollow.append(up and (j == 0 or c in (0, cols)))  # Those that people can look into from below.
            if places:
                p, n, uv, t = base
                k.stamp((p, n, uv * (.22, .46), t), "clay", turns, places, shift)
            if any(hollow):
                p, n, uv, t = HOLLOW
                k.stamp((p, n, uv * (.22, .46), t), "clay", *(np.array(each)[hollow] for each in (turns, places, shift)))
    if eave:
        under_roof(k, width, length, lift, .62)


def under_roof(k, width, length, lift=0.0, reach=None, tiled=True):
    """Boards on rafters below the tiles. The rafters are as long as the roof, or only show `reach` of their ends.

    Along its sides stand boards. Below tiles they reach up into the outermost ones, so that nobody sees daylight in between.
    """
    y, w, l = -.09 + lift, width / 2 + (.06 if tiled else -.02), length - .02
    low, high = -.08, .19 if tiled else .12
    size = metres("planks")
    for n, c in ((-1, [(-w, y, .02), (w, y, .02), (w, y, l), (-w, y, l)]), (1, [(-w, y + .05, l), (w, y + .05, l), (w, y + .05, .02), (-w, y + .05, .02)])):
        k.mesh.put("planks", c, [(0, n, 0)] * 4, [(x / size, z / size) for x, _, z in c], [[0, 1, 2], [0, 2, 3]])
    for x in (-w, w):
        k.block((.05, high - low, length), (x, y + (low + high) / 2, length / 2), "timber", .010, grain="z")
    k.block((2 * w if tiled else width, .10, .05), (0, y + .03, .02), "timber", .010, grain="x")
    n = max(2, round(width / (.55 if reach else .8)))
    long = min(reach or length, length) - .04
    for i in range(n):
        k.block((.09, .11, long), (-width / 2 + .16 + (width - .32) * i / (n - 1), y - .055, .03 + long / 2), "timber", .012, grain="z")


def ridge(k, a, b):
    """A row of tiles along the top of a roof."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    L = np.linalg.norm(b - a)
    n = max(1, round(L / .38))
    z = unit(b - a)
    x = unit(np.cross((0, 1, 0), z))
    m = np.stack([x, np.cross(z, x), z], 1)
    p, nn, uv, t = UP
    for first in range(0, n, 10):
        i = np.arange(first, min(n, first + 10))
        cell = k.r.integers(0, 8, len(i))
        k.stamp((p, nn, uv * (.22, .46), t), "clay", [m @ rot_x(1.5) @ np.diag([1.25, 1.25, L / n / .38])] * len(i), a + z * (i[:, None] * L / n), np.stack([(cell % 4 + .06) / 4, (cell // 4 + .04) / 2], 1))


# ---------------------------------------------------------------- iron, light and cloth


def lantern(k, reach=.34, drop=.0):
    """A wall lantern. The origin is on the wall, where its light hangs `reach` in front of it."""
    k.block((.09, .30, .03), (0, .13, .015), "iron", .008)
    t = np.linspace(0, 1, 9)
    k.tube(np.stack([0 * t, .22 + .16 * np.sin(t * math.pi * .8), .02 + (reach - .02) * t], 1), .014, "iron", 6)
    k.tube(np.stack([0 * t, .06 + .22 * t * t, .02 + reach * .55 * t], 1), .010, "iron", 6)
    with k.placed((0, 0, reach)):
        lamp(k)


def lamp(k):
    """The lantern itself, its flame at the origin."""
    k.lathe([(.14, .165), (.12, .20), (.045, .25), (.03, .27), (.03, .30), (0, .31)], "brass", sides=6)
    k.lathe([(0, .165), (.14, .165)], "brass", sides=6)
    k.lathe([(0, -.19), (.03, -.175), (.10, -.155), (.118, -.13), (.09, -.122)], "brass", sides=6)
    for i in range(6):
        a = TAU * i / 6
        k.beam((math.cos(a) * .102, -.13, math.sin(a) * .102), (math.cos(a) * .118, .17, math.sin(a) * .118), .016, .016, "brass", .003)
    k.lathe([(0, -.125), (.090, -.125), (.104, .165)], "glow", sides=6)


def hanging_lantern(k, drop):
    """Hangs from a ceiling `drop` above its flame."""
    k.lathe([(0, drop - .03), (.05, drop - .03), (.06, drop), (0, drop)], "iron", sides=10)
    k.tube([(0, .30, 0), (0, drop - .02, 0)], .010, "iron", 5)
    lamp(k)


def rail(k, a, b, height, mat="iron"):
    """An iron railing between two feet. Its bars stay upright on a slope."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    L = np.linalg.norm((b - a)[[0, 2]])
    d = (b - a) / L
    up = np.array([0, 1., 0])
    k.tube([a + up * (height - .022), (a + b) / 2 + up * (height - .022), b + up * (height - .022)], .022, "iron", 7, caps=True)
    k.tube([a + up * .09, b + up * .09], .013, "iron", 6)
    k.tube([a + up * (height - .16), b + up * (height - .16)], .010, "iron", 5)
    n = max(2, round(L / .125))
    for i in range(n + 1):
        p = a + d * L * i / n
        post = i in (0, n)
        k.tube([p + up * (0 if post else .09), p + up * (height - .02)], .018 if post else .0095, "iron", 6 if post else 5)
        if i < n and i % 2 == 0:
            q = p + d * L / n / 2 + up * (height - .09)
            t = np.linspace(0, TAU, 11)
            k.tube(q + np.outer(np.cos(t), d) * L / n * .42 + np.outer(np.sin(t), up) * .052, .007, "iron", 5)


def awning(k, w, reach, drop, cloth, arms=True):
    """Striped canvas from a wall, sagging between its arms, with a scalloped front. The origin is the middle of its top edge."""
    n = max(2, round(w))
    cols, rows = round(w / .1), 10
    u, v = np.linspace(0, 1, cols + 1), np.linspace(0, 1, rows + 1)
    U, V = np.meshgrid(u, v)
    sag = np.sin(math.pi * ((U * n) % 1)) * .05
    top = np.stack([-w / 2 + w * U, -drop * V - (sag + .05) * np.sin(math.pi * V * .9), .03 + reach * V], -1)
    lip = np.array([0, .5, 1])[:, None]
    scallop = .10 + .09 * np.abs(np.sin(math.pi * u * round(w / .2)))
    front = np.stack([np.broadcast_to(-w / 2 + w * u, (3, cols + 1)), -drop - lip * scallop - .05 * math.sin(math.pi * .9), np.broadcast_to(.03 + reach + .015 * lip, (3, cols + 1))], -1)
    _cloth(k, top, cloth, w, reach, slack=.35 * reach * np.sin(math.pi * V) * (.5 + .5 * np.sin(math.pi * ((U * n) % 1))))
    _cloth(k, front, cloth, w, .2, slack=2 * lip * scallop)
    if arms:
        k.tube([(-w / 2, -drop - .03, reach), (w / 2, -drop - .03, reach)], .018, "iron", 6)
        for s in (-1, 1):
            t = np.linspace(0, 1, 6)
            k.tube(np.stack([np.full(6, s * (w / 2 - .05)), -drop - .62 + .58 * t ** 1.6, .02 + reach * .95 * t], 1), .013, "iron", 5)


def _cloth(k, P, cloth, wide, deep, both=True, slack=None):
    """A sheet of striped cloth, seen from both sides. Stripes run across its columns."""
    sheet, row = "cloth", ("red", "green", "yellow", "blue").index(cloth)
    rows, cols = P.shape[:2]
    s, t = np.meshgrid(np.linspace(0, wide / 2, cols), np.linspace(.02, min(deep / 2, .23), rows))
    uv = np.stack([s, 1 - (row * .25 + .01 + t)], -1)
    if both:
        two_sided(k, P, sheet, uv, slack=slack)
    else:
        k.grid(P, sheet, uv, slack=slack)


def two_sided(k, P, mat, uv, thick=.006, slack=None):
    """Cloth: a sheet for each side, each in front of the other as seen from its own side."""
    n = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0) if len(P) > 2 else np.broadcast_to(P[-1] - P[0], P.shape))
    n *= thick / 2 / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    k.grid(P + n, mat, uv, slack=slack)
    k.grid(P - n, mat, uv, flip=True, slack=slack)


def canopy(k, w, d, cloth, height=2.35, rise=.42):
    """The peaked cloth over a market stall, on top of its poles. The origin is on the ground under its middle."""
    cols, rows = round(w / .1), 8
    for s in (-1, 1):
        u, v = np.meshgrid(np.linspace(0, 1, cols + 1), np.linspace(0, 1, rows + 1))
        P = np.stack([s * (-w / 2 + w * u), height + rise * (1 - v) - .04 * np.sin(math.pi * v) - .03 * np.sin(math.pi * u), s * d / 2 * v], -1)
        _cloth(k, P, cloth, w, d / 2, slack=.15 * d * np.sin(math.pi * v) * np.sqrt(np.abs(np.sin(math.pi * u))))
        x = np.linspace(0, 1, cols + 1)
        lip = np.array([0, .5, 1])[:, None]
        fall = .10 + .08 * np.abs(np.sin(math.pi * x * round(w / .2)))
        F = np.stack([np.broadcast_to(s * (-w / 2 + w * x), (3, cols + 1)), height - .03 * np.sin(math.pi * x) - lip * fall, np.broadcast_to(s * (d / 2 + .01 * lip), (3, cols + 1))], -1)
        _cloth(k, F, cloth, w, .2, slack=2 * lip * fall)
    for s in (-1, 1):  # Gable ends.
        for out in (s, -s):  # Two faces a little apart, or each would lie in the other's shadow.
            x = s * w / 2 + out * .004
            tri = [(x, height, -d / 2), (x, height, d / 2), (x, height + rise, 0)]
            row = ("red", "green", "yellow", "blue").index(cloth)
            uv = np.array([(0, 1 - row * .25 - .02), (d / 2, 1 - row * .25 - .02), (d / 4, 1 - row * .25 - .22)])
            k.mesh.put("cloth", tri, [(out, 0, 0)] * 3, uv, [[0, 2, 1]] if out > 0 else [[0, 1, 2]])
    k.tube([(-w / 2, height + rise - .03, 0), (w / 2, height + rise - .03, 0)], .025, "timber", 6)
    for x in (-w / 2, w / 2):
        for z in (-1, 1):
            k.beam((x * .985, height - .01, z * d / 2 * .98), (x * .985, height + rise - .05, 0), .04, .04, "timber", .008)
    for z in (-1, 1):
        k.beam((-w / 2, height - .03, z * d / 2 * .98), (w / 2, height - .03, z * d / 2 * .98), .045, .045, "timber", .008)


# ---------------------------------------------------------------- furniture that fills its solid


def boards(k, w, h, n, mat, z=0.0, upright=True, gap=.985, thick=.035):
    """A panel of boards facing +Z, its lower middle at the origin."""
    for i in range(n):
        if upright:
            k.block((w / n * gap, h, thick), (-w / 2 + w / n * (i + .5), h / 2, z - thick / 2), mat, .007, skip="-z", grain="y")
        else:
            k.block((w, h / n * gap, thick), (0, h / n * (i + .5), z - thick / 2), mat, .007, skip="-z", grain="x")


def slab_top(k, w, d, y, thick=.07, over=.03, mat="oak", n=None):
    """Thick boards side by side, their top at height y."""
    n = n or max(2, round((d + 2 * over) / .23))
    g = (d + 2 * over) / n
    for i in range(n):
        k.block((w + 2 * over, thick, g * .985), (0, y - thick / 2, -d / 2 - over + g * (i + .5)), mat, .012, grain="x", wonk=.01)


def counter(k, w, h, d, mat="timber", top="oak", rail_=True, low=.0):
    """A boarded counter, closed on all four sides."""
    e = .02
    slab_top(k, w, d, h, mat=top)
    for yaw, a, b in ((0, w, d), (180, w, d), (90, d, w), (270, d, w)):
        with k.placed((0, 0, 0), yaw):
            with k.placed((0, low, b / 2 - e)):
                boards(k, a - 2 * e - .10, h - .06 - low, max(2, round(a / .22)), mat, z=-.012)
                for s in (-1, 1):
                    k.block((.10, h - .07 - low, .05), (s * (a / 2 - e - .05), (h - .07 - low) / 2, -.02), mat, .010, skip="-z")
                k.block((a - 2 * e - .2, .10, .035), (0, .06, -.004), mat, .008, skip="-z")
                k.block((a - 2 * e - .2, .08, .035), (0, h - .12 - low, -.004), mat, .008, skip="-z")


def cupboard(k, w, h, d, mat="oak", paint=None):
    """Doors with panels and a moulded top, its back against the wall."""
    slab_top(k, w, d, h, thick=.055, over=.03, mat=mat, n=max(2, round(d / .3)))
    k.block((w - .02, .10, d - .02), (0, .05, 0), mat, .012, skip="-y")
    n = max(1, round(w / .62))
    face = paint or mat
    for yaw, a, b, m in ((0, w, d, n), (90, d, w, 1), (270, d, w, 1), (180, w, d, n)):
        with k.placed((0, 0, 0), yaw):
            for i in range(m):
                g = (a - .04) / m
                x = -a / 2 + .02 + g * (i + .5)
                z = b / 2 - .02
                k.quad((x - g / 2, .1, z - .02), (x + g / 2, .1, z - .02), (x + g / 2, h - .05, z - .02), (x - g / 2, h - .05, z - .02), face)
                for s in (-1, 1):
                    k.block((.07, h - .17, .03), (x + s * (g / 2 - .042), .1 + (h - .15) / 2, z - .008), face, .008, skip="-z")
                for y in (.145, h - .105):
                    k.block((g - .16, .08, .028), (x, y, z - .009), face, .008, skip="-z-x+x")
                if yaw == 0:
                    k.lathe([(0, 0), (.012, 0), (.012, .015), (.022, .025), (.018, .04), (0, .045)], "brass", (x + (g / 2 - .05) * (1 if i % 2 == 0 else -1), h * .55, z + .006), 8, rot_x(90))


def shelves(k, w, h, d, stock="bread", mat="oak"):
    """Open shelves with a back, their front at +Z, filled with things that belong to the furniture.

    `stock` is bread, jars or mixed, or a function that fills one place: it gets the maker, set down in the middle of the
    place's floor, and how wide, high and deep the place is.
    """
    deep = min(d * .6, .34)
    k.block((w, h, d - deep), (0, h / 2, -deep / 2), mat, .01, skip="-y", grain="y")
    n = max(2, round(h / .48))
    m = max(1, round(w / 1.1))
    for i in range(m + 1):
        k.block((.055, h - .05, deep), (-w / 2 + .0275 + (w - .055) * i / m, (h - .05) / 2, d / 2 - deep / 2), mat, .008, skip="-z")
    for j in range(n + 1):
        y = .05 + (h - .075) * j / n
        k.block((w + (.05 if j == n else -.012), .05, deep + (.03 if j == n else 0)), (0, y, d / 2 - deep / 2 + (.015 if j == n else 0)), mat, .010, skip="-z", grain="x")
    r = k.r
    for j in range(n):
        y = .076 + (h - .075) * j / n
        room = (h - .075) / n - .06
        if callable(stock):
            for i in range(m):
                with k.placed((-w / 2 + .0275 + (w - .055) * (i + .5) / m, y, d / 2 - deep / 2)):
                    stock(k, (w - .055) / m - .06, room, deep)
            continue
        x = -w / 2 + .14
        while x < w / 2 - .14:
            z = d / 2 - deep * .5
            if min(abs(x + w / 2 - .0275 - (w - .055) * i / m) for i in range(m + 1)) < .10:
                x += .06
                continue
            pick = r.random()
            if stock == "jars" or stock == "mixed" and pick < .6:
                s, ht = r.uniform(.055, .085), min(room * .9, r.uniform(.16, .30))
                mat2 = ("clay:pot", "teal", "blue", "brass", "clay:pot")[r.integers(0, 5)]
                k.lathe([(0, 0), (s * .7, 0), (s, ht * .35), (s * .95, ht * .6), (s * .5, ht * .82), (s * .62, ht), (s * .4, ht), (0, ht * .9)], mat2, (x, y, z), 10)
                x += s * 2 + r.uniform(.03, .12)
            else:
                s = r.uniform(.09, .13)
                k.lathe([(0, 0), (s, .01), (s * 1.02, .06), (s * .6, .12), (0, .135)], "crust", (x, y, z), 10, wobble=.05)
                x += s * 2 + r.uniform(.03, .10)


def draped_table(k, w, h, d, cloth="red"):
    """A table under a striped cloth that hangs almost to the ground, so that nobody can see beneath it."""
    n = 6
    folds = lambda s: .018 * np.sin(s * 11) + .010 * np.sin(s * 23 + 1)
    x, z = np.linspace(-w / 2, w / 2, round(w / .1) + 1), np.linspace(-d / 2, d / 2, 7)
    X, Z = np.meshgrid(x, z[::-1])
    _cloth(k, np.stack([X, np.full_like(X, h + .006), Z], -1), cloth, w, d, both=False)
    for yaw, a, b in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):
        with k.placed((0, 0, 0), yaw):
            s = np.linspace(-a / 2, a / 2, max(9, round(a / .07)))
            t = np.linspace(0, 1, n)[:, None]
            flare = .055 * t + folds(s + yaw)[None] * t
            X = s[None] * (1 + .05 / a * 2 * t)
            _cloth(k, np.stack([X, np.broadcast_to(h + .006 - (h - .02) * t, X.shape), b / 2 + flare], -1)[::-1], cloth, a, h, both=False)


def rack(k, w, h, d, mat="timber"):
    """A low platform of slats on thick bearers, closed at the front by a board."""
    n = max(3, round(d / .19))
    for i in range(n):
        k.block((w, .05, d / n * .93), (0, h - .025, -d / 2 + d / n * (i + .5)), mat, .009, grain="x")
    m = max(2, round(w / 1.0) + 1)
    for i in range(m):
        k.block((.10, h - .05, d - .04), (-w / 2 + .06 + (w - .12) * i / (m - 1), (h - .05) / 2, 0), mat, .012, skip="+y-y", grain="z")
    for s in (-1, 1):
        k.block((w - .02, h - .10, .035), (0, (h - .10) / 2 + .03, s * (d / 2 - .06)), mat, .008, grain="x")


def panel(k, w, h, d, mat="oak"):
    """A low boarded partition with a hand rail."""
    k.block((w, .07, d + .05), (0, h - .035, 0), mat, .015, grain="x")
    for yaw in (0, 180):
        with k.placed((0, 0, 0), yaw):
            boards(k, w, h - .06, max(2, round(w / .2)), mat, z=d / 2)
            k.block((w, .11, .03), (0, .055, d / 2 + .008), mat, .008, skip="-z-y")
    for s in (-1, 1):
        k.block((.03, h - .06, d), (s * (w / 2 - .015), (h - .06) / 2, 0), mat, .006, skip="-y")


def bed_for_people(k, w, h, d, blanket="red"):
    """A made bed, its head at -X."""
    for s, hh in ((-1, h + .45), (1, h + .10)):
        boards_ = 5
        with k.placed((s * (w / 2 - .03), 0, 0), 90):
            for i in range(boards_):
                k.block((d / boards_ * .96, hh - .08 + .05 * math.sin(math.pi * (i + .5) / boards_), .05), (-d / 2 + d / boards_ * (i + .5), hh / 2, 0), "oak", .010, grain="y")
            for q in (-1, 1):
                k.lathe([(.04, 0), (.04, hh), (.028, hh + .02), (.05, hh + .06), (.03, hh + .11), (0, hh + .12)], "oak", (q * (d / 2 - .03), 0, 0), 10)
    k.block((w - .1, h - .28, d - .02), (0, .14 + (h - .28) / 2, 0), "oak", .02, skip="+y", grain="x")
    k.block((w - .12, .16, d - .06), (0, h - .10, 0), "linen", .05, grain="x")
    k.block((.42, .13, d * .62), (-w / 2 + .36, h + .03, 0), "linen", .055, rot_z(9), grain="z")
    s, t = np.linspace(-w / 2 + .62, w / 2 - .07, 14), np.linspace(-1, 1, 15)
    S, V = np.meshgrid(s, t)
    over = np.clip((np.abs(V) - .72) / .28, 0, 1)
    Z = np.sign(V) * np.minimum(np.abs(V) / .72, 1) * (d / 2 + .005) + np.sign(V) * over * .015
    Y = h + .004 - over * .30 + .010 * np.sin(S * 9 + V * 3) * (1 - over)
    _cloth(k, np.stack([S, Y, Z], -1)[::-1], blanket, w, d, both=False)


def logs(k, w, h, d):
    """Split firewood in rows, its cut ends towards +Z and -Z."""
    r = k.r
    y, j = .085, 0
    while y < h - .03:
        n = int(w / .175)
        for i in range(n):
            q = r.uniform(.072, .088)
            x = -w / 2 + .09 + (i + (j % 2) * .5) * (w - .18) / n
            z0, z1 = -d / 2 + r.uniform(0, .05), d / 2 - r.uniform(0, .05)
            a = np.linspace(0, TAU, 8)
            P = np.array([[(x + math.cos(t) * q, y + math.sin(t) * q * .94, z) for t in a] for z in (z0, z1)])
            f = k._on_strip("timber", d, .5)
            s, v = np.meshgrid(np.linspace(0, 1, 8), [0, 1])
            k.grid(P, "timber", f(v, s * .9), closed_u=True)
            for z, sgn in ((z0, -1), (z1, 1)):
                k._cap(np.array([(x + math.cos(t) * q, y + math.sin(t) * q * .94, z) for t in a[:-1]]), np.array([0, 0, sgn]), "cutwood")
        y += .150
        j += 1


def tun(k, r, length, mat="oak"):
    """A great barrel lying down, its head towards +Z, resting on the ground under the origin."""
    bulge = lambda t: r * (1 - .10 * (2 * t - 1) ** 2)
    n = 22
    a = np.linspace(0, TAU, n + 1)
    t = np.linspace(0, 1, 7)
    with k.placed((0, r + .03, -length / 2)):
        for i in range(n):
            s = np.linspace(a[i] + .008, a[i + 1] - .008, 3)
            P = np.array([[(math.cos(q) * bulge(u), math.sin(q) * bulge(u), u * length) for q in s] for u in t])
            f = k._on_strip(mat, length, .2)
            S, T = np.meshgrid(np.linspace(0, 1, 3), t)
            k.grid(P, mat, f(T, S))
        for u in (.03, .2, .36, .64, .8, .97):
            q = bulge(u) + .012
            P = np.array([[(math.cos(s) * q, math.sin(s) * q, u * length + z) for s in a] for z in (-.03, .03)])
            S, T = np.meshgrid(np.linspace(0, TAU * r, n + 1), [0, .04])
            f = k._on_strip("iron", TAU * r, .045)
            k.grid(P, "iron", f(S / (TAU * r), T / .04), closed_u=True)
        q = bulge(1) * .95
        for i in range(7):  # Boards of the head.
            x = (i - 3) * q * 2 / 7
            hh = math.sqrt(max(q * q - (abs(x) + q / 7 * .6) ** 2, .02))
            k.block((q * 2 / 7 * .98, hh * 2, .05), (x, 0, length - .07), mat, .010, skip="-z", grain="y")
        k.block((q * 1.9, .15, .05), (0, 0, length - .035), mat, .012, skip="-z", grain="x")
        k.lathe([(.05, 0), (.05, .06), (.03, .08), (.03, .16), (0, .17)], "brass", (0, -q * .55, length - .05), 10, rot_x(90))


def pot(k, s=1.0, plant="herb", tall=1.0):
    """A clay pot with something growing in it."""
    k.lathe([(0, 0), (.19 * s, 0), (.21 * s, .02 * s), (.27 * s, .34 * s), (.31 * s, .36 * s), (.32 * s, .43 * s), (.30 * s, .45 * s), (.26 * s, .44 * s), (.25 * s, .38 * s), (0, .39 * s)], "clay:pot", sides=18, wobble=.01)
    bush(k, (0, .60 * s * tall, 0), .34 * s, .30 * s * tall, plant, round(34 * s))


def bush(k, at, r, h, kinds, n, size=.30):
    """A round bush of leafy sprays that point outwards."""
    kinds = [kinds] if isinstance(kinds, str) else kinds
    q = k.r
    d = _sphere(n)
    d[:, 1] = np.where(d[:, 1] < -.45, -d[:, 1], d[:, 1])
    ups = d + (0, .55, 0) + q.normal(0, .25, (n, 3))
    outs = d * 1.0 + (0, .15, 0)
    s = np.full(n, size * (r / .34) ** .7) * q.uniform(.85, 1.15, n)
    stems = np.asarray(at) + d * (r, h, r) * .55 - unit_rows(ups) * s[:, None] * .4
    k.cards(stems, ups, outs, s, [SPRIGS[kinds[i % len(kinds)]] for i in range(n)], shade=d)


def _sphere(n):
    i = np.arange(n) + .5
    y = 1 - 2 * i / n
    a = i * 2.399963
    r = np.sqrt(1 - y * y)
    return np.stack([r * np.cos(a), y, r * np.sin(a)], 1)


def unit_rows(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def tree(k, trunk_r, trunk_h, crown, size, kinds, n, spray=.55, blobs=6, mat="bark"):
    """An old, bent tree. `crown` is the height of the crown's middle, `size` its half widths."""
    q = k.r
    t = np.linspace(0, 1, 7)
    path = np.stack([.12 * np.sin(t * 3.0), t * trunk_h, .10 * np.sin(t * 2.2 + 1) - .10 * math.sin(1)], 1)
    k.tube(path, trunk_r, mat, 12, radii=1.25 - .55 * t + .25 * np.exp(-t * 9))
    top = path[-1]
    centres = []
    for i in range(blobs):
        a = TAU * i / blobs + q.uniform(-.3, .3)
        far = q.uniform(.45, .62) if i else .05
        c = np.array([math.cos(a) * size[0] * far, crown + size[1] * (q.uniform(-.25, .25) if i else .35), math.sin(a) * size[2] * far])
        centres.append(c)
        m = (top + c) / 2 + q.uniform(-.15, .15, 3)
        s = np.linspace(0, 1, 6)[:, None]
        k.tube((1 - s) ** 2 * (top - (0, .15, 0)) + 2 * s * (1 - s) * m + s * s * c, trunk_r * .42, mat, 7, radii=1 - .75 * s[:, 0])
    for c in centres:  # Each branch carries its own round cloud of leaves, lit partly as itself and partly as the whole tree.
        m = n // blobs
        d = _sphere(m) @ rot_y(q.uniform(0, 360)).T
        r = np.array([size[0] * .58, size[1] * .80, size[2] * .58])
        p = c + d * r * q.uniform(.55, 1.0, (m, 1))
        whole = unit_rows((p - (0, crown - size[1] * .4, 0)) / size)
        ups = d + (0, -.10, 0) + q.normal(0, .45, (m, 3))
        s = spray * q.uniform(.8, 1.2, m)
        k.cards(p - unit_rows(ups) * s[:, None] * .4, ups, d + q.normal(0, .35, (m, 3)), s, [SPRIGS[kinds[i % len(kinds)]] for i in range(m)], shade=unit_rows(d + whole))


def cypress(k, h, r, n=420):
    """A tall dark cypress made of sprays that all point up."""
    q = k.r
    k.tube([(0, -.3, 0), (0, h * .3, 0)], .12, "bark", 7)
    prof = lambda t: r * np.sin(np.minimum(1, t * 2.6 + .12) * math.pi / 2) * (1 - t) ** .62 * 1.05
    t = np.linspace(0, .97, 9)
    k.lathe(np.stack([prof(t) * .72, .3 + t * h * .95], 1), "leafcore", sides=10)
    t = (np.arange(n) + .5) / n
    a = np.arange(n) * 2.399963
    d = np.stack([np.cos(a), 0 * a, np.sin(a)], 1)
    p = d * prof(t)[:, None] * .86 + np.stack([0 * t, .22 + t * h * .97, 0 * t], 1)
    s = (.62 - .22 * t) * q.uniform(.85, 1.2, n)
    ups = d * .30 + (0, 1, 0) + q.normal(0, .06, (n, 3))
    k.cards(p - unit_rows(ups) * s[:, None] * .35, ups, d, s, [SPRIGS[f"cypress-{i % 2}"] for i in range(n)], shade=unit_rows(d + (0, .25, 0)))


def climber(k, path, thick, kinds, density=60, spread=.22, bare=.15, back=(0, 0, 1)):
    """A climbing plant along a path on a wall. `back` is the way out of the wall."""
    P = np.asarray(path, "f8")
    k.tube(P, thick, "bark", 7, radii=np.linspace(1.3, .5, len(P)))
    q = k.r
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    n = int(L[-1] * density)
    s = q.uniform(bare, 1, n) * L[-1]
    c = np.stack([np.interp(s, L, P[:, i]) for i in range(3)], 1)
    back = np.asarray(back, "f8")
    side = unit(np.cross((0, 1, 0), back))
    grow = (.45 + .75 * (s / L[-1]))[:, None]
    off = q.normal(0, .5, (n, 1)) * side * spread + q.normal(0, .5, (n, 1)) * np.array([0, 1, 0]) * spread + q.uniform(.05, .5, (n, 1)) * back * spread
    ups = off / spread + back * .5 + (0, -.25, 0) + q.normal(0, .3, (n, 3))
    size = q.uniform(.26, .40, n)
    k.cards(c + off * grow - unit_rows(ups) * size[:, None] * .3, ups, back + q.normal(0, .3, (n, 3)) + (0, .35, 0), size, [SPRIGS[kinds[i % len(kinds)]] for i in range(n)],
            shade=unit_rows(off / spread * .7 + back + (0, .4, 0)))


def vine_roof(k, w, d, kinds=("vine-0", "vine-1"), n=None, hang=.35):
    """Vines over a pergola: beams, and a layer of leaves with sprays that hang down. The origin is under its middle, at beam height."""
    for z in np.linspace(-d / 2 + .15, d / 2 - .15, max(2, round(d / 2.0) + 1)):
        k.beam((-w / 2, .05, z), (w / 2, .05, z), .12, .14, "timber", .015)
    m = max(3, round(w / .75) + 1)
    for x in np.linspace(-w / 2 + .1, w / 2 - .1, m):
        k.beam((x, .15, -d / 2 - .1), (x, .15, d / 2 + .1), .07, .08, "timber", .010)
    q = k.r
    n = n or int(w * d * 13)
    x, z = q.uniform(-w / 2, w / 2, n), q.uniform(-d / 2, d / 2, n)
    thick = .5 + .5 * np.sin(x * 1.7 + 1) * np.sin(z * 1.9)
    keep = q.random(n) < .35 + .65 * thick
    x, z, thick = x[keep], z[keep], thick[keep]
    n = len(x)
    y = .22 + .16 * thick * q.random(n)
    ups = np.stack([q.normal(0, 1, n), q.uniform(-.25, .35, n), q.normal(0, 1, n)], 1)
    k.cards(np.stack([x, y, z], 1), ups, np.stack([q.normal(0, .3, n), np.ones(n), q.normal(0, .3, n)], 1), q.uniform(.38, .55, n), [SPRIGS[kinds[i % len(kinds)]] for i in range(n)],
            shade=np.stack([.3 * np.sin(x * 2), np.ones(n), .3 * np.sin(z * 2)], 1))
    m = int((w + d) * 7)  # Sprays that hang over the edges.
    e = q.random(m)
    side = q.integers(0, 4, m)
    px = np.where(side < 2, (e - .5) * w, np.where(side == 2, -w / 2, w / 2))
    pz = np.where(side < 2, np.where(side == 0, -d / 2, d / 2), (e - .5) * d)
    out = np.stack([np.where(side < 2, 0, np.sign(px)), 0 * e, np.where(side < 2, np.sign(pz), 0)], 1)
    k.cards(np.stack([px, .24 + 0 * e, pz], 1) + out * .02, out * .5 + (0, -1, 0) + q.normal(0, .25, (m, 3)), out + (0, .4, 0), q.uniform(hang, hang + .2, m), [SPRIGS[kinds[i % len(kinds)]] for i in range(m)], shade=unit_rows(out + (0, .5, 0)))


def grass(k, at, n=5, spread=.12, size=.26):
    """A tuft of grass. The game bends it, so each card has four joints along its height."""
    q, joints = k.r, 5
    c = SPRIGS["grass"]
    for _ in range(n):
        root = np.asarray(at) + (q.uniform(-spread, spread), -.004, q.uniform(-spread, spread))
        a, s, lean = q.uniform(0, TAU), q.uniform(size * .6, size * 1.2), q.normal(0, .22, 2)
        side = np.array([math.cos(a), 0, math.sin(a)])
        t = np.linspace(0, 1, joints)
        mid = root + np.stack([lean[0] * t * t * s, t * s, lean[1] * t * t * s], 1)
        P = np.stack([mid - side * s / 2, mid + side * s / 2], 1)
        uv = np.stack([np.tile([c[0] + c[2] * .02, c[0] + c[2] * .98], (joints, 1)), np.repeat(1 - (c[1] + c[3] * (.02 + .96 * t))[:, None], 2, 1)], -1)
        T = [v for i in range(joints - 1) for v in ([2 * i, 2 * i + 1, 2 * i + 3], [2 * i, 2 * i + 3, 2 * i + 2])]
        k.mesh.put("Grass", P, np.tile((0, 1, 0), (2 * joints, 1)), uv, T)


def washing(k, a, b, drop=.18, cloths=5):
    """A line with washing on it."""
    a, b = np.asarray(a, "f8"), np.asarray(b, "f8")
    t = np.linspace(0, 1, 13)[:, None]
    line = a + (b - a) * t - np.array([0, 1, 0]) * drop * 4 * t * (1 - t)
    k.tube(line, .008, "linen", 4)
    L = np.linalg.norm(b - a)
    d = (b - a) / L
    out = unit(np.cross(d, (0, 1, 0)))
    q = k.r
    for i in range(cloths):
        w, h = q.uniform(.5, .8), q.uniform(.55, .95)
        s0 = (i + .5) / cloths
        u, v = np.meshgrid(np.linspace(-.5, .5, 9), np.linspace(0, 1, 6))
        s = s0 + u * w / L
        base = a + (b - a) * s[..., None] - np.array([0, 1, 0]) * (drop * 4 * s * (1 - s))[..., None]
        P = base + np.array([0, -1, 0]) * (v * h)[..., None] + out * (.05 * np.sin(u * 9 + i) * v + .04 * v)[..., None]
        if i % 3 == 1:
            f = k._on_strip("linen", w, h)
            two_sided(k, P, "linen", f(u + .5, v), slack=v * h)
        else:
            _cloth(k, P, ("blue", "red", "yellow", "green")[i % 4], w, h, slack=v * h)


def banner(k, high=1.40, wide=.60, cloth="red"):
    """A tavern's banner on an iron pole that sticks out from the wall: two stripes with a goblet between them, and a notch below. The origin is where the pole meets the wall."""
    k.lathe([(.06, 0), (.06, .015), (.03, .03), (0, .03)], "iron", (0, 0, 0), 10, rot_x(90))
    k.tube([(0, 0, 0), (0, 0, wide + .22)], .016, "iron", 7)
    k.lathe([(0, -.03), (.03, 0), (0, .05)], "brass", (0, 0, wide + .23), 8, rot_x(90))
    k.tube([(0, .34, .01), (0, .20, wide * .5), (0, .015, wide + .05)], .007, "iron", 5)
    row = ("red", "green", "yellow", "blue").index(cloth) * .25

    def at(u, v):
        """Where a place on the cloth hangs: `u` from the wall to the tip, `v` from the pole to the notch."""
        return np.stack([.028 * np.sin(u * 7 + v * 2.5) * v, -.02 - v * high * (1 - .13 * (1 - np.abs(2 * u - 1)) * v ** 6), .12 + u * wide], -1)
    u, v = np.meshgrid(np.linspace(0, 1, 13), np.linspace(0, 1, 15))
    # The sheet has stripes of 20 cm: red, cream and red. It is not as high as the banner, so its picture goes down and up again.
    two_sided(k, at(u, v), "cloth", np.stack([.15 + u * .30, 1 - row - .02 - .21 * (1 - np.abs(1 - 2 * v))], -1), slack=v * high)
    y = np.array([0, .03, .06, .10, .30, .34, .40, .50, .62, .76, .90, 1])
    half = np.array([.62, .60, .32, .16, .15, .24, .55, .80, .92, .90, .84, .80])
    a, b = np.meshgrid(np.linspace(-1, 1, 7), np.arange(len(y))[::-1])
    U, V = .5 + a * half[b] * .15, .60 - y[b] * .30
    for side in (1, -1):
        k.grid(at(U, V) + (side * .006, 0, 0), "cloth", np.stack([.20 + a * half[b] * .04, 1 - row - .05 - y[b] * .15], -1), flip=side < 0, slack=V * high)
    for i in range(6):  # The loops it hangs from.
        t = np.linspace(0, TAU, 9)
        k.tube(np.stack([np.cos(t) * .024, np.sin(t) * .024 - .004, 0 * t + .12 + (i + .5) / 6 * wide], 1), .006, "linen", 4)


# ---------------------------------------------------------------- far away


def _ridges(x, y, seed=11):
    """Worn mountain ridges between 0 and 1: smooth noise folded over, at four sizes."""
    table = np.random.default_rng(seed).random((64, 64))
    total, high, size = 0, .5, 1.0
    for _ in range(4):
        i, j = np.floor(x * size).astype(int), np.floor(y * size).astype(int)
        p, q = x * size - i, y * size - j
        p, q = p * p * (3 - 2 * p), q * q * (3 - 2 * q)
        n = sum(table[(i + a) % 64, (j + b) % 64] * (p if a else 1 - p) * (q if b else 1 - q) for a in (0, 1) for b in (0, 1))
        total, high, size = total + high * (1 - np.abs(2 * n - 1)), high * .5, size * 2.1
    return total


def hill(k, at, wide, deep, high, mat, seed, shaped=None):
    """A hill round `at`, reaching `wide` along X and `deep` along Z to both sides. `shaped(x, y, z)` may give it other heights, for what stands on it."""
    u, v = np.meshgrid(np.linspace(-1, 1, 97), np.linspace(-1, 1, 41))
    shape = np.cos(u * math.pi / 2) ** 1.1 * np.cos(v * math.pi / 2) ** 1.3
    rough = .62 + .55 * _ridges(u * 2.4 + seed * 7.3, v * 1.8 + seed * 3.1) + .10 * np.sin(u * 4 + seed)
    x, y, z = at[0] + u * wide, at[1] + high * shape * rough, at[2] + v * deep
    k.grid(np.stack([x, shaped(x, y, z) if shaped else y, z], -1), mat, np.stack([u, v], -1) * 6, flip=True)


def far_house_top(k, x, y, z, w, h, d, windows=2):
    """The tiled roof, gables and windows of a small house far away, which looks north."""
    rise = w * .24
    for sx in (-1, 1):
        c = [(x + sx * (w / 2 + .3), y + h - .12, z + d / 2 + .3), (x + sx * (w / 2 + .3), y + h - .12, z - d / 2 - .3), (x, y + h + rise, z - d / 2 - .3), (x, y + h + rise, z + d / 2 + .3)]
        k.face(c if sx > 0 else c[::-1], "far:roof")
    for sz in (-1, 1):
        c = [(x - w / 2, y + h, z + sz * d / 2), (x + w / 2, y + h, z + sz * d / 2), (x, y + h + rise, z + sz * d / 2)]
        k.face(c if sz > 0 else c[::-1], "plaster:cream")
    for j in range(windows):
        wx = x + (j - .5) * w * .45
        k.quad((wx - .3, y + h * .55, z - d / 2 - .01), (wx - .3, y + h * .55 + .8, z - d / 2 - .01), (wx + .3, y + h * .55 + .8, z - d / 2 - .01), (wx + .3, y + h * .55, z - d / 2 - .01), "pane")
