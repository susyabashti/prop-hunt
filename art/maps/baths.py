"""Map 6, the Rivals' Baths: one old swimming bath that two clubs have to share, the Blue Herons and the Red Lobsters.

An original map with a floor plan of its own. The west half belongs to the blue club and the east half to the red one.
Between them lies one crooked pool: a deep blue bay and a shallow red bay that are joined at a corner, both full of water.
Hunters can stand in the red bay and have to swim in the blue one. Each club has its showers at its own side. The warm pool is north, the long passage south.

    lower   -3.0 m   the deep bay, the boiler room, the laundry, and a corridor with portholes that look into the pool
    ground   0.0 m   the deck, both clubs' rooms, the warm pool and the long passage
    upper    3.4 m   a ring of roofs, terraces and club rooms that goes all the way round, with a diving board and a slide
"""
from layout import MID, SMALLER, TINY, Layout, Opening as O

LOW, UP, SLAB, SHALLOW, WARM = -3.0, 3.4, .35, -1.4, -.6
CEIL, TOP, ROOF, T = UP - .4, 6.2, .4, .3
W, E, N, S = -22.0, 22.0, -17.0, 17.0

DEEP_BAY = (-9, -7, 1.5, 2)
RED_BAY = (-1.5, -2, 9, 7)
SLOPE = (-3.5, .5)                              # Where the floor climbs from the deep bay to the shallow one.
WARM_STEP, WARM_POOL = (-5, -15.6, 5, -11.6), (-4.4, -15, 4.4, -12.2)

BLUE_SHOWERS = (W, N, -12, -6.5)
BLUE_CLUB = (W, -6.5, -12, 6)
BOATS = (W, 6, -12, S)
SAUNA = (12, N, E, -8)
RED_SHOWERS = (12, -8, E, 4)
TICKETS = (12, 4, E, S)
WARM_ROOM = (-12, N, 12, -9.5)
PASSAGE = (-12, 11, 12, S)

BOILERS = (-21.7, -4.7, -12.6, 5.6)
LAUNDRY = (12.6, -5, 21.7, 6)
PORTHOLES = [(-12.6, 2.4, -3, 4.4), (-5, 4.4, -3, 9.4), (-3, 7.4, 14.6, 9.4), (12.6, 6, 14.6, 7.4)]  # Only a thin wall away from the water.
LEVEL = -.24                                   # How high the water stands.

CLUB_DOWN, CLUB_UP = (W + .3, -4.5, -20.4, -.7), (W + .3, .4, -20.4, 3.9)     # Holes over the stairs.
RED_DOWN, RED_UP = (20.4, -2.7, E - .3, 1.1), (20.4, 5.8, E - .3, 9.3)


def build():
    m = Layout("baths", "Rivals' Baths", (W - .5, LOW, N - .5), (E + .5, 9.5, S + .5), sun_heading=200)
    m.hunt_seconds = 225
    m.reflection = dict(at=[4, 2.2, 3], lo=[-12, -1.4, -9.5], hi=[12, 12, 11])
    below(m)
    pool(m)
    deck(m)
    warm(m)
    passage(m)
    blue(m)
    red(m)
    roofs(m)
    edges(m)
    starts(m)
    objects(m)
    return m


def shell(m, rect, y0, y1, look, north=(), south=(), west=(), east=(), skip=""):
    """Outer walls. Where one is left out, its neighbours run on to the end."""
    x0, z0, x1, z1 = rect
    a, b = z0 + (0 if "n" in skip else T), z1 - (0 if "s" in skip else T)
    if "n" not in skip:
        m.wall_x(x0, x1, z0, z0 + T, y0, y1, north, look)
    if "s" not in skip:
        m.wall_x(x0, x1, z1 - T, z1, y0, y1, south, look)
    if "w" not in skip:
        m.wall_z(a, b, x0, x0 + T, y0, y1, west, look)
    if "e" not in skip:
        m.wall_z(a, b, x1 - T, x1, y0, y1, east, look)


def inner(rect):
    return rect[0] + T, rect[1] + T, rect[2] - T, rect[3] - T


def door(at, width=1.5):
    return O(at, width, 0, 2.4)


def window(at, width=1.6):
    return O(at, width, 1.0, 2.4, "window")


def rail(m, a, b, y=UP):
    m.rail((a[0], y, a[1]), (b[0], y, b[1]), look="iron")


# ---------------------------------------------------------------- below the ground

def below(m):
    m.floor, m.area = "lower", "Boiler room"
    m.box((W - .5, LOW - .5, N - .5), (E + .5, LOW, S + .5), "tile:floor")
    whole = lambda r, top=-SLAB, y=LOW: ((r[0], y, r[1]), (r[2], top, r[3]))
    panes = [((x - .4, LOW + 1.0, 2), (x + .4, LOW + 1.8, 2.4)) for x in (-8.0, -6.0, -4.0)]          # Into the deep bay,
    panes += [((x - .45, SHALLOW + .25, 7), (x + .45, SHALLOW + .95, 7.4)) for x in (1.4, 3.7, 6.0)]  # and into the red one.
    m.carve((W - .5, LOW, N - .5), (E + .5, -SLAB, S + .5),
            [whole(r) for r in (BOILERS, LAUNDRY, *PORTHOLES, DEEP_BAY)] + [whole(RED_BAY, y=SHALLOW), whole(WARM_POOL, y=WARM)] + panes, look="tile:cellar")
    for lo, hi in panes:
        m.box(lo, hi, "glass", see_through=True, part="porthole")

    m.place("Boiler room", (-17, LOW, 1.6), "Two copper boilers that keep the warm pool warm. Up to the blue club, or on into the porthole corridor.", loud=True)
    m.stairs((-21.05, LOW, -.2), "-z", 1.24, -LOW, look="stone", under=LOW)
    for x in (-18.6, -15.6):
        m.box((x, LOW, -4.6), (x + 1.8, LOW + 2.0, -2.2), "copper", part="boiler")
    m.box((-19.0, LOW, 4.4), (-16.6, LOW + 1.0, 5.4), "iron", part="pump")
    m.lamp((-17, LOW + 2.2, -.6), 8, "#ffe2b0", 3.4)
    m.lamp((-14.4, LOW + 2.2, 3.4), 7, "#ffe2b0", 2.6)

    m.area = "Porthole corridor"
    m.place("Porthole corridor", (4, LOW, 8.4), "Round windows look into the pool from below. Whoever hides in the water can be seen from here.", loud=True)
    for x, z in ((-9.5, 3.4), (-4.0, 6.8), (3.0, 8.4), (10.4, 8.4)):
        m.lamp((x, LOW + 2.2, z), 6, "#bfe8ff", 2.6)

    m.area = "Laundry"
    m.place("Laundry", (17, LOW, 1), "Red towels and blue towels, which must never be washed together.", loud=True)
    m.stairs((21.05, LOW, 1.6), "-z", 1.24, -LOW, look="stone", under=LOW)
    m.box((12.6, LOW, -4.4), (13.8, LOW + .95, -.6), "enamel", part="wash tubs", face="+x")
    m.box((16.0, LOW, -1.6), (18.0, LOW + .85, -.4), "wood", part="table")
    m.box((16.2, LOW + .3, 3.4), (19.6, LOW + 1.9, 3.5), "canvas:red", part="towels")
    m.lamp((17, LOW + 2.2, -2.4), 8, "#ffe2b0", 3.2)
    m.lamp((17, LOW + 2.2, 4.4), 7, "#ffe2b0", 2.6)


def pool(m):
    m.area = "Deep bay"
    m.place("Deep bay", (-6.4, LOW, -2.6), "The blue half, three metres deep under the diving board. Whoever dives can lie on the bottom, unless somebody looks through a porthole.", loud=True)
    a, b = SLOPE
    x0, z0, x1, z1 = DEEP_BAY
    m.ramp((a, LOW, (z0 + z1) / 2), (b, SHALLOW, (z0 + z1) / 2), z1 - z0, thick=.35, look="tile:pool", under=LOW)
    m.box((b, LOW, z0), (x1, SHALLOW, -2), "tile:pool")
    m.box((b, LOW, -2), (RED_BAY[0] + 3, SHALLOW, z1), "tile:pool")
    m.stairs((-4.6, LOW, z0 + .65), "-x", 1.3, -LOW, look="stone", under=LOW)
    m.water((x0, LOW, z0), (x1, LEVEL, z1))
    m.area = "Red bay"
    m.place("Red bay", (4.6, SHALLOW, 2), "The shallow half, up to the chest, with broad steps on two sides and the slide coming down into it.", loud=True)
    m.water((RED_BAY[0], LOW, RED_BAY[1]), (RED_BAY[2], LEVEL, RED_BAY[3]))
    m.stairs((7.2, SHALLOW, 5.0), "+x", 3.0, -SHALLOW, look="stone", under=SHALLOW)
    m.stairs((-.4, SHALLOW, 5.2), "+z", 1.8, -SHALLOW, look="stone", under=SHALLOW)


# ---------------------------------------------------------------- the deck between the two clubs

def deck(m):
    m.floor, m.area = "ground", "Pool deck"
    holes = [DEEP_BAY, RED_BAY, WARM_STEP, CLUB_DOWN, RED_DOWN]
    m.slab((W - .5, N - .5, 0, S + .5), -SLAB, 0, holes, look="tile:blue")
    m.slab((0, N - .5, E + .5, S + .5), -SLAB, 0, holes, look="tile:red")
    m.place("Blue deck", (-10.4, 0, 0), "The Herons' side. Blue tiles, blue benches, and a long way down into the deep bay.", loud=True)
    m.place("Red deck", (10.6, 0, -3.4), "The Lobsters' side. Wider, sunnier, and right beside the steps.", loud=True)
    m.box((-8.2, 0, 4.0), (-5.4, .5, 4.7), "wood:blue", part="bench")
    m.box((4.6, 0, -4.6), (7.4, .5, -3.9), "wood:red", part="bench")
    m.box((-11.6, 0, 5.2), (-10.8, 1.5, 7.6), "wood:blue", part="score board")
    m.box((3.0, 0, 8.4), (5.6, .85, 9.2), "stone", part="planter")
    m.box((10.2, 0, 8.2), (11.2, 1.1, 9.8), "wood:red", part="towel stand")

    m.area = "Slide"
    m.place("Slide", (11.6, UP, 1.0), "From the red sun deck into the red bay in a second and a half.", loud=True)
    m.ramp((6.2, -1.1, 1.0), (12.0, UP, 1.0), 1.4, look="enamel:red")
    for i in range(4):                                                      # Closed below, where nobody could stand.
        x = 9 + i * .4
        m.box((x, 0, .32), (x + .4, (x - 6.2) * 4.5 / 5.8 - 1.4, 1.68), "stone", part="under ramp")

    m.area = "Diving board"
    m.place("Diving board", (-5, UP, -7), "Six metres above the deep bay, in full view of both clubs.", loud=True)
    m.box((-6, UP - .2, -9.5), (-4, UP, -5.4), "stone", part="platform")
    for x in (-5.85, -4.15):
        m.box((x - .15, 0, -7.6), (x + .15, UP - .2, -7.3), "stone", part="post")
        rail(m, (x, -9.5), (x, -5.8))

    m.area = "Deck stairs"
    m.stairs((4.0, 0, -8.85), "+x", 1.3, UP, tread=.28, rise=.2125, look="stone", under=0)
    m.box((8.2, 0, -9.5), (9.6, UP, -8.2), "stone", part="landing")
    rail(m, (9.57, -9.5), (9.57, -8.2))
    rail(m, (8.2, -8.23), (9.6, -8.23))
    m.stairs((-4.5, 0, 10.35), "-x", 1.3, UP, tread=.28, rise=.2125, look="stone", under=0)
    m.box((-10.1, 0, 9.7), (-8.7, UP, 11), "stone", part="landing")
    rail(m, (-10.07, 9.7), (-10.07, 11))
    rail(m, (-10.1, 9.73), (-8.7, 9.73))


def warm(m):
    m.floor, m.area = "ground", "Warm pool"
    m.place("Warm pool", (0, WARM, -13.6), "The small pool behind the arches. Both clubs claim it, so it is tiled half and half.", loud=True)
    m.wall_x(-12, 12, -9.8, -9.5, 0, CEIL, [O(-9.6, 2.0, 0, 2.5, "arch"), O(-2.4, 2.2, 0, 2.5, "arch"), O(2.0, 2.2, 0, 2.5, "arch"), O(10.8, 1.5, 0, 2.5, "arch")], "plaster:cream")
    for x0, z0, x1, z1 in ((-5, -15.6, 5, -15), (-5, -12.2, 5, -11.6), (-5, -15, -4.4, -12.2), (4.4, -15, 5, -12.2)):
        m.box((x0, -SLAB, z0), (x1, -.3, z1), "tile:pool")
    m.water((WARM_POOL[0], WARM, WARM_POOL[1]), (WARM_POOL[2], -.14, WARM_POOL[3]))
    for x in (-7.2, 7.2):
        m.box((x - .3, 0, -13.7), (x + .3, CEIL, -13.1), "stone", part="pillar")
    m.box((-9.8, 0, -16.8), (-7.0, .5, -16.1), "wood:blue", part="bench")
    m.box((7.0, 0, -16.8), (9.8, .5, -16.1), "wood:red", part="bench")
    for x in (-8, 0, 8):
        m.lamp((x, 2.5, -13.4), 8, "#fff0d0", 1.6)


def passage(m):
    m.floor, m.area = "ground", "Long passage"
    m.place("Long passage", (0, 0, 15.6), "From the blue boat store to the red ticket hall, out of sight of the pool.", loud=True)
    look = "plaster:cream"
    m.wall_x(-12, 12, 11, 11.3, 0, CEIL, [door(-2.4, 1.8), window(2.6, 2.6), door(8.6, 1.8)], look)
    m.wall_x(-12, 12, 13.9, 14.1, 0, CEIL, [door(-9.6, 1.6), door(1.0, 1.4), door(10.4, 1.6)], look)
    m.wall_z(11.3, 13.9, -5.2, -5.0, 0, CEIL, [door(12.6, 1.2)], look)
    m.wall_z(11.3, 13.9, 5.4, 5.6, 0, CEIL, [door(12.6, 1.2)], look)
    m.box((-6.4, 0, 14.1), (-6.1, CEIL, 15.4), look)                      # Two noses of wall, so that nobody sees from end to end.
    m.box((5.0, 0, 15.6), (5.3, CEIL, S), look)
    m.area = "Snack kiosk"
    m.place("Snack kiosk", (3.2, 0, 12.8), "Toffee apples through the hatch, and a back door into the passage.")
    m.box((1.4, 0, 11.4), (4.4, 1.05, 12.0), "wood", part="counter", face="+z")
    m.area = "Float store"
    m.place("Float store", (-8.6, 0, 12.6), "Lane ropes, floats and one very large rubber ring.")
    m.box((-11.7, 0, 11.3), (-8.2, 1.9, 11.9), "wood", part="shelves", face="+z")
    for x, z in ((-8.6, 12.7), (.2, 12.7), (8.6, 12.7), (-9.0, 15.6), (4.0, 15.4)):
        m.lamp((x, 2.5, z), 6, "#ffe2b0", 1.6)


# ---------------------------------------------------------------- the two clubs

def blue(m):
    m.floor, m.area = "ground", "Blue showers"
    look = "tile:blue"
    m.place("Blue showers", (-17, 0, -12), "The Herons' bathroom: five stalls, a row of basins and a tap that never stops dripping.", loud=True)
    shell(m, BLUE_SHOWERS, 0, CEIL, look, east=[door(-13.2), door(-8.0)], skip="nws")
    for x in (-20.0, -18.0, -16.0, -14.0):
        m.box((x - .08, 0, N), (x + .08, 2.1, -14.8), look, part="stall")
    m.box((-19.6, 0, -11.8), (-15.0, 1.9, -11.4), look, part="basin wall")
    m.box((W, 0, -10.6), (-21.4, .9, -7.6), "enamel", part="basins", face="+x")
    m.lamp((-17, 2.5, -13.4), 8, "#e6f6ff", 1.6)
    m.lamp((-17, 2.5, -9.0), 7, "#e6f6ff", 1.6)

    m.area = "Blue club room"
    look = "plaster:blue"
    m.place("Blue club room", (-16, 0, 0), "Leather chairs, a bar and stairs both ways.", loud=True)
    shell(m, BLUE_CLUB, 0, CEIL, look, north=[door(-15.0)], south=[door(-15.6)], east=[door(-3.4), window(.2, 2.0), door(3.8)], skip="w")
    m.box((-20.4, 0, -4.5), (-20.28, .95, -.58), "wood", part="panel")
    m.box((W, 0, -.7), (-20.4, .95, -.58), "wood", part="panel")
    m.stairs((-21.05, 0, 4.6), "-z", 1.24, UP, tread=.28, rise=.2125, look="wood")
    m.box((-18.2, 0, -1.6), (-15.2, 1.1, -.8), "wood", part="counter", face="-z")
    m.box((-17.6, 0, 2.4), (-16.0, .8, 3.6), "wood", part="table")
    m.lamp((-16.4, 2.5, -3.2), 7, "#ffd49a")
    m.lamp((-16.4, 2.5, 2.6), 7, "#ffd49a")

    m.area = "Boat store"
    m.place("Boat store", (-16, 0, 11), "Two rowing boats on stands, oars along the wall. Nobody remembers why a swimming club has them.", loud=True)
    shell(m, BOATS, 0, CEIL, look, east=[door(8.0), door(15.5)], skip="nws")
    m.box((-20.4, 0, 8.4), (-19.2, 1.0, 12.8), "hull:blue", part="rowing boat")
    m.box((-17.0, 0, 10.0), (-15.8, 1.0, 14.4), "hull:cream", part="rowing boat")
    m.lamp((-17.8, 2.5, 9.2), 7, "#ffd49a")
    m.lamp((-17.8, 2.5, 14.6), 7, "#ffd49a")

    m.floor, m.area = "upper", "Trophy room"
    m.slab(BLUE_CLUB, CEIL, UP, [CLUB_UP], look="wood:floor")
    m.place("Trophy room", (-16, UP, 0), "Every cup the Herons ever won, and gaps where the Lobsters took theirs back.", loud=True)
    shell(m, BLUE_CLUB, UP, TOP, look, north=[door(-15.0)], south=[door(-15.0)], east=[O(-3.0, 2.0, .9, 2.2, "window"), O(3.0, 2.0, .9, 2.2, "window")], skip="w")
    m.box((-20.4, UP, .4), (-20.28, UP + .95, 3.9), "wood", part="panel")
    m.box((W, UP, 3.9), (-20.28, UP + .95, 4.02), "wood", part="panel")
    m.box((-17.8, UP, -1.4), (-14.2, UP + 1.1, -.5), "glass", part="trophy case")
    m.box((-17.8, UP, 2.2), (-14.2, UP + 1.1, 3.1), "glass", part="trophy case")
    m.lamp((-16.4, UP + 2.2, -3.4), 7, "#ffd49a")
    m.lamp((-16.4, UP + 2.2, 1.0), 7, "#ffd49a")


def red(m):
    m.floor, m.area = "ground", "Sauna"
    look = "wood:red"
    m.place("Sauna", (17, 0, -13), "Two hot little rooms of red pine, with benches in steps.", loud=True)
    shell(m, SAUNA, 0, CEIL, look, west=[door(-14.6), door(-10.4, 1.3)], skip="nes")
    m.wall_z(N, -8, 16.6, 16.8, 0, CEIL, [door(-9.8, 1.2), door(-15.6, 1.2)], look)
    m.box((19.6, 0, -15.4), (E, .9, -11.0), "wood", part="sauna bench")
    m.box((18.7, 0, -15.4), (19.6, .45, -11.0), "wood", part="sauna bench")
    m.box((13.4, 0, -13.2), (14.6, 1.0, -12.0), "stone", part="stove")
    m.lamp((14.4, 2.5, -14.6), 6, "#ffe6c4", 1.6)
    m.lamp((18.6, 2.5, -13.0), 7, "#ffe6c4", 1.7)

    m.area = "Red showers"
    look = "tile:red"
    m.place("Red showers", (16, 0, -2), "The Lobsters' bathroom: lockers down the middle, stalls against the north wall.", loud=True)
    shell(m, RED_SHOWERS, 0, CEIL, look, north=[door(14.4), door(18.6, 1.3)], south=[door(15.6)], west=[door(-5.6), door(2.6, 1.3)], skip="e")
    m.box((13.4, 0, -3.3), (17.8, 1.95, -2.7), "steel", part="lockers")
    m.box((13.4, 0, -.3), (17.0, 1.95, .3), "steel", part="lockers")
    m.box((20.28, 0, -2.7), (20.4, .95, 1.22), "wood", part="panel")
    m.box((20.4, 0, 1.1), (E, .95, 1.22), "wood", part="panel")
    m.lamp((16, 2.5, -5.2), 7, "#fff0e0", 1.6)
    m.lamp((18.8, 2.5, -1.0), 7, "#fff0e0", 1.6)

    m.area = "Ticket hall"
    look = "plaster:red"
    m.place("Ticket hall", (16.4, 0, 11), "The way in, on the red side, which the Herons have complained about for sixty years.", loud=True)
    shell(m, TICKETS, 0, CEIL, look, west=[door(7.4, 2.0), door(15.5)], skip="nes")
    m.box((15.0, 0, 8.0), (18.2, 1.05, 8.9), "wood", part="ticket desk", face="+z")
    m.box((13.8, 0, 12.6), (16.8, .5, 13.3), "wood:red", part="bench")
    m.stairs((21.05, 0, 10.0), "-z", 1.24, UP, tread=.28, rise=.2125, look="wood")
    m.lamp((16.0, 2.5, 6.2), 7, "#ffd49a")
    m.lamp((17.0, 2.5, 13.6), 8, "#ffd49a")

    m.floor, m.area = "upper", "Record office"
    m.slab(TICKETS, CEIL, UP, [RED_UP], look="wood:floor")
    m.place("Record office", (16, UP, 11), "Sixty years of disputed times in filing cabinets, and a microphone.", loud=True)
    shell(m, TICKETS, UP, TOP, look, north=[door(15.6)], west=[O(7.4, 2.4, .9, 2.2, "window"), door(14.0)], skip="es")
    m.box((20.28, UP, 5.8), (20.4, UP + .95, 9.3), "wood", part="panel")
    m.box((20.28, UP, 9.3), (E, UP + .95, 9.42), "wood", part="panel")
    m.box((14.2, UP, 10.2), (18.0, UP + 1.4, 10.8), "steel", part="filing cabinets")
    m.box((13.0, UP, 6.4), (13.8, UP + .85, 8.6), "wood", part="desk")
    m.lamp((16.0, UP + 2.2, 7.4), 7, "#ffd49a")
    m.lamp((16.6, UP + 2.2, 13.8), 7, "#ffd49a")


def roofs(m):
    m.floor, m.area = "upper", "Blue roof"
    m.slab(BLUE_SHOWERS, CEIL, UP, look="paving:roof")
    m.place("Blue roof", (-17, UP, -12), "Water tanks to crouch behind, and the back door of the trophy room.")
    m.cylinder((-19.2, UP, -14.2), 1.8, 1.8, "copper", part="tank")
    m.box((-16.2, UP, -11.6), (-13.8, UP + .7, -10.0), "steel", part="skylight")
    rail(m, (-12.03, -9.5), (-12.03, -6.5))
    m.area = "North terrace"
    m.slab(WARM_ROOM, CEIL, UP, look="paving:roof")
    m.place("North terrace", (0, UP, -13), "Sun beds above the warm pool. The diving board starts here.", loud=True)
    for x in (-8.4, 1.0, 6.4):
        m.box((x - .9, UP, -14.6), (x + .9, UP + .6, -13.9), "wood", part="sun bed")
    m.box((-2.6, UP, -12.4), (-1.0, UP + .8, -11.4), "stone", part="planter")
    for a, b in ((-12, -6), (-4, 8.2), (9.6, 12)):
        rail(m, (a, -9.53), (b, -9.53))
    m.area = "Red sun deck"
    m.slab(SAUNA, CEIL, UP, look="paving:roof")
    m.slab(RED_SHOWERS, CEIL, UP, look="paving:roof")
    m.place("Red sun deck", (17, UP, -4), "Red parasols, the sauna's chimney and the top of the slide.", loud=True)
    m.box((14.6, UP, -13.4), (16.0, UP + 1.9, -12.0), "stone", part="chimney")
    m.box((17.6, UP, -6.4), (19.8, UP + .6, -5.6), "wood", part="sun bed")
    m.box((16.4, UP, -1.6), (18.8, UP + .7, -.2), "steel", part="skylight")
    rail(m, (12.03, -9.5), (12.03, .3))
    rail(m, (12.03, 1.7), (12.03, 4))
    m.area = "Boat store roof"
    m.slab(BOATS, CEIL, UP, look="paving:roof")
    m.place("Boat store roof", (-17, UP, 12), "Where the Herons dry their flags.")
    m.box((-19.4, UP + .3, 10.4), (-14.8, UP + 1.9, 10.5), "canvas:blue", part="towels")
    rail(m, (-12.03, 6), (-12.03, 11))
    m.area = "Stand"
    m.slab(PASSAGE, CEIL, UP, look="paving:roof")
    m.place("Stand", (0, UP, 14), "Three steps of benches for race day, blue at one end and red at the other.", loud=True)
    for x0, x1, colour in ((-8.6, -1.2, "blue"), (1.2, 8.6, "red")):
        for i in range(2):
            m.box((x0, UP, 15.4 - i * 1.0), (x1, UP + .6 - i * .3, 16.4 - i * 1.0), f"wood:{colour}", part="stand")
    rail(m, (-12, 11.03), (-10.1, 11.03))
    rail(m, (-8.7, 11.03), (12, 11.03))
    m.floor = "roof"
    m.slab(BLUE_CLUB, TOP, TOP + ROOF, look="paving:roof")
    m.slab(TICKETS, TOP, TOP + ROOF, look="paving:roof")


def edges(m):
    m.floor, m.area = "around", "Outer wall"
    high = UP + 1.2
    m.box((W - .5, 0, N - .5), (0, high, N), "plaster:blue", part="outer wall")
    m.box((0, 0, N - .5), (E + .5, high, N), "plaster:red", part="outer wall")
    m.box((W - .5, 0, S), (0, high, S + .5), "plaster:blue", part="outer wall")
    m.box((0, 0, S), (TICKETS[0], high, S + .5), "plaster:red", part="outer wall")
    m.box((TICKETS[0], 0, S), (E + .5, TOP + ROOF, S + .5), "plaster:red", part="outer wall")
    for z0, z1, y in ((N, BLUE_CLUB[1], high), (BLUE_CLUB[1], BLUE_CLUB[3], TOP + ROOF), (BLUE_CLUB[3], S, high)):
        m.box((W - .5, 0, z0), (W, y, z1), "plaster:blue", part="outer wall")
    for z0, z1, y in ((N, TICKETS[1], high), (TICKETS[1], S, TOP + ROOF)):
        m.box((E, 0, z0), (E + .5, y, z1), "plaster:red", part="outer wall")
    m.floor = "unseen"
    for rect in ((W - .5, N - .5, W, S + .5), (E, N - .5, E + .5, S + .5), (W - .5, N - .5, E + .5, N), (W - .5, S, E + .5, S + .5)):
        m.edge_wall(rect, high, 9.5)


# ---------------------------------------------------------------- what the rules need

ROOMS = (("Blue showers", BLUE_SHOWERS), ("Blue club room", BLUE_CLUB), ("Boat store", BOATS), ("Sauna", SAUNA), ("Red showers", RED_SHOWERS), ("Ticket hall", TICKETS))


def starts(m):
    m.hunters = [dict(at=[x, 0.0, z], yaw=90) for x in (17.8, 19.2) for z in (12.4, 13.9, 15.4)]
    m.props = [dict(at=[x, y, z], yaw=a) for x, y, z, a in (
        (-17, 0, -9.0, 0), (-14.0, 0, 1.0, 0), (-14.0, 0, 9.2, 0), (14.2, 0, -9.4, 0), (18.8, 0, -5.4, 0), (-10.4, 0, -11.0, 0), (-15, UP, 1.0, 0), (17, UP, -8.8, 0),
        (-17, LOW, 2.6, 0), (15.2, LOW, 1.4, 0), (-10.4, 0, 7.8, 0), (7.6, 0, -6.2, 0))]
    for name, rect in ROOMS:
        m.zone(name, "interior", (rect[0], -.1, rect[1]), (rect[2], TOP if name in ("Blue club room", "Ticket hall") else CEIL, rect[3]))
    m.zone("Warm pool", "stone", (WARM_ROOM[0], -.7, WARM_ROOM[1]), (WARM_ROOM[2], CEIL, WARM_ROOM[3]))
    m.zone("Long passage", "interior", (PASSAGE[0], -.1, PASSAGE[1]), (PASSAGE[2], CEIL, PASSAGE[3]))
    for name, rect in (("Boiler room", BOILERS), ("Laundry", LAUNDRY), *(("Porthole corridor", p) for p in PORTHOLES)):
        m.zone(name, "stone", (rect[0], LOW - .1, rect[1]), (rect[2], -.2, rect[3]))
    m.zone("Baths", "plaza", m.lo, m.hi)


def objects(m):
    fill = m.scatter(5, 1.4, under_ramps=True)
    small = (MID, SMALLER, TINY)
    m.floor = "ground"
    fill("Blue deck", (-11.8, -9.3, -9.2, 9.4), 0, 2.6)
    fill("Blue deck", (-9.2, 2.2, -1.7, 9.4), 0, 2.8)
    fill("Red deck", (9.2, -7.9, 11.8, 10.8), 0, 2.6)
    fill("Red deck", (1.8, -7.9, 9.0, -2.2), 0, 2.8)
    fill("Red deck", (-1.6, 7.2, 9.0, 10.8), 0, 2.8)
    fill("Warm pool", (-11.8, -16.8, -5.2, -10), 0, 2.6)
    fill("Warm pool", (5.2, -16.8, 11.8, -10), 0, 2.6)
    fill("Warm pool", (-4.2, -14.8, 4.2, -12.4), WARM, 2.4, small)
    fill("Long passage", (-11.8, 14.2, 11.8, 16.9), 0, 2.6)
    for a, b in ((-11.8, -5.3), (-4.9, 5.3), (5.7, 11.8)):
        fill("Long passage", (a, 11.4, b, 13.8), 0, 2.4)
    for name, rect in ROOMS:
        fill(name, inner(rect), 0, 2.5)
    for name, rect in (("Blue roof", BLUE_SHOWERS), ("Trophy room", BLUE_CLUB), ("Boat store roof", BOATS), ("Red sun deck", SAUNA), ("Red sun deck", RED_SHOWERS), ("Record office", TICKETS), ("North terrace", WARM_ROOM)):
        fill(name, inner(rect), UP, 2.8)
    fill("Stand", (-11.6, 11.3, 11.6, 14.3), UP, 2.8, small)
    for name, rect in (("Boiler room", BOILERS), ("Laundry", LAUNDRY)):
        fill(name, rect, LOW, 2.6)
    for p in PORTHOLES:
        fill("Porthole corridor", p, LOW, 2.8, (SMALLER, TINY))
    fill("Deep bay", (-8.8, -5.5, -3.7, 1.8), LOW, 2.6)
    fill("Red bay", (1.7, -1.8, 7.0, 6.8), SHALLOW, 2.6)
    for x, y, z in ((-7.4, .5, 4.35), (5.4, .5, -4.25), (3.6, .85, 8.8), (5.0, .85, 8.8), (10.7, 1.1, 8.8), (1.9, 1.05, 11.7), (3.9, 1.05, 11.7), (-17.6, 1.1, -1.2), (-15.8, 1.1, -1.2), (-16.8, .8, 3.0), (15.6, 1.05, 8.45), (17.4, 1.05, 8.45),
                    (15.4, .5, 12.95), (-21.7, .9, -9.0), (13.2, LOW + .95, -3.6), (13.2, LOW + .95, -1.4), (17.0, LOW + .85, -1.0), (-17.8, LOW + 1.0, 4.9), (13.4, UP + .85, 7.0), (-16.8, UP + 1.1, -.95), (-15.0, UP + 1.1, 2.65), (20.8, .9, -14.0), (20.8, .9, -12.2), (-1.8, UP + .8, -11.9)):
        m.spot(x, y, z, TINY)
    m.thin(2.2)
