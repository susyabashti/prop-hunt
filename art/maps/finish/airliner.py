"""The airliner of Frozen Layover: a round skin over the flat solids of the layout, and everything on board.

It is our own plane, after the propeller airliners of the late 1940s: two decks, a bar below, four radial engines, three
fins. Bare metal with a white top, a teal band along the windows and a red line under it.
"""
import math

import numpy as np

import glacier_prints as prints
from builder import FACE
from house import turned
from layover import CABIN, EAST_TIP, HOLD, HOLD_N, HOLD_S, NOSE, ROOF, SIDE, TAIL, WEST_TIP, wing_top
from mesh import metres, rot_x, rot_y, rot_z
from parts import unit_rows
from glacier_land import cap, icicles, lumps, snow_strip

TAU = 2 * math.pi
FLOOR = CABIN - .25
# The right half of its outline, from the middle of the roof down: the cabin, then the hold under it.
CABIN_OUT = [(0, 3.805), (.7, 3.805), (1.25, 3.80), (1.62, 3.78), (1.90, 3.715), (2.13, 3.585), (2.32, 3.39), (2.47, 3.13), (2.56, 2.86), (2.61, 2.55), (2.635, 2.2), (2.635, 1.8), (2.61, 1.45), (2.54, 1.2), (2.42, FLOOR)]
HOLD_OUT = [(2.42, FLOOR), (2.42, .5), (2.40, 0), (2.37, -.5), (2.28, -1.0), (2.08, -1.42), (1.72, -1.66), (1.2, -1.75), (0, -1.77)]
CABIN_IN = [(0, 3.55), (.7, 3.55), (1.3, 3.53), (1.7, 3.44), (2.0, 3.26), (2.2, 3.0), (2.31, 2.7), (2.35, 2.4), (2.35, 1.95), (2.35, CABIN)]
WINDOWS = {-1: (-6.2, -4.7, -3.2, -1.7, -.2, 1.6, 6.9, 8.4, 10.6, 12.6), 1: (-9.3, -6.2, -4.7, 1.6, 6.9, 10.6, 12.6)}
PANE = (CABIN + .85, CABIN + 1.5)
DOORS = {-1: (-8.4, 4.5), 1: (4.5, 9.0)}     # The way they are cut: 1.3 or 1.2 m wide, 2.2 high, with a frame of 0.2 on either side.
WIDE = {-8.4: 1.3, 9.0: 1.3, 4.5: 1.2}
RIP = (-2.9, .1)
GATE = (-6.05, -3.95)                         # The cargo door, on the left.


def with_heights(profile, ys):
    """The same outline with points at the given heights."""
    out = [profile[0]]
    for (x0, y0), (x1, y1) in zip(profile, profile[1:]):
        for y in sorted((y for y in ys if y1 + 1e-4 < y < y0 - 1e-4), reverse=True):
            out.append((x0 + (x1 - x0) * (y0 - y) / (y0 - y1), y))
        out.append((x1, y1))
    return np.array(out)


def shell(k, profile, zs, mat, gone=lambda x, y, z: False, sides=(-1, 1), inward=False, form=None, ys=(), longest=1.5):
    """A skin along the plane. `zs` are where it may change, `mat(y, z)` what it is made of, `form(p)` bends it, `gone` leaves out."""
    line = with_heights(profile, ys)
    cuts = [zs[0]]
    for z in zs[1:]:
        n = max(1, math.ceil((z - cuts[-1]) / longest))
        cuts += list(np.linspace(cuts[-1], z, n + 1)[1:])
    cuts = np.array(cuts)
    dist = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    for s in sides:
        P = np.stack([np.broadcast_to(line[:, 0] * s, (len(cuts), len(line))), np.broadcast_to(line[:, 1], (len(cuts), len(line))), np.broadcast_to(cuts[:, None], (len(cuts), len(line)))], -1).astype("f8")
        if form:
            P = form(P)
        du, dv = np.gradient(P, axis=1), np.gradient(P, axis=0)
        N = unit_rows(np.cross(du, dv).reshape(-1, 3)).reshape(P.shape)
        out = np.sign((N * (P - (0, 2.2, 0)) * (1, 1, 0)).sum()) * (-1 if inward else 1)
        N = N * out
        uv = np.stack([np.broadcast_to(cuts[:, None] * -s / 4, P.shape[:2]), np.broadcast_to(dist / 4, P.shape[:2])], -1)
        i = np.arange(P[..., 0].size).reshape(P.shape[:2])
        cells = {}
        for a in range(len(cuts) - 1):
            for b in range(len(line) - 1):
                x, y, z = abs(line[b, 0] + line[b + 1, 0]) / 2 * s, (line[b, 1] + line[b + 1, 1]) / 2, (cuts[a] + cuts[a + 1]) / 2
                if not gone(x, y, z):
                    cells.setdefault((mat(y, z), int((z + 60) // 8)), []).append((i[a, b], i[a, b + 1], i[a + 1, b + 1], i[a + 1, b]))
        flat = P.reshape(-1, 3)
        for (m, _), quads in cells.items():
            q = np.array(quads)
            tri = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
            ids, back = np.unique(tri, return_inverse=True)
            back = back.reshape(-1, 3)
            p, n = flat[ids], N.reshape(-1, 3)[ids]
            c = np.cross(p[back[:, 1]] - p[back[:, 0]], p[back[:, 2]] - p[back[:, 0]])
            if (c * n[back[:, 0]]).sum() < 0:
                back = back[:, ::-1]
            k.mesh.put(m, p, n, uv.reshape(-1, 2)[ids] * (4 / metres(m)), back)


def outline_at(y, profile=CABIN_OUT):
    """How far out the skin is at a height."""
    pts = np.array(profile)[::-1]
    return float(np.interp(y, pts[:, 1], pts[:, 0]))


def printed(k, name, w, h, z=0.0, both=False):
    """A picture from the airline's sheet, its middle at the origin, facing +Z."""
    l, t, r, b = prints.place(name)
    k.face([(-w / 2, -h / 2, z), (w / 2, -h / 2, z), (w / 2, h / 2, z), (-w / 2, h / 2, z)], "airline", uv=np.array([(l, b), (r, b), (r, t), (l, t)]))


def framed(k, name, w, h, mat="oak"):
    printed(k, name, w, h, .012)
    for x, y, a, b, g in ((0, h / 2, w + .05, .035, "x"), (0, -h / 2, w + .05, .035, "x"), (w / 2, 0, .035, h, "y"), (-w / 2, 0, .035, h, "y")):
        k.block((a, b, .025), (x, y, .012), mat, .006, skip="-z", grain=g)


def on_skin(k, name, s, z0, z1, y0, y1, out=.008):
    """Paint on the outside of the cabin, bent with the skin."""
    l, t, r, b = prints.place(name)
    ys = np.linspace(y0, y1, 9)
    zs = np.linspace(z0, z1, 12) if s < 0 else np.linspace(z1, z0, 12)
    P = np.array([[(s * (outline_at(y) + out), y + out * .6, z) for z in zs] for y in ys])
    u, v = np.meshgrid(np.linspace(l, r, 12), np.linspace(b, t, 9))
    n = np.cross(P[0, 1] - P[0, 0], P[1, 0] - P[0, 0])
    k.grid(P, "airline", np.stack([u, v], -1), flip=n[0] * s < 0)


def round_rect(w, h, r, n=5):
    pts = []
    for cx, cy, a in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for i in range(n + 1):
            t = math.radians(a + 90 * i / n)
            pts.append((cx + math.cos(t) * r, cy + math.sin(t) * r))
    return np.array(pts + pts[:1])


def window_frame(k, w, h, deep, outer, inner, r=.15):
    """A window with round corners in a square hole. The origin is the middle of its outer face, and it goes in to -Z."""
    hole, big = round_rect(w - .05, h - .05, r), round_rect(w + .13, h + .13, r + .05)
    lift = round_rect(w + .04, h + .04, r + .02)
    ring = lambda a, z: np.concatenate([a, np.full((len(a), 1), z)], 1)
    for rows, mat in (((ring(big, -.012), ring(lift, .030), ring(hole, .022), ring(hole, -.05)), outer), ((ring(hole, -.05), ring(hole, -deep + .03)), inner),
                      ((ring(hole, -deep + .03), ring(hole, -deep - .02), ring(lift, -deep - .025), ring(big, -deep + .008)), inner)):
        P = np.array(rows)
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(hole, axis=0), axis=1))])
        uv = np.stack([np.broadcast_to(d, P.shape[:2]), np.broadcast_to(np.arange(len(rows))[:, None] * .05, P.shape[:2])], -1) / metres(mat)
        k.grid(P, mat, uv, closed_u=True, flip=True)
    pts = [(x, y, -.07) for x, y in hole[:-1]]
    k.face(pts, "clear", normal=(0, 0, 1))


def side_of(s):
    return 90 if s > 0 else -90


# ---------------------------------------------------------------- outside


def paint(y, z):
    if y > 2.84:
        return "alclad:white"
    if y > 1.96:
        return "alclad:teal"
    if y > 1.86:
        return "alclad:red"
    return "alclad"


def nose_form(P):
    """Ahead of the cockpit's back wall the plane gets narrower and lower."""
    t = np.clip((-10.4 - P[..., 2]) / 2.5, 0, 1)
    k = 1 - .10 * t - .16 * np.clip(t - .7, 0, 1) / .3
    return np.stack([P[..., 0] * k, P[..., 1] - .22 * t ** 2 * np.clip((P[..., 1] - 2.8) / 1.0, 0, 1), P[..., 2]], -1)


def tail_form(P):
    """Behind the lounge it runs out to a point, high up."""
    t = np.clip((P[..., 2] - 15.0) / 1.5, 0, 1)
    end = np.clip((P[..., 2] - 16.5) / 1.2, 0, 1)
    k = (1 - .38 * t ** 1.3) * np.sqrt(np.clip(1 - end ** 1.7, 0, 1))
    y = 3.79 + (P[..., 1] - 3.79) * (1 - .30 * t ** 1.3)
    y = y + (3.25 - y) * (1 - np.sqrt(np.clip(1 - end ** 1.7, 0, 1)))
    return np.stack([P[..., 0] * k, y, P[..., 2]], -1)


def skin(f):
    k = f.maker("skin")
    ways = {s: [(z - WIDE[z] / 2 - .2, z + WIDE[z] / 2 + .2) for z in DOORS[s]] + ([(RIP[0] - .2, RIP[1] + .2)] if s > 0 else []) for s in (-1, 1)}
    for s in (-1, 1):
        zs = sorted({-10.4, 15.0, *[v for w in ways[s] for v in w], *[z + d for z in WINDOWS[s] for d in (-.45, .45)]})

        def gone(x, y, z, s=s):
            if any(a < z < b for a, b in ways[s]):
                return abs(x) > 1.93
            return PANE[0] < y < PANE[1] and any(abs(z - w) < .45 for w in WINDOWS[s])
        shell(k, CABIN_OUT, zs, paint, gone, (s,), ys=(*PANE, 2.84, 1.96, 1.86))
        lining = lambda y, z: "alclad:cream" if y > 1.98 else "weave:navy"
        shell(k, CABIN_IN, [z for z in zs if z > -10.4], lining, lambda x, y, z, s=s: (any(a < z < b for a, b in ways[s]) and abs(x) > 1.93) or (PANE[0] < y < PANE[1] and any(abs(z - w) < .45 for w in WINDOWS[s])), (s,), inward=True, ys=(*PANE, 1.98))
        shell(k, CABIN_IN, [-10.4, min(z for z in zs if z > -10.4)], lining, sides=(s,), inward=True, ys=(1.98,))
        for z in WINDOWS[s]:
            with k.placed((s * 2.632, CABIN + 1.175, z), side_of(s)):
                window_frame(k, .9, .65, .28, "alclad", "alclad:cream")
        for z in DOORS[s]:
            doorway(k, s, z, WIDE[z])
    # The hold, open where its cargo door was.
    ends = lambda P: np.stack([P[..., 0] * (1 - .16 * np.clip((HOLD_N + .4 - P[..., 2]) / .7, 0, 1) ** 2 - .10 * np.clip((P[..., 2] - HOLD_S + .4) / .65, 0, 1) ** 2), P[..., 1], P[..., 2]], -1)
    for s in (-1, 1):
        shell(k, HOLD_OUT, [HOLD_N - .306, *(GATE if s < 0 else ()), HOLD_S + .25], lambda y, z: "alclad", lambda x, y, z, s=s: s < 0 and GATE[0] < z < GATE[1] and HOLD < y < HOLD + 2.2, (s,), ys=(HOLD + 2.2, HOLD + .001), form=ends, longest=1.0)
    for z, n in ((HOLD_N - .306, -1), (HOLD_S + .25, 1)):
        pts = ends(np.array([(x, y, z) for x, y in HOLD_OUT] + [(-x, y, z) for x, y in HOLD_OUT[-2::-1]]))
        if n < 0:
            k.face(pts, "alclad", normal=(0, 0, n))
    # Frames round the cargo door, and its edge.
    for z, w in ((GATE[0], -1), (GATE[1], 1)):
        k.block((.62, 2.26, .08), (-2.08, HOLD + 1.10, z + w * .02), "alclad:dark", .012, grain="y")
    k.block((.62, .10, 2.2), (-2.08, HOLD + 2.24, -5.0), "alclad:dark", .012, grain="z")
    # Under the nose, where there is no hold.
    for z0, z1 in ((-12.9, HOLD_N - .3), (HOLD_S + .25, 15.0)):
        k.quad((-2.42, FLOOR, z0), (2.42, FLOOR, z0), (2.42, FLOOR, z1), (-2.42, FLOOR, z1), "alclad", normal=(0, -1, 0))
    nose(f), tail(f), ripped(f)
    on_skin(k, "title", -1, -6.9, 1.9, 2.90, 3.62)
    on_skin(k, "title", 1, -9.0, -3.3, 2.92, 3.45)
    for s, z in ((-1, -9.75), (1, 13.7), (-1, 13.75)):
        y = 2.34
        with k.placed((s * (outline_at(y) + .012), y, z), side_of(s)):
            printed(k, "emblem", .74, .74)
    # Snow that stays on the roof, away from where people run, and what hangs from the edge.
    for z0, z1, s in ((-9.6, -5.0, 1), (-7.2, 2.8, -1), (6.2, 8.0, 1), (6.0, 13.2, -1), (10.4, 14.2, 1)):
        snow_strip(k, (s * 1.93, 3.655, z0), (s * 1.93, 3.655, z1), .50, .10, (s * .42, .9, 0))
        icicles(k, (s * 2.38, 3.29, z0 + .3), (s * 2.38, 3.29, z1 - .3), .30, .30)


def doorway(k, s, z, w):
    """The frame of a door: straight up to the roof, white outside and cream inside."""
    for x0, x1, mat in ((2.36, 2.665, "alclad:white"), (1.94, 2.37, "alclad:cream")):
        for e in (-1, 1):
            k.block((x1 - x0, 2.62, .2), (s * (x0 + x1) / 2, CABIN + 1.30, z + e * (w / 2 + .1)), mat, .025, grain="y")
        k.block((x1 - x0, .42, w + .02), (s * (x0 + x1) / 2, CABIN + 2.41, z), mat, .015, grain="z")
    k.block((.74, .03, w), (s * 2.29, CABIN + .012, z), "alclad:floor", .008, grain="z")
    for e in (-1, 1):                                                                      # A red line round the way out.
        k.block((.012, 2.2, .05), (s * 2.668, CABIN + 1.12, z + e * (w / 2 + .06)), "alclad:red", .003, grain="y")
    k.block((.012, .05, w + .16), (s * 2.668, CABIN + 2.25, z), "alclad:red", .003, grain="z")
    with k.placed((s * 1.935, CABIN + 2.42, z), side_of(-s)):
        printed(k, "way_out", .46, .18)
    if w > 1.25:                                                                           # The door itself is folded back along the plane.
        with k.placed((s * 2.72, CABIN + .02, z - (w + .12) * (1 if s < 0 else -1)), side_of(s)):
            leaf(k, w - .06, 2.12)


def leaf(k, w, h):
    k.block((w, h, .07), (0, h / 2, 0), "alclad:white", .03, grain="y")
    k.block((w, .85, .004), (0, .85 + .33, .037), "alclad:teal", .001, skip="-z", grain="x")
    k.block((w, .10, .004), (0, .71, .037), "alclad:red", .001, skip="-z", grain="x")
    ring = round_rect(.34, .42, .12)
    k.face([(x, y + 1.32, .042) for x, y in ring[:-1]], "pane", normal=(0, 0, 1))
    k.tube([(x, y + 1.32, .042) for x, y in ring], .014, "alclad", 6)
    k.block((.22, .035, .035), (w * .32, 1.0, .06), "alclad:red", .010, rot_z(20))


def nose(f):
    k = f.maker("nose")
    window = (-11.9, -10.9)
    high = (CABIN + .85, CABIN + 1.65)
    shell(k, CABIN_OUT, [-12.9, *window, -10.4], paint, lambda x, y, z: high[0] < y < high[1] and window[0] < z < window[1] or z < -12.42 and 2.2 < y < 3.1, ys=(*high, 2.84, 1.96, 1.86, 2.2, 3.1), form=nose_form, longest=.42)
    # Inside it is as straight as its solids: padded walls of grey-green, windows on both sides.
    shell(k, [(0, 3.10), (1.75, 3.10), (1.7501, 3.09), (1.75, CABIN)], [-12.45, *window, -10.45], lambda y, z: "alclad:green", lambda x, y, z: abs(x) > 1.7 and high[0] < y < high[1] and window[0] < z < window[1], inward=True, ys=high)
    for s in (-1, 1):
        for y, n in ((high[0], 1), (high[1], -1)):
            k.quad((s * 1.75, y, window[0]), (s * 2.45, y, window[0]), (s * 2.45, y, window[1]), (s * 1.75, y, window[1]), "alclad:green", normal=(0, n, 0))
        for z, n in ((window[0], 1), (window[1], -1)):
            k.quad((s * 1.75, high[0], z), (s * 2.45, high[0], z), (s * 2.45, high[1], z), (s * 1.75, high[1], z), "alclad:green", normal=(0, 0, n))
        k.quad((s * 2.40, high[0], window[0]), (s * 2.42, high[0], window[1]), (s * 2.40, high[1], window[1]), (s * 2.38, high[1], window[0]), "clear", normal=(s, 0, 0))
        for z in (*window, sum(window) / 2):
            k.block((.07, .84, .05), (s * 2.41, sum(high) / 2, z), "alclad", .012, grain="y")
        for y in high:
            k.block((.07, .05, 1.04), (s * 2.41, y, sum(window) / 2), "alclad", .012, grain="z")
    # The windscreen: four panes between leaning posts, a sill of snow in front.
    for x in (-1.92, -.96, 0, .96, 1.92):
        k.beam((x, 2.16, -12.84), (x * .98, 3.14, -12.52), .07, .08, "alclad", .015, up=(0, 0, 1))
    k.quad((-1.9, 2.2, -12.82), (1.9, 2.2, -12.82), (1.86, 3.12, -12.52), (-1.86, 3.12, -12.52), "clear", normal=(0, .3, -1))
    k.quad((-2.0, 2.2, -12.92), (2.0, 2.2, -12.92), (2.0, 2.2, -12.42), (-2.0, 2.2, -12.42), "alclad", normal=(0, 1, 0))
    k.quad((-2.0, 2.2, -12.42), (2.0, 2.2, -12.42), (2.0, CABIN, -12.42), (-2.0, CABIN, -12.42), "alclad:green", normal=(0, 0, 1))
    k.quad((-2.0, 3.1, -12.92), (2.0, 3.1, -12.92), (2.0, 3.1, -12.42), (-2.0, 3.1, -12.42), "alclad:green", normal=(0, -1, 0))
    k.quad((-1.8, 3.1, -12.9), (1.8, 3.1, -12.9), (1.8, 3.56, -12.9), (-1.8, 3.56, -12.9), "alclad:white", normal=(0, 0, -1))
    snow_strip(k, (-1.8, 2.19, -12.95), (1.8, 2.19, -12.95), .42, .20)
    # Its round tip has gone into the cliff.
    t, a = np.meshgrid(np.linspace(0, 1, 7), np.linspace(0, TAU, 25), indexing="ij")
    r = np.cos(t * math.pi / 2)
    P = np.stack([np.cos(a) * 1.98 * r, 1.58 + np.sin(a) * .66 * r, -12.88 - .85 * np.sin(t * math.pi / 2)], -1)
    k.grid(P, "alclad:dark", np.stack([a / TAU * 2, t * .3], -1), closed_u=True, flip=np.cross(P[2, 1] - P[2, 0], P[3, 0] - P[2, 0]) @ (P[2, 0] - (0, 1.58, -12.9)) < 0)


def tail(f):
    k = f.maker("tail")
    shell(k, CABIN_OUT, [15.0, 16.5, 17.7], paint, form=tail_form, ys=(2.84, 1.96, 1.86), longest=.14)
    for s in (-1, 1):                                                                      # The lounge's back wall, seen from inside.
        k.quad((0, CABIN, 14.94), (s * 2.36, CABIN, 14.94), (s * 2.36, 3.56, 14.94), (0, 3.56, 14.94), "alclad:cream", normal=(0, 0, -1))
    k = f.maker("tailplane")
    foil(k, [(x, 3.80, 15.55) for x in (-6.55, -6.4, -3, 0, 3, 6.4, 6.55)], 1.9, .31, [.6, 1, 1, 1, 1, 1, .6])
    for x in (-6.0, 0, 6.0):
        with k.placed((x, 0, 0)):
            fin(k, 2.55 if x else 3.78)
    for s in (-1, 1):
        snow_strip(k, (s * 2.3, 3.80, 15.0), (s * 5.7, 3.80, 15.0), .8, .10)
        icicles(k, (s * 2.0, 3.50, 16.4), (s * 5.7, 3.50, 16.4), .38, .22)


def foil(k, spine, chord, thick, sizes=None, nose_mat="alclad:dark", top="alclad", steep=None):
    """A wing through the points of `spine`, which lie on its top at the middle of its chord. Its front is towards -Z."""
    c, t = chord / 2, thick
    loop = np.array([(-c - .15, -.52 * t), (-c - .11, -.28 * t), (-c + .05, -.08 * t), (-c + .45, 0), (0, .01), (c - .5, 0), (c - .05, -.02 * t), (c + .05, -.12 * t),
                     (c + .05, -.84 * t), (c - .4, -t), (0, -1.04 * t), (-c + .45, -t), (-c + .05, -.84 * t), (-c - .11, -.72 * t), (-c - .15, -.52 * t)])
    spine = np.asarray(spine, "f8")
    sizes = np.ones(len(spine)) if sizes is None else np.asarray(sizes)
    P = np.array([[(x, y - t / 2 + (h + t / 2) * z, a + b * z) for b, h in loop] for (x, y, a), z in zip(spine, sizes)])
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(spine, axis=0), axis=1))])
    dist = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(loop, axis=0).T))])
    uv = np.stack(np.meshgrid(along / 4, dist / 4, indexing="ij"), -1)
    flip = np.cross(P[1, 5] - P[1, 4], P[2, 4] - P[1, 4])[1] < 0
    for a, b, mat in ((0, 2, nose_mat), (2, 12, top), (12, 14, nose_mat)):
        k.grid(P[:, a:b + 1], mat, uv[:, a:b + 1], flip=flip)
    for end, n in ((0, (-1, 0, 0)), (-1, (1, 0, 0))):
        k.face(P[end][:-1], top, normal=n)


def fin(k, foot):
    """A tall red fin with round corners, and the emblem on both sides."""
    z0, z1, top, t = 14.45, TAIL + .45, 6.15, .125
    r = .62
    pts = [(z0 + .10, foot), (z0, foot + .3)]
    pts += [(z0 + r - math.cos(a) * r, top - r + math.sin(a) * r) for a in np.linspace(0, math.pi / 2, 7)]
    pts += [(z1 - r * .7 + math.sin(a) * r * .7, top - r * .7 + math.cos(a) * r * .7) for a in np.linspace(0, math.pi / 2, 7)]
    pts += [(z1, foot + .3), (z1 - .12, foot)]
    pts = np.array(pts)
    mid = pts.mean(0)
    for s in (-1, 1):
        inner = mid + (pts - mid) * .95
        k.face([(s * t, y, z) for z, y in inner], "alclad:red", uv=inner / 4, normal=(s, 0, 0))
        ring = np.array([[(s * t, y, z) for z, y in np.concatenate([inner, inner[:1]])], [(0, y, z) for z, y in np.concatenate([pts, pts[:1]])]])
        n = np.cross(ring[0, 6] - ring[0, 5], ring[1, 5] - ring[0, 5])
        k.grid(ring, "alclad:red", np.zeros((2, len(pts) + 1, 2)) + ring[..., 1:] / 4, flip=n[0] * s < 0)
        with k.placed((s * (t + .006), 4.95, 15.68), side_of(s)):
            printed(k, "emblem", 1.45, 1.45)
        for y in (foot + .55, 4.1, 5.75):                                                  # Where the rudder is hinged.
            k.block((.05, .10, .16), (s * (t - .005), y, z1 - .62), "alclad:dark", .015)
        k.block((.006, top - foot - .5, .014), (s * (t + .002), (top + foot) / 2, z1 - .62), "alclad:dark", .001)
    snow_strip(k, (0, top - .02, z0 + .55), (0, top - .02, z1 - .45), .22, .10)


def ripped(f):
    """Where the side was torn away: bent ribs, curled skin and hanging wires."""
    k = f.maker("ripped")
    q = k.r
    for z, e in ((RIP[0], -1), (RIP[1], 1)):
        k.block((.70, 2.62, .20), (2.30, CABIN + 1.30, z + e * .1), "alclad:dark", .03, grain="y", wonk=.05)
    k.block((.70, .42, 3.05), (2.30, CABIN + 2.41, (RIP[0] + RIP[1]) / 2), "alclad:dark", .03, grain="z", wonk=.04)
    k.block((.74, .03, 3.0), (2.29, CABIN + .008, -1.4), "alclad:floor", .006, grain="z")

    def curl(at, way, out, long, wide, mat):
        """A strip of skin that is still held at one end and bends away."""
        t = np.linspace(0, 1, 6)
        bend = q.uniform(.7, 1.9)
        way, out = np.asarray(way, "f8"), np.asarray(out, "f8")
        side = np.cross(way, out)
        w = wide * (1 - .55 * t) * (1 + .15 * np.sin(t * 9))
        mid = np.array([np.asarray(at) + way * long * math.sin(u * bend) / bend + out * long * (1 - math.cos(u * bend)) / bend for u in t])
        for off, flip in ((0, 1), (.006, 0)):
            G = np.stack([mid - side * w[:, None] / 2 - out * off, mid + side * w[:, None] / 2 - out * off], 1)
            n = np.cross(G[0, 1] - G[0, 0], G[1, 0] - G[0, 0])
            k.grid(G, mat if off == 0 else "alclad:dark", G[..., [1, 2]] / 4, flip=(n @ out < 0) == (off == 0))
    for z, e in ((RIP[0] - .02, 1), (RIP[1] + .02, -1)):
        for y in np.arange(CABIN + .1, CABIN + 2.3, .24):
            curl((2.655, y + q.uniform(-.05, .05), z), (0, q.uniform(-.2, .2), e), (1, 0, 0), q.uniform(.18, .52), q.uniform(.16, .26), paint(y, 0))
    for z in np.arange(RIP[0] + .15, RIP[1], .30):
        curl((2.655, CABIN + 2.24, z + q.uniform(-.06, .06)), (0, -1, q.uniform(-.25, .25)), (1, 0, 0), q.uniform(.12, .36), q.uniform(.18, .30), "alclad:white")
        curl((2.60, CABIN + .02, z), (0, -1, q.uniform(-.3, .3)), (1, 0, 0), q.uniform(.15, .45), q.uniform(.18, .30), "alclad")
    for z in (-2.2, -1.35, -.55):                                                          # What is left of the ribs, broken off above head height and at the floor.
        t = np.linspace(0, 1, 5)
        k.tube(np.stack([2.45 + .30 * t ** 2, CABIN - .20 * t - .02, z + .1 * t], 1), .035, "alclad:dark", 6, caps=True)
    for z, long in ((-2.5, .32), (-1.8, .20), (-.9, .36), (-.3, .24)):                        # Wires, high enough to pass under.
        t = np.linspace(0, 1, 6)
        k.tube(np.stack([2.3 + .10 * t, CABIN + 2.22 - long * .55 * t, z + .12 * np.sin(t * 4)], 1), .008, ("red", "black", "gold")[int(z * 10) % 3], 5)
    snow_strip(k, (2.42, CABIN + .01, RIP[0] + .1), (2.42, CABIN + .01, RIP[1] - .1), .34, .05)


# ---------------------------------------------------------------- wings and engines


def wings(f):
    for s, tip in ((-1, WEST_TIP), (1, EAST_TIP)):
        k = f.maker(f"wing{s}")
        xs = np.linspace(SIDE - .15, abs(tip), 9)
        spine = [(s * x, wing_top(s * x), 4.5) for x in xs]
        sizes = [1.0] * 9
        if s < 0:
            spine.append((s * (xs[-1] + .22), wing_top(s * xs[-1]) + .02, 4.5)), sizes.append(.82)
        else:
            spine.append((s * (xs[-1] + .3), wing_top(s * xs[-1]) - .12, 4.5)), sizes.append(.8)
        if s < 0:
            spine, sizes = spine[::-1], sizes[::-1]
        foil(k, spine, 3.9, .52, sizes)
        # Where wing and body meet, a skirt of sheet metal.
        t = np.linspace(0, 1, 6)
        for z0, e in ((2.45, -1), (6.55, 1)):
            k.block((.5, .34, .10), (s * 2.72, 1.0, z0), "alclad", .04, rot_z(s * 12))
        # The flaps hang down behind.
        slope = math.degrees(math.atan(.197 if s < 0 else .395))
        for x in np.arange(3.6, 8.6 if s < 0 else 11, 1.62):
            with k.placed((s * x, wing_top(s * x) - .40, 6.50), turn=rot_z(slope if s < 0 else -slope) if s > 0 else rot_z(-slope)):
                with k.placed((0, 0, 0), turn=rot_x(38)):
                    k.block((1.56, .05, .62), (0, 0, .31), "alclad", .018, grain="x")
                    k.block((1.56, .05, .05), (0, -.01, .62), "alclad:dark", .015, grain="x")
        with k.placed((s * (6.9 if s < 0 else 7.4), wing_top(s * (6.9 if s < 0 else 7.4)) - .535, 4.4), turn=rot_z(-slope) @ rot_x(90) if s < 0 else rot_z(-slope) @ rot_x(90)):
            printed(k, "number", 3.0, .70)
        # Snow in the lee of the engines. The middle stays free, where people run.
        for x, z, w, d in ((4.0, 3.2, 1.2, .7), (7.5, 3.1, 2.2, .7), (7.2, 5.95, 2.6, .7), (11.6, 3.2, 1.9, .8), (4.2, 5.95, 1.3, .6), (12.2, 5.9, 2.2, .7)):
            with k.placed((s * x, wing_top(s * x), z), turn=rot_z(-slope) if s > 0 else rot_z(-slope)):
                cap(k, w, d, -.012, .06, round_=.8)
        icicles(k, (s * 4.0, wing_top(s * 4.0) - .48, 2.55), (s * 8.8, wing_top(s * 8.8) - .48, 2.55), .45, .20)
        for x in (5.4, 9.6):
            y = wing_top(s * x) - .62 + .25
            front = .7 if s < 0 else .9
            with k.placed((s * x, y, front), 180):
                nacelle(k, 3.2 - front, s, x)
    k = f.maker("blades")
    for i, p in enumerate(p for p in f.layout.drawn if p.get("part") == "propeller blade"):
        with k.placed(p["at"], turn=turned(p)):
            blade(k, 1.25, .22, bent=i % 4 == 2 or p["at"][0] > 0)


def blade(k, h, w, bent=False):
    """One blade of a propeller, twisted, with a yellow tip. Some are bent back from the landing."""
    t = np.linspace(0, 1, 10)
    wide = w * (.45 + .62 * np.sin(np.clip(t * 1.25, 0, 1) * math.pi * .62)) * np.sqrt(np.clip(1.02 - t ** 9, 0, 1))
    rows = []
    for u, b in zip(t, wide):
        a = math.radians(42 - 30 * u)
        back = .35 * max(0, u - .45) ** 1.6 * 2 if bent else 0
        c, s = math.cos(a), math.sin(a)
        ring = [(-.5, 0), (-.25, .16), (.2, .12), (.5, 0), (.2, -.07), (-.25, -.09), (-.5, 0)]
        rows.append([(x * b * c - z * b * s, u * h - back * .3, x * b * s + z * b * c + back) for x, z in ring])
    P = np.array(rows)
    for a, b, mat in ((0, 8, "black"), (8, 9, "sun")):
        f = k._on_strip(mat, h * (b - a) / 9, w)
        u, v = np.meshgrid(np.linspace(0, 1, b - a + 1), np.linspace(0, 1, 7), indexing="ij")
        n = np.cross(P[1, 2] - P[1, 1], P[2, 1] - P[1, 1])
        k.grid(P[a:b + 1], mat, f(u, v), flip=n[2] < 0)
    k.lathe([(.055, -.12), (.05, .10)], "alclad", sides=8)


def squircle(a, p=2.7):
    c, s = np.cos(a), np.sin(a)
    r = (np.abs(c) ** p + np.abs(s) ** p) ** (-1 / p)
    return c * r, s * r


def loft(k, rows, mat, sides=28, power=2.7, close=False):
    """A skin through rounded squares: (z, half width, half height, middle height)."""
    a = np.linspace(0, TAU, sides + 1)
    c, s = squircle(a, power)
    P = np.array([np.stack([c * w, s * h + y, 0 * a + z], 1) for z, w, h, y in rows])
    d = np.concatenate([[0], np.cumsum([math.dist((a[0], a[1]), (b[0], b[1])) for a, b in zip(rows, rows[1:])])])
    uv = np.stack(np.meshgrid(d, a * .6, indexing="ij")[::-1], -1) / metres(mat)
    m = len(rows) // 2
    n = np.cross(P[m, 1] - P[m, 0], P[min(m + 1, len(rows) - 1), 0] - P[m, 0] if m + 1 < len(rows) else P[m, 0] - P[m - 1, 0])
    return k.grid(P, mat, uv, closed_u=True, flip=n[0] < 0)


def radial(k, r, z):
    """The front of a radial engine: a hub and nine cylinders with cooling fins, deep in the dark."""
    k._cap(np.stack([np.cos(np.linspace(0, TAU, 21)[:-1]) * r, np.sin(np.linspace(0, TAU, 21)[:-1]) * r, np.full(20, z - .28)], 1), np.array([0, 0, 1.]), "soot")
    for i in range(9):
        a = TAU * i / 9
        with k.placed((0, 0, z - .14), turn=rot_z(math.degrees(a))):
            for j in range(5):
                k.lathe([(.055, 0), (.082, .012), (.055, .026)], "alclad:dark", (0, r * .42 + j * r * .10, 0), 8)
            k.block((.09, .06, .10), (0, r * .93, 0), "alclad", .02)
            k.tube([(.045, r * .35, .05), (.05, r * .85, .06)], .010, "gold", 5)
    k.lathe([(r * .42, 0), (r * .40, .10), (r * .28, .16), (r * .20, .30), (.07, .38)], "alclad", (0, 0, z - .22), 18, rot_x(90))


def nacelle(k, long, s, x):
    """An engine under the wing. The origin is the middle of its front, which faces +Z, and its solid is 1.2 m wide and high."""
    r = .60
    loft(k, [(-.02, r * .80, r * .80, 0), (.03, r * .84, r * .84, 0), (.05, r * .90, r * .90, 0), (.0, r * .97, r * .97, 0)], "alclad:red", 30)
    loft(k, [(.0, r * .97, r * .97, 0), (-.16, r * 1.02, r * 1.02, 0), (-.42, r * 1.04, r * 1.04, 0), (-.95, r * 1.04, r * 1.04, 0)], "alclad", 30)
    loft(k, [(-.02, r * .80, r * .80, 0), (-.40, r * .78, r * .78, 0)][::-1], "alclad:dark", 30)
    radial(k, r * .78, -.10)
    for i in range(24):                                                                    # Cooling flaps stand open behind the cowling.
        a = TAU * i / 24
        c, v = squircle(np.array([a]))
        k.beam((c[0] * r * .98, v[0] * r * .98, -.94), (c[0] * r * 1.10, v[0] * r * 1.10, -1.14), .145, .012, "alclad", .004, up=(c[0], v[0], .01))
    up = .20
    loft(k, [(-.94, r * .96, r * .96, 0), (-1.5, r * .96, r * .94, .02), (-long + .3, r * .92, r * .80, up * .7), (-long - .25, r * .62, r * .52, up), (-long - 1.1, r * .30, r * .22, up * 1.2), (-long - 1.8, .03, .03, up * 1.2)], "alclad", 26)
    for y, e in ((-.30, 1), (.05, -1)):                                                    # Exhausts, black with soot.
        k.tube([(e * r * .90, y, -1.25), (e * r * 1.05, y - .03, -1.42), (e * r * 1.08, y - .05, -1.66)], .06, "black", 9, caps=True)
    if x < 6 or s < 0:
        with k.placed((0, 0, -.72)):
            cap(k, 1.0, 1.2, .59, .12, round_=.6)
    k.lathe([(.12, 0), (.125, .05), (.10, .16), (.05, .22), (0, .235)], "alclad:red", (0, 0, .04), 14, rot_x(90))
    icicles(k, (-.38, -.60, -.9), (-.38, -.60, -.1), .34, .16)


def lost_engine(k, w, h, d, s):
    """It came off and stands on its tail in the snow."""
    r = w / 2
    with k.placed((0, h - .10, 0), turn=rot_x(-90) @ rot_z(20)):
        a = r * .97
        loft(k, [(-.02, a * .80, a * .80, 0), (.05, a * .88, a * .88, 0), (.0, a * .97, a * .97, 0)], "alclad:red", 30, 2.2)
        loft(k, [(.0, a * .97, a * .97, 0), (-.18, a * 1.03, a * 1.03, 0), (-.95, a * 1.03, a * 1.03, 0), (-1.0, a * .98, a * .98, 0), (-h + .05, a * .96, a * .96, 0)], "alclad", 30, 2.2)
        loft(k, [(-.40, a * .78, a * .78, 0), (-.02, a * .80, a * .80, 0)], "alclad:dark", 30, 2.2)
        radial(k, a * .78, -.06)
        k.lathe([(.12, 0), (.125, .05), (.10, .16), (.05, .22), (0, .235)], "alclad:red", (0, 0, .10), 14, rot_x(90))
        for t in (15, 135, 255):
            with k.placed((0, 0, .06), turn=rot_z(t)):
                blade(k, 1.05, .22, True)
    for a in (.5, 2.6, 4.2):
        cap_at = (math.cos(a) * r * .95, 0, math.sin(a) * r * .95)
        with k.placed(cap_at):
            cap(k, 1.1, .8, .02, .30, round_=.9)


def wreck_panel(k, w, h, d, s):
    """A piece of skin that stands in the snow, ribs on its back and its edge torn."""
    q = k.r
    n = max(4, round(w / .32))
    x = np.linspace(-w / 2, w / 2, n + 1)
    top = h + q.uniform(-.16, .02, n + 1)
    mat = "alclad:white" if s["look"] == "skin" else "alclad"
    for z, face in ((d * .30, 1), (d * .30 - .03, -1)):
        G = np.array([np.stack([x, 0 * x + y * top / h, z + .10 * np.sin(x * 1.3) * y / h + .06 * (y / h) ** 2], 1) for y in np.linspace(0, h, 5)])
        k.grid(G, mat if face > 0 else "alclad:dark", G[..., [0, 1]] * (1, -1) / 4, flip=face < 0)
    k.block((w * .98, h * .82, d * .5), (0, h * .41, -.02), "alclad:dark", .02, skip="-y")
    for a in np.arange(-w / 2 + .2, w / 2, .5):
        k.block((.07, h * .9, .10), (a, h * .45, -d * .5 + .08), "alclad", .012, skip="-y", grain="y")
    for y in (.3, .8):
        k.block((w * .96, .06, .08), (0, h * y, -d * .5 + .06), "alclad", .012, grain="x")
    with k.placed((0, 0, d * .2)):
        cap(k, w * 1.05, .9, -.02, .26, round_=.8)


# ---------------------------------------------------------------- on board


def floors(f):
    """What the flat parts on board are covered with. The rest is drawn round, over them."""
    k = f.maker("runner")
    for z0, z1 in ((-10.2, 1.55), (5.4, 11.4)):                                             # A runner along the aisle.
        with k.placed((0, CABIN + .012, 0)):
            k.quad((-.52, 0, z0), (.52, 0, z0), (.52, 0, z1), (-.52, 0, z1), "weave:velvet", normal=(0, 1, 0))
            for x in (-.52, .52):
                k.quad((x - .025, .004, z0), (x + .025, .004, z0), (x + .025, .004, z1), (x - .025, .004, z1), "weave:sun", normal=(0, 1, 0))


def ribs(f):
    """Bent ribs and stringers along the hold, and racks and lamps in the cabin."""
    k = f.maker("ribs")
    for z in np.arange(HOLD_N + .4, HOLD_S - .1, .82):
        for s in (-1, 1):
            if s < 0 and GATE[0] - .15 < z < GATE[1] + .15 or abs(z - .67) < .2:
                continue
            k.block((.07, 2.42, .07), (s * 1.72, HOLD + 1.21, z), "alclad", .010, skip="-y", grain="y")
        if not (1.4 < z < 5.6 or abs(z - .67) < .2):
            k.block((3.5, .09, .07), (0, FLOOR - .045, z), "alclad", .010, skip="+y", grain="x")
    for s in (-1, 1):
        for y in (.75, 1.65):
            for a, b in ((HOLD_N, GATE[0] - .1), (GATE[1] + .1, HOLD_S)) if s < 0 else ((HOLD_N, HOLD_S),):
                k.block((.05, .05, b - a), (s * 1.73, HOLD + y, (a + b) / 2), "alclad:dark", .008, grain="z")
    k.tube([(-1.4, FLOOR - .16, HOLD_N), (-1.4, FLOOR - .16, 1.3)], .045, "copper", 8)
    k.tube([(-1.25, FLOOR - .14, HOLD_N), (-1.25, FLOOR - .14, 1.3)], .025, "alclad:red", 7)
    # Racks of net over the seats, on brass.
    k = f.maker("racks")
    for s, spans in ((-1, ((-7.4, 3.6), (5.4, 11.3))), (1, ((-7.4, -3.3), (.4, 3.6), (5.4, 8.1)))):
        for z0, z1 in spans:
            k.tube([(s * 1.72, 3.02, z0), (s * 1.72, 3.02, z1)], .016, "gold", 7)
            n = max(1, round((z1 - z0) / 1.3))
            for i in range(n + 1):
                z = z0 + (z1 - z0) * i / n
                k.tube([(s * 2.20, 2.93, z), (s * 1.95, 2.95, z), (s * 1.72, 3.02, z)], .014, "gold", 6)
            m = max(2, round((z1 - z0) / .5))
            zs, u = np.linspace(z0, z1, m + 1), np.linspace(0, 1, 5)
            G = np.array([[(s * (1.72 + .47 * a), 3.02 - .09 * a - .10 * math.sin(a * math.pi) * (.7 + .3 * math.sin(z * 5)), z) for a in u] for z in zs])
            k.grid(G, "net", G[..., [0, 2]])
    for z in np.arange(-9.0, 14.6, 1.6):                                                   # Milk glass along the middle of the ceiling.
        if abs(z - 11.48) < .3:
            continue
        with k.placed((0, 3.548, z)):
            k.lathe([(0, -.055), (.10, -.045), (.15, -.015), (.155, 0)], "glow", sides=16, turn=np.diag([1, 1, 2.]))
            k.lathe([(.155, -.012), (.18, -.018), (.19, 0)], "gold", sides=16, turn=np.diag([1, 1, 2.]))
    # Curtains beside the windows, in the colour of the band outside.
    for s in (-1, 1):
        for z in WINDOWS[s]:
            for e in (-1, 1):
                y = np.linspace(PANE[1] + .10, PANE[0] - .10, 5)
                a = np.linspace(0, .20, 9)
                G = np.array([[(s * (2.315 - (.03 if v < 2.75 else .07)) + .012 * s * math.sin(b * 95), v, z + e * (.40 + b)) for b in a] for v in y])
                n = np.cross(G[0, 1] - G[0, 0], G[1, 0] - G[0, 0])
                k.grid(G, "weave:teal", np.stack(np.meshgrid(a, y), -1), flip=n[0] * s > 0)
            k.tube([(s * 2.27, PANE[1] + .11, z - .66), (s * 2.27, PANE[1] + .11, z + .66)], .010, "gold", 6)


def seat(k, w, high, deep, cloth, back=.62, arms=True):
    """One soft seat that faces +Z, its foot at the origin."""
    k.block((w - .10, .30, deep - .06), (0, .15, 0), "alclad:dark", .02, skip="-y")
    k.block((w - .10, .18, deep - .04), (0, .39, .01), cloth, .06, grain="x")
    with k.placed((0, .40, -deep / 2 + .14), turn=rot_x(-5)):
        k.block((w - .10, high - .40, .17), (0, (high - .40) / 2, 0), cloth, .06, grain="y")
        k.block((w - .22, .24, .05), (0, high - .54, .085), "linen", .02, skip="-z")
        k.block((w - .12, high - .42, .02), (0, (high - .42) / 2, -.09), "alclad:cream", .008, grain="y")
    if arms:
        for s in (-1, 1):
            k.block((.075, .06, deep - .16), (s * (w / 2 - .035), .64, .03), "timber", .02, grain="z")
            k.block((.05, .34, deep - .30), (s * (w / 2 - .035), .44, 0), "alclad:dark", .012, grain="y")


def seats(k, w, h, d, s):
    for i in (-1, 1):
        with k.placed((i * w / 4, 0, 0)):
            seat(k, w / 2 + .03, h, d, "seatcloth")


def sofa(k, w, h, d, s):
    k.block((w - .02, .26, d - .04), (0, .13, -.01), "alclad:dark", .02, skip="-y")
    n = max(1, round(w / .78))
    for i in range(n):
        k.block((w / n - .02, .24, d - .03), (-w / 2 + w / n * (i + .5), h - .12, 0), "seatcloth", .06, grain="x")
        with k.placed((-w / 2 + w / n * (i + .5), h - .02, -d / 2 + .08), turn=rot_x(-9)):
            k.block((w / n - .02, .50, .14), (0, .25, 0), "seatcloth", .055, grain="y")
    k.block((w - .02, .04, .05), (0, h + .50, -d / 2 + .04), "timber", .012, grain="x")


def pilot_seat(k, w, h, d, s):
    seat(k, w, h, d, "seatcloth:leather", arms=True)


def controls(k, w, h, d, s):
    """The dashboard, two yokes and a box of levers between them."""
    k.block((w - .02, h - .14, d - .10), (0, (h - .14) / 2, -.04), "alclad:green", .03, skip="-y")
    with k.placed((0, h - .06, -.02), turn=rot_x(-24)):
        k.block((w - .02, .62, .06), (0, .12, 0), "alclad:green", .02)
        printed(k, "panel", w - .12, .56, .035)
    for x in (-.95, .95):
        k.tube([(x, .20, d / 2 - .06), (x, .62, d / 2 + .10), (x, .78, d / 2 + .16)], .022, "black", 8)
        t = np.linspace(math.radians(-150), math.radians(-30), 9)
        with k.placed((x, .92, d / 2 + .17), turn=rot_x(-18)):
            k.tube(np.stack([np.cos(t) * .17, np.sin(t) * .15, 0 * t], 1), .018, "black", 8, caps=True)
            for e in (-1, 1):
                k.tube([(e * .148, -.075, 0), (e * .165, .10, 0)], .020, "black", 8, caps=True)
    k.block((.42, .46, .34), (0, .30, d / 2 + .02), "alclad:dark", .03)
    for i in range(8):
        x = -.16 + .045 * i
        a = k.r.uniform(-20, 28)
        k.tube([(x, .52, d / 2), (x, .52 + .16 * math.cos(math.radians(a)), d / 2 + .16 * math.sin(math.radians(a)))], .006, "alclad", 5)
        k.lathe([(0, -.02), (.016, -.012), (.018, 0), (.012, .016), (0, .02)], ("red", "sun", "black", "alclad")[i // 2], (x, .53 + .16 * math.cos(math.radians(a)), d / 2 + .16 * math.sin(math.radians(a))), 8)


def galley(k, w, h, d, s):
    """The kitchen on board: steel doors, an urn that is built in, a sink and a rail."""
    k.block((w, h - .06, d - .05), (0, (h - .06) / 2, -.02), "alclad", .012, skip="-y")
    k.block((w, .05, d + .02), (0, h - .025, 0), "alclad:cream", .015, grain="x")
    n = max(2, round(w / .46))
    for i in range(n):
        x = -w / 2 + w / n * (i + .5)
        for y, e in ((.30, .42), (.72, .32)):
            k.block((w / n - .05, e, .03), (x, y, d / 2 - .035), "alclad:cream" if (i + (y > .5)) % 2 else "alclad", .012, skip="-z", grain="y")
            k.block((.12, .022, .025), (x, y + e / 2 - .06, d / 2 - .012), "gold", .006)
    k.tube([(-w / 2 + .05, h + .05, d / 2 - .03), (w / 2 - .05, h + .05, d / 2 - .03)], .010, "gold", 6)
    for x in np.linspace(-w / 2 + .05, w / 2 - .05, 4):
        k.tube([(x, h - .01, d / 2 - .03), (x, h + .05, d / 2 - .03)], .008, "gold", 5)


def bar(k, w, h, d, s):
    """The bar below deck: padded front, a brass foot rail and a top of dark wood. Glasses hang above it."""
    k.block((w - .04, h - .08, d - .16), (0, (h - .08) / 2, -.03), "timber", .02, skip="-y")
    n = max(3, round(w / .5))
    for i in range(n):
        x = -w / 2 + w / n * (i + .5)
        k.block((w / n - .03, h - .34, .08), (x, .18 + (h - .34) / 2, d / 2 - .12), "weave:navy", .035, skip="-z")
        for yy in (.42, .66):
            k.lathe([(.014, 0), (.010, .008), (0, .010)], "gold", (x, yy, d / 2 - .078), 7, rot_x(90))
    k.block((w + .04, .07, d + .06), (0, h - .035, 0), "timber", .025, grain="x")
    k.tube([(-w / 2, h - .035, d / 2 + .03), (w / 2, h - .035, d / 2 + .03)], .016, "gold", 7, caps=True)
    k.tube([(-w / 2 + .05, .16, d / 2 + .02), (w / 2 - .05, .16, d / 2 + .02)], .022, "gold", 8, caps=True)
    for x in np.linspace(-w / 2 + .1, w / 2 - .1, 5):
        k.tube([(x, .16, d / 2 + .02), (x, .16, d / 2 - .10)], .012, "gold", 6)


def tarpaulin(k, w, h, d, s):
    """Luggage under canvas and a net, tied down. Nobody can see what is below, and nothing sticks out that looks like an object."""
    n, m = max(8, round(w / .16)), max(8, round(d / .16))
    q = k.r
    a, b = q.uniform(0, 6, 2)
    G = []
    for j in range(m + 1):
        row = []
        for i in range(n + 1):
            u, v = 2 * i / n - 1, 2 * j / m - 1
            e = max(abs(u), abs(v))
            up = h * (1 - .06 * max(0, e - .5)) + .05 * math.sin(u * 4 + a) * math.sin(v * 4 + b) - .02
            y = up if e < .82 else up * max(0, (1 - e) / .18) ** .55
            row.append((u * w / 2, y, v * d / 2))
        G.append(row)
    G = np.array(G)
    flip = np.cross(G[1, 2] - G[1, 1], G[2, 1] - G[1, 1])[1] < 0
    k.grid(G, "canvas", (G[..., [0, 2]] + G[..., 1:2] * .5) / 2, flip=flip)
    k.grid(G * (1.012, 1.0, 1.012) + (0, .018, 0), "net", G[..., [0, 2]] + G[..., 1:2] * (.6, .4))
    for x in (-w / 2 + .05, w / 2 - .05):
        for z in (-d / 2 + .05, d / 2 - .05):
            k.lathe([(.05, 0), (.05, .015), (.02, .03)], "gold", (x, 0, z), 8)


def crate(k, w, h, d, s):
    """Cases of rough boards, stencilled, that fill their place and are far too large to be an object of the round."""
    k.block((w - .06, h - .06, d - .06), (0, h / 2, 0), "grey", .01, skip="-y", grain="x")
    for i, (yaw, a) in enumerate(((0, w), (90, d), (180, w), (270, d))):
        b = d if yaw in (0, 180) else w
        with k.placed((0, 0, 0), yaw):
            with k.placed((0, 0, b / 2 - .03)):
                n = max(2, round(h / .22))
                for j in range(n):
                    k.block((a - .02, h / n - .012, .028), (0, h / n * (j + .5), 0), "grey" if (i + j) % 3 else "silver", .006, skip="-z", grain="x")
                for x in (-a / 2 + .07, a / 2 - .07, *([0] if a > 1.3 else [])):
                    k.block((.12, h, .035), (x, h / 2, .022), "driftwood", .008, skip="-z-y", grain="y")
                e = min(.46, h * .55)
                with k.placed((a * .22 if a > 1.3 else 0, h * .52, .018)):
                    printed(k, "crate", e, e)
    n = max(2, round(d / .24))
    for j in range(n):
        k.block((w, .03, d / n - .01), (0, h - .012, -d / 2 + d / n * (j + .5)), "grey", .006, grain="x")


def furnish(f):
    """What hangs on walls and stands in corners on board."""
    k = f.maker("on board")
    at = lambda x, y, z, yaw: k.placed((x, y, z), yaw)
    with at(-1.55, 2.55, -10.24, 0):
        framed(k, "route", 1.15, .50, "gold")
    with at(1.55, 2.62, -10.24, 0):
        framed(k, "poster_moon", .48, .64, "gold")
    with at(-1.55, 2.45, 11.39, 180):
        framed(k, "poster_sea", .54, .72, "gold")
    with at(1.55, 2.45, 11.39, 180):
        framed(k, "poster_moon", .54, .72, "gold")
    with at(-1.45, 2.4, 11.56, 0):
        framed(k, "clocks", .9, .35, "gold")
    with at(0, 2.72, 14.92, 180):
        framed(k, "route", 1.7, .74, "gold")
    with at(0, 3.085, -11.5, 0):                                                            # The switches overhead.
        with k.placed((0, 0, 0), turn=rot_x(90)):
            k.block((1.24, .50, .04), (0, 0, .015), "alclad:green", .01)
            printed(k, "switches", 1.18, .44, .037)
    with at(-.72, .28, .76, 0):
        k.block((.80, .34, .03), (0, 0, .016), "timber", .01)
        printed(k, "bar_sign", .74, .29, .034)
    # Behind the bar: bottles behind a brass rail, and a mirror.
    k = f.maker("bottles")
    with k.placed((1.70, HOLD + 1.42, 8.2), 270):
        k.block((3.3, .56, .02), (0, .20, .0), "mirror", .004)
        for y in (-.10, .24):
            k.block((3.4, .025, .11), (0, y, .055), "timber", .008, grain="x")
            k.tube([(-1.68, y + .07, .105), (1.68, y + .07, .105)], .005, "gold", 5)
            x = -1.6
            while x < 1.6:
                h = k.r.uniform(.17, .25)
                r = h * k.r.uniform(.13, .18)
                k.lathe([(0, 0), (r, .004), (r, h * .58), (r * .36, h * .74), (r * .32, h * .96), (r * .42, h), (0, h)], ("leaf", "cobalt", "red", "honey", "sun", "sage", "pane")[k.r.integers(0, 7)], (x, y + .012, .055), 9)
                x += r * 2 + k.r.uniform(.03, .10)


def ramp_door(k, s):
    """The cargo door, hanging down to the river: ribs across it so that nobody slips."""
    w, t, long = s["size"]
    with k.placed(s["at"], turn=turned(s)):
        k.block((w, t, long), (0, t / 2, 0), "alclad", .02, grain="z")
        for z in np.arange(-long / 2 + .2, long / 2, .34):
            k.block((w - .12, .03, .05), (0, t + .008, z), "alclad:floor", .010, skip="-y", grain="x")
        for x in (-w / 2 + .04, w / 2 - .04):
            k.block((.07, .06, long - .05), (x, t + .02, 0), "alclad:red", .012, skip="-y", grain="z")


def alloy_steps(f):
    """Treads of ribbed metal on two rails."""
    k = f.maker("alloy steps")
    from surfaces import bounds
    for s in f.solids:
        if s.get("part") != "step" or not s["look"].startswith("alloy"):
            continue
        (lo, hi), down = bounds(s), s["down"]
        wide, deep = (hi[0] - lo[0], hi[2] - lo[2]) if down[1] == "z" else (hi[2] - lo[2], hi[0] - lo[0])
        with k.placed(((lo[0] + hi[0]) / 2, hi[1], (lo[2] + hi[2]) / 2), FACE[down]):
            k.block((wide, .045, deep + .04), (0, -.0225, .0), "alclad:floor", .010, grain="x")
            k.block((wide, .03, .03), (0, -.012, deep / 2 + .006), "gold", .008, grain="x")
            k.block((wide - .01, .19, .02), (0, -.14, deep / 2 - .03), "alclad:dark", .004, skip="-z", grain="x")


def build(f):
    skin(f), wings(f), floors(f), ribs(f), furnish(f), alloy_steps(f)
    k = f.maker("cargo door")
    for s in f.solids:
        if s.get("part") == "ramp" and s["look"] == "alloy:floor":
            ramp_door(k, s)


MAKERS = {"seats": seats, "sofa": sofa, "pilot seat": pilot_seat, "controls": controls, "galley": galley, "bar": bar, "netted luggage": tarpaulin, "luggage heap": tarpaulin, "cargo": crate,
          "lost engine": lost_engine, "wreck panel": wreck_panel}
NOT_WALLS = {"hull", "shoulder", "door frame", "hull roof", "nose side", "nose", "nose roof", "windscreen", "pane", "tail cone", "tail bulkhead", "tailplane", "fin", "engine", "snow slide", "ramp", *MAKERS}


def look(s, axis, sign, p):
    """The flat walls and floors on board."""
    kind = s["look"]
    if s.get("part") in NOT_WALLS:
        return None
    if kind == "velvet:aisle":
        if axis == 1:
            return ("weave:navy" if abs(p[0]) < 2.36 else None) if sign > 0 else ("alclad" if HOLD_N < p[2] < HOLD_S and abs(p[0]) < 1.76 else None)
        return "alclad:cream" if abs(p[0]) < 2.0 and 1.5 < p[2] < 5.5 else None
    if s.get("part") == "hold wall":
        return "alclad" if axis == 0 and abs(p[0]) < 1.9 or axis != 0 and abs(p[0]) < 1.9 else None
    if s.get("part") == "bulkhead":
        if kind == "alloy:cream":
            return "alclad:cream" if axis != 1 else None
        return "alclad" if abs(p[0]) < 1.96 or axis == 0 else None
    if kind == "alloy:floor":
        if s.get("part") in ("step", "under ramp"):
            return "alclad:dark"
        return ("alclad:floor" if sign > 0 else None) if axis == 1 else "alclad:dark"
    return "alclad"
