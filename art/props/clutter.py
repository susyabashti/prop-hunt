"""The small loose things that scatter when someone runs past or shoots: apples, coins, leaves.

Nobody can hide as one of these, so none of them may look like a prop. Each has at most 300 triangles
and one small picture, because a map holds dozens of them. The shapes are therefore built close to
their final triangle count, and the finer relief is painted into the normal picture. They are measured
here at life size, and `scale` then makes them as chunky as the props.
"""
import math

import bmesh

from kit import materials as M
from kit.catalog import thing
from kit.shapes import TAU, V, ball, box, lathe, moved, noise, part, tube


def crisp(ob, degrees=38):
    """Mark corners sharper than this as hard, so that flat faces stay flat."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle() > math.radians(degrees):
            e.smooth = False
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def blade(outline, thick, mat, lift, rings=(0.55,), **kw):
    """A thin leaf shape with a sharp rim: outline in XY, two sides that meet at the edge.
    lift(x, y) gives its height, so it can curl."""
    bm = bmesh.new()
    n = len(outline)
    cx, cy = (sum(p[i] for p in outline) / n for i in (0, 1))
    rim = [bm.verts.new((x, y, lift(x, y))) for x, y in outline]
    for side in (1, -1):
        last = rim
        for k in rings:
            ring = []
            for x, y in outline:
                px, py = cx + (x - cx) * k, cy + (y - cy) * k
                ring.append(bm.verts.new((px, py, lift(px, py) + side * thick / 2)))
            for i in range(n):
                j = (i + 1) % n
                for f in ((last[i], last[j], ring[j]), (last[i], ring[j], ring[i])):   # Cut alike on both sides, so they never cross
                    bm.faces.new(f if side > 0 else f[::-1])
            last = ring
        c = bm.verts.new((cx, cy, lift(cx, cy) + side * thick / 2))
        for i in range(n):
            f = (last[i], last[(i + 1) % n], c)
            bm.faces.new(f if side > 0 else f[::-1])
    bm.edges.ensure_lookup_table()
    for i in range(n):
        e = bm.edges.get((rim[i], rim[(i + 1) % n]))
        e.seam = True
        e.smooth = False
    return part(bm, mat, raw=True, **kw)


def stem(points, r, mat, **kw):
    """A thin four-sided stalk with closed ends."""
    ob = tube(points, r, mat, seg=4, caps=False, **kw)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    done = bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if len(e.link_faces) == 1], sides=4)
    for f in done["faces"]:
        for e in f.edges:
            e.seam, e.smooth = True, False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def line(g, u, v, a, b, w):
    """1 on the line from a to b, w wide, in the plane (u, v)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    dx, dy = dx / n, dy / n
    pu, pv = g.sub(u, a[0]), g.sub(v, a[1])
    along = g.add(g.mul(pu, dx), g.mul(pv, dy))
    over = g.sub(along, g.math("MINIMUM", g.math("MAXIMUM", along, 0.0), n))
    off = g.sub(g.mul(pv, dx), g.mul(pu, dy))
    return g.step(w, w * .55, g.length(over, off))


def top(g, first, *rest):
    for r in rest:
        first = g.most(first, r)
    return first


# ---------------------------------------------------------------- village


@thing("village", "apple", "Apple", 1.35, 300, "ball", "wood",
       "Cherry red with a golden blush, a dimple and a short stalk.", surface=dict(coat=.35))
def apple():
    R = .041

    def skin(g, S):
        x, y, z = g.split(g.p)
        a = g.angle(y, x)
        streak = g.noise(g.vec(g.mul(g.sin(a), 6.0), g.mul(g.sin(g.add(a, 1.57)), 6.0), g.mul(z, 14.0)), 1.6, 2.0)
        side = g.add(g.mul(g.sin(g.add(a, .6)), .5), .5)
        blush = g.mul(g.step(.45, 1.0, side), g.step(.30, .72, streak))
        col = g.mix(g.mix("#a81f1c", "#d23a26", streak), "#efb040", g.mul(blush, .85))
        well = g.step(.016, .004, g.length(x, y))
        col = g.mix(col, "#a9b04a", g.mul(well, .8))
        dots = g.step(.17, .10, g.cells(g.p, 190.0))
        col = g.mix(col, "#f3d08a", g.mul(dots, .45))
        return dict(color=col, rough=.30, height=streak, bump=.12, crease_amount=.55, gradient=.4)
    m = M.custom(build=skin)
    pr = [(0, .0052), (.009, .0012), (.018, 0), (.0305, .008), (.0400, .024), (.0425, .041), (.0385, .058),
          (.027, .0705), (.015, .0715), (.006, .0665), (0, .0625)]
    pr = pr[:2] + pr[3:]
    lathe(pr, m, seg=13, raw=True, bend=lambda p: V(p.x * (1 + .05 * math.cos(math.atan2(p.y, p.x) * 5) * (p.z / .07)),
                                                    p.y * (1 + .05 * math.cos(math.atan2(p.y, p.x) * 5) * (p.z / .07)), p.z))
    stem([(0, 0, .063), (.002, .001, .072), (.006, .002, .080)], .0021, M.smooth("#5b3a22", .7))
    leaf = M.leafy("#6f9a3a", vein=.012)
    blade([(0, 0), (.007, .006), (.018, .0065), (.028, 0), (.018, -.0065), (.007, -.006)], .0012, leaf,
          lambda x, y: .010 * math.sin(x / .028 * 2.4), rings=(), loc=(.002, .001, .0705), rot=(0, 0, 200))


@thing("village", "lemon", "Lemon", 1.3, 200, "ball", "rubber",
       "Fat and bright yellow, with a green tip.", surface=dict(coat=.25))
def lemon():
    def peel(g, S):
        x, y, z = g.split(g.p)
        n = g.noise(g.p, 30.0, 2.0)
        pores = g.step(.32, .10, g.cells(g.p, 330.0))
        col = g.mix("#e9b322", "#f6d53c", n)
        col = g.mix(col, "#93a83a", g.mul(g.step(.034, .046, z), .85))
        col = g.mix(col, "#c98a1c", g.mul(pores, .35))
        return dict(color=col, rough=.38, height=g.mul(pores, -1.0), bump=.35, crease_amount=.4, gradient=.5)
    m = M.custom(build=peel)
    pr = [(0, -.047), (.0055, -.046), (.009, -.040), (.020, -.032), (.0285, -.016), (.0305, 0), (.0285, .016),
          (.0195, .032), (.0085, .0405), (.006, .0455), (0, .0465)]
    lathe(pr, m, rot=(0, 90, 0), seg=14, raw=True, wobble=.03)


@thing("village", "clay-cup", "Clay cup", 1.6, 300, "cylinder", "ceramic",
       "A little terracotta cup with a cream band. It has no handle.")
def clay_cup():
    def clay(g, S):
        x, y, z = g.split(g.p)
        n = g.noise(g.p, 40.0, 3.0)
        a = g.angle(y, x)
        rings = g.sin(g.mul(z, 1500.0))
        col = g.mix("#b3603c", "#cc7d52", n)
        wave = g.add(z, g.mul(g.sin(g.mul(a, 9.0)), .0016))
        band = g.mul(g.step(.0335, .0345, wave), g.step(.0535, .0525, wave))
        thin = g.mul(g.step(.0275, .0283, z), g.step(.0305, .0297, z))
        outside = g.step(.0314, .0321, g.length(x, y))
        paint = g.mul(g.mul(g.most(band, thin), outside), g.step(.30, .42, g.noise(g.p, 90.0, 2.0)))
        zig = g.absolute(g.sub(g.frac(g.mul(a, 14 / TAU)), .5))
        blue = g.mul(g.step(.0045, .0036, g.absolute(g.sub(z, g.add(.0365, g.mul(zig, .026))))), band)
        col = g.mix(g.mix(col, "#efdcb6", paint), "#2f7f8c", g.mul(blue, paint))
        return dict(color=col, rough=g.fmix(.80, .55, paint), height=g.add(g.mul(rings, .12), g.mul(n, .5)), bump=.35,
                    crease_amount=.7)
    m = M.custom(build=clay)
    pr = [(0, .003), (.019, .002), (.0215, 0), (.024, .003), (.0325, .022), (.0345, .044), (.0335, .062), (.0318, .0655),
          (.0298, .062), (.0305, .042), (.026, .016), (0, .0095)]
    lathe(pr[1:], m, seg=14, raw=True, wobble=.012)


def _veins(g, x, y, lines, w):
    out = None
    for a, b in lines:
        l = line(g, x, y, a, b, w)
        out = l if out is None else g.most(out, l)
    return out


@thing("village", "vine-leaf", "Vine leaf", 1.5, 4, "box", "fabric",
       "Five points, turning from green at the veins to orange and red.", flutters=True, pitch=48)
def vine_leaf():
    # Half of the outline, from the stem to the tip, then mirrored
    half = [(.000, .000), (.010, -.014), (.026, -.018), (.036, -.008), (.047, -.004), (.040, .010), (.044, .022),
            (.058, .036), (.043, .040), (.031, .038), (.028, .050), (.018, .062), (.012, .078)]
    o = half + [(0, .094)] + [(-x, y) for x, y in half[:0:-1]]
    c = (0, .010)
    ribs = [((0, 0), (0, .088)), (c, (.052, .034)), (c, (-.052, .034)), ((0, .002), (.040, -.006)), ((0, .002), (-.040, -.006)),
            ((0, .040), (.020, .060)), ((0, .040), (-.020, .060)), ((.024, .020), (.040, .016)), ((-.024, .020), (-.040, .016)),
            ((.020, .018), (.030, .034)), ((-.020, .018), (-.030, .034))]

    def tint(g, S):
        x, y, z = g.split(g.p)
        n = g.noise(g.p, 34.0, 3.0, .6)
        near = _veins(g, x, y, ribs[:5], .017)
        rib = _veins(g, x, y, ribs, .0018)
        col = g.mix("#c4471f", "#e58a2a", g.step(.35, .65, n))
        col = g.mix(col, "#b9a23a", g.mul(g.mul(near, .75), g.step(.70, .40, n)))
        col = g.mix(col, "#8f2a1c", g.mul(g.step(.60, .74, g.noise(g.p, 60.0, 2.0)), .6))
        col = g.mix(col, "#f0cf86", g.mul(rib, .85))
        return dict(color=col, rough=.62, height=g.add(rib, g.mul(n, .3)), bump=.7, crease_amount=.3, gradient=0)
    m = M.custom(build=tint)

    def lift(x, y):
        return .010 * math.cos(x * 62) * -1 + .010 + 5.5 * (y - .035) ** 2 + 2.6 * x * x + .9 * x * (y - .03)
    blade(o, .0014, m, lift, rings=(.55,))
    stem([(0, .004, lift(0, .004)), (.002, -.018, lift(0, .004) + .001), (.008, -.040, lift(0, .004) + .006)], .0016,
         M.smooth("#a8562c", .6), radii=[1, .9, 1.3])


@thing("village", "gold-leaf", "Golden leaf", 1.7, 3, "box", "fabric",
       "A round leaf with a pointed tip, golden with a green middle.", flutters=True, pitch=48)
def gold_leaf():
    L = .078
    half = []
    for i in range(1, 11):
        t = i / 11
        w = .031 * math.sin(math.pi * t ** .62) ** .85
        half.append((w + (.0014 if i % 2 else -.0010), t * L))
    o = [(0, 0)] + half + [(0, L + .006)] + [(-x, y) for x, y in half[::-1]]
    ribs = [((0, 0), (0, L))] + [((0, y), (s * w, y + .017)) for y, w in ((.012, .026), (.026, .025), (.040, .019), (.053, .012))
                                 for s in (1, -1)]

    def tint(g, S):
        x, y, z = g.split(g.p)
        n = g.noise(g.p, 40.0, 3.0, .6)
        rib = _veins(g, x, y, ribs, .0018)
        mid = g.step(.026, .004, g.absolute(x))
        col = g.mix("#e0982a", "#f2c544", g.step(.35, .65, n))
        col = g.mix(col, "#9caa3e", g.mul(g.mul(mid, .7), g.step(.075, .02, y)))
        col = g.mix(col, "#b5652a", g.mul(g.step(.62, .72, g.noise(g.p, 75.0, 2.0)), .7))
        col = g.mix(col, "#fbe7a2", g.mul(rib, .8))
        return dict(color=col, rough=.58, height=g.add(rib, g.mul(n, .3)), bump=.6, crease_amount=.3, gradient=0)
    m = M.custom(build=tint)

    def lift(x, y):
        return .004 + 4.0 * (y - .034) ** 2 + 9.0 * x * x * (.35 + y / L) - .5 * abs(x) * .1
    blade(o, .0013, m, lift, rings=(.52,))
    stem([(0, .003, lift(0, .003)), (-.002, -.014, lift(0, .003) + .002), (-.006, -.030, lift(0, .003) + .007)], .0014,
         M.smooth("#b98a34", .6), radii=[1, .9, 1.25])


@thing("village", "pebble", "Pebble", 1.6, 350, "ball", "stone",
       "Smooth river stone with one pale stripe. It lies wherever paving meets earth.")
def pebble():
    def rock(g, S):
        x, y, z = g.split(g.p)
        n = g.noise(g.p, 28.0, 4.0, .6)
        sp = g.noise(g.p, 210.0, 2.0)
        col = g.mix("#837a72", "#b3a798", g.step(.3, .7, n))
        col = g.mix(col, "#5f5a5c", g.mul(g.step(.60, .70, sp), .6))
        s = g.add(g.add(g.mul(x, .8), g.mul(z, .55)), g.mul(g.sub(n, .5), .012))
        stripe = g.step(.0034, .0022, g.absolute(g.sub(s, .006)))
        col = g.mix(col, "#e6dccb", g.mul(stripe, .85))
        return dict(color=col, rough=.62, height=g.add(n, g.mul(sp, .3)), bump=.35, crease_amount=.6)
    m = M.custom(build=rock)
    ball(1, m, sub=2, scale=(.031, .024, .016), raw=True,
         shape=lambda v: v * (1 + .16 * noise.noise(v * 1.15 + V(3.1, .4, 1.7))))


# ---------------------------------------------------------------- workshop


@thing("workshop", "toy-block", "Toy block", 1.9, 220, "box", "wood",
       "Painted wooden cube with a star, a heart and the letter A. The corners are worn to bare wood.")
def toy_block():
    H = .0275

    def paint(g, S):
        x, y, z = g.split(g.p)
        ax, ay, az = g.absolute(x), g.absolute(y), g.absolute(z)
        k = 1 / H
        on_x, on_z = g.step(.97, .985, g.mul(ax, k)), g.step(.97, .985, g.mul(az, k))

        def panel(u, v, colour, mark):
            """A coloured panel in a frame of bare wood, with a cream mark."""
            frame = g.step(.74, .70, g.most(g.absolute(u), g.absolute(v)))
            return frame, g.mix(colour, "#f7e8c8", mark)

        def star(u, v):
            a = g.add(g.angle(u, v), math.pi)
            s = g.sub(g.math("MODULO", g.add(a, math.pi / 5), TAU / 5), math.pi / 5)
            r = g.length(u, v)
            c = g.math("COSINE", s)
            edge = g.add(g.mul(r, c), g.mul(g.absolute(g.mul(r, g.sin(s))), 2.1))
            return g.step(.72, .68, edge)

        def heart(u, v):
            u, v = g.mul(u, 2.4), g.add(g.mul(v, 2.4), .10)
            q = g.sub(g.add(g.mul(u, u), g.mul(v, v)), 1.0)
            f = g.sub(g.mul(g.mul(q, q), q), g.mul(g.mul(u, u), g.mul(g.mul(v, v), v)))
            return g.step(.06, -.03, f)

        def letter(u, v):
            u = g.absolute(u)
            return g.most(line(g, u, v, (.0, .48), (.36, -.48), .11), line(g, u, v, (0, -.14), (.24, -.14), .09))
        X, Y, Z = g.mul(x, k), g.mul(y, k), g.mul(z, k)
        fz, cz = panel(X, Y, "#e0a126", star(X, Y))
        # Turn the marks so that they read upright on both of the opposite sides
        u = g.mul(Y, g.math("SIGN", x))
        fx, cx = panel(u, Z, "#1f8f88", letter(u, Z))
        w = g.mul(X, g.mul(g.math("SIGN", y), -1.0))
        fy, cy = panel(w, Z, "#c5352b", heart(w, Z))
        col = g.mix(g.mix(cy, cx, on_x), cz, on_z)
        inside = g.fmix(g.fmix(fy, fx, on_x), fz, on_z)
        n = g.noise(g.vec(g.mul(x, 60.0), g.mul(y, 60.0), g.mul(z, 9.0)), 2.2, 3.0)
        wood = g.mix("#c08a52", "#dcab72", n)
        chip = g.step(.73, .66, g.noise(g.p, 95.0, 3.0))
        col = g.mix(wood, col, g.mul(inside, chip))
        return dict(color=col, rough=g.fmix(.68, .42, inside), height=g.add(g.mul(n, .25), g.mul(inside, -.6)), bump=.35,
                    edge="#e3bb84", edge_width=.05, crease_amount=.5, gradient=.5)
    box(H * 2, H * 2, H * 2, M.custom(build=paint), (0, 0, H), bevel=.0042, seg=2, grain="z", raw=True)


@thing("workshop", "marble", "Glass marble", 1.9, 120, "ball", "glass",
       "Milky glass with a ribbon of blue and orange twisted through it.", surface=dict(coat=1.0))
def marble():
    def swirl(g, S):
        x, y, z = g.split(g.p)
        a = g.add(g.angle(y, x), g.mul(z, 150.0))
        n = g.noise(g.p, 55.0, 2.0)
        s = g.add(g.sin(g.mul(a, 2.0)), g.mul(g.sub(n, .5), .9))
        t = g.sin(g.add(g.mul(a, 2.0), 1.35))
        col = g.mix("#bfe0d8", "#e8f1e2", n)
        col = g.mix(col, "#2456b8", g.step(.25, .55, s))
        col = g.mix(col, "#e8742a", g.step(.55, .80, t))
        col = g.mix(col, "#f8efd8", g.mul(g.step(.10, .24, s), g.step(.40, .27, s)))
        return dict(color=col, rough=.08, crease_amount=0, gradient=0)
    ball(.017, M.custom(build=swirl), sub=2, rot=(25, 40, 0), raw=True)


@thing("workshop", "small-cog", "Small brass cog", 1.9, 180, "cylinder", "metal",
       "Eight fat teeth and a round hole. Rubbed bright on its corners.")
def small_cog():
    R, r0, hole, w, N = .031, .0235, .0085, .009, 8
    outline = []
    for i in range(N):
        a = TAU * i / N
        for da, rr in ((-.27, r0), (-.165, R), (.165, R), (.27, r0)):
            outline.append((math.cos(a + da) * rr, math.sin(a + da) * rr))
    n = len(outline)
    bm = bmesh.new()
    k = .0014

    def ring(pts, z):
        return [bm.verts.new((x, y, z)) for x, y in pts]
    inner = [(math.cos(TAU * i / n + .0 - .27) * hole, math.sin(TAU * i / n - .27) * hole) for i in range(0, n, 2)]
    small = [(x * (1 - k / math.hypot(x, y)), y * (1 - k / math.hypot(x, y))) for x, y in outline]
    lo, hi, face = ring(outline, 0), ring(outline, w - k), ring(small, w)
    il, ih = ring(inner, 0), ring(inner, w)
    m = len(inner)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        bm.faces.new((hi[i], hi[j], face[j], face[i]))
    for a, b, flip in ((face, ih, False), (lo, il, True)):
        for i in range(m):
            j = (i + 1) % m
            p, q, s = a[2 * i], a[2 * i + 1], a[(2 * i + 2) % n]
            for f in ((p, q, b[i]), (q, s, b[j]), (q, b[j], b[i])):
                bm.faces.new(f[::-1] if flip else f)
    for i in range(m):
        j = (i + 1) % m
        bm.faces.new((ih[i], ih[j], il[j], il[i]))
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) == 2:
            up = [abs(f.normal.z) > .9 for f in e.link_faces]
            e.seam = up[0] != up[1]
    for a, b in ((lo[0], hi[0]), (hi[0], face[0]), (il[0], ih[0])):
        bm.edges.get((a, b)).seam = True

    def metal(g, S):
        x, y, z = g.split(g.p)
        r = g.length(x, y)
        n1 = g.noise(g.p, 60.0, 3.0)
        turned = g.noise(g.vec(g.mul(r, 900.0), 0.0, 0.0), 1.0, 1.0)
        dish = g.mul(g.step(.0118, .0128, r), g.step(.0212, .0202, r))
        a = g.angle(y, x)
        dx = g.sub(g.mul(g.absolute(g.sub(g.frac(g.mul(a, 5 / TAU)), .5)), TAU / 5), 0.0)
        spoke = g.step(.0034, .0026, g.mul(dx, r))
        dish = g.mul(dish, g.inv(spoke))
        col = g.mix("#e79f37", "#f9c463", g.fmix(n1, turned, .4))
        col = g.mix(col, "#6b4520", g.mul(dish, .62))
        return dict(color=col, rough=g.fmix(g.add(.26, g.mul(turned, .1)), .58, dish), metal=g.fmix(1.0, .55, dish),
                    height=g.add(g.mul(dish, -2.6), g.mul(turned, .12)), bump=.6, edge="#ffe2a0", edge_rough=.18,
                    edge_width=.022, crease="#5a3a22", crease_amount=.9, gradient=.4)
    crisp(part(bm, M.custom(build=metal), raw=True), 40)


@thing("workshop", "pencil", "Pencil stub", 1.8, 25, "box", "wood",
       "Short, yellow and freshly sharpened, with a brass band and a pink rubber.")
def pencil():
    r, L = .0058, .115
    yellow = M.painted("#e9ac25", .38, 1.0)

    def shaft(g, S):
        x, y, z = g.split(g.p)
        n = g.noise(g.vec(g.mul(x, 200.0), g.mul(y, 200.0), g.mul(z, 26.0)), 1.0, 3.0)
        rr = g.length(x, y)
        a = g.angle(y, x)
        # The sharpened cone leaves a scalloped edge on the paint
        cut = g.step(.0932, .0922, g.add(z, g.mul(g.sin(g.mul(a, 6.0)), .0011)))
        col = g.mix(g.mix("#cf9a5e", "#e6bb84", n), g.mix("#e5a51f", "#f2bd38", n), cut)
        col = g.mix(col, "#33302f", g.step(.1062, .1068, z))
        band = g.mul(g.step(.0118, .0120, z), g.step(.0232, .0230, z))
        ridge = g.mul(band, g.sin(g.mul(z, 2700.0)))
        col = g.mix(col, "#e0b050", band)
        end = g.step(.0116, .0113, z)
        col = g.mix(col, "#d9737a", end)
        mark = g.mul(g.step(.0262, .0264, z), g.step(.0284, .0282, z))
        col = g.mix(col, "#a8251f", mark)
        rough = g.fmix(g.fmix(.66, .30, cut), .85, end)
        return dict(color=col, rough=g.fmix(rough, .28, band), metal=band, height=g.add(g.mul(ridge, .8), g.mul(n, .2)),
                    bump=.10, crease_amount=.4, gradient=.35)
    pr = [(0, 0), (r * .82, 0), (r * .98, .0018), (r * .98, .0116), (r * 1.06, .0119), (r * 1.06, .0231), (r, .0234), (r, .0925),
          (r * .27, .1110), (0, L)]
    ob = lathe(pr, M.custom(build=shaft), rot=(0, 0, 30), seg=12, raw=True, bend=lambda p: _hexed(p, r))
    crisp(ob, 30)
    moved([ob], rot=(0, 90, 0))


def _hexed(p, r):
    """Press the painted shaft into six flat sides and leave the round ends alone."""
    if not .0232 < p.z < .1:
        return p
    a = math.atan2(p.y, p.x)
    s = (a + math.pi / 6) % (math.pi / 3) - math.pi / 6
    k = math.cos(math.pi / 6) / math.cos(s) * 1.06
    return V(p.x * k, p.y * k, p.z)


@thing("workshop", "button", "Coat button", 2.0, 25, "cylinder", "rubber",
       "Cherry red with four holes and a raised rim. It comes off every doll's coat.", surface=dict(coat=.4))
def button():
    def face(g, S):
        x, y, z = g.split(g.p)
        ax, ay = g.absolute(x), g.absolute(y)
        hole = g.step(.0030, .0024, g.length(g.sub(ax, .0045), g.sub(ay, .0045)))
        lip = g.mul(g.step(.0044, .0034, g.length(g.sub(ax, .0045), g.sub(ay, .0045))), g.inv(hole))
        n = g.noise(g.p, 50.0, 2.0)
        thread = g.mul(line(g, x, y, (-.0045, -.0045), (.0045, .0045), .0011), 1.0)
        thread = g.most(thread, line(g, x, y, (-.0045, .0045), (.0045, -.0045), .0011))
        col = g.mix("#b52a26", "#d8473a", n)
        col = g.mix(col, "#30100f", hole)
        col = g.mix(col, "#f3dfb4", thread)
        h = g.add(g.add(g.mul(hole, -2.0), g.mul(lip, .5)), g.mul(thread, 2.4))
        return dict(color=col, rough=g.fmix(.30, .85, g.most(hole, thread)), height=h, bump=.7, crease_amount=.6, gradient=.4)
    pr = [(0, .0004), (.0150, 0), (.0195, .0022), (.0200, .0042), (.0186, .0062), (.0160, .0064), (.0136, .0048), (0, .0042)]
    lathe(pr, M.custom(build=face), seg=18, raw=True)


@thing("workshop", "wood-shaving", "Wood shaving", 2.1, 3, "box", "fabric",
       "A curl of pale pine from the plane. It rolls and floats at a breath.", flutters=True)
def wood_shaving():
    n, W = 26, .019
    bm = bmesh.new()
    gl = bm.verts.layers.float_vector.new("sheet")
    pts = []
    for i in range(n + 1):
        t = i / n
        a = -1.35 + t * TAU * 1.55
        rr = .0195 - .0085 * t
        pts.append((math.sin(a) * rr + .004 * t, (t - .5) * .030, .0195 - math.cos(a) * rr))
    rows = []
    for i, (x, y, z) in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n)]
        tx, tz = b[0] - a[0], b[2] - a[2]
        q = math.hypot(tx, tz)
        nx, nz = -tz / q, tx / q
        th = .00055 * (1 if 0 < i < n else .5)
        half = W / 2 * (1 if i < n - 2 else .8 - .22 * (i - n + 2))
        rows.append([bm.verts.new((x + nx * s * th, y + e * half, z + nz * s * th))
                     for s, e in ((1, -1), (1, 1), (-1, 1), (-1, -1))])
    for i, row in enumerate(rows):
        for v, e in zip(row, (-1, 1, 1, -1)):
            v[gl] = (e * W / 2, 0, i / n * .15)
    for A, B in zip(rows, rows[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((A[i], A[j], B[j], B[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    for A, B in zip(rows, rows[1:]):
        for i in range(4):
            e = bm.edges.get((A[i], B[i]))
            e.seam, e.smooth = True, False
    for row in (rows[0], rows[-1]):
        for i in range(4):
            bm.edges.get((row[i], row[(i + 1) % 4])).seam = True

    def pine(g, S):
        x, y, z = g.split(g.p)
        n1 = g.noise(g.vec(g.mul(x, 420.0), 0.0, g.mul(z, 14.0)), 1.0, 2.0)
        col = g.mix("#d9a763", "#f3d49a", n1)
        col = g.mix(col, "#b87d42", g.mul(g.step(.62, .72, n1), .7))
        return dict(color=col, rough=.70, height=n1, bump=.35, crease_amount=.45, gradient=0)
    ob = part(bm, M.custom(build=pine), raw=True)
    sheet, at = ob.data.attributes["sheet"].data, ob.data.attributes["gco"].data
    for a, b in zip(sheet, at):
        b.vector = a.vector
    ob.data.attributes.remove(ob.data.attributes["sheet"])


# ---------------------------------------------------------------- harbor


@thing("harbor", "gold-coin", "Gold coin", 1.8, 60, "cylinder", "metal",
       "A fat doubloon with an anchor inside a ring of beads.")
def gold_coin():
    def gold(g, S):
        x, y, z = g.split(g.p)
        r = g.length(x, y)
        a = g.angle(y, x)
        k = 1 / .0205
        u, v = g.mul(x, k), g.mul(y, k)
        ring_ = g.step(.085, .045, g.absolute(g.sub(g.length(u, g.sub(v, .43)), .10)))
        arc = g.step(.085, .045, g.absolute(g.sub(g.length(u, g.add(v, .02)), .42)))
        arc = g.mul(arc, g.step(-.10, -.16, v))
        anchor = top(g, ring_, arc, line(g, u, v, (0, .33), (0, -.46), .075), line(g, u, v, (-.24, .20), (.24, .20), .065),
                     line(g, g.absolute(u), v, (.42, -.06), (.31, -.17), .07))
        bead_a = g.sub(g.frac(g.mul(a, 26 / TAU)), .5)
        beads = g.step(.060, .035, g.length(g.mul(bead_a, TAU / 26 * .745), g.sub(g.mul(r, k), .745)))
        mark = g.most(anchor, beads)
        reeds = g.mul(g.sin(g.mul(a, 60.0)), g.step(.93, .97, g.mul(r, k)))
        n = g.noise(g.p, 55.0, 3.0)
        field = g.mul(g.step(.86, .82, g.mul(r, k)), g.inv(mark))
        col = g.mix("#efac3a", "#fdd077", n)
        col = g.mix(col, "#b8701f", g.mul(field, g.add(.25, g.mul(n, .35))))
        return dict(color=col, rough=g.fmix(.24, .42, field), metal=1.0, height=g.add(g.mul(mark, 1.0), g.mul(reeds, .25)),
                    bump=1.0, edge="#ffe9a8", edge_rough=.16, edge_width=.03, crease="#8a5a24", crease_amount=.7, gradient=.2)
    e, R = .0052, .0205
    pr = [(0, .0007), (R * .84, .0007), (R * .88, 0), (R * .97, 0), (R, .0008), (R, e - .0008), (R * .97, e), (R * .88, e),
          (R * .84, e - .0007), (0, e - .0007)]
    lathe(pr, M.custom(build=gold), seg=17, raw=True)


@thing("harbor", "tin-mug", "Tin mug", 1.6, 260, "cylinder", "metal",
       "Empty, cream enamel with a navy rim and chips down to the iron. A third of the height of the grog mug.",
       hull=(.083, .083, .078))
def tin_mug():
    R, H = .040, .078

    def enamel(g, S):
        x, y, z = g.split(g.p)
        n = g.noise(g.p, 24.0, 2.0)
        col = g.mix("#e9dcc0", "#f6ecd6", n)
        rim = g.step(H - .0085, H - .0070, g.add(z, g.mul(g.sub(g.noise(g.p, 60.0, 1.0), .5), .003)))
        col = g.mix(col, "#22407c", rim)
        c = g.noise(g.p, 75.0, 3.0, .6)
        low = g.add(c, g.mul(g.step(.012, .0, z), .13))
        chip = g.step(.665, .685, low)
        halo = g.step(.62, .665, low)
        col = g.mix(col, "#8a5a3c", g.mul(halo, .55))
        col = g.mix(col, "#3c3a40", chip)
        return dict(color=col, rough=g.fmix(.20, .62, chip), metal=g.mul(chip, .6), height=g.mul(chip, -1.0), bump=.25,
                    edge=None, crease_amount=.55, gradient=.6)
    m = M.custom(build=enamel)
    pr = [(0, .0022), (R * .90, .0022), (R * .95, 0), (R * .99, .004), (R, H - .004), (R * 1.045, H - .0015), (R * 1.03, H),
          (R * .955, H - .003), (R * .945, .008), (0, .005)]
    pr = pr[:1] + pr[2:]
    lathe(pr, m, seg=17, raw=True)
    navy = M.enamel("#22407c", .22, .8)
    stem([(R * .97, 0, H * .81), (R * 1.36, 0, H * .86), (R * 1.66, 0, H * .74), (R * 1.72, 0, H * .52), (R * 1.56, 0, H * .32),
          (R * 1.28, 0, H * .20), (R * .97, 0, H * .19)], .0052, navy, flat=.7)


@thing("harbor", "seashell", "Scallop shell", 2.0, 80, "box", "ceramic",
       "A ribbed fan, coral pink fading to cream.", yaw=150, pitch=38)
def seashell():
    ribs, rows, R = 13, 4, .036
    spread = math.radians(74)
    bm = bmesh.new()

    def at(i, k, under):
        """Highest behind the hinge, and flat on the floor all along its rim."""
        t = i / (ribs - 1) * 2 - 1
        a = t * spread
        q = (k + 1) / rows
        rr = R * q * (1 + (.045 if i % 2 else -.03) * q) * (1 - .10 * t ** 2)
        side = max(0, 1 - abs(t) ** 2.6) ** .6
        h = .0165 * side * (1 - q ** 2.3) ** .75 + (.0012 if i % 2 else -.0010) * q * side
        if under:
            h -= .0022 if k < rows - 1 else 0
        return (math.sin(a) * rr, math.cos(a) * rr - R * .45, max(h, 0))
    rim = [bm.verts.new(at(i, rows - 1, False)) for i in range(ribs)]
    for under in (False, True):
        tip = bm.verts.new((0, -R * .49, .0078 if not under else .0050))
        grid = [[bm.verts.new(at(i, k, under)) for i in range(ribs)] for k in range(rows - 1)] + [rim]
        for i in range(ribs - 1):
            f = (tip, grid[0][i + 1], grid[0][i])
            bm.faces.new(f if not under else f[::-1])
            for k in range(rows - 1):
                f = (grid[k][i], grid[k][i + 1], grid[k + 1][i + 1], grid[k + 1][i])
                bm.faces.new(f if not under else f[::-1])
        if under:
            low = [tip] + [grid[k][0] for k in range(rows - 1)], [tip] + [grid[k][-1] for k in range(rows - 1)]
        else:
            high = [tip] + [grid[k][0] for k in range(rows - 1)], [tip] + [grid[k][-1] for k in range(rows - 1)]
    for s, end in ((0, rim[0]), (1, rim[-1])):
        h, l = high[s] + [end], low[s] + [end]
        for i in range(len(h) - 1):
            vs = [h[i], h[i + 1], l[i + 1], l[i]] if i < len(h) - 2 else [h[i], end, l[i]]
            bm.faces.new(vs if s else vs[::-1])
    for i in range(ribs - 1):
        bm.edges.get((rim[i], rim[i + 1])).seam = True
        bm.edges.get((rim[i], rim[i + 1])).smooth = False
    for s in (0, 1):
        for q in (high[s] + [rim[-s]], low[s] + [rim[-s]]):
            for a, b in zip(q, q[1:]):
                e = bm.edges.get((a, b))
                e.seam, e.smooth = True, False

    def nacre(g, S):
        x, y, z = g.split(g.p)
        yy = g.add(y, R * .47)
        r = g.length(x, yy)
        a = g.angle(x, yy)
        n = g.noise(g.p, 45.0, 2.0)
        rib = g.add(g.mul(g.math("COSINE", g.mul(a, (ribs - 1) * math.pi / (2 * spread))), -.5), .5)
        bands = g.add(g.mul(g.sin(g.add(g.mul(r, 620.0), g.mul(n, 5.0))), .5), .5)
        col = g.mix("#df6450", "#f5c39d", g.step(.004, .040, g.add(r, g.mul(bands, .010))))
        col = g.mix(col, "#fbeeda", g.mul(rib, .45))
        col = g.mix(col, "#b8503f", g.mul(g.step(.35, .0, rib), .45))
        return dict(color=col, rough=.36, height=g.add(rib, g.mul(bands, .22)), bump=.5, crease_amount=.5, gradient=.3)
    part(bm, M.custom(build=nacre), raw=True)
    ear = M.smooth("#f0ab8c", .4)
    crisp(box(.030, .0120, .0054, ear, (0, -R * .47 + .0042, .0032), (12, 0, 0), bevel=.0012, seg=1, taper=(.70, .75)), 50)


@thing("harbor", "cork", "Bottle cork", 1.8, 15, "cylinder", "wood",
       "Speckled and springy, with one end stained by red wine.")
def cork():
    def bark(g, S):
        x, y, z = g.split(g.p)
        n = g.noise(g.p, 60.0, 3.0, .6)
        pits = g.step(.60, .69, g.noise(g.stretch(150.0, 150.0, 90.0), 1.0, 3.0, .6))
        col = g.mix("#bd8a55", "#dcb07a", n)
        col = g.mix(col, "#6d4227", g.mul(pits, .85))
        wine = g.step(.034, .041, g.add(z, g.mul(g.sub(n, .5), .012)))
        col = g.mix(col, g.mix("#7d2436", "#a03c48", n), g.mul(wine, .8))
        return dict(color=col, rough=.82, height=g.sub(g.mul(n, .3), pits), bump=.45, crease_amount=.6, gradient=.5)
    pr = [(0, 0), (.0112, 0), (.0124, .0014), (.0124, .024), (.0116, .034), (.0116, .0428), (.0106, .044), (0, .044)]
    lathe(pr, M.custom(build=bark), seg=16, raw=True, wobble=.01)


@thing("harbor", "gull-feather", "Gull feather", 1.7, 3, "box", "fabric",
       "White with a slate tip. The gulls leave them on every roof and rail.", flutters=True, pitch=48)
def gull_feather():
    L = .135
    half = [(.003, .022), (.0095, .032), (.0135, .048), (.0150, .068), (.0140, .088), (.0110, .108), (.0060, .124)]
    left = [(-.003, .020), (-.0085, .028), (-.0105, .044), (-.0112, .060), (-.0080, .066), (-.0112, .076), (-.0105, .096),
            (-.0080, .112), (-.0040, .126)]
    o = [(0, .016)] + half + [(.0008, L)] + left[::-1]

    def vane(g, S):
        x, y, z = g.split(g.p)
        ax = g.absolute(x)
        n = g.noise(g.p, 40.0, 2.0)
        barb = g.sin(g.mul(g.sub(y, g.mul(ax, 1.3)), 1700.0))
        col = g.mix("#efe6d6", "#fbf6ea", n)
        tip = g.step(.092, .112, g.sub(y, g.mul(ax, .9)))
        col = g.mix(col, "#4d5563", g.mul(tip, .92))
        col = g.mix(col, "#a9a598", g.mul(g.step(.4, 1.0, barb), .10))
        quill = g.step(.0014, .0009, ax)
        col = g.mix(col, "#cdbb96", quill)
        return dict(color=col, rough=.70, height=g.add(g.mul(barb, .12), quill), bump=.12, crease_amount=.25, gradient=0)
    m = M.custom(build=vane)

    def lift(x, y):
        return 1.9 * (y - .055) ** 2 + 6.0 * x * x + .0010
    blade(o, .0013, m, lift, rings=(.5,))
    stem([(0, .050, lift(0, .05) + .0004), (0, .022, lift(0, .022)), (.001, 0, lift(0, 0)), (.002, -.008, lift(0, -.008))], .0011,
         M.smooth("#d8c8a2", .45), radii=[.8, 1.1, 1.2, .7])
