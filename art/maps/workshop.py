"""Map 2, the clockwork toy workshop: the attic of a toymaker's house, on three storeys.

    lower   -3.2 m   engine room, storeroom, boiler room, packing room
    main     0.0 m   great hall, paint room, sewing room, toy shop, library, drawing office
    upper    3.4 m   galleries round the hall, clock room, kite loft, puppet theatre, train room, inventor's loft
"""
from layout import ANY, BIG, LARGER, MID, SMALLER, TINY, Layout, Opening as O

LOW, UP, SLAB = -3.2, 3.4, 0.35
ROOF = 5.9   # Where the walls of the wings end.
HIGH = 7.8   # Where the walls of the hall end.


def build():
    m = Layout("workshop", "Clockwork Toy Workshop", (-19, LOW, -14), (19, 12.0, 14), sun_heading=157, hunt_seconds=220)
    m.reflection = dict(at=[0, 4.6, 7], lo=[-8.2, 0, -10.2], hi=[8.2, 11.5, 14])  # The open hall. The middle of the map is inside the toy castle.
    lower(m)
    floors(m)
    shell(m)
    hall(m)
    behind_the_clock(m)
    brushes_and_paint(m)
    sewing(m)
    office(m)
    library(m)
    shop(m)
    galleries(m)
    west_loft(m)
    east_loft(m)
    roofs(m)
    neighbours(m)
    starts(m)
    m.thin(2.9)
    return m


def spots(m, y, rows):
    for x, z, tiers, *yaw in rows:
        m.spot(x, y, z, tiers, *(yaw or [0]))


# ---------------------------------------------------------------- the cellars, which hold the machinery

ENGINE = (-7.6, -10.0, 8.0, 3.0)
STORE = (-18.6, -7.0, -9.2, 8.6)
BOILER = (9.2, -9.4, 18.6, -4.6)
PACKING = (9.2, -4.2, 18.6, 11.0)
PASSAGES = [(-9.2, -5.6, -7.6, -3.9), (-9.2, .6, -7.6, 2.3), (8.0, -.9, 9.2, .9), (8.0, -8.8, 9.2, -7.2)]
BOILER_DOORS = [(10.2, -4.6, 11.8, -4.2), (15.4, -4.6, 17.0, -4.2)]

PIT = (-2.6, -7.2, 2.6, -3.2)
HALL_STAIR = (6.4, -5.3, 8.0, -1.5)
SEWING_STAIR = (-18.6, 4.3, -17.0, 8.1)
LIBRARY_STAIR = (17.0, -3.1, 18.6, .7)
CHUTE = (16.9, 5.6, 18.3, 9.0)


def lower(m):
    m.floor, m.area = "lower", "Engine room"
    m.slab((-19, -14, 19, 14), LOW - .5, LOW, look="paving:dark")
    m.slab((-19, -14, 19, 14), LOW, -SLAB, [ENGINE, STORE, BOILER, PACKING, *PASSAGES, *BOILER_DOORS], look="brick")
    for x0, z0, x1, z1 in PASSAGES + BOILER_DOORS:
        across = "z" if (x0, z0, x1, z1) in PASSAGES else "x"
        m.box((x0, LOW + 2.4, z0), (x1, -SLAB, z1), "brick")
        a, b, c, d = (z0, z1, x0, x1) if across == "z" else (x0, x1, z0, z1)
        m.openings.append(dict(kind="arch", axis=across, along=(a + b) / 2, across=(c + d) / 2, thick=d - c, width=b - a,
                               sill=LOW, head=LOW + 2.4, floor=m.floor, area=m.area))
    m.place("Engine room", (0, LOW, -1.5), "The works under the great clock. Daylight falls in through the pit, and five ways lead out.", loud=True)
    m.cylinder((0, LOW, -5.2), 1.5, .5, "iron", part="shaft foot")                          # The main shaft, from here to the clock.
    m.cylinder((0, LOW + .5, -5.2), .36, 9.4, "iron", part="shaft")
    m.cylinder((0, -1.9, -5.2), 3.0, .3, "brass", part="gear")                              # Land on this one on the way down.
    for x, z in ((-4.4, -6.8), (-4.4, -.8), (3.9, -.8), (3.9, -8.4)):
        m.box((x - .3, LOW, z - .3), (x + .3, -SLAB, z + .3), "brick")
    m.box((-7.2, LOW, -9.6), (-5.0, LOW + 1.5, -7.9), "iron", part="engine")
    m.box((-2.4, LOW, 2.0), (1.0, LOW + .92, 3.0), "wood", part="workbench", face="-z")
    m.box((3.4, LOW, 2.3), (5.6, LOW + 1.9, 3.0), "wood", part="shelves", face="-z")
    m.stairs((7.2, LOW, -6.0), "+z", 1.6, -LOW, look="wood", under=LOW)
    spots(m, LOW, ((-6.4, -6.4, LARGER), (-2.8, -8.8, ANY), (1.4, -9.0, SMALLER), (5.6, -9.0, BIG), (5.2, -6.6, MID), (-3.0, -3.0, SMALLER), (-6.6, -2.6, ANY, 90),
                   (-6.6, 2.2, BIG), (-3.6, 1.0, MID), (.2, .4, SMALLER), (2.6, -2.6, ANY), (5.0, -4.0, MID), (6.8, .9, LARGER), (2.4, 1.4, TINY), (-5.2, -4.4, TINY)))
    for x in (-1.6, .2):
        m.spot(x, LOW + .92, 2.5, TINY)
    m.spot(-.8, -1.6, -6.0, TINY)

    m.area = "Storeroom"
    m.place("Storeroom", (-14, LOW, 0), "Rows of shelves full of parts. Stairs climb to the sewing room.", loud=True)
    for z in (-3.6, -.4):
        m.box((-15.8, LOW, z), (-11.6, LOW + 2.0, z + .7), "wood", part="shelves", face="+z")
    m.box((-18.6, LOW, -5.6), (-17.9, LOW + 2.0, -1.8), "wood", part="shelves", face="+x")
    m.box((-14.6, LOW, 7.6), (-10.6, LOW + .9, 8.6), "wood", part="workbench", face="-z")
    m.box((-14.2, LOW, 3.4), (-13.6, -SLAB, 4.0), "brick")
    m.stairs((-17.8, LOW, 3.6), "+z", 1.6, -LOW, look="wood", under=LOW)
    spots(m, LOW, ((-17.4, -6.4, ANY), (-13.4, -6.2, BIG), (-10.2, -6.3, MID), (-16.8, -.2, SMALLER), (-10.4, -2.6, LARGER, 90), (-13.6, -1.9, MID), (-17.8, 2.2, MID),
                   (-15.6, 1.4, LARGER), (-11.6, 1.6, ANY), (-15.8, 4.6, ANY, 90), (-11.0, 4.4, BIG), (-15.8, 7.6, SMALLER), (-12.6, 6.2, MID), (-9.9, 6.4, SMALLER)))
    for x in (-13.6, -11.6):
        m.spot(x, LOW + .9, 8.1, TINY)

    m.area = "Boiler room"
    m.place("Boiler room", (13, LOW, -7), "Hot, dim and small, with a fire that crackles over your footsteps. Three ways out.")
    m.box((16.4, LOW, -8.6), (18.6, LOW + 2.2, -5.6), "iron", part="boiler", face="-x")
    m.box((11.4, LOW, -9.4), (14.4, LOW + .8, -8.5), "wood", part="coal")
    spots(m, LOW, ((10.2, -5.6, ANY), (15.4, -8.7, MID), (13.4, -5.4, LARGER), (14.8, -6.8, SMALLER), (11.6, -7.2, TINY), (17.8, -5.0, TINY)))
    m.spot(13.0, LOW + .8, -8.9, TINY)

    m.area = "Packing room"
    m.place("Packing room", (13, LOW, 4), "Toys wait here for their boxes. The toy chute drops in from the shop, and stairs go up to the library.", loud=True)
    m.stairs((17.8, LOW, 1.4), "-z", 1.6, -LOW, look="wood", under=LOW)
    m.ramp((17.6, LOW, 5.4), (17.6, 0, 9.0), 1.4, look="paint:red", under=LOW)
    for x in (16.87, 18.33):
        m.rail((x, LOW, 5.4), (x, 0, 9.0), height=.5, look="paint:yellow")
    m.box((11.2, LOW, 3.0), (14.4, LOW + .9, 4.2), "wood", part="table")
    m.box((9.2, LOW, 6.4), (9.9, LOW + 2.0, 10.0), "wood", part="shelves", face="+x")
    m.box((11.6, LOW, 10.2), (15.0, LOW + .5, 11.0), "wood", part="rack")
    m.box((13.0, LOW, -.9), (13.6, -SLAB, -.3), "brick")
    m.box((13.0, LOW, 6.8), (13.6, -SLAB, 7.4), "brick")
    spots(m, LOW, ((10.2, -3.4, BIG), (13.4, -3.2, ANY), (15.6, -1.4, LARGER, 90), (10.4, 1.8, MID), (15.6, 1.8, ANY), (12.6, 1.2, SMALLER), (15.8, 4.4, MID), (11.0, 5.6, LARGER),
                   (14.8, 6.0, SMALLER), (11.4, 8.4, ANY, 90), (15.2, 8.6, BIG), (17.8, 10.2, MID), (10.4, 10.4, MID), (17.9, 3.2, SMALLER)))
    for x in (11.8, 13.6):
        m.spot(x, LOW + .9, 3.6, TINY)
    for x in (12.4, 14.2):
        m.spot(x, LOW + .5, 10.6, TINY)


# ---------------------------------------------------------------- floors and outer walls


BRUSH_STAIR = (-15.2, -13.6, -11.3, -12.2)
VOID = (-15.6, -6.4, -11.2, -1.8)
OFFICE_STAIR = (17.2, -11.3, 18.6, -7.4)
SHOP_STAIR = (10.9, 3.0, 14.8, 4.4)


def floors(m):
    m.floor, m.area = "ground", "Great hall"
    m.slab((-19, -14, 19, 14), -SLAB, 0, [PIT, HALL_STAIR, SEWING_STAIR, LIBRARY_STAIR, CHUTE], look="wood")
    m.floor = "upper"
    low = UP - SLAB
    m.slab((-19, -14, -8, 14), low, UP, [BRUSH_STAIR, VOID], look="wood")
    m.slab((8, -14, 19, 14), low, UP, [OFFICE_STAIR, SHOP_STAIR], look="wood")
    m.slab((-8, -14, 8, -10), low, UP, look="wood")
    m.slab((-8, -10, -5.6, 6.4), low, UP, look="wood")
    m.slab((5.6, -10, 8, 6.4), low, UP, look="wood")
    m.slab((-5.6, -10, 5.6, -8), low, UP, look="wood")


def shell(m):
    """The outer walls, with glass in every window: the whole map is indoors."""
    def glazed(at, width, sill, head):
        return O(at, width, sill, head, "glass")
    k = dict(look="plaster:cream")
    for floor, y0, y1 in (("ground", 0, UP - SLAB), ("upper", UP, ROOF)):
        m.floor, m.area = floor, "Outer walls"
        sides = [glazed(x, 1.7, .9, 2.3) for x in (-15.4, -11.2, 11.4, 15.6)]
        m.wall_x(-19, -8, 13.6, 14, y0, y1, sides[:2], **k)
        m.wall_x(8, 19, 13.6, 14, y0, y1, sides[2:], **k)
        m.wall_x(-19, 19, -14, -13.6, y0, y1, [glazed(-4.4, 1.5, .9, 2.3), glazed(4.4, 1.5, .9, 2.3)] if floor == "upper" else [], **k)
        m.wall_z(-13.6, 13.6, -19, -18.6, y0, y1, [glazed(z, 1.7, .9, 2.3) for z in (-5.4, 11.0)], **k)
        m.wall_z(-13.6, 13.6, 18.6, 19, y0, y1, [glazed(z, 1.7, .9, 2.3) for z in ((-1.6, 11.4) if floor == "upper" else (-12.4, 11.4))], **k)
    m.floor, m.area = "ground", "Great hall"
    m.wall_x(-8, 8, 13.6, 14, 0, HIGH, [O(0, 5.2, 1.5, 7.0, "great window")], **k)             # The great arched window.
    for x in (-8.4, 8.0):                                                        # The hall stands higher than the wings.
        m.box((x, ROOF, -14), (x + .4, HIGH, 14), "plaster:sage")
    m.wall_x(-8, 8, -10.4, -10, ROOF, HIGH, look="plaster:sage")
    for o in m.openings:
        if o["kind"] in ("glass", "great window"):
            half, a, b = o["width"] / 2, o["sill"], o["head"]
            x, z = (o["along"], o["across"]) if o["axis"] == "x" else (o["across"], o["along"])
            w, d = (half, .04) if o["axis"] == "x" else (.04, half)
            m.box((x - w, a, z - d), (x + w, b, z + d), "glass", see_through=True, part="pane")


# ---------------------------------------------------------------- the great hall


def hall(m):
    m.floor, m.area = "ground", "Great hall"
    top = UP - SLAB
    k = dict(look="plaster:sage")
    m.wall_z(-13.6, 13.6, -8.4, -8.0, 0, top, [O(-12.0, 1.3), O(-6.0, 2.4, 0, 2.5, "arch"), O(-1.6, 2.2, .9, 2.3, "window"), O(4.0, 2.2, 0, 2.5, "arch"), O(12.4, 1.4)], **k)
    m.wall_z(-13.6, 13.6, 8.0, 8.4, 0, top, [O(-12.0, 1.3), O(-7.6, 1.4), O(-2.8, 2.2, .9, 2.3, "window"), O(.6, 2.2, 0, 2.5, "arch"), O(4.3, 1.6, 0, 2.4), O(6.6, 1.6, .9, 2.3, "window"), O(12.5, 1.5)], **k)
    m.wall_x(-8.0, 8.0, -10.4, -10.0, 0, top, [O(-4.4, 1.5, 0, 2.4), O(4.4, 1.5, 0, 2.4)], **k)
    m.place("Great hall", (0, 0, 1.6), "High and bright, under the great clock. Fast to cross, but the galleries look down on every step.", loud=True)
    # The pit, where the works of the clock come up through the floor.
    x0, z0, x1, z1 = PIT
    m.rail((x0, 0, z0 - .03), (x1, 0, z0 - .03), look="brass")
    m.rail((x0 - .03, 0, z0), (x0 - .03, 0, z1), look="brass")
    m.rail((x1 + .03, 0, z0), (x1 + .03, 0, z1), look="brass")
    m.rail((x0, 0, z1 + .03), (-.9, 0, z1 + .03), look="brass")
    m.rail((.9, 0, z1 + .03), (x1, 0, z1 + .03), look="brass")
    m.cylinder((0, 2.7, -5.2), 2.2, .25, "brass", part="gear")
    m.place("Clock pit", (0, 0, -3.0), "Step through the gap to drop onto the great gear and down into the engine room.", loud=True)
    x0, z0, x1, z1 = HALL_STAIR
    m.box((x0 - .12, 0, z0 - .12), (x0, .95, z1), "wood", part="panel")
    m.box((x0, 0, z0 - .12), (x1, .95, z0), "wood", part="panel")
    # The toy castle in the middle.
    m.place("Toy castle", (0, 0, 5.2), "Three gates, walls you can look over, and a keep to run round.", loud=True)
    c = dict(look="paint:red", part="castle wall")
    m.wall_x(-2.6, 2.6, 3.0, 3.3, 0, 1.25, [O(-1.0, 1.2, 0, 9, "gap")], **c)
    m.wall_x(-2.6, 2.6, 7.1, 7.4, 0, 1.25, [O(1.0, 1.2, 0, 9, "gap")], **c)
    m.wall_z(3.3, 7.1, -2.6, -2.3, 0, 1.25, **c)
    m.wall_z(3.3, 7.1, 2.3, 2.6, 0, 1.25, [O(4.9, 1.2, 0, 9, "gap")], **c)
    for x in (-2.45, 2.45):
        for z in (3.15, 7.25):
            m.cylinder((x, 0, z), .95, 2.1, "paint:yellow", part="castle tower")
    m.box((-.55, 0, 4.7), (.55, 1.7, 5.8), "paint:blue", part="castle keep")
    # The platform under the great window.
    m.place("Window seat", (0, .6, 12), "The sunniest place in the house. You can see all of the hall, and all of it can see you.")
    m.box((-4.4, 0, 10.8), (4.4, .6, 13.6), "wood", part="podium")
    m.stairs((0, 0, 10.2), "+z", 3.4, .6, look="wood", under=0)
    m.box((-2.5, .6, 12.9), (2.5, 1.05, 13.6), "velvet", part="window seat")
    # Two workbenches, and the way up to each gallery.
    m.box((-5.2, 0, -2.4), (-4.1, .92, 1.2), "wood", part="workbench", face="+x")
    m.box((3.6, 0, -1.2), (4.7, .92, 1.6), "wood", part="workbench", face="-x")
    m.stairs((-7.2, 0, 11.2), "-z", 1.6, UP, look="wood", under=0)
    m.rail((-6.37, 0, 11.2), (-6.37, UP, 6.4), look="wood")
    m.ramp((7.2, 0, 11.4), (7.2, UP, 6.4), 1.5, look="paint:blue", under=0)
    for x in (6.42, 7.97):
        m.rail((x, 0, 11.4), (x, UP, 6.4), height=.5, look="paint:yellow")
    m.place("Toy slide", (7.2, 0, 11.9), "From the east gallery down to the hall in one second. You can also run up it.", loud=True)
    for x in (-5.76, 5.76):
        for z in (-7.9, -3.3, 1.8, 6.2):
            m.box((x - .13, 0, z - .13), (x + .13, top, z + .13), "wood", part="post")
    spots(m, 0, ((-6.8, -8.8, BIG), (-4.0, -8.6, MID), (0, -8.8, ANY), (3.6, -8.6, SMALLER), (6.8, -9.0, MID), (-4.4, -5.6, LARGER, 90), (4.2, -5.4, ANY, 90), (5.2, -2.8, SMALLER),
                 (-7.2, -3.4, ANY, 90), (-6.8, .6, MID), (-2.2, -1.4, SMALLER), (1.6, -1.6, MID), (-1.8, 1.2, BIG, 20), (1.6, 1.2, SMALLER), (6.9, 2.6, MID), (4.6, 3.6, BIG),
                 (-4.4, 3.6, MID), (-1.6, 5.6, SMALLER), (1.5, 6.2, TINY), (-1.2, 3.9, TINY), (-4.6, 6.6, ANY), (4.6, 7.0, MID), (-3.2, 9.0, LARGER), (.2, 8.7, SMALLER), (3.0, 9.4, ANY),
                 (-5.6, 9.4, MID), (5.6, 9.8, SMALLER), (-6.0, 12.6, BIG), (5.6, 12.8, MID), (7.2, 8.0, SMALLER)))
    spots(m, .6, ((-3.6, 11.6, ANY), (3.6, 11.6, LARGER), (-3.6, 13.0, MID), (3.6, 13.0, SMALLER), (1.2, 12.0, TINY)))
    for x, y, z in ((-4.65, .92, -1.6), (-4.65, .92, .4), (4.15, .92, -.4), (4.15, .92, .9), (-1.6, 1.05, 13.2), (.4, 1.05, 13.2), (0, 1.7, 5.25)):
        m.spot(x, y, z, TINY)
    m.lamp((-7.7, 2.3, -3.6), 5, flicker=True)
    m.lamp((7.7, 2.3, 2.5), 5, flicker=True)
    m.lamp((-7.7, 2.3, 1.6), 5, flicker=True)


def behind_the_clock(m):
    m.floor, m.area = "ground", "Behind the clock"
    m.place("Behind the clock", (-5, 0, -12), "A narrow way behind the pendulum, from the paint side to the hunters' side.")
    m.box((-1.5, 0, -12.9), (1.5, 2.5, -11.7), "wood", part="pendulum case", face="+z")
    m.box((-6.8, 0, -13.6), (-3.2, .5, -12.9), "wood", part="rack")
    spots(m, 0, ((-2.6, -11.2, SMALLER), (2.6, -13.0, LARGER), (0, -13.25, TINY), (6.6, -13.0, ANY), (5.8, -11.2, SMALLER), (-7.3, -10.9, TINY)))
    for x in (-6.0, -4.2):
        m.spot(x, .5, -13.25, TINY)
    m.lamp((3.0, 2.4, -12.2), 5)
    m.lamp((-3.0, 2.4, -12.2), 5)


# ---------------------------------------------------------------- the west side: paint and cloth


def brushes_and_paint(m):
    m.floor, m.area = "ground", "Brush store"
    top = UP - SLAB
    k = dict(look="plaster:cream")
    m.wall_x(-18.6, -8.4, -9.6, -9.2, 0, top, [O(-16.6, 1.4), O(-11.0, 1.7, .9, 2.2, "window")], **k)
    m.place("Brush store", (-13, 0, -10.8), "A small room with the stairs to the kite loft.")
    m.stairs((-10.4, 0, -12.9), "-x", 1.4, UP, look="wood", under=0)
    m.box((-18.6, 0, -13.6), (-18.0, 1.9, -11.2), "wood", part="shelves", face="+x")
    spots(m, 0, ((-16.8, -12.8, ANY), (-14.6, -11.4, MID), (-12.6, -10.2, SMALLER), (-9.6, -10.3, MID), (-17.9, -10.2, LARGER)))
    m.lamp((-14.0, 2.4, -10.6), 5)

    m.area = "Paint room"
    m.place("Paint room", (-13.4, 0, -1), "Open to the kite loft above, so you can be seen, or dropped in on, from upstairs.", loud=True)
    m.wall_x(-18.6, -8.4, 1.8, 2.2, 0, top, [O(-10.4, 1.4), O(-14.4, 2.0, .9, 2.2, "window")], **k)
    m.cylinder((-13.4, 0, -4.1), 2.2, 1.1, "copper", part="vat")                           # The great mixing vat.
    m.box((-18.6, 0, -8.0), (-17.5, .92, -3.8), "wood", part="workbench", face="+x")
    m.box((-18.6, 0, -2.0), (-17.9, 1.9, .8), "wood", part="shelves", face="+x")
    m.box((-14.2, 0, -9.2), (-12.4, .9, -8.4), "wood", part="cupboard", face="+z")
    m.box((-9.2, 0, -4.2), (-8.4, 1.0, -3.0), "wood", part="cupboard", face="-x")
    m.box((-16.8, 0, .9), (-15.6, 1.9, 1.8), "wood", part="shelves", face="-z")
    spots(m, 0, ((-16.2, -7.6, BIG), (-10.0, -8.4, ANY), (-15.8, -5.6, MID), (-10.8, -5.8, LARGER), (-16.0, -2.4, ANY), (-11.2, -1.4, MID), (-13.6, -1.2, BIG, 20), (-9.4, -.2, SMALLER),
                 (-13.2, .9, ANY), (-17.2, 1.2, TINY), (-9.4, 1.2, MID), (-13.4, -6.6, SMALLER)))
    for x, y, z in ((-18.0, .92, -7.2), (-18.0, .92, -5.8), (-18.0, .92, -4.4), (-13.3, .9, -8.8), (-8.8, 1.0, -3.6)):
        m.spot(x, y, z, TINY)
    m.lamp((-10.0, 2.4, -7.0), 5)
    m.lamp((-17.6, 2.4, -.4), 5)


def sewing(m):
    m.floor, m.area = "ground", "Sewing room"
    m.place("Sewing room", (-13, 0, 5), "Cloth, cushions and a big curtain to slip behind. Stairs go down to the storeroom.", loud=True)
    m.box((-15.0, 0, 6.0), (-11.8, .86, 7.6), "wood", part="cutting table")
    m.box((-9.1, 0, 6.4), (-8.4, 1.9, 9.8), "wood", part="cloth shelves", face="-x")
    m.box((-14.6, 0, 10.0), (-10.4, 2.2, 10.2), "velvet", part="curtain")
    m.box((-18.0, 0, 12.8), (-13.4, .5, 13.6), "velvet", part="cushion bench")
    x0, z0, x1, z1 = SEWING_STAIR
    m.box((x0, 0, z0 - .12), (x1 + .12, .95, z0), "wood", part="panel")
    m.box((x1, 0, z0), (x1 + .12, .95, z1), "wood", part="panel")
    spots(m, 0, ((-17.6, 3.2, MID), (-15.2, 3.4, ANY), (-12.4, 3.4, SMALLER), (-9.6, 5.6, MID), (-15.8, 8.6, BIG, 90), (-12.6, 8.8, SMALLER), (-10.6, 8.4, ANY), (-17.8, 10.6, LARGER, 90),
                 (-15.6, 11.4, MID), (-12.8, 11.2, ANY), (-10.0, 11.4, LARGER), (-11.6, 13.0, SMALLER), (-9.3, 13.0, TINY)))
    for x, y, z in ((-14.4, .86, 6.6), (-12.6, .86, 7.0), (-17.2, .5, 13.2), (-15.4, .5, 13.2), (-14.0, .5, 13.2)):
        m.spot(x, y, z, TINY)
    m.lamp((-13.4, 2.4, 4.8), 5.5)
    m.lamp((-12.6, 2.4, 12.0), 5)


# ---------------------------------------------------------------- the east side: plans, books and toys


def office(m):
    m.floor, m.area = "ground", "Drawing office"
    top = UP - SLAB
    k = dict(look="plaster:apricot")
    m.wall_x(8.4, 18.6, -6.0, -5.6, 0, top, [O(10.2, 1.4), O(14.4, 2.0, .9, 2.2, "window")], **k)
    m.place("Drawing office", (12, 0, -10), "Where the toys are designed. Hunters start here, with four ways out.")
    m.stairs((17.9, 0, -12.2), "+z", 1.4, UP, look="wood", under=0)
    m.box((13.6, 0, -9.0), (16.0, .92, -7.8), "wood", part="workbench", face="-z")
    m.box((13.6, 0, -13.6), (16.4, 1.0, -12.9), "wood", part="cupboard", face="+z")
    spots(m, 0, ((9.2, -13.0, MID), (12.6, -13.0, SMALLER), (16.2, -11.0, ANY), (9.2, -9.4, SMALLER), (12.2, -7.0, LARGER), (16.4, -6.7, MID), (9.0, -6.6, TINY)))
    for x, y, z in ((14.2, .92, -8.4), (15.4, .92, -8.4), (14.4, 1.0, -13.25), (15.7, 1.0, -13.25)):
        m.spot(x, y, z, TINY)
    m.lamp((12.0, 2.4, -10.0), 5.5)


def library(m):
    m.floor, m.area = "ground", "Library"
    top = UP - SLAB
    k = dict(look="plaster:apricot")
    m.wall_x(8.4, 18.6, 2.6, 3.0, 0, top, [O(16.4, 1.5)], **k)
    m.place("Library", (12.8, 0, -4.6), "Two tall bookcases to circle. Stairs go down to the packing room.", loud=True)
    for x in (11.0, 14.0):
        m.box((x, 0, -3.8), (x + .7, 2.2, -.4), "wood", part="bookcase", face="-x")
    m.box((9.4, 0, 2.0), (14.4, 2.3, 2.6), "wood", part="bookcase", face="-z")
    m.box((12.0, 0, .4), (13.6, .8, 1.3), "wood", part="table")
    x0, z0, x1, z1 = LIBRARY_STAIR
    m.box((x0 - .12, 0, z0), (x0, .95, z1 + .12), "wood", part="panel")
    m.box((x0, 0, z1), (x1, .95, z1 + .12), "wood", part="panel")
    spots(m, 0, ((9.2, -4.8, ANY), (12.8, -4.9, MID), (16.0, -4.8, LARGER), (9.4, -1.6, BIG, 90), (12.8, -2.2, MID), (15.7, -1.6, SMALLER), (10.2, 1.2, SMALLER), (15.2, 1.4, MID), (17.8, 1.7, ANY),
                 (12.8, -.4, TINY)))
    for x in (12.4, 13.2):
        m.spot(x, .8, .85, TINY)
    m.lamp((12.85, 2.5, -2.0), 5.5)
    m.lamp((16.0, 2.4, 1.0), 4.5)


def shop(m):
    m.floor, m.area = "ground", "Toy shop"
    m.place("Toy shop", (13, 0, 8), "Shelves, a counter and a doll's house as tall as you are. The toy chute drops to the packing room.", loud=True)
    m.stairs((10.0, 0, 3.7), "+x", 1.4, UP, look="wood", under=0)
    m.box((10.4, 0, 6.6), (13.4, .95, 7.4), "wood", part="counter", face="+z")
    m.box((12.6, 0, 13.0), (14.4, 2.0, 13.6), "wood", part="shelves", face="-z")
    m.box((13.6, 0, 9.8), (15.8, 2.1, 11.2), "paint:yellow", part="doll's house")
    m.box((8.4, 0, 8.0), (9.0, 1.9, 11.2), "wood", part="shelves", face="+x")
    x0, z0, x1, z1 = CHUTE
    m.box((x0 - .2, 0, z0 - .2), (x1 + .2, .45, z0), "wood", part="panel")
    m.box((x0 - .2, 0, z0), (x0, .45, z1), "wood", part="panel")
    m.box((x1, 0, z0), (x1 + .2, .45, z1), "wood", part="panel")
    spots(m, 0, ((9.4, 5.9, SMALLER), (15.4, 5.4, ANY), (15.4, 7.8, MID), (11.8, 8.6, SMALLER), (10.4, 9.6, BIG), (12.0, 10.8, ANY, 90), (10.0, 12.6, LARGER), (12.0, 12.6, SMALLER), (16.0, 12.7, MID),
                 (17.6, 12.6, ANY), (17.6, 10.6, LARGER, 90), (17.8, 4.0, MID), (14.6, 8.9, TINY)))
    for x in (11.0, 12.7):
        m.spot(x, .95, 7.0, TINY)
    m.lamp((12.0, 2.4, 8.9), 5.5)
    m.lamp((16.2, 2.4, 6.4), 5)


# ---------------------------------------------------------------- upstairs


def galleries(m):
    m.floor, m.area = "upper", "Galleries"
    m.place("Galleries", (-6.8, UP, -4), "They run round three sides of the hall, joined by the clock balcony and a rope bridge.", loud=True)
    for s in (-1, 1):
        m.rail((s * 5.63, UP, -8.0), (s * 5.63, UP, -.7), look="wood")
        m.rail((s * 5.63, UP, .9), (s * 5.63, UP, 6.4), look="wood")
        m.rail((s * 5.6, UP, 6.37), (s * 6.4, UP, 6.37), look="wood")
    m.rail((-5.6, UP, -8.03), (5.6, UP, -8.03), look="wood")
    m.box((-5.6, UP - .16, -.6), (5.6, UP, .8), "wood", part="bridge")
    m.rail((-5.6, UP, -.57), (5.6, UP, -.57), look="wood")
    m.rail((-5.6, UP, .77), (5.6, UP, .77), look="wood")
    m.place("Rope bridge", (0, UP, .1), "The quick way across, with nothing to hide behind.", loud=True)
    m.box((-8.0, UP - .4, 12.3), (8.0, UP, 12.8), "wood", part="tie beam")
    m.place("Roof beam", (0, UP, 12.55), "Half a metre wide, right in front of the great window. For the brave.", loud=True)
    k = dict(look="plaster:sage")
    m.wall_z(-13.6, 13.6, -8.4, -8.0, UP, ROOF, [O(-12.0, 1.3, 0, 2.2), O(-7.9, 2.0, .9, 2.1, "window"), O(-5.0, 1.4, 0, 2.2), O(-1.9, 2.4, .9, 2.1, "window"), O(3.8, 1.4, 0, 2.2),
                                                      O(6.4, 1.8, .9, 2.1, "window"), O(9.6, 2.4, .9, 2.1, "window"), O(12.55, 1.2, 0, 2.2)], **k)
    m.wall_z(-13.6, 13.6, 8.0, 8.4, UP, ROOF, [O(-12.0, 1.3, 0, 2.2), O(-7.6, 2.4, .9, 2.1, "window"), O(-3.4, 1.4, 0, 2.2), O(-.4, 2.2, .9, 2.1, "window"), O(5.2, 1.4, 0, 2.2),
                                                    O(9.0, 2.6, .9, 2.1, "window"), O(12.55, 1.2, 0, 2.2)], **k)
    m.wall_x(-8.0, 8.0, -10.4, -10.0, UP, ROOF, [O(-3.4, 1.4, 0, 2.2), O(3.4, 1.4, 0, 2.2)], **k)
    spots(m, UP, ((-7.3, -8.6, ANY), (-7.4, -2.4, LARGER, 90), (-6.6, 1.6, SMALLER), (-7.3, 5.6, TINY), (0, -9.4, LARGER), (-5.2, -9.4, SMALLER), (5.4, -9.3, MID), (7.3, -7.2, BIG, 90), (6.5, -1.4, SMALLER),
                  (7.4, 1.8, MID), (7.3, 3.6, SMALLER)))

    m.area = "Clock room"
    m.place("Clock room", (0, UP, -12.8), "Behind the clock's face, between its turning wheels. Four doors.", loud=True)
    m.box((-1.7, UP, -11.7), (1.7, UP + 2.2, -11.2), "brass", part="clockwork", face="-z")
    m.box((-7.0, UP, -13.6), (-5.6, UP + 1.9, -13.0), "wood", part="shelves", face="+z")
    spots(m, UP, ((-2.8, -13.0, ANY), (.2, -13.0, SMALLER), (2.8, -12.9, MID), (6.8, -13.0, LARGER), (-6.4, -10.9, MID), (6.2, -10.9, SMALLER), (0, -10.7, TINY)))
    m.lamp((-3.6, UP + 2.0, -12.0), 5)
    m.lamp((3.6, UP + 2.0, -12.0), 5)
    m.lamp((0, UP + 2.2, -13.1), 5)                                                        # It makes the brass shine.


def west_loft(m):
    m.floor, m.area = "upper", "Kite loft"
    k = dict(look="plaster:cream")
    m.place("Kite loft", (-10, UP, -8), "Kites dry over a big square hole. Look down into the paint room, or drop in.", loud=True)
    m.wall_x(-18.6, -8.4, 1.0, 1.4, UP, ROOF, [O(-17.0, 1.4, 0, 2.2), O(-10.2, 1.4, 0, 2.2)], **k)
    x0, z0, x1, z1 = VOID
    for a, b in (((x0, z0), (x1, z0)), ((x0, z1), (x1, z1)), ((x0, z0), (x0, z1)), ((x1, z0), (x1, z1))):
        m.rail((a[0], UP, a[1]), (b[0], UP, b[1]), look="wood")
    x0, z0, x1, z1 = BRUSH_STAIR
    m.rail((x0, UP, z1 + .03), (x1, UP, z1 + .03), look="wood")
    m.rail((x1 + .03, UP, z0), (x1 + .03, UP, z1), look="wood")
    m.box((-18.6, UP, -10.6), (-17.6, UP + .9, -7.6), "wood", part="workbench", face="+x")
    m.box((-14.8, UP, .3), (-12.0, UP + 1.0, 1.0), "wood", part="cupboard", face="-z")
    spots(m, UP, ((-17.6, -12.6, ANY), (-10.4, -13.0, MID), (-13.6, -10.8, BIG), (-15.8, -8.4, MID), (-11.4, -8.2, ANY), (-9.4, -9.4, SMALLER), (-17.4, -5.6, LARGER, 90), (-17.6, -2.8, SMALLER),
                  (-9.6, -2.6, BIG, 90), (-16.4, -.4, ANY), (-10.4, -.4, SMALLER), (-13.6, -.9, TINY)))
    for x, y, z in ((-18.1, UP + .9, -10.0), (-18.1, UP + .9, -8.4), (-14.0, UP + 1.0, .65), (-12.8, UP + 1.0, .65)):
        m.spot(x, y, z, TINY)
    m.lamp((-16.6, UP + 2.1, -7.0), 5.5)

    m.area = "Puppet theatre"
    m.place("Puppet theatre", (-12, UP, 6), "A little stage with a painted sea behind it. One door leads out onto the roof beam.", loud=True)
    m.box((-18.6, UP, 9.8), (-13.6, UP + .5, 13.6), "wood", part="stage")
    m.box((-17.2, UP + .5, 12.0), (-14.8, UP + 2.2, 12.15), "canvas:blue", part="backdrop", face="-z")
    m.box((-18.6, UP + .5, 9.8), (-17.8, UP + 2.4, 10.0), "velvet", part="curtain")
    m.box((-14.4, UP + .5, 9.8), (-13.6, UP + 2.4, 10.0), "velvet", part="curtain")
    for z in (4.6, 6.4):
        m.box((-16.6, UP, z), (-12.8, UP + .45, z + .5), "wood", part="bench")
    spots(m, UP, ((-17.8, 2.4, MID), (-14.6, 2.6, ANY), (-11.6, 2.6, SMALLER), (-17.8, 5.6, LARGER, 90), (-11.4, 5.6, MID), (-9.4, 6.4, BIG, 90), (-16.6, 8.2, SMALLER), (-12.0, 8.4, ANY), (-9.6, 9.4, MID),
                  (-12.0, 11.2, LARGER), (-11.0, 13.0, SMALLER), (-9.4, 11.2, TINY)))
    spots(m, UP + .5, ((-16.0, 11.2, ANY), (-17.8, 13.0, SMALLER), (-14.4, 13.0, MID), (-14.6, 10.8, TINY)))
    for x, z in ((-15.8, 4.85), (-13.6, 6.65)):
        m.spot(x, UP + .45, z, TINY)
    m.lamp((-12.4, UP + 2.1, 4.2), 5.5)
    m.lamp((-16.0, UP + 2.1, 10.6), 5)


def east_loft(m):
    m.floor, m.area = "upper", "Lantern loft"
    k = dict(look="plaster:apricot")
    m.place("Lantern loft", (12, UP, -9), "Spare beds for the apprentices. Stairs come up from the drawing office.")
    m.wall_x(8.4, 18.6, -5.4, -5.0, UP, ROOF, [O(10.4, 1.4, 0, 2.2), O(16.0, 1.4, 0, 2.2)], **k)
    x0, z0, x1, z1 = OFFICE_STAIR
    m.rail((x0 - .03, UP, z0), (x0 - .03, UP, z1), look="wood")
    m.rail((x0, UP, z0 - .03), (x1, UP, z0 - .03), look="wood")
    for x in (10.2, 13.0):
        m.box((x, UP, -13.6), (x + 1.4, UP + .55, -11.6), "wood", part="bed for people", face="+x")
    spots(m, UP, ((9.2, -10.0, MID), (12.3, -12.8, SMALLER), (15.8, -12.8, BIG), (17.8, -12.0, MID), (11.6, -9.6, ANY), (14.6, -9.0, SMALLER), (15.8, -7.0, MID), (12.6, -6.4, LARGER), (9.2, -6.6, SMALLER)))
    m.lamp((13.4, UP + 2.1, -8.4), 5.5)

    m.area = "Inventor's loft"
    m.place("Inventor's loft", (13, UP, -2), "A half-built flying machine hangs from the rafters over a very messy desk.", loud=True)
    m.box((12.2, UP, -2.6), (15.0, UP + .92, -1.2), "wood", part="workbench", face="+z")
    m.box((17.9, UP, -4.4), (18.6, UP + 1.9, -2.8), "wood", part="shelves", face="-x")
    m.box((11.6, UP, 2.0), (14.4, UP + 1.0, 2.6), "wood", part="cupboard", face="-z")
    m.wall_x(8.4, 18.6, 2.6, 3.0, UP, ROOF, [O(9.8, 1.4, 0, 2.2), O(16.8, 1.4, 0, 2.2)], **k)
    spots(m, UP, ((9.4, -.8, ANY, 90), (11.4, -4.2, MID), (13.8, -4.2, SMALLER), (17.2, -1.0, BIG, 90), (11.6, .8, LARGER), (14.6, .6, MID), (17.6, 1.4, SMALLER), (16.2, -3.0, TINY)))
    for x, y, z in ((12.8, UP + .92, -1.9), (14.4, UP + .92, -1.9), (12.4, UP + 1.0, 2.3), (13.7, UP + 1.0, 2.3)):
        m.spot(x, y, z, TINY)
    m.lamp((13.4, UP + 2.1, -.4), 5.5)

    m.area = "Train room"
    m.place("Train room", (13, UP, 6), "A toy railway on a table shaped like a horseshoe. Hop into the middle of it to hide.", loud=True)
    x0, z0, x1, z1 = SHOP_STAIR
    m.box((x0, UP, z1), (x1, UP + .95, z1 + .12), "wood", part="panel")
    m.box((x0 - .12, UP, z0), (x0, UP + .95, z1 + .12), "wood", part="panel")
    for a, b in (((11.0, 7.0), (15.8, 8.1)), ((11.0, 10.0), (15.8, 11.1)), ((14.7, 8.1), (15.8, 10.0))):
        m.box((a[0], UP, a[1]), (b[0], UP + .8, b[1]), "paint:green", part="railway table")
    m.box((18.0, UP, 5.0), (18.6, UP + 1.9, 8.4), "wood", part="shelves", face="-x")
    spots(m, UP, ((9.4, 7.6, ANY, 90), (12.6, 5.7, MID), (16.6, 4.8, SMALLER), (17.0, 7.2, LARGER, 90), (13.0, 9.05, MID), (9.6, 10.0, SMALLER), (11.0, 12.6, BIG), (13.6, 12.8, MID), (17.4, 10.4, ANY), (17.4, 12.8, SMALLER)))
    for x, z in ((11.8, 7.5), (13.8, 7.5), (15.2, 9.2), (12.4, 10.6), (14.4, 10.6)):
        m.spot(x, UP + .8, z, TINY)
    m.lamp((13.0, UP + 2.1, 9.0), 6)


# ---------------------------------------------------------------- the roof, and where rounds begin


def roofs(m):
    """Roofs that are only drawn, and unseen lids under them, because nobody can get up there."""
    m.floor, m.area = "roof", "Roofs"
    for a, b in ((-19.5, -8.4), (8.4, 19.5)):
        m.edge_wall((a, -14, b, 14), ROOF, ROOF + .3)
        m.gable((a, -14.5, b, 14.5), ROOF, 4.0, "x")
    m.edge_wall((-8, -14, 8, -10.0), ROOF, ROOF + .3)
    m.edge_wall((-8.4, -10.4, 8.4, 14), HIGH, HIGH + .3)
    m.box((-8, ROOF + .3, -14), (8, HIGH, -13.6), "plaster:cream", solid=False)
    m.gable((-9.0, -14.6, 9.0, 14.6), HIGH, 4.2, "z")


def neighbours(m):
    """The houses across the street, which are all there is to see through the windows. The attic looks out over the town."""
    m.floor, m.area = "around", "Across the street"
    street, colours = -9.0, ("rose", "cream", "ochre", "blue", "apricot", "sage")
    near, deep = 13.0, 8.0
    for side, (length, half) in enumerate(((19, 14), (14, 19), (19, 14), (14, 19))):     # South, east, north, west.
        ends = length + near + deep
        at, i = -ends, side
        while at < ends:
            wide = min((9.5, 7.5, 11.0, 8.5)[i % 4], ends - at)
            top, look = (6.6, 7.6, 6.1, 7.1)[(i * 3 + side) % 4], "plaster:" + colours[(i + side) % 6]
            a, b = half + near, half + near + deep
            x0, z0, x1, z1 = ((at, a, at + wide, b), (a, at, b, at + wide), (at, -b, at + wide, -a), (-b, at, -a, at + wide))[side]
            m.box((x0, street, z0), (x1, top, z1), look, part="neighbour")
            m.gable((x0 - .1, z0 - .4, x1 + .1, z1 + .4) if side % 2 == 0 else (x0 - .4, z0 - .1, x1 + .4, z1 + .1), top, 3.4, "x" if side % 2 == 0 else "z")
            at, i = at + wide, i + 1


def starts(m):
    m.hunters = [dict(at=[x, 0.0, z], yaw=0) for z in (-11.6, -10.2) for x in (10.2, 11.8, 13.4)]
    m.props = [dict(at=[x, y, z], yaw=a) for x, y, z, a in ((-3.4, 0.0, 1.8, 180), (-16.6, 0.0, 9.6, 0), (-13.0, LOW, 2.6, 0), (12.4, LOW, 5.2, 180),
                                                            (-10.0, UP, 4.6, 0), (10.0, UP, 8.8, 0), (13.4, 0.0, 5.6, 0), (-10.6, 0.0, -3.0, 0))]
    m.sound("gears", (0, LOW + 1.2, -5.2))
    m.sound("gears", (0, UP + 1.2, -11.4))
    m.zone("Cellars", "stone", (-19, LOW, -14), (19, -.2, 14))
    m.zone("Behind the clock", "interior", (-8, 0, -14), (8, UP - .2, -10.2))
    m.zone("West rooms", "interior", (-19, 0, -14), (-8.2, UP - .2, 14))
    m.zone("East rooms", "interior", (8.2, 0, -14), (19, UP - .2, 14))
    m.zone("Clock room", "attic", (-8, UP - .2, -14), (8, ROOF, -10.2))
    m.zone("Everywhere else", "attic", m.lo, m.hi)
    for at, r, c, s, f in (((-1.4, LOW + 2.3, .8), 6, "#ffb45e", 1, True), ((-13.9, LOW + 2.3, 1.2), 6.5, "#ffb45e", 1, True), ((-12.6, LOW + 2.3, -5.4), 5.5, "#ffb45e", 1, True),
                           ((16.0, LOW + 1.0, -7.1), 6.5, "#ff9a3d", 1.6, True), ((12.4, LOW + 2.3, 1.6), 6.5, "#ffb45e", 1, True), ((12.4, LOW + 2.3, 8.4), 5.5, "#ffb45e", 1, True)):
        m.lamp(at, r, c, s, f)
