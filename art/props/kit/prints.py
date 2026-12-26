"""Printed packages: puts a picture on a part as its printing. The pictures are drawn by `art/props/labels.py`.

A pattern made here goes into any recipe that takes `pattern`. The part must be made with `raw=True` and its grain along
Z, because the picture is laid out in the part's own metres."""
import math


def around(path, z0, z1, turn=0.0):
    """Once around a round part, between two heights. The picture's middle faces the front."""
    def pattern(g, S, base):
        x, y, z = g.split(g.p)
        u = g.frac(g.add(g.div(g.angle(y, x), math.tau), .75 + turn / 360))
        col, a = g.image(path, u, g.div(g.sub(z, z0), z1 - z0))
        return g.mix(base, col, g.mul(a, g.mul(g.step(z0 - .001, z0 + .001, z), g.step(z1 + .001, z1 - .001, z))))
    return pattern


def boxed(path, hx, hy, z0, z1):
    """Around the four sides of a box: front, right, back and left lie side by side in the picture."""
    def pattern(g, S, base):
        x, y, z = g.split(g.p)
        fx, fy = g.div(x, hx), g.div(y, hy)
        side = g.math("GREATER_THAN", g.absolute(fx), g.absolute(fy))
        plus = g.math("GREATER_THAN", fx, 0.0)
        back = g.math("GREATER_THAN", fy, 0.0)

        def panel(n, t):
            return g.add(n, g.clamp(g.mul(g.add(t, 1.0), .5)))
        left, front = g.mul(fy, -1.0), g.mul(fx, -1.0)
        u = g.fmix(g.fmix(panel(0.0, fx), panel(2.0, front), back), g.fmix(panel(3.0, left), panel(1.0, fy), plus), side)
        col, a = g.image(path, g.div(u, 4.0), g.div(g.sub(z, z0), z1 - z0))
        return g.mix(base, col, a)
    return pattern


def flat(path, w, h, at=(0, 0), axes="xz", both=False):
    """On a flat part, seen from the front (axes xz) or from above (xy). `both` turns it the right way round on the back."""
    def pattern(g, S, base):
        c = dict(zip("xyz", g.split(g.p)))
        a, b = g.sub(c[axes[0]], at[0]), g.sub(c[axes[1]], at[1])
        if both:
            a = g.mul(a, g.fmix(1.0, -1.0, g.math("GREATER_THAN", c["y"], 0.0)))
        u, v = g.add(g.div(a, w), .5), g.add(g.div(b, h), .5)
        col, al = g.image(path, u, v)
        inside = g.mul(g.step(.501, .499, g.absolute(g.sub(u, .5))), g.step(.501, .499, g.absolute(g.sub(v, .5))))
        return g.mix(base, col, g.mul(al, inside))
    return pattern
