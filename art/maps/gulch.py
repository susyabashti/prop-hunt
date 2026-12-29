"""Map 5, Redrock Gulch: a Wild West town at sundown, in memory of de_westwood by Nathaniel "Nipper" Miller.

What makes the old map what it is stands where it always stood. One street bends round a corner. The sheriff looks down
both ends of it from the outside of the bend, over the gallows. Up the north end are the saloon, the barber, the white
house and the graveyard, opposite the stable with its balcony, the dark house and the barn. Along the east end are the
bank, the log house with its balcony and the grocer, opposite the hotel, the general store and the water tower, and the
gate with the skull. The rooms, the ways over the roofs, the cellars and the mine are our own.

    lower   -3.0 m   the old mine, three cellars and the robbers' tunnel that joins them
    ground   0.0 m   streets, yards, stable and barn; boardwalks and floors indoors are 0.2 m higher
    upper    3.4 m   rooms upstairs, balconies, flat roofs behind false fronts, and planks from one to the next
"""
from layout import ANY, MID, SMALLER, TINY, Layout, Opening as O

LOW, UP, SLAB, FL = -3.0, 3.4, .35, .2
TOP, CEIL = 5.9, UP - .35           # Where the walls upstairs end, and the ceiling of the ground floor.
ROOF = .4                           # How thick a roof is. The game keeps its light at points half a metre apart, and one of them has to lie inside.
T = .3                              # How thick a wall of boards is.
W, E, N, S = -25.0, 25.0, -23.0, 21.5

SALOON = (W, -4.5, -16, 5)
BARBER = (W, -10.5, -16, -4.5)
UNDERTAKER = (W, -18.5, -16, -12.3)
SHERIFF = (W, 9, -17, 17)
BANK = (-13, 14, -4, S)
ASSAY = (-4, 14, 5, S)
GROCER = (7, 14, 17, S)
STABLE = (-6, -6, 4, 3)
HOUSE = (-6, -13, 1, -8)
BARN = (-6, -22, 3, -14.5)
HOTEL = (5.5, -6, 13, 3)
STORE = (14.8, -4.5, 20, 2.5)

# Below the ground.
SALOON_CELLAR = (-24.6, -4.1, -16.4, 4.7)
VAULT = (-12.6, 14.5, -4.4, 21.2)
HOTEL_CELLAR = (6, -5.7, 12.7, 2.6)
MINE = (9.2, -20.5, 20.4, -13)
TUNNELS = [(-23.4, 4.7, -21.6, 16.3), (-21.6, 14.5, -12.6, 16.3), (-6.8, 8.0, -5.0, 14.5), (-5.0, 8.0, 9.0, 9.8), (7.2, 2.6, 9.0, 8.0), (9.2, -13, 11.2, -5.7), (20.4, -20.5, 23.4, -17)]
ADIT = (21, -17, 23.4, -10)                    # The way down into the mine, open to the yard.
HATCH = (-23.1, 14.9, -21.9, 16.1)             # The hole in the floor of the south cell.
SALOON_DOWN = (-23.0, 3.4, -18.9, 4.7)         # Holes over the stairs down, and upstairs over the stairs up.
BANK_DOWN = (-10.1, 19.9, -6.0, 21.2)
HOTEL_DOWN = (11.4, -3.7, 12.7, .4)
SALOON_UP = (-21.8, 3.4, -18.0, 4.7)
UNDERTAKER_UP = (-21.8, -13.9, -18.0, -12.6)
ASSAY_UP = (-.6, 19.9, 3.2, 21.2)
GROCER_UP = (8.9, 19.9, 12.7, 21.2)
HOTEL_UP = (11.4, -2.5, 12.7, 1.3)
STABLE_UP = (-1.8, -5.7, 2.3, -4.4)
HAY_DROP = (-3.6, -1.6, -1.6, .4)              # Where hay is thrown down from the loft.


def build():
    m = Layout("gulch", "Redrock Gulch", (W - .5, LOW, N - .5), (E + .5, 9.0, S + .5), sun_heading=222, hunt_seconds=270, sky=dict(top="#5a78bd", low="#b08ec0", haze="#ffb3a0"))  # Twelve houses take longer to search.
    m.reflection = dict(at=[0, 2.2, 8.5], lo=[-16, 0, 3], hi=[20, 12, 14])  # The street. The middle of the map is inside the dark stable.
    below(m)
    street(m)
    sheriff(m)
    saloon(m)
    barber(m)
    undertaker(m)
    graveyard(m)
    bank(m)
    assay(m)
    grocer(m)
    stable(m)
    house(m)
    barn(m)
    hotel(m)
    store(m)
    tower(m)
    yard(m)
    edges(m)
    starts(m)
    objects(m)
    return m


# ---------------------------------------------------------------- what the houses are made of

def shell(m, rect, y0, y1, look, north=(), south=(), west=(), east=(), skip=""):
    """Four outer walls of boards. The long ones run through at the corners."""
    x0, z0, x1, z1 = rect
    if "n" not in skip:
        m.wall_x(x0, x1, z0, z0 + T, y0, y1, north, look)
    if "s" not in skip:
        m.wall_x(x0, x1, z1 - T, z1, y0, y1, south, look)
    if "w" not in skip:
        m.wall_z(z0 + T, z1 - T, x0, x0 + T, y0, y1, west, look)
    if "e" not in skip:
        m.wall_z(z0 + T, z1 - T, x1 - T, x1, y0, y1, east, look)


def inner(rect):
    return rect[0] + T, rect[1] + T, rect[2] - T, rect[3] - T


def floor(m, rect, holes=()):
    m.slab(inner(rect), 0, FL, holes, look="wood:floor")


def ceiling(m, rect, holes=(), look="wood:floor"):
    m.slab(rect, CEIL, UP, holes, look=look)


def door(at, width=1.4, sill=FL):
    """Doors stand open. A wall begins on the ground, and the floor behind it is a step higher."""
    return O(at, width, 0, 2.45 + (0 if sill else -.1))


def window(at, width=1.3):
    return O(at, width, 1.1, 2.35, "window")


def upper_window(at, width=1.2):
    return O(at, width, .85, 2.05, "window")


def false_front(m, axis, a, b, c0, c1, top, openings=(), look="timber:white"):
    """The tall front that makes a low house look grand. It hides whoever is on the roof."""
    (m.wall_x if axis == "x" else m.wall_z)(a, b, c0, c1, UP, top, openings, look, part="false front")


def parapet(m, axis, a, b, c0, c1, openings=(), look="timber:white", high=.85):
    (m.wall_x if axis == "x" else m.wall_z)(a, b, c0, c1, UP, UP + high, openings, look)


def porch(m, rect, side, look="shingle", every=2.6, top=3.36, roof=True):
    """A boardwalk with a leaning roof of shingles on posts, which can be walked on. `side` is where the street is."""
    x0, z0, x1, z1 = rect
    m.box((x0, 0, z0), (x1, FL, z1), "planks:walk", part="boardwalk")
    along_x = side in "ns"
    a, b = (x0, x1) if along_x else (z0, z1)
    n = max(1, round((b - a) / every))
    edge = {"n": z0 + .15, "s": z1 - .15, "w": x0 + .15, "e": x1 - .15}[side]
    for i in range(n + 1):
        p = a + .15 + (b - a - .3) * i / n
        x, z = (p, edge) if along_x else (edge, p)
        m.box((x - .08, FL, z - .08), (x + .08, 2.6, z + .08), "wood:trim", part="post")
    if roof:
        mid = (a + b) / 2
        low, high = {"n": ((mid, 2.76, z0), (mid, top, z1)), "s": ((mid, 2.76, z1), (mid, top, z0)), "w": ((x0, 2.76, mid), (x1, top, mid)), "e": ((x1, 2.76, mid), (x0, top, mid))}[side]
        m.ramp(low, high, b - a, thick=.14, look=look)


def sign(m, lo, hi, says):
    m.box(lo, hi, "paint:sign", solid=False, part="sign", says=says)


def flight(m, foot, way, y=FL, width=1.24, rise=None, **k):
    return m.stairs((foot[0], y, foot[1]), way, width, rise or UP - y, look="wood", **k)


# ---------------------------------------------------------------- below the ground

def below(m):
    m.floor, m.area = "lower", "The old mine"
    rooms = [SALOON_CELLAR, VAULT, HOTEL_CELLAR, MINE, *TUNNELS, ADIT]
    m.box((W - .5, LOW - .5, N - .5), (E + .5, LOW, S + .5), "earth:floor")
    m.slab((W - .5, N - .5, E + .5, S + .5), LOW, -SLAB, rooms, look="earth")
    m.place("The old mine", (14.5, LOW, -16.5), "They stopped digging years ago, but the ore carts are still here. In from the yard, out through the hotel's cellar.", loud=True)
    m.ramp((22.2, LOW, -17), (22.2, 0, -10), 2.4, look="earth:floor", under=LOW)
    for x in (12.4, 16.4):
        for z in (-18.4, -15.2):
            m.box((x - .2, LOW, z - .2), (x + .2, -SLAB, z + .2), "wood:trim", part="pit prop")
    m.box((13.2, LOW, -20.5), (15.6, LOW + 1.1, -19.3), "stone:ore", part="ore heap")
    m.box((18.6, LOW, -14.4), (20.4, LOW + .9, -13.0), "stone:ore", part="ore heap")
    m.lamp((14.4, LOW + 2.1, -16.8), 8, "#ffd6a0", 4.5)

    m.area = "Hotel cellar"
    m.place("Hotel cellar", (9, LOW, -1.6), "Potatoes, preserves and a door that nobody at the hotel talks about.")
    m.stairs((12.05, LOW, .8), "-z", 1.24, FL - LOW, look="wood", under=LOW)
    m.box((6, LOW, -5.7), (8.4, LOW + 1.9, -5.0), "wood", part="shelves", face="+z")
    m.box((6, LOW, -2.6), (6.8, LOW + .9, .4), "wood", part="counter", face="+x")
    m.lamp((9.2, LOW + 2.1, -1.4), 7)

    m.area = "Robbers' tunnel"
    m.place("Robbers' tunnel", (2, LOW, 8.9), "Dug from the hotel to the bank, and by the look of it only just in time.", loud=True)
    m.lamp((1.6, LOW + 2.0, 8.9), 7, "#ffd6a0", 2.2)
    m.lamp((-17.0, LOW + 2.0, 15.4), 7, "#ffd6a0", 2.2)

    m.area = "Bank vault"
    m.place("Bank vault", (-9, LOW, 17), "Shelves of strongboxes under the bank, with a hole in two of its walls.", loud=True)
    m.stairs((-5.6, LOW, 20.55), "-x", 1.24, FL - LOW, look="stone", under=LOW)
    m.box((-12.6, LOW, 17.6), (-11.8, LOW + 1.9, 20.6), "iron", part="vault shelves", face="+x")
    m.box((-9.6, LOW, 14.5), (-7.4, LOW + 1.9, 15.2), "iron", part="vault shelves", face="+z")
    m.box((-9.4, LOW, 17.4), (-7.8, LOW + .85, 18.4), "wood", part="table")
    m.lamp((-8.6, LOW + 2.1, 17.0), 8)

    m.area = "Saloon cellar"
    m.place("Saloon cellar", (-20, LOW, 0), "Whiskey, beer and an old roulette table. The tunnel goes on to the sheriff's cell, of all places.", loud=True)
    m.stairs((-18.5, LOW, 4.05), "-x", 1.24, FL - LOW, look="wood", under=LOW)
    m.box((-24.6, LOW, -4.1), (-20.8, LOW + 1.7, -2.6), "wood", part="tuns", face="+z")
    m.box((-17.2, LOW, -3.0), (-16.4, LOW + .9, .4), "wood", part="counter", face="-x")
    m.box((-21.4, LOW, -.6), (-19.2, LOW + .85, .6), "wood", part="table")
    m.lamp((-20.4, LOW + 2.1, 1.4), 8, strength=1.7)


# ---------------------------------------------------------------- the street

def street(m):
    m.floor, m.area = "ground", "Main street"
    holes = [ADIT, HATCH, SALOON_DOWN, BANK_DOWN, HOTEL_DOWN]
    m.slab((W - .5, N - .5, E + .5, S + .5), -SLAB, 0, holes, look="earth:street")
    m.place("Main street", (3, 0, 8.6), "Cracked earth from the gallows to the skull gate. Fast to cross, with a hundred windows looking on.", loud=True)
    m.place("North street", (-10.4, 0, -7), "Past the saloon and the stable, up to the graveyard.")
    m.box((-10.8, 0, -11.0), (-8.9, 1.1, -7.4), "wood", part="wagon")                                       # The covered wagon.
    m.box((-10.75, 1.1, -10.9), (-8.95, 2.5, -7.5), "canvas:cream", part="wagon cover")
    m.place("Covered wagon", (-9.8, 0, -9.2), "Somebody was about to leave. It breaks the long view up the street.", loud=True)
    m.box((17.9, 0, 8.2), (20.9, .95, 9.9), "wood", part="cart")
    m.box((11.2, 0, 8.2), (13.6, .7, 9.2), "wood", part="trough")                                          # Horses drink here.
    m.box((11.3, .5, 8.3), (13.5, .62, 9.1), "water", part="trough water", solid=False)
    m.box((-13.4, 0, -1.2), (-12.6, .7, 1.4), "wood", part="trough")
    for x0, x1, z in ((-1.6, .8, 11.4), (8.6, 11.0, 5.9)):                                                  # Rails to tie a horse to.
        m.rail((x0, 0, z), (x1, 0, z), 1.0, look="wood")
    m.rail((-12.9, 0, -15.6), (-12.9, 0, -13.4), 1.0, look="wood")

    m.area = "Gallows"
    x0, z0, x1, z1, top = -11.0, 5.6, -7.6, 8.6, 1.4
    m.place("Gallows", (-9.3, 1.4, 7.0), "Only sacks of flour hang here these days. The best place in town to see who is coming, and to be seen.", loud=True)
    m.box((x0, top - .15, z0), (x1, top, z1), "planks:walk", part="stage")
    for x in (x0 + .15, x1 - .15):
        for z in (z0 + .15, z1 - .15):
            m.box((x - .14, 0, z - .14), (x + .14, top - .15, z + .14), "wood:trim", part="post")
    m.stairs((-9.3, 0, z1 + 1.8), "-z", 1.4, top, look="wood", under=0)
    for x in (x0 + .3, x1 - .3):
        m.box((x - .1, top, z0 + .1), (x + .1, top + 3.0, z0 + .3), "wood:trim", part="gallows post")
    m.box((x0 + .1, top + 3.0, z0 + .08), (x1 - .1, top + 3.22, z0 + .32), "wood:trim", part="gallows beam")
    m.box((-9.6, top + 1.1, z0 - .1), (-9.0, top + 2.0, z0 + .5), "canvas:cream", solid=False, part="sack")
    m.rail((x0 + .03, top, z0 + .4), (x0 + .03, top, z1), look="wood")
    m.rail((x1 - .03, top, z0 + .4), (x1 - .03, top, z1), look="wood")
    for a, b in ((x0, -10.05), (-8.55, x1)):
        m.rail((a, top, z1 - .03), (b, top, z1 - .03), look="wood")


# ---------------------------------------------------------------- the west side

def sheriff(m):
    m.floor, m.area = "ground", "Sheriff"
    look = "timber:plum"
    x0, z0, x1, z1 = SHERIFF
    m.place("Sheriff", (-19, FL, 13), "His desk, two cells, and a hole in the floor of one that he has not noticed yet.", loud=True)
    shell(m, SHERIFF, 0, CEIL, look, north=[door(-18.0, 1.2)], south=[door(-19.2, 1.3)], east=[door(11.4, 1.5), window(14.8, 1.6)])
    floor(m, SHERIFF, [HATCH])
    # The cells, behind bars that eyes and shots go through.
    bars = dict(look="iron:bars", see_through=True, part="bars")
    for a, b in ((9.3, 10.6), (11.9, 14.2), (15.5, 16.7)):
        m.box((-21.3, FL, a), (-21.2, CEIL, b), **bars)
    for a, b in ((10.6, 11.9), (14.2, 15.5)):
        m.box((-21.3, 2.3, a), (-21.2, CEIL, b), **bars)
    m.box((-24.7, FL, 13.0), (-21.2, CEIL, 13.15), look, part="cell wall")
    m.box((-24.7, FL, 9.3), (-24.0, FL + .5, 11.3), "wood", part="cell bed")
    m.box((-24.7, FL, 13.3), (-24.0, FL + .5, 14.7), "wood", part="cell bed")
    m.box((-19.9, FL, 13.4), (-19.0, FL + .8, 15.2), "wood", part="desk", face="+x")
    m.box((-17.9, FL, 16.0), (-17.3, FL + 1.9, 16.7), "wood", part="gun rack", face="-x")
    m.lamp((-19.2, 2.5, 12.8), 6)
    m.lamp((-23.0, 2.5, 12.2), 4.5)
    porch(m, (-17, 9, -15.2, 17), "e")
    sign(m, (-15.2, 2.8, 11.6), (-15.1, 3.5, 14.4), "SHERIFF")

    m.floor, m.area = "upper", "Sheriff's roof"
    ceiling(m, SHERIFF, look="wood:roof")
    m.place("Sheriff's roof", (-21, UP, 13), "The view everybody remembers: the gallows below and both ends of the street.", loud=True)
    parapet(m, "x", x0, x1, z0, z0 + .2, [O(-24.3, 1.3, 0, 9, "gap")], look)
    parapet(m, "x", x0, x1, z1 - .2, z1, look=look)
    parapet(m, "z", z0 + .2, z1 - .2, x0, x0 + .2, look=look, high=1.8)
    parapet(m, "z", z0 + .2, z1 - .2, x1 - .2, x1, look=look)
    m.box((-22.8, UP, 14.6), (-20.4, UP + .9, 16.0), "wood", part="crates")

    m.floor, m.area = "ground", "Jail alley"
    m.place("Jail alley", (-20, 0, 6.2), "A gap between the saloon and the jail, with the stairs up to the roofs.")
    m.stairs((-18.9, 0, 8.2), "-x", 1.5, UP, look="wood", under=0)
    m.floor = "upper"
    m.box((W, 0, 7.4), (-23.7, UP, 9), look, part="landing")
    m.rail((-18.9, 0, 7.46), (-22.4, 2.55, 7.46), look="wood")
    m.box((-24.7, UP - .2, 5), (-23.2, UP, 7.4), "planks:walk", part="deck")
    m.rail((-23.23, UP, 5), (-23.23, UP, 7.4), look="wood")
    m.rail((-24.67, UP, 5), (-24.67, UP, 7.4), look="wood")


def saloon(m):
    m.floor, m.area = "ground", "Saloon"
    look = "timber:white"
    m.place("Saloon", (-20, FL, 0), "Swing doors, a long bar, a piano and flowered wallpaper. Ways out in front, behind, upstairs and below.", loud=True)
    shell(m, SALOON, 0, CEIL, look, north=[door(-18.4)], south=[door(-23.9, 1.2)], east=[window(-2.8, 1.6), door(.2, 1.8), window(2.6, 1.3)])
    floor(m, SALOON, [SALOON_DOWN])
    m.box((-23.0, FL, -2.6), (-22.3, FL + 1.1, 1.6), "wood", part="bar", face="+x")
    m.box((-24.7, FL, -3.2), (-24.3, FL + 2.2, 1.6), "wood", part="back bar", face="+x")
    m.box((-21.6, FL, -4.2), (-20.0, FL + 1.25, -3.55), "wood", part="piano", face="+z")
    m.box((-20.6, FL, -1.9), (-19.3, FL + .8, -.6), "wood", part="card table")
    m.box((-20.2, FL, 1.0), (-18.9, FL + .8, 2.2), "wood", part="card table")
    m.box((-23.0, FL, 3.28), (-18.9, FL + .95, 3.4), "wood", part="panel")
    flight(m, (-17.3, 4.05), "-x")
    m.lamp((-19.2, 2.5, -.4), 7)
    porch(m, (-16, -4.5, -14, 5), "e")
    sign(m, (-14.0, 2.75, -1.4), (-13.9, 3.6, 1.8), "SALOON")

    m.floor, m.area = "upper", "Saloon rooms"
    ceiling(m, SALOON, [SALOON_UP])
    m.place("Saloon rooms", (-22.6, UP, 0), "Two rooms with windows onto the porch roof, and a door at both ends to the neighbours' roofs.", loud=True)
    shell(m, SALOON, UP, TOP, look, north=[O(-22.6, 1.2, 0, 2.1)], south=[O(-23.9, 1.2, 0, 2.1)], east=[upper_window(-2.4), upper_window(1.4)])
    m.wall_z(-4.2, 3.3, -20.6, -20.4, UP, TOP, [O(-2.6, 1.2, 0, 2.1), O(1.4, 1.2, 0, 2.1)], look)
    m.wall_x(-20.4, -16.3, -.7, -.5, UP, TOP, [O(-17.4, 1.2, 0, 2.1)], look)
    m.box((-21.8, UP, 3.28), (-18.0, UP + .95, 3.4), "wood", part="panel")
    m.box((-18.0, UP, 3.28), (-17.88, UP + .95, 4.7), "wood", part="panel")
    m.box((-20.2, UP, -4.2), (-18.3, UP + .55, -3.0), "wood", part="bed for people")
    m.box((-19.9, UP, -.4), (-18.4, UP + .55, .6), "wood", part="bed for people")
    m.lamp((-22.6, UP + 2.0, -.6), 6)
    m.lamp((-18.4, UP + 2.0, -2.2), 5)
    m.floor = "roof"
    m.slab(SALOON, TOP, TOP + ROOF, look="wood:roof")
    m.box((-16.3, TOP + ROOF, -4.5), (-16.0, TOP + 1.3, 5), look, part="false front")


def barber(m):
    m.floor, m.area = "ground", "Barber"
    look = "timber:pale"
    m.place("Barber", (-18.4, FL, -7.5), "A shave in front and a bath behind.", loud=True)
    shell(m, BARBER, 0, CEIL, look, north=[door(-23.2, 1.2)], east=[door(-6.0), window(-8.7, 1.6)], skip="s")
    floor(m, (W, -10.5, -16, -4.2))
    m.wall_z(-10.2, -4.5, -20.9, -20.7, FL, CEIL, [O(-5.8, 1.3, 0, 2.2)], look)
    m.box((-20.7, FL, -9.8), (-20.1, FL + 1.0, -7.2), "wood", part="barber's shelf", face="+x")
    for z in (-9.0, -7.5):
        m.cylinder((-18.3, FL, z), .8, 1.1, "velvet", part="barber's chair")
    m.box((-24.6, FL, -8.6), (-23.6, FL + .75, -6.8), "copper", part="bathtub")
    m.box((-22.6, FL, -10.0), (-21.6, FL + .75, -8.2), "copper", part="bathtub")
    m.lamp((-18.4, 2.5, -7.4), 6)
    m.lamp((-22.8, 2.5, -7.0), 5)
    porch(m, (-16, -10.5, -14, -4.5), "e")
    sign(m, (-14.0, 2.75, -8.8), (-13.9, 3.5, -6.2), "BARBER")
    m.cylinder((-15.75, 1.2, -4.9), .24, 1.2, "paint:pole", part="barber's pole", solid=False)

    m.floor, m.area = "upper", "Barber's roof"
    m.slab((W, -10.5, -16, -4.5), CEIL, UP, look="wood:roof")
    m.place("Barber's roof", (-20.4, UP, -7.6), "Flat, tarred and full of crates. A plank leads on to the white house.")
    parapet(m, "x", W, -16, -10.5, -10.3, [O(-23.2, 1.3, 0, 9, "gap")], look)
    parapet(m, "z", -10.3, -4.5, W, W + .2, look=look, high=1.8)
    false_front(m, "z", -10.5, -4.5, -16.2, -16, 5.3, [O(-7.5, 1.4, 0, 1.6, "window")], look)
    m.box((-19.6, UP, -10.2), (-17.8, UP + .9, -9.2), "wood", part="crates")


def undertaker(m):
    m.floor, m.area = "ground", "Undertaker"
    look = "timber:white"
    m.place("Undertaker", (-19.4, FL, -16), "The white house by the graveyard. Coffins are made to measure in the back.", loud=True)
    shell(m, UNDERTAKER, 0, CEIL, look, north=[door(-22.0, 1.3)], south=[door(-23.9, 1.2)], east=[door(-15.2), window(-17.2, 1.3)])
    floor(m, UNDERTAKER)
    m.box((-20.4, FL, -18.2), (-18.4, FL + .85, -17.4), "wood", part="workbench", face="+z")
    m.box((-20.4, FL, -16.4), (-18.3, FL + .6, -15.5), "wood", part="coffin")
    m.box((-24.7, FL, -17.2), (-24.0, FL + 2.0, -15.4), "wood", part="upright coffins", face="+x")
    flight(m, (-17.3, -13.25), "-x")
    m.lamp((-20.4, 2.5, -15.6), 7)
    porch(m, (-16, -18.5, -14, -12.3), "e")
    sign(m, (-14.0, 2.75, -17.2), (-13.9, 3.5, -13.8), "UNDERTAKER")
    m.floor, m.area = "upper", "Undertaker's rooms"
    ceiling(m, UNDERTAKER, [UNDERTAKER_UP])
    m.place("Undertaker's rooms", (-20, UP, -16.4), "He lives above the shop. Out by the window, or over the plank to the barber's roof.")
    shell(m, UNDERTAKER, UP, TOP, look, north=[upper_window(-20.0)], south=[O(-23.2, 1.2, 0, 2.1)], east=[upper_window(-16.8)])
    m.box((-21.8, UP, -14.02), (-18.0, UP + .95, -13.9), "wood", part="panel")
    m.box((-18.0, UP, -14.02), (-17.88, UP + .95, -12.6), "wood", part="panel")
    m.box((-24.7, UP, -18.2), (-22.8, UP + .55, -17.0), "wood", part="bed for people")
    m.box((-18.6, UP, -18.2), (-17.2, UP + 1.0, -17.6), "wood", part="cupboard", face="+z")
    m.lamp((-20.6, UP + 2.0, -16.0), 6)
    m.box((-23.8, UP - .12, -12.3), (-22.6, UP, -10.5), "planks:walk", part="deck")
    m.floor = "roof"
    m.slab(UNDERTAKER, TOP, TOP + ROOF, look="wood:roof")
    m.gable((W - .3, -18.8, -15.7, -12.0), TOP + ROOF, 1.7, "x", look="shingle")


def graveyard(m):
    m.floor, m.area = "ground", "Graveyard"
    m.place("Graveyard", (-18.6, 0, -20.8), "Crooked stones and wooden crosses against the fence.", loud=True)
    for i, (x, z) in enumerate(((-23.4, -21.2), (-21.0, -20.2), (-19.0, -21.9), (-16.6, -20.4), (-14.4, -21.8), (-12.4, -20.0))):
        if i % 3 == 2:
            m.box((x - .07, 0, z - .07), (x + .07, 1.25, z + .07), "wood:trim", part="cross")
        else:
            m.box((x - .35, 0, z - .09), (x + .35, .95, z + .09), "stone", part="tombstone")
    m.cylinder((-9.6, 0, -20.6), .55, 3.6, "wood:bare", part="dead tree")


# ---------------------------------------------------------------- the south side

def bank(m):
    m.floor, m.area = "ground", "Bank"
    look = "timber:pale"
    x0, z0, x1, z1 = BANK
    m.place("Bank", (-8, FL, 16.6), "One counter, one safe and one stair down to the vault.", loud=True)
    shell(m, BANK, 0, CEIL, look, north=[door(-10.6, 1.7), window(-6.8, 1.8)], west=[door(18.9, 1.3)])
    floor(m, BANK, [BANK_DOWN])
    m.box((-11.0, FL, 16.8), (-6.2, FL + 1.1, 17.5), "wood", part="teller", face="-z")
    m.box((-5.7, FL, 18.4), (-4.3, FL + 1.8, 19.7), "iron", part="great safe", face="-x")
    m.box((-10.1, FL, 19.78), (-6.0, FL + .95, 19.9), "wood", part="panel")
    m.lamp((-8.6, 2.5, 15.6), 6)
    porch(m, (x0, 12.2, x1, z0), "n", roof=False)
    m.ramp((-8.5, 2.76, 12.2), (-8.5, 3.36, 14), 9, thick=.14, look="shingle")
    sign(m, (-10.2, 3.9, 13.88), (-6.8, 4.8, 14.0), "BANK")

    m.floor, m.area = "upper", "Bank roof"
    ceiling(m, BANK, look="wood:roof")
    m.place("Bank roof", (-8.6, UP, 18), "Behind the false front, with a view up the north street. A door leads into the log house.")
    false_front(m, "x", x0, x1, z0, z0 + .2, 5.6, [O(-11.6, 1.4, 0, 1.6, "window")], look)
    parapet(m, "z", z0 + .2, z1, x0, x0 + .2, look=look)
    parapet(m, "x", x0 + .2, x1, z1 - .2, z1, look=look, high=1.8)
    m.box((-7.2, UP, 18.6), (-5.4, UP + .9, 19.8), "wood", part="crates")


def assay(m):
    m.floor, m.area = "ground", "Assay office"
    look = "timber:log"
    x0, z0, x1, z1 = ASSAY
    m.place("Assay office", (.4, FL, 17), "Where gold is weighed, in the log house with the long balcony.", loud=True)
    shell(m, ASSAY, 0, CEIL, look, north=[door(-1.4), window(2.2, 1.6)], east=[door(16.8, 1.3)])
    floor(m, ASSAY)
    m.box((-2.6, FL, 17.0), (1.2, FL + 1.0, 17.7), "wood", part="counter", face="-z")
    m.box((-3.7, FL, 18.6), (-3.1, FL + 1.9, 20.4), "wood", part="shelves", face="+x")
    flight(m, (3.9, 20.55), "-x")
    m.lamp((.4, 2.5, 15.8), 6)
    porch(m, (x0, 12.2, x1, z0), "n", roof=False)
    sign(m, (-1.2, 2.55, 12.1), (2.2, 3.05, 12.2), "ASSAY OFFICE")
    m.floor, m.area = "upper", "Log house"
    ceiling(m, ASSAY, [ASSAY_UP])
    m.place("Log house", (-1, UP, 17), "Bunks for miners, a balcony over the street, and doors to the roofs on both sides.", loud=True)
    shell(m, ASSAY, UP, TOP, look, north=[O(.4, 1.4, 0, 2.1), upper_window(-2.6), upper_window(3.2)], west=[O(16.4, 1.2, 0, 2.1)], east=[O(17.0, 1.2, 0, 2.1)])
    m.box((-.6, UP, 19.78), (3.2, UP + .95, 19.9), "wood", part="panel")
    m.box((3.2, UP, 19.78), (3.32, UP + .95, 21.2), "wood", part="panel")
    m.box((-3.7, UP, 18.4), (-2.6, UP + .55, 20.3), "wood", part="bed for people")
    m.box((-1.4, UP, 17.6), (.6, UP + .8, 18.5), "wood", part="card table")
    m.lamp((.4, UP + 2.0, 17.0), 7)
    m.box((x0, UP - .2, 12.2), (x1, UP, z0), "planks:walk", part="deck")
    m.rail((x0, UP, 12.24), (x1, UP, 12.24), look="wood")
    m.rail((x0 + .04, UP, 12.2), (x0 + .04, UP, 14), look="wood")
    m.rail((x1 - .04, UP, 12.2), (x1 - .04, UP, 14), look="wood")
    m.box((x1, UP - .12, 16.4), (GROCER[0], UP, 17.6), "planks:walk", part="deck")
    m.floor = "roof"
    m.slab(ASSAY, TOP, TOP + ROOF, look="wood:roof")
    m.box((x0, TOP + ROOF, z0), (x1, TOP + 1.2, z0 + T), look, part="false front")


def grocer(m):
    m.floor, m.area = "ground", "Grocer"
    look = "timber:white"
    x0, z0, x1, z1 = GROCER
    m.place("Grocer", (12, FL, 17), "Shelves up to the ceiling, with doors to the street, the alley and the wagon yard.", loud=True)
    shell(m, GROCER, 0, CEIL, look, north=[window(9.0, 1.8), door(12.0, 1.6), window(15.0, 1.8)], west=[door(18.4, 1.3)], east=[door(17.4, 1.5)])
    floor(m, GROCER)
    m.box((10.4, FL, 18.0), (14.0, FL + 1.0, 18.7), "wood", part="counter", face="-z")
    m.box((13.2, FL, 20.5), (16.7, FL + 2.2, 21.2), "wood", part="shelves", face="-z")
    m.box((8.8, FL, 15.6), (10.6, FL + 1.4, 16.3), "wood", part="shelves", face="-z")
    m.box((13.6, FL, 15.6), (15.4, FL + 1.4, 16.3), "wood", part="shelves", face="-z")
    flight(m, (8.2, 20.55), "+x")
    m.lamp((12.0, 2.5, 17.0), 7)
    porch(m, (x0, 12.2, x1, z0), "n")
    sign(m, (10.4, 2.75, 12.1), (13.6, 3.55, 12.2), "GROCERIES")
    m.floor, m.area = "upper", "Grocer's loft"
    ceiling(m, GROCER, [GROCER_UP])
    m.place("Grocer's loft", (12, UP, 17), "Flour, beans and bedding under the gable, with windows onto the porch roof.", loud=True)
    shell(m, GROCER, UP, TOP, look, north=[upper_window(10.0), upper_window(14.2)], west=[O(17.0, 1.2, 0, 2.1)], east=[upper_window(17.0)])
    m.box((8.9, UP, 19.78), (12.7, UP + .95, 19.9), "wood", part="panel")
    m.box((8.78, UP, 19.78), (8.9, UP + .95, 21.2), "wood", part="panel")
    m.wall_z(14.3, 19.0, 11.9, 12.1, UP, TOP, [O(17.2, 1.4, 0, 2.1)], look)
    m.box((14.4, UP, 20.2), (16.4, UP + .9, 21.2), "wood", part="crates")
    m.box((8.0, UP, 14.4), (9.0, UP + .9, 15.4), "wood", part="crates")
    m.lamp((9.8, UP + 2.0, 17.0), 6)
    m.lamp((14.4, UP + 2.0, 17.4), 6)
    m.floor = "roof"
    m.slab(GROCER, TOP, TOP + ROOF, look="wood:roof")
    m.gable((x0 - .3, z0 - .3, x1 + .3, z1 + .3), TOP + ROOF, 2.2, "z", look="shingle")


# ---------------------------------------------------------------- inside the bend

def stable(m):
    m.floor, m.area = "ground", "Stable"
    look = "timber:grey"
    x0, z0, x1, z1 = STABLE
    m.place("Stable", (-1, 0, -1), "Two wide doors on the street, four stalls and a loft full of hay.", loud=True)
    shell(m, STABLE, 0, CEIL, look, north=[O(-4.4, 1.3, 0, 2.35)], south=[O(1.2, 1.4, 0, 2.35)], west=[O(-2.5, 1.9, 0, 2.6, "arch"), O(.7, 1.9, 0, 2.6, "arch")], east=[O(-2.6, 1.4, 0, 2.35)])
    for z in (-1.0, 1.4):
        m.box((1.2 if z < 0 else 2.2, 0, z - .06), (3.7, 1.3, z + .06), "wood", part="panel")
    m.box((-1.4, 0, 1.5), (-1.28, 1.3, 2.7), "wood", part="panel")
    m.stairs((3.0, 0, -5.05), "-x", 1.24, UP, look="wood")
    m.box((-5.7, 0, 1.9), (-4.4, .8, 2.7), "hay", part="hay")
    m.lamp((-1.0, 2.5, -.8), 7)
    m.box((x0, 0, z1), (x1, FL, 4.6), "planks:walk", part="boardwalk")

    m.floor, m.area = "upper", "Hayloft"
    ceiling(m, STABLE, [STABLE_UP, HAY_DROP])
    m.place("Hayloft", (1, UP, 0), "Hay to the rafters, with a hole to jump through. Doors to the balcony and across to the hotel.", loud=True)
    shell(m, STABLE, UP, TOP, look, west=[O(-3.6, 1.4, 0, 2.1)], south=[O(2.2, 1.3, 0, 2.1)], east=[O(-1.6, 1.2, 0, 2.1)])
    m.box((-1.8, UP, -4.4), (2.3, UP + .95, -4.28), "wood", part="panel")
    m.box((2.3, UP, -5.7), (2.42, UP + .95, -4.28), "wood", part="panel")
    m.box((-5.7, UP, 1.2), (-3.9, UP + 1.0, 2.7), "hay", part="hay")
    m.box((.2, UP, .6), (1.4, UP + .6, 1.8), "hay", part="hay")
    m.lamp((0, UP + 2.0, -1.6), 7)
    m.floor = "roof"
    m.slab(STABLE, TOP, TOP + ROOF, look="wood:roof")

    m.floor, m.area = "upper", "Long balcony"
    m.place("Long balcony", (-6.8, UP, -8), "Runs from the hotel's corner round the stable and past the dark house.", loud=True)
    m.box((-7.6, UP - .2, -13), (-6, UP, 4.6), "planks:walk", part="deck")
    m.box((-6, UP - .2, 3), (4, UP, 4.6), "planks:walk", part="deck")
    m.rail((-7.56, UP, -13), (-7.56, UP, 4.6), look="wood")
    m.rail((-7.6, UP, 4.56), (4, UP, 4.56), look="wood")
    m.rail((3.96, UP, 3), (3.96, UP, 4.6), look="wood")
    m.rail((-7.6, UP, -12.96), (-6, UP, -12.96), look="wood")
    m.rail((-6.04, UP, -8), (-6.04, UP, -6), look="wood")
    m.floor = "ground"
    for z in (-12.8, -9.8, -7.0, -4.4, -.9, 2.4, 4.4):
        m.box((-7.55, 0, z - .08), (-7.39, UP - .2, z + .08), "wood:trim", part="post")
    for x in (-4.4, -1.4, 3.8):
        m.box((x - .08, FL, 4.36), (x + .08, UP - .2, 4.52), "wood:trim", part="post")


def house(m):
    m.floor, m.area = "ground", "Dark house"
    look = "timber:plum"
    m.place("Dark house", (-2.4, FL, -10.6), "Nobody remembers who lived here. Three doors and a shuttered room upstairs.", loud=True)
    shell(m, HOUSE, 0, CEIL, look, west=[door(-9.6), window(-11.8, 1.1)], east=[door(-10.6, 1.3)], south=[door(-1.0, 1.2)])
    floor(m, HOUSE)
    m.box((-3.4, FL, -12.7), (-1.6, FL + 1.6, -12.0), "stone", part="hearth", face="+z")
    m.box((-3.2, FL, -10.6), (-1.6, FL + .8, -9.6), "wood", part="card table")
    m.lamp((-2.5, 2.5, -10.0), 6)
    m.floor, m.area = "upper", "Shuttered room"
    ceiling(m, HOUSE)
    m.place("Shuttered room", (-2.4, UP, -10.6), "One door to the balcony, one over a plank to the barn.")
    shell(m, HOUSE, UP, TOP, look, west=[O(-10.6, 1.3, 0, 2.1)], north=[O(-3.0, 1.2, 0, 2.1)], east=[upper_window(-10.4)])
    m.box((-1.4, UP, -9.4), (.5, UP + .55, -8.3), "wood", part="bed for people")
    m.box((-5.4, UP, -8.9), (-4.0, UP + 1.0, -8.3), "wood", part="cupboard", face="-z")
    m.lamp((-2.5, UP + 2.0, -10.8), 6)
    m.box((-3.6, UP - .12, -14.5), (-2.4, UP, -13), "planks:walk", part="deck")
    m.floor = "roof"
    m.slab(HOUSE, TOP, TOP + ROOF, look="wood:roof")
    m.gable((-6.3, -13.3, 1.3, -7.7), TOP + ROOF, 1.6, "x", look="shingle")


def barn(m):
    m.floor, m.area = "ground", "Barn"
    look = "timber:red"
    x0, z0, x1, z1 = BARN
    high = 6.4
    m.place("Barn", (-1.6, 0, -19.6), "One tall room with a loft at the back. Its doors are as wide as a wagon.", loud=True)
    shell(m, BARN, 0, high, look, west=[O(-19.6, 2.6, 0, 2.8, "arch")], east=[O(-20.4, 1.8, 0, 2.6, "arch")], south=[O(1.6, 1.3, 0, 2.35), O(-3.0, 1.2, UP, UP + 2.1)])
    m.box((-5.7, 0, -16.6), (-3.4, 1.3, -14.8), "hay", part="hay")
    m.box((.2, 0, -21.7), (2.7, .9, -21.0), "wood", part="workbench", face="+z")
    m.stairs((-4.9, 0, -18.9), "+x", 1.3, UP, look="wood", under=0)
    m.lamp((-2.6, 2.6, -20.4), 7)
    m.lamp((-.8, 2.6, -16.2), 5)
    m.floor, m.area = "upper", "Barn loft"
    m.slab((-5.7, -18.2, 2.7, -14.8), CEIL, UP, look="wood:floor")
    m.slab((-.1, -19.6, 2.7, -18.2), CEIL, UP, look="wood:floor")
    m.place("Barn loft", (0, UP, -16.6), "Over the plank from the dark house, or up the stairs from the barn.")
    m.rail((-5.7, UP, -18.16), (-.1, UP, -18.16), look="wood")
    m.rail((-.1, UP, -19.56), (2.7, UP, -19.56), look="wood")
    m.box((.9, UP, -16.2), (2.7, UP + .95, -14.8), "hay", part="hay")
    m.lamp((-1.6, UP + 2.2, -16.8), 7)
    m.floor = "roof"
    m.slab(BARN, high, high + ROOF, look="wood:roof")
    m.gable((x0 - .4, z0 - .4, x1 + .4, z1 + .4), high + ROOF, 2.6, "x", look="shingle")


def hotel(m):
    m.floor, m.area = "ground", "Hotel"
    look = "timber:white"
    x0, z0, x1, z1 = HOTEL
    m.place("Hotel", (8.4, FL, -1), "A lobby with a front desk and keys on the wall. Four doors, a cellar and three rooms.", loud=True)
    shell(m, HOTEL, 0, CEIL, look, north=[door(7.4, 1.3)], south=[window(6.8, 1.2), door(9.2, 1.6)], west=[door(-3.8, 1.3)], east=[door(-4.9, 1.2)])
    floor(m, HOTEL, [HOTEL_DOWN])
    m.box((5.8, FL, -1.6), (6.6, FL + 1.05, 1.2), "wood", part="front desk", face="+x")
    m.box((8.3, FL, -3.4), (9.9, FL + .8, -2.2), "wood", part="table")
    m.box((11.28, FL, -3.7), (11.4, FL + .95, .4), "wood", part="panel")
    m.stairs((12.05, FL, 2.0), "-z", 1.24, UP - FL, look="wood")
    m.lamp((8.8, 2.5, -.4), 7)
    porch(m, (x0, z1, x1, 5), "s")
    sign(m, (7.8, 2.75, 5.0), (10.8, 3.6, 5.1), "HOTEL")
    m.floor, m.area = "upper", "Hotel rooms"
    ceiling(m, HOTEL, [HOTEL_UP])
    m.place("Hotel rooms", (8.6, UP, -2), "Rooms one, two and three. Doors to the hayloft and out over the store's roof.", loud=True)
    shell(m, HOTEL, UP, TOP, look, south=[upper_window(7.4), upper_window(10.6)], west=[O(-1.6, 1.2, 0, 2.1)], east=[O(-4.4, 1.2, 0, 2.1)], north=[upper_window(7.6)])
    m.wall_z(-5.7, 2.7, 9.3, 9.5, UP, TOP, [O(-4.6, 1.2, 0, 2.1), O(-.2, 1.2, 0, 2.1)], look)
    m.wall_x(5.8, 9.3, -2.9, -2.7, UP, TOP, [O(8.4, 1.1, 0, 2.1)], look)
    m.box((11.28, UP, -2.5), (11.4, UP + .95, 1.3), "wood", part="panel")
    m.box((11.28, UP, 1.3), (12.7, UP + .95, 1.42), "wood", part="panel")
    m.box((5.8, UP, -5.7), (7.7, UP + .55, -4.6), "wood", part="bed for people")
    m.box((5.8, UP, 1.5), (7.7, UP + .55, 2.7), "wood", part="bed for people")
    m.lamp((7.6, UP + 2.0, -.4), 5)
    m.lamp((7.6, UP + 2.0, -4.0), 5)
    m.box((x0 - 1.5, UP - .12, -2.2), (x0, UP, -1.0), "planks:walk", part="deck")
    m.floor = "roof"
    m.slab(HOTEL, TOP, TOP + ROOF, look="wood:roof")
    m.box((x0, TOP + ROOF, z1 - T), (x1, TOP + 1.5, z1), look, part="false front")


def store(m):
    m.floor, m.area = "ground", "General store"
    look = "timber:plum"
    x0, z0, x1, z1 = STORE
    ceil, eave, ridge, mid = 2.75, 2.95, 4.3, (z0 + z1) / 2
    m.place("General store", (17.4, FL, -1), "Rope, lamp oil and dynamite, all in one room.", loud=True)
    shell(m, STORE, 0, ceil, look, south=[door(16.4, 1.5), window(18.6, 1.1)], north=[door(18.4, 1.3)], west=[door(-2.4, 1.2)])
    floor(m, STORE)
    m.box((17.0, FL, -1.4), (19.0, FL + 1.0, -.7), "wood", part="counter", face="+z")
    m.box((19.1, FL, -4.2), (19.7, FL + 2.0, -1.8), "wood", part="shelves", face="-x")
    m.lamp((17.2, 2.3, .6), 6)
    m.box((x0, 0, z1), (x1, FL, z1 + 1.4), "planks:walk", part="boardwalk")
    sign(m, (15.4, 2.1, z1 + .08), (19.4, 2.75, z1 + .18), "GENERAL STORE")
    m.floor, m.area = "upper", "Store roof"
    m.slab(STORE, ceil, eave, look="wood:roof")
    m.place("Store roof", (17.4, ridge, -1), "Steep shingles between the hotel and the water tower.")
    for edge in (z0 - .35, z1 + .35):
        m.ramp(((x0 + x1) / 2, eave, edge), ((x0 + x1) / 2, ridge, mid), x1 - x0, look="shingle", under=eave - .02)
    m.box((13.0, UP - .12, -5.0), (x0 + .05, UP, -3.8), "planks:walk", part="deck")
    m.box((x0, UP - .12, -3.8), (x0 + .5, UP - .02, -3.7), "planks:walk", solid=False)


def tower(m):
    m.floor, m.area = "upper", "Water tower"
    x0, z0, x1, z1 = 21.0, -3.2, 24.8, .6
    m.place("Water tower", (22.9, UP, -.4), "The highest place in town. Jump across to the store's roof if you are followed.", loud=True)
    m.box((x0, UP - .25, z0), (x1, UP, z1), "planks:walk", part="stage")
    m.cylinder((22.9, UP, -1.3), 2.3, 2.9, "steel:tank", part="tank")
    m.floor = "ground"
    for x in (x0 + .2, x1 - .2):
        for z in (z0 + .2, z1 - .2):
            m.box((x - .16, 0, z - .16), (x + .16, UP - .25, z + .16), "wood:trim", part="post")
    m.stairs((24.1, 0, 5.4), "-z", 1.3, UP, look="wood", under=0)
    m.rail((23.42, 0, 5.4), (23.42, UP, .6), look="wood")
    m.floor = "upper"
    m.rail((x0 + .03, UP, z0), (x0 + .03, UP, -2.0), look="wood")
    m.rail((x0, UP, z0 + .03), (x1, UP, z0 + .03), look="wood")
    m.rail((x1 - .03, UP, z0), (x1 - .03, UP, z1), look="wood")
    m.rail((x0, UP, z1 - .03), (23.4, UP, z1 - .03), look="wood")


def yard(m):
    m.floor, m.area = "ground", "Back lot"
    m.place("Back lot", (8, 0, -11), "Behind the hotel: washing lines, a corral, pines and the way into the mine.", loud=True)
    m.box((4.6, 0, -8.6), (4.75, 2.1, -6.4), "canvas:cream", part="sheet")                                  # Washing.
    m.box((8.6, 0, -9.2), (11.4, 2.1, -9.05), "canvas:red", part="sheet")
    m.box((13.4, 0, -8.4), (14.6, 2.3, -7.2), "timber:grey", part="outhouse", face="+z")
    m.pyramid((13.2, -8.6, 14.8, -7.0), 2.3, .5, look="shingle")
    for a, b in (((6.0, -21.0), (6.0, -16.6)), ((6.0, -14.4), (13.6, -14.4)), ((13.6, -21.0), (13.6, -14.4)), ((6.0, -21.0), (13.6, -21.0))):    # The corral.
        m.rail((a[0], 0, a[1]), (b[0], 0, b[1]), 1.15, look="wood")
    m.place("Corral", (9.8, 0, -17.8), "Empty, but for what the horses left standing about.")
    m.box((8.8, 0, -18.8), (10.8, .7, -17.9), "wood", part="trough")
    for x, z in ((17.2, -20.4), (16.0, -11.6), (4.6, -12.2)):
        m.cylinder((x, 0, z), .55, 4.6, "wood:bark", part="trunk")
        m.add("cylinder", (4.2, 5.0, 4.2), (x, 2.7, z), "leaf", "fabric", solid=False, part="pine")

    m.area = "Mine entrance"
    m.place("Mine entrance", (22.2, 0, -8.6), "A dark hole in the red rock, held open by old beams.", loud=True)
    rock = dict(look="stone:red", part="rock")
    m.box((19.4, 0, -21.6), (21.0, 3.6, -10.0), **rock)
    m.box((23.4, 0, -21.6), (E, 3.6, -10.0), **rock)
    m.box((21.0, 0, -21.6), (23.4, 3.6, -17.0), **rock)
    m.box((21.0, 2.5, -17.0), (23.4, 3.6, -10.0), **rock)
    for x in (21.1, 23.3):
        m.box((x - .14, 0, -10.0), (x + .14, 2.5, -9.7), "wood:trim", part="post")
    m.box((20.8, 2.5, -10.0), (23.6, 2.8, -9.66), "wood:trim", part="lintel")

    m.area = "Wagon yard"
    m.place("Wagon yard", (21, 0, 16), "Hay, crates and an open shed at the end of the street.", loud=True)
    m.ramp((22.8, 2.5, 14.0), (22.8, 3.2, 18.4), 4.4, thick=.18, look="shingle")
    for x in (20.8, 24.6):
        for z, top in ((14.3, 2.3), (18.0, 2.85)):
            m.box((x - .1, 0, z - .1), (x + .1, top, z + .1), "wood:trim", part="post")
    m.box((22.8, 0, 16.4), (24.8, 1.2, 18.0), "hay", part="hay")
    m.box((18.4, 0, 20.0), (20.8, .9, 21.2), "wood", part="logs")

    m.area = "Behind the jail"
    m.place("Behind the jail", (-19, 0, 19.4), "A woodpile and an outhouse. The bank's side door is round the corner.")
    m.box((-24.6, 0, 20.2), (-21.8, 1.0, 21.2), "wood", part="logs")
    m.box((-16.6, 0, 19.8), (-15.4, 2.3, 21.0), "timber:grey", part="outhouse", face="-z")
    m.pyramid((-16.8, 19.6, -15.2, 21.2), 2.3, .5, look="shingle")


def edges(m):
    m.floor, m.area = "around", "Fence"
    high = 2.6
    fence = dict(look="planks:fence", part="fence")
    m.box((W - .5, 0, N - .5), (E + .5, high, N), **fence)
    m.box((W - .5, 0, S), (E + .5, high, S + .5), **fence)
    m.box((W - .5, 0, N), (W, high, S), **fence)
    m.box((E, 0, N), (E + .5, high, S), **fence)
    gate = 7.6                                                                                               # The gate with the skull, shut for the night.
    for z in (gate - 2.2, gate + 2.2):
        m.box((E - .3, 0, z - .15), (E, 4.6, z + .15), "wood:trim", part="gate post")
    m.box((E - .28, 4.1, gate - 2.8), (E - .02, 4.35, gate + 2.8), "wood:trim", solid=False, part="gate beam")
    m.box((E - .5, 3.5, gate - .5), (E - .3, 4.1, gate + .5), "paint:bone", solid=False, part="skull")
    m.place("Skull gate", (E - 1, 0, gate), "Out of town. The posse rides in here.", loud=True)
    m.floor = "unseen"
    for rect in ((W - .5, N - .5, W, S + .5), (E, N - .5, E + .5, S + .5), (W - .5, N - .5, E + .5, N), (W - .5, S, E + .5, S + .5)):
        m.edge_wall(rect, high, 9)
    m.edge_wall((19.4, -21.6, E, -10.0), 3.6, 9)                                                             # Nobody climbs the rock,
    m.edge_wall((19.4, N, E, -21.6), 0, 9)                                                                   # or squeezes in behind it.


def starts(m):
    m.hunters = [dict(at=[x, 0.0, z], yaw=90) for x in (21.2, 22.8) for z in (6.2, 7.9, 9.6)]
    m.props = [dict(at=[x, y, z], yaw=a) for x, y, z, a in ((-19.4, FL, .3, 0), (-22.4, UP, .4, 0), (-17.6, FL, 10.4, 0), (-2.4, 0, -3.0, 0), (-3.4, UP, -10.8, 0), (-1.2, 0, -20.4, 0), (-8.8, FL, 15.4, 0),
                                                            (.6, UP, 16.2, 0), (-18.6, 0, -20.0, 0), (13.4, LOW, -16.8, 0), (-2.0, LOW, 8.9, 0), (-19.6, LOW, 2.2, 0))]
    for name, rect in (("Saloon", SALOON), ("Barber", BARBER), ("Undertaker", UNDERTAKER), ("Sheriff", SHERIFF), ("Bank", BANK), ("Assay office", ASSAY), ("Grocer", GROCER), ("Stable", STABLE),
                       ("Dark house", HOUSE), ("Barn", BARN), ("Hotel", HOTEL), ("General store", STORE)):
        roof = CEIL if name in ("Barber", "Sheriff", "Bank") else 2.75 if name == "General store" else TOP
        m.zone(name, "interior", (rect[0], -.1, rect[1]), (rect[2], roof, rect[3]))
    m.zone("Underground", "stone", (W, LOW - .1, N), (E, -.2, S))
    m.zone("Town", "plaza", m.lo, m.hi)


def objects(m):
    fill = m.scatter(7, 1.80, under_ramps=True)
    small = (MID, SMALLER, TINY)
    m.floor = "ground"
    fill("Main street", (-14, 5.2, 24.4, 12), 0, 3.4)
    fill("North street", (-13.8, -22.6, -7.8, 5), 0, 3.4)
    fill("Behind the jail", (-24.8, 17.2, -13.2, 21.3), 0, 3.0)
    fill("Behind the jail", (-15.0, 12.2, -13.2, 17), 0, 2.4, small)
    fill("Jail alley", (-24.8, 5.2, -16.2, 7.2), 0, 2.6, small)
    fill("Graveyard", (-24.8, -22.8, -14, -18.7), 0, 2.8)
    fill("Undertaker's alley", (-24.8, -12.1, -14.2, -10.7), 0, 2.6, small)
    fill("Back lot", (1.2, -13.8, 20.6, -6.2), 0, 3.2)
    fill("Corral", (3.2, -22.6, 19.2, -13.8), 0, 3.3)
    fill("Stable alley", (4.2, -6, 5.3, 4.8), 0, 2.4, (SMALLER, TINY))
    fill("Hotel alley", (13.2, -6, 14.6, 4.8), 0, 2.4, (SMALLER, TINY))
    fill("Grocer's alley", (5.2, 12.2, 6.8, 21.2), 0, 2.4, small)
    fill("Wagon yard", (17.2, 12, 24.8, 21.2), 0, 3.0)
    fill("Water tower", (20.2, -9.4, 24.8, 5), 0, 3.0)
    fill("Stable", (-5.7, -5.7, 3.7, 2.7), 0, 2.8)
    fill("Barn", (-5.7, -21.7, 2.7, -14.8), 0, 2.9)
    for name, rect in (("Saloon", SALOON), ("Barber", BARBER), ("Undertaker", UNDERTAKER), ("Sheriff", SHERIFF), ("Bank", BANK), ("Assay office", ASSAY), ("Grocer", GROCER), ("Dark house", HOUSE), ("Hotel", HOTEL),
                       ("General store", STORE)):
        fill(name, inner(rect), FL, 2.7)
    for name, rect in (("Saloon porch", (-15.9, -18.4, -14.2, 4.9)), ("Sheriff's porch", (-16.9, 9.1, -15.4, 16.9)), ("Bank porch", (-12.9, 12.4, 4.9, 13.9)), ("Grocer's porch", (7.1, 12.4, 16.9, 13.9)), ("Hotel porch", (5.6, 3.1, 12.9, 4.8)),
                       ("Stable porch", (-5.9, 3.1, 3.9, 4.3)), ("Store porch", (14.9, 2.6, 19.9, 3.8))):
        fill(name, rect, FL, 3.0, small)
    for name, rect in (("Saloon rooms", SALOON), ("Barber's roof", BARBER), ("Undertaker's rooms", UNDERTAKER), ("Sheriff's roof", SHERIFF), ("Bank roof", BANK), ("Log house", ASSAY), ("Grocer's loft", GROCER), ("Hayloft", STABLE),
                       ("Shuttered room", HOUSE), ("Hotel rooms", HOTEL)):
        fill(name, inner(rect), UP, 2.8)
    fill("Barn loft", (-5.6, -19.4, 2.6, -14.9), UP, 2.6)
    fill("Long balcony", (-7.4, -12.8, -6.1, 4.4), UP, 3.0, small)
    fill("Long balcony", (-6, 3.1, 3.9, 4.4), UP, 3.0, small)
    fill("Log house", (-3.9, 12.4, 4.9, 13.9), UP, 2.8, small)
    fill("Water tower", (21.1, -3.1, 24.7, .5), UP, 1.8, (SMALLER, TINY))
    fill("Saloon cellar", SALOON_CELLAR, LOW, 2.7)
    fill("Bank vault", VAULT, LOW, 2.7)
    fill("Hotel cellar", HOTEL_CELLAR, LOW, 2.7)
    fill("The old mine", MINE, LOW, 3.0)
    for t in TUNNELS:
        fill("Robbers' tunnel", t, LOW, 3.4, (SMALLER, TINY))
    # On top of what stands about.
    for x, y, z in ((-22.65, FL + 1.1, -1.8), (-22.65, FL + 1.1, .9), (-19.9, FL + .8, -1.2), (-19.5, FL + .8, 1.6), (-9.6, FL + 1.1, 17.15), (-7.2, FL + 1.1, 17.15), (-1.9, FL + 1.0, 17.35), (.4, FL + 1.0, 17.35), (11.2, FL + 1.0, 18.35), (13.2, FL + 1.0, 18.35),
                    (6.2, FL + 1.05, -.9), (9.1, FL + .8, -2.8), (17.6, FL + 1.0, -1.05), (-19.45, FL + .8, 14.0), (18.6, .95, 9.0), (20.2, .95, 9.1), (-10.4, 1.4, 6.6), (-8.4, 1.4, 7.6), (-2.4, FL + .8, -10.1), (-.4, UP + .8, 18.0), (1.6, .9, -21.35),
                    (-8.6, LOW + .85, 17.9), (-20.3, LOW + .85, 0), (6.4, LOW + .9, -1.2), (-16.8, LOW + .9, -1.4), (19.4, .9, 20.6), (-23.2, 1.0, 20.7)):
        m.spot(x, y, z, TINY)
    m.thin(2.2)
