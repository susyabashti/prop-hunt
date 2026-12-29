"""Surfaces that only Frozen Layover has: python art/maps/finish/glacier_sheets.py OUT [sheet ...]

Worked out as pictures in a minute, like those of `kitchen_sheets.py`. Snow is never plain white: its hollows are blue from
the sky, and the wind lays it in ripples about a centimetre high. Meltwater carves the walls of an ice cave into scallops as
wide as a hand, clear and blue, because old ice has few bubbles left. The plane's skin is bare Alclad with rows of rivets
an inch apart.
"""
import sys

import numpy as np

from kitchen_sheets import Sheet, ease, mix


def snow(s):
    """Snow after a windy night: ripples across the wind, a crust in places, and grains that catch the light."""
    push = [(s.noise(2.2, 2.4) - .5) * .9, (s.noise(1.6, 2.2) - .5) * .5]
    drift, grain, fine = s.noise(1.9, 1.9), s.noise(.016, .3), s.noise(.09, 1.0)
    wave = (s.x + push[0] + push[1]) / s.m * 22
    saw = wave % 1                                                      # Steep into the wind, gentle behind.
    ripple = ease(0, .34, saw) * ease(1, .34, saw)
    where = ease(.35, .75, s.noise(1.7, 1.9))
    crust = ease(.60, .66, s.noise(.8, 1.3)) * (1 - where * .6)
    c = mix("#c9dcf0", "#f8fbff", .30 + .45 * drift + .30 * (ripple - .4) * where + .20 * (fine - .5))
    c = mix(c, "#fdfdfb", crust * .45)
    spark = ease(.86, .93, s.noise(.010, .1))
    c = mix(c, "#ffffff", spark * .6)
    high = (drift - .5) * .050 + ripple * where * .008 + (fine - .5) * .006 + (grain - .5) * .0020 + crust * .002
    return c, high, .80 - .16 * crust - .30 * spark + .08 * (grain - .5), 0.0, .84 + .16 * ease(.2, .7, drift)


def trodden(s):
    """A path that many boots have pressed hard: prints over prints, greyer, with a little grit from the station's stove."""
    soft, fine, grain = s.noise(1.1, 1.5), s.noise(.10, 1.1), s.noise(.016, .3)
    sole, heel, tread = np.zeros(s.x.shape, "f4"), np.zeros(s.x.shape, "f4"), np.zeros(s.x.shape, "f4")
    for i in range(150):
        a = s.r.normal(np.pi / 2, .35) + (np.pi if i % 2 else 0)
        cx, cz = s.r.random(2) * s.m
        dx, dy = ((s.x - cx + s.m / 2) % s.m) - s.m / 2, ((s.y - cz + s.m / 2) % s.m) - s.m / 2
        u, v = dx * np.cos(a) + dy * np.sin(a), -dx * np.sin(a) + dy * np.cos(a)
        fresh = s.r.uniform(.35, 1)
        one = ease(1.0, .90, np.sqrt(((u - .045) / .105) ** 2 + (v / (.047 - .10 * np.clip(-u, 0, .1))) ** 2))
        two = ease(1.0, .88, np.sqrt(((u + .088) / .042) ** 2 + (v / .037) ** 2))
        keep = 1 - np.maximum(one, two)
        sole, heel = sole * keep + one * fresh, heel * keep + two * fresh
        tread = tread * keep + np.maximum(one, two) * fresh * (.5 + .5 * np.sin(u * 2 * np.pi / .026))
    down = np.maximum(sole, heel)
    c = mix("#bccfe2", "#eef4fa", .30 + .45 * soft + .35 * (fine - .5))
    c = mix(c, "#a3bad2", down * .50)
    c = mix(c, "#f6fafd", tread * .35)
    grit = ease(.022, .010, s.cells(1500)[0]) * ease(.55, .75, s.noise(1.2, 1.5))
    c = mix(c, "#6b5d50", grit * .45)
    high = (soft - .5) * .030 + (fine - .5) * .008 - down * .020 + tread * .006 + (grain - .5) * .002
    return c, high, .62 + .16 * (1 - down) + .08 * (grain - .5), 0.0, 1 - .28 * down


def snowblock(s):
    """Blocks sawn out of hard snow and laid like bricks: saw marks on the faces, loose snow pushed into the joints."""
    rows, wide = 10, 6
    warp = (s.noise(.5, 1.4) - .5) * .035
    v = (s.y + warp) / s.m * rows
    row = np.floor(v).astype(int) % rows
    u = (s.x + warp) / s.m * wide + .5 * (row % 2)
    col = np.floor(u).astype(int) % wide
    fu, fv = u % 1, v % 1
    edge = np.minimum(np.minimum(fu, 1 - fu) * s.m / wide, np.minimum(fv, 1 - fv) * s.m / rows)
    tone, tilt = s.r.random((rows, wide)).astype("f4")[row, col], (s.r.random((rows, wide)).astype("f4")[row, col] - .5) * .9
    saw = s.noise(.05, .8, (.05, 1)) * .6 + .4 * (.5 + .5 * np.sin((s.y + tilt * s.x * .3) * 2 * np.pi / .045 + tone * 9))
    joint, round_ = ease(.022, .006, edge), ease(.0, .055, edge)
    fine, grain = s.noise(.12, 1.2), s.noise(.016, .3)
    c = mix("#bdd3ea", "#f3f8fd", .15 + .45 * tone + .30 * fine + .12 * saw)
    c = mix(c, "#93b2d3", ease(.045, .015, edge) * .45)
    c = mix(c, "#e9f1f9", joint * .6)
    chip = ease(.62, .86, s.noise(.16, 1.9) + ease(.05, .0, edge) * .16)
    c = mix(c, "#a9c4e0", chip * .3)
    return c, round_ * .030 + (tone - .5) * .012 + saw * .0025 - chip * .010 + (fine - .5) * .006 + (grain - .5) * .0015, .74 + .08 * (grain - .5), 0.0, .72 + .28 * round_


def cracks(s, count, bend, width):
    a, b, _ = s.cells(count, bend)
    return ease(width, width * .15, b - a)


def riverice(s):
    """A river frozen clear: dark blue-green depth, long white cracks that go down like curtains, bubbles, and snow blown over it."""
    push = [(s.noise(1.6, 1.8) - .5) * 1.1 + (s.noise(.25, 1.3) - .5) * .10, (s.noise(1.6, 1.8) - .5) * 1.1 + (s.noise(.25, 1.3) - .5) * .10]
    deep, cloud, grain = s.noise(2.6, 1.8), s.noise(.7, 1.5), s.noise(.02, .4)
    c = mix("#123f55", "#2f86a0", .15 + .75 * deep)
    c = mix(c, "#79c3d2", ease(.52, .85, cloud) * .45)
    big, small = cracks(s, 26, push, .030), cracks(s, 190, push[::-1], .012)
    a, b, _ = s.cells(26, push)
    curtain = ease(.24, .0, b - a) * s.noise(.12, .9, (1, .25))            # What is seen of a crack below the surface.
    c = mix(c, "#a8dbe6", np.clip(curtain * .75, 0, .8))
    c = mix(c, "#eaf7fb", np.clip(big * .95 + small * ease(.45, .7, cloud) * .55, 0, 1))
    d, _, kind = s.cells(900, [push[0] * .2, push[1] * .2])
    r = .008 + .030 * kind ** 4
    bubble = ease(r, r * .80, d) * (kind > .25) * ease(.42, .60, s.noise(.9, 1.4))
    rim = bubble * ease(r * .55, r * .95, d)
    c = mix(c, "#cfeef5", np.clip(bubble * .35 + rim * .5, 0, .8))
    lay = s.noise(3.2, 1.7, (.8, 1.25)) * .72 + s.noise(.5, 1.3) * .28
    blown = ease(.55, .68, lay + (grain - .5) * .10)
    c = mix(c, "#eef5fb", blown * .92)
    line = s.scratches(130, 1.1, .0022)
    c = mix(c, "#cde9f1", line * .30 * (1 - blown))
    high = (cloud - .5) * .010 - big * .003 - line * .0006 + blown * (.006 + (grain - .5) * .003)
    return c, high, .10 + .10 * cloud + .25 * big + .12 * line + .62 * blown, 0.0, 1.0


def blueice(s):
    """The wall of an ice cave: scallops as wide as a hand, each with a sharp rim, in blue ice with bands of white from winters long ago."""
    push = [(s.noise(.7, 1.5) - .5) * .26, (s.noise(.7, 1.5) - .5) * .26]
    f1, f2, one = s.cells(130, push)
    size = f1 / .24
    bowl = np.clip(size, 0, 1.2) ** 2
    rim = ease(.040, .0, f2 - f1)
    g1, g2, two = s.cells(620, push)
    inner = ease(.030, .0, g2 - g1) * ease(.45, .65, s.noise(.6, 1.4))
    band = s.noise(1.6, 1.9, (.18, 1.5))
    wander = push[0] / s.m * 4 + (s.noise(3.0, 2.2) - .5) * 1.6
    layer = ease(.16, .0, np.abs((s.y / s.m * 4 + wander) % 1 - .5)) * ease(.30, .75, s.noise(.9, 1.4)) * (.6 + .4 * band)
    deep, grain = s.noise(2.2, 1.7), s.noise(.03, .5)
    c = mix("#125a8c", "#6bb9d8", .06 + .62 * deep + .22 * bowl + .10 * (one - .5))
    c = mix(c, "#9fdcf0", np.clip(rim * .24 + inner * .05, 0, .8))
    c = mix(c, "#d6f0f7", layer * .40)
    d, _, kind = s.cells(2400)
    c = mix(c, "#e4f6fb", ease(.010, .005, d) * (kind > .5) * ease(.45, .65, s.noise(.8, 1.4)) * .55)
    dirt = ease(.05, .0, np.abs((s.y / s.m * 4 + wander) % 1 - .22)) * ease(.5, .7, grain * .4 + s.noise(.3, 1.2) * .6)
    c = mix(c, "#22384a", dirt * .40)
    high = bowl * .070 + rim * .004 + inner * .003 + (grain - .5) * .0012
    return c, high, .13 + .10 * (1 - rim) * deep + .30 * layer, 0.0, .70 + .30 * np.clip(bowl, 0, 1)


def alclad(s):
    """The plane's skin: sheets of bare aluminium that lap over each other, rivets an inch apart, a dull bloom and a few streaks."""
    tall, long_ = s.m / 4, s.m / 2                                      # Each sheet of metal.
    v = s.y / tall
    row = np.floor(v).astype(int) % 4
    u = (s.x + (row % 2) * long_ / 2) / long_
    col = np.floor(u).astype(int) % 2
    dy, dx = (v % 1) * tall, (u % 1) * long_
    tone = s.r.random((4, 2)).astype("f4")[row, col]
    lap = np.minimum(ease(.006, .0, dy), 1) + ease(.004, .0, dx)
    under = ease(.030, .0, tall - dy) * .5                              # Grime below the edge of the sheet above.
    rivet, dimple = np.zeros(s.x.shape, "f4"), np.zeros(s.x.shape, "f4")
    pitch = s.m / 160

    def line(across, along):
        nonlocal rivet, dimple
        d = np.hypot(across, (along + pitch / 2) % pitch - pitch / 2)
        rivet, dimple = np.maximum(rivet, ease(.0062, .0040, d)), np.maximum(dimple, ease(.013, .006, d))
    for off in (.018, .044, tall - .018):
        line(dy - off, s.x)
    for off in (.018, long_ - .018):
        line(dx - off, s.y)
    for k in (1, 2, 3):                                                 # Frames and stringers behind the skin.
        line(dx - long_ * k / 4, s.y)
    line(dy - tall / 2, s.x)
    pillow = np.abs(np.sin(dx / long_ * 4 * np.pi)) ** .6 * np.abs(np.sin(dy / tall * 2 * np.pi)) ** .6
    brush, bloom, cloud = s.noise(.030, .5, (.03, 1)), s.noise(.8, 1.4), s.noise(.18, 1.1)
    c = mix("#a9b0b5", "#d3d7d8", .15 + .45 * tone + .25 * brush + .25 * (bloom - .3))
    c = mix(c, "#8b8f90", ease(.55, .78, bloom * .6 + cloud * .4) * .20)
    streak = ease(.60, .80, s.noise(.10, .9, (1, .06))) * ease(.4, .65, s.noise(1.1, 1.4))
    c = mix(c, "#6e6a62", streak * .18 + np.clip(under, 0, 1) * .35)
    c = mix(c, "#4b4d4e", np.clip(lap, 0, 1) * .55)
    c = mix(c, "#e6e8e8", rivet * .35)
    ringed = dimple * (1 - rivet)
    c = mix(c, "#5f6060", ringed * .26)
    hair = s.scratches(170, .5, .0020)
    c = mix(c, "#eceeee", hair * .25)
    high = pillow * .0045 + rivet * .0014 - ringed * .0010 - np.clip(lap, 0, 1) * .0022 - hair * .0003
    rough = .30 + .14 * ease(.4, .8, bloom) + .10 * (brush - .5) + .20 * streak + .10 * ringed
    return c, high, rough, .75 - .35 * streak - .3 * np.clip(lap, 0, 1), 1 - .4 * np.clip(lap, 0, 1) - .2 * ringed


def gneiss(s):
    """Rock of the high Alps: grey bands folded by the weight of mountains, split by frost, with snow left on every ledge."""
    push = [(s.noise(4.0, 2.4) - .5) * 1.1, (s.noise(2.4, 1.8) - .5) * 1.4]
    fold = s.y + push[0] + (s.noise(1.3, 1.5) - .5) * .5 + (s.noise(.5, 1.4) - .5) * .22
    turn = 2 * np.pi * fold / s.m
    layer = .5 + .15 * np.sin(5 * turn) + .08 * np.sin(14 * turn + 1.4) + .05 * np.sin(37 * turn + 2.0) + (s.noise(1.0, 1.5) - .5) * .5
    grain, rough = s.noise(.030, .5), s.noise(.40, 1.3)
    c = mix("#4c5056", "#8f9296", layer * .8 + .2 * rough)
    c = mix(c, "#b9b7b0", ease(.72, .84, layer) * .55)
    c = mix(c, "#5f5247", ease(.60, .80, s.noise(1.2, 1.5)) * .35)
    c = c * (1 + (grain - .5) * .45 + (rough - .5) * .30)[..., None]
    f1, f2, one = s.cells(70, [push[0] * .35, push[1] * .6])
    crack = ease(.040, .006, f2 - f1)
    c = mix(c, "#1f2226", crack * .75)
    lichen = ease(.10, .05, s.cells(90)[0] + (s.noise(.10, 1.2) - .5) * .10) * ease(.55, .7, s.noise(1.0, 1.4))
    c = mix(c, "#9a9a4c", lichen * .45)
    high = ease(.35, .65, layer) * .050 + (rough - .5) * .060 + (one - .5) * .10 - crack * .06 + (grain - .5) * .004
    ledge = (np.roll(high, 24, 0) - high) + (rough - .5) * .03             # Snow lies where rock sticks out below it.
    white = ease(.044, .078, ledge + (grain - .5) * .02)
    c = mix(c, "#e9f1f9", white * .85)
    return c, high + white * .010, .88 - .1 * white, 0.0, .62 + .38 * ease(.3, .7, rough) - .3 * crack


def seatcloth(s):
    """What the seats are covered with: teal wool with a small half sun, half moon in every square."""
    n = 256
    u, v = s.x / s.m * n, s.y / s.m * n
    weave = .5 + .5 * np.sin(u * 2 * np.pi) * np.sin(v * 2 * np.pi)
    wear, soft = s.noise(.5, 1.5), s.noise(.16, 1.3)
    c = mix("#17686f", "#2c959a", .25 + .30 * weave + .45 * soft)
    k = 8
    px, py = s.x / s.m * k, s.y / s.m * k
    row = np.floor(py).astype(int)
    qx, qy = (px + .5 * (row % 2)) % 1 - .5, py % 1 - .5
    r, a = np.hypot(qx, qy), np.arctan2(qy, qx)
    disc, ray = ease(.150, .138, r), ease(.27, .255, r) * ease(.185, .195, r) * (np.cos(a * 12) > .15)
    sun, moon = (qx < 0) * np.maximum(disc, ray), (qx >= 0) * disc
    star = (qx >= 0) * ease(.030, .022, np.minimum(np.hypot(qx - .20, qy + .12), np.hypot(qx - .23, qy - .10)))
    c = mix(c, "#e6ad3e", sun * .9)
    c = mix(c, "#efe5ca", np.maximum(moon, star) * .9)
    thread = ease(.030, .012, np.minimum(np.abs(qx + qy), np.abs(qx - qy))) * ease(.36, .40, r)
    c = mix(c, "#7ec4c2", thread * .35)
    c = mix(c, "#7fa9a5", ease(.60, .85, wear) * .22)
    c = c * (1 + (weave - .5) * .22)[..., None]
    return c, (soft - .5) * .006 + weave * .0006 + np.maximum(sun, np.maximum(moon, star)) * .0008, .92


SHEETS = dict(snow=(4, snow), trodden=(4, trodden), snowblock=(4, snowblock), riverice=(8, riverice), blueice=(4, blueice), alclad=(4, alclad), gneiss=(8, gneiss), seatcloth=(1, seatcloth, 1024))


def make(name, out):
    metres, draw, *dots = SHEETS[name]
    s = Sheet(name, metres, *dots)
    s.save(out, name, *draw(s))


if __name__ == "__main__":
    for sheet in sys.argv[2:] or SHEETS:
        make(sheet, sys.argv[1])
