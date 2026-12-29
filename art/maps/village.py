"""Map 1, the village plaza: a hillside square on three storeys.

    lower lane  -3.0 m   sea lane, wine cellar, tunnel, wash house
    ground       0.0 m   square, tavern, arcade, bakery, yards, back alley
    upper        3.4 m   tavern loft and terrace, bridge, gallery, bakery roof
"""
from layout import ANY, BIG, LARGER, MID, SMALLER, TINY, Layout, Opening as O

LOW, UP, SLAB = -3.0, 3.4, 0.35


def build():
    m = Layout("village", "Village Plaza", (-21.5, LOW, -19), (21.5, 6.4, 19), sun_heading=157, hunt_seconds=200)
    lower(m)
    square(m)
    tavern(m)
    yard(m)
    arcade(m)
    bakery(m)
    potter(m)
    upstairs(m)
    edges(m)
    roofs(m)
    starts(m)
    m.thin(2.2)
    return m


# ---------------------------------------------------------------- the lower lane and everything under the square

CELLAR = (-20.6, -2.0, -9.9, 10.6)
TUNNEL = (-9.9, 3.2, 3.5, 5.2)
WASH = (3.5, 3.0, 11.5, 10.6)
CELLAR_DOOR = (-12.9, 10.6, -11.1, 11.0)
WASH_ARCHES = [(4.2, 10.6, 6.9, 11.0), (8.1, 10.6, 10.8, 11.0)]
WELL = (-5.2, 3.55, -3.9, 4.85)
STAIR_HOLE = (-18.4, 4.3, -14.4, 5.6)
CHUTE = (-20.2, 6.2, -18.8, 9.4)


def lower(m):
    m.floor, m.area = "lower", "Sea lane"
    m.slab((-22, 11, 22, 19), LOW - .5, LOW, look="paving")
    m.slab((-22, -19.5, 22, 11), LOW - .5, LOW, look="paving:dark")
    rooms = [CELLAR, TUNNEL, WASH, CELLAR_DOOR, *WASH_ARCHES]
    m.slab((-22, -19.5, 22, 11), LOW, -SLAB, rooms, look="earth")
    for x0, z0, x1, z1 in (CELLAR_DOOR, *WASH_ARCHES):         # The lintels over the openings.
        m.box((x0, LOW + 2.3, z0), (x1, -SLAB, z1), "stone")
        m.openings.append(dict(kind="arch", axis="x", along=(x0 + x1) / 2, across=(z0 + z1) / 2, thick=z1 - z0, width=x1 - x0,
                               sill=LOW, head=LOW + 2.3, floor=m.floor, area=m.area))
    m.box((-21.5, LOW, 18.5), (21.5, LOW + 1.0, 19), "stone")                 # The sea wall.
    for x0, x1 in ((-10.4, -9.6), (12.6, 13.4)):                              # Buttresses that break up the long view.
        m.box((x0, LOW, 11), (x1, 0, 12.3), "stone")
    m.box((6.4, LOW, 16.4), (8.4, LOW + .5, 18.0), "stone", part="bed")                   # Fig tree in a stone bed.
    m.cylinder((7.4, LOW + .5, 17.2), .5, 2.4, "wood", part="trunk")
    m.add("cylinder", (4.4, 1.9, 4.0), (7.4, LOW + 2.6, 16.9), "leaf", "fabric", solid=False, part="fig")
    m.box((-7.6, LOW, 17.0), (-5.4, LOW + .85, 18.1), "stone", part="bench")                # Net-mending bench.
    m.cylinder((-6.2, LOW, 14.3), 1.5, .008, "water", depth=1.0, part="puddle")
    m.cylinder((9.4, LOW, 13.2), 1.1, .008, "water", depth=.8, part="puddle")
    m.box((-15.4, LOW, 16.6), (-12.8, LOW + .75, 18.0), "wood", part="boat")               # An upturned boat.
    m.place("Sea lane", (-8, LOW, 15), "The lowest street, along the sea wall. Three stairs lead back up to the square.", loud=True)

    m.stairs((0, LOW, 15.2), "-z", 4.0, 3.0, look="stone", under=LOW)
    for x in (-2.15, 2.15):
        m.rail((x, LOW, 15.2), (x, 0, 11.0), .95)
    m.stairs((-15.3, LOW, 11.75), "-x", 1.5, 3.0, look="stone", under=LOW)
    m.box((-21.5, LOW, 11), (-19.5, 0, 12.5), "stone")
    m.rail((-15.3, LOW, 12.53), (-19.5, 0, 12.53), .95)
    m.rail((-21.5, 0, 12.53), (-19.5, 0, 12.53), .95)
    m.stairs((15.3, LOW, 11.75), "+x", 1.5, 3.0, look="stone", under=LOW)
    m.box((19.5, LOW, 11), (21.5, 0, 12.5), "stone")
    m.rail((15.3, LOW, 12.53), (19.5, 0, 12.53), .95)
    m.rail((19.5, 0, 12.53), (21.5, 0, 12.53), .95)

    for x, z, t, y in ((-19.6, 14.6, ANY, 90), (-18.2, 17.6, SMALLER, 0), (-16.4, 13.6, MID, 0), (-10.9, 17.7, BIG, 0), (-9.0, 11.9, LARGER, 0),
                       (-7.0, 12.0, SMALLER, 0), (-4.4, 11.9, ANY, 0), (-3.4, 17.6, BIG, 0), (3.2, 12.0, ANY, 90), (2.6, 17.8, SMALLER, 0),
                       (5.4, 17.6, TINY, 0), (9.6, 17.5, LARGER, 0), (12.0, 11.9, MID, 0), (14.4, 17.4, BIG, 10), (17.2, 14.2, SMALLER, 0),
                       (19.8, 17.4, ANY, 90), (20.2, 14.0, MID, 0), (12.4, 15.2, TINY, 0)):
        m.spot(x, LOW, z, t, y)
    for x in (-6.9, -6.0):
        m.spot(x, LOW + .85, 17.5, TINY)
    m.spot(-14.1, LOW + .75, 17.3, TINY)

    m.area = "Wine cellar"
    m.place("Wine cellar", (-14, LOW, 2), "Dark and full of barrels. Four ways out: the stairs, the lane, the tunnel and the barrel slide.", loud=True)
    for x in (-16.6, -12.9):
        m.box((x - .35, LOW, .85), (x + .35, -SLAB, 1.55), "stone")
    m.box((-14.65, LOW, 7.4), (-13.95, -SLAB, 8.1), "stone")
    m.box((-20.6, LOW, -1.6), (-19.1, LOW + 1.9, 2.8), "wood", part="tuns")                # Great tuns along the back wall.
    m.box((-17.5, LOW, -2.0), (-13.5, LOW + .5, -1.2), "wood", part="rack")                # Low barrel racks.
    m.box((-17.4, LOW, 9.9), (-14.8, LOW + 1.1, 10.6), "wood", part="cupboard")
    m.stairs((-14.2, LOW, 4.95), "-x", 1.3, 3.0, look="stone", under=LOW)
    m.ramp((-19.5, LOW, 6.0), (-19.5, 0, 9.4), 1.4, look="wood")
    for x, z, t, y in ((-12.0, -1.0, LARGER, 0), (-10.8, .6, BIG, 90), (-14.8, .2, LARGER, 0), (-18.2, -.2, MID, 0), (-18.4, 3.0, SMALLER, 0),
                       (-12.2, 2.6, ANY, 0), (-13.0, 6.4, BIG, 0), (-10.8, 7.2, ANY, 90), (-10.9, 9.6, MID, 0), (-14.4, 9.6, LARGER, 0),
                       (-17.2, 7.8, ANY, 90), (-14.6, 3.2, TINY, 0)):
        m.spot(x, LOW, z, t, y)
    for x in (-16.8, -15.5, -14.2):
        m.spot(x, LOW + .5, -1.6, TINY)
    for x in (-16.8, -15.4):
        m.spot(x, LOW + 1.1, 10.25, TINY)

    m.area = "Tunnel"
    m.place("Tunnel", (-1, LOW, 4.2), "Runs under the square from the cellar to the wash house. The dry well drops into it.")
    for x, z, t in ((-7.4, 3.8, SMALLER), (-1.6, 4.7, SMALLER), (1.4, 3.7, MID), (-9.0, 4.7, TINY)):
        m.spot(x, LOW, z, t)

    m.area = "Wash house"
    m.place("Wash house", (7.5, LOW, 7), "Stone tubs behind two open arches, with the tunnel at the back.")
    m.box((5.75, LOW, 5.35), (9.25, LOW + .70, 6.65), "water", part="trough")                # The long washing trough, its rim, and two boards to scrub on.
    for a, b in (((5.6, 5.2), (9.4, 5.5)), ((5.6, 6.5), (9.4, 6.8)), ((5.6, 5.5), (5.9, 6.5)), ((9.1, 5.5), (9.4, 6.5)), ((6.0, 5.5), (6.4, 6.5)), ((8.6, 5.5), (9.0, 6.5))):
        m.box((a[0], LOW, a[1]), (b[0], LOW + .75, b[1]), "stone", part="trough rim")
    m.box((7.15, LOW, 10.0), (7.85, -SLAB, 10.6), "stone")
    m.box((10.7, LOW, 3.0), (11.5, LOW + 1.0, 6.0), "wood", part="cupboard")
    for x, z, t, y in ((4.3, 8.6, BIG, 90), (10.4, 8.6, LARGER, 0), (7.4, 8.4, MID, 0), (4.4, 3.7, MID, 0), (7.0, 3.8, ANY, 0), (9.6, 3.8, SMALLER, 0),
                       (6.0, 9.4, TINY, 0), (10.2, 7.0, MID, 0)):
        m.spot(x, LOW, z, t, y)
    for x in (6.2, 8.8):
        m.spot(x, LOW + .75, 6.0, TINY)
    m.spot(11.1, LOW + 1.0, 4.2, TINY)


# ---------------------------------------------------------------- the square


def square(m):
    m.floor, m.area = "ground", "Square"
    m.slab((-22, -19.5, 22, 11), -SLAB, 0, [WELL, STAIR_HOLE, CHUTE], look="paving")
    m.place("Square", (-1, 0, -4), "The open middle. Fast to cross, but every window and balcony looks down on it.", loud=True)
    x, z = 1.2, -1.2                                                            # The fountain, as approved.
    m.cylinder((x, 0, z), 2.75, .56, "water", part="fountain")
    for i in range(16):
        import math
        from layout import turn
        a = 360 * i / 16
        m.add("box", (.64, .70, .36), (x + 1.46 * math.sin(math.radians(a)), 0, z + 1.46 * math.cos(math.radians(a))), "stone", "stone",
              q=turn((0, 1, 0), a), part="fountain")
    m.cylinder((x, 0, z), .7, 1.5, "stone", part="fountain")
    m.cylinder((x, 1.4, z), 1.72, .25, "stone", part="fountain")
    m.cylinder((x, 1.65, z), .4, .9, "stone", part="fountain")
    m.sound("fountain", (x, 1.0, z))

    for px, pz, wide, long in ((3.7, .9, 1.3, .9), (-2.6, -3.2, .9, 1.2)):        # Puddles, where the fountain splashes over.
        m.cylinder((px, 0, pz), wide, .008, "water", depth=long, part="puddle")

    def stall(x, z, w, d, stripe):
        m.box((x - w / 2, 0, z - d / 2), (x + w / 2, .88, z + d / 2), "wood", part="stall")
        for u in (-1, 1):
            for v in (-1, 1):
                m.cylinder((x + u * (w / 2 + .1), 0, z + v * (d / 2 + .35)), .1, 2.35, "wood", part="post")
        m.box((x - w / 2 - .3, 2.35, z - d / 2 - .6), (x + w / 2 + .3, 2.5, z + d / 2 + .6), "canvas:" + stripe, solid=False, part="awning")
    stall(-4.6, -6.2, 2.6, 1.0, "red")
    stall(6.4, -5.6, 2.4, 1.0, "green")
    stall(-6.6, -1.4, 1.0, 2.6, "yellow")
    stall(3.0, 7.6, 2.4, 1.0, "blue")                                         # Flowers.

    m.box((6.0, 0, 4.0), (8.0, .5, 6.0), "stone", part="bed")                              # The old olive tree in its bench.
    m.cylinder((7.0, .5, 5.0), .7, 2.3, "wood", part="trunk")
    m.add("cylinder", (5.0, 2.2, 5.0), (7.0, 2.5, 5.0), "leaf", "fabric", solid=False, part="olive")

    x0, z0, x1, z1 = WELL                                                      # The dry well: a low kerb round a hole.
    for a in ((x0 - .3, z0 - .3, x1 + .3, z0), (x0 - .3, z1, x1 + .3, z1 + .3), (x0 - .3, z0, x0, z1), (x1, z0, x1 + .3, z1)):
        m.box((a[0], 0, a[1]), (a[2], .5, a[3]), "stone", part="kerb")
    for a in ((x0 - .15, z0 - .15), (x1 + .15, z1 + .15)):
        m.cylinder((a[0], .5, a[1]), .12, 1.8, "wood", part="post")
    m.box((x0 - .5, 2.3, z0 - .5), (x1 + .5, 2.5, z1 + .5), "tile", solid=False, part="well roof")
    m.place("Dry well", (-4.55, 0, 4.2), "Jump in to drop into the tunnel. It only works downwards.", loud=True)

    m.wall_x(-9.5, 12.0, 10.6, 11.0, 0, .95, [O(0, 4.0, 0, 9, "gap")], "stone")  # The wall above the lane.
    m.place("Main steps", (0, 0, 11.4), "The wide way down to the sea lane.")

    for x, z, t, y in ((-8.6, -6.6, ANY, 90), (-7.4, -8.2, SMALLER, 0), (-2.4, -8.6, BIG, 0), (-2.6, -5.6, SMALLER, 0), (-6.2, -5.0, MID, 0),
                       (.6, -7.4, ANY, 0), (3.0, -9.0, LARGER, 0), (4.4, -4.6, MID, 0), (8.6, -4.4, BIG, 0), (9.2, -8.4, ANY, 0),
                       (10.9, -9.2, MID, 0), (11.2, -5.6, ANY, 90), (10.8, -1.0, LARGER, 90), (3.8, -1.8, SMALLER, 0), (1.6, 1.6, MID, 0),
                       (-1.6, -1.2, TINY, 0), (-3.6, 1.2, BIG, 30), (-8.4, 1.0, SMALLER, 0), (-8.4, -3.4, MID, 0), (-7.8, 4.8, ANY, 0),
                       (-2.4, 5.6, SMALLER, 0), (-5.6, 8.6, LARGER, 0), (-2.8, 9.8, ANY, 0), (-8.2, 9.6, MID, 0), (1.6, 6.4, BIG, 20),
                       (3.2, 9.4, SMALLER, 0), (4.4, 2.8, SMALLER, 0), (9.0, 3.2, MID, 0), (9.2, 7.0, ANY, 0), (10.8, 9.6, LARGER, 0),
                       (6.4, 9.6, MID, 0), (11.2, 2.4, SMALLER, 0), (5.4, 7.0, TINY, 0)):
        m.spot(x, 0, z, t, y)
    for x, z in ((-5.4, -6.2), (-3.9, -6.2), (5.7, -5.6), (7.0, -5.6), (-6.6, -2.2), (-6.6, -.7), (2.4, 7.6), (3.6, 7.6)):
        m.spot(x, .88, z, TINY)
    m.spot(6.4, .5, 4.4, TINY)
    m.spot(7.7, .5, 5.7, TINY)


# ---------------------------------------------------------------- the tavern


def tavern(m):
    m.floor, m.area = "ground", "Tavern"
    top = UP - SLAB
    k = dict(look="plaster:cream")
    m.wall_z(-7.5, 6.0, -9.9, -9.5, 0, top, [O(-4.8, 1.8, .9, 2.2, "window"), O(1.2, 1.8, 0, 2.4, "door"), O(4.2, 1.2, .9, 2.2, "window")], **k)
    m.wall_z(-7.1, 6.0, -21.0, -20.6, 0, top, **k)
    m.wall_x(-21.0, -9.9, -7.5, -7.1, 0, top, [O(-17.6, 1.3), O(-12.4, 1.4, .9, 2.2, "window")], **k)
    m.wall_x(-20.6, -9.9, 5.6, 6.0, 0, top, [O(-11.6, 1.3)], **k)
    m.wall_x(-20.6, -9.9, -2.4, -2.1, 0, top, [O(-11.4, 1.4), O(-15.6, 2.4, 1.05, 2.1, "window"), O(-19.5, 1.3)], **k)
    m.place("Tavern", (-14, 0, 1), "The taproom, with a kitchen behind the bar. Stairs go up to the loft and down to the cellar.", loud=True)
    m.box((-17.6, 0, -1.2), (-13.4, 1.05, -.6), "wood", part="bar")                       # The bar.
    m.box((-20.6, 0, .6), (-19.7, 2.6, 2.6), "stone", part="hearth", face="+x")                         # Hearth.
    m.box((-13.4, 0, 1.9), (-11.6, .82, 2.8), "wood", part="table")                         # Two long tables.
    m.box((-17.6, 0, 1.6), (-15.4, .82, 2.5), "wood", part="table")
    m.box((-10.5, 0, -1.9), (-9.9, 1.3, -.2), "wood", part="cupboard", face="-x")
    x0, z0, x1, z1 = STAIR_HOLE
    m.box((x0, 0, z0 - .12), (x1, .95, z0), "wood", part="panel")                           # Panelling beside the stairs down.
    m.stairs((-13.0, 0, 4.95), "-x", 1.3, UP, look="wood")
    m.lamp((-20.0, 1.0, 1.6), 7, "#ff9a3d", 1.6, True)
    m.lamp((-12.5, 2.5, 1.0), 5.5)
    for x, z, t, y in ((-11.0, -.9, SMALLER, 0), (-18.8, -.9, MID, 0), (-19.0, 3.2, SMALLER, 0), (-14.4, .6, MID, 0), (-10.6, 3.4, ANY, 90),
                       (-14.6, 3.3, MID, 0), (-16.4, .5, TINY, 0), (-12.4, 3.6, TINY, 0), (-18.2, 1.6, MID, 40)):
        m.spot(x, 0, z, t, y)
    for x, y, z in ((-17.0, 1.05, -.9), (-14.2, 1.05, -.9), (-13.0, .82, 2.3), (-12.0, .82, 2.4), (-17.1, .82, 2.0), (-16.0, .82, 2.1), (-10.2, 1.3, -.7)):
        m.spot(x, y, z, TINY)
    m.area = "Kitchen"
    m.place("Kitchen", (-14.6, 0, -3.2), "Pots and copper. Windows you can climb through, and a back door to the cooper's yard.")
    m.box((-16.0, 0, -5.4), (-13.2, .88, -4.2), "wood", part="counter")
    m.box((-20.6, 0, -6.2), (-19.6, 1.0, -3.4), "stone", part="stove", face="+x")
    m.box((-10.4, 0, -3.6), (-9.9, 1.9, -2.4), "wood", part="shelves", face="-x")
    for x, z, t, y in ((-18.4, -3.2, MID, 0), (-12.2, -3.4, ANY, 0), (-11.0, -6.4, MID, 0), (-14.6, -6.4, BIG, 0), (-19.4, -6.6, TINY, 0), (-17.2, -4.8, TINY, 0)):
        m.spot(x, 0, z, t, y)
    for x, y, z in ((-15.4, .88, -4.8), (-13.8, .88, -4.7), (-20.1, 1.0, -5.4), (-20.1, 1.0, -4.2)):
        m.spot(x, y, z, TINY)

    m.area = "Vine terrace"
    m.place("Vine terrace", (-13, 0, 8.2), "Tables under a vine roof. The barrel slide goes down to the cellar from here.")
    m.wall_x(-19.5, -9.5, 10.6, 11.0, 0, .95, look="stone")
    m.wall_z(6.0, 10.6, -21.0, -20.6, 0, 2.4, look="stone")
    m.box((-9.8, 0, 6.0), (-9.2, .8, 7.3), "stone", part="planter")
    m.box((-9.8, 0, 9.6), (-9.2, .8, 10.6), "stone", part="planter")
    x0, z0, x1, z1 = CHUTE
    m.box((x0 - .2, 0, z0 - .2), (x1 + .2, .45, z0), "wood", part="panel")
    m.box((x0 - .2, 0, z0), (x0, .45, z1), "wood", part="panel")
    m.box((x1, 0, z0), (x1 + .2, .45, z1), "wood", part="panel")
    for x in (-15.4, -9.6):
        for z in (6.6, 10.4):
            m.cylinder((x, 0, z), .16, 2.6, "wood", part="post")
    m.box((-15.8, 2.6, 6.2), (-9.3, 2.85, 10.8), "leaf", solid=False, part="vines")
    m.box((-14.2, 0, 8.0), (-12.4, .8, 8.9), "wood", part="table")
    for x, z, t, y in ((-14.6, 6.8, ANY, 0), (-10.6, 6.9, MID, 0), (-11.0, 9.6, LARGER, 0), (-15.0, 9.8, SMALLER, 0), (-17.4, 7.0, ANY, 0), (-17.2, 9.6, MID, 0),
                       (-15.8, 8.4, SMALLER, 90)):
        m.spot(x, 0, z, t, y)
    m.spot(-13.6, .8, 8.45, TINY)
    m.spot(-12.8, .8, 8.45, TINY)


# ---------------------------------------------------------------- the cooper's yard and the back alley


def yard(m):
    m.floor, m.area = "ground", "Cooper's yard"
    m.place("Cooper's yard", (-16, 0, -12), "Where the barrels are made. The shed's tiled roof is a way down from the terrace above.")
    m.wall_x(-21.0, -12.0, -15.0, -14.6, 0, 2.5, [O(-15.2, 2.2, 0, 9, "gap")], look="stone")
    m.wall_z(-14.6, -7.5, -21.0, -20.6, 0, 5.2, look="plaster:ochre")
    # Shed: open at the front, with a roof that can be walked on.
    m.ramp((-17.9, 2.35, -11.0), (-17.9, 3.25, -7.5), 5.4, thick=.2, look="tile")
    for x in (-20.4, -15.4):
        m.box((x - .12, 0, -10.9), (x + .12, 2.2, -10.66), "wood", part="post")
    m.box((-20.6, 0, -9.6), (-19.6, 1.1, -7.5), "wood", part="counter")
    for x, z, t, y in ((-16.2, -8.4, ANY, 0), (-19.0, -11.8, BIG, 0), (-17.2, -13.8, LARGER, 0), (-13.0, -13.8, ANY, 0), (-12.8, -11.0, SMALLER, 0),
                       (-13.0, -8.2, MID, 0), (-15.0, -11.6, BIG, 40), (-19.9, -13.8, MID, 0), (-18.8, -9.9, SMALLER, 0)):
        m.spot(x, 0, z, t, y)
    m.spot(-20.1, 1.1, -8.6, TINY)
    m.spot(-18.6, 2.85, -9.3, TINY)
    m.spot(-16.4, 2.85, -9.3, SMALLER)

    m.area = "Under the bridge"
    m.place("Under the bridge", (-10.8, 0, -9.2), "A shady gateway between the square and the cooper's yard.")
    m.spot(-11.5, 0, -8.0, SMALLER)
    m.spot(-10.0, 0, -10.5, TINY)

    m.area = "Back alley"
    m.place("Back alley", (-8, 0, -16.6), "Narrow and bent, so you never see all of it at once.")
    m.box((-22, 0, -18.5), (-18.0, 5.6, -15.0), "plaster:cream")              # The houses that stick out and bend it.
    m.box((-5.0, 0, -18.5), (-.8, 6.0, -17.0), "plaster:ochre")
    for x, z, t, y in ((-17.2, -17.6, ANY, 0), (-12.4, -17.8, LARGER, 0), (-9.6, -15.7, MID, 0), (-6.0, -17.7, SMALLER, 0), (-3.0, -15.6, TINY, 0),
                       (.4, -17.7, BIG, 0), (3.4, -15.7, SMALLER, 0), (5.6, -17.7, ANY, 0), (8.0, -15.7, MID, 0)):
        m.spot(x, 0, z, t, y)


# ---------------------------------------------------------------- the arcade and the cheese shop


def arcade(m):
    m.floor, m.area = "ground", "Arcade"
    top = UP - SLAB
    m.place("Arcade", (-6, 0, -12.8), "A covered market walk behind five arches, with two doors to the back alley.")
    k = dict(look="plaster:rose")
    bays = [O(-10.2, 2.3, 0, 2.55, "arch"), O(-7.2, 2.3, 0, 2.55, "arch"), O(-4.2, 2.3, 0, 2.55, "arch"), O(-1.2, 2.3, 0, 2.55, "arch"), O(1.6, 2.0, 0, 2.55, "arch")]
    m.wall_x(-12.0, 9.0, -11.5, -11.0, 0, top, bays + [O(6.0, 3.2, .9, 2.3, "window")], **k)
    m.wall_x(-12.0, 9.0, -15.0, -14.6, 0, top, [O(-7.4, 1.6, 0, 2.4), O(1.2, 1.6, 0, 2.4)], **k)
    m.wall_z(-14.6, -11.5, -12.0, -11.6, 0, top, [O(-12.6, 1.8, 0, 2.5, "arch")], **k)
    m.box((-5.4, 0, -14.6), (-3.0, .9, -13.9), "wood", part="counter")
    m.box((-1.6, 0, -14.6), (-.3, 1.5, -14.0), "wood", part="shelves", face="+z")
    for x, z, t, y in ((-10.8, -14.0, MID, 0), (-9.2, -13.8, LARGER, 0), (-5.6, -12.2, SMALLER, 0), (-2.6, -13.0, ANY, 0), (-.2, -12.2, MID, 0), (2.4, -13.8, ANY, 90),
                       (-8.6, -12.2, TINY, 0)):
        m.spot(x, 0, z, t, y)
    m.spot(-4.8, .9, -14.25, TINY)
    m.spot(-3.6, .9, -14.25, TINY)
    m.lamp((-7.2, 2.6, -12.8), 5)
    m.lamp((-.6, 2.6, -12.8), 5)
    m.area = "Cheese shop"
    m.place("Cheese shop", (6, 0, -12.6), "One small room with two doors and a serving hatch you can jump through.", loud=True)
    m.wall_z(-14.6, -11.5, 2.9, 3.2, 0, top, [O(-13.9, 1.3)], **k)
    m.wall_z(-14.6, -11.5, 8.6, 9.0, 0, top, [O(-12.4, 1.3)], **k)
    m.box((4.6, 0, -12.4), (7.4, .88, -11.8), "wood", part="counter")
    m.box((5.0, 0, -14.6), (8.4, .5, -14.1), "wood", part="rack")
    for x, z, t in ((3.9, -11.9, SMALLER), (6.0, -13.3, MID), (8.1, -13.8, MID), (3.8, -12.9, TINY)):
        m.spot(x, 0, z, t)
    for x, y, z in ((5.1, .88, -12.1), (6.6, .88, -12.1), (5.6, .5, -14.35), (7.4, .5, -14.35)):
        m.spot(x, y, z, TINY)
    m.lamp((6.0, 2.5, -12.8), 4.5)


# ---------------------------------------------------------------- the bakery and its court


def bakery(m):
    m.floor, m.area = "ground", "Bakery"
    top = UP - SLAB
    m.place("Bakery", (14.4, 0, -5), "Shop in front, oven room behind, and doors on three sides.", loud=True)
    k = dict(look="plaster:apricot")
    m.wall_z(-10.0, 0, 12.0, 12.4, 0, top, [O(-7.0, 2.2, .9, 2.3, "window"), O(-3.0, 1.7, 0, 2.4)], **k)
    m.wall_z(-9.6, 0, 20.6, 21.0, 0, top, **k)
    m.wall_x(12.4, 21.0, -10.0, -9.6, 0, top, [O(18.0, 1.4), O(14.4, 1.4, .9, 2.2, "window")], **k)
    m.wall_x(12.4, 20.6, -.4, 0, 0, top, [O(19.4, 1.3)], **k)
    m.wall_z(-9.6, -.4, 16.3, 16.6, 0, top, [O(-8.0, 1.4), O(-2.0, 1.4)], **k)
    m.box((19.0, 0, -6.8), (20.6, 2.3, -3.6), "brick", part="oven", face="-x")                        # Oven.
    m.box((13.2, 0, -5.9), (13.9, .95, -4.4), "wood", part="counter")
    m.box((15.6, 0, -6.6), (16.3, 1.9, -3.4), "wood", part="shelves", face="-x")                         # Bread shelves.
    m.box((17.4, 0, -6.0), (18.2, .86, -4.2), "wood", part="counter")
    for x, z, t, y in ((13.2, -8.8, BIG, 0), (15.6, -8.9, SMALLER, 0), (13.2, -1.1, ANY, 0), (15.6, -1.2, MID, 0), (14.8, -3.0, TINY, 0), (17.2, -8.9, MID, 0),
                       (19.8, -8.6, LARGER, 90), (17.4, -.9, SMALLER, 0), (19.9, -2.4, MID, 0), (17.0, -3.4, TINY, 0)):
        m.spot(x, 0, z, t, y)
    for x, y, z in ((13.55, .95, -5.5), (13.55, .95, -4.8), (17.8, .86, -5.6), (17.8, .86, -4.7)):
        m.spot(x, y, z, TINY)
    m.lamp((19.0, 1.0, -5.2), 6, "#ff9a3d", 1.6, True)
    m.lamp((14.2, 2.5, -5.0), 5)

    m.area = "Baker's court"
    m.place("Baker's court", (15, 0, -13), "A sunny yard behind the shops. Hunters start here, with five ways out.")
    m.stairs((13.8, 0, -14.2), "-x", 1.6, UP, look="stone", under=0)
    m.rail((13.8, 0, -13.37), (9.0, UP, -13.37), .95)
    m.box((17.2, 0, -18.5), (21.0, .9, -17.3), "wood", part="logs")                        # Woodpile under a lean-to.
    m.ramp((19.1, 2.2, -16.6), (19.1, 2.9, -18.5), 3.9, thick=.18, look="tile")
    for x in (17.3, 20.9):
        m.box((x - .1, 0, -16.8), (x + .1, 2.1, -16.6), "wood", part="post")
    for x, z, t, y in ((10.2, -17.7, BIG, 0), (12.8, -17.8, MID, 0), (15.4, -17.6, ANY, 0), (20.2, -14.8, LARGER, 90), (20.0, -11.2, ANY, 90), (16.2, -10.9, SMALLER, 0),
                       (13.4, -12.2, SMALLER, 0), (9.8, -12.6, TINY, 0), (14.8, -14.0, MID, 0)):
        m.spot(x, 0, z, t, y)
    m.spot(18.4, .9, -17.8, TINY)
    m.spot(20.0, .9, -17.8, TINY)


# ---------------------------------------------------------------- the potter's yard


def potter(m):
    m.floor, m.area = "ground", "Potter's yard"
    m.place("Potter's yard", (15.5, 0, 6), "A walled yard with a kiln and a drying shelter. Steps lead down to the lane and up to the bakery roof.", loud=True)
    m.wall_z(0, 11.0, 12.0, 12.4, 0, 2.2, [O(4.6, 2.2, 0, 9, "gap"), O(9.2, 1.3, 0, 9, "gap")], look="stone")
    m.wall_z(0, 11.0, 21.0, 21.5, 0, 4.6, look="plaster:cream")
    m.wall_x(12.4, 19.5, 10.6, 11.0, 0, .95, look="stone")
    m.cylinder((19.0, 0, 3.2), 2.8, 1.7, "brick", part="kiln")                             # The kiln.
    m.cylinder((19.0, 1.7, 3.2), 1.9, .7, "brick", part="kiln")
    m.stairs((13.6, 0, .75), "+x", 1.4, UP, look="stone", under=0)
    m.rail((13.6, 0, 1.48), (18.4, UP, 1.48), .95)
    for x in (13.0, 17.4):                                                    # Drying shelter with a tiled roof.
        for z, top in ((7.0, 2.2), (10.2, 2.7)):
            m.box((x - .1, 0, z - .1), (x + .1, top, z + .1), "wood", part="post")
    m.ramp((15.2, 2.3, 6.4), (15.2, 3.0, 10.7), 5.2, thick=.2, look="tile")
    m.box((13.4, 0, 9.6), (17.0, .5, 10.3), "wood", part="rack")
    m.box((14.2, 0, 5.4), (15.6, .8, 6.2), "wood", part="counter")
    for x, z, t, y in ((13.4, 2.4, ANY, 0), (16.4, 2.5, MID, 0), (13.2, 6.4, SMALLER, 0), (17.0, 4.6, SMALLER, 0), (20.2, 5.8, BIG, 90), (18.6, 6.6, MID, 0),
                       (20.3, 8.4, MID, 0), (18.6, 9.8, ANY, 0), (15.0, 8.4, LARGER, 0), (13.2, 8.2, MID, 0), (20.3, .8, SMALLER, 0), (18.0, 8.0, TINY, 0)):
        m.spot(x, 0, z, t, y)
    for x, y, z in ((14.0, .5, 9.95), (15.2, .5, 9.95), (16.4, .5, 9.95), (14.9, .8, 5.8)):
        m.spot(x, y, z, TINY)
    m.lamp((17.7, 1.0, 3.6), 5, "#ff9a3d", 1.4, True)


# ---------------------------------------------------------------- the upper storey


def upstairs(m):
    m.floor, m.area = "upper", "Tavern loft"
    low = UP - SLAB
    m.slab((-21.0, -7.5, -9.5, 6.0), low, UP, [(-17.8, 4.3, -13.0, 5.6)], look="wood")
    k = dict(look="plaster:cream")
    roof = 5.9
    m.place("Tavern loft", (-15, UP, 2), "Bedrooms under the roof, with a balcony over the square that you can drop from.", loud=True)
    m.wall_z(-2.6, 6.0, -21.0, -20.6, UP, roof, **k)
    m.wall_z(-2.6, 6.0, -9.9, -9.5, UP, roof, [O(1.2, 1.4, 0, 2.2), O(4.4, 1.1, .9, 2.0, "window")], **k)
    m.wall_x(-20.6, -9.9, 5.6, 6.0, UP, roof, [O(-11.4, 1.3, .9, 2.0, "window"), O(-19.4, 1.1, .9, 2.0, "window")], **k)
    m.wall_x(-20.6, -9.9, -2.6, -2.2, UP, roof, [O(-12.0, 1.4, 0, 2.2), O(-18.6, 1.3, 0, 2.2)], **k)
    m.wall_z(-2.2, 2.4, -15.6, -15.4, UP, roof, [O(1.2, 1.4, 0, 2.2)], **k)
    m.box((-17.8, UP, 4.18), (-13.0, UP + .95, 4.3), "wood", part="panel")
    m.box((-13.1, UP, 4.3), (-12.98, UP + .95, 5.6), "wood", part="panel")
    m.box((-20.4, UP, -1.9), (-18.5, UP + .55, -.4), "wood", part="bed for people")                  # Beds.
    m.box((-14.9, UP, -1.9), (-13.0, UP + .55, -.4), "wood", part="bed for people")
    m.box((-10.5, UP, -1.9), (-9.9, UP + 1.0, -.4), "wood", part="cupboard", face="-x")
    m.box((-9.5, low, -.4), (-8.0, UP, 2.8), "trim")                          # Balcony.
    m.rail((-8.03, UP, -.4), (-8.03, UP, 2.8))
    m.rail((-9.5, UP, -.37), (-8.0, UP, -.37))
    m.rail((-9.5, UP, 2.77), (-8.0, UP, 2.77))
    for x, z, t, y in ((-19.8, 1.2, ANY, 90), (-16.6, -1.4, SMALLER, 0), (-19.4, 4.8, MID, 0), (-12.0, 2.4, MID, 0), (-10.6, 5.0, SMALLER, 0), (-12.0, -1.4, TINY, 0),
                       (-14.6, 1.8, BIG, 90), (-16.6, 2.6, TINY, 0), (-8.7, .2, TINY, 0), (-8.7, 2.2, TINY, 0)):
        m.spot(x, UP, z, t, y)
    m.spot(-10.2, UP + 1.0, -1.1, TINY)
    m.lamp((-13.0, UP + 2.0, 1.5), 6)

    m.area = "Roof terrace"
    m.place("Roof terrace", (-15, UP, -5), "Above the kitchen. Hop the wall to slide down the shed roof, or cross the bridge.")
    m.wall_z(-7.5, -2.6, -21.0, -20.7, UP, UP + 1.8, look="plaster:cream")
    m.wall_x(-20.7, -12.0, -7.5, -7.2, UP, UP + .85, look="plaster:cream")
    m.wall_z(-7.5, -2.6, -9.8, -9.5, UP, UP + .85, look="plaster:cream")
    for x, z, t, y in ((-19.6, -6.4, LARGER, 0), (-17.6, -3.6, ANY, 0), (-15.4, -6.5, SMALLER, 0), (-13.4, -4.0, BIG, 0), (-10.8, -3.6, MID, 0), (-10.4, -6.6, TINY, 0)):
        m.spot(x, UP, z, t, y)

    m.area = "Bridge"
    m.slab((-12.0, -11.0, -9.5, -7.5), low, UP, look="stone")
    m.wall_z(-11.0, -7.5, -12.0, -11.7, UP, UP + .85, look="stone")
    m.wall_z(-11.0, -7.5, -9.8, -9.5, UP, UP + .85, look="stone")
    m.place("Bridge", (-10.7, UP, -9.2), "Joins the tavern roof to the gallery, over the gateway.")

    m.area = "Gallery"
    m.slab((-12.0, -15.0, 9.0, -11.0), low, UP, look="paving:warm")
    m.place("Gallery", (-6, UP, -13), "A long balcony over the arcade with the best view of the square. The bell tower breaks it in two.", loud=True)
    m.wall_x(-9.5, 9.0, -11.3, -11.0, UP, UP + .85, look="trim")
    m.wall_x(-12.0, 9.0, -15.0, -14.7, UP, UP + .85, look="trim")
    m.wall_z(-14.7, -11.0, -12.0, -11.7, UP, UP + .85, look="trim")
    m.box((-3.4, UP, -15.0), (.4, 9.6, -12.9), "plaster:cream", part="tower")               # The bell tower.
    for x in (3.0, 8.0):
        for z in (-14.4, -11.6):
            m.cylinder((x, UP, z), .14, 2.4, "wood", part="post")
    m.box((2.6, UP + 2.4, -14.8), (8.4, UP + 2.6, -11.2), "leaf", solid=False, part="vines")
    m.box((4.4, UP, -14.6), (6.6, UP + .5, -14.0), "wood", part="rack")
    for x, z, t, y in ((-10.8, -13.8, LARGER, 0), (-8.6, -11.9, SMALLER, 0), (-6.4, -14.0, ANY, 0), (-4.4, -11.9, TINY, 0), (1.4, -14.0, MID, 0), (2.0, -11.9, SMALLER, 0),
                       (3.8, -13.6, ANY, 0), (7.4, -12.0, MID, 0)):
        m.spot(x, UP, z, t, y)
    m.spot(5.0, UP + .5, -14.3, TINY)
    m.spot(6.1, UP + .5, -14.3, TINY)

    m.area = "Catwalk"
    m.box((9.0, low + .15, -12.9), (13.6, UP, -11.4), "wood", part="deck")
    m.box((12.1, low + .15, -11.4), (13.6, UP, -10.0), "wood", part="deck")
    m.rail((9.0, UP, -11.43), (12.1, UP, -11.43), look="iron")
    m.rail((9.0, UP, -12.87), (13.6, UP, -12.87), look="iron")
    m.rail((13.57, UP, -12.9), (13.57, UP, -10.0), look="iron")
    m.rail((12.13, UP, -11.4), (12.13, UP, -10.0), look="iron")
    for x, z in ((13.4, -12.7), ):
        m.box((x - .1, 0, z - .1), (x + .1, low + .15, z + .1), "wood", part="post")

    m.area = "Bakery roof"
    m.slab((12.0, -10.0, 21.0, 0), low, UP, look="paving:warm")
    m.place("Bakery roof", (16, UP, -4), "Drying washing and pots on a flat roof. One stair comes up from the potter's yard, and a catwalk leads to the gallery.", loud=True)
    p = dict(look="plaster:apricot")
    m.wall_z(-10.0, 0, 12.0, 12.3, UP, UP + .85, **p)
    m.wall_z(-10.0, 0, 20.7, 21.0, UP, UP + 1.8, **p)
    m.wall_x(13.6, 20.7, -10.0, -9.7, UP, UP + .85, **p)
    m.wall_x(12.3, 20.7, -.3, 0, UP, UP + .85, [O(19.3, 1.6, 0, 9, "gap")], **p)
    m.box((18.4, low, 0), (20.2, UP, 1.45), "stone")                           # Landing of the outside stair.
    m.rail((20.17, UP, 0), (20.17, UP, 1.45))
    m.rail((18.4, UP, 1.42), (20.2, UP, 1.42))
    m.box((17.6, UP, -7.4), (20.7, UP + 2.4, -4.6), "plaster:cream", part="dovecote")          # Dovecote.
    m.box((14.0, UP, -5.0), (15.6, UP + .5, -4.2), "wood", part="rack")
    for x, z, t, y in ((13.2, -8.8, SMALLER, 0), (15.6, -8.8, BIG, 0), (19.6, -8.7, ANY, 0), (13.2, -3.0, ANY, 90), (16.4, -5.8, MID, 0), (16.6, -1.2, LARGER, 0),
                       (14.0, -1.0, MID, 0), (20.0, -3.4, SMALLER, 0), (19.9, -1.0, MID, 0)):
        m.spot(x, UP, z, t, y)
    m.spot(14.8, UP + .5, -4.6, TINY)


# ---------------------------------------------------------------- the edge of the world, and where rounds begin


def edges(m):
    m.floor, m.area = "ground", "Edges"
    # Houses close three sides. They are scenery, and nobody gets behind them.
    m.box((-18.0, 0, -19.5), (-9.5, 6.2, -18.5), "plaster:rose")
    m.box((-9.5, 0, -19.5), (2.0, 7.2, -18.5), "plaster:cream")
    m.box((2.0, 0, -19.5), (11.0, 5.8, -18.5), "plaster:apricot")
    m.box((11.0, 0, -19.5), (22.0, 6.8, -18.5), "plaster:cream")
    m.box((21.0, 0, -18.5), (22.0, 5.4, -10.0), "plaster:rose")
    m.floor, m.area = "lower", "Edges"
    m.box((-22, LOW, 11), (-21.5, 2.2, 19), "stone")
    m.box((21.5, LOW, 11), (22, 2.2, 19), "stone")
    m.box((-22, 0, 6.0), (-21.0, 2.4, 11), "stone")
    m.floor = "unseen"
    for rect in ((-22.5, -20, -21.5, 19.5), (21.5, -20, 22.5, 19.5), (-22, -20, 22, -19), (-22, 19, 22, 19.7)):
        m.edge_wall(rect)
    m.edge_wall((-22, -20, -18, -15), 5.6)
    m.edge_wall((-22, 18.6, 22, 19.2), LOW + 1.0)
    # Behind the outer walls of the sheds and the loft, where a small Prop could drop in and never be found.
    m.edge_wall((-21.5, -15, -21, 6), 0)
    m.edge_wall((21, -10, 21.5, 0), 0)


def roofs(m):
    """Tiled roofs. Only the ceiling under the loft's is solid, because nobody can get up there."""
    m.floor, m.area = "roof", "Roofs"
    m.slab((-21.0, -2.6, -9.5, 6.0), 5.9, 6.1, look="wood")
    m.gable((-21.6, -3.2, -8.9, 6.6), 6.05, 2.3, "x")
    m.pyramid((-3.8, -15.4, .8, -12.5), 9.6, 2.4)
    m.pyramid((17.3, -7.7, 21.0, -4.3), UP + 2.4, 1.1)
    for x0, x1, y in ((-18.3, -9.4, 6.2), (-9.7, 2.1, 7.2), (1.9, 11.1, 5.8), (10.9, 22.3, 6.8)):
        m.gable((x0, -23.2, x1, -18.1), y, 1.7, "x", behind=True)
    m.gable((-22.3, -18.4, -17.7, -14.7), 5.6, 1.2, "x")
    m.gable((-5.3, -18.9, -.5, -16.7), 6.0, .9, "z")
    m.gable((20.7, -18.2, 25.2, -9.8), 5.4, 1.5, "z", behind=True)
    m.gable((20.8, -.2, 25.2, 11.2), 4.6, 1.5, "z", behind=True)
    m.gable((-25.2, -14.8, -20.6, -7.3), 5.2, 1.5, "z", behind=True)


def starts(m):
    m.hunters = [dict(at=[x, 0.0, z], yaw=20) for z in (-13.2, -11.6) for x in (15.6, 17.2, 18.8)]
    # Spread over all three storeys, so that the first Props found are not all standing round the fountain.
    m.props = [dict(at=[x, y, z], yaw=a) for x, y, z, a in ((-1.6, 0.0, -4.0, 0), (-9.0, LOW, 14.6, 90), (-14.6, 0.0, -10.0, 180), (14.6, 0.0, 4.4, 300),
                                                            (-13.6, 0.0, 0.1, 180), (9.0, LOW, 14.6, 270), (3.6, 0.0, 4.6, 200), (-12.0, 0.0, 7.4, 90))]
    m.zone("Tavern", "interior", (-21, 0, -7.5), (-9.5, UP - .2, 6))
    m.zone("Tavern loft", "interior", (-21, UP - .2, -2.6), (-9.5, 6.4, 6))
    m.zone("Cellar and tunnel", "stone", (-21, LOW, -2), (3.5, -.2, 11))
    m.zone("Wash house", "stone", (3.5, LOW, 3), (11.5, -.2, 11))
    m.zone("Arcade", "stone", (-12, 0, -15), (3, UP - .2, -11))
    m.zone("Cheese shop", "interior", (3, 0, -15), (9, UP - .2, -11))
    m.zone("Bakery", "interior", (12, 0, -10), (21, UP - .2, 0))
    m.zone("Back alley", "stone", (-21, 0, -19), (9, 6.4, -15))
    m.zone("Everywhere else", "plaza", m.lo, m.hi)
    for at in ((-9.2, 2.4, -.2), (-9.2, 2.4, 2.6), (12 - .3, 2.4, -1.7), (-12.4, 2.4, -6.9), (3.0, 2.5, -10.7), (-20.3, 2.3, 8), (12, LOW + 2.2, 11.4), (-10, LOW + 2.2, 12.6)):
        m.lamp(at, 4.5, flicker=True)
    for at in ((-15, LOW + 2.2, 1.2), (-12, LOW + 2.2, 8.2), (-3, LOW + 2.2, 4.2), (7.4, LOW + 2.2, 4.0)):
        m.lamp(at, 6, flicker=True)
    for at in ((-16.5, 2.2, -7.8), (19.1, 2.0, -18.2)):  # Under the roofs of the barrel shed and the woodpile, where no sky is seen.
        m.lamp(at, 4.5, flicker=True)
