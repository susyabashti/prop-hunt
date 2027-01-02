"""Embroidered patches on sleeves: each one is a stiff piece of its own with its own sharp picture, not paint on the cloth under it.

A real one is a twill ground filled with satin stitch and bound with a thick overlocked edge of 3 to 4 mm. Sizes are those of uniforms: 89 by 57 mm for the
flag of the United States, which on a right sleeve is turned round, so that the stars always lead."""
import numpy as np
from mathutils import Vector

import carrier
import cloth as c
import mounts as mt
import sew
import skel
import stuff as st
from ink import Ink, slab
from skinpaint import step

PAL = dict(dirt="#6a5a44", pale="#b8a78a", thread="#8a7a60")


class Sleeve(mt.Flat):
    """A stiff, smooth sheet round the left sleeve. tree = the shirt, axis = two points down the arm, at = metres down from the first, turn = degrees round it, + to the front, tilt = degrees on the cloth.
    u is towards the front of the arm, v up, h away from it."""

    def __init__(self, tree, axis, at, turn=0.0, half=(0.045, 0.030), tilt=0.0, clear=0.0006):
        p, e = (np.asarray(q, float) for q in axis)
        self.ax = mt.unit(p - e)  # up the arm
        o = np.array([1.0, 0, 0.45])
        o = mt.unit(o - self.ax * (o @ self.ax))
        f = np.cross(self.ax, o)
        f *= -np.sign(f[1])
        q = np.radians(turn)
        self.o, self.f = o * np.cos(q) + f * np.sin(q), f * np.cos(q) - o * np.sin(q)
        self.p, self.r, self.turned = p - self.ax * at, 0.060, np.radians(tilt)
        u, v = (k.ravel() for k in np.meshgrid(np.linspace(-half[0], half[0], 15), np.linspace(-half[1], half[1], 11)))
        for _ in range(2):  # the radius that makes a metre on the drawing a metre on the sleeve
            R = np.array([self._far(tree, *self._turn(a_, b_)) for a_, b_ in zip(u, v)])
            self.r = np.nanmean(R)
        ok = np.isfinite(R)
        M = lambda u, v: np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], -1)
        s, w = self._turn(u, v)
        k = np.linalg.lstsq(M(s, w)[ok], R[ok], rcond=None)[0]
        k[0] += np.quantile((R - M(s, w) @ k)[ok], 0.93) + clear
        self.R = lambda u, v: M(u, v) @ k
        self.wide = lambda v: self.R(0 * v, v) / self.r  # the sleeve gets narrower, the patch does not

    def _turn(self, u, v, way=1):
        a_, b_ = np.cos(self.turned), way * np.sin(self.turned)
        return u * a_ - v * b_, u * b_ + v * a_

    def _out(self, u):
        q = u / self.r
        return self.o * np.cos(q)[..., None] + self.f * np.sin(q)[..., None]

    def _far(self, tree, u, v):
        d, p = self._out(np.asarray(u, float)), self.p + self.ax * v
        h = tree.ray_cast(Vector(p + d * 0.16), Vector(-d), 0.16)[3]
        return 0.16 - h if h is not None else np.nan

    def __call__(self, u, v, h=0.0):
        u, v, h = (np.asarray(q, float) for q in np.broadcast_arrays(np.asarray(u, float), v, h))
        u, v = self._turn(u, v)
        u = u / self.wide(v)
        return self.p + self.ax * v[..., None] + self._out(u) * (self.R(u, v) + h)[..., None]

    def uv(self, P):
        d = P - self.p
        v = d @ self.ax
        return np.stack(self._turn(np.arctan2(d @ self.f, d @ self.o) * self.r * self.wide(v), v, -1), 1)


def threads(k, on, along, col, pitch=0.00050, seed=0, high=0.00022, wild=0.5):
    """Satin stitch where `on` is 1: threads side by side, `along` = metres across them."""
    t = k.t
    n = st.n_(t.P, 260, 881 + seed, 2)
    w = 0.5 + 0.5 * np.sin(along * 2 * np.pi / pitch + wild * 2 * n)
    C = st.shade(st.base(t, col), 0.74 + 0.34 * w + 0.07 * n + 0.05 * st.n_(t.P, 60, 883 + seed, 2))
    k.C = k.C * (1 - on[:, None]) + C * on[:, None]
    k.r = (k.r * (1 - on) + on * (0.62 - 0.10 * w)).astype(np.float32)
    return k.up(high * on * w)


def bound(k, e, col, wide=0.0036, pitch=0.00115):
    """The overlocked edge: thick slanting stitches over the rim, e = distance to the outline."""
    t = k.t
    on = step(wide + 0.0002, wide - 0.0002, e)
    run = np.where(np.abs(np.abs(t.u) - t.half[0]) < np.abs(np.abs(t.v) - t.half[1]), t.v, t.u)
    k.dim(0.55 * step(0.0011, 0.0, np.abs(e - wide - 0.0003)))
    threads(k, on, run + 0.35 * e, col, pitch, 5, 0.0004, 0.25)
    q = np.clip(e / wide, 0, 1)
    return k.up(0.0010 * on * np.sqrt(np.clip(1 - (2 * q - 1) ** 2, 0, 1))).dim(0.30 * on * np.abs(2 * q - 1) ** 3)


def stroke(u, v, a_, b_):
    """Distance to the line from a_ to b_."""
    p, e = np.stack([u - a_[0], v - a_[1]], 1), np.asarray(b_, float) - a_
    s = np.clip(p @ e / (e @ e), 0, 1)
    return np.linalg.norm(p - s[:, None] * e, axis=1)


def us_flag(dark="#4b3220", canton="#3c2819", pale="#b99468", star="#d2b88c", edge="#b08a5c"):
    """The flag of the United States as it is sewn for desert uniforms, in brown and tan: thirteen stripes, and fifty stars in nine rows of six and five."""
    def paint(t):
        w, h = 2 * t.half[0] - 0.0072, 2 * t.half[1] - 0.0072
        k = Ink(t, dict(PAL, nylon=dark), "nylon")
        k.weave(None, 1.0)
        x, y = w / 2 - t.u, h / 2 - t.v  # from the corner with the stars, which leads
        row = np.clip(np.floor(y / (h / 13)), 0, 12)
        light = np.mod(row, 2) == 1
        threads(k, np.ones(len(x), np.float32), x + 0.12 * y, dark, seed=1)
        edge_ = np.abs(y - np.round(y / (h / 13)) * h / 13)
        threads(k, light * step(0.0, 0.00025, edge_), x - 0.12 * y, pale, seed=2, high=0.0003)
        k.up(0.0004 * light * step(0.0, 0.0006, edge_)).dim(0.45 * step(0.0005, 0.0, edge_) * ~light)
        cw, ch = 0.45 * w, h * 7 / 13
        box = (x < cw) & (y < ch)
        threads(k, box.astype(np.float32), y * 1.0 + 0.25 * x, canton, seed=3)
        k.dim(0.5 * step(0.0005, 0.0, np.maximum(np.abs(x - cw) + 9 * (y > ch), 0)))
        gx, gy = cw / 12, ch / 10
        a_ = np.round((x / gx - 1) / 2) * 2 + 1  # the six of odd rows
        b_ = np.round((y / gy - 1) / 2) * 2 + 1
        c_, d_ = np.round(x / gx / 2) * 2, np.round(y / gy / 2) * 2  # the five of even rows
        best = np.full(len(x), 9.0)
        glow = np.zeros(len(x))
        R = min(gx, gy) * 1.02
        for cx, cy, ok in ((a_, b_, (a_ > 0) & (a_ < 12) & (b_ > 0) & (b_ < 10)), (c_, d_, (c_ > 1) & (c_ < 11) & (d_ > 1) & (d_ < 9))):
            dx, dy = -(x - cx * gx), -(y - cy * gy)
            s = carrier.star(dx, dy, R)
            s = np.where(ok & box, s, 9)
            an = np.mod(np.arctan2(dx, dy) + np.pi / 5, 2 * np.pi / 5) - np.pi / 5
            m = s < best
            best, glow = np.where(m, s, best), np.where(m, np.abs(an) / (np.pi / 5), glow)
        on = step(0.00012, -0.00012, best)
        k.dim(0.45 * step(0.0005, 0.0, np.where(best > 0, best, 9)))
        k.tint(star, 0.97 * on).up(0.0006 * on * (1 - 0.6 * glow)).dim(0.35 * on * glow ** 2)
        k.r = (k.r * (1 - on) + 0.55 * on).astype(np.float32)
        return bound(k, t.e, edge).done()
    return paint


def il_flag(ground="#2b2622", blue="#2f62b4", pale="#3f86d8", edge="#2454a6"):
    """The flag of Israel in blue thread on a dark ground: two stripes and the star between them."""
    def paint(t):
        w, h = 2 * t.half[0] - 0.0068, 2 * t.half[1] - 0.0068
        k = Ink(t, dict(PAL, nylon=ground), "nylon")
        k.weave(None, 1.0)
        threads(k, np.ones(len(t.u), np.float32), t.u + 0.2 * t.v, ground, 0.0006, 1)
        q = np.abs(t.v) - 0.345 * h
        on = step(0.0002, -0.0002, np.abs(q) - 0.072 * h)
        k.dim(0.4 * step(0.0005, 0.0, np.abs(np.abs(q) - 0.072 * h)))
        threads(k, on, t.u - 0.12 * t.v, pale, seed=2, high=0.0003).up(0.0004 * on)
        R, d, run = 0.20 * h, np.full(len(t.u), 9.0), t.u
        for s in (1, -1):
            c_ = [R * np.array([np.sin(a_), s * np.cos(a_)]) for a_ in np.radians([0, 120, 240])]
            for i in range(3):
                e = stroke(t.u, t.v, c_[i], c_[(i + 1) % 3])
                along = mt.unit(c_[(i + 1) % 3] - c_[i])
                run = np.where(e < d, t.u * along[0] + t.v * along[1], run)
                d = np.minimum(d, e)
        on = step(0.00095, 0.00065, d)
        k.dim(0.4 * step(0.0018, 0.0009, d) * (1 - on))
        threads(k, on, run, pale, seed=3, high=0.0003).up(0.0004 * on)
        return bound(k, t.e, edge, 0.0034).done()
    return paint


def evenly(mount, x, W):
    """A stiff patch follows the sleeve as a whole: from edge to edge its weights change in a straight line, so that no corner is pulled along alone."""
    u, v = mount.uv(x).T
    M = np.stack([np.ones(len(u)), u, v], 1)
    k = np.clip(M @ np.linalg.lstsq(M, W, rcond=None)[0], 0, None)
    return (k / k.sum(1, keepdims=True)).astype(W.dtype)


def on_sleeves(name, shirt, B, paint, size, at, turn=0.0, tilt=0.0, thick=0.0022, scale=3.6, lift=0.0006):
    """The same patch on both upper arms. shirt = its game piece, at = metres below the shoulder. Each sleeve has folds of its own, so each patch is laid by itself."""
    half, names, out = np.array(size) / 2, skel.weights()[1], []
    M = np.array([-1.0, 1, 1])
    ring = mt.dense(mt.box(*size, 0.0025, 3), 0.018)

    def painter(t):
        t.half = half
        return paint(t)
    for s in (1, -1):  # the right sleeve is laid as if it were the left one, and turned over
        side = 1 if s > 0 else M
        x, w = shirt.x * side, shirt.W if s > 0 else sew.mirror_weights(shirt.W, names)
        m = Sleeve(c.bvh(shirt.hi["x"] * side, shirt.hi["F"]), (B["upperarm_l"][1], B["lowerarm_l"][1]), at, turn, half, tilt, lift)
        p = mt.pad(name, m, ring, [(0.0, -0.0045), (0.0, thick * 0.55), (0.0011, thick)], painter, W=lambda v, x=x, w=w, m=m: evenly(m, v, sew.nearest(x, v, w)[0]), grid=0.017, scale=scale, fine=0.0016)
        if s < 0:
            p = mt.mirrored(p)
            p.W = sew.mirror_weights(p.W, names)
        out.append(p)
    return out
