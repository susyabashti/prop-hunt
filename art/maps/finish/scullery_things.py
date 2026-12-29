"""What stands about in the finished rats' kitchen: pots, packets, the chair, the slippers. Each fills the solid it stands for.

None of it looks like one of the 19 objects that Props turn into, or the round would be unfair to Hunters.
"""
import math

import numpy as np

from mesh import rot_x, rot_y, rot_z
from parts import two_sided
from scullery_fittings import on
from scullery_kit import (OUT, TAU, bottle, carton, cloth, crumbs, curve, frame, loop, printed, raised, screw, sheet, tassels, wrap)


def build(f):
    count = {}
    for s in [*f.solids, *f.layout.drawn]:
        name = s.get("part") or s["look"]
        make = MAKERS.get(name)
        if make:
            i = count[name] = count.get(name, -1) + 1
            k = f.maker(f"{name}{i}")
            with on(k, s):
                make(k, *s["size"], s, i)


# ---------------------------------------------------------------- in the fridge

def peas(k, w, h, d, s, i):
    carton(k, w, h, d, "frost", "frost", top="frost" if i else None)
    for x, y, z, a in ((-w * .3, h, d * .2, 0), (w * .32, h, -d * .2, 40), (w * .1, h, d * .35, 80)):
        k.block((.7, .09, .5), (x, y + .02, z), "frost:snow", .04, turn=rot_y(a), wonk=.12)
    if not i:                            # Its lid stands up a little, and some peas got out.
        k.block((w - .06, .03, d * .5), (0, h + .22, d * .20), "cardboard:white", .008, turn=rot_x(-28))
    n = 26
    at = [(k.r.uniform(-w * .8, w * .8), 0, d / 2 + abs(k.r.normal(.2, .3))) for _ in range(n)]
    for p in at:
        k.lathe([(0, 0), (.09, .03), (.12, .12), (.09, .20), (0, .24)], "enamel:leaf", p, 8)


def melon(k, w, h, d, s, i):
    r = w / 2
    a = np.linspace(-math.pi / 2, math.pi / 2, 15)
    prof = [(max(r * math.cos(q), 1e-3), h / 2 + h / 2 * math.sin(q)) for q in a]
    y = [p[1] for p in prof]
    wrap(k, "melon", lambda v: float(np.interp(v, y, [p[0] for p in prof])), 0.0, h, sides=36, rows=17)
    k.tube(loop([(0, h - .05, 0), (.03, h + .16, .02), (.18, h + .30, .05), (.30, h + .26, .04)], 4), .07, "oakwood:raw", 7, radii=np.linspace(1.4, .7, 13))
    k.lathe([(.2, 0), (.12, .03), (0, .03)], "enamel:leaf", (0, h - .02, 0), 10)


def cake(k, w, h, d, s, i):
    """A layer cake on a plate, with one slice gone."""
    r = w / 2
    k.turned([(r * .5, 0), (r * .96, .06), (r, .12), (r * .97, .13), (r * .6, .10), (0, .10)], "enamel:cream", sharp=(2,), sides=36)
    a0, a1, n, R = math.radians(-52), math.radians(-14), 34, r * .84
    a = np.linspace(a1, a0 + TAU, n + 1)
    ring = lambda q, y: np.stack([q * np.cos(a), 0 * a + y, -q * np.sin(a)], 1)
    icing = "linen"
    rows = [ring(R, .12), ring(R, h * .80), ring(R * .97, h * .86), ring(R * .9, h * .88)]
    k.grid(rows, icing, np.zeros((4, n + 1, 2)))
    k.grid([ring(R * .9, h * .88), ring(0, h * .88)], icing, np.zeros((2, n + 1, 2)))
    for q, s_ in ((a[0], -1), (a[-1], 1)):   # The cut, with its layers.
        for y0, y1, mat in ((.12, h * .30, "crust"), (h * .30, h * .38, "sauce"), (h * .38, h * .56, "crust"), (h * .56, h * .64, icing), (h * .64, h * .82, "crust"), (h * .82, h * .88, icing)):
            c, v = math.cos(q), -math.sin(q)
            k.face([(0, y0, 0), (R * c, y0, R * v), (R * c, y1, R * v), (0, y1, 0)], mat, normal=(s_ * math.sin(q), 0, s_ * math.cos(q)))
    for j in range(13):                  # Rosettes of cream and berries.
        q = a[0] + .12 + j * (a[-1] - a[0] - .24) / 12
        p = (R * .82 * math.cos(q), h * .87, -R * .82 * math.sin(q))
        k.lathe([(.13, 0), (.15, .04), (.09, .09), (.10, .12), (.04, .18), (0, .20)], icing, p, 8)
        k.lathe([(0, .16), (.08, .20), (.07, .30), (0, .34)], "enamel:red", p, 8)
    for j in range(40):
        q = a[0] + k.r.random() * (a[-1] - a[0])
        z = R * .66 * math.sqrt(k.r.random())
        k.block((.10, .02, .025), (z * math.cos(q), h * .89, -z * math.sin(q)), ("enamel:red", "enamel:sky", "enamel:sun", "enamel:leaf")[j % 4], .004, turn=rot_y(j * 47), skip="-y")
    crumbs(k, [(R * .6 * math.cos(-.55 + k.r.uniform(-.25, .25)), .11, R * .6 * math.sin(.55 + k.r.uniform(-.25, .25))) for _ in range(14)], .07, "crust")


def butter(k, w, h, d, s, i):
    """A block of butter in its paper, half unwrapped, with the marks of a knife."""
    k.block((w, .14, d), (0, .07, 0), "enamel:cream", .05)
    k.block((w - .16, h - .14, d - .12), (0, .14 + (h - .14) / 2, 0), "butter", .06, wonk=.015)
    k.block((w * .52, h - .20, d - .02), (-w * .23, .12 + (h - .2) / 2, 0), "cardboard:white", .05, skip="+x")
    for j in range(7):                   # The folded edge of the paper.
        k.block((.05, k.r.uniform(.3, .5), .28), (w * .035, h * .55, -d * .4 + j * d * .135), "cardboard:white", .015, turn=rot_z(k.r.uniform(-35, -10)), wonk=.1)
    printed(k, "gingham", (-w * .48, .3, d / 2), (w * .02, .3, d / 2), (w * .02, h - .3, d / 2), (-w * .48, h - .3, d / 2))
    for x in (.28, .36, .43):
        k.block((.05, .14, d - .3), (w * x, h - .04, 0), "butter", .02, turn=rot_z(20))


def ice(k, w, h, d, s, i):
    k.block((w, h, d), (0, h / 2, 0), "frost:snow", .2, wonk=.08)
    for _ in range(12):
        k.block(k.r.uniform(.2, .5, 3), (k.r.uniform(-w, w) * .45, h * k.r.uniform(.05, 1), d / 2 * k.r.uniform(.8, 1.05)), "frost:snow", .06, turn=rot_y(k.r.uniform(0, 90)) @ rot_x(k.r.uniform(0, 90)), wonk=.1)


# ---------------------------------------------------------------- in the cupboards and on the worktop

def cleaner(k, w, h, d, s, i):
    """A bottle with a trigger, for the sink."""
    body = h * .72
    k.block((w, body, d * .86), (0, body / 2, 0), "enamel:sun", .16)
    for yaw in (0, 180):
        with k.placed((0, 0, 0), yaw):
            z = d * .43 + .008
            printed(k, "cleaner", (-w * .40, .22, z), (w * .40, .22, z), (w * .40, body - .22, z), (-w * .40, body - .22, z))
    k.lathe([(.46, body - .1), (.40, body + .12), (.24, body + .28), (.24, body + .42)], "enamel:sun", sides=20)
    k.turned([(.32, body + .36), (.32, body + .58), (.2, body + .6)], "enamel:red", sharp=(1,), sides=14)
    k.block((.34, .30, 1.0), (0, h - .16, .08), "enamel:red", .08)
    k.block((.16, .16, .2), (0, h - .14, .66), "enamel:cream", .04)
    k.block((.14, .56, .12), (0, h - .52, .42), "enamel:cream", .04, turn=rot_x(24))


def pot(k, w, h, d, s, i):
    copper = s["look"] == "copper"
    mat, rim = ("inox:copper", "inox:copper") if copper else ("enamel:red", "enamel:night")
    r, body = w / 2, h * .80
    k.turned([(r * .86, 0), (r * .95, .05), (r * .97, .2), (r * .97, body - .06), (r, body - .03), (r, body + .03), (r * .95, body + .04)], mat, sharp=(4,), sides=40)
    k.lathe([(r * 1.0, body - .04), (r * 1.02, body), (r * 1.0, body + .045), (r * .95, body + .05)], rim, sides=40)
    k.lathe([(r * .95, body + .03), (r * .92, body + .10), (r * .7, body + .22), (r * .35, body + .29), (0, body + .31)], mat, sides=40)
    k.turned([(.12, body + .28), (.10, body + .36), (.24, body + .42), (.24, body + .50), (0, body + .54)], rim if not copper else "inox:brass", sharp=(3,), sides=18)
    for a in (90, 270):
        with k.placed((0, body * .78, 0), a + 20 * i):
            k.tube(loop([(-.36, 0, r * .95), (-.36, .02, r + .16), (-.22, .03, r + .28), (.22, .03, r + .28), (.36, .02, r + .16), (.36, 0, r * .95)], 4), .075, rim if not copper else "inox:brass", 8)
            for x in (-.36, .36):
                k.block((.24, .3, .08), (x, 0, r * .97), rim if not copper else "inox:brass", .03)
    if copper:                           # Beaten by hand.
        for y in (body * .3, body * .62):
            k.lathe([(r * .972, y), (r * .982, y + .02), (r * .972, y + .04)], mat, sides=40)


def bowls(k, w, h, d, s, i):
    r = min(w, d) / 2
    for n, mat in enumerate(("enamel:cream", "enamel:sky", "enamel:cream", "enamel:sun")):
        y = n * h * .16
        q = r * (1 - .02 * n)
        k.turned([(q * .45, y), (q * .5, y + .08), (q * .86, y + h * .28), (q, y + h * .52), (q * .97, y + h * .53), (q * .82, y + h * .30), (q * .4, y + .14), (0, y + .12)], mat, sharp=(3, 4), sides=30)


def kettle(k, w, h, d, s, i):
    """A fat green kettle, whose spout looks at the taps."""
    r, body = d / 2, h * .62
    with k.placed((.18, 0, 0), scale=(1.18, 1, 1)):
        k.turned([(r * .92, 0), (r, .06), (r * 1.0, .28), (r * .96, body * .5), (r * .78, body * .82), (r * .50, body), (r * .46, body + .05), (r * .40, body + .06)], "enamel:leaf", sharp=(1,), sides=36)
        k.turned([(r * .44, body + .02), (r * .42, body + .10), (r * .2, body + .19), (.07, body + .20), (.06, body + .27), (.15, body + .32), (.13, body + .42), (0, body + .45)], "enamel:leaf", sharp=(3, 5), sides=26)
        k.lathe([(r * 1.004, .06), (r * 1.02, .10), (r * 1.004, .14)], "inox:brass", sides=36)
    k.tube(loop([(-.30, .42, 0), (-.62, .56, 0), (-.80, .95, 0), (-.98, 1.16, 0)], 6), .21, "enamel:leaf", 14, radii=np.linspace(1.25, .62, 19))
    k.lathe([(0, .0), (.10, .004)], "soot", (-.985, 1.165, 0), 12, rot_z(50))
    k.tube(loop([(-.42, body * .86, 0), (-.46, h * .82, 0), (-.18, h * .98, 0), (.36, h * .985, 0), (.74, h * .84, 0), (.76, body * .86, 0)], 7), .065, "inox:dark", 9)
    k.tube(loop([(-.16, h * .975, 0), (.12, h * .995, 0), (.40, h * .975, 0)], 5), .115, "enamel:night", 12, caps=True)


def toaster(k, w, h, d, s, i):
    k.block((w - .1, .16, d - .1), (0, .08, 0), "enamel:night", .05)
    k.block((w, h - .2, d), (0, .12 + (h - .2) / 2, 0), "inox", .26, grain="x")
    for x in (-1, 1):
        k.block((.10, h - .42, d - .5), (x * (w / 2 + .01), h / 2 + .03, 0), "enamel:cream", .05)
    for z in (-.42, .42):
        k.block((w - .56, .02, .36), (0, h - .078, z), "soot", .01, skip="-y")
        frame_round(k, w - .5, .42, h - .07, z)
        k.block((w - .86, .60, .24), (.02, h + (.10 if z < 0 else -.02), z), "crust", .10, wonk=.03)
        k.block((w - 1.0, .02, .12), (.02, h + (.405 if z < 0 else .285), z), "cutwood", .01, skip="-y")
    k.block((.1, .62, .10), (w / 2 + .05, h * .52, 0), "soot", .01)
    k.block((.22, .14, .5), (w / 2 + .14, h * .70, 0), "enamel:night", .05)
    with k.placed((w / 2 + .05, h * .28, .5), 90):
        k.turned([(.2, 0), (.19, .12), (0, .13)], "inox", sharp=(1,), sides=18, turn=OUT)
        k.block((.03, .16, .01), (0, .08, .135), "enamel:red", .002)
    k.tube(loop([(w * .3, .1, -d / 2), (w * .3, .06, -d / 2 - .5), (w * .5, .05, -d / 2 - 1.2), (w * .36, .05, -d / 2 - 2.0), (w * .3, .6, -d / 2 - 2.36)], 6), .05, "enamel:night", 7)
    crumbs(k, [(k.r.uniform(-1.6, 1.6), 0, d / 2 + abs(k.r.normal(.1, .3))) for _ in range(34)], k.r.uniform(.04, .15, 34), "crust")


def frame_round(k, w, d, y, z):
    for a, b in (((-w / 2, -d / 2), (w / 2, -d / 2)), ((w / 2, -d / 2), (w / 2, d / 2)), ((w / 2, d / 2), (-w / 2, d / 2)), ((-w / 2, d / 2), (-w / 2, -d / 2))):
        k.tube([(a[0], y, z + a[1]), (b[0], y, z + b[1])], .035, "inox", 6)


def loaf(k, w, h, d, s, i):
    """Bread in its tin, with a split top."""
    tin = h * .52
    k.block((w - .1, tin, d - .1), (0, tin / 2, 0), "inox:dark", .08, taper=1.05)
    k.tube([(-w / 2, tin, -d / 2), (w / 2, tin, -d / 2), (w / 2, tin, d / 2), (-w / 2, tin, d / 2), (-w / 2, tin, -d / 2)], .05, "inox:dark", 6)
    u, v = np.meshgrid(np.linspace(0, 1, 25), np.linspace(0, 1, 15))
    end = np.clip(np.minimum(u, 1 - u) * 9, 0, 1) ** .5
    a = v * math.pi
    rise = np.sin(a) ** .55 * (h - tin) * end * (1 - .20 * np.exp(-((v - .5) / .07) ** 2)) * (1 + .05 * np.sin(u * 21))
    P = np.stack([(u - .5) * (w - .12), tin + rise, np.cos(a) * d * .47 * (.86 + .14 * end)], -1)
    k.grid(P, "crust", P[..., [0, 2]], flip=False)
    at = [(P[j, n] * (1, 1, 1)) for j, n in zip(k.r.integers(4, 11, 60), k.r.integers(2, 23, 60))]
    crumbs(k, at, k.r.uniform(.03, .07, 60), "linen")


# ---------------------------------------------------------------- in the larder and on the table

def crate(k, w, h, d, s, i):
    """A box that pineapples came in, open at the top."""
    k.block((w, h * .97, d), (0, h * .485, 0), "cardboard", .04, skip="-y", grain="x")
    for yaw, wide, deep in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):
        with k.placed((0, 0, 0), yaw):
            z = deep / 2 + .007
            m = wide * .5 - .12
            printed(k, "grove", (-m, h * .12, z), (m, h * .12, z), (m, h * .12 + min(m * .974, h * .72), z), (-m, h * .12 + min(m * .974, h * .72), z))
            k.block((wide - .1, .04, deep * .24), (0, h * .985, deep * .5 - .02 + deep * .09), "cardboard", .01, turn=rot_x((24, 50, 12, 66)[yaw // 90]), grain="x")   # A flap.
            k.block((.05, h * .9, .02), (wide / 2 - .03, h * .47, z - .008), "cardboard:edge", .006)
            k.block((.9, .30, .012), (0, h * .90, z - .004), "soot", .004)
    k.block((w - .3, .03, d - .3), (0, h * .975, 0), "cardboard:edge", .01, skip="-y")
    for _ in range(16):                  # The straw that the fruit lay in.
        a = k.r.uniform(-1, 1, 4)
        k.tube(loop([(a[0] * w * .4, h * .98, a[1] * d * .4), (a[2] * w * .2, h * 1.03 + .1 * k.r.random(), a[3] * d * .3), (a[1] * w * .4, h * .99, a[2] * d * .4)], 3), .02, "cutwood", 4)


def tin(k, w, h, d, s, i):
    """A tin of peaches, or of our own red pepper: larger and wider than the soup tin that Props can be."""
    r = w / 2
    red = s["look"] == "paint:red"
    ribs = [(r * .95, 0), (r, .04), (r, .12), (r * .97, .16)]
    k.lathe(ribs, "inox", sides=40)
    k.lathe([(r * .97, .15), (r * .97, h - .15)], "inox", sides=40)
    k.lathe([(r * .97, h - .16), (r, h - .12), (r, h - .03), (r * .97, h), (r * .93, h - .01), (r * .92, h - .08), (r * .7, h - .08), (r * .68, h - .06), (r * .4, h - .06), (r * .38, h - .08), (0, h - .08)], "inox", sides=40)
    if red:
        k.lathe([(r * .975, .2), (r * .975, h - .2)], "enamel:chilli", sides=40)
        with k.placed((0, 0, 0), 160):
            for a in (0, 180):
                with k.placed((0, h * .5, 0), a):
                    k.block((.9, 1.2, .03), (0, 0, r * .975), "cardboard:white", .01)
                    for q in (-20, 0, 20):
                        with k.placed((0, .28, r * .975 + .02), turn=rot_z(q)):
                            k.tube(loop([(0, 0, 0), (.03, -.3, 0), (.09, -.62, 0)], 3), .09, "enamel:red", 7, radii=np.linspace(1, .2, 7))
                            k.tube([(0, 0, 0), (-.02, .12, 0)], .035, "enamel:leaf", 5)
    else:
        wrap(k, "peaches", r * .98, .22, h - .22, turn=(200, 250, 90)[i % 3], sides=44)
        k.block((.03, h - .46, .03), (0, h / 2, -r * .975), "cardboard:white", .01)


def packet(k, w, h, d, s, i):
    nib = s["look"] == "card:nib"
    face, side = ("nib", "nib_side") if nib else ("wash", "wash_side")
    if d > w:                            # The wide face looks along X.
        with k.placed((0, 0, 0), 90):
            carton(k, d, h, w, face, side)
    else:
        carton(k, w, h, d, face, side)
    for sgn in (-1, 1):                  # The torn lid.
        a, b = (d, w) if d > w else (w, d)
        with k.placed((0, h, 0), 90 if d > w else 0):
            k.block((a - .08, .03, b * .52), (0, .05 + .10 * (sgn > 0), sgn * b * .24), "cardboard:edge", .008, turn=rot_x(-sgn * (12 + 14 * (sgn > 0))))
    if nib:
        for _ in range(9):
            a, q = k.r.uniform(0, TAU), k.r.uniform(.8, 1.3) * max(w, d) * .62
            k.lathe([(0, 0), (.10, .03), (.13, .13), (.10, .23), (0, .26)], ("enamel:red", "enamel:sun", "enamel:sky", "enamel:leaf")[int(k.r.integers(4))], (q * math.cos(a), 0, q * math.sin(a)), 10)
    else:
        crumbs(k, [(k.r.normal(0, w * .5), 0, d / 2 + abs(k.r.normal(0, .3))) for _ in range(50)], k.r.uniform(.03, .10, 50), "linen")


def jar(k, w, h, d, s, i):
    """A tall jar with a glass lid held by wire, full of lentils or of dried peas. Quite unlike the pots of jam."""
    r, body = w / 2, h * .82
    fill = ("lentils", "enamel:leaf")[i % 2]
    level = body * (.80, .62)[i % 2]
    k.lathe([(0, .1), (r * .90, .1), (r * .90, level), (r * .86, level + .05), (0, level + .09)][1:], fill, sides=30)
    at = [(r * .9 * math.cos(a), y, r * .9 * math.sin(a)) for a, y in zip(k.r.uniform(0, TAU, 240), k.r.uniform(.14, level, 240))] + [(q * math.cos(a), level + .03, q * math.sin(a)) for a, q in zip(k.r.uniform(0, TAU, 70), r * .8 * np.sqrt(k.r.random(70)))]
    crumbs(k, at, .17, fill, 1)
    k.turned([(r * .92, 0), (r, .08), (r, body * .84), (r * .94, body * .92), (r * .82, body * .96), (r * .82, body)], "clear", sharp=(1,), sides=30)
    k.lathe([(r * .7, 0), (r * .96, .03), (r * .99, .10)], "enamel:ice", sides=30)
    k.lathe([(r * .86, body - .02), (r * .92, body + .02), (r * .92, body + .08), (r * .84, body + .12)], "enamel:red", sides=30)
    k.turned([(r * .84, body + .10), (r * .90, body + .13), (r * .90, body + .24), (r * .7, body + .34), (r * .3, h - .12), (.2, h - .02), (0, h)], "enamel:ice", sharp=(2,), sides=30)
    k.lathe([(r * .85, body * .945), (r * .87, body * .955), (r * .85, body * .965)], "inox", sides=30)
    for sgn in (-1, 1):
        k.tube(loop([(sgn * r * .86, body * .95, 0), (sgn * r * 1.02, body + .05, .1), (sgn * r * .84, body + .24, 0), (0, h + .02, 0)], 5), .035, "inox", 6)
    k.block((.9, .6, .02), (0, body * .45, r + .005), "cardboard:white", .01)


def table_top(k, w, h, d, s, i):
    n = 5
    for j in range(n):                   # Five wide boards, end boards and a rounded edge.
        k.block((w - 1.6, h - .02, d / n - .015), (0, h / 2 - .01, -d / 2 + (j + .5) * d / n), "cherrywood", .025, grain="x")
    for s_ in (-1, 1):
        k.block((.8, h, d + .02), (s_ * (w / 2 - .4), h / 2, 0), "cherrywood", .05, grain="z")
    k.block((w, h - .12, .10), (0, h / 2, -d / 2 - .02), "cherrywood", .045, grain="x", skip="+z")
    k.block((w - 1.6, .62, .22), (0, -.31, -d / 2 + .75), "cherrywood", .04, grain="x", skip="+y")
    for s_ in (-1, 1):
        k.block((.22, .62, d - 1.6), (s_ * (w / 2 - .8), -.31, 0), "cherrywood", .04, grain="z", skip="+y")
    y = h + .004
    # A checked cloth under the plate, and rings where cups stood.
    for u, v in ((2.1, -2.1),):
        P = [[(u + (a - .5) * 4.4, y + .012 + .010 * math.sin(a * 9 + b * 4), v + (.5 - b) * 3.5) for a in np.linspace(0, 1, 15)] for b in np.linspace(0, 1, 12)]
        k.grid(P, "weave:red", np.asarray(P)[..., [0, 2]])
        for e in np.linspace(-.42, .42, 7):
            k.block((4.4, .006, .10), (u, y + .03, v + e * 3.5), "weave:cream", .001, skip="-y")
            k.block((.10, .006, 3.5), (u + e * 4.4, y + .031, v), "weave:cream", .001, skip="-y")
        tassels(k, (u - 2.2, y, v + 1.75), (u - 2.2, y, v - 1.75), (-1, 0, 0), 15, .2, "weave:cream")
        tassels(k, (u + 2.2, y, v + 1.75), (u + 2.2, y, v - 1.75), (1, 0, 0), 15, .2, "weave:cream")
    for u, v, r in ((-6.8, -2.6, .42), (-3.2, -.4, .38), (6.2, 1.6, .42), (-2.7, -2.9, .4)):
        for q0, q1, a0, a1 in ((r, r + .05, 0, 5.2), (r + .02, r + .045, 5.3, 6.1)):
            t = np.linspace(a0, a1, 24)
            k.grid([np.stack([u + q * np.cos(t), 0 * t + y, v - q * np.sin(t)], 1) for q in (q1, q0)], "cherrywood:seam", np.zeros((2, 24, 2)))
    knife_and_fork(k, 2.1, y + .03, -2.1)
    at = [(k.r.uniform(-w / 2 + .3, w / 2 - .3), h, k.r.uniform(-d / 2 + .3, d / 2 - .3)) for _ in range(120)]
    crumbs(k, at, k.r.uniform(.04, .15, 120), "crust")


def knife_and_fork(k, x, y, z):
    """Flat on the cloth on both sides of the plate."""
    k.block((.30, .05, 1.5), (x + 1.86, y + .03, z - .62), "inox", .02, taper=.8)
    k.block((.24, .09, 1.2), (x + 1.86, y + .045, z + .75), "inox", .04)
    f = x - 1.86
    k.block((.22, .08, 1.5), (f, y + .04, z + .62), "inox", .035)
    k.block((.40, .06, .5), (f, y + .04, z - .36), "inox", .03)
    for q in (-.15, -.05, .05, .15):
        k.block((.055, .05, .72), (f + q, y + .04, z - .92), "inox", .018)


def plate(k, w, h, d, s, i):
    r = w / 2
    k.turned([(r * .56, 0), (r * .60, h * .2), (r * .97, h * .86), (r, h), (r * .97, h), (r * .66, h * .44), (r * .60, h * .32), (0, h * .30)], "enamel:cream", sharp=(3, 4), sides=48)
    for a, b in ((.93, .90), (.86, .85)):
        k.lathe([(r * a, h * (.44 + .56 * (a - .66) / .31) + .008), (r * b, h * (.44 + .56 * (b - .66) / .31) + .008)], "enamel:blue", sides=48)
    crumbs(k, [(q * math.cos(a), h * .32, q * math.sin(a)) for a, q in zip(k.r.uniform(0, TAU, 40), r * .55 * np.sqrt(k.r.random(40)))], k.r.uniform(.05, .18, 40), "crust")
    k.lathe([(.36, 0), (.32, .02), (0, .025)], "sauce", (.3, h * .30, .2), 14, wobble=.12)


def table_leg(k, w, h, d, s, i):
    m, r = "oakwood:pink", w / 2
    k.block((w, h * .26, d), (0, h * .87, 0), m, .05, grain="y")
    p = [(.30, 0), (.34, .10), (.34, .34), (.26, .46), (.36, .62), (.46, .95), (.49, 1.6), (.48, 2.6), (.42, 3.7), (.34, 4.3), (.30, 4.45), (.44, 4.62), (.47, 4.78), (.44, 4.92), (.34, 5.0), (.47, 5.12)]
    q = h * .745 / 5.12
    k.turned([(a * w, b * q) for a, b in p], m, sharp=(2, 3, 9, 10, 13, 14), sides=24)
    k.lathe([(.30 * w, .0), (.31 * w, .05)], "soot", sides=16)


def tub(k, w, h, d, s, i):
    """A blue enamel bread bin with a lid that a rat can walk on."""
    k.block((w - .14, h - .5, d - .14), (0, (h - .5) / 2, 0), "enamel:blue", .28, taper=1.02)
    k.block((w - .02, .16, d - .02), (0, .10, 0), "enamel:blue", .06)
    k.block((w, .46, d), (0, h - .23, 0), "enamel:blue", .14)
    k.block((w + .06, .12, d + .06), (0, h - .46, 0), "enamel:cream", .05)
    for yaw, wide, deep in ((0, w, d), (180, w, d), (90, d, w), (270, d, w)):
        with k.placed((0, 0, 0), yaw):
            z = deep / 2 - .02
            k.block((wide - 1.4, .10, .04), (0, .55, z - .02), "enamel:cream", .015)
            k.block((wide - 1.4, .10, .04), (0, h - 1.0, z - .02), "enamel:cream", .015)
            if yaw in (90, 270):
                k.tube(loop([(-.8, h * .56, z), (-.78, h * .56, z + .3), (-.5, h * .55, z + .36), (.5, h * .55, z + .36), (.78, h * .56, z + .3), (.8, h * .56, z)], 4), .10, "inox:dark", 9)
            else:
                letters(k, "BREAD", 0, h * .40, z, .92)


GLYPHS = dict(B="1e;0,0 0,4;0,4 2,4 2.6,3.4 2.6,2.6 2,2.1 0,2.1;2,2.1 2.8,1.5 2.8,.6 2.1,0 0,0", R=";0,0 0,4;0,4 2,4 2.7,3.4 2.7,2.6 2,2 0,2;1.2,2 2.8,0", E=";2.6,0 0,0 0,4 2.6,4;0,2 2,2", A=";0,0 1.4,4 2.8,0;.55,1.4 2.25,1.4", D=";0,0 0,4;0,4 1.6,4 2.7,3 2.7,1 1.6,0 0,0")


def letters(k, word, x, y, z, high):
    """Painted letters of round strokes, a little proud of what they are painted on."""
    q = high / 4
    step = 3.9 * q
    for i, c in enumerate(word):
        proud = .012  # Each stroke lies a little higher than the last, where they cross.
        for line in GLYPHS[c].split(";")[1:]:
            pts = [tuple(float(v) for v in p.split(",")) for p in line.split()]
            for a, b in zip(pts, pts[1:]):
                p0, p1 = [np.array([x + (i - len(word) / 2) * step + p[0] * q + .4 * q, y + p[1] * q, z + proud]) for p in (a, b)]
                proud += .0015
                e = (p1 - p0) / np.linalg.norm(p1 - p0) * .055
                k.beam(p0 - e, p1 + e, .13, .02, "enamel:cream", .008, up=(0, 0, 1))


# ---------------------------------------------------------------- on the long shelf

def long_shelf(k, w, h, d, s, i):
    n = 3
    for j in range(n):
        k.block((w, h, d / n - .012), (0, h / 2, -d / 2 + (j + .5) * d / n), "oakwood:pink", .03, grain="x")
    k.block((w, .5, .16), (0, -.24, -d / 2 + .22), "oakwood:pink", .04, grain="x", skip="+y")
    for x in np.arange(-w / 2 + 2.2, w / 2 - .5, 5.9):   # Iron brackets, screwed to the wall.
        k.block((.34, 2.2, .12), (x, -1.1, d / 2 - .06), "enamel:night", .04)
        k.block((.34, .12, d - .5), (x, -.05, .2), "enamel:night", .04)
        k.tube(loop([(x, -2.0, d / 2 - .12), (x, -1.4, d / 2 - .5), (x, -.6, d / 2 - 1.2), (x, -.14, d / 2 - 2.0)], 5), .09, "enamel:night", 8)
        for y in (-.55, -1.75):
            with k.placed((x, y, d / 2 - .12), 180):
                screw(k, 0, 0, 0, .09)
    for x in (-10.6, -8.2, -5.0, 2.2, 6.6, 9.0, 12.0):   # Hooks along its edge, some with a cup's worth of nothing on them.
        k.tube(loop([(x, -.2, -d / 2 + .10), (x, -.42, -d / 2 - .02), (x, -.70, -d / 2 + .02), (x, -.74, -d / 2 - .22), (x, -.56, -d / 2 - .28)], 4), .04, "inox:brass", 6)
    crumbs(k, [(k.r.uniform(-w / 2, w / 2), h, k.r.uniform(-d / 2 + .1, d / 2 - .1)) for _ in range(60)], k.r.uniform(.03, .10, 60), "soot")


def books(k, w, h, d, s, i):
    """Cookbooks whose backs look into the room, the last one leaning."""
    import kitchen_prints as prints
    n = 6
    each = w / n
    for j in range(n):
        tall = h * (1, .93, .97, .88, .95, .90)[j]
        x = w / 2 - (j + .5) * each
        c = prints.SPINES[j][0]
        mat = "weave:" + ("oxblood", "navy", "rust", "moss", "brick", "sun")[j]
        back = (0, 0, .02 * k.r.uniform(0, 4))
        k.block((each - .02, tall, .05), (x, tall / 2, -d / 2 + .06 + back[2]), mat, .025)
        for e in (-1, 1):
            k.block((.05, tall, d - .08 - back[2]), (x + e * (each / 2 - .035), tall / 2, .04 + back[2] / 2), mat, .015)
        k.block((each - .1, tall - .12, d - .16), (x, tall / 2, .06), "cardboard:white", .01)
        with k.placed((x, 0, -d / 2 + .03 + back[2]), 180):
            m = each / 2 - .03
            printed(k, "spines", (-m, .04, 0), (m, .04, 0), (m, tall - .04, 0), (-m, tall - .04, 0), (j / 8, 0, (j + 1) / 8, 1))
        del c


def radio(k, w, h, d, s, i):
    with k.placed((0, 0, 0), 180):
        k.block((w, h - .12, d), (0, .12 + (h - .12) / 2, 0), "cherrywood", .16, grain="x")
        z = d / 2 + .006
        printed(k, "radio", (-w / 2 + .14, .26, z), (w / 2 - .14, .26, z), (w / 2 - .14, h - .14, z), (-w / 2 + .14, h - .14, z), (.02, .03, .98, .97))
        for x, r in ((.42, .26), (1.05, .26), (.74, .15)):
            k.turned([(r, 0), (r * .95, .14), (r * .8, .18), (0, .19)], "enamel:cream", sharp=(1,), sides=20, turn=OUT, at=(x, .72 if r > .2 else .42, z))
        for x in (-1.3, 1.3):
            k.block((.3, .14, d - .3), (x, .07, 0), "enamel:night", .04)
        k.tube([(w / 2 - .35, h - .02, -.3), (w / 2 - .75, h + 1.9, -.3)], .035, "inox", 7)
        k.lathe([(0, -.06), (.06, 0), (0, .06)], "inox", (w / 2 - .75, h + 1.92, -.3), 8)


def jug(k, w, h, d, s, i):
    r = w / 2
    k.turned([(r * .6, 0), (r * .66, .06), (r * .95, h * .30), (r * .92, h * .48), (r * .62, h * .72), (r * .60, h * .84), (r * .74, h), (r * .70, h), (r * .55, h * .84), (r * .55, h * .7)], "enamel:cream", sharp=(6, 7), sides=32)
    for y, q in ((h * .24, .915), (h * .52, .885)):
        k.lathe([(r * q, y - .04), (r * (q + .02), y), (r * q, y + .04)], "enamel:blue", sides=32)
    with k.placed((0, 0, 0), 150):
        k.tube(loop([(0, h * .88, r * .62), (0, h * .92, r * 1.05), (0, h * .62, r * 1.28), (0, h * .36, r * .95)], 6), .09, "enamel:cream", 9)
    for j in range(5):                   # Wooden spoons and a whisk.
        a = j * 1.26 + .4
        top = np.array([math.cos(a) * .62, h + 1.25 + .3 * (j % 3), math.sin(a) * .42])
        foot = np.array([-math.cos(a) * .2, h * .3, -math.sin(a) * .2])
        k.tube([foot, top], .055, "oakwood" if j % 2 else "cherrywood", 7)
        with k.placed(top, scale=(1, 1.4, .4)):
            k.lathe([(0, -.24), (.20, -.10), (.22, .08), (.12, .22), (0, .26)], "oakwood" if j % 2 else "cherrywood", sides=12)


# ---------------------------------------------------------------- the sill and the floor

def basil(k, w, h, d, s, i):
    r = w / 2
    k.turned([(r * .66, 0), (r * .88, h * .70), (r, h * .72), (r, h * .96), (r * .92, h), (r * .86, h * .98), (r * .84, h * .86)], "enamel:clay", sharp=(1, 2, 3), sides=28)
    k.lathe([(r * .85, h * .88), (0, h * .93)], "soil", sides=20)
    k.lathe([(r * .7, 0), (r * 1.15, .03), (r * 1.2, .16), (r * 1.14, .17), (r * 1.08, .06)], "enamel:clay", sides=28)
    for j in range(17):                  # Stems with pairs of large round leaves.
        a, lean, tall = k.r.uniform(0, TAU), k.r.uniform(.05, .62), k.r.uniform(.8, 1.9)
        base = np.array([math.cos(a) * r * .5, h * .9, math.sin(a) * r * .5])
        top = base + (math.cos(a) * lean, tall, math.sin(a) * lean)
        k.tube([base, (base + top) / 2 + (0, .06, 0), top], .028, "enamel:leaf", 5)
        for m, t in enumerate(np.linspace(.35, 1.0, 4)):
            p = base + (top - base) * t
            for e in (0, 180):
                leaf(k, p, math.degrees(a) + m * 90 + e, k.r.uniform(.20, .32) * (1.1 - .3 * t), k.r.uniform(8, 40))


def leaf(k, p, yaw, size, up):
    s, t = np.meshgrid(np.linspace(-1, 1, 5), np.linspace(0, 1, 6))
    wide = np.sin(t * math.pi) ** .7 * (1 - .25 * t) * .62
    P = np.stack([s * wide * size, .22 * size * (np.abs(s) * np.sin(t * math.pi)) - .35 * size * t ** 2, t * size * 1.7], -1)
    with k.placed(p, turn=rot_y(yaw) @ rot_x(-up)):
        uv = np.zeros((*P.shape[:2], 2))
        two_sided(k, P, "basil", uv, .004)


def box_tunnel(k, w, h, d, s, i):
    """The walls of a carton that lies on its side: brown card with its waves showing at every edge."""
    long, thin = max(w, d), min(w, d)
    k.block((w, h, d), (0, h / 2, 0), "cardboard", .03, grain="x" if w >= d else "z", wonk=.01)
    if i == 0:                           # Its upper side, with flaps and tape.
        k.block((w - .1, .012, .62), (0, h + .004, 0), "tape", .003, skip="-y")
        printed(k, "grove", (-1.9, h + .012, 1.45), (1.6, h + .012, 1.45), (1.6, h + .012, -.25), (-1.9, h + .012, -.25))
        ripple(k, (w / 2, h / 2, -d / 2 + .05), (w / 2, h / 2, d / 2 - .05), .10)
        ripple(k, (-w / 2, h / 2, -d / 2 + .05), (-w / 2, h / 2, d / 2 - .05), .10)
        for x, a, z0, z1 in ((w / 2, -34, -d / 2 + .1, d / 2 - .1), (-w / 2, 24, -.1, d / 2 - .1)):
            e = 1 if x > 0 else -1
            c = .62
            k.block((c * 2, .09, z1 - z0), (x + e * c * math.cos(math.radians(a)), .08 + c * math.sin(math.radians(a)) * e, (z0 + z1) / 2), "cardboard", .02, turn=rot_z(a), grain="z")
    elif w > d:
        side = 1 if s["at"][2] > 0 else -1
        with k.placed((0, 0, side * (d / 2 + .006)), 0 if side > 0 else 180):
            printed(k, "grove", (-2.2, .3, 0), (1.9, .3, 0), (1.9, 2.3, 0), (-2.2, 2.3, 0))
        for x in (-w / 2, w / 2):
            ripple(k, (x, .06, 0), (x, h - .06, 0), .10)
    else:                                # The torn end.
        for y in np.arange(.1, h, .24):
            k.block((.09, .30, k.r.uniform(.1, .5)), (0, y, d / 2 + .04), "cardboard:edge", .02, turn=rot_x(k.r.uniform(-30, 30)), wonk=.12)
    del long, thin


def ripple(k, a, b, deep):
    """The waves inside card, seen at its edge."""
    a, b = np.array(a, "f8"), np.array(b, "f8")
    way = (b - a) / np.linalg.norm(b - a)
    out = np.array([1.0 if a[0] > 0 else -1.0, 0, 0])
    across = np.cross(out, way)
    n = int(np.linalg.norm(b - a) / .10)
    pts = [a + (b - a) * j / n + across * (deep * .42 if j % 2 else -deep * .42) + out * .004 for j in range(n + 1)]
    for p, q in zip(pts, pts[1:]):
        k.beam(p, q, .016, .012, "soot", .002, up=out)


def chair_seat(k, w, h, d, s, i):
    k.block((w, h * .55, d), (0, h * .28, 0), "oakwood", .08, grain="x")
    n = 11                               # A seat of woven straw.
    for j in range(n):
        for a in range(n):
            u, v = -w / 2 + .32 + (j + .5) * (w - .64) / n, -d / 2 + .32 + (a + .5) * (d - .64) / n
            along = (j + a) % 2
            q = (w - .64) / n
            k.block((q * 1.04 if along else q * .92, .10, q * .92 if along else q * 1.04), (u, h * .80 + (.02 if along else 0), v), "straw", .045, skip="-y", grain="x" if along else "z")
    frame_pts = [(-w / 2 + .17, -d / 2 + .17), (w / 2 - .17, -d / 2 + .17), (w / 2 - .17, d / 2 - .17), (-w / 2 + .17, d / 2 - .17)]
    for a, b in zip(frame_pts, frame_pts[1:] + frame_pts[:1]):
        k.beam((a[0], h * .72, a[1]), (b[0], h * .72, b[1]), .34, h * .55, "oakwood", .10)
    for z in (-d / 2 + .3, d / 2 - .3):  # Rungs between the legs.
        for y in (-2.9, -1.6):
            k.tube([(-w / 2 + .3, y, z), (0, y, z), (w / 2 - .3, y, z)], .13, "oakwood", 10, radii=(.8, 1.2, .8))
    for x in (-w / 2 + .3, w / 2 - .3):
        k.tube([(x, -2.3, -d / 2 + .3), (x, -2.3, 0), (x, -2.3, d / 2 - .3)], .13, "oakwood", 10, radii=(.8, 1.2, .8))


def chair_leg(k, w, h, d, s, i):
    if h > 5:
        k.block((w, h - .1, d), (0, (h - .1) / 2, 0), "oakwood", .10, grain="y")
        k.lathe([(.22, h - .14), (.16, h - .02), (.27, h + .10), (.24, h + .3), (0, h + .4)], "oakwood", sides=16)
    else:
        k.turned([(w * .36, 0), (w * .44, .12), (w * .47, .9), (w * .36, 1.02), (w * .5, 1.14), (w * .5, h)], "oakwood", sharp=(2, 3, 4), sides=18)
    k.lathe([(w * .34, 0), (w * .36, .05)], "soot", sides=12)


def chair_back(k, w, h, d, s, i):
    """Three broad boards, each a little bowed."""
    n = 3
    for j in range(n):
        y, t = (j + .5) * h / n, h / n - .05
        k.block((w, t, d * .8), (0, y, 0), "oakwood", .10, grain="x")
        raised_heart = j == 1
        if raised_heart:
            for sgn in (-1, 1):
                with k.placed((0, y, sgn * d * .41), 0 if sgn > 0 else 180):
                    a = np.linspace(0, TAU, 25)
                    P = np.stack([.022 * 16 * np.sin(a) ** 3, .022 * (13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a)), 0 * a + .012], 1)
                    k.mesh.put("enamel:red", np.concatenate([[(0, 0, .012)], P]), np.tile((0, 0, 1), (26, 1)), np.zeros((26, 2)), [[0, m + 1, m] for m in range(1, 25)])


def mousetrap(k, w, h, d, s, i):
    base = .16
    k.block((w, base, d), (0, base / 2, 0), "oakwood:raw", .03, grain="x")
    y = base + .004
    printed(k, "trap", (-w * .46, y, d * .34), (w * .06, y, d * .34), (w * .06, y, -d * .34), (-w * .46, y, -d * .34))
    for z in np.linspace(-.42, .42, 18):   # The spring.
        a = np.linspace(0, TAU, 9)
        k.tube([(w * .12 + .07 * math.cos(q), y + .08 + .07 * math.sin(q), z + q * .006) for q in a], .016, "inox", 4)
    k.tube(loop([(w * .12, y + .06, -.62), (w * .47, y + .06, -.62), (w * .47, y + .06, .62), (w * .12, y + .06, .62)], 2), .035, "inox:copper", 6)
    k.tube([(w * .12, y + .08, -.66), (w * .12, y + .08, .66)], .03, "inox", 6)
    k.block((.5, .035, .42), (-w * .16, y + .05, 0), "inox:brass", .01)
    k.block((.34, .14, .30), (-w * .16, y + .13, 0), "butter", .04, wonk=.12)
    k.tube([(-w * .44, y + .05, .1), (w * .10, y + .11, .1)], .02, "inox", 5)


def cat_bowl(k, w, h, d, s, i):
    """Mr Whiskers is out."""
    r = w / 2
    out = lambda y: r * (.985 - .17 * y / h)
    k.turned([(r * .98, 0), (r, .05), (out(.05), .06), (out(h - .06), h - .06), (r * .80, h), (r * .76, h - .02), (r * .66, h * .36), (0, h * .32)], "enamel:blue", sharp=(1, 2, 3, 5), sides=44)
    wrap(k, "bowl", lambda y: out(y) + .008, h * .10, h * .88, sides=44)
    r2 = r * .66
    n = 120
    at = [(q * math.cos(a), h * .34 + .16 * (1 - (q / r2) ** 2), q * math.sin(a)) for a, q in zip(k.r.uniform(0, TAU, n), r2 * np.sqrt(k.r.random(n)))]
    k.lathe([(r2 * 1.02, h * .36), (r2 * .5, h * .50), (0, h * .54)], "soil", sides=20)
    crumbs(k, at, k.r.uniform(.16, .26, n), "crust", 2, .8)
    crumbs(k, [(1.5 * r * math.cos(a), 0, 1.5 * r * math.sin(a)) for a in k.r.uniform(0, TAU, 8)], .2, "crust", 2)


def bottle_crate(k, w, h, d, s, i):
    """Six bottles of lemonade with wired stoppers in a wooden crate."""
    box = h * .52
    for y in (.0, .36, .72):
        for z in (-d / 2 + .06, d / 2 - .06):
            k.block((w, .32, .12), (0, y + .18, z), "oakwood:raw", .03, grain="x")
        for x in (-w / 2 + .06, w / 2 - .06):
            k.block((.12, .32, d - .2), (x, y + .18, 0), "oakwood:raw", .03, grain="z")
    for x in (-1, 1):
        for z in (-1, 1):
            k.block((.2, box, .2), (x * (w / 2 - .2), box / 2, z * (d / 2 - .2)), "oakwood:raw", .03, grain="y")
    k.block((w - .1, .1, d - .1), (0, .06, 0), "oakwood:raw", .02)
    k.block((w - .3, .7, d - .3), (0, .45, 0), "soot", .02, skip="-y")   # Shade between the bottles.
    for a in range(2):
        for b in range(3):
            r = .58
            with k.placed(((a - .5) * (w - .42) / 2, .1, (b - 1) * (d - .42) / 3)):
                mat = ("enamel:leaf", "enamel:ember", "enamel:leaf")[(a + b) % 3]
                H = h - .1
                k.lathe([(r * .9, 0), (r, .08), (r, H * .50), (r * .82, H * .62), (r * .40, H * .74), (r * .32, H * .88), (r * .40, H * .90), (r * .40, H * .94)], mat, sides=20)
                k.lathe([(r * .36, H * .93), (r * .40, H * .97), (r * .2, H), (0, H)], "enamel:cream", sides=14)
                k.tube(loop([(-r * .42, H * .84, 0), (-r * .50, H * .95, 0), (0, H * 1.01, 0), (r * .50, H * .95, 0), (r * .42, H * .84, 0)], 3), .025, "inox", 5)
                wrap(k, "gingham", r + .006, H * .30, H * .48, sides=20)


def newspapers(k, w, h, d, s, i):
    n = 9
    y = 0
    for j in range(n):
        t = h / n
        q = k.r.uniform(-.06, .06, 2)
        turn = rot_y(k.r.uniform(-3, 3))
        k.block((w - .16, t - .012, d - .16), (q[0], y + t / 2, q[1]), "newsprint", .06, turn=turn, grain="x")
        k.block((w - .15, .012, d - .30), (q[0], y + t * .5, q[1]), "cardboard:edge", .004, turn=turn)
        y += t
    m = np.array([(-w / 2 + .1, h + .006, d / 2 - .1), (w / 2 - .1, h + .006, d / 2 - .1), (w / 2 - .1, h + .006, -d / 2 + .1), (-w / 2 + .1, h + .006, -d / 2 + .1)]) @ turn.T
    printed(k, "news", *m)
    for z in (-.7, .7):                  # String round the pile.
        k.tube([(-w / 2 - .01, 0, z), (-w / 2 - .01, h + .02, z), (w / 2 + .01, h + .02, z), (w / 2 + .01, 0, z)], .035, "linen", 6)
    k.tube([(0, h + .03, -d / 2 - .01), (0, h + .03, d / 2 + .01), (0, 0, d / 2 + .02)], .035, "linen", 6)


def slipper(k, w, h, d, s, i):
    """A red velvet slipper. One has been gnawed at."""
    m = 20
    t = np.linspace(0, 1, m)
    half = w / 2 * (.80 + .20 * np.sin(np.clip((t - .30) * 2.2, 0, 1) * math.pi)) * np.clip(np.minimum(t, 1 - t) * 7, 0, 1) ** .42 * (1 - .10 * np.exp(-((t - .42) / .14) ** 2))
    z = (t - .5) * d
    for y0, y1, grow, mat in ((0, .16, 1.0, "soot"), (.15, .30, .985, "straw")):   # The sole, and the braid round it.
        rows = [np.concatenate([np.stack([half * grow, 0 * t + y, z], 1), np.stack([-half[::-1] * grow, 0 * t + y, z[::-1]], 1), [(half[0] * grow, y, z[0])]]) for y in (y0, y1)]
        k.grid(rows[::-1], mat, np.zeros((2, 2 * m + 1, 2)) + np.linspace(0, 4, 2 * m + 1)[None, :, None], closed_u=True)
    k.grid([np.stack([half * e * .985, 0 * t + .26, z], 1) for e in (-1, 1)], "weave:cream", np.stack(np.meshgrid(z, [0, w]), -1), flip=False)
    a = np.linspace(0, math.pi, 13)      # The upper covers the front half.
    front = np.linspace(.46, 1, 13)
    P = []
    for q in front:
        hw = np.interp(q, t, half) * .97
        top = (h - .26) * math.sin(min((1 - q) * 3.4, 1) * math.pi / 2) ** .7 * (1 - .05 * math.sin(q * 20))
        P.append([(hw * math.cos(b), .26 + top * math.sin(b) ** .75, (q - .5) * d + .28 * (q < .5) * math.sin(b)) for b in a])
    P = np.array(P)
    uv = np.stack(np.meshgrid(np.linspace(0, 2.6, 13), np.linspace(0, 2.2, 13)), -1)
    k.grid(P, "weave:velvet", uv)
    k.grid(P * (.95, .96, 1) + (0, .005, 0), "weave:cream", uv, flip=True)
    k.tube(P[0], .07, "weave:sun", 7)
    k.grid([[(half[j] * e * (1 - .0 * q), .26 + q * .30, z[j]) for j in range(0, 10)] for e in (1,) for q in (0, 1)], "weave:velvet", np.zeros((2, 10, 2)))
    k.grid([[(-half[j], .26 + q * .30, z[j]) for j in range(0, 10)] for q in (0, 1)], "weave:velvet", np.zeros((2, 10, 2)), flip=True)
    k.grid([[(half[j] * .97, .26 + q * .30, z[j] + .02) for j in range(0, 10)] for q in (0, 1)], "weave:cream", np.zeros((2, 10, 2)), flip=True)
    k.grid([[(-half[j] * .97, .26 + q * .30, z[j] + .02) for j in range(0, 10)] for q in (0, 1)], "weave:cream", np.zeros((2, 10, 2)))
    for j in range(26):                  # A pompom.
        b, c = k.r.uniform(0, TAU), k.r.uniform(.1, 1.4)
        p = np.array([0, h - .04, d * .20])
        k.tube([p, p + .34 * np.array([math.cos(b) * math.sin(c), math.cos(c) * .8, math.sin(b) * math.sin(c)])], .05, "weave:sun", 4, radii=(1, .6))


def fallen_tin(k, w, h, d, s, i):
    """An empty tin of paint with its lid bent up, for a lookout."""
    r = w / 2
    k.lathe([(r * .95, 0), (r, .04), (r, .14), (r * .97, .18), (r * .97, h - .2), (r, h - .14), (r, h - .03), (r * .97, h)], "enamel:chilli", sides=36)
    k.lathe([(r * .97, h), (r * .84, h - .02), (r * .84, h - .10), (r * .80, h - .55)], "inox", sides=36)
    k.lathe([(r * .82, h - .5), (r * .4, h - .53), (0, h - .54)], "enamel:cream", sides=30)
    for y in (.5, h - .5):
        k.lathe([(r * .975, y - .05), (r * .995, y), (r * .975, y + .05)], "enamel:cream", sides=36)
    k.block((1.1, .8, .03), (0, h * .5, r * .975), "cardboard:white", .01)
    k.block((.8, .42, .012), (0, h * .5, r * .975 + .02), "enamel:chilli", .004)
    k.tube(loop([(-r, h - .3, 0), (-r - .10, h * .62, .2), (-r * .7, h * .30, r * .86), (0, h * .16, r + .16), (r * .7, h * .30, r * .86), (r + .10, h * .62, .2), (r, h - .3, 0)], 6), .035, "inox", 6)
    for q in (-.6, .2, .9):              # Paint that ran over the edge.
        a = -math.pi / 2 + q
        long = .5 + .3 * math.sin(q * 5)
        k.tube([(r * .985 * math.cos(a), h - .04, -r * .985 * math.sin(a)), (r * .985 * math.cos(a), h - long, -r * .985 * math.sin(a))], .08, "enamel:cream", 7, radii=(1.2, 1))


def mat(k, w, h, d, s, i):
    P = np.array([[(x, h * .55 + .035 * math.sin(x * 1.3 + z * .6) * math.cos(z * 1.1) + .02, z) for x in np.linspace(-w / 2, w / 2, 41)] for z in np.linspace(d / 2, -d / 2, 17)])
    P[:, 0, 1] = P[:, -1, 1] = P[0, :, 1] = P[-1, :, 1] = .03
    uv = P[..., [0, 2]]
    k.grid(P, "weave:blue", uv)
    for x in (-w / 2 + .5, -w / 2 + .9, w / 2 - .5, w / 2 - .9):
        j = int(round((x + w / 2) / w * 40))
        q = P[:, j:j + 2] + (0, .010, 0)
        k.grid(q, "weave:cream", q[..., [0, 2]])
    for x in np.linspace(-w / 2 + 2, w / 2 - 2, 5):   # Diamonds in its middle.
        j = int(round((x + w / 2) / w * 40))
        y = P[8, j, 1] + .014
        k.face([(x, y, .62), (x + .62, y, 0), (x, y, -.62), (x - .62, y, 0)], "weave:sun", normal=(0, 1, 0))
        k.face([(x, y + .006, .34), (x + .34, y + .006, 0), (x, y + .006, -.34), (x - .34, y + .006, 0)], "weave:red", normal=(0, 1, 0))
    tassels(k, (-w / 2, .03, d / 2 - .05), (-w / 2, .03, -d / 2 + .05), (-1, 0, 0), 30, .34, "weave:cream")
    tassels(k, (w / 2, .03, d / 2 - .05), (w / 2, .03, -d / 2 + .05), (1, 0, 0), 30, .34, "weave:cream")


def nest_bed(k, w, h, d, s, i):
    """The tray of a matchbox, a mattress of cotton and a scrap for a blanket."""
    k.block((w, h * .5, d), (0, h * .25, 0), "cardboard", .03, skip="-y")
    with k.placed((-w / 2 - .006, 0, 0), 270):
        printed(k, "matches", (-d / 2 + .04, .02, 0), (d / 2 - .04, .02, 0), (d / 2 - .04, h * .48, 0), (-d / 2 + .04, h * .48, 0), (0, .2, 1, .8))
    k.block((w - .08, h * .30, d - .1), (0, h * .58, 0), "linen", .13)
    k.block((w - .2, .16, .32), (0, h * .80, d / 2 - .26), "linen", .08)
    P = [[(x, h * .75 + .03 * math.sin(x * 14) * math.cos(z * 5) - .22 * (abs(x) > w * .47), z) for x in np.linspace(-w / 2 - .01, w / 2 + .01, 11)] for z in np.linspace(d * .16, -d / 2 - .01, 9)]
    k.grid(P, "weave:red", np.asarray(P)[..., [0, 2]])


def stud(k, w, h, d, s, i):
    k.block((w, h, d), (0, h / 2, 0), "oakwood:raw", .04, grain="y", wonk=.01)


def stud_wall(k, w, h, d, s, i):
    """Rough boards between the two flights of the back stairs."""
    n = 6
    for j in range(n):
        k.block((w, h, d / n - .02), (0, h / 2, -d / 2 + (j + .5) * d / n), "oakwood:raw", .04, grain="y", wonk=.02)


def rim(k, w, h, d, s, i):
    k.block((w, h, d), (0, h / 2, 0), "enamel:cream", .08)


MAKERS = {"peas": peas, "melon": melon, "cake": cake, "cheese": butter, "ice": ice, "cleaner": cleaner, "pot": pot, "bowls": bowls, "kettle": kettle, "toaster": toaster, "loaf": loaf,
          "crate": crate, "tin": tin, "packet": packet, "jar": jar, "table top": table_top, "table leg": table_leg, "plate": plate, "tub": tub, "long shelf": long_shelf, "books": books, "radio": radio, "jug": jug,
          "basil": basil, "box tunnel": box_tunnel, "chair seat": chair_seat, "chair leg": chair_leg, "chair back": chair_back, "mousetrap": mousetrap, "cat bowl": cat_bowl, "bottle crate": bottle_crate,
          "newspapers": newspapers, "slipper": slipper, "fallen tin": fallen_tin, "mat": mat, "nest bed": nest_bed, "stud": stud, "stud wall": stud_wall, "enamel:white": rim}
