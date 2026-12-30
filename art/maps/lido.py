"""Map 8, the Coral Lido: an old open-air swimming bath by the sea, on the day its pool is let down for cleaning.

An original map. Everything turns round one stepped basin that has a shallow south end and a deep north end. The deep end
is as low as the cellars, so its doors lead straight into the pump room and the laundry. The water is in the sea, on the
south side, where a beach slopes down and one can swim round a jetty and a raft.

The west half is the mint side, for bathers: cabins, showers and laundry. The east half is the coral side, for guests:
cafe, ballroom, parlour and lockers. Floors, walls and tents say which half one is in. The hall between them is cream.

    lower   -3.0 m   the deep end, pump room, laundry, ice cellar and the passages between them
    ground   0.0 m   the terrace round the basin, halls and cabins, the beach; the sea floor is at -1.7 m
    upper    3.4 m   sun decks on the flat roofs, the lounge, the ballroom and the diving platform
"""
from layout import MID, SMALLER, TINY, Layout, Opening as O

LOW, UP, SLAB, SHALLOW = -3.0, 3.4, .35, -1.4
CEIL, TOP, ROOF, T = UP - .4, 6.2, .4, .3
W, E, N, S = -20.0, 20.0, -17.0, 23.0
OPEN, DEEP = 60, -8.0
SHORE, SEA_BED, SEA = 14.6, -1.7, -.35      # Where the sand starts to slope, how deep it gets and how high the water stands.

BASIN = [(-9, -3.5, 9, 3.5), (-7.5, -5, 7.5, 5), (-6, -6.5, 6, 6.5)]    # Three oblongs that make the stepped outline.
SLOPE = (-1.6, 1.5)                                                     # Where the floor climbs from deep to shallow.

HALL = (-4, N, 4, -10)
SHOWERS = (-12, N, -4, -10)
LOCKERS = (4, N, 12, -10)
CABINS = (W, -8, -14, 9)
CAFE = (13.5, -7, E, 2)
PARLOUR = (13.5, 2, E, 8)

PUMPS = (-5.5, -16.5, 5.5, -8.2)
LAUNDRY = (-19.7, -6, -14.4, 5.6)
CELLAR = (14.4, -6, 19.7, 4)
PASSAGES = [(-1, -8.2, 1, -6.5), (-14.4, -3.4, -9, -1.7), (5.5, -12.4, 17.2, -10.6), (15.4, -10.6, 17.2, -6)]

HALL_DOWN = (-3.7, -15.7, -2.4, -11.7)        # Holes over the stairs down, and upstairs over the stairs up.
CABINS_DOWN = (-19.7, 4.3, -15.4, 5.6)
CAFE_DOWN = (18.4, -3.1, 19.7, .7)
HALL_UP = (2.4, -15.5, 3.7, -12.0)
CAFE_UP = (18.4, -3.2, 19.7, .3)


def build():
    m = Layout("lido", "Coral Lido", (W - .5, LOW, N - .5), (E + .5, 9.5, S + .5), sun_heading=155, hunt_seconds=225,
               sky=dict(top="#1f6fc9", low="#74c3ec", haze="#ffe9c6"))
    m.reflection = dict(at=[0, 2.2, 8], lo=[-13, 0, -9], hi=[13, 12, 16])
    below(m)
    basin(m)
    terrace(m)
    hall(m)
    showers(m)
    lockers(m)
    cabins(m)
    cafe(m)
    parlour(m)
    decks(m)
    beach(m)
    edges(m)
    starts(m)
    objects(m)
    return m


# ---------------------------------------------------------------- what the houses are made of

def shell(m, rect, y0, y1, look, north=(), south=(), west=(), east=(), skip=""):
    x0, z0, x1, z1 = rect
    if "n" not in skip:
        m.wall_x(x0, x1, z0, z0 + T, y0, y1, north, look)
    if "s" not in skip:
        m.wall_x(x0, x1, z1 - T, z1, y0, y1, south, look)
    if "w" not in skip:
        m.wall_z(z0 if "n" in skip else z0 + T, z1 - T, x0, x0 + T, y0, y1, west, look)
    if "e" not in skip:
        m.wall_z(z0 if "n" in skip else z0 + T, z1 - T, x1 - T, x1, y0, y1, east, look)


def inner(rect):
    return rect[0] + T, rect[1] + T, rect[2] - T, rect[3] - T


def door(at, width=1.5):
    return O(at, width, 0, 2.4)


def window(at, width=1.6):
    return O(at, width, 1.0, 2.4, "window")


def balustrade(m, a, b, y=UP):
    m.rail((a[0], y, a[1]), (b[0], y, b[1]), look="iron")


# ---------------------------------------------------------------- below the ground

def below(m):
    m.floor, m.area = "lower", "Pump room"
    rooms = [PUMPS, LAUNDRY, CELLAR, *PASSAGES, *BASIN, (W, SHORE, E, S + .5)]
    m.box((W - .5, LOW - .5, N - .5), (E + .5, LOW, S + .5), "tile:floor")
    m.slab((W - .5, N - .5, E + .5, S + .5), LOW, -SLAB, rooms, look="tile:cellar")
    m.place("Pump room", (0, LOW, -12), "Two great boilers and a maze of pipes under the entrance hall. One door opens into the deep end.", loud=True)
    m.stairs((-3.05, LOW, -11.4), "-z", 1.24, -LOW, look="stone", under=LOW)
    for x in (.4, 3.2):
        m.box((x, LOW, -15.9), (x + 1.7, LOW + 2.0, -13.4), "copper", part="boiler")
    m.box((3.6, LOW, -9.6), (5.5, LOW + 1.0, -8.8), "iron", part="pump")
    m.lamp((-.6, LOW + 2.2, -10.4), 8, "#fff0da", 3.0)
    m.lamp((2.6, LOW + 2.2, -12.2), 7, "#fff0da", 2.4)

    m.area = "Laundry"
    m.place("Laundry", (-17, LOW, 0), "Every towel in the house comes through here, by the stairs or through the deep end.", loud=True)
    m.stairs((-15.4, LOW, 4.95), "-x", 1.24, -LOW, look="stone", under=LOW)
    m.box((-19.7, LOW, -5.4), (-18.5, LOW + .95, -2.4), "enamel", part="wash tubs", face="+x")
    m.box((-17.4, LOW, -1.4), (-15.9, LOW + .85, .4), "wood", part="table")
    m.lamp((-17, LOW + 2.2, -1), 8, "#fff0da", 3.0)

    m.area = "Ice cellar"
    m.place("Ice cellar", (16.6, LOW, 0), "Blocks of ice and tubs of lemon sorbet, under the café.", loud=True)
    m.stairs((19.05, LOW, 1.2), "-z", 1.24, -LOW, look="stone", under=LOW)
    m.box((14.4, LOW, .6), (15.4, LOW + 1.1, 3.6), "ice", part="ice blocks")
    m.box((14.4, LOW, -4.6), (15.1, LOW + 1.9, -2.0), "wood", part="shelves", face="+x")
    m.lamp((16.8, LOW + 2.2, 0), 8, "#d8f2ff", 3.0)

    m.area = "Pipe passage"
    m.place("Pipe passage", (10, LOW, -11.5), "From the pumps to the ice, with warm pipes on one side.")
    m.lamp((10, LOW + 2.2, -11.5), 7, "#fff0da", 2.4)
    m.lamp((-11.7, LOW + 2.2, -2.5), 6, "#fff0da", 2.4)


def basin(m):
    m.area = "Deep end"
    m.place("Deep end", (0, LOW, -4), "Three metres down, below the diving platform. Doors to the pumps and to the laundry.", loud=True)
    a, b = SLOPE
    m.ramp((0, LOW, a), (0, SHALLOW, b), 18, look="tile:pool", under=LOW)
    for rect in ((-9, b, 9, 3.5), (-7.5, 3.5, 7.5, 5), (-6, 5, 6, 6.5)):
        m.box((rect[0], LOW, rect[1]), (rect[2], SHALLOW, rect[3]), "tile:pool")
    for rect in ((-6, -6.5, 6, -5), (-7.5, -5, 7.5, -3.5), (-9, -3.5, 9, a)):    # What is left of the water.
        m.box((rect[0], LOW, rect[1]), (rect[2], LOW + .08, rect[3]), "water", part="pool water")
    for rect in ((-9, b, 9, 3.5), (-7.5, 3.5, 7.5, 5)):
        m.box((rect[0], SHALLOW, rect[1]), (rect[2], SHALLOW + .06, rect[3]), "water", part="pool water")
    m.area = "Shallow end"
    m.place("Shallow end", (0, SHALLOW, 3), "Ankle-deep and easy to leave: broad steps to the beach, narrow ones to the cabins.", loud=True)
    m.stairs((0, SHALLOW, 4.7), "+z", 6, -SHALLOW, look="stone", under=SHALLOW)
    m.stairs((-7.2, SHALLOW, 2.6), "-x", 1.7, -SHALLOW, look="stone", under=SHALLOW)
    m.cylinder((2.4, SHALLOW, 2.6), 1.3, 2.3, "stone", part="fountain")


# ---------------------------------------------------------------- round the basin

def terrace(m):
    m.floor, m.area = "ground", "Terrace"
    holes = [*BASIN, HALL_DOWN, CABINS_DOWN, CAFE_DOWN]
    m.slab((W - .5, N - .5, 0, 9.5), -SLAB, 0, holes, look="paving:mint")
    m.slab((0, N - .5, E + .5, 9.5), -SLAB, 0, holes, look="paving:coral")
    m.slab((W - .5, 9.5, E + .5, SHORE), -SLAB, 0, look="sand")
    m.place("West terrace", (-11.6, 0, 0), "Between the cabins and the water, with nothing but planters to hide behind.")
    m.place("East terrace", (11.6, 0, -2), "Café tables along the edge, and the slide overhead.")
    for x, z in ((-11.4, -5.6), (-11.4, 5.8), (11.2, 6.6), (11.2, -6.2)):
        m.box((x - .9, 0, z - .45), (x + .9, .75, z + .45), "stone", part="planter")
    m.box((-8.6, 0, -8.6), (-6.6, .9, -7.8), "wood", part="towel stand")
    m.box((6.4, 0, -8.8), (8.4, 1.5, -8.0), "wood", part="notice board")

    m.area = "Slide"
    m.place("Slide", (12.6, UP, 2.9), "From the ballroom's balcony straight into the shallow end.", loud=True)
    m.ramp((7.0, -1.1, 2.6), (12.4, UP, 2.6), 1.4, look="enamel")
    for i in range(5):                                                      # Closed below, where nobody could stand.
        x = 9 + i * .42
        m.box((x, 0, 1.92), (x + .42, max(.1, (x - 7.0) * 4.5 / 5.4 - 1.42), 3.28), "stone", part="under ramp")

    m.area = "Diving tower"
    m.place("Diving platform", (0, UP, -6), "The highest dive in the house. Six metres to the tiles, and everybody can see you.", loud=True)
    m.box((-1.2, UP - .2, -10), (1.2, UP, -4.9), "stone", part="platform")
    for x in (-1.05, 1.05):
        m.box((x - .15, 0, -7.2), (x + .15, UP - .2, -6.9), "stone", part="post")
        balustrade(m, (x * 1.1, -10), (x * 1.1, -5.3))


# ---------------------------------------------------------------- the entrance building

def hall(m):
    m.floor, m.area = "ground", "Entrance hall"
    look = "plaster:cream"
    m.place("Entrance hall", (0, 0, -13), "A ticket desk, a clock and doors on every side.", loud=True)
    shell(m, HALL, 0, CEIL, look, south=[O(0, 2.4, 0, 2.5, "arch")], west=[door(-11.0, 1.1)], east=[door(-15.7, 1.1)])
    m.box((-1.3, 0, -14.4), (1.3, 1.05, -13.6), "wood", part="ticket desk", face="+z")
    m.box((-2.4, 0, -15.7), (-2.28, .95, -11.7), "wood", part="panel")
    m.stairs((3.05, 0, -11.3), "-z", 1.24, UP, tread=.28, rise=.2125, look="stone")
    m.lamp((0, 2.5, -12.4), 7, "#ffeacf", 1.5)

    m.floor, m.area = "upper", "Sun lounge"
    m.slab(HALL, CEIL, UP, [HALL_UP], look="wood:floor")
    m.place("Sun lounge", (-.8, UP, -13.4), "Wicker, ferns and a wall of glass, with the diving platform outside the door.", loud=True)
    shell(m, HALL, UP, TOP, look, south=[O(0, 1.6, 0, 2.2), O(-2.7, 1.2, .8, 2.2, "window"), O(2.7, 1.2, .8, 2.2, "window")], west=[O(-13.4, 1.3, 0, 2.2)], east=[O(-10.95, 1.1, 0, 2.2)])
    m.box((2.28, UP, -15.5), (2.4, UP + .95, -11.88), "wood", part="panel")
    m.box((2.4, UP, -12.0), (3.7, UP + .95, -11.88), "wood", part="panel")
    m.box((-2.6, UP, -16.6), (-.4, UP + .8, -15.8), "wood", part="sofa", face="+z")
    m.lamp((-.6, UP + 2.2, -13.6), 7, "#ffeacf", 2.8)
    m.floor = "roof"
    m.slab(HALL, TOP, TOP + ROOF, look="paving:roof")


def showers(m):
    m.floor, m.area = "ground", "Showers"
    look = "tile:mint"
    m.place("Showers", (-8, 0, -13.5), "Four tiled stalls and always one tap dripping.", loud=True)
    shell(m, SHOWERS, 0, CEIL, look, south=[door(-9.6), window(-6.2)], west=[door(-14.6)], skip="e")
    for x in (-10.0, -8.0, -6.0):
        m.box((x - .08, 0, -16.7), (x + .08, 2.1, -14.6), look, part="stall")
    m.box((-7.4, 0, -12.6), (-5.4, .5, -11.9), "wood", part="bench")
    m.lamp((-8, 2.5, -12.8), 7, "#ffeacf", 1.5)
    m.floor = "upper"
    m.slab(SHOWERS, CEIL, UP, look="paving:roof")


def lockers(m):
    m.floor, m.area = "ground", "Locker room"
    look = "tile:coral"
    m.place("Locker room", (8, 0, -13.5), "Rows of numbered lockers with gaps to slip through.", loud=True)
    shell(m, LOCKERS, 0, CEIL, look, south=[door(9.6), window(6.2)], east=[door(-14.6)], skip="w")
    for z, a, b in ((-14.9, 5.6, 8.6), (-12.9, 7.2, 10.2)):
        m.box((a, 0, z - .3), (b, 1.95, z + .3), "steel", part="lockers")
    m.lamp((8, 2.5, -13.9), 7, "#ffeacf", 1.5)
    m.floor = "upper"
    m.slab(LOCKERS, CEIL, UP, look="paving:roof")


# ---------------------------------------------------------------- west and east

def cabins(m):
    m.floor, m.area = "ground", "Changing cabins"
    look = "timber:mint"
    m.place("Changing cabins", (-17, 0, -2), "A row of narrow cabins along one corridor. Half the doors stand open.", loud=True)
    shell(m, CABINS, 0, CEIL, look, north=[door(-15.6, 1.3)], south=[door(-15.6, 1.3)], east=[door(-5.6), door(.2), door(6.8)])
    for z in (-7.7, -5.4, -3.1, -.8, 1.5):                                  # Cabins on the wall side of the corridor.
        if z > -7:
            m.box((-19.7, 0, z - .06), (-17.3, 2.2, z + .06), "wood:mint", part="cabin wall")
    for z in (-6.5, -4.2, -1.9, .4):
        m.box((-17.36, 0, z - 1.05), (-17.24, 2.2, z - .1), "wood:coral", part="cabin front")
    m.box((-19.7, 0, 4.18), (-15.4, .95, 4.3), "wood", part="panel")
    m.lamp((-15.8, 2.5, -3.4), 7, "#ffeacf", 3.0)
    m.lamp((-16.4, 2.5, 3.0), 7, "#ffeacf", 3.0)
    m.floor = "upper"
    m.slab(CABINS, CEIL, UP, look="paving:roof")


def cafe(m):
    m.floor, m.area = "ground", "Café"
    look = "plaster:coral"
    m.place("Café", (16.4, 0, -3), "A curved counter, a mirror and the day's papers.", loud=True)
    shell(m, CAFE, 0, CEIL, look, north=[door(16.0)], west=[O(-4.6, 2.0, 0, 2.5, "arch"), window(-1.2, 2.2)], south=[door(15.6, 1.4)])
    m.box((14.4, 0, -2.4), (16.4, 1.1, -1.6), "wood", part="counter", face="-z")
    m.box((18.28, 0, -3.1), (18.4, .95, .1), "wood", part="panel")
    m.stairs((19.05, 0, 1.0), "-z", 1.24, UP, tread=.28, rise=.2125, look="wood")
    m.box((14.6, 0, -.2), (15.8, .8, .8), "wood", part="café table")
    m.lamp((16.2, 2.5, -3.4), 7, "#ffeacf", 1.5)

    m.floor, m.area = "upper", "Ballroom"
    m.slab(CAFE, CEIL, UP, [CAFE_UP], look="wood:floor")
    m.box((18.28, UP, -3.2), (18.4, UP + .95, .3), "wood", part="panel")
    m.box((18.28, UP, .3), (19.7, UP + .95, .42), "wood", part="panel")
    m.place("Ballroom", (16.4, UP, -2.6), "Tea dances on Sundays. A bandstand at one end and a balcony over the pool.", loud=True)
    shell(m, CAFE, UP, TOP, look, north=[O(15.0, 1.3, 0, 2.2)], west=[O(-4.4, 1.4, 0, 2.2), O(-1.4, 1.4, 0, 2.2)], south=[O(15.8, 1.4, 0, 2.2)])
    m.box((17.2, UP, -6.7), (19.7, UP + .3, -4.6), "wood", part="bandstand")
    m.lamp((16.6, UP + 2.2, -2.4), 7, "#ffeacf", 1.8)
    m.floor = "roof"
    m.slab(CAFE, TOP, TOP + ROOF, look="paving:roof")


def parlour(m):
    m.floor, m.area = "ground", "Ice cream parlour"
    look = "plaster:coral"
    m.place("Ice cream parlour", (16.4, 0, 5), "Twelve flavours behind glass and a hatch to the beach.", loud=True)
    shell(m, PARLOUR, 0, CEIL, look, south=[door(15.4), window(18.2, 1.8)], west=[door(5.4, 1.7)], skip="n")
    m.box((16.2, 0, 4.4), (19.0, 1.1, 5.2), "enamel", part="ice counter", face="-x")
    m.lamp((16.0, 2.5, 5.8), 7, "#ffeacf", 2.0)
    m.floor, m.area = "upper", "Tea terrace"
    m.slab(PARLOUR, CEIL, UP, look="paving:roof")
    m.stairs((14.4, 0, 14.12), "-z", 1.4, UP, look="stone", under=0)
    m.box((13.7, 0, 8.0), (15.1, UP, 9.32), "stone", part="landing")
    m.place("Tea terrace", (16.6, UP, 5), "The parlour's roof, with stairs from the beach.")


def decks(m):
    m.floor, m.area = "upper", "West sun deck"
    m.place("West sun deck", (-17, UP, 0), "Deck chairs in two rows on the cabins' roof.", loud=True)
    m.stairs((-17.0, 0, 14.12), "-z", 1.4, UP, look="stone", under=0)
    m.box((-17.7, 0, 9.0), (-16.3, UP, 9.32), "stone", part="landing")
    for z in (-4.4, 1.0):
        m.box((-18.4, UP, z - .35), (-16.6, UP + .6, z + .35), "wood", part="sun bed")
    balustrade(m, (-14.03, -8), (-14.03, 9))
    balustrade(m, (W + .03, -8), (W + .03, 9))
    balustrade(m, (W, 8.97), (-17.7, 8.97))
    balustrade(m, (-16.3, 8.97), (-14, 8.97))
    m.area = "North sun decks"
    m.place("Shower roof", (-8, UP, -13.5), "Water tanks to crouch behind, and a bridge to the west deck.")
    m.place("Locker roof", (8, UP, -13.5), "Skylights, pigeons and a bridge to the ballroom.")
    m.cylinder((-9.4, UP, -14.6), 1.7, 1.8, "copper", part="tank")
    m.box((6.8, UP, -14.8), (9.2, UP + .7, -13.2), "steel", part="skylight")
    m.box((-15.6, UP - .2, -11.4), (-12, UP, -10.1), "stone", part="bridge")
    m.box((-15.6, UP - .2, -10.1), (-14.3, UP, -8), "stone", part="bridge")
    m.box((12, UP - .2, -11.4), (15.6, UP, -10.1), "stone", part="bridge")
    m.box((14.3, UP - .2, -10.1), (15.6, UP, -7), "stone", part="bridge")
    balustrade(m, (-12, -10.03), (-1.2, -10.03))
    balustrade(m, (1.2, -10.03), (12, -10.03))
    m.area = "Balcony"
    m.box((11.7, UP - .2, -6.2), (13.5, UP, 4.4), "stone", part="balcony")
    balustrade(m, (11.73, -6.2), (11.73, 1.9))
    balustrade(m, (11.7, 4.37), (13.5, 4.37))
    balustrade(m, (11.7, -6.17), (13.5, -6.17))
    balustrade(m, (13.53, 4.4), (13.53, 8))
    balustrade(m, (15.1, 7.97), (E, 7.97))


# ---------------------------------------------------------------- the beach

def beach(m):
    m.floor, m.area = "ground", "Beach"
    m.place("Beach", (3.2, 0, 13.4), "Warm sand from the terrace down to the water, with striped tents on it.", loud=True)
    for x, look in ((-12.2, "canvas:mint"), (-6.4, "canvas:mint"), (5.4, "canvas:coral"), (17.8, "canvas:coral")):    # Open towards the pool, with a slit behind.
        m.box((x - 1.3, 0, 11.2), (x - 1.2, 2.2, 13.8), look, part="tent side")
        m.box((x + 1.2, 0, 11.2), (x + 1.3, 2.2, 13.8), look, part="tent side")
        m.box((x - 1.2, 0, 13.7), (x + .1, 2.2, 13.8), look, part="tent back")
        m.pyramid((x - 1.5, 11.0, x + 1.5, 14.0), 2.2, 1.0, look=look)
    m.area = "Lookout"
    m.place("Lookout", (10.4, 1.8, 13.2), "The lifeguard's platform. One look covers the beach, the jetty and the shallow end.", loud=True)
    m.box((9.4, 1.6, 12.2), (11.4, 1.8, 14.2), "planks", part="stage")
    for x in (9.5, 11.3):
        for z in (12.3, 14.1):
            m.box((x - .1, 0, z - .1), (x + .1, 1.6, z + .1), "wood", part="post")
    m.stairs((10.4, 0, 9.8), "+z", 1.2, 1.8, look="wood", under=0)
    m.area = "Paddling pool"
    m.place("Paddling pool", (-1.0, 0, 11.8), "A hand deep, for the smallest guests.")
    m.box((-3.0, 0, 10.8), (1.0, .06, 12.8), "water", part="paddling water")

    m.area = "The sea"
    m.place("The sea", (-9, SEA_BED, 21), "Up to the chin beside the jetty. The one place to swim, and the one place where nobody can shoot from below the surface.", loud=True)
    m.box((W - .5, LOW, S), (E + .5, SEA_BED, S + .5), "sand")
    m.box((W, LOW, 18.8), (E, SEA_BED, S), "sand:wet")
    m.ramp((0, SEA_BED, 18.8), (0, 0, SHORE), E - W, look="sand", under=LOW)
    m.water((-OPEN, DEEP, SHORE), (OPEN, SEA, S + OPEN))                     # It goes on far beyond the floats, so that nobody sees where it stops.
    m.area = "Jetty"
    m.place("Jetty", (0, .2, 20), "Planks on posts, with just enough room to float underneath.", loud=True)
    m.box((-1.2, 0, 13.6), (1.2, .2, 21.6), "planks", part="jetty")
    for z in (16.4, 18.9, 21.4):
        for x in (-1.05, 1.05):
            m.box((x - .1, LOW, z - .1), (x + .1, 0, z + .1), "wood", part="post")
    m.box((8.6, SEA - .12, 19.0), (11.2, SEA + .16, 21.2), "planks", part="raft")
    m.ramp((9.9, -1.0, 17.0), (9.9, SEA + .16, 19.0), 1.3, look="planks", under=SEA_BED)                  # A gangway under water, to walk up on.
    m.place("Raft", (9.9, SEA + .16, 20.1), "Anchored where the bathers turn round.")
    for x, z, w in ((-15.4, 19.6, 2.4), (-12.6, 21.4, 1.8), (15.8, 18.2, 2.2)):
        m.box((x - w / 2, SEA_BED - .2, z - .9), (x + w / 2, .55, z + .9), "stone:rock", part="rock")


def edges(m):
    m.floor, m.area = "around", "Sea wall"
    high = 2.8
    wall = dict(look="plaster:cream", part="sea wall")
    m.box((W - .5, 0, N - .5), (E + .5, high, N), **wall)
    m.box((W - .5, -SLAB, N), (W, high, SHORE), **wall)
    m.box((W - .5, LOW, SHORE), (W, 1.2, S + .5), "stone:rock", part="breakwater")
    m.box((E, -SLAB, N), (E + .5, high, SHORE), **wall)
    m.box((E, LOW, SHORE), (E + .5, 1.2, S + .5), "stone:rock", part="breakwater")
    m.floor = "ground"
    m.area = "Towel yard"
    m.place("Towel yard", (-16.4, 0, -12.6), "White towels on long lines, behind the showers.", loud=True)
    m.box((-18.6, .3, -13.0), (-15.0, 2.0, -12.9), "canvas:cream", part="towels")
    m.box((-18.0, .3, -10.6), (-15.6, 2.0, -10.5), "canvas:mint", part="towels")
    m.area = "Palm garden"
    m.place("Palm garden", (16.2, 0, -12.6), "Raised beds and three palms behind the café.", loud=True)
    m.box((14.2, 0, -14.4), (18.0, .8, -13.0), "stone", part="planter")
    m.box((17.6, 0, -10.8), (19.4, .8, -9.2), "stone", part="planter")
    m.floor = "unseen"
    for rect, y in (((W - .5, N - .5, W, SHORE), high), ((E, N - .5, E + .5, SHORE), high), ((W - .5, N - .5, E + .5, N), high),
                    ((W - .5, SHORE, W, S + .5), 1.2), ((E, SHORE, E + .5, S + .5), 1.2), ((W - .5, S, E + .5, S + .5), SEA_BED)):
        m.edge_wall(rect, y, 9.5)


# ---------------------------------------------------------------- what the rules need

def starts(m):
    m.hunters = [dict(at=[x, 0.0, z], yaw=180) for x in (-1.5, 0, 1.5) for z in (-12.6, -11.4)]
    m.props = [dict(at=[x, y, z], yaw=a) for x, y, z, a in (
        (-16, 0, -5.6, 0), (-16, 0, 7.6, 0), (16, 0, -4.4, 0), (15.2, 0, 6.6, 0), (-17, UP, 4.4, 0), (16.4, UP, -1.6, 0), (16.8, UP, 5.6, 0), (-9.4, 0, 12.4, 0),
        (13.0, 0, 13.4, 0), (-16.6, LOW, 1.8, 0), (17, LOW, -4.4, 0), (-4, SHALLOW, 2.8, 0))]
    for name, rect, y0, y1 in (("Entrance hall", HALL, -.1, TOP), ("Showers", SHOWERS, -.1, CEIL), ("Locker room", LOCKERS, -.1, CEIL), ("Changing cabins", CABINS, -.1, CEIL),
                               ("Café", CAFE, -.1, TOP), ("Ice cream parlour", PARLOUR, -.1, CEIL)):
        m.zone(name, "interior", (rect[0], y0, rect[1]), (rect[2], y1, rect[3]))
    for name, rect in (("Pump room", PUMPS), ("Laundry", LAUNDRY), ("Ice cellar", CELLAR), *(("Pipe passage", p) for p in PASSAGES)):
        m.zone(name, "stone", (rect[0], LOW - .1, rect[1]), (rect[2], -.2, rect[3]))
    m.zone("Lido", "harbor", m.lo, m.hi)
    m.sound("fountain", (2.4, SHALLOW + 1.6, 2.6))


def objects(m):
    fill = m.scatter(11, 1.12, under_ramps=True)
    small = (MID, SMALLER, TINY)
    m.floor = "ground"
    fill("West terrace", (-13.8, -9.8, -9.2, 9.3), 0, 2.8)
    fill("East terrace", (9.2, -9.8, 13.3, 9.3), 0, 2.8)
    fill("North terrace", (-9, -9.8, 9, -6.8), 0, 2.6)
    fill("South terrace", (-9, 6.8, 9, 9.4), 0, 2.6)
    fill("Beach", (-19.8, 9.7, 19.8, 14.4), 0, 2.8)
    fill("Jetty", (-1.0, 14.6, 1.0, 21.4), .2, 2.2, (SMALLER, TINY))
    fill("Raft", (8.7, 19.1, 11.1, 21.1), SEA + .16, 1.3, (SMALLER, TINY))
    fill("Towel yard", (-19.8, -16.8, -12.2, -8.2), 0, 2.8)
    fill("Palm garden", (12.2, -16.8, 19.8, -7.2), 0, 2.8)
    for name, rect in (("Entrance hall", HALL), ("Showers", SHOWERS), ("Locker room", LOCKERS), ("Changing cabins", CABINS), ("Café", CAFE), ("Ice cream parlour", PARLOUR)):
        fill(name, inner(rect), 0, 2.3)
    for name, rect in (("Sun lounge", HALL), ("Shower roof", SHOWERS), ("Locker roof", LOCKERS), ("West sun deck", CABINS), ("Ballroom", CAFE), ("Tea terrace", PARLOUR)):
        fill(name, inner(rect), UP, 2.5)
    fill("Balcony", (11.8, -6, 13.4, 1.6), UP, 2.4, small)
    for name, rect in (("Pump room", PUMPS), ("Laundry", LAUNDRY), ("Ice cellar", CELLAR)):
        fill(name, rect, LOW, 2.4)
    for p in PASSAGES[1:]:
        fill("Pipe passage", p, LOW, 2.8, (SMALLER, TINY))
    fill("Deep end", (-7.4, -6.3, 7.4, -1.8), LOW + .08, 2.6)
    fill("Shallow end", (-8.8, 1.6, 8.8, 4.6), SHALLOW + .06, 2.6)
    for x, y, z in ((-.7, 1.05, -14), (.8, 1.05, -14), (14.9, 1.1, -2), (15.9, 1.1, -2), (15.2, .8, .3), (17.0, 1.1, 4.8), (18.3, 1.1, 4.8), (-16.6, LOW + .85, -.5), (-11.4, .75, -5.6), (-11.4, .75, 5.8),
                    (11.2, .75, 6.6), (11.2, .75, -6.2), (-7.6, .9, -8.2), (15.6, .8, -13.7), (17.2, .8, -13.7), (18.5, .8, -10.0), (-19, LOW + .95, -4.0), (10.2, 1.8, 13.4)):
        m.spot(x, y, z, TINY)
    m.thin(1.9)
