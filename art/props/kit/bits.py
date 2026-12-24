"""Pieces that several props share: wheels, foliage, flowers, fruit, cloth, stitches."""
import math

from . import materials as M
from .shapes import (TAU, V, ball, beam, bolt, box, curve, cyl, group, hoop, lathe, leaf, moved,
                     ring, rng, rounded, tube)


def cooper(R, H, wood, hoops, staves=14, belly=0.24, hoop_at=(0.10, 0.29, 0.71, 0.90), hoop_h=0.072,
           thick=0.055, lid=True, lid_mat=None, open_top=False, top_scale=1.0):
    """Coopered barrels and tubs: bent staves held by hoops. Returns radius(z)."""

    def rad(z):
        t = z / H * 2 - 1
        flare = 1 + (top_scale - 1) * z / H
        return R * (1 - belly * t * t) * flare

    w = TAU * R / staves * 0.985
    for i in range(staves):
        def bend(v):
            z = v.z + H / 2
            r = rad(z)
            a = v.x / R
            return ((r + v.y) * math.sin(a), (r + v.y) * math.cos(a), z)
        lift = rng().uniform(-0.006, 0.006) * H
        box(w, thick, H + lift, wood, rot=(0, 0, 360 * i / staves), bevel=thick * 0.26, seg=2,
            cuts=(2, 0, 7), bend=bend)
    for f in hoop_at:
        z, h = f * H, hoop_h * H
        o = thick / 2
        a, b = rad(z - h / 2) + o, rad(z + h / 2) + o
        t = thick * 0.42
        lathe(rounded([(a - t, z - h / 2), (a + t, z - h / 2, t * .6), (b + t, z + h / 2, t * .6),
                       (b - t, z + h / 2)], 2), hoops, seg=44)
        for k in (-1, 1):
            an = -math.pi / 2 + k * 0.05
            r = rad(z) + o + t
            bolt((math.cos(an) * r, math.sin(an) * r, z), hoops, h * 0.17,
                 (90, 0, math.degrees(an) + 90))
    if lid:
        for z in ((H * 0.045,) if open_top else (H * 0.045, H * 0.945)):
            rr = rad(z) - thick * 0.2
            n = 5
            bw = rr * 2 / n
            for i in range(n):
                x = (i - (n - 1) / 2) * bw
                l = 2 * math.sqrt(max(0.0, rr * rr - (abs(x) - bw * 0.1) ** 2))
                box(bw * 0.98, l * 0.985, H * 0.036, lid_mat or wood, (x, 0, z), bevel=H * 0.009, grain="y")
    return rad


def wheel(R, w, wood, tyre, loc, tilt=0, spokes=8):
    """A cart wheel standing upright, turning around Y."""

    def make():
        ring(R * 0.80, R * 0.16, w, wood, (0, 0, -w / 2), seg=36, bevel=w * 0.16)
        ring(R * 0.955, R * 0.05, w * 0.9, tyre, (0, 0, -w * 0.45), seg=36, bevel=w * 0.1)
        for i in range(spokes):
            a = TAU * i / spokes
            c, s = math.cos(a), math.sin(a)
            beam((c * R * 0.12, s * R * 0.12, 0), (c * R * 0.84, s * R * 0.84, 0), w * 0.62, w * 0.62,
                 wood, bevel=w * 0.14)
        lathe(rounded([(0, -w * 0.95), (R * .15, -w * 0.95, .015), (R * .21, -w * 0.4, .02),
                       (R * .21, w * 0.4, .02), (R * .15, w * 0.95, .015), (0, w * 0.95)]), wood, seg=20)
        for z in (-w * 0.72, w * 0.72):
            hoop(R * .175, w * 0.12, tyre, (0, 0, z), n=20, seg=8)
        lathe(rounded([(R * .085, w * .9), (R * .07, w * 1.2, .01), (0, w * 1.25)]), tyre, seg=14)
        lathe(rounded([(0, -w * 1.25), (R * .07, -w * 1.2, .01), (R * .085, -w * .9)]), tyre, seg=14)

    return moved(moved(group(make), rot=(90, 0, 0)), loc, (0, 0, tilt))


def scatter_ball(n, seed_offset=0.0):
    """Evenly spread directions on a sphere."""
    out = []
    ga = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - z * z)
        out.append(V(math.cos(ga * i + seed_offset) * r, math.sin(ga * i + seed_offset) * r, z))
    return out


def aim(d, roll=0.0):
    """Rotation (degrees) that points a leaf's +Y along direction d, with its face up."""
    yaw = math.degrees(math.atan2(-d.x, d.y))
    pitch = math.degrees(math.asin(max(-1, min(1, d.z))))
    return (pitch, roll, yaw)


def bush(centre, R, n, size, mat, squash=1.0, fill="#4f6a2a", droop=0.35, inner=True, low=-0.75):
    """A ball of plump leaves over a dark core."""
    c = V(*centre)
    q = rng()
    if inner:
        ball(R * 0.80, M.leafy(fill, tip=fill, vein=size), c, scale=(1, 1, squash), sub=2,
             shape=lambda v: v * (1 + 0.10 * math.sin(v.x * 7 + v.y * 5) * math.cos(v.z * 6)))
    for d in scatter_ball(n, q.uniform(0, 6)):
        if d.z < low:
            continue
        d2 = (d + V(q.uniform(-.25, .25), q.uniform(-.25, .25), q.uniform(-.2, .2))).normalized()
        r = R * q.uniform(0.70, 0.88)
        p = c + V(d.x * r, d.y * r, d.z * r * squash)
        o = (d2 + V(0, 0, -droop + 0.35)).normalized()
        s = size * q.uniform(0.8, 1.25)
        leaf(mat, s, s * 0.52, p, aim(o, q.uniform(-40, 40)), curl=0.25)


def flower(loc, d, r, petal, heart, n=5):
    """A chunky open flower facing direction d."""
    d = V(*d).normalized()
    rot = aim(d)

    def make():
        for i in range(n):
            leaf(petal, r, r * 0.95, (0, 0, 0), (28, 0, 360 * i / n), curl=0.1, fold=0.12)
        ball(r * 0.26, heart, (0, 0, r * 0.12), sub=1)

    # The flower is built facing +Z. Tip it so +Z becomes d.
    moved(moved(group(make), rot=(-90, 0, 0)), loc, rot)


def orange(loc, r, mat, stalk=True):
    q = rng()
    ball(r, mat, loc, (q.uniform(-40, 40), q.uniform(-40, 40), q.uniform(0, 360)), scale=(1, 1, 0.94), sub=2)


def handle_arc(a, b, lift, r, mat, n=9, axis=(0, 0, 1), flat=1.0, seg=10):
    """A bail handle from a to b, bulging along `axis`."""
    a, b, u = V(*a), V(*b), V(*axis)
    pts = []
    for i in range(n):
        t = i / (n - 1)
        pts.append(a.lerp(b, t) + u * lift * math.sin(math.pi * t) ** 0.7)
    return tube(pts, r, mat, seg=seg, smooth=2, flat=flat)


def folded_cloth(sx, sy, h, mat, loc, rot=(0, 0, 0), layers=3):
    """A soft folded stack of cloth."""
    from .shapes import box as _box

    def make():
        for i in range(layers):
            k = h / layers
            _box(sx * rng().uniform(.95, 1.02), sy * rng().uniform(.95, 1.02), k * 0.98, mat,
                 (rng().uniform(-.01, .01), 0, k * (i + .5)), (0, 0, rng().uniform(-3, 3)), bevel=k * 0.45, seg=4,
                 cuts=(6, 3, 0), grain="x")
    return moved(group(make), loc, rot)
