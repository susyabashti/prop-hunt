"""The inside of a Glock 18: what one sees through the port with the slide back, and in slide and frame once it is off.

Places are in millimetres in the kit's axes: x along the barrel, the bore at y = 0, z to the ejection side.
Studied on film of a real one taken apart: the barrel stays behind when the slide goes back, tips down and opens a chamber
with a polished ramp in front of the magazine. Under the slide runs a bright rail that pushes the next round out, beside
it stands the round button that blocks the striker, and behind both the striker's lug looks out of its slot.
"""
import math

import mapbox_earcut as earcut
import numpy as np

from kit import Part, _fix_winding, lathe, plate, skin
from roster.ak47_inside import coil, hidden

DECK = -11.6      # the top of the frame
FLOOR = -19.5     # the bottom of the channel the recoil spring lies in
WELL = (55.2, 86.9, 9.6)     # openings in the top of the frame: from x, to x, half as wide
CHANNEL = (89.5, 191.0, 6.4)
REAR_HOLE = (17.0, 50.0, 5.6)


def end_face(x, outline, way, hole=()):
    """A flat face across the gun at x, its (y, z) outline filled in, seen from the front (way 1) or the back (-1)."""
    flat = np.array(list(outline) + list(hole), float)
    ends = [len(outline)] + ([len(flat)] if len(hole) else [])
    tri = earcut.triangulate_float64(flat, np.array(ends, np.uint32)).reshape(-1, 3)
    faces = []
    for a, c, d in tri:
        p, q, r = flat[a], flat[c], flat[d]
        turn = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        faces.append((int(a), int(c), int(d)) if turn * way > 0 else (int(a), int(d), int(c)))
    part = Part()
    part.add([(x, y, z) for y, z in flat], [(way, 0, 0)] * len(flat), faces, flat)
    return part


def corners(y0, y1, z0, z1, r=.5):
    """The outline of a box with its corners cut, as (y, z)."""
    return [(y0 + r, z0), (y1 - r, z0), (y1, z0 + r), (y1, z1 - r), (y1 - r, z1), (y0 + r, z1), (y0, z1 - r), (y0, z0 + r)]


def coarse(part, share=.55):
    """Plain walls that need no more than this share of the picture that engraved ones get."""
    part.uv = [(u * share, v * share) for u, v in part.uv]
    return part


def box(x0, x1, y0, y1, z0, z1, r=.5):
    return skin([[(x, y, z) for y, z in corners(y0, y1, z0, z1, r)] for x in (x0, x1)], 30)


def flats(*sides):
    """Flat four sided faces: [(four corners, the way it looks)]."""
    part = Part()
    for points, way in sides:
        p = np.array(points, float)
        along = (p[1] - p[0]) / np.linalg.norm(p[1] - p[0])
        across = np.cross(way, along)
        part.add(p, [way] * 4, [(0, 1, 2), (0, 2, 3)], [((q - p[0]) @ along, (q - p[0]) @ across) for q in p])
    _fix_winding(part)
    return part


def without(part, gone):
    """The same part less the faces for which gone(corners, normal) holds."""
    out = Part()
    v = np.array(part.v)
    keep = []
    for f in part.f:
        p = v[list(f)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if not gone(p, n / (np.linalg.norm(n) + 1e-12)):
            keep.append(f)
    out.v, out.n, out.uv, out.isl, out.islands, out.f = part.v, part.n, part.uv, part.isl, part.islands, keep
    return out


def deck(edge):
    """The flat top of the frame with its openings. edge: [(x, y, half as wide)] from the back to the front."""
    X, Y, H = (np.array(q, float) for q in zip(*edge))
    holes = (WELL, CHANNEL, REAR_HOLE)
    cuts = sorted({*X.tolist(), *(x for h in holes for x in h[:2] if X[0] < x < X[-1])})
    sides = []
    for a, b in zip(cuts, cuts[1:]):
        half = [h for x0, x1, h in holes if x0 < (a + b) / 2 < x1]
        (ya, yb), (ha, hb) = np.interp((a, b), X, Y), np.interp((a, b), X, H)
        for s in ((1, -1) if half else (0,)):
            za, zb, inner = (s * ha, s * hb, s * half[0]) if s else (ha, hb, None)
            sides.append((((a, ya, za), (b, yb, zb), (b, yb, inner if s else -hb), (a, ya, inner if s else -ha)), (0, 1, 0)))
    return flats(*sides)


def pit(hole, floor, lean=0.0, top=DECK, bottom=True):
    """The walls and the floor of an opening, seen from above. lean: how far it runs forward for every mm down."""
    x0, x1, h = hole
    x2, x3 = x0 + (floor - top) * lean, x1 + (floor - top) * lean
    slope = np.array((1, -lean, 0)) / math.hypot(1, lean)
    sides = [(((x0, top, -h), (x0, top, h), (x2, floor, h), (x2, floor, -h)), slope), (((x1, top, -h), (x1, top, h), (x3, floor, h), (x3, floor, -h)), -slope),
             *((((x0, top, s * h), (x1, top, s * h), (x3, floor, s * h), (x2, floor, s * h)), (0, 0, -s)) for s in (1, -1))]
    return flats(*sides, *([(((x2, floor, -h), (x3, floor, -h), (x3, floor, h), (x2, floor, h)), (0, 1, 0))] if bottom else []))


def open_frame(w, grip, cover, rings):
    """Takes the lid off the frame: `grip` and `cover` are the closed shapes it is made of, `rings` those of the cover.
    Hands are still kept out of the closed ones."""
    w.stands += [("base", grip), ("base", cover)]
    # the moulding's rounded nose stands across the channel as well
    top = lambda p, n: n[1] > .995 and p[:, 1].min() > -11.8 and abs(p[:, 2]).max() < 10.05
    nose = lambda p, n: p[:, 0].min() > 118 and abs(p[:, 2]).max() < 10.05 and p[:, 1].max() > -24 and (n[0] > .05 or n[1] > .9)
    flat = np.array([p for f in grip.f for p in (np.array(grip.v)[list(f)],) if top(p, np.cross(p[1] - p[0], p[2] - p[0]) / (np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])) + 1e-12))])
    a, b = (flat[flat[..., 0] == x].reshape(-1, 3)[0] for x in (flat[..., 0].min(), flat[..., 0].max()))
    lid = lambda p, n: n[1] > .9 and p[:, 1].min() > -11.8 and p[:, 2].min() < -9 and p[:, 2].max() > 9
    edge = [(r[0][0], r[0][1], r[0][2]) for r in rings if r[0][1] > -11.8]
    hidden(w, "furniture", without(grip, lambda p, n: top(p, n) or nose(p, n)), without(cover, lid))
    hidden(w, "furniture", *map(coarse, (deck([(*a[:2], 10.0), (*b[:2], 10.0)]), deck(edge), pit(CHANNEL, FLOOR), pit(REAR_HOLE, -17.0))))
    hidden(w, "furniture", coarse(pit(WELL, -111.0, .40), .3))


def frame(w):
    """What stands in the frame: rails, locking block, trigger bar, ejector and the housing at the back."""
    add = lambda zone, *p, **k: hidden(w, zone, *p, **k)
    # four short rails of sheet steel, each bent outward at its top
    for s in (1, -1):
        for x0, x1 in ((21.0, 32.0), (121.5, 133.0)):
            add("bare", box(x0, x1, -12.0, -9.4, *sorted((s * 6.5, s * 7.4)), .15), box(x0, x1, -10.2, -9.4, *sorted((s * 7.0, s * 8.8)), .15))
    # the locking block that the barrel's lug is pulled down by, on its two pins, with the slide lock across in front of it
    add("steel", plate([(106.5, -20.5, .5), (106.5, -15.6, 1), (109.6, -13.6, .8), (120.4, -13.6, .6), (120.4, -20.5, .5)], -6.4, 6.4, .4))
    for s in (1, -1):
        add("steel", box(107.0, 120.0, -14.0, -11.2, *sorted((s * 5.2, s * 6.7)), .3))
        add("bare", box(108.0, 119.0, -11.3, -11.0, *sorted((s * 5.4, s * 6.5)), .1))
    add("bare", box(121.6, 124.6, -15.6, -13.4, -6.4, 6.4, .5), group="takedown")
    add("bare", lathe([(-6.4, 0), (-6.4, 1.9), (6.4, 1.9), (6.4, 0)], (91.9, -15.8, 0), "z", seg=16))
    # the trigger bar runs back along the right side of the well. A bump on it lifts the button under the slide, and the plate
    # at its end holds the striker by its lug
    add("bare", plate([(46, -11.7, .2), (92, -12.4, .4), (93, -11.0, .4), (86, -10.4, .5), (83, -8.7, .8), (77.5, -8.7, .8), (74, -10.4, .5), (46, -10.2, .4)], 6.5, 7.5, .2))
    add("bare", box(24.0, 31.0, -12.3, -11.3, -2.8, 7.4, .2), box(30.8, 48.0, -12.3, -11.3, 5.4, 7.4, .2), box(25.0, 27.0, -11.6, -8.6, -2.6, 2.6, .3))
    # the housing it slides in, with the steel tongue that draws it down, and the ejector on the left
    add("dark", box(18.0, 23.4, -17.0, -12.6, -5.5, 5.5, .6), box(44.0, 49.8, -17.0, -12.2, -5.5, 5.5, .6), box(23.0, 45.0, -17.0, -13.6, -5.5, -3.4, .4))
    add("bare", plate([(28, -16, .3), (46, -16, .3), (46, -11.8, .6), (41, -10.8, .6), (33, -12.6, .5), (28, -13, .3)], 3.6, 4.4, .15))
    add("bare", plate([(42.0, -13.6, .3), (42.0, -10.4, .5), (52.0, -10.0, 1), (60.5, -7.4, .4), (61.4, -8.6, .3), (54.0, -12.0, 1), (52.0, -13.6, .3)], -6.6, -5.6, .15))


def slide(w, port, ceiling, half):
    """Under the slide, from its back plate to the breech face at `port`. ceiling: how high its groove goes. half: how wide."""
    add = lambda zone, *p: hidden(w, zone, *p, group="slide")
    # its rails, and a step along each wall
    for s in (1, -1):
        add("body", box(13.0, port - .1, -11.4, -10.5, *sorted((s * 7.8, s * (half + .1))), .12))
        add("body", skin([[(x, y, s * z) for y, z in ((ceiling + .1, half + .05), (ceiling - low, half + .05), (ceiling - low, in_), (ceiling + .1, in_ - .3))]
                          for x, low, in_ in ((16.6, 1.0, 5.6), (24, 1.0, 5.6), (27, 1.0, 6.6), (43, 1.0, 6.6), (48, 1.0, 5.9), (port - .1, 1.0, 5.9))], 20))
    # the rail that pushes the next round out of the magazine, worn bright, and the button that blocks the striker
    add("bare", plate([(51.0, ceiling + .1, 0), (52.4, ceiling - 2.6, .8), (port - .05, ceiling - 2.6, .3), (port - .05, ceiling + .1, 0)], -1.75, 1.75, .35))
    add("bare", lathe([(ceiling - 2.0, 0), (ceiling - 2.0, 1.4, .4), (ceiling - 1.7, 2.55, .5), (ceiling + .1, 2.55), (ceiling + .1, 0)], (79.6, 0, 4.7), "y", seg=20))
    add("dark", lathe([(ceiling - .06, 0), (ceiling - .06, 2.95), (ceiling + .1, 2.95), (ceiling + .1, 0)], (79.6, 0, 4.7), "y", seg=20))
    # the striker in its slot, its lug, and the plate that closes the back
    slot = [(16.4, -2.5), (36.6, -2.5), (38.4, -1.6), (39.0, 0), (38.4, 1.6), (36.6, 2.5), (16.4, 2.5)]
    add("dark", flats(*[((*[(x, ceiling - .06, z) for x, z in q],), (0, -1, 0)) for q in ((slot[0], slot[1], slot[5], slot[6]), (slot[1], slot[2], slot[4], slot[5]))]))
    add("dark", lathe([(17.0, 0), (17.0, 1.7), (28.6, 1.7), (28.6, 0)], (0, ceiling + .6, 0), "x", seg=10))
    add("bare", plate([(28.6, ceiling + .1, 0), (28.6, ceiling - 3.4, .5), (31.6, ceiling - 3.0, .5), (32.0, ceiling + .1, 0)], -1.5, 1.5, .25))
    add("dark", box(12.4, 16.4, -11.6, ceiling + .1, -5.4, 5.4, .6))
    # the breech face: polished where rounds slide up it, a hole for the pin, and the hook that pulls the case out
    rim = [(ceiling, -5.2), *[(5.2 * math.sin(a), -5.2 * math.cos(a)) for a in np.linspace(0, math.pi, 14)], (ceiling, 5.2)]
    add("bare", end_face(port + .05, rim, 1))
    hole = lambda r, n=14: [(r * math.sin(a), r * math.cos(a)) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    add("dark", end_face(port + .1, hole(1.05), 1))
    add("steel", box(port - 1.0, port + 1.7, -1.6, 3.4, 4.9, 6.6, .3))
    for s in (1, -1):  # it stands back a little between two cheeks that guide the base of the round
        add("body", box(port - .5, port + 1.1, ceiling - .1, 3.6, *sorted((s * 5.5, s * 8.6)), .3) if s < 0 else box(port - .5, port + 1.1, ceiling - .1, -2.0, 5.5, 8.6, .3))


def barrel(w, back, front, hood, solid):
    """The chamber: a hood with a hole in it, and the ramp below that lifts the round. hood: its (y, z) outline.
    solid: what it was closed, for the hands."""
    add = lambda zone, *p: hidden(w, zone, *p, group="barrel")
    w.stands += [("barrel", p) for p in solid]
    n = 40
    around = [2 * math.pi * k / n for k in range(n)]
    ring = lambda x, r: [(x, r * math.sin(a), r * math.cos(a)) for a in around]
    # the mouth: round above, and drawn down below into the ramp. Its lower lip is the first thing a bullet meets
    def mouth(x, r, drop, wide):
        out = []
        for a in around:
            y, z = r * math.sin(a), r * math.cos(a)
            if y < -r * .45:
                deep = (-y / r - .45) / .55
                y, z = y - drop * min(1, deep * 1.5), math.copysign(min(wide, abs(z) * (1 + .25 * deep)), z)
            out.append((x, y, z))
        return out
    lip = mouth(back, 5.75, 4.9, 4.9)
    lobe = [(y, z) for y, z in hood]
    low = min(y for y, _ in hood)
    # the hood's outline with the lower lobe that carries the ramp hanging from it
    i = [k for k, (y, _) in enumerate(lobe) if y == low]
    first, last = sorted(i, key=lambda k: lobe[k][1])  # its left and its right end
    hang = [(low, 6.4), (-10.6, 6.2), (-11.6, 5.0), (-11.6, -5.0), (-10.6, -6.2), (low, -6.4)]
    outline = lobe[:last + 1] + hang + lobe[last + 1:] if (last + 1) % len(lobe) == first else lobe[:first + 1] + hang[::-1] + lobe[first + 1:]
    add("steel", end_face(back, outline, -1, [(y, z) for _, y, z in lip]))
    add("steel", skin([[(x, y, z) for y, z in hood] for x in (back, front)], 30, caps=(False, True)))
    add("steel", skin([[(x, y, z) for y, z in [(low + .6, 6.4), *hang[1:5], (low + .6, -6.4)]] for x in (back, back + 7.5)], 30, caps=(False, True)))
    add("bare", skin([lip, mouth(back + 2.2, 5.2, 2.4, 4.6), mouth(back + 4.4, 5.06, .5, 5.0), ring(back + 5.6, 5.03)], 50, caps=(False, False), inward=True))
    add("steel", skin([ring(back + 5.6, 5.03), ring(back + 19.0, 5.0)], 50, caps=(False, False), inward=True))
    add("dark", skin([ring(back + 19.0, 5.0), ring(back + 19.6, 4.5), ring(back + 34, 4.5)], 30, caps=(False, False), inward=True), end_face(back + 34, [(y, z) for _, y, z in ring(0, 4.5)], -1))
    # the lug that unlocks it: a sloping notch between two teeth
    add("steel", plate([(back + 6, -6.8, 0), (back + 6, -11.4, .5), (back + 9, -12.2, .5), (back + 11.8, -9.2, .8), (back + 14.4, -9.2, .5), (back + 15.6, -12.4, .6), (back + 21, -12.4, .8), (back + 21, -6.8, 0)], -4.8, 4.8, .5))


def spring(w, y, back, front):
    """The recoil spring by itself: its front end goes along with the slide, while its rod stays with the frame."""
    hidden(w, "bare", lathe(coil(back, front, 3.35, 27, .62), (0, y, 0), "x", seg=12, corners=2), group="spring")
