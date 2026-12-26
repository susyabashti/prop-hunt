"""Map 4, the rats' kitchen: a kitchen ten times as large as life, in memory of de_rats by Chris Spain.

What makes the old map what it is stands where it always stood: the steel fridge, the sink under the window with its
blue curtains and the cooker along the north wall, the door in the west, the cork board in the east, the cupboard with
the calendar in the south-east corner, the table and the long shelf in the south. Everything else is our own.

Ten metres here are one metre in a real kitchen, so whoever stands in it is 18 cm tall.

    floor     0 m     tiles, table legs, mouse holes, the inside of the cupboards
    tops      7.6 m   table; 9 m worktop, sink and hotplates; 11.5 m window sill
    heights   12.8 m  freezer; 14 m shelf over the table and top of the cupboard
"""
import math
import random

from layout import ANY, BIG, LARGER, MID, SMALLER, TINY, Layout, turn

W, E, N, S = -20.0, 20.0, -18.0, 18.0       # The room.
TOP = 24.0                                  # Its ceiling.
WORK, HOB, TABLE, SHELF, SILL = 9.0, 9.4, 7.6, 14.0, 11.5
FAR_W, FAR_E, FAR_N = -24.4, 23.4, -21.4    # The outside of the walls, which are hollow.
FRIDGE = (-20.0, -18.0, -11.4, -9.4)
COOKER = (11.4, -18.0, 20.0, -9.9)
LARDER = (8.6, 6.6, 20.0, 18.0)


def build():
    m = Layout("kitchen", "The Rats' Kitchen", (FAR_W, -.5, FAR_N), (FAR_E, 24.5, 18.6), sun_heading=338)
    m.reflection = dict(at=[0, 6, 0], lo=[W, 0, -11.4], hi=[E, TOP, S])
    room(m)
    walls(m)
    fridge(m)
    cupboards(m)
    worktop(m)
    cooker(m)
    larder(m)
    table(m)
    shelf(m)
    on_the_floor(m)
    pictures(m)
    starts(m)
    objects(m)
    return m


# ---------------------------------------------------------------- the room and what is inside its walls

NORTH = [((9.9, 0, -20.9), (11.6, 2.6, -18)), ((3.6, 0, -20.9), (11.6, 8.6, -18.5)), ((-6.2, 5, -20.9), (4.2, 11.1, -18.5)),
         ((1.6, 5, -18.5), (3.2, 7.3, -17.6)), ((-5.7, WORK, -18.5), (-4.1, 11.1, -18)),
         ((10.9, HOB, -20.9), (22.9, 12, -18.5)), ((13.0, 3.4, -20.9), (22.9, 12, -18.5)), ((11.6, HOB, -18.5), (13.1, 11.7, -18)),
         ((-6, SILL, FAR_N), (6, 21, -18))]
EAST = [((20.5, 0, -8.0), (22.9, 6.6, 17.4)), ((20.5, 3.4, -20.9), (22.9, 6.6, -6.0)), ((20.5, 3.4, -20.9), (22.9, 12, -18.5)),
        ((20, 0, -1.2), (20.5, 2.6, .6)), ((20, .4, 9.0), (20.5, 2.9, 10.6)), ((20, 3.4, -13.6), (20.5, 5.8, -12.0))]
WEST = [((-23.9, 0, 3.4), (-20.5, 16.8, 17.6)), ((-20.5, 0, 13.0), (-20, 2.5, 14.6)), ((-20.5, SHELF, 15.8), (-20, 16.4, 17.4))]


def room(m):
    m.floor, m.area = "lower", "Kitchen floor"
    m.box((FAR_W, -.5, FAR_N), (FAR_E, 0, 18.6), "tile:black", part="lino")
    step = (E - W) / 12
    for i in range(12):
        for j in range(math.ceil((S - N) / step)):
            if (i + j) % 2:
                x, z = W + i * step, N + j * step
                m.box((x, -.02, z), (x + step, .006, min(z + step, S)), "tile:mint", solid=False, part="lino light")
    m.place("Kitchen floor", (-3, 0, -4), "The black and white tiles, 3.3 metres each. Fast to cross, but the whole room can see you.", loud=True)


def lath(lo, hi):
    """What a piece of the hollow walls is made of."""
    return "plaster:mint"


def walls(m):
    m.floor, m.area = "lower", "Inside the walls"
    m.carve((FAR_W, 0, FAR_N), (FAR_E, TOP, N), NORTH + [v for v in EAST if v[0][2] < -18], lath, part="wall")
    m.floor = "around"                                                                    # Only there while someone walks about, so that the page can look in.
    m.carve((E, 0, N), (FAR_E, TOP, 18.6), [((max(a[0], 20), a[1], a[2]), b) for a, b in EAST], lath, part="wall")
    m.floor = "lower"
    m.carve((FAR_W, 0, N), (W, TOP, 18.6), WEST, lath, part="wall")
    m.floor = "around"
    m.box((W, 0, S), (E, TOP, 18.6), "plaster:mint", part="wall")
    m.box((FAR_W, TOP, FAR_N), (FAR_E, 24.5, 18.6), "plaster:white", part="ceiling")
    m.box((-6, SILL, -19.5), (6, 21, -19.4), "glass", see_through=True, part="pane")
    m.floor = "lower"
    m.box((-6.6, SILL - .3, -18), (6.6, SILL, -17.3), "wood:pink", part="sill")
    # North: from the gap beside the cooker up to the cupboard, and on to the worktop through a missing tile.
    m.place("Behind the sink", (6, 0, -19.7), "A mouse hole at the back of the gap. Planks climb to the cupboard shelf, and on to a missing tile behind the tap.")
    m.ramp((10.0, 0, -19.7), (3.9, 5, -19.7), 2.3, look="planks", under=0)
    m.box((.9, 4.7, -20.9), (3.95, 5, -18.5), "planks")
    m.ramp((1.2, 5, -19.7), (-3.8, WORK, -19.7), 2.3, look="planks", under=5)
    m.box((-6.2, 5, -20.9), (-3.75, WORK, -18.5), "planks")
    # East: from the mouse hole under the cork board to the oven, the hotplates and the larder.
    m.place("The hollow wall", (21.7, 0, 4), "In through the mouse hole under the cork board. It leads to the larder, the oven and the hotplates.", loud=True)
    m.ramp((21.7, 0, -1.8), (21.7, 3.4, -6.05), 2.3, look="planks", under=0)
    m.box((20.5, 0, -8.0), (22.9, 3.4, -6.0), "planks")
    m.ramp((20.6, 3.4, -19.7), (13.3, HOB, -19.7), 2.3, look="planks", under=3.4)
    m.box((20.5, 0, 11.4), (20.9, 6.6, 11.7), "planks", part="stud")
    m.box((21.9, 0, 6.0), (22.9, 6.6, 6.3), "planks", part="stud")
    m.box((22.0, 0, 15.8), (22.9, .7, 17.2), "card:match", part="nest bed")
    m.place("The nest", (21.7, 0, 14.6), "Somebody lives here: a matchbox bed, a cotton reel for a table and a postage stamp on the wall.")
    # West: a switchback from the floor behind the blue tub up to the long shelf.
    m.place("The back stairs", (-22, 0, 8), "Two long flights inside the west wall, from behind the blue tub up to the shelf.")
    m.box((-23.9, 0, 3.4), (-20.5, 6.0, 5.2), "planks")
    m.ramp((-21.25, 0, 12.7), (-21.25, 6.0, 5.15), 1.5, look="planks", under=0)
    m.ramp((-23.1, 6.0, 5.2), (-23.1, SHELF, 15.3), 1.6, look="planks", under=0)
    m.box((-23.9, SHELF - .4, 15.25), (-20.5, SHELF, 17.6), "planks")
    m.box((-22.3, 0, 5.2), (-22.02, 6.9, 12.9), "planks", part="stud wall")


# ---------------------------------------------------------------- the fridge


def fridge(m):
    m.floor, m.area = "ground", "Fridge"
    x0, z0, x1, z1 = FRIDGE
    a, b, c, d = x0 + .6, x1 - .6, z0 + .6, z1
    voids = [((a, 1.4, c), (b, 12.2, d)), ((a, 12.8, c), (b, 16.4, d)), ((a, 12.1, -15.8), (a + 1.6, 12.9, -12.3)),   # Fridge, freezer, the hole between them.
             ((b, WORK, -17.2), (x1, 11.3, -15.7)), ((b, 12.8, -14.4), (x1, 15.0, -12.9))]                       # The ways out to the worktop.
    m.carve((x0, 0, z0), (x1, 17, z1), voids, "steel", part="fridge")
    m.place("Fridge", (-15.7, 1.4, -13), "Its door never shuts, so nobody gets locked in. Three wire shelves, frost, icicles and cold blue light.", loud=True)
    m.place("Freezer", (-15.7, 12.8, -13), "An ice cave at the top. Slide out onto the worktop, or jump from the open door.", loud=True)
    m.ramp((-14.2, 0, -7.4), (-14.2, 1.4, -9.45), 2.2, look="ice", under=0)
    rack = dict(look="steel:wire", part="rack", see_through=True)
    for y, hole in ((5.2, (a, -15.8, a + 1.6, -12.5)), (WORK, (b - 1.6, -15.6, b, -12.2))):
        m.slab((a, c, b, -10.3), y - .16, y, [hole], **rack)
        m.box((a, y - .7, -10.42), (b, y - .16, -10.3), "ice", solid=False, part="icicles")
    m.ramp((a + .8, 1.4, -11.0), (a + .8, 5.2, -15.75), 1.5, look="steel:wire")
    m.ramp((b - .8, 5.2, -10.8), (b - .8, WORK, -15.55), 1.5, look="steel:wire")
    m.ramp((a + .8, WORK, -11.0), (a + .8, 12.8, -15.75), 1.5, look="ice")
    m.box((-17.2, 1.4, -17.4), (-14.4, 4.2, -15.4), "card:frost", part="peas")                # Boxes of our own frozen peas.
    m.cylinder((-14.0, 1.4, -13.2), 1.7, 1.5, "paint:green", "fabric", part="melon")
    m.cylinder((-16.4, 5.2, -13.0), 2.4, 1.1, "enamel:white", part="cake")
    m.box((-17.0, WORK, -17.3), (-14.8, WORK + 1.5, -16.0), "paint:yellow", part="cheese")
    m.box((-17.2, 12.8, -17.4), (-14.6, 14.6, -16.0), "card:frost", part="peas")
    m.box((-14.2, 12.8, -12.4), (-12.9, 13.7, -11.2), "ice", part="ice")
    # The doors, both hinged beside the wall.
    for y0, y1, angle, part in ((1.2, 12.5, 56, "fridge door"), (12.7, 17.0, 26, "freezer door")):
        t, wide = math.radians(angle), x1 - x0
        mid = (x0 + .1 + math.cos(t) * wide / 2, y0, z1 + .5 + math.sin(t) * wide / 2)
        m.add("box", (wide, y1 - y0, .9), mid, "steel", "metal", q=turn((0, 1, 0), -angle), part=part)


# ---------------------------------------------------------------- the cupboards under the worktop


def cupboards(m):
    m.floor, m.area = "ground", "Cupboards"
    back, front = -17.6, -12.0
    voids = [((-11.0, 1.2, back), (-4.4, 6.0, front)), ((-4.1, 1.2, back), (9.2, 4.7, front)), ((-4.1, 5, back), (9.2, 8.5, front)),    # Under the sink, bottom, shelf.
             ((-4.4, 1.2, -14.6), (-4.1, 3.6, -13.0)), ((-4.1, 4.6, back), (.7, 5.1, -15.9)), ((-3.3, 5, front), (1.0, 8.0, -11.4)),
             ((-10.4, 1.2, front), (-7.0, 6.0, -11.4)), ((4.4, 1.2, front), (7.8, 4.6, -11.4)), ((1.6, 5, -18), (3.2, 7.3, back)),     # Doors that stand open, and the mouse hole.
             ((-9.6, 6.4, -16.6), (-4.0, 9.1, -12.6))]                                                                              # The sink.
    m.carve((-11.4, 0, -18), (9.6, 8.5, -11.4), voids, lambda lo, hi: "oak", part="cupboard")
    m.place("Under the sink", (-7.7, 1.2, -14), "Pipes, bottles and a bucket. In through the open door, on through the gap round the pipe.", loud=True)
    m.place("Pan cupboard", (3, 1.2, -14.6), "Two decks full of pans. Climb to the shelf, look out of the open drawer front or slip into the wall.", loud=True)
    m.ramp((-8.7, 0, -9.7), (-8.7, 1.2, -11.45), 2.0, look="wood", under=0)
    m.ramp((6.1, 0, -9.7), (6.1, 1.2, -11.45), 2.0, look="wood", under=0)
    m.ramp((-4.0, 1.2, -16.75), (.72, 5, -16.75), 1.6, look="wood", under=1.2)
    m.cylinder((-6.0, 1.2, -14.8), .7, 5.0, "steel", part="pipe")
    m.box((-10.8, 1.2, -17.4), (-9.3, 4.4, -16.0), "paint:yellow", part="cleaner")
    m.cylinder((3.2, 1.2, -16.2), 2.6, 1.9, "copper", part="pot")
    m.cylinder((7.7, 5, -16.2), 2.4, 1.6, "enamel:red", part="pot")
    m.box((-3.9, 5, -13.3), (-2.4, 6.3, -12.2), "enamel:white", part="bowls")
    for hinge, angle, wide, y0, y1 in ((-10.4, 96, 3.4, 1.25, 5.9), (7.8, -104, 3.4, 1.25, 4.55)):      # The leaves of the open doors.
        t = math.radians(angle)
        side = 1 if angle > 0 else -1
        mid = (hinge + side * math.cos(t) * wide / 2, y0, -11.2 + abs(math.sin(t)) * wide / 2)
        m.add("box", (wide, y1 - y0, .3), mid, "oak", "wood", q=turn((0, 1, 0), -angle), part="cupboard door")


def worktop(m):
    m.floor, m.area = "ground", "Worktop"
    sink = (-9.6, -16.6, -4.0, -12.6)
    m.slab((-11.4, -18, 9.6, -11.1), 8.5, WORK, [sink], look="steel", part="worktop")
    m.place("Worktop", (3.5, WORK, -14), "Steel from the fridge to the cooker, in full view of the window.", loud=True)
    m.place("Sink", (-6.8, 6.4, -14.6), "Ankle-deep washing-up water that splashes and gives you away. A plate leans out of it.", loud=True)
    m.box((-9.6, 6.4, -16.6), (-4.0, 6.62, -12.6), "water", part="sink water")
    m.ramp((-8.9, 6.5, -13.5), (-5.2, 9.0, -13.5), 1.6, look="enamel:white", under=6.4)
    m.box((-5.25, 8.7, -14.3), (-3.95, WORK, -12.7), "enamel:white")
    m.box((-7.5, WORK, -17.9), (-6.1, WORK + 2.3, -17.0), "steel", part="tap")
    m.box((-7.2, WORK + 1.5, -17.0), (-6.4, WORK + 2.1, -14.6), "steel", part="spout")
    m.ramp((3.2, WORK, -14.1), (3.2, SILL, -17.35), 1.7, look="wood", under=WORK)                    # A chopping board against the sill.
    m.place("Window sill", (0, SILL, -18.4), "Blue curtains, a pot of basil and the last sun of the day.")
    m.cylinder((-4.4, SILL, -18.5), 1.5, 1.4, "clay", part="basil")
    m.box((-2.6, WORK, -17.6), (-.6, WORK + 2.2, -16.4), "paint:green", part="kettle")
    m.box((6.4, WORK, -14.6), (8.8, WORK + 1.7, -12.4), "steel", part="toaster")
    m.ramp((9.2, WORK, -13.2), (11.7, HOB, -13.2), 1.2, thick=.12, look="wood")                      # A wooden spoon over the gap.
    m.place("The gap", (10.5, 0, -14), "Crumbs, a lost cork and a mouse hole at the back.")


# ---------------------------------------------------------------- the cooker


def cooker(m):
    m.floor, m.area = "ground", "Cooker"
    x0, z0, x1, z1 = COOKER
    voids = [((12.6, 3.4, -16.8), (18.8, 8.2, z1)), ((18.8, 3.4, -13.6), (20, 5.8, -12.0))]
    m.carve((x0, 0, z0), (x1, HOB, z1), voids, "steel", part="cooker")
    m.place("Oven", (15.7, 3.4, -13), "The door is down and the lamp is on. Up the baking tray, out through the wall.", loud=True)
    m.place("Hotplates", (15.7, HOB, -13.8), "Four black islands with a kettle and a pan. The spoon leads back to the worktop.", loud=True)
    m.box((12.6, 3.0, -9.9), (18.8, 3.4, -5.4), "steel:dark", part="oven door")
    m.ramp((15.7, 0, -1.4), (15.7, 3.4, -5.45), 2.6, look="steel:dark", thick=.12, under=0)                   # A baking tray.
    for x in (12.8, 18.6):
        m.box((x - .2, 0, -6.2), (x + .2, 3.0, -5.8), "steel:dark", part="tin leg")
    for x, z in ((13.6, -15.9), (17.7, -15.9), (13.6, -12.0), (17.7, -12.0)):
        m.cylinder((x, HOB, z), 2.7, .12, "iron", part="hotplate")
    m.cylinder((17.7, HOB + .12, -15.9), 2.5, 1.7, "enamel:red", part="pot")
    m.box((14.0, 3.4, -16.6), (17.4, 4.6, -14.8), "wood:bread", part="loaf")


# ---------------------------------------------------------------- the tall cupboard in the corner


def larder(m):
    m.floor, m.area = "ground", "Larder"
    x0, z0, x1, z1 = LARDER
    a, b, c, d = 9.1, 20.0, 7.1, 18.0
    voids = [((a, .4, c), (b, 7.2, d)), ((a, TABLE, c), (b, 13.6, d)), ((a, SHELF, c), (b, 18, d)),
             ((18.3, 7.1, 8.2), (b, 7.7, 13.6)), ((10.4, 13.5, 16.3), (14.6, 14.1, d)),                      # The holes above the stairs.
             ((10.2, .4, z0), (14.0, 7.0, c)), ((14.6, 8.2, z0), (17.4, 13.0, c)),                              # Doors that stand open.
             ((x0, TABLE, 12.0), (a, 10.2, 13.8)), ((x0, SHELF, 15.7), (a, 16.4, 17.3))]                       # To the table and to the long shelf.
    m.carve((x0, 0, z0), (x1, 18, z1), voids, "cherry", part="larder")
    m.floor = "around"
    m.box((x0, 18, z0), (x1, TOP, z1), "cherry", part="larder")
    m.floor = "ground"
    m.place("Larder", (14, .4, 12), "Tins and packets behind the calendar, on three floors under old wallpaper.", loud=True)
    m.place("Middle shelf", (13, TABLE, 12), "One hole leads out to the table. The open door is a balcony over the floor.")
    m.place("Top shelf", (14, SHELF, 11), "Preserves nobody has touched for years, and a way out to the long shelf.")
    m.ramp((12.1, 0, 5.3), (12.1, .42, 6.62), 2.6, look="wood", under=0)
    m.ramp((19.15, .4, 16.7), (19.15, 4.0, 12.5), 1.6, look="planks", under=.4)
    m.ramp((19.15, 4.0, 12.5), (19.15, TABLE, 8.3), 1.6, look="planks")
    m.ramp((18.4, TABLE, 17.15), (14.4, 10.8, 17.15), 1.6, look="planks", under=TABLE)
    m.ramp((14.4, 10.8, 17.15), (10.4, SHELF, 17.15), 1.6, look="planks")
    m.box((9.3, .4, 14.4), (12.4, 4.4, 17.8), "card:grove", part="crate")
    m.cylinder((16.4, .4, 15.6), 2.4, 3.2, "steel", part="tin")
    m.cylinder((16.4, .4, 9.0), 2.0, 2.6, "paint:red", part="tin")
    m.box((9.3, TABLE, 8.0), (10.6, TABLE + 3.2, 11.2), "card:wash", part="packet")
    m.cylinder((15.6, TABLE, 14.0), 2.3, 3.0, "steel", part="tin")
    m.cylinder((17.8, SHELF, 9.4), 2.2, 2.8, "glass:jam", part="jar")
    m.cylinder((15.2, SHELF, 9.0), 2.2, 2.8, "glass:jam", part="jar")
    m.box((11.6, SHELF, 12.0), (13.8, SHELF + 2.4, 13.6), "card:nib", part="packet")
    for hinge, angle, wide, y0, y1 in ((10.2, 118, 3.8, .45, 6.9), (17.4, -112, 2.8, 8.25, 12.9)):
        t = math.radians(angle)
        side = 1 if angle > 0 else -1
        mid = (hinge + side * math.cos(t) * wide / 2, y0, z0 - .2 - abs(math.sin(t)) * wide / 2)
        m.add("box", (wide, y1 - y0, .3), mid, "cherry", "wood", q=turn((0, 1, 0), angle), part="larder door")


# ---------------------------------------------------------------- the table and the long shelf


def table(m):
    m.floor, m.area = "ground", "Table"
    m.box((-9, 6.9, 10), (8.6, TABLE, S), "cherry", part="table top")
    for x, z in ((-8.3, 10.7), (7.5, 10.7), (-8.3, 17.3), (7.5, 17.3)):
        m.box((x - .5, 0, z - .5), (x + .5, 6.9, z + .5), "wood:pink", part="table leg")
    m.place("Table", (-1, TABLE, 13), "Boxes and packets like houses in a street. Reach it from the larder or over the blue tub.", loud=True)
    m.place("Under the table", (0, 0, 14), "Four legs, a mousetrap and plenty of shade.")
    m.box((-6.6, TABLE, 14.2), (-2.9, TABLE + 3.6, 17.4), "card:grove", part="crate")
    m.box((-.4, TABLE, 14.6), (1.1, TABLE + 2.4, 15.9), "card:nib", part="packet")
    m.box((4.3, TABLE, 13.4), (5.9, TABLE + 2.7, 14.4), "card:wash", part="packet")
    m.cylinder((1.9, TABLE, 11.9), 3.0, .3, "enamel:white", part="plate")
    m.box((-17, 0, 11.4), (-11.2, 3.2, 16.6), "paint:blue", part="tub")
    m.place("Blue tub", (-14, 3.2, 13), "Up the ruler, over the lid and along the chopping board onto the table.", loud=True)
    m.ramp((-14.6, 0, 7.4), (-14.6, 3.2, 11.45), 1.5, look="paint:yellow", thick=.12, under=0)
    m.ramp((-14.4, 3.2, 15.3), (-8.95, TABLE, 15.3), 1.6, look="wood", under=3.2 - .02)


def shelf(m):
    m.floor, m.area = "upper", "Long shelf"
    m.box((W, SHELF - .4, 15.3), (8.6, SHELF, S), "wood:pink", part="long shelf")
    m.place("Long shelf", (-6, SHELF, 16.4), "The highest walk in the kitchen, with red cookbooks and an old radio to duck behind.", loud=True)
    m.box((-16.6, SHELF, 16.7), (-14.0, SHELF + 3.0, S), "paint:red", part="books")
    m.box((-3.6, SHELF, 16.7), (-.2, SHELF + 2.2, S), "wood", part="radio")
    m.cylinder((5.0, SHELF, 17.1), 1.5, 2.0, "clay", part="jug")


# ---------------------------------------------------------------- the open floor


def on_the_floor(m):
    m.floor, m.area = "lower", "Kitchen floor"
    x0, x1, z0, z1 = -4.6, .4, -1.6, 1.8                                                      # A box on its side, open at one end and torn at the other.
    m.box((x0, 2.6, z0), (x1, 2.75, z1), "card", part="box tunnel")
    m.box((x0, 0, z0), (x1, 2.6, z0 + .15), "card", part="box tunnel")
    m.box((x0, 0, z1 - .15), (x1, 2.6, z1), "card", part="box tunnel")
    m.box((x0, 0, z0 + .15), (x0 + .15, 2.6, -.2), "card", part="box tunnel")
    m.place("Cardboard box", (-2, 0, 0), "A tunnel through the middle of the floor, open at one end and torn at the other.", loud=True)
    m.box((3.2, 4.2, 3.4), (7.2, 4.6, 7.4), "oak", part="chair seat")                             # A kitchen chair.
    for x in (3.5, 6.9):
        for z in (3.7, 7.1):
            m.box((x - .28, 0, z - .28), (x + .28, 4.2 if z < 5 else 10, z + .28), "oak", part="chair leg")
    m.box((3.78, 6.6, 6.95), (6.62, 9.6, 7.25), "oak", part="chair back")
    m.box((-3.4, 0, 10.8), (-.8, .28, 12.6), "wood", part="mousetrap")
    m.cylinder((8.8, 0, -4.4), 2.6, .8, "paint:blue", part="cat bowl")
    m.box((17.0, 0, 1.8), (19.9, 2.6, 5.4), "wood", part="bottle crate")
    m.box((-19.6, 0, 4.2), (-16.6, 1.9, 8.2), "paper", part="newspapers")
    m.box((-9.4, 0, 1.4), (-7.0, 1.0, 6.0), "velvet", part="slipper")
    m.box((-12.6, 0, 3.0), (-10.2, 1.0, 7.4), "velvet", part="slipper")
    m.cylinder((11.0, 0, .8), 2.2, 2.4, "enamel:red", part="fallen tin")
    m.box((-9.5, 0, -8.9), (.5, .1, -5.0), "canvas:blue", part="mat")


def pictures(m):
    """What hangs on the walls. Nobody bumps into it."""
    m.floor, m.area = "lower", "Kitchen walls"
    k = dict(solid=False)
    m.box((W, 0, -7.6), (W + .35, 19.6, 2.6), "cherry", part="door frame", **k)
    m.box((W + .2, .25, -6.6), (W + .42, 18.6, 1.6), "oak", part="kitchen door", **k)
    m.box((W, 0, 2.6), (W + .12, 10.4, S), "cherry", part="wainscot", **k)
    m.floor = "around"
    m.box((E - .12, 0, -9.9), (E, 10.4, -1.2), "cherry", part="wainscot", **k)
    m.box((E - .12, 2.6, -1.2), (E, 10.4, .6), "cherry", part="wainscot", **k)
    m.box((E - .12, 0, .6), (E, 10.4, 6.6), "cherry", part="wainscot", **k)
    m.floor = "ground"
    m.box((8.45, 9.6, 7.0), (8.6, 20.0, 11.6), "paper:calendar", part="calendar", **k)
    m.floor = "lower"
    for x0, x1 in ((-8.0, -5.6), (5.6, 8.0)):
        m.box((x0, 10.6, -17.9), (x1, 22.4, -17.3), "canvas:blue", part="curtain", **k)
    m.box((-6.3, 16.0, -19.38), (6.3, 16.5, -19.0), "wood:pink", part="window bar", **k)
    m.box((-.25, SILL, -19.38), (.25, 21, -19.0), "wood:pink", part="window bar", **k)
    m.floor = "around"
    m.box((E - .25, 12.2, -8.4), (E, 20.4, 5.2), "cork", part="cork board", **k)
    m.box((-6, 23.2, -2.4), (6, 24, .4), "steel", part="ceiling light", **k)
    m.add("cylinder", (4.6, .4, 4.6), (-5, 19.6, 17.9), "enamel:white", "ceramic", solid=False, q=turn((1, 0, 0), 90), part="clock")


# ---------------------------------------------------------------- where rounds begin, and what stands about


def starts(m):
    m.hunters = [dict(at=[x, 0.0, z], yaw=-90) for x in (-18.2, -16.6, -15.0) for z in (-.6, 1.4)]
    m.props = [dict(at=[x, y, z], yaw=a) for x, y, z, a in ((3.0, 0, 13.6, 0), (12.6, .4, 10.0, 0), (-15.6, 1.4, -11.8, 180), (6.0, 1.2, -14.0, 180), (5.0, WORK, -13.0, 180), (3.4, TABLE, 11.4, 0),
                                                            (15.6, 3.4, -11.6, 180), (-10.0, SHELF, 16.2, 0), (21.7, 0, 3.0, 0))]
    m.zone("Fridge", "stone", (-20, 1.2, -18), (-11.4, 17, -9.4))
    m.zone("Cupboards", "interior", (-11.4, 0, -18), (9.6, 8.5, -11.4))
    m.zone("Oven", "stone", (11.4, 0, -18), (20, 9.3, -9.9))
    m.zone("Larder", "interior", (8.6, 0, 6.6), (20, 18, 18))
    for lo, hi in (((FAR_W, 0, FAR_N), (W, 24, 18.6)), ((E, 0, FAR_N), (FAR_E, 24, 18.6)), ((FAR_W, 0, FAR_N), (FAR_E, 11.2, N))):
        m.zone("Inside the walls", "attic", lo, hi)
    m.zone("Kitchen", "interior", m.lo, m.hi)
    cold, warm = "#5fe0ea", "#ffb45e"
    # The ceiling light: spread out and turned to the ceiling, so that the room gets soft light from above that stops at cupboards and the table.
    for x in (-9.5, -3.2, 3.2, 9):
        for z in (-7, 5):
            m.lamp((x, 18.8, z), 11, "#ffe2b4", 40)
    for at, r, c, s in (((-15.7, 4.6, -16.6), 8, cold, 5), ((-15.7, 8.4, -16.6), 8, cold, 4.5), ((-15.7, 11.8, -16.8), 8, cold, 4.5), ((-15.7, 16.0, -16.6), 8, cold, 5), ((-15.4, 5.4, -9.8), 10, cold, 7), ((15.7, 7.8, -16.2), 9, "#ff9a3d", 3.5),
                        ((-7.7, 5.6, -16.6), 7, warm, 2), ((2.4, 4.4, -13.4), 7, warm, 2), ((3.6, 8.2, -15.0), 8, warm, 2), ((14, 6.8, 12.6), 11, warm, 4), ((14, 13.2, 12.0), 11, warm, 4), ((14, 17.6, 12.0), 11, warm, 2.5),
                        ((21.7, 3.0, 14.8), 7, warm, 2), ((21.7, 3.4, 3), 7, warm, 1.6), ((21.7, 6.2, -12), 8, warm, 1.6), ((17, 11.6, -19.7), 7, warm, 1.6), ((7.5, 6, -19.7), 7, warm, 1.6), ((-2.0, 10.6, -19.7), 7, warm, 1.6),
                        ((-22.2, 4.4, 14.8), 7, warm, 1.6), ((-22.2, 9.6, 5), 7, warm, 1.6), ((-22.2, 16.4, 16), 7, warm, 1.6)):
        m.lamp(at, r, c, s)


def objects(m):
    """Spots for loose objects, scattered evenly over every level, clear of whatever stands there."""
    rng = random.Random(4)
    flats = [s for s in m.solids if s["turn"] == [0, 0, 0, 1]]
    ramps = [s for s in m.solids if s.get("part") == "ramp"]

    def free(x, y, z, r, tall):
        for s in m.solids:
            (w, h, d), (a, b, c) = s["size"], s["at"]
            if s["turn"] != [0, 0, 0, 1]:
                w = d = math.hypot(w, d) * (.75 if s.get("part") != "ramp" else .72)
                if s.get("part") == "ramp":
                    lean = s["size"][2] * .5
                    along_x = abs(s["turn"][1]) > .3 and abs(abs(s["turn"][1]) - .7) < .2
                    w, d = (2 * lean, s["size"][0]) if along_x else (s["size"][0], 2 * lean)
                h += 5 if s.get("part") == "ramp" else 0
                b -= 2.5 if s.get("part") == "ramp" else 0
            if b < y + tall and b + h > y + .12 and abs(x - a) < w / 2 + r and abs(z - c) < d / 2 + r:
                return False
        return True

    def held(x, y, z, r):
        return all(any(abs(s["at"][1] + s["size"][1] - y) < .12 and abs(x + i * r - s["at"][0]) <= s["size"][0] / 2 and abs(z + j * r - s["at"][2]) <= s["size"][2] / 2 for s in flats) for i in (-1, 1) for j in (-1, 1))

    starts = [s["at"] for s in m.hunters + m.props]
    kinds = [(BIG, 1.15, 2.0), (LARGER, 1.1, 2.0), (ANY, 1.0, 1.7), (MID, .75, 1.5), (SMALLER, .7, 1.4), (TINY, .42, .8)]

    def fill(area, rect, y, gap, only=None):
        m.area = area
        x0, z0, x1, z1 = rect
        gap *= 1.14                                                 # So that Hunters win half of the rounds between bots.
        nx, nz = max(1, round((x1 - x0) / gap)), max(1, round((z1 - z0) / gap))
        for i in range(nx):
            for j in range(nz):
                order = [k for k in kinds if only is None or k[0] in only]
                first = rng.choice((0, 0, rng.randrange(len(order))))   # Large things are what is hard to place.
                for tiers, r, tall in order[first:] + [k for k in order if k[1] < order[first][1]]:
                    for _ in range(4):
                        x, z = x0 + (i + rng.uniform(.18, .82)) * (x1 - x0) / nx, z0 + (j + rng.uniform(.18, .82)) * (z1 - z0) / nz
                        if free(x, y, z, r, tall) and held(x, y, z, min(r, .5)) and all(math.dist((x, z), (s[0], s[2])) > r + 1.5 or abs(s[1] - y) > 2 for s in starts):
                            m.spot(x, y, z, tiers, rng.choice((0, 0, 90, 20, -25)))
                            break
                    else:
                        continue
                    break

    small = (MID, SMALLER, TINY)
    fill("Kitchen floor", (-19.4, -9.0, 19.4, 9.6), 0, 3.3)
    fill("Under the table", (-9, 9.8, 8.4, 17.8), 0, 3.2)
    fill("Behind the tub", (-19.8, 9, -9.4, 17.8), 0, 3.0)
    fill("The gap", (9.6, -17.8, 11.4, -10.2), 0, 2.6, (TINY, SMALLER))
    fill("Fridge", (-19.4, -17.4, -12, -10), 1.4, 2.5)
    fill("Fridge", (-19.4, -17.4, -12, -10.4), 5.2, 2.5, small)
    fill("Fridge", (-19.4, -17.4, -12, -10.4), WORK, 2.5, small)
    fill("Freezer", (-19.4, -17.4, -12, -9.8), 12.8, 2.6)
    fill("Under the sink", (-11, -17.6, -4.4, -12), 1.2, 2.5)
    fill("Pan cupboard", (-4, -17.6, 9.2, -12), 1.2, 2.6)
    fill("Pan cupboard", (-4, -17.6, 9.2, -12), 5, 2.6)
    fill("Worktop", (-11.2, -17.8, 9.4, -11.3), WORK, 2.6)
    fill("Window sill", (-5.8, -19.3, 5.8, -17.4), SILL, 2.2, (TINY, MID))
    fill("Hotplates", (11.6, -17.8, 19.8, -10.1), HOB, 2.7)
    fill("Hotplates", (12.4, -17.2, 19.0, -10.8), HOB + .12, 3.8, small)
    fill("Oven", (12.6, -16.8, 18.8, -5.6), 3.4, 2.7)
    fill("Larder", (9.1, 7.1, 20, 18), .4, 2.7)
    fill("Larder", (9.1, 7.1, 20, 18), TABLE, 2.6)
    fill("Larder", (9.1, 7.1, 20, 18), SHELF, 2.6)
    fill("Table", (-8.9, 10.1, 8.5, 17.9), TABLE, 2.7)
    fill("Blue tub", (-17, 11.4, -11.2, 16.6), 3.2, 2.7, small)
    fill("Long shelf", (-19.8, 15.4, 8.4, 17.9), SHELF, 2.4, small)
    fill("The hollow wall", (20.5, -1, 22.9, 17.4), 0, 2.4, (TINY, SMALLER))
    fill("The hollow wall", (20.5, -18, 22.9, -8), 3.4, 2.6, (TINY, SMALLER))
    fill("The back stairs", (-23.9, 13.2, -20.5, 17.6), 0, 2.4, (TINY, SMALLER))
    m.thin(2.5)
