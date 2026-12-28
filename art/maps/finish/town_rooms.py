"""What hangs on the walls and from the beams of Redrock Gulch. None of it can be stood on, and none looks like an object of the round."""
import math

import numpy as np

import parts as P
from attic import dial
from builder import FACE
from gulch import CEIL, FL, LOW, SLAB, TOP, UP
from house import knob, tools
from mesh import rot_x, rot_y, rot_z

TAU = 2 * math.pi
FLAT = np.array([[1, 0, 0], [0, 1, 0]])


def dress(f):
    count = 0

    def on(at, face, make, *a, **more):
        nonlocal count
        count += 1
        k = f.maker(f"on the wall {count}")
        with k.placed(at, FACE[face]):
            make(k, *a, **more)

    def hung(x, y, z, make, *a, yaw=0, **more):
        nonlocal count
        count += 1
        k = f.maker(f"hung {count}")
        with k.placed((x, y, z), yaw):
            make(k, *a, **more)

    eye = FL + 1.75
    # The saloon: horns over the bar, paintings, and candles on an old wheel.
    on((-24.69, 2.72, -.8), "+x", horns, .85)
    on((-20.8, 2.25, -4.19), "+z", painting, 1.3, .75, 0)
    on((-16.31, eye, 4.0), "-x", painting, .6, .8, 1)
    on((-21.9, eye + .2, 4.69), "-z", painting, .9, .6, 2)
    hung(-20.4, CEIL, 1.0, candle_wheel, .72, .62)
    hung(-21.2, CEIL, -2.6, candle_wheel, .60, .62)
    on((-24.69, UP + 1.6, -2.0), "+x", painting, .8, .55, 3)
    on((-24.69, UP + 1.6, 2.6), "+x", horns, .6)
    on((-19.3, UP + 1.55, -4.19), "+z", painting, .7, .5, 1)
    on((-16.31, UP + 1.6, .1), "-x", looking_glass, .5, .7)
    # The barber.
    on((-18.4, eye, -10.19), "+z", towels, 1.5)
    on((-22.2, eye, -4.81), "-z", towels, 1.3)
    on((-24.69, eye, -9.4), "+x", painting, .6, .45, 2)
    # The undertaker, a careful craftsman.
    on((-19.4, eye - .05, -18.19), "+z", tools)
    on((-24.69, eye + .75, -14.2), "+x", painting, .6, .45, 3)
    on((-16.31, eye, -13.4), "-x", clock)
    on((-24.69, UP + 1.6, -15.2), "+x", painting, .7, .5, 0)
    on((-18.0, UP + 1.65, -18.19), "+z", looking_glass, .5, .7)
    # The sheriff.
    on((-17.31, eye + .35, 13.3), "-x", star, .30)
    on((-20.4, eye, 16.69), "-z", key_hooks)
    on((-20.2, eye, 9.31), "+z", land_map, 1.1, .8)
    on((-17.31, eye, 9.9), "-x", clock)
    # The bank.
    on((-8.6, eye + .15, 21.19), "-z", painting, 1.5, .8, 0)
    on((-12.69, eye + .1, 16.6), "+x", clock)
    on((-4.31, eye, 15.6), "-x", painting, .8, .6, 3)
    on((-11.2, eye, 21.19), "-z", land_map, .9, .65)
    # The assay office and the log house over it.
    on((-3.69, eye, 15.6), "+x", land_map, 1.3, .9)
    on((4.69, eye, 19.2), "-x", crossed_picks)
    on((4.69, eye, 15.2), "-x", painting, .7, .5, 2)
    on((-3.69, UP + 1.6, 18.6), "+x", horns, .7)
    on((4.69, UP + 1.6, 18.6), "-x", crossed_picks)
    on((-2.4, UP + 1.6, 21.19), "-z", painting, .8, .55, 1)
    # The grocer and the store: what is for sale hangs from the beams.
    for i, (x, z) in enumerate(((10.4, 17.0), (11.6, 17.0), (12.8, 17.0), (14.0, 17.0), (10.9, 19.4), (13.6, 19.4))):
        hung(x, CEIL - .02, z, (ham, onions, pan, ham, onions, pan)[i], yaw=i * 50)
    on((7.31, eye, 16.2), "+x", painting, .7, .5, 2)
    on((16.69, eye + .1, 19.8), "-x", clock)
    on((7.31, UP + 1.6, 18.9), "+x", coil)
    for i, (x, z) in enumerate(((15.9, -1.6), (17.2, -2.6), (18.3, -2.5), (16.0, .9), (18.9, .9))):
        hung(x, 2.73, z, (coil_down, pan, bucket_chain, ham, pan)[i], yaw=i * 40)
    on((15.11, eye - .1, -.4), "+x", long_tools)
    on((15.11, eye - .1, 1.3), "+x", coil)
    # The stable, the barn and their lofts.
    on((-5.69, 1.75, -4.9), "+x", harness)
    on((3.69, 1.75, .2), "-x", harness)
    on((-2.6, 1.7, 2.69), "-z", long_tools)
    on((-5.69, 1.75, 2.1), "+x", coil)
    on((3.69, UP + 1.6, .8), "-x", coil)
    on((-5.69, UP + 1.6, -.6), "+x", harness)
    hung(-2.6, CEIL - .05, -.6, pulley, 1.0)
    on((-1.0, 1.8, -21.69), "+z", long_tools)
    on((1.4, 1.75, -21.69), "+z", tools)
    on((2.69, 1.8, -17.6), "-x", harness)
    on((-5.69, 1.8, -21.0), "+x", coil)
    hung(-1.2, 6.2, -20.6, pulley, 2.2)
    # The dark house, where every clock has stopped.
    on((-2.5, eye + .35, -12.55), "+z", painting, .9, .65, 4)
    on((-5.69, eye, -8.6), "+x", clock)
    on((.69, eye, -12.0), "-x", looking_glass, .55, .85)
    on((-1.0, UP + 1.6, -12.69), "+z", painting, .8, .6, 4)
    on((-5.69, UP + 1.6, -12.0), "+x", horns, .6)
    # The hotel.
    on((5.81, eye, -.2), "+x", pigeonholes, 2.2, .95)
    on((5.81, eye + .75, -2.5), "+x", clock)
    on((10.6, eye, -5.69), "+z", painting, 1.2, .75, 0)
    on((12.69, eye, 1.6), "-x", painting, .7, .9, 1)
    hung(9.1, CEIL, -2.8, candle_wheel, .62, .62)
    for (x, y, z, face, i) in ((5.81, UP + 1.6, -4.0, "+x", 2), (5.81, UP + 1.6, 1.0, "+x", 3), (9.69, UP + 1.6, -2.4, "+x", 0), (12.69, UP + 1.6, .6, "-x", 1)):
        on((x, y, z), face, painting, .7, .5, i)
    on((9.29, UP + 1.6, -1.6), "-x", looking_glass, .5, .7)
    # Shelves with what each house needs.
    for (x, y, z), face, w, rows, stock in (
            ((19.69, 1.45, .2), "-x", 3.3, 3, "tins"), ((16.4, 1.45, -4.19), "+z", 2.2, 3, "tins"), ((8.75, 1.45, 21.19), "-z", 2.2, 3, "tins"), ((16.69, 1.45, 15.45), "-x", 1.9, 3, "jars"),
            ((7.31, 1.45, 20.1), "+x", 1.8, 3, "tins"), ((-3.69, 1.55, 17.6), "+x", 1.7, 2, "ore"), ((-17.7, 1.55, -12.61), "-z", 2.3, 2, "jars"), ((12.69, 1.55, -2.95), "-x", 2.2, 2, "books"),
            ((-4.0, 1.45, -8.31), "-z", 2.6, 3, "books"), ((-24.69, 1.60, -6.3), "+x", 1.9, 2, "jars"), ((10.2, UP + 1.3, 21.19), "-z", 3.2, 2, "tins"), ((2.6, UP + 1.45, 21.19), "-z", 1.8, 2, "books"),
            ((-19.6, UP + 1.5, -12.61), "-z", 1.6, 2, "books"), ((-3.9, UP + 1.45, -8.31), "-z", 1.8, 2, "books")):
        on((x, y, z), face, shelves, w, rows, stock)
    on((-24.69, 1.75, 11.2), "+x", tally, 23)
    on((-24.69, 1.70, 15.0), "+x", tally, 11)
    # Below the ground: gold that nobody has found yet, and what the miners left.
    k = f.maker("gold in the rock")
    r = k.r
    for face, x, z, long in (("+z", 11.6, -20.5, 3.2), ("+z", 16.8, -20.5, 3.6), ("+x", 9.2, -17.4, 3.0), ("-z", 14.2, -13.0, 4.0), ("+z", 1.0, 8.0, 3.6), ("-z", -18.2, 16.3, 3.0), ("+x", -23.4, 11.0, 3.4), ("-x", 9.0, 5.4, 2.6)):
        with k.placed((x, LOW + 1.3, z), FACE[face]):
            vein(k, long)
    on((12.4, LOW + 1.5, -20.48), "+z", crossed_picks)
    on((18.3, LOW + 1.45, -13.02), "-z", crossed_picks)
    on((9.22, LOW + 1.35, -14.2), "+x", coil)
    on((-20.3, LOW + 1.55, 4.68), "-z", coil)
    on((-12.58, LOW + 1.55, 16.9), "+x", star, .22)
    outside(f)


# ---------------------------------------------------------------- on a wall: the origin is on the wall, at eye height, and the room lies towards +Z


def frame(k, w, h, mat="gold", wide=.055):
    for s in (-1, 1):
        k.block((wide, h + wide * 2, .045), (s * (w / 2 + wide / 2), 0, .022), mat, .014, skip="-z", grain="y")
        k.block((w, wide, .045), (0, s * (h / 2 + wide / 2), .022), mat, .014, skip="-z", grain="x")


def painting(k, w, h, which):
    """Five that we painted: red cliffs at noon, a steamboat, a white horse on a hill, a train, and a house with one lit window."""
    q = lambda pts, mat, z: k.face([(x * w / 2, y * h / 2, z) for x, y in pts], mat, normal=(0, 0, 1))
    box = lambda x0, y0, x1, y1, mat, z: q([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], mat, z)
    sky = ("sun", "sage", "cobalt", "honey", "black")[which]
    box(-1, -1, 1, 1, sky, .010)
    disc = lambda x, y, r, mat, z: k.face([(x * w / 2 + math.cos(a) * r, y * h / 2 + math.sin(a) * r, z) for a in np.linspace(0, TAU, 19)[:-1]], mat, normal=(0, 0, 1))
    if which == 0:
        disc(.45, .45, h * .13, "paper", .012)
        q([(-1, -.35), (-.35, -.35), (-.42, .35), (-.80, .42), (-1, .30)], "red", .014)
        q([(.10, -.35), (.85, -.35), (.72, .15), (.22, .20)], "cherry", .014)
        box(-1, -1, 1, -.33, "honey", .016)
        q([(-.2, -1), (.05, -1), (.02, -.34), (-.02, -.34)], "sun", .018)
    elif which == 1:
        box(-1, -1, 1, -.30, "blue", .014)
        q([(-.70, -.42), (.62, -.42), (.75, -.16), (-.75, -.16)], "cherry", .016)
        box(-.55, -.16, .45, .12, "linen", .016)
        for x in (-.32, -.10):
            box(x, .12, x + .10, .62, "black", .016)
        disc(.52, -.22, h * .19, "red", .018)
        disc(-.16, .76, h * .08, "paper", .013), disc(.04, .84, h * .06, "paper", .013)
    elif which == 2:
        q([(-1, -1), (1, -1), (1, -.10), (.4, .05), (-.3, -.25), (-1, -.45)], "leaf", .014)
        q([(-.30, .02), (.26, .02), (.34, .30), (.50, .52), (.40, .64), (.24, .50), (.10, .28), (-.26, .28)], "linen", .016)
        for x in (-.27, -.16, .14, .22):
            box(x, -.32, x + .06, .04, "linen", .016)
    elif which == 3:
        box(-1, -1, 1, -.35, "olive", .014)
        box(-.75, -.30, .10, .10, "black", .016), box(-.75, .10, -.38, .46, "red", .016), box(-.05, .10, .06, .46, "black", .016)
        for x in (-.60, -.32, -.04):
            disc(x, -.36, h * .10, "red", .018)
        for i in range(3):
            disc(.12 + .24 * i, .58 + .08 * i, h * (.08 + .025 * i), "paper", .013)
    else:
        disc(-.5, .5, h * .10, "linen", .012)
        q([(-1, -1), (1, -1), (1, -.45), (0, -.30), (-1, -.5)], "hewn", .014)
        box(-.05, -.42, .45, .20, "timber", .016), q([(-.12, .18), (.52, .18), (.20, .55)], "tar", .017)
        box(.12, -.10, .24, .08, "sun", .019)
    frame(k, w, h)


def looking_glass(k, w, h):
    k.quad((-w / 2, -h / 2, .015), (w / 2, -h / 2, .015), (w / 2, h / 2, .015), (-w / 2, h / 2, .015), "mirror")
    frame(k, w, h, "hewn", .06)


def land_map(k, w, h):
    """The gulch and what lies round it, with a red cross that means something."""
    k.block((w, h, .012), (0, 0, .008), "paper", .003, skip="-z", grain="x")
    frame(k, w, h, "hewn", .045)
    r = k.r
    for i in range(4):
        x = np.linspace(-w * .45, w * .45, 24)
        y = h * (-.3 + .2 * i) + h * .06 * np.sin(x * 6 / w + i * 2) + h * .03 * np.sin(x * 19 / w + i)
        k.tube(np.stack([x, y, 0 * x + .016], 1), .0035, "cobalt" if i == 1 else "hewn", 4)
    for _ in range(5):
        x, y = r.uniform(-.38, .38) * w, r.uniform(-.3, .35) * h
        k.face([(x - .04, y, .017), (x + .04, y, .017), (x + .015, y + .05, .017), (x - .015, y + .05, .017)], "red", normal=(0, 0, 1))
    for s in (-1, 1):
        k.beam((w * .22 - .04, h * .1 - .04 * s, .018), (w * .22 + .04, h * .1 + .04 * s, .018), .006, .014, "cherry", .002)


def shelves(k, w, rows, stock):
    """Boards on iron brackets, too narrow to stand on. What is on them is far smaller than an object of the round."""
    deep, step = .22, .40
    for j in range(rows):
        y = j * step
        k.block((w, .03, deep), (0, y - .015, deep / 2), "honey", .011, grain="x")
        for x in np.linspace(-w / 2 + .18, w / 2 - .18, max(2, round(w / 1.1))):
            k.block((.03, .15, .02), (x, y - .10, .012), "iron", 0)
            k.beam((x, y - .16, .02), (x, y - .035, deep - .04), .02, .02, "iron", 0)
        x = -w / 2 + .05
        while x < w / 2 - .12:
            x += STOCK[stock](k, x, y, deep / 2 + .01, step - .07) + .006


def tin(k, x, y, z, most):
    a = k.r.uniform(.10, .19)
    if k.r.random() < .12:
        return a
    for i in range(k.r.integers(1, 3)):                                  # One or two on top of each other.
        t = k.r.uniform(.10, .16)
        if k.r.random() < .5:
            k.block((a * .94, t, .15), (x + a / 2, y + t / 2, z), PAINTS[k.r.integers(0, 7)], .010, rot_y(k.r.uniform(-7, 7)), skip="-y")
        else:
            k.lathe([(a * .42, 0), (a * .42, t), (0, t)], ("copper", "cherry", "sage", "bronze", "red", "sun")[k.r.integers(0, 6)], (x + a / 2, y, z), 12)
        y += t + .001
    return a


def jar(k, x, y, z, most):
    a = k.r.uniform(.09, .14)
    t, r = min(most, k.r.uniform(.12, .22)), a * .44
    k.lathe([(r, 0), (r, t * .72), (r * .72, t * .82), (r * .72, t * .86)], ("teal", "olive", "copper", "cobalt", "paper", "cherry")[k.r.integers(0, 6)], (x + a / 2, y, z), 12)
    k.lathe([(r * .80, t * .86), (r * .80, t), (0, t)], "honey", (x + a / 2, y, z), 10)
    return a


def book(k, x, y, z, most):
    a, t = k.r.uniform(.028, .06), k.r.uniform(.20, .30)
    if k.r.random() < .07:
        return .12
    k.block((a, t, .16), (x + a / 2, y + t / 2, z), ("cherry", "leaf", "cobalt", "hewn", "olive")[k.r.integers(0, 5)], .011, skip="-y-z", grain="y")
    return a


def stone(k, x, y, z, most):
    a = k.r.uniform(.12, .20)
    k.block((a * .8, a * .62, a * .7), (x + a / 2, y + a * .29, z), ("redrock", "stone")[k.r.integers(0, 2)], a * .22, rot_y(k.r.uniform(0, 90)), wonk=.12)
    return a


PAINTS = ("red", "sun", "teal", "paper", "leaf", "cobalt", "honey")
STOCK = dict(tins=tin, jars=jar, books=book, ore=stone)


def tally(k, days):
    """How long somebody has sat here, scratched into the boards."""
    for i in range(days):
        row, x = divmod(i, 15)
        if i % 5 == 4:
            k.beam((x * .055 - .62, -row * .22 - .02, .006), (x * .055 - .36, -row * .22 + .11, .006), .012, .004, "linen", 0)
        else:
            k.block((.011, .13 + k.r.uniform(-.02, .02), .004), (x * .055 - .40, -row * .22 + .045, .005), "linen", 0, rot_z(k.r.uniform(-7, 7)))


def horns(k, w):
    """A longhorn's horns on a shield of oak."""
    k.lathe([(.15, 0), (.17, .012), (.14, .035), (0, .04)], "honey", sides=18, turn=rot_x(90))
    k.block((.20, .11, .10), (0, .02, .07), "velvet", .035)
    for s in (-1, 1):
        t = np.linspace(0, 1, 9)
        k.tube(np.stack([s * (.08 + (w - .08) * np.sin(t * 1.35) / math.sin(1.35)), .03 - .07 * np.sin(t * math.pi) + .34 * t ** 3, .08 + .10 * np.sin(t * math.pi)], 1), .042, "linen", 9, radii=1.05 - .92 * t)


def star(k, r):
    """The sheriff's, as large as a plate."""
    a = np.radians(90 + 36 * np.arange(10))
    p = [(math.cos(q) * r * (1 if i % 2 == 0 else .48), math.sin(q) * r * (1 if i % 2 == 0 else .48)) for i, q in enumerate(a)]
    for i in range(10):
        (x0, y0), (x1, y1) = p[i], p[(i + 1) % 10]
        k.face([(0, 0, .07), (x0, y0, .018), (x1, y1, .018)], "gold", normal=np.array([(x0 + x1) * 1.2, (y0 + y1) * 1.2, r * 1.8]))
        k.quad((x0, y0, 0), (x1, y1, 0), (x1, y1, .018), (x0, y0, .018), "gold", normal=(x0 + x1, y0 + y1, 0))
    for x, y in p[::2]:
        k.lathe([(.022, 0), (.028, .014), (.018, .030), (0, .034)], "gold", (x, y, .008), 10, rot_x(90))
    k.tube(P.arc(0, 0, r * 1.16, 0, 360, 30) @ FLAT + (0, 0, .015), .014, "gold", 7)


def clock(k):
    """A pendulum clock. It is always a minute to noon."""
    k.block((.34, .34, .10), (0, .18, .05), "hewn", .03, skip="-z", grain="y")
    k.block((.22, .42, .08), (0, -.18, .04), "hewn", .02, skip="-z", grain="y")
    k.block((.30, .05, .11), (0, -.41, .055), "hewn", .018, skip="-z", grain="x")
    k.block((.40, .05, .13), (0, .37, .06), "honey", .02, skip="-z", grain="x")
    with k.placed((0, .18, .104)):
        dial(k, .13)
    k.quad((-.07, -.35, .082), (.07, -.35, .082), (.07, -.02, .082), (-.07, -.02, .082), "black")
    k.beam((0, -.02, .088), (.02, -.24, .088), .010, .006, "brass", .002)
    k.lathe([(0, 0), (.042, 0), (.036, .010), (0, .014)], "brass", (.022, -.25, .084), 14, rot_x(90))


def key_hooks(k):
    k.block((.70, .13, .03), (0, .1, .015), "hewn", .008, skip="-z", grain="x")
    for i, x in enumerate((-.24, 0, .24)):
        knob(k, x, .10, .03)
        k.tube(P.arc(x, .0, .075 if i == 1 else .05, 0, 360, 18) @ FLAT + (0, .02, .055), .006, "iron", 6)
        for j in range(2 + i % 2):
            a = math.radians(-115 + 25 * j)
            r = .075 if i == 1 else .05
            p = np.array((x + math.cos(a) * r, .02 + math.sin(a) * r, .058))
            k.tube([p, p + (.01 * (j - 1), -.12, 0)], .006, "brass", 6, caps=True)
            k.block((.03, .022, .006), p + (.012 + .01 * (j - 1), -.105, 0), "brass", .001)


def pigeonholes(k, w, h):
    """Where the hotel keeps its keys and letters."""
    k.block((w, h, .02), (0, 0, .01), "black", .004, skip="-z", grain="x")
    n, m = 9, 4
    for i in range(n + 1):
        k.block((.022, h, .12), (-w / 2 + w * i / n, 0, .07), "honey", .004, skip="-z", grain="y")
    for j in range(m + 1):
        k.block((w + .03, .022, .13), (0, -h / 2 + h * j / m, .07), "honey", .004, skip="-z", grain="x")
    for i in range(n):
        for j in range(m):
            x, y = -w / 2 + w * (i + .5) / n, -h / 2 + h * j / m
            if k.r.random() < .45:
                k.block((.14, .10, .006), (x, y + .066, .07), ("paper", "linen", "sun")[k.r.integers(0, 3)], .001, rot_z(k.r.uniform(-16, 16)))
            elif k.r.random() < .8:
                k.tube([(x, y + h / m - .03, .125), (x, y + h / m - .11, .125)], .006, "brass", 5, caps=True)
                k.block((.045, .07, .008), (x, y + h / m - .15, .125), "cherry", .003)
    k.block((w + .12, .07, .17), (0, h / 2 + .045, .085), "teal", .02, skip="-z", grain="x")


def towels(k, w):
    k.block((w + .1, .10, .03), (0, .1, .015), "honey", .008, skip="-z", grain="x")
    n = round(w / .38)
    for i in range(n):
        x = -w / 2 + w * (i + .5) / n
        knob(k, x, .10, .03)
        long = k.r.uniform(.42, .60)
        u, v = np.meshgrid(np.linspace(-1, 1, 13), np.linspace(0, 1, 9))
        wide = .035 + .085 * np.sqrt(v)
        G = np.stack([x + u * wide, .10 - v * long, .045 + .014 * np.cos(u * 7 + i) * v ** .5], -1)
        mat = ("cloth:red", "linen", "cloth:blue")[i % 3]
        k.grid(G, mat, k._on_strip(mat, long, .3)(v, (u + 1) / 2), flip=True, slack=-.10 * v)


def crossed_picks(k):
    """A pickaxe and a shovel."""
    for s in (-1, 1):
        a = np.array((s * .42, -.42, .03 + (s > 0) * .035))
        b = np.array((-s * .36, .40, .03 + (s > 0) * .035))
        k.tube([a, b], .020, "honey", 8, caps=True)
        d = (b - a) / np.linalg.norm(b - a)
        side = np.array((d[1], -d[0], 0))
        if s > 0:
            t = np.linspace(-1, 1, 9)
            k.tube(b - d * .03 + side * t[:, None] * .27 - d * (t[:, None] ** 2) * .09, .024, "iron", 7, radii=1.05 - .8 * np.abs(t))
        else:
            out = [(-.09, .02), (.09, .02), (.10, .22), (0, .34), (-.10, .22)]
            k.face([b + side * x + d * y * .9 + (0, 0, .012) for x, y in out], "iron", normal=(0, 0, 1))
            k.face([b + side * x + d * y * .9 - (0, 0, .002) for x, y in out], "iron", normal=(0, 0, -1))


def long_tools(k):
    """A hay fork, a rake and a broom, on pegs."""
    k.block((1.15, .09, .03), (0, .35, .015), "hewn", .011, skip="-z", grain="x")
    for i, x in enumerate((-.4, 0, .4)):
        lean = k.r.uniform(-.05, .05)
        foot, top = np.array((x + lean, -1.05, .07)), np.array((x, .62, .05))
        k.tube([foot, top], .020, ("hewn", "cherry", "hewn")[i], 8, caps=True)
        for s in (-1, 1):
            k.tube([(x + s * .04, .35, .03), (x + s * .04, .35, .085)], .010, "iron", 6, caps=True)
        if i == 0:
            for u in (-.10, 0, .10):
                k.tube([top + (0, -.02, 0), top + (u, .06, 0), top + (u, .34, .01)], .007, "iron", 5, caps=True)
        elif i == 1:
            k.block((.42, .035, .03), top, "cherry", .008, grain="x")
            for u in np.linspace(-.19, .19, 9):
                k.tube([top + (u, 0, .01), top + (u, .01, .09)], .006, "cherry", 5, caps=True)
        else:
            k.lathe([(.016, -.06), (.05, 0), (.10, .26), (.09, .32), (0, .32)], "straw", top, 12)


def coil(k):
    """A lasso on a peg."""
    k.tube([(0, .14, 0), (0, .15, .10)], .014, "iron", 7, caps=True)
    for i in range(5):
        a = np.linspace(0, TAU, 25)
        r = .17 + .012 * i
        k.tube(np.stack([np.sin(a) * r, .13 - r * 1.25 + np.cos(a) * r * 1.25, .035 + .012 * i + .006 * np.sin(a * 3 + i)], 1), .010, "rope", 6)
    k.tube([(.10, -.1, .08), (.13, -.35, .07), (.11, -.52, .06)], .010, "rope", 6, caps=True)


def harness(k):
    """A horse's collar with its reins."""
    k.tube([(0, .30, 0), (0, .32, .12)], .016, "iron", 7, caps=True)
    a = np.linspace(0, TAU, 29)
    ring = np.stack([np.sin(a) * .21 * (1 - .22 * np.cos(a)), .02 + np.cos(a) * .32, 0 * a + .075], 1)
    k.tube(ring, .055, "timber", 10, radii=1 - .30 * np.cos(a))
    k.tube(ring * (1.12, 1.08, 1) + (0, 0, .03), .014, "brass", 6)
    for s in (-1, 1):
        k.tube([(s * .20, .12, .12), (s * .30, -.10, .10), (s * .24, -.48, .06), (s * .10, -.62, .06), (0, -.40, .08)], .013, "black", 5)
        k.lathe([(0, 0), (.026, 0), (.02, .012), (0, .016)], "brass", (s * .20, .12, .125), 10, rot_x(90))


def vein(k, long):
    """Gold that shows in the rock like lightning."""
    r = k.r
    n = round(long / .16)
    y = np.cumsum(r.uniform(-.10, .10, n))
    y -= np.linspace(y[0], y[-1], n)
    for i in range(n):
        if r.random() < .22:
            continue
        e = r.uniform(.025, .075) * (1.2 - abs(2 * i / n - 1))
        k.block((e * 2.4, e, e * .9), (-long / 2 + long * i / n, y[i] * .8, .004), "gold", e * .3, rot_z(r.uniform(-50, 50)) @ rot_y(r.uniform(-20, 20)), wonk=.12, skip="-z")


# ---------------------------------------------------------------- from a ceiling: the origin is on the beam, and it hangs down


def candle_wheel(k, r, drop):
    """An old wagon wheel on chains, with candles on its rim."""
    y = -drop
    for i in range(3):
        a = TAU * i / 3 + .4
        k.tube([(0, 0, 0), (math.cos(a) * r * .9, y, math.sin(a) * r * .9)], .008, "iron", 5)
    k.tube(P.arc(0, 0, r, 0, 360, 32) @ np.array([[1, 0, 0], [0, 0, 1]]) + (0, y, 0), .042, "hewn", 8)
    k.tube(P.arc(0, 0, r + .036, 0, 360, 32) @ np.array([[1, 0, 0], [0, 0, 1]]) + (0, y, 0), .016, "iron", 6)
    for i in range(8):
        a = TAU * i / 8
        d = np.array((math.cos(a), 0, math.sin(a)))
        k.beam(d * .07 + (0, y, 0), d * r + (0, y, 0), .030, .036, "honey", .007)
        if i % 2 == 0:
            at = d * r + (0, y + .035, 0)
            k.lathe([(0, 0), (.045, .005), (.05, .02), (.024, .02)], "brass", at, 10)
            k.lathe([(.020, .015), (.019, .11), (.012, .115), (0, .112)], "linen", at, 9)
            k.lathe([(0, .115), (.010, .125), (.012, .14), (.004, .17), (0, .18)], "flame", at, 7)
    k.lathe([(0, -.06), (.07, -.05), (.08, 0), (.06, .06), (0, .07)], "hewn", (0, y, 0), 12)


def ham(k):
    k.tube([(0, 0, 0), (0, -.14, 0)], .006, "rope", 5)
    k.lathe([(0, -.50), (.08, -.48), (.115, -.40), (.10, -.30), (.05, -.20), (.028, -.13), (.034, -.10), (0, -.09)], "clay:pot", sides=14, wobble=.10)


def onions(k):
    k.tube([(0, 0, 0), (0, -.52, 0)], .008, "rope", 5)
    for i in range(11):
        a, y = i * 2.4, -.10 - .040 * i
        e = k.r.uniform(.034, .046)
        k.lathe([(0, -e), (e * .8, -e * .6), (e, 0), (e * .6, e * .7), (e * .15, e * 1.2), (0, e * 1.3)], "honey" if i % 3 else "linen", (math.cos(a) * .042, y, math.sin(a) * .042), 9)


def pan(k):
    k.tube([(0, 0, 0), (.02, -.05, 0), (0, -.08, 0)], .006, "iron", 5)
    k.block((.028, .22, .012), (0, -.18, 0), "black", .004, grain="y")
    k.lathe([(0, -.018), (.10, -.018), (.125, .022), (.118, .022), (.096, -.008), (0, -.008)], "black", (0, -.40, 0), 20, rot_x(90))


def coil_down(k):
    with k.placed((0, -.30, 0)):
        coil(k)


def bucket_chain(k):
    """Iron chain by the yard."""
    for i in range(12):
        k.tube(P.arc(0, 0, .022, 0, 360, 10) @ (FLAT if i % 2 else np.array([[0, 0, 1], [0, 1, 0]])) * (1, 1.5, 1) + (0, -.04 - .046 * i, 0), .0065, "iron", 5)


def pulley(k, drop):
    k.lathe([(0, -.03), (.10, -.03), (.10, -.018), (.075, 0), (.10, .018), (.10, .03), (0, .03)], "hewn", (0, -.16, 0), 18, rot_x(90))
    for s in (-1, 1):
        k.block((.05, .26, .012), (0, -.12, s * .042), "iron", .004, grain="y")
    k.tube([(.08, -.16, 0), (.08, -drop + .10, 0)], .013, "rope", 6)
    k.tube([(-.08, -.16, 0), (-.08, -drop * .55, 0)], .013, "rope", 6, caps=True)
    t = np.linspace(math.radians(100), math.radians(-190), 12)
    k.tube(np.stack([.08 + .05 * np.cos(t) + .008, -drop + .04 + .06 * np.sin(t), 0 * t], 1), .011, "iron", 6, radii=np.linspace(1.1, .5, 12))


# ---------------------------------------------------------------- outdoors


def outside(f):
    """Telegraph poles, a vulture that waits, crows on the fence and tumbleweed beyond it."""
    k = f.maker("telegraph")
    line = [(-26.6, 0, z) for z in (-24, -8, 8, 24)] + [(-9, 0, 24.2), (8, 0, 24.2), (26.8, 0, 24.2), (26.8, 0, 4), (26.8, 0, -16)]
    heads = []
    for i, (x, y, z) in enumerate(line):
        turn = 0 if i < 4 or i > 5 else 90
        k.turned([(.16, -.2), (.14, 3), (.11, 8.4), (.05, 8.5), (0, 8.5)], "driftwood", at=(x, y, z), sides=10, wobble=.03)
        with k.placed((x, y, z), turn):
            for h, w in ((7.9, 1.9), (7.3, 1.5)):
                k.block((w, .12, .10), (0, h, .10), "tar", .015, grain="x")
                for s in (-.42, .42):
                    k.lathe([(.018, 0), (.045, .05), (.04, .10), (.03, .14), (0, .15)], "teal", (s * w, h + .06, .10), 9)
        a = math.radians(turn)
        heads.append([np.array((x + math.cos(a) * s * 1.9, 8.06, z - math.sin(a) * s * 1.9)) for s in (-.42, .42)])
    for a, b in zip(heads, heads[1:]):
        for p in a:
            q = min(b, key=lambda v: np.linalg.norm(v - p)) if np.linalg.norm(a[0] - b[0]) > 1 else b[0]
            t = np.linspace(0, 1, 13)[:, None]
            k.tube(p + (q - p) * t - UP_ * (4 * t * (1 - t) * .8), .012, "black", 4)
    k = f.maker("birds")
    for at, yaw in (((24.86, 4.36, 6.2), 250), ((24.86, 4.36, 8.7), 290)):
        with k.placed(at, yaw):
            vulture(k)
    for at, yaw in (((-25.2, 2.6, -14.5), 80), ((-25.2, 2.6, -13.7), 120), ((3.4, 2.6, -23.2), 10), ((21.5, 2.6, 21.8), 200), ((-9.75, 3.55, -20.9), 40)):
        with k.placed(at, yaw):
            crow(k)
    k = f.maker("tumbleweed")
    for i in range(16):
        a, r = k.r.uniform(0, TAU), k.r.uniform(34, 60)
        tumbleweed(k, (math.cos(a) * r, 0, math.sin(a) * r), k.r.uniform(.4, .8))


UP_ = np.array((0, 1.0, 0))


def vulture(k):
    """Hunched, bald, and in no hurry."""
    k.lathe([(0, .10), (.10, .12), (.17, .26), (.18, .42), (.13, .56), (.07, .62), (0, .63)], "black", sides=12, turn=rot_x(14))
    k.tube([(0, .54, .14), (0, .60, .25), (0, .70, .30), (0, .76, .27)], .032, "red", 8)
    k.lathe([(0, -.05), (.05, -.03), (.055, .02), (.03, .06), (0, .07)], "red", (0, .79, .29), 9)
    k.lathe([(.026, 0), (.020, .05), (.006, .10), (0, .10)], "honey", (0, .78, .33), 7, rot_x(105))
    k.lathe([(.07, .50), (.11, .53), (.10, .58), (.05, .60)], "linen", (0, .02, .09), 11, rot_x(14))
    for s in (-1, 1):
        k.block((.06, .46, .26), (s * .17, .34, -.03), "black", .03, rot_x(14) @ rot_z(s * 6), grain="y", taper=(1, 1.3))
        k.tube([(s * .06, .14, .02), (s * .06, 0, .04)], .014, "honey", 6)
    k.block((.16, .24, .04), (0, .14, -.17), "black", .012, rot_x(35), grain="y")


def crow(k):
    k.lathe([(0, -.16), (.05, -.12), (.075, 0), (.06, .10), (0, .15)], "black", (0, .14, 0), 10, rot_x(62))
    k.lathe([(0, -.045), (.04, -.02), (.044, .015), (0, .05)], "black", (0, .25, .11), 9)
    k.lathe([(.018, 0), (.010, .05), (0, .07)], "iron", (0, .25, .145), 6, rot_x(95))
    k.block((.07, .20, .02), (0, .08, -.17), "black", .006, rot_x(58), grain="y")
    for s in (-1, 1):
        k.tube([(s * .02, .08, 0), (s * .025, 0, .01)], .006, "iron", 5)


def tumbleweed(k, at, r):
    with k.placed((at[0], r * .9, at[2])):
        for i in range(15):
            a, tilt = k.r.uniform(0, 180), k.r.uniform(0, 180)
            q = np.linspace(0, TAU * k.r.uniform(.5, .95), 9)
            ring = np.stack([np.cos(q), np.sin(q), .15 * np.sin(q * 3)], 1) * r * k.r.uniform(.72, 1)
            k.tube(ring @ (rot_y(a) @ rot_x(tilt)).T, .012, ("straw", "honey", "driftwood")[i % 3], 3)
