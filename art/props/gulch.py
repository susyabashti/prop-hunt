"""Map 5: Redrock Gulch, a Wild West town. 19 props."""
import math

import bmesh
import bpy

from kit import materials as M
from kit.bits import cooper, wheel
from kit.catalog import prop
from kit.shapes import (TAU, V, ball, beam, bolt, box, circle, curve, cyl, group, hoop, lathe, moved, part, plate, ring, rng, rope,
                        rounded, sheet, smooth2d, tube)

MAP = "gulch"
iron, brass, oak, timber, steel, leather = M.iron, M.brass, M.oak, M.timber, M.steel, M.leather
HEMP = "#cda770"


def letters(text, size, depth, mat, loc, rot):
    """Raised lettering, cut from the same rounded sheet as everything else."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.extrude, cu.bevel_depth = text, size, depth / 2, depth * .18
    cu.align_x, cu.align_y, cu.offset, cu.resolution_u = "CENTER", "CENTER", size * .022, 3
    o = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return part(bm, mat, loc, rot, axis_seams=True)


def gold():
    """Real gold mirrors the blue sky and turns green, so this one is mostly paint."""
    def look(g, S):
        n, c = g.noise(g.p, 9.0, 3.0, .6), g.cells(g.p, 24.0, "F1")
        col = g.mix(g.mix("#e79a1c", "#ffc53d", g.step(.3, .7, n)), "#a8590f", g.mul(g.step(.55, .75, g.noise(g.p, 5.0, 2.0, .5)), .45))
        return dict(color=col, rough=.30, metal=.35, height=g.add(g.mul(c, .7), g.mul(n, .5)), bump=2.4, edge="#ffdf7a", edge_amount=.7, crease="#7a3a0c", coat=.3)
    return M.custom(look)


def loop(x, y):
    """A rounded rectangle once round, for bands and cords."""
    return smooth2d([(-x, -y * .8), (-x * .9, -y), (x * .9, -y), (x, -y * .8), (x, y * .8), (x * .9, y), (-x * .9, y), (-x, y * .8)], 3)


# ================================================================== large


@prop(MAP, 1, "straw-bale", "Bale of straw", 165,
      "Golden straw pressed into a block and tied with two cords, with loose stalks all over.",
      "They stand in every yard. Two side by side look like they belong together.", "box", "fabric", yaw=30, pitch=20)
def hay_bale():
    hay = M.fibre("#d9ab4a", .92, scale=.55, contrast=1.5)
    pale, dark = M.fibre("#ecca78", .9, scale=.7), M.fibre("#a97b30", .94, scale=.6)
    X, Y, H = 1.36, .80, .84
    r = rng()

    def lumpy(v):
        pinch = sum(math.exp(-((v.x - x) / .055) ** 2) for x in (-.33, .33)) * .035
        n = .016 * math.sin(v.x * 17 + v.z * 9) * math.sin(v.y * 15 + v.x * 6) + .010 * math.sin(v.z * 41 + v.x * 23)
        k = 1 + n * 1.6
        return V(v.x * k, v.y * (k - pinch * 1.6), v.z * (k - pinch * 1.6))
    box(X, Y, H, hay, (0, 0, H / 2 + .01), bevel=.07, seg=3, cuts=(22, 9, 9), bend=lumpy, grain="x")
    # Layers where the press folded the hay over, seen on both ends
    for s in (-1, 1):
        for i in range(5):
            box(.05, Y * r.uniform(.86, .95), .13, (hay, pale, dark)[i % 3], (s * (X / 2 - .004), r.uniform(-.015, .015), .11 + i * .155), (r.uniform(-3, 3), 0, 0), bevel=.022, seg=2, grain="y")
    for x in (-.33, .33):  # cords
        for d in (-.014, .014):
            rope([(x + d, a, H / 2 + .01 + b) for a, b in loop(Y / 2 * .955, H / 2 * .955)], .012, M.fibre("#b5452e", .85), closed=True, strands=2, pitch=.07, seg=5)
        ball(.03, M.fibre("#b5452e", .85), (x, -Y / 2 * .97, H * .72), sub=2)
        for s in (-1, 1):
            tube([(x, -Y / 2 * .98, H * .72), (x + s * .04, -Y / 2 - .035, H * .68), (x + s * .06, -Y / 2 - .025, H * .60)], .010, M.fibre("#b5452e", .85), smooth=2, seg=6)
    for i in range(96):  # loose stalks
        side = r.random()
        l, a = r.uniform(.08, .20), r.uniform(-35, 35)
        if side < .42:
            at, rot = (r.uniform(-.6, .6), r.uniform(-.33, .33), H + .016), (0, 90 + r.uniform(-9, 9), a)
        elif side < .84:
            at, rot = (r.uniform(-.6, .6), (-1 if r.random() < .6 else 1) * (Y / 2 + .004), r.uniform(.06, H - .06)), (0, 90 + a, r.uniform(-8, 8))
        else:
            at, rot = ((-1 if r.random() < .5 else 1) * (X / 2 + .022), r.uniform(-.24, .24), r.uniform(.08, H - .08)), (90 + a, 0, r.uniform(-6, 6))
        cyl(.0065, l, pale if i % 3 else dark, at, rot, bevel=.001, seg=4)


@prop(MAP, 1, "ore-cart", "Ore cart", 185,
      "Riveted iron on four small wheels, heaped with red rock and a glint of gold.",
      "Its wheels squeak in the mine. On the street it looks as if somebody pushed it out.", "box", "metal", yaw=32, pitch=20)
def ore_cart():
    ir, rust = iron("#55504f", tarnish=.75, rough=.55), iron("#6b4c3a", tarnish=.95, rough=.7)
    wood = timber("#8c6845")
    L, W, z0, H = 1.26, .86, .34, .58
    k = 1.14
    # The tub, wider at the top
    for s in (-1, 1):
        a = math.degrees(math.atan(W / 2 * (k - 1) / H))
        box(L * 1.07, .035, H + .01, ir, (0, s * W / 2 * (1 + k) / 2, z0 + H / 2), (-s * a, 0, 0), bevel=.010, taper=(k / 1.07, 1), seg=2)
        b = math.degrees(math.atan(L / 2 * .10 / H))
        box(.035, W * 1.03, H + .01, ir, (s * L / 2 * 1.05, 0, z0 + H / 2), (0, s * b, 0), bevel=.010, taper=(1, k / 1.03), seg=2)
    box(L, W, .04, rust, (0, 0, z0 + .02), bevel=.01)
    x, y, t = L / 2 * 1.11, W / 2 * k + .012, z0 + H
    tube([(a, b, t) for a, b in loop(x, y)], .028, ir, closed=True, seg=8)
    for f in (.16, .80):  # bands with rivets
        w, d, z = L / 2 * (1 + .10 * f) + .022, W / 2 * (1 + .14 * f) + .022, z0 + H * f
        for s in (-1, 1):
            box(w * 2, .016, .075, rust, (0, s * d, z), bevel=.005)
            box(.016, d * 2, .075, rust, (s * w, 0, z), bevel=.005)
            for i in range(6):
                bolt(((i - 2.5) * w * .36, s * (d + .008), z), ir, .017, (s * -90, 0, 0))
            for i in range(4):
                bolt((s * (w + .008), (i - 1.5) * d * .52, z), ir, .017, (0, s * 90, 0))
    for s in (-1, 1):  # frame, axles and wheels
        box(1.36, .10, .12, wood, (0, s * .27, .27), bevel=.018, wonk=.06)
        box(.10, .20, .14, ir, (s * .70, 0, .27), bevel=.02)
        hoop(.055, .018, ir, (s * .79, 0, .27), n=20, seg=8)
        cyl(.03, .92, ir, (s * .37, .46, .165), (90, 0, 0), seg=14)
        for e in (-1, 1):
            moved(group(lambda: (lathe(rounded([(0, -.035), (.165, -.035, .01), (.165, -.012, .008), (.140, -.008), (.140, .035, .01), (.095, .035, .01), (.085, .012), (.05, .012), (.05, .05, .01), (0, .05)], 2), ir, seg=32),
                                 [bolt((math.cos(a) * .068, math.sin(a) * .068, .012), rust, .010) for a in [TAU * i / 5 for i in range(5)]])), (s * .37, e * .42, .165), (-90 * e, 0, 0))
    r = rng()
    ball(1, M.stone("#9c4e33"), (0, 0, t - .10), scale=(x - .05, y - .05, .17), sub=3, shape=lambda v: v * (1 + .08 * math.sin(v.x * 9 + v.y * 7)))
    for i in range(24):  # rocks
        a, d = TAU * i * .382, math.sqrt((i + .5) / 24)
        s = r.uniform(.085, .15)
        ball(s, M.stone(("#a8553a", "#8d4630", "#b96a48")[i % 3], chips=1.4), (math.cos(a) * d * (x - .12), math.sin(a) * d * (y - .12), t + .11 - .15 * d * d), (r.uniform(0, 90), r.uniform(0, 90), 0), sub=1 if i % 2 else 2,
             scale=(1, .8, .75), shape=lambda v: v * (1 + .16 * math.sin(v.x * 5 + v.y * 8 + v.z * 3)))
        if i % 5 == 1:
            ball(s * .45, gold(), (math.cos(a) * d * (x - .12), math.sin(a) * d * (y - .12) - .05, t + .17 - .15 * d * d), sub=1, shape=lambda v: v * (1 + .3 * math.sin(v.x * 7 + v.z * 9)))


@prop(MAP, 1, "iron-safe", "Iron safe", 190,
      "Dark green iron on stub feet, with gold lines, a brass dial and a wheel to open it.",
      "Too heavy for anybody to have moved it, so think before you stand in the street.", "box", "metal", yaw=24, pitch=14, surface=dict(coat=.3))
def iron_safe():
    green, br, ir = M.enamel("#1f4538", rough=.34, chips=.32), brass(tarnish=.4), iron(tarnish=.4)
    W, D, H = .94, .78, 1.10
    z = .10
    box(W, D, H, green, (0, 0, z + H / 2), bevel=.045, seg=4)
    box(W + .05, D + .05, .07, green, (0, 0, z + .05), bevel=.022, seg=3)
    box(W + .05, D + .05, .06, green, (0, 0, z + H - .02), bevel=.022, seg=3)
    for x in (-1, 1):
        for y in (-1, 1):
            lathe(rounded([(0, 0), (.055, 0, .012), (.075, .05, .02), (.05, .11), (0, .11)]), ir, (x * (W / 2 - .09), y * (D / 2 - .09), 0), seg=20)
    f = -D / 2
    box(W - .15, .05, H - .19, green, (0, f - .012, z + H / 2 + .01), bevel=.018, seg=3)  # the door
    a, b = (W - .25) / 2, (H - .29) / 2
    for s in (-1, 1):
        box(a * 2, .008, .014, br, (0, f - .039, z + H / 2 + .01 + s * b), bevel=.003)
        box(.014, .008, b * 2, br, (s * a, f - .039, z + H / 2 + .01), bevel=.003)
        for t in (-1, 1):
            moved(group(lambda: lathe(rounded([(0, 0), (.036, 0), (.030, .010, .004), (0, .013)]), br, seg=20)), (s * a, f - .036, z + H / 2 + .01 + t * b), (90, 0, 0))
        for zz in (.25, .82):  # hinges
            if s > 0:
                cyl(.030, .15, ir, (-(W - .15) / 2 - .012, f - .03, z + zz * H - .05), seg=18)
                for q in (-.075, .075):
                    ball(.028, br, (-(W - .15) / 2 - .012, f - .03, z + zz * H + .025 + q * 1.1), sub=2)
    # Dial, with marks all round
    moved(group(lambda: (lathe(rounded([(0, 0), (.115, 0), (.115, .018, .006), (.095, .026, .006), (.075, .026), (.062, .060, .008), (.03, .066), (0, .066)], 3), br, seg=48),
                         [box(.006, .018, .006, M.smooth("#1c1613", .6), (math.sin(TAU * i / 20) * .102, math.cos(TAU * i / 20) * .102, .024), (0, 0, -360 * i / 20), bevel=.001) for i in range(20)],
                         box(.012, .05, .010, M.smooth("#b8321f", .4), (0, .035, .067), bevel=.003))), (0, f - .034, z + .72), (90, 0, 0))

    def wheel_():
        hoop(.125, .017, br, (0, 0, .075), n=36, seg=10)
        lathe(rounded([(0, 0), (.055, 0), (.045, .03, .01), (.032, .05), (.036, .095, .012), (0, .105)], 3), br, seg=24)
        for i in range(4):
            q = TAU * i / 4 + .5
            tube([(math.cos(q) * .02, math.sin(q) * .02, .075), (math.cos(q) * .125, math.sin(q) * .125, .075), (math.cos(q) * .185, math.sin(q) * .185, .075)], .013, br, seg=8)
            ball(.022, br, (math.cos(q) * .19, math.sin(q) * .19, .075), sub=2)
    moved(group(wheel_), (0, f - .034, z + .40), (90, 0, 0))
    letters("REDROCK", .098, .012, br, (0, f - .040, z + .935), (90, 0, 0))
    for s in (-1, 1):
        box(.006, D - .20, .014, br, (s * (W / 2 + .002), 0, z + H - .16), bevel=.002)
        box(.006, D - .20, .014, br, (s * (W / 2 + .002), 0, z + .18), bevel=.002)


@prop(MAP, 1, "saddle-stand", "Saddle on a stand", 160,
      "A tooled leather saddle with a horn, stirrups and a striped blanket, over a wooden rack.",
      "The horn shows which way you face. In the stable nobody looks twice.", "box", "fabric", yaw=38, pitch=16)
def saddle_stand():
    wood, lt, dk = timber("#9a7048"), leather("#8a4a24", wear=1.1), leather("#5f2f18")
    br = steel(rough=.3)
    top = .92
    beam((-.48, 0, top - .10), (.48, 0, top - .10), .13, .12, wood, bevel=.03)
    for x in (-.36, .36):
        for s in (-1, 1):
            beam((x, s * .03, top - .12), (x * 1.15, s * .34, .02), .075, .065, wood, bevel=.014)
        beam((x * 1.10, -.25, .30), (x * 1.10, .25, .30), .06, .05, wood, bevel=.012)
    beam((-.40, 0, .30), (.40, 0, .30), .06, .05, wood, bevel=.012)

    def over(r, x, a):
        """A point on the back of an invisible horse: x along it, a round it."""
        return V(x, math.sin(a) * r, top - .16 + math.cos(a) * r * .95)
    # Blanket, broad stripes

    def stripes(g, S, base):
        x, y, z = g.split(g.p)
        f = g.absolute(x)
        c = g.mix(base, "#1f6f78", g.mul(g.step(.10, .105, f), g.step(.17, .165, f)))
        c = g.mix(c, "#e9b43c", g.mul(g.step(.20, .205, f), g.step(.235, .23, f)))
        return g.mix(c, "#f0dfb8", g.mul(g.step(.29, .295, f), g.step(.36, .355, f)))

    def cloth(u, v):
        a = (v - .5) * 2 * 1.62
        down = max(0, abs(a) - 1.35)
        p = over(.245 + .012 * math.sin(u * 9 + v * 5), (u - .5) * .92, max(-1.35, min(1.35, a)))
        return V(p.x, p.y + math.copysign(down * .10, a) * (1 if down else 0) + .012 * math.sin(u * 14) * (abs(a) > 1), p.z - down * .85)
    sheet(26, 34, cloth, .020, M.smooth("#b23a26", .9, pattern=stripes, bump=1.5), raw=True)
    # Skirt and fenders

    def skirt(u, v):
        a = (v - .5) * 2 * 1.30
        w = .37 - .07 * abs(a) ** 2 * .6
        return over(.283, (u - .5) * 2 * w, a)
    sheet(16, 26, skirt, .024, dk)
    for s in (-1, 1):
        def fender(u, v, s=s):
            p = over(.318, (u - .5) * (.30 - .10 * v), s * (.5 + min(v, .5) * 1.7))
            return V(p.x, p.y + s * max(0, v - .5) * .03, p.z - max(0, v - .5) * .34)
        sheet(8, 16, fender, .020, lt)
        # Stirrup
        y, zt = s * .345, .50
        tube([(0, y - s * .01, zt + .20), (0, y, zt + .08), (0, y, zt - .02)], .024, dk, flat=.5, seg=8)
        moved(group(lambda: (tube([(-.045, 0, .16), (-.085, 0, .10), (-.095, 0, .02), (-.08, 0, -.03), (.08, 0, -.03), (.095, 0, .02), (.085, 0, .10), (.045, 0, .16)], .020, wood, smooth=3, seg=8, closed=True),
                             box(.15, .11, .024, wood, (0, 0, -.035), bevel=.008))), (0, y, zt - .16), (0, 0, 12 * s))
    # Seat with a high back (at +X) and a horn in front (at -X)

    def seat(u, v):
        x, a = (u - .5) * .60, (v - .5) * 2
        up = .34 + .15 * max(0, (u - .52) / .48) ** 1.7 + .085 * max(0, (.30 - u) / .30) ** 1.5
        fall = 1 - .30 * abs(a) ** 2.4
        wide = .20 - .05 * (1 - u) + .03 * u
        return V(x - .07 * max(0, .3 - u), a * wide, top - .16 + up * fall - .02 * abs(a))
    sheet(20, 16, seat, .040, lt)
    tube([over(.30, .285, a) + V(.018, 0, .165 * math.cos(a * 1.1) ** 2) for a in [-.75 + 1.5 * i / 14 for i in range(15)]], .021, dk, seg=8)
    lathe(rounded([(0, 0), (.040, 0), (.026, .06, .02), (.024, .10, .01), (.062, .125, .012), (.060, .150, .014), (0, .158)], 3), lt, (-.31, 0, top + .245), (0, -14, 0), seg=26)
    ring(.032, .008, .016, br, (-.322, 0, top + .295), (0, -14, 0), seg=20)
    for s in (-1, 1):
        for x in (-.24, .26):
            q = over(.315, x, s * .80)
            moved(group(lambda: (lathe(rounded([(0, 0), (.034, 0), (.026, .012, .005), (0, .017)]), br, seg=20))), tuple(q), (-s * 47, 0, 0))
            for d in (-.013, .013):
                tube([q + V(d, s * .012, 0), q + V(d * 1.6, s * .045, -.09), q + V(d * 2.2, s * .040, -.19)], .008, dk, smooth=2, seg=6)
    rope([V(-.24, .20, top - .02) + V(math.cos(t) * .10, .10 + .02 * math.sin(t * 3), math.sin(t) * .12) for t in [TAU * 3 * i / 72 for i in range(73)]], .013, M.fibre(HEMP, .88), pitch=.08, seg=5)


@prop(MAP, 1, "dynamite-crate", "Crate of dynamite", 165,
      "An open pine crate with red sticks standing in straw, a coil of fuse and a stencilled warning.",
      "It does not explode. Hunters hesitate anyway.", "box", "wood", yaw=30, pitch=22)
def dynamite_crate():
    wood, dark = timber("#c39a62"), timber("#94703f")
    L, W, H = 1.08, .74, .56
    r = rng()
    box(L - .05, W - .05, .04, wood, (0, 0, .05), bevel=.008)
    for s in (-1, 1):
        for i, z in enumerate((.145, .325, .505)):
            box(L, .036, .168, wood, (0, s * (W / 2 - .018), z), (0, r.uniform(-.5, .5), 0), wonk=.10, bevel=.010)
            box(.036, W - .07, .168, wood, (s * (L / 2 - .018), 0, z), (r.uniform(-.5, .5), 0, 0), wonk=.10, bevel=.010)
        for t in (-1, 1):
            box(.10, .032, H + .02, dark, (t * (L / 2 - .07), s * (W / 2 + .014), .31), bevel=.009, wonk=.08)
            for z in (.145, .325, .505):
                bolt((t * (L / 2 - .07), s * (W / 2 + .031), z), iron(), .012, (s * -90, 0, 0))
        box(.10, W - .10, .03, dark, (s * (L / 2 - .15), 0, .016), bevel=.008)
        rope(curve([(s * (L / 2 + .005), -.13, .44), (s * (L / 2 + .06), -.10, .36), (s * (L / 2 + .07), 0, .33), (s * (L / 2 + .06), .10, .36), (s * (L / 2 + .005), .13, .44)], 5), .018, M.fibre(HEMP, .88), pitch=.10, seg=5)
        for t in (-.13, .13):
            ball(.032, M.fibre(HEMP, .88), (s * (L / 2 + .008), t, .44), sub=2)
    ink = M.smooth("#8e2a1c", .8, bump=1.0)
    for s in (-1, 1):
        letters("DANGER", .150, .008, ink, (0, s * (W / 2 + .003), .335), (90, 0, 0 if s < 0 else 180))
        letters("DYNAMITE", .088, .008, ink, (0, s * (W / 2 + .003), .165), (90, 0, 0 if s < 0 else 180))
    straw = M.fibre("#e0bd6c", .92, scale=.6, contrast=1.4)
    ball(1, straw, (0, 0, .47), scale=(L / 2 - .06, W / 2 - .06, .09), sub=3, shape=lambda v: v * (1 + .07 * math.sin(v.x * 13 + v.y * 9)))
    for i in range(46):
        cyl(.006, r.uniform(.10, .20), straw, (r.uniform(-.43, .38), r.uniform(-.26, .26), .545), (0, 78 + r.uniform(0, 14), r.uniform(0, 360)), bevel=.001, seg=4)
    red, cap = M.paper("#c5281c", rough=.55), M.paper("#e8c98e", rough=.7)
    for i in range(3):
        for j in range(3):
            x, y = -.36 + i * .135 + r.uniform(-.01, .01), -.17 + j * .16
            a, b = r.uniform(-7, 7), r.uniform(-7, 7)

            def stick():
                cyl(.050, .36, red, (0, 0, 0), bevel=.012, seg=20)
                cyl(.044, .014, cap, (0, 0, .354), bevel=.004, seg=18)
                hoop(.0505, .004, cap, (0, 0, .27), n=20, seg=5)
                tube([(0, 0, .36), (.01, 0, .42), (.035, .01, .46)], .007, M.fibre("#d8d2c0", .9), smooth=2, seg=5)
            moved(group(stick), (x, y, .40), (a, b, 0))
    # A bundle lying across, and a coil of fuse

    def bundle():
        for a, b in ((0, 0), (.098, 0), (.049, .085)):
            cyl(.049, .38, red, (a, b, 0), bevel=.012, seg=18)
            cyl(.043, .012, cap, (a, b, .375), bevel=.004, seg=16)
        for z in (.10, .28):
            tube([(a * .066 + .049, b * .066 + .028, z) for a, b in [(math.cos(t) * 1.55, math.sin(t) * 1.45) for t in [TAU * i / 18 for i in range(18)]]], .008, M.fibre("#3a2a1c", .9), closed=True, seg=5)
    moved(group(bundle), (.14, -.18, .60), (0, 90, 62))
    for i in range(4):
        hoop(.105 - .006 * (i % 2), .014, M.fibre("#e6dfcc", .9), (.36, -.12, .575 + i * .022), n=28, seg=6)


@prop(MAP, 1, "rocking-chair", "Rocking chair", 155,
      "Turned spindles, a woven seat and long rockers, worn smooth by somebody's grandfather.",
      "At home on every porch. It rocks a little when you lock.", "box", "wood", yaw=32, pitch=14)
def rocking_chair():
    wood = oak("#8d4f28", rough=.45)
    for s in (-1, 1):  # rockers
        x = s * .29
        P = [(x, -.56 + 1.14 * i / 14, .035 + .26 * ((i / 14 - .46) * 1.55) ** 2 * 1.2) for i in range(15)]
        tube(P, .030, wood, flat=1.35, seg=8)
        lean = .20
        turned = [1.0, 1.25, .85, 1.15, 1.0, 1.3, .9, 1.1]
        front = [(x, -.27, .06 + .60 * i / 7) for i in range(8)]
        tube(front, .026, wood, radii=turned, seg=12, smooth=2)
        back = [(x * .97, .22 + lean * (i / 11) ** 1.2, .06 + 1.20 * i / 11) for i in range(12)]
        tube(back, .028, wood, radii=[1, 1.2, .9, 1.1, 1.15, .85, 1, 1.2, .9, 1.05, 1.1, .95], seg=12, smooth=2)
        ball(.042, wood, (x * .97, .43, 1.29), sub=3)
        tube([(x, -.36, .655), (x * 1.04, -.18, .672), (x, .05, .668), (x * .98, .31, .690)], .030, wood, flat=1.4, smooth=3, seg=10)  # arm
        for y0, z in ((-.26, .22), (-.26, .33)):
            tube([(x, y0, z), (x, .25, z)], .016, wood, radii=[.8, 1.2, .8], smooth=3, seg=8)
        for t in (.0, .14):
            tube([(x, -.13 + t, .43), (x, -.13 + t, .66)], .013, wood, radii=[.8, 1.3, .8], smooth=3, seg=8)
    for y, z in ((-.27, .18), (-.27, .30), (.24, .24)):
        tube([(-.29, y, z), (0, y, z), (.29, y, z)], .017, wood, radii=[.8, 1.25, .8], smooth=3, seg=8)
    for y, z in ((-.27, .43), (.24, .43)):
        tube([(-.30, y, z), (.30, y, z)], .026, wood, seg=10)
    cane, cane2 = M.fibre("#d9b46c", .75, scale=.8), M.fibre("#c0954a", .78, scale=.8)
    for i in range(13):  # woven seat
        x = -.265 + i * .0442
        tube([(x, -.30 + .56 * j / 13, .455 - .022 * math.sin(math.pi * j / 13) + (.007 if (i + j) % 2 else -.007)) for j in range(14)], .021, cane, flat=.38, seg=6)
    for j in range(12):
        y = -.27 + j * .0445
        tube([(-.275 + .55 * i / 13, y, .455 - .022 * math.sin(math.pi * (j + .5) / 12) + (-.007 if (i + j) % 2 else .007)) for i in range(14)], .021, cane2, flat=.38, seg=6)

    def bow(z, h, y, lift):
        out = [(-.28 + .56 * i / 12, z + h / 2 + lift * math.sin(math.pi * i / 12)) for i in range(13)] + [(.28 - .56 * i / 12, z - h / 2) for i in range(13)]
        plate(out, .030, wood, (0, y, 0), (90, 0, 0), bevel=.009, seg=2, grain="x", bend=lambda v: V(v.x, v.y + .0, v.z - .05 * (1 - (v.x / .28) ** 2)))
    bow(1.17, .13, .405, .055)
    bow(.60, .06, .275, 0)
    for i in range(6):  # spindles
        x = -.20 + i * .08
        k = .05 * (1 - (x / .28) ** 2)
        tube([(x, .275 + k, .61), (x, .335 + k, .84), (x, .392 + k, 1.12)], .013, wood, radii=[.8, 1.5, .8], smooth=4, seg=8)


# ================================================================== medium


@prop(MAP, 2, "potted-cactus", "Potted cactus", 100,
      "A ribbed saguaro with two arms and a pink flower, in a painted clay pot.",
      "Nobody will want to touch it.", "cylinder", "ceramic", yaw=16, pitch=12)
def potted_cactus():
    def zig(g, S, base):
        x, y, z = g.split(g.p)
        a = g.mul(g.angle(y, x), 9 / TAU)
        tri = g.absolute(g.sub(g.frac(a), .5))
        d = g.absolute(g.sub(g.sub(z, .19), g.mul(g.sub(tri, .25), .13)))
        c = g.mix(base, "#f1dfb6", g.step(.020, .016, d))
        d2 = g.absolute(g.sub(g.absolute(g.sub(z, .19)), .072))
        return g.mix(c, "#1f7d80", g.step(.012, .009, d2))
    lathe(rounded([(0, 0), (.165, 0, .015), (.225, .28, .01), (.255, .285, .012), (.26, .345, .016), (.225, .345, .012), (.215, .31), (0, .31)], 3), M.smooth("#c2653c", .78, pattern=zig, bump=1.2), seg=48, raw=True)
    lathe(rounded([(0, .29), (.215, .305), (.12, .325), (0, .33)], 3), M.stone("#a9825a", chips=1.6), seg=30, wobble=.01)
    skin = M.smooth("#5a9445", .62, bump=1.6, mottle=2.0)

    def trunk(pts, r, ribs, radii):
        """A ribbed stem along a path."""
        out = [(math.cos(a) * (1 + .13 * math.cos(a * ribs)), math.sin(a) * (1 + .13 * math.cos(a * ribs))) for a in [TAU * i / (ribs * 4) for i in range(ribs * 4)]]
        return tube(pts, r, skin, outline=out, radii=radii)
    H = .76
    trunk([(0, 0, .30 + H * i / 13) for i in range(14)], .118, 11, [.86, .95, 1, 1.03, 1.04, 1.04, 1.03, 1.02, 1, .97, .91, .80, .58, .12])
    arm = [(.08, 0, .58), (.17, 0, .575), (.235, 0, .60), (.265, 0, .665), (.27, 0, .74), (.268, 0, .81), (.265, 0, .86), (.263, 0, .89)]
    trunk(arm, .064, 8, [.9, 1, 1, 1, 1, .95, .72, .12])
    trunk([(-a, .01, b + .13) for a, _, b in arm[:7]] + [(-.262, .01, 1.028)], .056, 8, [.9, 1, 1, 1, 1, .95, .72, .12])
    spine = M.smooth("#f3e6c0", .6)
    for i in range(11):
        a = TAU * i / 11
        for k in range(7):
            z = .38 + k * .092
            rr = .134 * (1 if k < 6 else .93)
            for s in (-1, 1):
                q = a + s * .10
                tube([(math.cos(a) * rr, math.sin(a) * rr, z), (math.cos(q) * (rr + .035), math.sin(q) * (rr + .035), z + .016 * s)], .0026, spine, radii=[1, .3], seg=4, caps=False)
    for at, sc in (((0, 0, 1.055), 1.0), ((.263, 0, .885), .7)):
        for j in range(2):
            for i in range(8):
                a = TAU * (i + j * .5) / 8
                ball(.032 * sc, M.smooth("#e2477c" if j else "#f07aa0", .6), (at[0] + math.cos(a) * .034 * sc * (1.25 - j * .5), at[1] + math.sin(a) * .034 * sc * (1.25 - j * .5), at[2] + .010 + j * .014), (0, -38 - 22 * j, math.degrees(a)), scale=(1.2, .6, .24), sub=2)
        ball(.017 * sc, M.smooth("#f6c63c", .7), (at[0], at[1], at[2] + .028), sub=2)


@prop(MAP, 2, "washtub", "Washtub and board", 110,
      "Zinc tub with soapsuds, a ribbed washboard and a red shirt over the edge.",
      "The shirt hangs over your front. Fits behind every house.", "cylinder", "metal", yaw=26, pitch=24)
def washtub():
    zinc, wood = M.steel("#aeb6b8", rough=.42, brush=.2, tarnish=.6), timber("#b78a55")
    lathe(rounded([(0, .03), (.30, .03), (.31, 0, .01), (.335, 0, .01), (.35, .05), (.365, .12, .01), (.373, .13, .01), (.373, .15, .01), (.372, .16, .01), (.40, .32, .01), (.408, .33, .01), (.408, .35, .01), (.404, .36, .01), (.418, .435),
                   (.432, .44, .012), (.432, .465, .012), (.408, .465, .01), (.375, .20), (.34, .055), (0, .055)], 2), zinc, seg=52)
    for s in (-1, 1):
        moved(group(lambda: (tube([(0, -.08, 0), (.045, -.075, -.01), (.06, 0, -.015), (.045, .075, -.01), (0, .08, 0)], .013, zinc, smooth=4, seg=8),
                             [box(.012, .05, .05, zinc, (.0, t * .08, 0), bevel=.005) for t in (-1, 1)])), (s * .418, 0, .39), (0, 0, 0 if s > 0 else 180))
    lathe(rounded([(0, .375), (.385, .375, .01), (.385, .36), (0, .36)]), M.smooth("#8fc3cc", .08, coat=1), seg=40)
    r = rng()
    foam = M.smooth("#f6fbfb", .35, coat=.4, sss=.3)
    for i in range(30):
        a, d = r.uniform(0, TAU), math.sqrt(r.random()) * .32
        if d * math.sin(a) < .20:
            ball(r.uniform(.028, .072), foam, (math.cos(a) * d, math.sin(a) * d, .385), scale=(1, 1, .75), sub=2)

    def board():
        for s in (-1, 1):
            box(.045, .036, .80, wood, (s * .20, 0, .40), bevel=.009)
        for z, h in ((.755, .09), (.60, .07), (.10, .05)):
            box(.38, .030, h, wood, (0, 0, z), bevel=.008)
        for i in range(15):
            cyl(.0135, .37, zinc, (-.185, -.004, .145 + i * .030), (0, 90, 0), bevel=.002, seg=8)
        box(.37, .010, .45, zinc, (0, .004, .35), bevel=.002)
    moved(group(board), (.03, .13, .06), (-14, 0, 6))
    shirt = M.canvas("#c0392b", stripe=None)

    def cloth(u, v):
        x = (u - .5) * .42
        t = v * .62
        y0, z0 = -.36, .485
        if t < .14:
            p = V(x, y0 + .14 - t, z0 - .05 + t * .35)
        else:
            p = V(x * (1 + .12 * (t - .14)), y0 - .075 - .035 * min(1, (t - .14) * 5), z0 - (t - .14) * .88)
        return p + V(0, -.018 * math.sin(u * 15 + 1) * min(1, t * 3), .010 * math.sin(u * 9))
    sheet(20, 22, cloth, .012, shirt)


@prop(MAP, 2, "milk-can", "Milk can", 110,
      "Dented tin with a fat mushroom lid and two handles, a little rusty at the foot.",
      "Stands in rows outside the grocer. Join the end of a row.", "cylinder", "metal", yaw=20, pitch=14)
def milk_can():
    tin, ir = M.steel("#b9b6ac", rough=.40, brush=.5, tarnish=.7), iron(tarnish=.95)

    def dent(v):
        a = math.atan2(v.y, v.x)
        k = 1 - .035 * math.exp(-((a + 1.1) / .28) ** 2 - ((v.z - .33) / .10) ** 2)
        return V(v.x * k, v.y * k, v.z)
    lathe(rounded([(0, .025), (.215, .025), (.22, 0, .008), (.245, 0, .008), (.25, .05, .008), (.238, .06), (.238, .16), (.246, .17, .006), (.246, .185, .006), (.238, .195), (.238, .50), (.246, .51, .006), (.246, .525, .006), (.238, .535),
                   (.225, .60, .05), (.145, .715, .04), (.140, .80, .01), (.158, .815, .008), (.158, .835, .008), (.135, .84), (0, .84)], 3), tin, seg=52, bend=dent)
    lathe(rounded([(0, .82), (.140, .835), (.145, .85, .01), (.195, .868, .012), (.19, .895, .02), (.10, .925, .02), (0, .93)], 3), tin, seg=44)
    tube([(-.055, 0, .92), (-.05, 0, .97), (.05, 0, .97), (.055, 0, .92)], .012, tin, smooth=3, seg=8)
    ring(.241, .010, .05, ir, (0, 0, .012), seg=48)
    for s in (-1, 1):
        tube([(s * .20, 0, .655), (s * .275, 0, .665), (s * .295, 0, .60), (s * .285, 0, .52), (s * .235, 0, .475)], .016, tin, smooth=4, flat=1.3, seg=10)
        for z in (.655, .475):
            box(.02, .07, .055, tin, (s * (.212 if z > .6 else .243), 0, z), (0, -40 * s if z > .6 else 0, 0), bevel=.007)
    moved(group(lambda: (plate(smooth2d([(-.075, -.04), (.075, -.04), (.075, .04), (-.075, .04)], 2), .008, brass(tarnish=.7), bevel=.003), letters("GULCH", .042, .008, brass("#7a5520"), (0, 0, .005), (0, 0, 0)))),
          (0, -.243, .36), (90, 0, 0))


@prop(MAP, 2, "flour-sack", "Sack of flour", 105,
      "A slumped cotton sack tied with string, stamped with a sun, and white with dust round its foot.",
      "Soft shapes hide well among crates. It leaves a little cloud when you run.", "box", "fabric", yaw=18, pitch=14)
def flour_sack():
    def print_(g, S, base):
        x, y, z = g.split(g.p)  # Before `slump`, so a drum one metre wide and tall.
        x, z, front = g.mul(x, .30), g.mul(g.add(z, .5), .84), g.step(-.05, -.2, y)
        r, a = g.length(x, g.sub(z, .335)), g.angle(g.sub(z, .335), x)
        ray = g.mul(g.step(.0, .25, g.sin(g.mul(a, 14.0))), g.mul(g.step(.100, .104, r), g.step(.150, .146, r)))
        ink = g.add(g.step(.084, .080, r), ray)
        bar = g.mul(g.step(.010, .007, g.absolute(g.sub(g.absolute(g.sub(z, .315)), .205))), g.step(.19, .185, g.absolute(x)))
        fade = g.step(.25, .5, g.noise(g.p, 22.0, 3.0, .6))
        c = g.mix(base, "#b5402a", g.mul(g.mul(front, ink), g.add(.35, g.mul(fade, .55))))
        c = g.mix(c, "#2b4f7a", g.mul(g.mul(front, bar), g.add(.35, g.mul(fade, .5))))
        return g.mix(c, "#fbf6ea", g.step(.12, .02, z))
    cotton = M.smooth("#ead9b4", .92, pattern=print_, bump=2.0)

    def slump(v):
        t = (v.z + .5)  # 0 to 1
        r = .30 * math.sin((t * .78 + .16) * math.pi) ** .42
        if t >= .72:
            k = (t - .72) / .28
            r = .207 * (1 - k) ** 1.4 + .062 * (1 if k < .72 else 1 + (k - .72) * 2.6)
        a = math.atan2(v.y, v.x)
        fold = 1 + (.05 * math.sin(a * 7 + 1) + .03 * math.sin(a * 11)) * max(0, t - .45) * 1.6 + .02 * math.sin(a * 3 + t * 8)
        sag = .035 * math.sin(t * math.pi) ** 2
        return V(math.cos(a) * r * fold * 1.02 + .02 * t, math.sin(a) * r * fold * .74 - sag * .4, max(0, t * .84))
    lathe([(0, -.5), (.6, -.495)] + [(1, -.47 + .97 * i / 34) for i in range(35)] + [(.4, .497), (0, .49)], cotton, seg=56, raw=True, bend=slump)
    for dz in (0, .014):
        rope([(.018 + math.cos(a) * .106, -.002 + math.sin(a) * .080, .765 + dz) for a in [TAU * i / 24 for i in range(24)]], .008, M.fibre("#a97b3c", .9), closed=True, strands=2, seg=5, pitch=.05)
    for s in (-1, 1):
        tube([(.02, -.082, .77), (.02 + s * .05, -.115, .79), (.02 + s * .065, -.125, .74), (.02 + s * .02, -.10, .755), (.02 + s * .05, -.17, .64)], .007, M.fibre("#a97b3c", .9), smooth=3, seg=5)


@prop(MAP, 2, "cash-register", "Cash register", 115,
      "Cast brass full of scrolls, round keys on stalks, a crank and a sign that says NO SALE.",
      "Belongs on a counter, but the floor of the bank will do.", "box", "metal", yaw=26, pitch=16)
def cash_register():
    br, dk, wood = brass("#c98f35", hammer=.5, tarnish=.95), brass("#8a5d24", tarnish=.9), oak("#6d3a20")
    W, D = .64, .52
    box(W + .05, D + .05, .05, wood, (0, 0, .025), bevel=.014, seg=3)
    box(W, D, .15, br, (0, 0, .125), bevel=.014, seg=3)
    box(W - .07, .024, .10, wood, (0, -D / 2 - .006, .125), bevel=.008)  # the drawer
    tube([(-.05, -D / 2 - .02, .13), (-.04, -D / 2 - .05, .12), (.04, -D / 2 - .05, .12), (.05, -D / 2 - .02, .13)], .009, br, smooth=3, seg=8)
    side = curve([(-D / 2 + .01, .20), (-D / 2 + .03, .27), (-.10, .36), (-.055, .47), (-.03, .565), (.05, .60)], 5) + [(D / 2 - .04, .60), (D / 2 - .01, .56), (D / 2 - .01, .20)]
    pts = [(p[0], p[1]) for p in side]
    plate(pts, W - .05, br, (0, 0, 0), (90, 0, 90), bevel=.012, seg=3)
    for s in (-1, 1):  # raised cheeks with a scroll
        plate(pts, .030, dk, (s * (W / 2 - .012), 0, 0), (90, 0, 90), bevel=.010, seg=2)
        for (cy, cz, R, d) in ((.10, .44, .085, 1), (.06, .285, .060, -1)):
            tube([(s * (W / 2 + .006), cy + d * math.cos(t) * R * (1 - t / 11), cz + math.sin(t) * R * (1 - t / 11)) for t in [i * .42 for i in range(23)]], .0085, br, seg=6)
    ivory, ink = M.smooth("#f2e8cf", .3, coat=.6), M.smooth("#1d1714", .5)
    for row in range(4):
        for i in range(7):
            x = (i - 3) * .078
            y, z = -.215 + row * .040, .285 + row * .052
            tube([(x, y + .035, z - .04), (x, y, z)], .006, br, seg=6)
            moved(group(lambda: (lathe(rounded([(0, 0), (.026, 0), (.027, .010, .004), (0, .012)]), br, seg=18), lathe(rounded([(0, .010), (.021, .010), (.019, .016, .003), (0, .017)]), ivory if (row + i) % 5 else M.smooth("#b8321f", .3, coat=.6), seg=16),
                                 box(.006, .018, .003, ink, (0, 0, .0175), bevel=.0008))), (x, y - .004, z), (38, 0, 0))
    # Glass-less window with its flags, under a crest
    box(W - .06, .13, .13, br, (0, .10, .665), bevel=.014, seg=3)
    box(W - .14, .012, .085, ink, (0, .034, .665), bevel=.003)
    letters("NO SALE", .070, .006, M.smooth("#f4ead0", .5), (0, .026, .665), (90, 0, 0))
    crest = [(-.27, 0), (-.25, .03), (-.17, .035), (-.12, .075), (-.05, .08), (0, .115), (.05, .08), (.12, .075), (.17, .035), (.25, .03), (.27, 0)]
    plate(crest, .035, dk, (0, .10, .725), (90, 0, 0), bevel=.008)
    lathe(rounded([(0, 0), (.030, 0), (.022, .012, .005), (0, .016)]), br, (0, .082, .768), (90, 0, 0), seg=20)
    # Crank
    x = W / 2 + .012
    moved(group(lambda: cyl(.040, .03, dk, seg=22)), (x, .06, .40), (0, 90, 0))
    beam((x + .036, .06, .40), (x + .036, -.10, .33), .030, .016, br, bevel=.006)
    lathe(rounded([(0, 0), (.016, 0), (.024, .03, .012), (.022, .075, .014), (0, .085)], 3), wood, (x + .042, -.10, .33), (0, 90, 0), seg=18)


@prop(MAP, 2, "banjo", "Banjo on a stand", 100,
      "A drum of pale skin in a brass ring, five strings, and mother-of-pearl dots on the neck.",
      "It twangs softly when bumped. Any wall near the piano is right.", "box", "wood", yaw=20, pitch=10)
def banjo():
    wood, dark, br = oak("#7a3e1f", rough=.3), oak("#3a1f14", rough=.35), brass(tarnish=.3)

    def body():
        R = .215
        lathe(rounded([(0, 0), (R - .03, 0, .02), (R, .025, .015), (R, .075, .006), (R - .015, .082), (0, .082)], 3), wood, seg=52)
        lathe(rounded([(0, .080), (R - .02, .080), (R - .015, .087, .004), (0, .090)]), M.smooth("#f3e8cd", .55, mottle=1.4), seg=48)
        hoop(R + .004, .011, br, (0, 0, .083), n=52, seg=8)
        hoop(R + .002, .008, br, (0, 0, .040), n=52, seg=8)
        for i in range(18):
            a = TAU * (i + .5) / 18
            beam((math.cos(a) * (R + .012), math.sin(a) * (R + .012), .030), (math.cos(a) * (R + .012), math.sin(a) * (R + .012), .090), .014, .009, br, up=(math.cos(a), math.sin(a), 0), bevel=.003)
        # Neck along +Y
        box(.062, .60, .034, wood, (0, R + .27, .074), bevel=.012, seg=3, taper=(1, 1))
        box(.058, .66, .012, dark, (0, R + .225, .097), bevel=.003)
        for i in range(13):
            box(.056, .004, .005, br, (0, R - .08 + .60 * (1 - .92 ** i) / (1 - .92 ** 13), .105), bevel=.001)
        for y in (.10, .20, .33, .45):
            cyl(.009, .003, M.smooth("#eef3ea", .15, coat=1), (0, R + y, .1025), bevel=.0008, seg=12)
        head = smooth2d([(-.034, 0), (-.052, .05), (-.040, .10), (-.056, .15), (0, .185), (.056, .15), (.040, .10), (.052, .05), (.034, 0)], 3)
        plate(head, .024, dark, (0, R + .555, .078), (-8, 0, 0), bevel=.006)
        for s in (-1, 1):
            for t in (.045, .12):
                cyl(.007, .05, br, (s * .030, R + .555 + t, .060), seg=10, bevel=.001)
                moved(group(lambda: (cyl(.006, .045, br, seg=8, bevel=.001), ball(.015, M.smooth("#f2e8cf", .3), (0, 0, .052), scale=(1, .55, 1.1), sub=2))), (s * .030, R + .555 + t, .062), (0, s * 90, 0))
        box(.09, .014, .022, dark, (0, -.075, .100), bevel=.004)  # bridge
        for i in range(5):
            x = (i - 2) * .0125
            tube([(x * .8, -R + .02, .088), (x, -.075, .113), (x * .85, R + .55, .106)], .0016, br, seg=4)
        plate([(-.030, 0), (.030, 0), (.020, .07), (-.020, .07)], .010, br, (0, -R - .004, .088), bevel=.003)
    moved(group(body), (0, -.03, .335), (76, 0, 0))
    # Stand: an A of dark wood with two padded arms
    for s in (-1, 1):
        tube([(s * .20, -.18, .018), (s * .11, .02, .115), (s * .05, .12, .42), (0, .155, .66)], .017, dark, smooth=3, seg=10)
        tube([(s * .10, .03, .13), (s * .105, -.08, .125), (s * .105, -.135, .13), (s * .105, -.145, .165)], .013, dark, smooth=2, seg=8)
        ball(.020, leather("#5f2f18"), (s * .105, -.145, .172), sub=2)
    tube([(0, .155, .66), (0, .17, .42), (0, .25, .018)], .016, dark, smooth=3, seg=10)
    tube([(-.11, .02, .115), (.11, .02, .115)], .013, dark, seg=8)
    ball(.030, br, (0, .155, .67), sub=2)


# ================================================================== tiny


@prop(MAP, 3, "cowboy-hat", "Cowboy hat", 55,
      "Sand-coloured felt with a pinched crown, a curled brim and a braided band.",
      "Lies on tables, chairs and the odd grave.", "cylinder", "fabric", yaw=28, pitch=20)
def cowboy_hat():
    felt = M.velvet("#b98a55", rough=.92)

    def shape(v):
        a = math.atan2(v.y, v.x)
        r = math.hypot(v.x, v.y)
        x, y, z = v.x * 1.16, v.y * .92, v.z
        if r > .125 and z < .07:
            k = (r - .125) / .13
            z += .075 * k ** 1.6 * abs(math.sin(a)) ** 2.2 - .030 * k * abs(math.cos(a)) ** 3
            y *= 1 - .10 * k * abs(math.sin(a)) ** 2
        if z > .12:
            t = min(1, (z - .12) / .07)
            z -= .045 * t * math.exp(-(y / .035) ** 2) * (1 if abs(x) < .09 else .6)
            pinch = math.exp(-((x + .10) / .05) ** 2) * t
            y *= 1 - .34 * pinch
        return V(x, y, z if z < .07 else .07 + (z - .07) * 1.3)
    pr = [(.256, .036), (.262, .042), (.256, .048), (.21, .047), (.165, .046), (.140, .050), (.132, .062), (.129, .09), (.124, .12), (.118, .15), (.110, .175), (.092, .195), (.065, .203), (.03, .205), (0, .205)]
    lathe(curve(pr[2:], 3), felt, seg=72, bend=shape)
    lathe([(.0, .058), (.126, .056), (.14, .037), (.165, .034), (.21, .035), (.256, .036), (.262, .042), (.256, .048)], felt, seg=72, bend=shape)
    for d in (0, 1, 2):
        tube([shape(V(math.cos(a) * .1375, math.sin(a) * .1375, .068 + .009 * d)) + V(0, 0, .003 * math.sin(a * 26 + d * 2.1)) for a in [TAU * i / 90 for i in range(90)]], .0062, leather(("#4a2616", "#7a3e1f", "#4a2616")[d]), closed=True, seg=5)
    moved(group(lambda: (lathe(rounded([(0, 0), (.018, 0), (.014, .007, .003), (0, .009)]), M.steel(rough=.25), seg=16), ball(.007, M.smooth("#2aa39a", .25, coat=.8), (0, 0, .009), sub=2))), (.02, -.131, .078), (84, 0, 0))


@prop(MAP, 3, "cowboy-boot", "Cowboy boot", 65,
      "One brown boot with stitched flames, a slanted heel and a spur that still jingles.",
      "Where is the other one? Hunters ask themselves that too.", "box", "fabric", yaw=62, pitch=12)
def cowboy_boot():
    lt, dk = leather("#9a5228", rough=.42), leather("#4f2916", rough=.5)
    # Slices from sole to top: height, centre along X, half length, half width
    rows = [(.022, .000, .200, .062), (.05, -.004, .203, .068), (.085, -.018, .185, .068), (.115, -.050, .150, .066), (.150, -.082, .112, .064), (.19, -.098, .092, .064), (.25, -.100, .090, .068), (.33, -.095, .094, .076),
            (.41, -.090, .099, .084), (.465, -.090, .101, .087)]
    n = 40
    bm = bmesh.new()
    rings = []
    fine = []
    for i in range(len(rows) * 3 - 2):
        t = i / 3
        k = min(int(t), len(rows) - 2)
        p, a, b, q = rows[max(0, k - 1)], rows[k], rows[k + 1], rows[min(len(rows) - 1, k + 2)]
        u = t - k
        fine.append([.5 * (2 * a[j] + (b[j] - p[j]) * u + (2 * p[j] - 5 * a[j] + 4 * b[j] - q[j]) * u * u + (3 * a[j] - p[j] - 3 * b[j] + q[j]) * u ** 3) for j in range(4)])

    def on(x, z, s):
        """The point on the outside of the shaft beside (x, z)."""
        a, b = next(((a, b) for a, b in zip(fine, fine[1:]) if a[0] <= z <= b[0]), (fine[-2], fine[-1]))
        u = (z - a[0]) / (b[0] - a[0])
        c, l, w = (a[i] + (b[i] - a[i]) * u for i in (1, 2, 3))
        return x, s * (w * math.sqrt(max(0, 1 - ((x - c) / l) ** 2)) + .001), z
    for z, c, l, w in fine:
        low = max(0, 1 - z / .13)
        ring_ = []
        for i in range(n):
            a = TAU * i / n
            x, y = math.cos(a), math.sin(a)
            y *= 1 - .30 * low * max(0, x) ** 1.5 - .12 * low * max(0, 1 - abs(x + .15) * 2.2)
            top = .030 * abs(x) ** 2 * (z > .44) - .012 * (z > .44)
            lift = .020 * max(0, x) ** 2 * low
            crease = -.006 * math.sin(z * 130) * math.exp(-((z - .17) / .035) ** 2)
            ring_.append(bm.verts.new((c + x * (l + crease), y * (w + crease), z + top + lift)))
        rings.append(ring_)
    inner = [bm.verts.new((v.co.x * .90 - .009, v.co.y * .88, v.co.z - .004)) for v in rings[-1]]
    deep = [bm.verts.new((v.co.x * .85 - .014, v.co.y * .80, .30)) for v in rings[-1]]
    rings += [inner, deep]
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(deep)
    part(bm, lt)
    sole = smooth2d([(-.205, -.03), (-.19, -.055), (-.10, -.050), (0, -.055), (.09, -.068), (.17, -.050), (.212, 0), (.17, .050), (.09, .068), (0, .055), (-.10, .050), (-.19, .055), (-.205, .03)], 3)
    plate(sole, .016, dk, (.0, 0, .042), bevel=.005, bend=lambda v: V(v.x, v.y, v.z + .020 * max(0, v.x / .2) ** 2 + .008 * max(0, -v.x / .2)))
    for i, (z, k) in enumerate(((.008, .84), (.024, .90), (.040, .97))):
        plate([(p[0] * k - .148, p[1] * k) for p in smooth2d([(-.055, -.030), (-.035, -.050), (.035, -.047), (.040, 0), (.035, .047), (-.035, .050), (-.055, .030)], 3)], .017, dk, (0, 0, z), bevel=.003)
    thread = M.smooth("#f0c25a", .7)
    for s in (-1, 1):  # stitched flames
        for k in range(3):
            for m in (-1, 1):
                tube([on(-.095 + m * (.074 - k * .021) * math.sin(math.pi * t) ** .8 * (1 - .35 * t), .215 + k * .026 + t * (.225 - k * .052), s) for t in [i / 20 for i in range(21)]], .0026, thread, seg=5)
        tube([(-.09, s * .085, .478), (-.09, s * .094, .505), (-.09, s * .092, .455), (-.09, s * .088, .44)], .008, dk, smooth=2, flat=2.0, seg=6)
    tube([(.03 + .155 * math.cos(a), .060 * math.sin(a), .098 - .018 * math.cos(a)) for a in [-1.25 + 2.5 * i / 16 for i in range(17)]], .0026, thread, seg=5)
    # Strap and spur
    st = M.steel(rough=.28, tarnish=.4)
    tube([(-.10 + .112 * math.cos(a), .072 * math.sin(a), .115 + .030 * math.cos(a)) for a in [TAU * i / 32 for i in range(32)]], .0085, dk, closed=True, flat=1.7, seg=6)
    tube([(-.03, -.074, .103), (-.13, -.070, .092), (-.200, -.034, .088), (-.212, 0, .088), (-.200, .034, .088), (-.13, .070, .092), (-.03, .074, .103)], .008, st, smooth=4, seg=8)
    tube([(-.208, 0, .088), (-.245, 0, .096)], .008, st, seg=8)
    star = [(math.cos(TAU * i / 16) * (.030 if i % 2 == 0 else .015), math.sin(TAU * i / 16) * (.030 if i % 2 == 0 else .015)) for i in range(16)]
    plate(star, .006, st, (-.255, 0, .096), (90, 0, 0), bevel=.0015)
    for s in (-1, 1):
        ball(.013, M.steel(rough=.25), (-.03, s * .078, .104), scale=(1, .5, 1), sub=2)


@prop(MAP, 3, "whiskey-bottle", "Brown bottle", 50,
      "Heavy brown glass with a cork and a hand-lettered label, half full.",
      "The saloon has forty of them. Be number forty-one.", "cylinder", "glass", yaw=14, pitch=10)
def whiskey_bottle():
    g_ = M.glass("#a8602a", rough=.03)
    R = .098
    lathe(rounded([(0, .012), (.03, .016), (R - .012, 0, .010), (R, .012, .010), (R, .285, .040), (.055, .335, .030), (.034, .37, .02), (.032, .44), (.041, .445, .004), (.041, .468, .005), (.027, .470), (.026, .37, .02), (.048, .328, .03), (R - .010, .280, .03),
                   (R - .010, .024, .012), (0, .020)], 3), g_, seg=40)
    lathe(rounded([(0, .022), (R - .012, .026, .010), (R - .012, .195, .003), (0, .196)], 2), M.liquid("#a84a10", glow=.10, clear=.4), seg=34)
    lathe(rounded([(0, .42), (.024, .42), (.026, .465), (.031, .475, .004), (.030, .512, .008), (0, .515)], 3), M.smooth("#c69a66", .88, bump=2.0, mottle=2.0), seg=22)

    def label(g, S, base):
        x, y, z = g.split(g.p)
        c = g.mix(base, "#3a2014", g.mul(g.step(.0035, .002, g.absolute(g.sub(g.absolute(g.sub(z, .150)), .066))), 1.0))
        r = g.length(x, g.sub(z, .175))
        star = g.add(g.mul(g.sin(g.add(g.mul(g.angle(g.sub(z, .175), x), 5.0), math.pi)), .0075), .0175)
        c = g.mix(c, "#b03222", g.step(.001, -.001, g.sub(r, star)))
        for dz, w in ((.138, .050), (.120, .036), (.104, .044)):
            c = g.mix(c, "#3a2014", g.mul(g.step(.0050, .0036, g.absolute(g.sub(z, dz))), g.mul(g.step(w, w - .002, g.absolute(x)), g.step(.35, .45, g.noise(g.p, 170.0, 1.0)))))
        return c
    lathe([(R + .0008, .075), (R + .0022, .076), (R + .0022, .224), (R + .0008, .225)], M.paper("#ecd9a8", rough=.8, pattern=label), arc=(math.radians(200), math.radians(340)), seg=40, raw=True)
    tube([(math.cos(a) * .036, math.sin(a) * .036, .43) for a in [TAU * i / 20 for i in range(20)]], .004, M.fibre("#a97b3c", .9), closed=True, seg=5)


@prop(MAP, 3, "coffee-pot", "Enamel coffee pot", 65,
      "Speckled blue enamel, chipped down to black iron, on duty since dawn.",
      "Look for a stove, a table or a camp fire.", "cylinder", "metal", yaw=-24, pitch=14, surface=dict(coat=.5))
def coffee_pot():
    def speckle(g, S, base):
        n = g.step(.66, .72, g.noise(g.p, 70.0, 2.0, .5))
        return g.mix(base, "#e9eef2", g.mul(n, .9))
    blue, ir = M.enamel("#27589a", chips=.5, pattern=speckle), iron(tarnish=.5)
    lathe(rounded([(0, .012), (.135, .012), (.14, 0, .006), (.152, .004, .008), (.150, .03), (.128, .16), (.098, .285, .01), (.104, .292, .006), (.104, .304, .006), (.088, .306), (0, .306)], 3), blue, seg=48)
    lathe(rounded([(0, .300), (.092, .302), (.100, .310, .006), (.075, .345, .03), (.022, .365, .01), (0, .366)], 3), blue, seg=40)
    lathe(rounded([(0, .362), (.012, .364), (.010, .378, .004), (.024, .390, .010), (.020, .412, .012), (0, .418)], 3), M.smooth("#1b1614", .35), seg=20)
    for s in (0,):
        tube([(.115, 0, .115), (.165, 0, .150), (.195, 0, .215), (.235, 0, .285)], .030, blue, smooth=5, radii=[1.35, 1.0, .75, .62], seg=14, caps=False)
        moved(group(lambda: cyl(.0175, .004, M.smooth("#0c0a0a", .8), seg=14, bevel=.0008)), (.2325, 0, .281), (0, 32, 0))
    tube([(-.098, 0, .285), (-.165, 0, .300), (-.215, 0, .255), (-.215, 0, .165), (-.175, 0, .095), (-.137, 0, .085)], .015, blue, smooth=5, flat=1.5, seg=10)
    hoop(.151, .006, ir, (0, 0, .008), n=44, seg=6)
    hoop(.104, .0055, ir, (0, 0, .298), n=40, seg=6)
    tube([(-.085, -.012, .312), (-.115, -.012, .322), (-.125, 0, .312), (-.115, .012, .322), (-.085, .012, .312)], .005, ir, smooth=2, seg=6)


@prop(MAP, 3, "horseshoe", "Lucky horseshoe", 60,
      "Forged iron with a worn groove and seven nail holes, leaning on a wooden block.",
      "Always ends up. Luck runs out of it otherwise.", "box", "metal", yaw=16, pitch=12)
def horseshoe():
    ir, bright = iron("#6a6668", rough=.38, tarnish=.55), M.steel("#8f8d90", rough=.35, tarnish=.3)

    def arc(t, r):
        a = math.radians(-245 + 310 * t)  # open at the top
        return V(math.cos(a) * r * (.88 + .06 * math.cos(2 * a)), math.sin(a) * r * 1.06, 0)
    N = 44
    out = [arc(i / N, .178 + .012 * math.sin(math.pi * i / N)) for i in range(N + 1)]
    inn = [arc(i / N, .112 + .002 * math.sin(math.pi * i / N)) for i in range(N + 1)]

    def shoe():
        plate([(p.x, p.y) for p in out] + [(p.x, p.y) for p in inn[::-1]], .034, ir, bevel=.008, seg=3)
        for s in (0, 1):
            seg = [arc((.10 + .32 * i / 14) if s == 0 else (.58 + .32 * i / 14), .150) + V(0, 0, .0172) for i in range(15)]
            tube(seg, .0068, M.smooth("#2a2424", .7), flat=1.7, seg=5)
            for i in range(4 if s else 3):
                p = seg[2 + i * (3 if s else 4)]
                box(.016, .016, .012, bright, (p.x, p.y, .0225), (0, 0, 40 * i), bevel=.003)
        for t in (.02, .98):
            p = arc(t, .146)
            box(.055, .032, .018, ir, (p.x, p.y, -.020), (0, 0, 20 if t < .5 else -20), bevel=.006)
    moved(group(shoe), (0, -.012, .222), (78, 0, 0))
    wood = timber("#8c6845")
    box(.34, .13, .045, wood, (0, .020, .0225), bevel=.009, wonk=.08)
    box(.15, .045, .16, wood, (0, .062, .115), (-12, 0, 0), bevel=.010, wonk=.08)


@prop(MAP, 3, "gold-nugget", "Gold nugget", 65,
      "A fist of lumpy gold with a vein of white quartz, much larger than anybody would believe.",
      "Everybody wants to pick you up. That is the problem.", "capsule", "metal", yaw=24, pitch=22)
def gold_nugget():
    au = gold()
    lumps = [((0, 0, .115), .135, (1.20, .95, .82)), ((.105, .02, .095), .095, (1, 1, .9)), ((-.115, -.02, .085), .085, (1, 1.05, .95)), ((.02, -.085, .085), .080, (1.1, .9, .95)), ((-.03, .08, .09), .085, (1.1, .9, .9)), ((.045, -.01, .200), .062, (1.1, 1, .8)),
             ((-.065, .01, .175), .058, (1, 1, .9)), ((.125, -.055, .055), .055, (1, 1, 1)), ((-.12, .055, .055), .052, (1, 1, 1))]
    for i, (at, r, sc) in enumerate(lumps):
        ball(r, au, at, (i * 37, i * 21, i * 53), scale=sc, sub=4 if i < 5 else 3, shape=lambda v, i=i: v * (1 + .075 * math.sin(v.x * 5 + i) * math.sin(v.y * 6 + i * 2) + .05 * math.sin(v.z * 9 + v.x * 7 + i)))
    q = M.smooth("#f4f0e8", .22, coat=.6, sss=.4)
    for at, r, a in (((-.055, -.105, .135), .056, 20), ((-.105, -.085, .110), .044, 60), ((.0, -.105, .165), .044, 100), ((.045, -.075, .195), .034, 140), ((-.03, -.03, .220), .036, 10)):
        ball(r, q, at, (a, a * .7, 0), scale=(1.1, .8, .8), sub=1)


@prop(MAP, 3, "poker-chips", "Stacks of poker chips", 55,
      "Four crooked stacks of clay chips and a pair of cards face down.",
      "Only a table makes it look right, but a floor after a fight will do.", "cylinder", "ceramic", yaw=22, pitch=30)
def poker_chips():
    def striped(colour, spot):
        def f(g, S, base):
            x, y, z = g.split(g.p)
            r, a = g.length(x, y), g.mul(g.angle(y, x), 6 / TAU)
            edge = g.mul(g.step(.050, .052, r), g.step(.15, .17, g.absolute(g.sub(g.frac(a), .5))))
            c = g.mix(spot, base, g.step(.0, .01, g.sub(.5, g.mul(g.step(.050, .052, r), g.step(.33, .31, g.absolute(g.sub(g.frac(a), .5)))))))
            return g.mix(c, spot, g.mul(g.step(.0022, .0012, g.absolute(g.sub(r, .040))), 1.0)) if edge is not None else c
        return M.smooth(colour, .45, pattern=f, coat=.2)
    mats = {"red": striped("#b62a22", "#f2e6cc"), "blue": striped("#224f9c", "#f2e6cc"), "cream": striped("#efe2c2", "#b62a22"), "black": striped("#2a2526", "#e0a93c")}
    r = rng()
    for (x, y, n, order) in ((-.080, .035, 12, ("red",)), (.055, .055, 9, ("blue",)), (.090, -.070, 6, ("cream",)), (-.035, -.090, 4, ("black", "red"))):
        for i in range(n):
            lathe(rounded([(0, 0), (.066, 0, .003), (.068, .0075, .003), (.066, .015, .003), (.048, .015), (.046, .0138), (0, .0138)], 2), mats[order[i % len(order)]], (x + r.uniform(-.004, .004), y + r.uniform(-.004, .004), i * .0152), (0, 0, r.uniform(0, 360)), seg=26, raw=True)
    lathe(rounded([(0, 0), (.066, 0, .003), (.068, .0075, .003), (.066, .015, .003), (0, .015)], 2), mats["blue"], (-.128, -.125, .034), (0, 46, 30), seg=26, raw=True)

    def back(g, S, base):
        x, y, z = g.split(g.p)
        d = g.mul(g.sin(g.mul(g.add(x, y), 210.0)), g.sin(g.mul(g.sub(x, y), 210.0)))
        inside = g.mul(g.step(.056, .055, g.absolute(x)), g.step(.082, .081, g.absolute(y)))
        return g.mix(base, g.mix("#a82a22", "#d8705c", g.step(.0, .2, d)), inside)
    for i, a in enumerate((12, 34)):
        ob = box(.126, .178, .004, M.paper("#f6efdc", rough=.5, pattern=back), raw=True, bevel=.0015, grain="z")
        moved([ob], (.01 + i * .02, -.175, .004 + i * .005), (0, 0, a + 70))
