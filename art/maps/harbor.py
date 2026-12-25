"""Map 3, the harbor tavern and pier at low tide: a ring of piers round an old ship that sits on the sand.

    lower   -3.0 m   the sands under the piers, rum cellar, smugglers' tunnel, ice cellar, slipway, ship's hold
    ground   0.0 m   quay, tavern, fish market, boat shed, piers, back lane; the ship's deck is a metre higher
    upper    3.4 m   tavern rooms and balcony, net loft, shed gallery, quarterdeck, signal deck, lamp tower
"""
from layout import ANY, BIG, LARGER, MID, SMALLER, TINY, Layout, Opening as O

LOW, UP, SLAB = -3.0, 3.4, 0.35
TOP = 5.9      # Where the walls upstairs end.
QUAY = 2.0     # The edge of the quay. South of it are only the piers and the sands.
DECK = 1.0     # The ship's deck.
HOLD = -2.4    # The floor inside the ship.


def build():
    m = Layout("harbor", "Harbor Tavern and Pier", (-21, LOW, -17), (21, 9.0, 16.2), sun_heading=236)
    sands(m)
    cellars(m)
    quay(m)
    tavern(m)
    market(m)
    boat_shed(m)
    piers(m)
    ship(m)
    lane(m)
    upstairs(m)
    edges(m)
    roofs(m)
    starts(m)
    m.thin(2.6)
    return m


def spots(m, y, rows):
    for x, z, tiers, *yaw in rows:
        m.spot(x, y, z, tiers, *(yaw or [0]))


# ---------------------------------------------------------------- below the quay and the piers

RUM = (-12.2, -9.4, -1.8, .6)
TUNNEL = (-1.8, -5.6, 3.4, -3.8)
ICE = (3.4, -9.4, 12.2, .6)
SLIP = (15.0, -4.5, 19.4, QUAY)
RUM_ARCH = (-9.6, .6, -7.8, QUAY)
ICE_ARCH = (6.6, .6, 8.4, QUAY)

RUM_STAIR = (-7.1, -9.2, -3.4, -7.8)
ICE_STAIR = (7.2, -9.2, 10.9, -7.8)
TRAPDOOR = (-5.8, -5.8, -4.7, -4.8)
PIER_STAIR = (-1.2, 12.9, 2.6, 14.3)
TOWER_HATCH = (-19.9, 11.2, -18.8, 12.3)


def sands(m):
    m.floor, m.area = "lower", "The sands"
    m.slab((-21.5, -17.5, 21.5, 16.8), LOW - .5, LOW, look="sand")
    m.place("The sands", (-2, LOW, 3.2), "The tide is out, so you can run under the piers and all round the old ship.")
    for x0, z0, x1, z1 in ((-9.0, 9.6, 6.0, 10.9), (8.6, 4.0, 13.2, 7.8), (-14.6, 6.8, -10.0, 9.2), (3.0, 14.6, 9.0, 15.4)):    # What the sea left behind.
        m.box((x0, LOW, z0), (x1, LOW + .008, z1), "water", part="shallows")
    # The posts of the piers, in rows that break up the view.
    for x in (-13.4, -10.1):
        for z in (4.4, 8.2):
            m.cylinder((x, LOW, z), .5, -LOW - .25, "wood", part="pile")
    for x in (10.1, 13.4):
        for z in (4.4, 8.2):
            m.cylinder((x, LOW, z), .5, -LOW - .25, "wood", part="pile")
    for x in (-13.4, -9.2, -4.6, 5.0, 9.2, 13.4):
        for z in (11.5, 14.7):
            m.cylinder((x, LOW, z), .5, -LOW - .25, "wood", part="pile")
    for x in (-20.0, -16.4):
        for z in (11.1, 14.8):
            m.cylinder((x, LOW, z), .5, -LOW - .25, "wood", part="pile")
    m.box((-7.6, LOW, 11.6), (-6.2, LOW + 1.9, 14.6), "stone", part="rocks")
    m.box((10.6, LOW, 10.0), (12.8, LOW + 1.4, 11.2), "stone", part="rocks")
    m.box((-18.4, LOW, 5.6), (-15.8, LOW + .8, 7.2), "wood", part="wreck")
    m.box((16.0, LOW, 9.6), (18.6, LOW + 1.1, 12.0), "stone", part="rocks")
    m.stairs((-14.8, LOW, QUAY + .75), "-x", 1.5, -LOW, look="stone", under=LOW)
    m.box((-21, LOW, QUAY), (-19.0, 0, QUAY + 1.5), "stone")
    m.rail((-14.8, LOW, QUAY + 1.53), (-19.0, 0, QUAY + 1.53))
    m.rail((-21, 0, QUAY + 1.53), (-19.0, 0, QUAY + 1.53))
    m.stairs((3.0, LOW, 13.6), "-x", 1.4, -LOW, look="wood", under=LOW)
    spots(m, LOW, ((-19.4, 5.0, ANY, 90), (-12.0, 2.6, MID), (-17.0, 9.0, LARGER), (-19.8, 9.4, SMALLER), (-18.0, 13.2, BIG, 20), (-14.8, 12.8, MID), (-12.0, 4.6, SMALLER), (-11.8, 10.2, ANY, 90),
                   (-11.4, 13.4, LARGER), (-8.6, 8.6, MID), (-6.6, 2.9, SMALLER), (-3.4, 3.2, ANY), (0.6, 3.0, BIG), (3.6, 2.8, SMALLER), (-8.4, 5.0, BIG, 70), (-4.0, 10.2, SMALLER), (-3.6, 12.8, ANY),
                   (4.6, 10.4, LARGER), (4.0, 12.2, MID), (6.8, 13.4, SMALLER), (8.4, 9.4, ANY, 40), (8.0, 4.6, MID), (11.4, 3.0, LARGER), (11.8, 6.0, SMALLER), (11.6, 13.4, BIG), (14.8, 6.4, MID), (14.6, 9.4, ANY),
                   (15.4, 13.6, SMALLER), (19.2, 13.8, LARGER, 60), (19.8, 8.6, MID), (17.4, 7.0, BIG, 15), (20.0, 5.0, SMALLER)))
    m.spot(-17.0, LOW + .8, 6.4, TINY)
    m.spot(17.2, LOW + 1.1, 10.8, TINY)


def cellars(m):
    m.floor, m.area = "lower", "Rum cellar"
    rooms = [RUM, TUNNEL, ICE, SLIP, RUM_ARCH, ICE_ARCH]
    m.slab((-21.5, -17.5, 21.5, QUAY), LOW, -SLAB, rooms, look="stone")
    for (x0, z0, x1, z1), axis in ((RUM_ARCH, "x"), (ICE_ARCH, "x"), (TUNNEL, "z")):
        head = LOW + 2.3
        m.box((x0, head, z0), (x1, -SLAB, z1), "stone")
        a, b, c, d = (x0, x1, z0, z1) if axis == "x" else (z0, z1, x0, x1)
        m.openings.append(dict(kind="arch", axis=axis, along=(a + b) / 2, across=(c + d) / 2, thick=d - c, width=b - a, sill=LOW, head=head, floor=m.floor, area=m.area))
    m.place("Rum cellar", (-8, LOW, -4), "Casks stacked under the tavern. Stairs, an arch to the sands, the tunnel, and a trapdoor in the ceiling.")
    m.stairs((-2.9, LOW, -8.5), "-x", 1.4, -LOW, look="stone", under=LOW)
    m.box((-12.2, LOW, -6.6), (-10.8, LOW + 1.9, -1.4), "wood", part="tuns")
    m.box((-6.4, LOW, -.1), (-3.0, LOW + .5, .6), "wood", part="rack")
    for x, z in ((-8.6, -6.0), (-6.4, -2.4)):
        m.box((x - .35, LOW, z - .35), (x + .35, -SLAB, z + .35), "stone")
    spots(m, LOW, ((-11.4, -8.4, ANY), (-9.0, -8.2, MID), (-9.8, -4.6, LARGER, 90), (-7.0, -4.6, SMALLER), (-4.4, -6.6, BIG), (-3.2, -2.8, MID), (-9.4, -2.0, ANY), (-11.2, -.3, SMALLER), (-7.0, -.6, LARGER), (-4.6, -1.6, TINY)))
    for x in (-5.8, -4.2):
        m.spot(x, LOW + .5, .25, TINY)

    m.area = "Smugglers' tunnel"
    m.place("Smugglers' tunnel", (.4, LOW, -4.7), "Low and dark, between the rum and the ice.")
    spots(m, LOW, ((-.8, -5.2, SMALLER), (1.8, -4.2, SMALLER)))

    m.area = "Ice cellar"
    m.place("Ice cellar", (7.8, LOW, -4), "Blocks of ice in straw, under the fish market. Three ways out.")
    m.stairs((11.4, LOW, -8.5), "-x", 1.4, -LOW, look="stone", under=LOW)
    m.box((6.6, LOW, -5.4), (9.6, LOW + 1.2, -4.0), "ice", part="ice blocks")
    m.box((3.4, LOW, -1.8), (4.4, LOW + 1.8, .6), "ice", part="ice blocks")
    m.box((10.6, LOW, -.4), (12.2, LOW + .9, .6), "wood", part="cupboard")
    spots(m, LOW, ((4.4, -8.4, LARGER), (5.8, -7.4, SMALLER), (4.4, -2.8, ANY), (5.4, -5.0, MID), (7.6, -2.6, BIG), (10.6, -3.2, SMALLER), (11.2, -5.4, MID), (5.6, -.4, MID), (9.6, -.6, ANY), (9.2, -6.8, TINY)))
    for x, z in ((7.2, -4.7), (8.8, -4.7)):
        m.spot(x, LOW + 1.2, z, TINY)
    m.spot(11.4, LOW + .9, .1, TINY)


# ---------------------------------------------------------------- the quay and its houses


def quay(m):
    m.floor, m.area = "ground", "Quay"
    m.slab((-21.5, -17.5, 21.5, QUAY), -SLAB, 0, [RUM_STAIR, ICE_STAIR, TRAPDOOR, SLIP], look="paving")
    m.place("Quay", (0, 0, 0), "The street along the water, between the houses and the piers.")
    m.place("Net yard", (.3, 0, -6), "Sails and nets hang here to dry, with a rope bridge overhead.")
    m.box((-1.4, 0, -7.6), (1.9, 2.4, -7.45), "canvas:red", part="sail")
    m.box((-.2, 0, -3.2), (2.4, 2.4, -3.05), "canvas:cream", part="sail")
    m.box((-1.9, 0, -5.3), (-1.75, 2.2, -3.4), "canvas:blue", part="sail")
    m.box((-20.8, 0, .6), (-18.6, .9, 1.7), "wood", part="workbench", face="-z")
    m.box((13.2, 0, .9), (14.4, .9, 1.8), "wood", part="bollards")
    spots(m, 0, ((-20.0, -.2, LARGER), (-17.4, 1.2, ANY), (-15.2, .2, MID), (-1.4, 1.2, SMALLER), (1.6, .8, ANY), (-.6, -1.4, BIG, 20), (2.4, -5.4, MID), (.6, -5.0, LARGER), (-.8, -6.6, SMALLER), (1.0, -9.0, ANY), (-1.6, -8.8, MID),
                 (4.6, 1.0, MID), (7.4, 1.2, LARGER), (10.4, .8, SMALLER), (2.3, -1.6, TINY)))
    for x in (-20.2, -19.2):
        m.spot(x, .9, 1.15, TINY)

    m.area = "Harbor office"
    top = UP - SLAB
    k = dict(look="plaster:cream")
    m.place("Harbor office", (-18.6, 0, -5.4), "Where the ships sign in. Hunters start here, with three ways out.")
    m.wall_x(-21.0, -16.0, -9.8, -9.4, 0, top, [O(-17.4, 1.3)], **k)
    m.wall_x(-21.0, -16.0, -1.4, -1.0, 0, top, [O(-18.8, 1.4), O(-16.95, .9, .9, 2.2, "window")], **k)
    m.wall_z(-9.4, -1.4, -16.4, -16.0, 0, top, [O(-7.4, 1.4, .9, 2.2, "window"), O(-3.6, 1.6)], **k)
    m.box((-20.8, 0, -7.4), (-19.6, .95, -4.4), "wood", part="counter", face="+x")
    m.box((-20.8, 0, -3.0), (-20.1, 1.9, -1.4), "wood", part="shelves", face="+x")
    spots(m, 0, ((-20.0, -8.6, MID), (-16.9, -8.6, SMALLER), (-16.9, -5.6, LARGER), (-18.6, -3.2, SMALLER), (-20.2, -3.7, TINY)))
    for z in (-6.8, -5.2):
        m.spot(-20.2, .95, z, TINY)


def tavern(m):
    m.floor, m.area = "ground", "Tavern"
    top = UP - SLAB
    k = dict(look="timber")
    m.wall_x(-12.6, -2.4, -9.8, -9.4, 0, top, [O(-10.6, 1.3), O(-8.6, 1.2, .9, 2.2, "window")], **k)
    m.wall_x(-12.6, -2.4, -1.6, -1.2, 0, top, [O(-10.4, 1.8, .9, 2.3, "window"), O(-7.2, 1.7, 0, 2.5, "arch"), O(-4.2, 1.8, .9, 2.3, "window")], **k)
    m.wall_z(-9.4, -1.6, -12.6, -12.2, 0, top, [O(-8.2, 1.2, .9, 2.2, "window")], **k)
    m.wall_z(-9.4, -1.6, -2.8, -2.4, 0, top, [O(-4.4, 1.5), O(-6.9, 1.0, .9, 2.2, "window")], **k)
    m.wall_x(-10.8, -2.8, -6.2, -5.9, 0, top, [O(-9.4, 1.4), O(-3.9, 1.3)], **k)
    m.wall_z(-7.4, -6.2, -10.8, -10.6, 0, top, **k)
    m.place("Tavern", (-7.6, 0, -3.4), "Warm and crowded, with a long bar. The red door faces the ship, and there is a trapdoor behind the bar.", loud=True)
    m.place("Kitchen", (-10.2, 0, -8.1), "Pots and pans, the back door, and stairs to the rum cellar.")
    m.stairs((-11.5, 0, -2.6), "-z", 1.4, UP, look="wood", under=0)
    m.box((-9.2, 0, -4.7), (-4.6, 1.05, -4.1), "wood", part="bar", face="+z")
    m.box((-8.4, 0, -5.9), (-6.4, 2.0, -5.55), "wood", part="shelves", face="+z")
    m.box((-6.2, 0, -3.0), (-4.6, .8, -2.2), "wood", part="table")
    m.box((-10.0, 0, -3.1), (-8.8, .8, -2.2), "wood", part="table")
    x0, z0, x1, z1 = RUM_STAIR
    m.box((x0, 0, z1), (x1 + .12, .95, z1 + .12), "wood", part="panel")
    m.box((x1, 0, z0), (x1 + .12, .95, z1), "wood", part="panel")
    m.box((-12.2, 0, -9.4), (-11.5, .95, -7.6), "wood", part="cupboard", face="+x")
    spots(m, 0, ((-7.2, -2.5, SMALLER), (-3.6, -2.4, MID), (-3.4, -5.6, ANY), (-7.4, -3.5, SMALLER), (-3.4, -3.4, TINY), (-10.0, -4.9, MID), (-10.0, -7.0, SMALLER), (-8.4, -7.6, ANY), (-8.0, -8.9, LARGER)))
    for x, y, z in ((-8.6, 1.05, -4.4), (-7.2, 1.05, -4.4), (-5.4, 1.05, -4.4), (-5.8, .8, -2.6), (-4.8, .8, -2.6), (-9.4, .8, -2.7), (-11.85, .95, -9.0), (-11.85, .95, -8.0)):
        m.spot(x, y, z, TINY)
    m.area = "Tavern terrace"
    for x in (-12.4, -9.0, -5.8, -2.6):
        m.box((x - .13, 0, 1.0), (x + .13, top, 1.26), "wood", part="post")
    m.stairs((-13.35, 0, -6.0), "+z", 1.3, UP, look="wood", under=0)
    m.rail((-14.03, 0, -6.0), (-14.03, UP, -1.2), look="wood")
    spots(m, 0, ((-11.0, .2, ANY), (-8.8, .1, SMALLER), (-5.4, -.2, LARGER), (-3.4, .2, MID), (-15.0, -4.2, MID), (-15.2, -7.8, ANY, 90)))


def market(m):
    m.floor, m.area = "ground", "Fish market"
    top = UP - SLAB
    k = dict(look="plaster:blue")
    m.place("Fish market", (7.4, 0, -4), "Open to the quay on one whole side, with four big stalls to dodge round.", loud=True)
    m.wall_x(3.0, 13.0, -9.8, -9.4, 0, top, [O(5.2, 1.4)], **k)
    m.wall_z(-9.4, -1.6, 3.0, 3.4, 0, top, [O(-7.4, 1.6, .9, 2.2, "window"), O(-4.0, 1.8, 0, 2.4, "arch")], **k)
    m.wall_z(-9.8, 2.0, 12.6, 13.0, 0, top, [O(-8.6, 1.4), O(-.2, 1.7, 0, 2.4, "arch")], **k)
    m.wall_x(3.0, 12.6, -1.6, -1.2, 0, top, [O(5.3, 2.8, 0, 2.6, "arch"), O(9.0, 2.8, 0, 2.6, "arch")], **k)
    m.stairs((11.9, 0, -2.5), "-z", 1.2, UP, look="wood", under=0)
    for x0, x1, z0, z1 in ((4.6, 7.0, -3.9, -2.9), (8.4, 10.4, -3.9, -2.9), (4.6, 7.0, -6.6, -5.6), (8.4, 10.4, -6.6, -5.6)):
        m.box((x0, 0, z0), (x1, .85, z1), "wood", part="fish stall", face="+z")
        for x in (x0 + .5, x1 - .5):
            m.spot(x, .85, (z0 + z1) / 2, TINY)
    x0, z0, x1, z1 = ICE_STAIR
    m.box((x0, 0, z1), (x1 + .12, .95, z1 + .12), "wood", part="panel")
    m.box((x1, 0, z0), (x1 + .12, .95, z1), "wood", part="panel")
    spots(m, 0, ((3.9, -8.8, ANY), (6.2, -7.4, MID), (3.9, -5.6, SMALLER), (7.7, -4.8, LARGER, 90), (7.7, -6.9, SMALLER), (11.4, -7.2, MID), (10.8, -4.8, SMALLER), (4.0, -2.2, MID), (7.2, -2.1, TINY), (10.6, -2.2, ANY)))


def boat_shed(m):
    m.floor, m.area = "ground", "Boat shed"
    k = dict(look="timber")
    m.place("Boat shed", (17, 0, -7), "Tall and echoing. The slipway runs straight down onto the sands.", loud=True)
    m.wall_x(13.0, 21.0, -9.8, -9.4, 0, TOP, [O(17.0, 2.0, 0, 2.6, "gate")], **k)
    m.wall_x(13.0, 21.0, QUAY - .4, QUAY, 0, TOP, [O(17.2, 5.4, 0, 4.6, "gate")], **k)
    m.ramp((17.2, LOW, 4.9), (17.2, 0, -4.5), 4.4, look="wood", under=LOW)
    for x in (15.0, 19.4):
        m.rail((x - .03 if x < 17 else x + .03, 0, -4.5), (x - .03 if x < 17 else x + .03, 0, QUAY - .4), look="wood")
    m.box((15.6, 0, -8.6), (18.8, 1.5, -6.6), "paint:red", part="hull on blocks")
    m.box((20.2, 0, -9.4), (21.0, .92, -7.6), "wood", part="workbench", face="-x")
    m.stairs((20.4, 0, -2.2), "-z", 1.2, UP, look="wood", under=0)
    spots(m, 0, ((14.4, -8.6, ANY), (19.4, -8.8, MID), (14.2, -6.6, SMALLER), (19.4, -5.6, LARGER, 90), (16.0, -5.5, SMALLER), (13.5, -4.6, MID), (13.5, -2.2, SMALLER), (20.4, -.8, ANY), (20.2, .8, SMALLER)))
    for z in (-9.0, -8.1):
        m.spot(20.6, .92, z, TINY)
    m.spot(17.0, 1.5, -7.6, TINY)


# ---------------------------------------------------------------- over the water


def piers(m):
    m.floor, m.area = "ground", "West pier"
    k = dict(look="planks")
    m.slab((-14, QUAY, -9.5, 15.2), -.25, 0, **k)
    m.slab((9.5, QUAY, 14, 15.2), -.25, 0, **k)
    m.slab((-9.5, 10.9, 9.5, 15.2), -.25, 0, [PIER_STAIR], **k)
    m.slab((-20.4, 10.7, -14, 15.2), -.25, 0, [TOWER_HATCH], **k)
    m.place("West pier", (-11.8, 0, 6.5), "Straight out from the tavern, past sails hung up to dry.")
    m.place("Long pier", (-4, 0, 13), "Furthest out, with the ship on one side and the open sea on the other.", loud=True)
    m.place("East pier", (11.8, 0, 6.5), "From the fish market to the bait hut.")
    for a, b in (((-14, QUAY + 1.5), (-14, 9.2)), ((-9.5, 3.4), (-9.5, 5.2)), ((-9.5, 6.8), (-9.5, 10.9)), ((-14, 15.17), (-7.6, 15.17)), ((-5.6, 15.17), (4.8, 15.17)), ((9.6, 15.17), (14, 15.17)),
                 ((14, 3.4), (14, 9.0)), ((14, 10.6), (14, 15.2)), ((9.5, 3.4), (9.5, 6.1)), ((9.5, 7.7), (9.5, 10.9)), ((-9.5, 10.93), (4.4, 10.93)), ((6.1, 10.93), (9.5, 10.93))):
        m.rail((a[0], 0, a[1]), (b[0], 0, b[1]), look="rope")
    m.box((-13.4, 0, 5.4), (-11.0, 2.4, 5.55), "canvas:cream", part="sail")
    m.box((-12.4, 0, 8.6), (-10.0, 2.4, 8.75), "canvas:red", part="sail")
    m.box((10.4, 0, 5.0), (12.6, 2.4, 5.15), "canvas:yellow", part="sail")
    m.box((-6.6, 0, 13.2), (-6.45, 2.4, 15.0), "canvas:blue", part="sail")
    m.box((10.0, 0, 8.4), (11.6, 1.1, 9.4), "wood", part="net chest")
    x0, z0, x1, z1 = PIER_STAIR
    m.rail((x0, 0, z0 - .03), (x1, 0, z0 - .03), look="wood")
    m.rail((x0, 0, z1 + .03), (x1, 0, z1 + .03), look="wood")
    m.rail((x1 + .03, 0, z0), (x1 + .03, 0, z1), look="wood")
    spots(m, 0, ((-13.2, 3.6, ANY, 90), (-10.4, 2.9, SMALLER), (-10.4, 5.0, MID), (-13.0, 7.2, LARGER, 90), (-11.0, 7.4, SMALLER), (-13.2, 10.2, ANY), (-10.6, 10.0, MID), (-12.6, 14.2, BIG, 30), (-10.0, 13.4, SMALLER), (-8.6, 14.4, MID),
                 (-8.0, 11.8, ANY), (-4.8, 14.2, LARGER), (-3.6, 11.7, SMALLER), (-2.4, 14.3, MID), (.4, 11.8, MID), (3.4, 14.2, ANY), (3.4, 11.6, SMALLER), (10.6, 14.2, SMALLER), (13.0, 14.0, LARGER), (12.8, 11.4, MID),
                 (10.4, 11.6, ANY), (13.0, 8.2, SMALLER), (12.8, 6.2, BIG, 90), (10.4, 6.4, MID), (13.0, 3.6, ANY), (10.6, 3.2, SMALLER)))
    m.spot(10.8, 1.1, 8.9, TINY)

    m.area = "Bait hut"
    w = dict(look="timber")
    m.place("Bait hut", (7.2, 0, 14), "A tiny hut with two doors and a window. It smells terrible.")
    m.wall_x(4.8, 9.6, 12.9, 13.1, 0, 2.6, [O(7.2, 1.5, .9, 2.1, "window")], **w)
    m.wall_x(4.8, 9.6, 15.0, 15.2, 0, 2.6, **w)
    m.wall_z(13.1, 15.0, 4.8, 5.0, 0, 2.6, [O(14.0, 1.2, 0, 2.25)], **w)
    m.wall_z(13.1, 15.0, 9.4, 9.6, 0, 2.6, [O(14.0, 1.2, 0, 2.25)], **w)
    m.box((6.2, 0, 14.4), (8.2, .9, 15.0), "wood", part="workbench", face="-z")
    m.slab((4.6, 12.7, 9.8, 15.4), 2.6, 2.75, look="wood")
    spots(m, 0, ((5.7, 13.6, SMALLER), (8.7, 13.7, MID)))
    m.spot(6.8, .9, 14.7, TINY)
    m.spot(7.7, .9, 14.7, TINY)
    m.lamp((7.2, 2.2, 13.8), 4.5, flicker=True)

    m.area = "Lamp tower"
    m.place("Lamp tower", (-18.2, 0, 13), "A lamp room over the sea, with stairs outside and a hatch in the floor that drops to the sands.", loud=True)
    s = dict(look="plaster:cream")
    top = UP - SLAB
    m.wall_x(-20.4, -16.0, 10.7, 11.0, 0, top, [O(-17.4, 1.2, .9, 2.2, "window")], **s)
    m.wall_x(-20.4, -16.0, 14.9, 15.2, 0, top, [O(-18.2, 1.4, .9, 2.2, "window")], **s)
    m.wall_z(11.0, 14.9, -20.4, -20.1, 0, top, **s)
    m.wall_z(11.0, 14.9, -16.3, -16.0, 0, top, [O(13.2, 1.4)], **s)
    m.stairs((-14.0, 0, 9.95), "-x", 1.4, UP, look="wood")
    m.rail((-14.0, 0, 9.23), (-18.8, UP, 9.23), look="wood")
    m.box((-19.0, 0, 14.0), (-16.6, .85, 14.9), "wood", part="cupboard", face="-z")
    spots(m, 0, ((-17.0, 11.8, LARGER), (-19.4, 13.2, MID), (-15.0, 14.2, ANY), (-15.0, 11.6, SMALLER)))
    m.spot(-17.4, .85, 14.45, TINY)


def ship(m):
    m.floor, m.area = "lower", "Ship's hold"
    h = dict(look="hull")
    x0, x1, z0, z1 = -6.6, 6.6, 4.4, 9.2
    m.slab((x0, z0, x1, z1), LOW, HOLD, **h)
    m.wall_x(x0, x1, z1 - .3, z1, HOLD, DECK - .2, [O(.4, 1.7, 0, 2.1, "breach")], **h)
    m.wall_x(x0, x1, z0, z0 + .3, HOLD, DECK - .2, **h)
    m.wall_z(z0 + .3, z1 - .3, x0, x0 + .9, HOLD, DECK - .2, **h)
    m.wall_z(z0 + .3, z1 - .3, x1 - 1.1, x1, HOLD, DECK - .2, **h)
    m.ramp((.4, LOW, z1 + 1.5), (.4, HOLD, z1), 1.5, look="wood", under=LOW)
    m.place("Ship's hold", (-2.4, HOLD, 6.8), "Dim and full of cargo. Climb the stairs to the deck, or slip out through the hole in her side.")
    m.stairs((4.6, HOLD, 5.4), "-x", 1.3, DECK - HOLD, look="wood", under=HOLD)
    m.box((-5.7, HOLD, 4.7), (-4.6, HOLD + 1.6, 7.0), "wood", part="cargo")
    m.box((-1.4, HOLD, 8.0), (-.7, HOLD + 1.2, 8.9), "wood", part="cargo")
    m.cylinder((-2.0, HOLD, 6.8), .5, 11.2, "wood", part="mast")
    spots(m, HOLD, ((-5.0, 8.2, ANY), (-3.4, 5.4, LARGER), (-3.2, 8.3, MID), (-.8, 6.8, SMALLER), (2.2, 7.2, BIG), (4.6, 7.4, ANY), (4.6, 8.5, SMALLER), (2.6, 8.5, TINY)))
    m.lamp((-3.6, HOLD + 2.4, 6.8), 5.5, flicker=True)
    m.lamp((3.0, HOLD + 2.4, 7.4), 5.5, flicker=True)

    m.floor, m.area = "ground", "Ship's deck"
    hatch = (-.2, 4.75, 3.7, 6.05)
    m.slab((x0, z0, x1, z1), DECK - .2, DECK, [hatch], look="planks")
    m.place("Ship's deck", (3.2, DECK, 7.6), "Three planks lead aboard. Everything on the quay can see you up here.", loud=True)
    b = dict(look="hull", part="bulwark")
    m.wall_x(x0, x1, z1 - .15, z1, DECK, DECK + .9, [O(5.25, 1.4, 0, 9, "gap")], **b)
    m.wall_x(x0, x1, z0, z0 + .15, DECK, DECK + .9, [O(-1.0, 1.4, 0, 9, "gap")], **b)
    m.wall_z(z0 + .15, z1 - .15, x1 - .15, x1, DECK, DECK + .9, [O(6.9, 1.4, 0, 9, "gap")], **b)
    m.ramp((-1.0, 0, QUAY - .3), (-1.0, DECK, z0), 1.3, look="wood")
    m.ramp((5.25, 0, 11.2), (5.25, DECK, z1), 1.3, look="wood")
    m.ramp((9.8, 0, 6.9), (x1, DECK, 6.9), 1.3, look="wood")
    hx0, hz0, hx1, hz1 = hatch
    m.rail((hx0, DECK, hz1 + .03), (hx1, DECK, hz1 + .03), look="wood")
    m.rail((hx1 + .03, DECK, hz0), (hx1 + .03, DECK, hz1), look="wood")
    spots(m, DECK, ((3.2, 7.0, ANY), (1.2, 8.4, LARGER), (5.7, 5.4, MID), (3.6, 8.4, SMALLER), (-.6, 7.6, MID), (.2, 6.8, TINY)))

    m.area = "Captain's cabin"
    m.place("Captain's cabin", (-4.6, DECK, 6.8), "Under the quarterdeck. One door opens on the deck, the other on a plank to the west pier.")
    c = dict(look="hull")
    under = UP - .2
    m.wall_x(x0, -2.6, z0, z0 + .2, DECK, under, [O(-4.6, 1.6, .9, 1.9, "window")], **c)
    m.wall_x(x0, -2.6, z1 - .2, z1, DECK, under, [O(-4.6, 1.6, .9, 1.9, "window")], **c)
    m.wall_z(z0 + .2, z1 - .2, x0, x0 + .2, DECK, under, [O(6.0, 1.4, 0, 9)], **c)
    m.wall_z(z0 + .2, z1 - .2, -2.8, -2.6, DECK, under, [O(6.2, 1.4, 0, 9)], **c)
    m.ramp((-9.8, 0, 6.0), (x0, DECK, 6.0), 1.3, look="wood")
    m.box((-5.4, DECK, 8.2), (-3.6, DECK + .85, 9.0), "wood", part="workbench", face="-z")
    spots(m, DECK, ((-3.4, 5.2, MID), (-5.8, 7.6, SMALLER), (-4.4, 5.2, ANY)))
    for x in (-5.0, -4.0):
        m.spot(x, DECK + .85, 8.6, TINY)
    m.lamp((-4.6, DECK + 2.0, 6.8), 5, flicker=True)

    m.floor, m.area = "upper", "Quarterdeck"
    m.slab((x0, z0, -2.3, z1), UP - .2, UP, look="planks")
    m.stairs((1.0, DECK, 8.45), "-x", 1.1, UP - DECK, look="wood", under=DECK)
    m.place("Quarterdeck", (-4.6, UP, 6.8), "The ship's wheel, and a plank across to the tavern's balcony.")
    r = dict(look="wood")
    m.rail((x0 + .03, UP, z0), (x0 + .03, UP, z1), **r)
    m.rail((x0, UP, z1 - .03), (-2.3, UP, z1 - .03), **r)
    m.rail((-2.33, UP, z0), (-2.33, UP, 7.85), **r)
    m.rail((x0, UP, z0 + .03), (-4.8, UP, z0 + .03), **r)
    m.rail((-3.4, UP, z0 + .03), (-2.3, UP, z0 + .03), **r)
    m.box((-4.9, UP, 6.6), (-4.6, UP + 1.3, 7.8), "wood", part="wheel")
    spots(m, UP, ((-5.8, 5.4, LARGER), (-3.4, 7.0, SMALLER), (-5.8, 8.4, MID)))


# ---------------------------------------------------------------- behind the houses


def lane(m):
    m.floor, m.area = "ground", "Back lane"
    m.place("Back lane", (-8, 0, -11.6), "Behind everything, from the harbor office to the boat shed.")
    w = dict(look="brick")
    m.area = "Smokehouse"
    m.place("Smokehouse", (.4, 0, -12), "Thick with smoke, in the middle of the lane. Go through, or squeeze past.")
    top = 2.7
    m.wall_x(-2.0, 2.8, -13.6, -13.3, 0, top, **w)
    m.wall_x(-2.0, 2.8, -11.4, -11.1, 0, top, [O(.4, 1.4, .9, 2.1, "window")], **w)
    m.wall_z(-13.3, -11.4, -2.0, -1.7, 0, top, [O(-12.3, 1.3, 0, 2.25)], **w)
    m.wall_z(-13.3, -11.4, 2.5, 2.8, 0, top, [O(-12.3, 1.3, 0, 2.25)], **w)
    m.slab((-2.2, -13.8, 3.0, -10.9), top, top + .2, look="wood")
    spots(m, 0, ((-1.1, -11.9, SMALLER), (1.8, -12.9, MID), (.4, -12.9, TINY)))
    m.lamp((.4, 2.3, -12.3), 4.5, "#ff9a3d", flicker=True)
    m.area = "Back lane"
    m.box((-14.6, 0, -13.6), (-12.2, 1.2, -12.7), "wood", part="stacked timber")
    m.box((6.6, 0, -13.6), (9.0, 1.2, -12.7), "wood", part="stacked timber")
    m.box((15.8, 0, -13.6), (16.8, 2.0, -12.0), "stone", part="buttress")
    m.box((-18.6, 0, -13.6), (-17.6, 2.0, -12.0), "stone", part="buttress")
    spots(m, 0, ((-20.0, -12.6, ANY), (-19.8, -10.6, SMALLER), (-16.4, -12.8, LARGER), (-15.0, -10.6, MID), (-11.0, -12.8, BIG), (-9.0, -10.5, SMALLER), (-7.0, -12.9, ANY), (-4.4, -10.7, MID), (-3.4, -12.8, SMALLER),
                 (4.2, -12.8, ANY), (6.0, -10.6, SMALLER), (8.6, -10.7, MID), (10.8, -12.7, LARGER), (13.2, -10.8, SMALLER), (14.2, -12.8, ANY), (18.6, -12.6, BIG), (20.0, -10.8, MID)))
    m.spot(-13.4, 1.2, -13.15, TINY)
    m.spot(7.8, 1.2, -13.15, TINY)


# ---------------------------------------------------------------- upstairs

TAVERN_UP = (-12.2, -7.4, -10.8, -3.5)
MARKET_UP = (11.3, -7.3, 12.5, -3.4)


def upstairs(m):
    m.floor, m.area = "upper", "Tavern rooms"
    low = UP - SLAB
    k = dict(look="timber")
    m.slab((-12.6, -9.8, -2.4, -1.2), low, UP, [TAVERN_UP], look="wood")
    m.slab((-14.0, -1.2, -2.4, 1.3), low, UP, look="planks")
    m.wall_x(-12.6, -2.4, -9.8, -9.4, UP, TOP, [O(-9.6, 1.4, .9, 2.1, "window"), O(-5.0, 1.4, .9, 2.1, "window")], **k)
    m.wall_x(-12.6, -2.4, -1.6, -1.2, UP, TOP, [O(-9.8, 1.4, 0, 2.2), O(-5.2, 1.4, 0, 2.2)], **k)
    m.wall_z(-9.4, -1.6, -12.6, -12.2, UP, TOP, [O(-8.2, 1.2, .9, 2.1, "window")], **k)
    m.wall_z(-9.4, -1.6, -2.8, -2.4, UP, TOP, [O(-5.0, 1.4, 0, 2.2)], **k)
    m.wall_z(-9.4, -1.6, -7.6, -7.3, UP, TOP, [O(-8.4, 1.3, 0, 2.2), O(-3.2, 1.3, 0, 2.2)], **k)
    m.place("Bunk room", (-10.2, UP, -8.4), "Beds for sailors at the top of the tavern stairs.")
    m.place("Best room", (-5, UP, -3.6), "For captains only. Doors to the balcony and the rope bridge.")
    x0, z0, x1, z1 = TAVERN_UP
    m.rail((x1 + .03, UP, z0), (x1 + .03, UP, z1), look="wood")
    m.rail((x0, UP, z1 + .03), (x1, UP, z1 + .03), look="wood")
    for z in (-6.6, -5.0):
        m.box((-9.6, UP, z), (-7.6, UP + .55, z + 1.0), "wood", part="bed for people", face="-x")
    m.box((-5.8, UP, -9.4), (-4.0, UP + .6, -7.4), "velvet", part="bed for people", face="+z")
    m.box((-7.3, UP, -6.4), (-6.7, UP + 1.9, -4.6), "wood", part="shelves", face="+x")
    spots(m, UP, ((-11.4, -8.6, ANY), (-9.6, -8.4, SMALLER), (-10.0, -2.6, LARGER), (-8.4, -2.4, SMALLER), (-8.4, -3.4, TINY), (-3.4, -8.6, MID), (-5.6, -6.2, BIG), (-3.6, -3.0, ANY), (-6.6, -2.4, MID), (-6.6, -7.2, SMALLER)))
    m.lamp((-9.6, UP + 2.0, -4.0), 5, flicker=True)
    m.lamp((-5.0, UP + 2.0, -5.6), 5, flicker=True)

    m.area = "Balcony"
    m.place("Balcony", (-9, UP, 0), "Over the terrace, with outside stairs at one end and a plank to the ship at the other.")
    for a, b in ((-14.0, -4.8), (-3.4, -2.4)):
        m.rail((a, UP, 1.27), (b, UP, 1.27), look="wood")
    m.rail((-2.43, UP, -1.2), (-2.43, UP, 1.3), look="wood")
    m.box((-4.7, UP - .15, 1.3), (-3.5, UP, 4.4), "planks", part="bridge")
    for x in (-4.73, -3.47):
        m.rail((x, UP, 1.3), (x, UP, 4.4), look="rope")
    spots(m, UP, ((-12.0, .4, MID), (-8.0, .5, SMALLER), (-6.4, -.4, LARGER), (-2.9, -.4, SMALLER)))

    m.area = "Net loft"
    n = dict(look="plaster:blue")
    m.slab((3.0, -9.8, 13.0, -1.2), low, UP, [MARKET_UP], look="wood")
    m.box((-2.4, UP - .15, -5.6), (3.0, UP, -4.4), "planks", part="bridge")
    for z in (-5.57, -4.43):
        m.rail((-2.4, UP, z), (3.0, UP, z), look="rope")
    m.place("Rope bridge", (.3, UP, -5), "From the tavern's best room to the net loft.")
    m.place("Net loft", (7.6, UP, -6), "Nets hang from every beam. Jump out of the hoist door, or go on to the boat shed.")
    m.wall_x(3.0, 13.0, -9.8, -9.4, UP, TOP, [O(6.0, 1.4, .9, 2.1, "window"), O(10.0, 1.4, .9, 2.1, "window")], **n)
    m.wall_x(3.0, 13.0, -1.6, -1.2, UP, TOP, [O(5.0, 1.4, .9, 2.1, "window"), O(8.4, 2.0, 0, 2.3, "gate")], **n)
    m.wall_z(-9.4, -1.6, 3.0, 3.4, UP, TOP, [O(-5.0, 1.4, 0, 2.2)], **n)
    m.wall_z(-9.4, -1.6, 12.6, 13.0, UP, TOP, [O(-8.2, 1.4, 0, 2.2), O(-2.4, 1.2, .9, 2.1, "window")], **n)
    x0, z0, x1, z1 = MARKET_UP
    m.rail((x0 - .03, UP, z0), (x0 - .03, UP, z1), look="wood")
    m.rail((x0, UP, z1 + .03), (x1, UP, z1 + .03), look="wood")
    m.box((5.2, UP, -7.2), (8.2, UP + 2.0, -7.05), "canvas:cream", part="sail")
    m.box((7.4, UP, -4.4), (9.8, UP + 2.0, -4.25), "canvas:yellow", part="sail")
    m.box((4.4, UP, -2.6), (6.6, UP + .85, -1.6), "wood", part="workbench", face="-z")
    spots(m, UP, ((4.2, -8.6, LARGER), (6.6, -8.4, ANY), (9.4, -8.6, SMALLER), (11.6, -8.6, MID), (4.2, -6.4, SMALLER), (6.2, -5.4, BIG, 90), (9.6, -6.0, MID), (7.6, -3.2, SMALLER), (10.0, -2.6, ANY), (4.0, -3.6, MID)))
    for x in (4.9, 6.1):
        m.spot(x, UP + .85, -2.1, TINY)
    m.lamp((6.4, UP + 2.0, -5.8), 5.5, flicker=True)
    m.lamp((10.0, UP + 2.0, -5.4), 5, flicker=True)

    m.area = "Shed gallery"
    m.slab((13.0, -9.8, 21.0, -7.0), low, UP, look="wood")
    m.slab((13.0, -7.0, 14.6, QUAY - .4), low, UP, look="wood")
    m.place("Shed gallery", (14, UP, -4), "A walk round two sides of the boat shed, with stairs at the far end.")
    m.rail((14.63, UP, -7.0), (14.63, UP, QUAY - .4), look="wood")
    m.rail((14.6, UP, -6.97), (19.7, UP, -6.97), look="wood")
    m.box((16.4, UP, -9.4), (18.4, UP + 1.0, -8.7), "wood", part="cupboard", face="+z")
    spots(m, UP, ((14.0, -8.8, MID), (19.6, -8.8, LARGER), (13.8, -5.2, SMALLER), (13.7, -1.6, ANY, 90), (13.8, .8, MID), (15.6, -7.8, TINY)))
    m.spot(17.4, UP + 1.0, -9.05, TINY)

    m.area = "Signal deck"
    m.slab((-21.0, -9.8, -16.0, -1.0), low, UP, look="planks")
    m.place("Signal deck", (-18.6, UP, -5), "The flat roof of the harbor office, with flags and a plank to the balcony stairs.", loud=True)
    m.box((-16.0, UP - .15, -2.2), (-14.05, UP, -1.0), "planks", part="bridge")              # Round the top of the tavern's outside stairs.
    m.box((-15.25, UP - .15, -1.0), (-14.0, UP, .2), "planks", part="bridge")
    r = dict(look="wood")
    m.rail((-20.97, UP, -9.8), (-20.97, UP, -1.0), **r)
    m.rail((-21.0, UP, -9.77), (-16.0, UP, -9.77), **r)
    m.rail((-21.0, UP, -1.03), (-16.0, UP, -1.03), **r)
    m.rail((-16.03, UP, -9.8), (-16.03, UP, -2.2), **r)
    m.box((-19.6, UP, -6.4), (-17.6, UP + 1.0, -5.4), "wood", part="flag chest")
    spots(m, UP, ((-20.0, -8.6, ANY), (-17.2, -8.4, SMALLER), (-20.0, -4.4, MID), (-17.4, -3.6, LARGER), (-19.4, -2.2, SMALLER)))
    m.spot(-18.6, UP + 1.0, -5.9, TINY)

    m.area = "Lamp tower"
    m.slab((-20.4, 10.7, -16.0, 15.2), low, UP, look="planks")
    m.slab((-20.4, 9.2, -18.8, 10.7), low, UP, look="planks")
    m.cylinder((-18.2, UP, 13.2), 1.7, 2.3, "glass", part="great lamp", see_through=True)
    for a, b in (((-20.37, 9.2), (-20.37, 15.2)), ((-20.4, 15.17), (-16.0, 15.17)), ((-16.03, 10.7), (-16.03, 15.2)), ((-18.8, 10.73), (-16.0, 10.73)), ((-20.4, 9.23), (-18.8, 9.23))):
        m.rail((a[0], UP, a[1]), (b[0], UP, b[1]))
    spots(m, UP, ((-19.6, 14.4, SMALLER), (-16.8, 14.4, MID), (-16.8, 11.5, SMALLER)))
    m.lamp((-18.2, UP + 1.2, 13.2), 7, "#ffd27a", 1.5)


# ---------------------------------------------------------------- the edge of the world


def edges(m):
    m.floor, m.area = "ground", "Edges"
    for x0, x1, y, look in ((-21.5, -14.0, 6.2, "plaster:rose"), (-14.0, -5.0, 7.0, "plaster:cream"), (-5.0, 4.0, 5.8, "plaster:ochre"), (4.0, 12.5, 7.2, "plaster:apricot"), (12.5, 21.5, 6.4, "plaster:rose")):
        m.box((x0, 0, -17.5), (x1, y, -13.6), look)
    m.box((-21.5, 0, -13.6), (-21.0, 5.0, QUAY), "stone")
    m.box((21.0, 0, -13.6), (21.5, TOP, QUAY), "stone")
    m.floor, m.area = "lower", "Edges"
    m.box((-21.5, LOW, 16.2), (21.5, LOW + 1.1, 16.8), "stone", part="rocks")               # The rocks that keep the sea out.
    m.box((-21.5, LOW, QUAY), (-21.0, LOW + 1.1, 16.2), "stone", part="rocks")
    m.box((21.0, LOW, QUAY), (21.5, LOW + 1.1, 16.2), "stone", part="rocks")
    m.floor = "unseen"
    for rect in ((-22, -18, -21, 17), (21, -18, 22, 17), (-22, 16.2, 22, 17)):
        m.edge_wall(rect)


def roofs(m):
    m.floor, m.area = "roof", "Roofs"
    m.slab((-12.6, -9.8, -2.4, -1.2), TOP, TOP + .2, look="wood")
    m.gable((-13.2, -10.4, -1.8, .2), TOP + .15, 2.8, "x", look="shingle")
    m.slab((3.0, -9.8, 13.0, -1.2), TOP, TOP + .2, look="wood")
    m.gable((2.5, -10.4, 13.2, -.6), TOP + .15, 2.6, "x", look="shingle")
    m.slab((13.0, -9.8, 21.0, QUAY), TOP, TOP + .2, look="wood")
    m.gable((12.9, -10.3, 21.5, QUAY + .5), TOP + .15, 2.6, "z", look="shingle")
    m.gable((4.4, 12.5, 10.0, 15.6), 2.75, 1.3, "x", look="shingle")
    m.gable((-2.4, -13.9, 3.2, -10.7), 2.9, 1.1, "x", look="shingle")
    m.pyramid((-19.4, 12.0, -17.0, 14.4), UP + 2.3, 1.3)
    for x0, x1, y in ((-21.8, -13.8, 6.2), (-14.2, -4.8, 7.0), (-5.2, 4.2, 5.8), (3.8, 12.7, 7.2), (12.3, 21.8, 6.4)):
        m.gable((x0, -19.6, x1, -13.2), y, 2.0, "x")
    m.edge_wall((-2.4, -14, 3.2, -10.7), 2.9, 6.0)
    m.edge_wall((4.6, 12.7, 9.8, 15.4), 2.75, 6.0)


def starts(m):
    m.hunters = [dict(at=[x, 0.0, z], yaw=270) for z in (-7.6, -5.8, -4.0) for x in (-18.9, -17.6)]
    m.props = [dict(at=[x, y, z], yaw=a) for x, y, z, a in ((-7.2, 0.0, -3.6, 180), (3.0, DECK, 7.8, 0), (11.8, 0.0, 10.0, 0), (7.6, UP, -5.6, 90),
                                                            (-6.0, LOW, 3.2, 90), (17.0, LOW, 8.4, 0), (8.0, LOW, -7.2, 180), (-8.6, 0.0, 12.8, 270))]
    m.zone("Tavern", "interior", (-12.6, 0, -9.8), (-2.4, TOP, -1.2))
    m.zone("Fish market", "interior", (3.0, 0, -9.8), (13.0, TOP, -1.2))
    m.zone("Boat shed", "interior", (13.0, 0, -9.8), (21.0, TOP, QUAY))
    m.zone("Harbor office", "interior", (-21.0, 0, -9.8), (-16.0, UP - .2, -1.0))
    m.zone("Smokehouse", "interior", (-2.0, 0, -13.6), (2.8, 2.7, -11.1))
    m.zone("Bait hut", "interior", (4.8, 0, 12.9), (9.6, 2.6, 15.2))
    m.zone("Lamp tower", "interior", (-20.4, 0, 10.7), (-16.0, UP - .2, 15.2))
    m.zone("Captain's cabin", "interior", (-6.6, DECK, 4.4), (-2.6, UP - .2, 9.2))
    m.zone("Ship's hold", "interior", (-6.6, LOW, 4.4), (6.6, DECK - .1, 9.2))
    m.zone("Cellars", "stone", (-12.6, LOW, -9.8), (13.0, -.2, 1.4))
    m.zone("Harbor", "harbor", m.lo, m.hi)
    m.sound("lantern", (-18.2, UP + 1.2, 13.2))
    for at, r, c, s, f in (((-7.4, 2.4, -3.4), 6, "#ffb45e", 1, True), ((-9.6, 2.4, -8.0), 5, "#ffb45e", 1, True), ((-7.2, 2.7, -.9), 5, "#ffb45e", 1, True),
                           ((5.6, 2.4, -5.0), 5.5, "#ffb45e", 1, True), ((9.6, 2.4, -5.0), 5.5, "#ffb45e", 1, True), ((17.0, 3.6, -6.0), 7, "#ffb45e", 1, True), ((-18.6, 2.4, -5.4), 5.5, "#ffb45e", 1, True),
                           ((-18.2, 2.4, 13.0), 4.5, "#ffb45e", 1, True), ((-7.4, LOW + 2.2, -3.6), 6.5, "#ffb45e", 1, True), ((-4.6, LOW + 2.2, -7.2), 5, "#ffb45e", 1, True), ((.5, LOW + 2.0, -4.7), 4.5, "#ffb45e", 1, True),
                           ((7.8, LOW + 2.2, -2.8), 6, "#a9d4ff", 1, False), ((8.4, LOW + 2.2, -7.0), 5.5, "#a9d4ff", 1, False)):
        m.lamp(at, r, c, s, f)
