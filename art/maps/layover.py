"""Map 6, Frozen Layover: an airliner of Halfway Airways has come down on a glacier and is staying for a while.

An original map. The plane lies across a frozen river and is the bridge from one bank to the other: through the cabin,
through the hold, or over the roof. One wing leans on the deck of an old weather station, the other has broken down to
the ice. The plane is ours, after the propeller airliners of the late 1940s with a bar below deck and three tail fins. The
station is after the wooden observatories of the Alps, and the caves are after those that meltwater makes in glaciers.
Everybody on board got out well, as on the Gauli Glacier in 1946, and is out for a walk.

    river    -4.2 m   the ice, an ice cave with a shaft of light, and a grotto behind the frozen waterfall
    hold     -1.5 m   the plane's bar and luggage, and a tunnel through the snow to the station's cellar at -2.8 m
    ground    0 m     snow on both banks; the cabin is 1.2 m high, the station 0.2 m
    ledge     3.6 m   the rock ledge, the plane's roof, the station's loft and deck, the east ridge
"""
import math

import numpy as np

from layout import ANY, BIG, LARGER, MID, SMALLER, TINY, Layout, Opening as O, turn
from terrain import Terrain, cave, dunes, shaft, smooth

W, E, N, S = -27.0, 27.0, -22.0, 22.0
ICE, HOLD, CABIN, ROOF, LEDGE = -4.2, -1.5, 1.2, 3.8, 3.6
SIDE, SKIN = 2.6, .25                      # From the middle of the plane to its outside, and how thick it is.
NOSE, TAIL = -13.0, 16.5
HOLD_N, HOLD_S = -9.0, 11.0
STATION = (-24.0, 9.0, -13.5, 18.5)
CELLAR, FL, UP, SLAB = -2.8, .2, 3.4, .35
TOP = 5.9
T = .3
STAIR_HOLE = (-1.7, 1.6, -.5, 5.4)         # Over the stairs from the hold to the cabin.
HATCH = (-.5, -2.6, .9, -1.2)              # In the floor of the hold, over the river.
CELLAR_DOWN = (-22.0, 16.9, -17.6, 18.2)
STATION_UP = (-20.8, 16.9, -17.0, 18.2)

GROUND = dict(s=("snow", "snow"), r=("stone", "stone:rock"), i=("ice", "frozen"), b=("ice", "frozen:blue"), g=("snow", "snow:path"))
STATION_LIGHT = "#ffe9cf"     # The usual warm white turns the wood orange in the game.


def river(x):
    return -3 + .36 * x + 1.5 * np.sin(x / 6)


def river_half(x):
    return 3.1 + .6 * np.sin(x / 5 + 1)


def wing_top(x):
    """How high the wings are, x metres from the middle of the plane."""
    return 1.15 + (-2.6 - x) * .197 if x < 0 else 1.15 - (x - 2.6) * .395


WEST_TIP, EAST_TIP = -14.4, 16.2


def build():
    m = Layout("layover", "Frozen Layover", (W, ICE - .6, N), (E, 10.5, S), sun_heading=118, hunt_seconds=230, sky=dict(top="#4a7fb8", low="#a9c9e2", haze="#dfeaf2"))
    m.ground_materials = GROUND
    m.reflection = dict(at=[9, 2.2, 10], lo=[2, 0, 3], hi=[24, 9, 20])
    land = lie_of_the_land()
    m.land = land
    m.grounds.append(("land", land, False))
    ice_cave(m, land)
    grotto(m, land)
    shelter(m, land)
    plane(m)
    wings(m)
    tail(m)
    tunnel(m, land)
    station(m)
    camp(m)
    ledge(m)
    edges(m)
    starts(m)
    zones(m)
    objects(m)
    return m


# ---------------------------------------------------------------- the land

def lie_of_the_land():
    land = Terrain((W, N), (E, S))
    x, z = land.x, land.z
    bumps = dunes(x, z, 7, 9) * .32 + dunes(x, z, 8, 4) * .08
    y = .25 + bumps + .35 * smooth(6, 14, x) * smooth(4, 12, z)

    # The ledge along the north, with a slope up to it at each end, and the ridge down the east side.
    front = -14.6 + .8 * np.sin(x / 3.1) + 1.0 * np.exp(-(x / 2.6) ** 2)
    steep = 1.0 + 7.0 * np.exp(-((x - 13.5) / 2.6) ** 2)
    up = smooth(0, 1, (front + steep * .6 - z) / steep)
    y = y + (LEDGE + bumps * .4 - y) * up
    ridge = 20.6 + .8 * np.sin(z / 2.7)
    side = smooth(0, 1.2, x - ridge) * smooth(2.8, 1.2, z)
    y = np.maximum(y, side * (LEDGE + .2 + bumps * .4))
    # A saddle joins them, and drifts lie where people need a way up.
    y = np.maximum(y, (LEDGE + .1) * smooth(17.6, 20, x) * smooth(-11.5, -13.5, z))

    # Drifts at both doors of the plane.
    for dx, dz, r in ((-4.0, -8.4, 3.0), (4.0, 9.4, 3.2)):
        y = np.maximum(y, 1.12 * smooth(r, .9, np.hypot(x - dx, (z - dz) * 1.1)))
    # Snow is pushed up along the plane.
    y = np.maximum(y, .55 * smooth(4.6, 2.8, np.abs(x)) * smooth(-13, -11, z) * smooth(16, 14, z))

    # The ice over the cave bulges.
    y = np.maximum(y, 2.3 * smooth(6.2, 2.2, np.hypot(x + 20.6, (z + 12.4) * 1.1)))

    # The river, with walls of ice and rock and three slopes down to it.
    mid, half = river(x), river_half(x)
    south = 1.2 + 6.8 * np.exp(-((x + 14.5) / 2.3) ** 2) + 6.5 * np.exp(-((x - 21.5) / 2.2) ** 2)
    north = 1.2 + 6.6 * np.exp(-((x - 10.5) / 2.2) ** 2)
    off = z - mid
    rise = np.where(off > 0, (off - half) / south, (-off - half) / north)
    rise = np.maximum(rise, smooth(-13.6, -14.8, x) * 1.01)                 # West of here it runs inside the cave.
    k = np.clip(rise, 0, 1)
    k = np.where(np.where(off > 0, south, north) > 3, k, smooth(0, 1, k))
    y = np.where(rise < 1, ICE + (y - ICE) * k, y)
    # The river comes out of the cave in the west, and ends at a frozen waterfall in the east.
    fall = smooth(24.6, 25.6, x)
    y = np.where(rise < 1, np.maximum(y, ICE + (LEDGE + 2.6 - ICE) * fall), y)

    # Under the plane, and under its wings.
    inside = (np.abs(x) <= 2.0) & (z >= -10) & (z <= 11)
    y = np.where(inside, np.minimum(y, -1.9), y)
    y = np.where((np.abs(x) <= 2.0) & ((z < -10) & (z > -12.9)), np.minimum(y, .6), y)
    chord = (z >= 2.5) & (z <= 6.5)
    for s, tip in ((-1, WEST_TIP), (1, EAST_TIP)):
        under = 1.15 - .62 + ((-2.6 - x) * .197 if s < 0 else -(x - 2.6) * .395)
        span = (x * s >= 2.5) & (x * s <= (9.0 if s < 0 else tip))
        y = np.where(chord & span, np.maximum(under, ICE), y)
    # Behind the hold the snow is packed over the way into the tunnel.
    y = np.where((np.abs(x) <= 2.0) & (z > 11) & (z <= 15), .85, y)
    y = np.where((x >= -13.2) & (x <= -1.5) & (z >= 12.0) & (z <= 16.0), np.maximum(y, .2), y)

    # The station stands on level ground.
    x0, z0, x1, z1 = STATION
    y = np.where((x >= x0 - .5) & (x <= x1 + .5) & (z >= z0 - .5) & (z <= z1 + .5), 0, y)
    # The world ends at a wall of snow and rock.
    edge = np.minimum.reduce([x - W, E - x, z - N, S - z])
    wall = np.maximum(0, 1 - edge / (1.6 + .5 * np.sin(x * .7 + z * .5)))
    y = y + (8.2 + dunes(x, z, 3, 7) * .9 - y) * smooth(0, 1, wall) ** .8
    land.y = y

    steep = land.steep()
    cy = land.corners().mean(0)
    on_river = np.abs(land.cz - river(land.cx)) < river_half(land.cx) + .3
    land.cover[steep > 48] = "r"
    land.cover[on_river & (cy < ICE + .35)] = "i"
    land.cover[(land.cx > 23.8) & on_river & (steep > 40)] = "b"
    # Holes for whoever is below: the hold's way out and the station's stairs.
    land.hole(-1, 11, 1, 11.5)
    land.hole(-22.5, 16.5, -17.5, 18.5)
    return land


def ice_cave(m, land):
    m.floor, m.area = "lower", "Ice cave"
    F, C, t = cave(land, m, "ice cave", [
        [(-12.0, river(-12.0), ICE, 3.0, 3.0), (-16, -9.8, ICE, 3.6, 3.7), (-20.5, -12.4, ICE, 4.3, 5.2), (-21.0, -14.4, ICE, 4.2, 5.0)],
        [(-20.0, -15.2, ICE, 2.4, 3.4), (-16.0, -17.6, -3.2, 1.7, 2.9), (-10.8, -18.0, -.6, 1.6, 2.8), (-7.4, -16.6, .5, 1.6, 2.7), (-6.6, -12.6, .5, 1.6, 2.7)]],
        floor_cover="i", wall_cover="b", lintel="frozen:blue", seed=4)
    shaft(land, C, m, -20.6, -13.4, 1.15)
    m.place("Ice cave", (-18.6, ICE, -11.6), "Blue ice carved by meltwater, where the river comes from. Light falls in through a hole in the roof, and so can you.", loud=True)
    m.place("Meltwater passage", (-12.6, -1.4, -17.9), "The way the water used to take. It climbs from the cave to the north bank.")
    m.lamp((-19.0, ICE + 2.6, -10.6), 13, "#e2f3fb", 17.0)
    m.lamp((-20.8, ICE + 3.0, -14.0), 11, "#e2f3fb", 11.0)
    m.lamp((-13.8, -.6, -17.9), 6, "#9fd8f2", 2.4)
    m.box((-23.2, ICE, -16.2), (-21.6, ICE + 1.0, -14.9), "frozen:blue", part="ice block")
    m.box((-24.0, ICE, -11.4), (-22.8, ICE + 1.5, -10.4), "frozen:blue", part="ice block")


def grotto(m, land):
    m.floor, m.area = "lower", "Grotto"
    F, C, t = cave(land, m, "grotto", [
        [(20.6, river(20.6) - 1.2, ICE, 1.9, 2.9), (23.2, 1.4, ICE, 2.2, 3.4), (23.4, -2.2, -3.0, 1.8, 3.0), (22.6, -6.4, -.7, 1.7, 2.8), (19.0, -8.8, .4, 1.7, 2.7), (16.6, -8.8, .4, 1.7, 2.7)]],
        floor_cover="s", wall_cover="r", seed=9)
    m.place("Grotto", (23.2, ICE, 1.0), "Behind the frozen waterfall. It winds up through the rock and comes out on the north bank.", loud=True)
    m.lamp((23.0, ICE + 2.3, .6), 9, "#c4e6f6", 4.5)
    m.lamp((22.4, 1.2, -6.6), 8, "#ffd6a0", 4.0)


def shelter(m, land):
    m.floor, m.area = "ground", "Snow shelter"
    x, z = 18.6, 16.4
    d = np.hypot(land.x - x, (land.z - z))
    land.y = np.where(d < 4.2, np.maximum(land.y, .3 + 3.6 * np.sqrt(np.clip(1 - (d / 4.1) ** 2, 0, 1))), land.y)
    level = .45
    cave(land, m, "shelter", [[(13.6, 14.6, level, 1.25, 2.35), (16.4, 15.6, level, 1.25, 2.35), (18.0, 16.2, level, 2.3, 2.6), (19.2, 16.6, level, 2.3, 2.6)],
                              [(18.6, 16.4, level, 2.0, 2.5), (18.8, 13.4, level, 1.25, 2.35), (19.0, 11.0, level, 1.25, 2.35)]],
         floor_cover="g", wall_cover="s", lintel="snow:block", seed=12, rough=.03)
    m.place("Snow shelter", (18.4, level, 16.2), "Dug and built by the passengers on the first night. Two ways in, and warmer than it looks.")
    m.lamp((18.6, level + 1.9, 16.4), 5, "#ffd6a0", 1.6)


# ---------------------------------------------------------------- the plane

def hull(m, a, b, openings=(), roof=True):
    """Both sides of the cabin from a to b along Z, and the roof that everybody can run along."""
    eaves, top = 3.0, 3.55
    for s in (-1, 1):
        x0, x1 = sorted((s * (SIDE - SKIN), s * SIDE))
        mine = [o for side, o in openings if side == s]
        # Where people go in and out the side stands straight up to the roof. Everywhere else its shoulder leans in.
        doors = sorted((o for o in mine if not o.sill), key=lambda o: o.at)
        at = a
        for o in doors + [None]:
            end = o.at - o.width / 2 - .2 if o else b
            m.wall_z(at, end, x0, x1, CABIN, eaves, [q for q in mine if q.sill and at < q.at < end], "skin", part="hull")
            m.add("box", (.98, .2, end - at), (s * 2.22, 3.17, (at + end) / 2), "skin", "metal", q=turn((0, 0, 1), -s * 45), part="shoulder")
            if o:
                at = o.at + o.width / 2 + .2
                m.wall_z(end, at, x0, x1, CABIN, top, [o], "skin", part="door frame")
                m.box((min(s * 1.95, s * SIDE), top, end), (max(s * 1.95, s * SIDE), ROOF, at), "skin", part="door frame")
    if roof:
        m.box((-1.95, 3.55, a), (1.95, ROOF, b), "skin", part="hull roof")


def pane(at, width=.9):
    return O(at, width, .85, 1.5, "window")


def plane(m):
    m.floor, m.area = "lower", "Hold"
    m.place("Hold bar", (.6, HOLD, 7.6), "The bar below deck. The stools are bolted down, the glasses were not.")
    m.place("Luggage hold", (0, HOLD, -6.4), "Suitcases behind nets. The cargo door hangs down to the river like a ramp.")
    m.slab((-1.95, HOLD_N, 1.95, HOLD_S), HOLD - .2, HOLD, [HATCH], look="alloy:floor")
    ends = [O(-5.0, 2.1, 0, 2.2)]
    m.wall_z(HOLD_N, HOLD_S, -2.3, -1.75, HOLD, CABIN - .25, ends, "alloy", part="hold wall")
    m.wall_z(HOLD_N, HOLD_S, 1.75, 2.3, HOLD, CABIN - .25, [], "alloy", part="hold wall")
    m.wall_x(-1.95, 1.95, HOLD_N - .3, HOLD_N, HOLD - .2, CABIN - .25, [], "alloy", part="bulkhead")
    m.wall_x(-1.95, 1.95, HOLD_S, HOLD_S + .25, HOLD - .2, CABIN - .25, [O(0, 1.6, .2, 2.4)], "alloy", part="bulkhead")
    m.wall_x(-1.75, 1.75, .6, .75, HOLD, CABIN - .25, [O(.5, 1.5, 0, 2.2)], "alloy", part="bulkhead")
    m.ramp((-7.2, ICE, -5.0), (-1.95, HOLD, -5.0), 2.0, thick=.14, look="alloy:floor")                 # The cargo door.
    m.box((1.05, HOLD, 6.2), (1.75, HOLD + 1.05, 10.2), "wood:bar", part="bar", face="-x")
    m.box((1.0, HOLD, -8.9), (1.75, HOLD + 1.6, -6.6), "canvas:net", part="netted luggage")
    m.box((-1.75, HOLD, -8.9), (-.9, HOLD + 1.0, -7.4), "wood:crate", part="cargo")
    m.box((1.15, HOLD, -.9), (1.75, HOLD + 1.2, .5), "canvas:net", part="netted luggage")
    m.stairs((-1.12, HOLD, 5.35), "-z", 1.1, CABIN - HOLD, look="alloy:floor", tread=.28, rise=.208, thick=.3)
    m.lamp((0, .55, 8.0), 5, "#ffc27a", 2.2)
    m.lamp((0, .55, -6.8), 5, "#ffd9a8", 2.0)

    m.floor, m.area = "ground", "Cabin"
    m.place("Cabin", (0, CABIN, -1.0), "Rows of seats and a long aisle, straight across the river. The side is torn open in the middle, with nothing below but ice.", loud=True)
    m.place("Cockpit", (0, CABIN, -11.4), "Hundreds of switches, and a view of solid rock.")
    m.place("Tail lounge", (0, CABIN, 13.0), "A horseshoe of soft seats at the very back.")
    m.slab((-SIDE, NOSE + .6, SIDE, 15.0), CABIN - .25, CABIN, [STAIR_HOLE], look="velvet:aisle")
    windows = [(s, pane(z)) for s in (-1, 1) for z in (-6.2, -4.7, 1.6, 6.9, 10.6)] + [(-1, pane(z)) for z in (-3.2, -1.7, -.2)] + [(1, pane(12.6)), (-1, pane(8.4)), (-1, pane(12.6)), (1, pane(-9.3))]
    ways = [(-1, O(-8.4, 1.3, 0, 2.2)), (1, O(9.0, 1.3, 0, 2.2)), (-1, O(4.5, 1.2, 0, 2.2)), (1, O(4.5, 1.2, 0, 2.2)), (1, O(-1.4, 3.0, 0, 2.2, "gap"))]
    hull(m, -10.4, 15.0, windows + ways)
    for s, w in windows:
        x0, x1 = sorted((s * (SIDE - .15), s * (SIDE - .1)))
        m.box((x0, CABIN + .85, w.at - .45), (x1, CABIN + 1.5, w.at + .45), "glass", see_through=True, part="pane")
    # The nose gets narrower. Its windows look at the cliff.
    for s in (-1, 1):
        x0, x1 = sorted((s * 1.75, s * 2.35))
        m.wall_z(-12.4, -10.4, x0, x1, CABIN - .25, 3.4, [O(-11.4, 1.0, 1.1, 1.9, "window")], "skin", part="nose side")
        m.box((min(s * 1.95, s * 2.0), CABIN + .85, -11.9), (max(s * 1.95, s * 2.0), CABIN + 1.65, -10.9), "glass", see_through=True, part="pane")
    m.box((-1.75, CABIN - .25, NOSE + .1), (1.75, 2.2, -12.4), "skin", part="nose")
    m.box((-1.75, 2.2, -12.55), (1.75, 3.1, -12.45), "glass", see_through=True, part="windscreen")
    m.box((-2.35, 3.1, NOSE + .1), (2.35, 3.55, -10.4), "skin", part="nose roof")
    m.box((-1.75, CABIN, -12.4), (1.75, CABIN + .8, -12.0), "alloy:dark", part="controls", face="+z")
    for x in (-.95, .95):
        m.box((x - .32, CABIN, -11.8), (x + .32, CABIN + 1.1, -11.2), "seat:leather", part="pilot seat", face="-z")
    m.wall_x(-2.35, 2.35, -10.45, -10.25, CABIN, 3.55, [O(0, 1.2, 0, 2.2)], "alloy:cream", part="bulkhead")
    m.box((1.35, CABIN, -10.2), (2.35, CABIN + 1.05, -8.1), "alloy", part="galley", face="-x")
    # Seats stand in twos on both sides of the aisle.
    for z in (-6.9, -5.6, -4.3, -3.0, -1.7, -.4):
        m.box((-2.35, CABIN, z), (-1.15, CABIN + 1.12, z + .7), "seat", part="seats", face="-z")
    for z in (-6.9, -5.6, -4.3):
        m.box((1.15, CABIN, z), (2.35, CABIN + 1.12, z + .7), "seat", part="seats", face="-z")
    for z in (1.1, 2.4, 6.1, 7.4):
        m.box((1.15, CABIN, z), (2.35, CABIN + 1.12, z + .7), "seat", part="seats", face="-z")
    for z in (6.6, 7.9, 9.2, 10.5):
        m.box((-2.35, CABIN, z), (-1.15, CABIN + 1.12, z + .7), "seat", part="seats", face="-z")
    m.wall_x(-2.35, 2.35, 11.4, 11.55, CABIN, 3.55, [O(0, 1.4, 0, 2.2)], "alloy:cream", part="bulkhead")
    m.box((-2.35, CABIN, 14.2), (2.35, CABIN + .5, 14.95), "seat", part="sofa", face="-z")
    m.box((-2.35, CABIN, 12.2), (-1.7, CABIN + .5, 14.2), "seat", part="sofa", face="+x")
    m.rail((-.44, CABIN, 1.7), (-.44, CABIN, 5.3), look="brass")
    m.rail((-1.66, CABIN, 1.56), (-.5, CABIN, 1.56), look="brass")
    for z in (-7.4, -1.0, 8.2, 13.0):
        m.lamp((0, 3.2, z), 5, "#ffd9a8", 1.5)

    m.floor, m.area = "upper", "Plane roof"
    m.place("Plane roof", (0, ROOF, 2.0), "From the ledge in the north to the tail in the south, high over the river. Fast, and in plain sight.", loud=True)
    m.box((-2.3, 3.55, -14.6), (2.3, ROOF, -10.4), "snow", part="snow slide")                            # Snow from the ledge lies on the nose.


def wings(m):
    m.floor, m.area = "ground", "Wings"
    for s, tip in ((-1, WEST_TIP), (1, EAST_TIP)):
        root = s * SIDE
        low, high = ((tip, wing_top(tip), 4.5), (root, 1.15, 4.5))
        a, b = (low, high) if s > 0 else (high, low)
        m.ramp(a, b, 3.9, thick=.5, look="skin:wing")
        slope = math.degrees(math.atan(.197 if s < 0 else .395))
        for x in (5.4, 9.6):
            y = wing_top(s * x) - .62
            if s < 0:
                m.box((-x - .6, y - .35, .7), (-x + .6, y + .85, 3.2), "skin:cowling", part="engine", face="-z")
            else:
                m.box((x - .6, y - .3, .9), (x + .6, y + .85, 3.2), "skin:cowling", part="engine", face="-z")
            for a in ((20, 140, 260) if s < 0 else (75, 195)):                       # One blade is gone.
                c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
                m.add("box", (.22, 1.25, .07), (s * x - .1 * d, y + .25 + .1 * c, .6 if s < 0 else .8), "iron", "metal", q=turn((0, 0, 1), a), solid=False, part="propeller blade")
    m.place("West wing", (-9.5, wing_top(-9.5), 4.5), "Leans on the station's deck. Out of the emergency exit and straight up.", loud=True)
    m.place("Broken wing", (10.5, wing_top(10.5), 4.5), "It snapped, and now it is a slide from the cabin down to the river.", loud=True)


def tail(m):
    m.floor, m.area = "upper", "Tail"
    m.box((-1.6, 1.8, 15.0), (1.6, ROOF, TAIL), "skin", part="tail cone")
    m.box((-1.95, CABIN - .25, 14.95), (1.95, 3.55, 15.2), "skin", part="tail bulkhead")
    m.box((-6.4, 3.5, 14.6), (6.4, ROOF, TAIL), "skin:wing", part="tailplane")
    for x in (-6.0, 0, 6.0):
        m.box((x - .12, 2.6 if x else ROOF, 14.5), (x + .12, 6.1, TAIL + .4), "skin:fin", part="fin")
    m.place("Three fins", (3.2, ROOF, 15.4), "Red fins that can be seen from everywhere. Good cover at the end of the roof.", loud=True)


def covers(m, part):
    """What lies over a passage comes off with the level above it."""
    for s in m.solids:
        if s.get("part") == part and s["at"][1] > CELLAR + .5:
            s["floor"] = "ground"


def tunnel(m, land):
    """Dug by the crew from the hold to the station's cellar."""
    m.floor, m.area = "lower", "Snow tunnel"
    low, look = CELLAR, "snow:tunnel"
    m.ramp((0, low, 14.1), (0, HOLD - .02, 11.2), 1.9, look="snow:path", under=low - .1)
    voids = [((-.95, low, 11.2), (.95, .35, 12.4)), ((-.95, low, 12.4), (.95, -.1, 14.0)), ((-13.6, low, 13.3), (.95, -.35, 15.3))]
    m.carve((-13.5, low - .3, 11.25), (1.4, .1, 15.8), [((a[0], low, a[2]), b) for a, b in voids], look, part="tunnel")
    m.box((-1.4, .35, 11.25), (1.4, .6, 12.6), look, part="tunnel")
    for x0, x1 in ((-1.4, -.95), (.95, 1.4)):
        m.box((x0, .1, 11.25), (x1, .35, 12.6), look, part="tunnel")
    m.box((-1.4, -.1, 12.4), (1.4, .35, 12.6), look, part="tunnel")
    covers(m, "tunnel")
    for y, end in ((.35, 12.6), (.6, 15.0)):                                     # The snow nearly reaches the plane's floor, and what is drawn over the tunnel is thin.
        m.box((-2.1, y, 11.25), (2.1, CABIN - .25, end), "unseen")               # A tray would fit in between.
    m.place("Snow tunnel", (-7, low, 14.3), "Dug by the crew, so that nobody has to go outside for tea.")
    m.lamp((-6.4, -.75, 14.3), 7, "#cfe6ff", 2.4)


# ---------------------------------------------------------------- the weather station

def flight(m, foot, way, y=FL, width=1.24, rise=None, **k):
    return m.stairs((foot[0], y, foot[1]), way, width, rise or UP - y, look="wood", **k)


def station(m):
    x0, z0, x1, z1 = STATION
    m.floor, m.area = "lower", "Station cellar"
    m.carve((x0, CELLAR - .3, z0 + 2), (x1, -SLAB + .2, z1), [((x0 + .4, CELLAR, 12.0), (x1 - .3, -.35, z1 - .3)), ((x1 - .4, CELLAR, 13.3), (x1 + .1, -.35, 15.3)), ((CELLAR_DOWN[0], CELLAR, CELLAR_DOWN[1]), (CELLAR_DOWN[2], .2, CELLAR_DOWN[3]))], "stone:rock", part="cellar rock")
    covers(m, "cellar rock")
    m.carve((-22.6, -.2, 16.4), (-17.4, 0, 18.6), [((CELLAR_DOWN[0], -.2, CELLAR_DOWN[1]), (CELLAR_DOWN[2], 0, CELLAR_DOWN[3]))], "unseen")  # Or a tray slips off the stairs, in below the snow.
    m.place("Station cellar", (-19, CELLAR, 14.6), "Coal, potatoes and forty years of paper rolls.")
    m.stairs((-17.5, CELLAR, 17.55), "-x", 1.2, FL - CELLAR, look="wood", under=CELLAR)
    m.box((x0 + .4, CELLAR, 12.0), (x0 + 1.2, CELLAR + 1.9, 15.6), "wood", part="shelves", face="+x")
    m.box((-20.6, CELLAR, 12.0), (-18.4, CELLAR + 1.1, 13.1), "stone:coal", part="coal")
    m.lamp((-18.6, -.8, 14.8), 8, "#ffe6c8", 2.8)

    m.floor, m.area = "ground", "Weather station"
    look = "timber:tar"
    inner = (x0 + T, z0 + T, x1 - T, z1 - T)
    m.place("Weather station", (-19, FL, 12.4), "Barographs, maps and a stove. The observer has gone out to look at the plane.", loud=True)
    door = lambda at, w=1.4: O(at, w, 0, 2.45)
    window = lambda at, w=1.2: O(at, w, 1.1, 2.3, "window")
    m.wall_x(x0, x1, z0, z0 + T, 0, UP - SLAB, [door(-16.0), window(-20.2, 1.6)], look)
    m.wall_x(x0, x1, z1 - T, z1, 0, UP - SLAB, [door(-23.0, 1.2), window(-16.4)], look)
    m.wall_z(z0 + T, z1 - T, x0, x0 + T, 0, UP - SLAB, [window(13.0, 1.6)], look)
    m.wall_z(z0 + T, z1 - T, x1 - T, x1, 0, UP - SLAB, [door(13.0), window(15.6)], look)
    m.slab(inner, 0, FL, [CELLAR_DOWN], look="wood:floor")
    m.wall_x(-23.7, -18.0, 14.6, 14.8, FL, UP - SLAB, [O(-20.4, 1.4, 0, 2.2)], "timber:pale")
    m.box((-23.6, FL, 10.0), (-22.8, FL + .9, 12.6), "wood", part="instrument bench", face="+x")
    m.box((-19.6, FL, 11.4), (-18.0, FL + .85, 12.6), "wood", part="map table")
    m.box((-14.9, FL, 9.4), (-13.8, FL + 1.3, 10.6), "iron:stove", part="stove", face="-x")
    m.box((-22.0, FL, 16.78), (-17.9, FL + .95, 16.9), "wood", part="panel")
    flight(m, (-16.3, 17.55), "-x")
    m.lamp((-19.0, 2.6, 11.8), 8, STATION_LIGHT, 1.6)
    m.lamp((-20.6, 2.6, 16.0), 7, STATION_LIGHT, 1.5)
    m.lamp((-15.6, 2.6, 14.6), 6, STATION_LIGHT, 1.5)

    m.floor, m.area = "upper", "Observer's loft"
    m.slab((x0, z0, x1, z1), UP - SLAB, UP, [STATION_UP], look="wood:floor")
    m.place("Observer's loft", (-18, UP, 13.0), "A box bed, a desk full of weather and the door to the deck.", loud=True)
    m.wall_x(x0, x1, z0, z0 + T, UP, TOP, [O(-16.2, 1.4, 0, 2.1), O(-20.6, 1.4, .85, 2.0, "window")], look)
    m.wall_x(x0, x1, z1 - T, z1, UP, TOP, [O(-16.0, 1.2, .85, 2.0, "window")], look)
    m.wall_z(z0 + T, z1 - T, x0, x0 + T, UP, TOP, [O(12.6, 1.4, .85, 2.0, "window")], look)
    m.wall_z(z0 + T, z1 - T, x1 - T, x1, UP, TOP, [O(14.6, 1.3, 0, 2.1)], look)
    m.wall_z(z0 + T, 14.4, -19.2, -19.0, UP, TOP, [O(12.6, 1.3, 0, 2.1)], "timber:pale")
    m.box((-23.6, UP, 9.4), (-22.6, UP + 1.5, 11.4), "wood", part="bunks", face="+x")
    m.box((-15.4, UP, 11.4), (-13.9, UP + .85, 12.5), "wood", part="desk", face="-x")
    m.box((-20.8, UP, 16.78), (-17.0, UP + .95, 16.9), "wood", part="panel")
    m.box((-17.0, UP, 16.78), (-16.88, UP + .95, 18.2), "wood", part="panel")
    m.lamp((-16.4, UP + 2.0, 13.2), 7, STATION_LIGHT, 1.2)
    m.lamp((-21.4, UP + 2.0, 13.0), 6, STATION_LIGHT, 1.2)
    m.floor = "roof"
    m.slab((x0, z0, x1, z1), TOP, TOP + .4, look="snow")
    m.gable((x0 - .4, z0 - .4, x1 + .4, z1 + .4), TOP + .4, 2.3, "x", look="snow")

    # The deck where the wing came to rest, with stairs on the west, and one on the east side with a drift below it.
    m.floor, m.area = "upper", "Station deck"
    m.place("Station deck", (-16.4, UP, 7.4), "Built for thermometers. Now it holds up a wing, and is the best view of the whole crash.", loud=True)
    m.box((-19.5, UP - .2, 5.4), (-13.0, UP, z0), "planks:walk", part="deck")
    for x in (-19.3, -16.4):
        m.box((x - .1, 0, 5.5), (x + .1, UP - .2, 5.7), "wood:trim", part="post")
    m.rail((-19.5, UP, 5.44), (-14.6, UP, 5.44), look="wood")
    m.rail((-19.46, UP, 6.9), (-19.46, UP, 9), look="wood")
    m.rail((-13.04, UP, 6.6), (-13.04, UP, 9), look="wood")
    m.stairs((-24.0, 0, 6.15), "+x", 1.4, UP, look="wood", tread=.29)
    m.box((-18.9, UP, 8.0), (-18.0, UP + 1.5, 8.8), "timber:white", part="instrument screen")
    m.box((-13.5, UP - .2, 13.4), (-12.0, UP, 15.8), "planks:walk", part="deck")
    m.rail((-12.04, UP, 13.4), (-12.04, UP, 15.8), look="wood")
    m.rail((-13.5, UP, 15.76), (-12.0, UP, 15.76), look="wood")
    m.stairs((-12.75, 0, 8.2), "+z", 1.4, UP, look="wood", tread=.32)
    m.floor = "ground"
    m.box((-12.2, 0, 15.6), (-12.0, UP - .2, 15.8), "wood:trim", part="post")


# ---------------------------------------------------------------- the south bank and the north ledge

def on(m, x, z):
    return m.land.at(x, z)


def block(m, lo, hi, look, high, **k):
    """A box that stands on uneven ground and goes a little into it."""
    h = [on(m, x, z) for x in (lo[0], hi[0]) for z in (lo[1], hi[1])]
    return m.box((lo[0], min(h) - .15, lo[1]), (hi[0], max(h) + high, hi[1]), look, **k)


def camp(m):
    m.floor, m.area = "ground", "Camp"
    y = on(m, 10.6, 14.2)
    m.place("Camp", (9.6, y, 12.6), "Parachute silk over ropes, a fire that never goes out, and soup.", loud=True)
    x0, z0, x1, z1 = 7.6, 15.0, 12.6, 19.2                                 # The tent: silk over a frame, open in front and at one side.
    for x in (x0, x1):
        for z in (z0, z1):
            block(m, (x - .08, z - .08), (x + .08, z + .08), "wood:trim", 2.55, part="post")
    top = max(on(m, x, z) for x in (x0, x1) for z in (z0, z1)) + 2.5
    m.box((x0 - .3, top, z0 - .3), (x1 + .3, top + .12, z1 + .3), "canvas:orange", part="canopy")
    m.box((x0, min(on(m, x0, z1), on(m, x1, z1)) - .1, z1), (x1, top, z1 + .1), "canvas:orange", part="tent wall")
    m.box((x0 - .1, min(on(m, x0, z0), on(m, x0, z1)) - .1, z0 + 1.9), (x0, top, z1), "canvas:orange", part="tent wall")
    block(m, (10.9, 17.8), (12.3, 18.9), "wood:crate", .85, part="cargo")
    block(m, (13.4, 9.6), (15.2, 10.8), "wood:crate", 1.15, part="cargo")
    block(m, (6.4, 11.0), (7.4, 12.6), "canvas:net", 1.0, part="luggage heap")
    m.cylinder((10.6, on(m, 10.6, 12.6) - .1, 12.6), 1.3, .5, "stone:rock", part="fire")
    m.lamp((10.6, on(m, 10.6, 12.6) + .9, 12.6), 7, "#ff9a48", 2.6, flicker=True)
    m.lamp((10.0, top - .5, 17.2), 5, "#ffbe78", 1.4)
    # Blocks of snow against the wind.
    for a, b in (((13.0, 7.4), (16.6, 8.0)), ((5.2, 18.6), (5.8, 20.6)), ((24.0, 8.6), (24.6, 11.4))):
        block(m, a, b, "snow:block", 1.35, part="snow wall")
    m.area = "Radio mast"
    m.place("Radio mast", (-8.6, on(m, -8.6, 18.4), 18.4), "The highest thing on the glacier. The lamp at the top still blinks.")
    for a in range(3):
        x, z = -8.6 + .8 * math.cos(a * 2.094), 18.4 + .8 * math.sin(a * 2.094)
        block(m, (x - .12, z - .12), (x + .12, z + .12), "iron", 9.0, part="mast")
    block(m, (-7.0, 16.6), (-5.6, 17.8), "iron:box", 1.3, part="generator")
    # What came off the plane, and firs that were here before it.
    block(m, (-10.6, 9.0), (-7.8, 9.5), "skin:wing", 1.5, part="wreck panel")
    block(m, (-21.4, 1.2), (-20.8, 3.6), "skin", 1.4, part="wreck panel")
    for x, z, h in ((-5.2, 10.6, 5.2), (4.0, 19.4, 5.6), (23.0, 18.6, 5.0), (-24.4, 2.6, 5.4), (-10.8, 20.0, 4.8), (14.8, 20.0, 5.6)):
        tree(m, x, z, h)


def tree(m, x, z, h):
    y = on(m, x, z)
    m.cylinder((x, y - .2, z), .36, h * .45, "wood:bark", part="fir trunk")
    m.add("pyramid", (h * .52, h * .8, h * .52), (x, y + h * .24, z), "leaf:fir", "fabric", solid=False, part="fir")


def ledge(m):
    m.floor, m.area = "upper", "Rock ledge"
    m.place("Rock ledge", (-9, on(m, -9, -18.4), -18.4), "Along the whole north side, with the plane's roof within a step.", loud=True)
    m.place("East ridge", (23.0, on(m, 23.0, -4), -4), "Over the grotto to the top of the waterfall. A long view, and a long way down.", loud=True)
    m.place("Hole in the ice", (-18.4, on(m, -18.4, -16.6), -16.6), "Eight metres down into the blue. It looks worse than it is.", loud=True)
    for a, b, high in (((3.6, -19.8), (6.0, -18.6), 1.5), ((-13.6, -19.6), (-11.8, -18.2), 1.3), ((10.4, -20.0), (11.8, -18.6), 1.7), ((23.4, -11.0), (24.8, -9.0), 1.4)):
        block(m, a, b, "stone:rock", high, part="boulder")
    m.floor, m.area = "ground", "North bank"
    m.place("North bank", (6.0, on(m, 6.0, -9.6), -9.6), "Between the ledge and the river, with engines and suitcases in the snow.", loud=True)
    for a, b, high in (((4.2, -12.6), (6.6, -11.2), 1.3), ((-11.6, -13.0), (-10.0, -11.8), 1.2), ((14.6, -6.2), (16.0, -4.8), 1.3)):
        block(m, a, b, "stone:rock", high, part="boulder")
    m.cylinder((9.0, on(m, 9.0, -11.4) - .25, -11.4), 1.5, 1.75, "skin:cowling", part="lost engine")
    m.floor, m.area = "lower", "Frozen river"
    m.place("Frozen river", (4, ICE, river(4)), "From the cave to the waterfall, under the plane. Open to every shot from above, and very fast.", loud=True)
    m.place("Frozen waterfall", (22.4, ICE, 6.0), "Ten metres of blue icicles where the river stops.", loud=True)
    for x, dz, w in ((5.6, -1.9, 1.3), (-9.6, 1.7, 1.5), (18.4, 1.4, 1.4)):
        z = river(x) + dz
        m.box((x - w / 2, ICE - .1, z - w / 2), (x + w / 2, ICE + 1.0, z + w / 2), "frozen:blue", part="ice block", q=turn((0, 1, 0), 0))


def edges(m):
    lo, hi = m.lo, m.hi
    for r in ((W - .5, N - .5, W, S + .5), (E, N - .5, E + .5, S + .5), (W, N - .5, E, N), (W, S, E, S + .5)):
        m.edge_wall(r, lo[1], hi[1] + 6)


# ---------------------------------------------------------------- the round

def starts(m):
    at = lambda x, z, yaw: dict(at=[x, round(on(m, x, z), 3) + .05, z], yaw=yaw)
    m.hunters = [at(6.8 + 1.2 * (i % 3), 13.4 + 1.2 * (i // 3), 0) for i in range(6)]
    m.props = [at(-9.0, -12.0, 180), dict(at=[-17.0, FL, 13.6], yaw=90), at(12.6, -10.4, 200), at(-18.0, 4.0, 0), at(3.8, -17.4, 180), dict(at=[0, CABIN, 7.0], yaw=0)]


def zones(m):
    m.zone("Ice cave", "ice-cave", (W, ICE - .5, N), (-12.6, LEDGE - .6, -7.5))
    m.zone("Grotto", "ice-cave", (19.8, ICE - .5, -10), (E, LEDGE - .8, 3.0))
    m.zone("Hold", "cabin", (-2.3, HOLD - .2, HOLD_N), (2.3, CABIN - .1, HOLD_S))
    m.zone("Cabin", "cabin", (-SIDE, CABIN - .1, NOSE), (SIDE, 3.6, 15))
    m.zone("Snow tunnel", "ice-cave", (-13.5, CELLAR - .2, 11), (1.4, .3, 15.8))
    m.zone("Weather station", "interior", (STATION[0], CELLAR - .2, STATION[1]), (STATION[2], TOP + .3, STATION[3]))
    m.zone("Snow shelter", "interior", (16.2, 0, 14.2), (21, 3.2, 18.6))
    m.zone("Glacier", "glacier", m.lo, m.hi)


def objects(m):
    gap = 1.95
    fill = m.scatter(7, gap)
    inside = lambda r: (r[0] + T, r[1] + T, r[2] - T, r[3] - T)
    s = inside(STATION)
    fill("Weather station", (s[0], s[1], s[2], 14.5), FL, 1.5)
    fill("Weather station", (s[0], 14.9, s[2], s[3]), FL, 1.6)
    fill("Observer's loft", s, UP, 1.6)
    fill("Station deck", (-19.3, 5.6, -13.2, 8.9), UP, 1.7)
    fill("Station cellar", (s[0], 12.1, s[2], s[3]), CELLAR, 1.6)
    fill("Snow tunnel", (-13.2, 13.4, .9, 15.2), CELLAR, 2.0, [MID, TINY])
    fill("Cabin", (-1.1, -8.2, 2.3, 11.2), CABIN, 1.7, [MID, SMALLER, TINY])
    fill("Tail lounge", (-1.6, 11.7, 2.3, 14.1), CABIN, 1.4)
    fill("Cockpit", (-1.7, -12, 1.7, -10.5), CABIN, 1.3, [TINY])
    fill("Galley", (-2.3, -10.1, 1.3, -7.1), CABIN, 1.3, [MID, TINY])
    fill("Hold", (-1.7, -8.8, 1.7, .5), HOLD, 1.5)
    fill("Hold bar", (-1.7, .9, 1.7, 10.8), HOLD, 1.5, [MID, SMALLER, TINY])
    # Tops of things, where only small ones fit.
    for area, (x0, z0, x1, z1), y in (("Hold bar", (1.15, 6.4, 1.7, 10.0), HOLD + 1.05), ("Galley", (1.45, -10.0, 2.2, -8.3), CABIN + 1.05), ("Weather station", (-19.4, 11.5, -18.2, 12.5), FL + .85),
                                      ("Weather station", (-23.5, 10.2, -22.9, 12.4), FL + .9), ("Observer's loft", (-15.3, 11.5, -14.0, 12.4), UP + .85)):
        m.area = area
        n = max(1, round(max(x1 - x0, z1 - z0) / 1.0))
        for i in range(n):
            k = (i + .5) / n
            m.spot(x0 + (x1 - x0) * (k if x1 - x0 > z1 - z0 else .5), y, z0 + (z1 - z0) * (k if z1 - z0 >= x1 - x0 else .5), TINY)
    outdoors(m, gap)


def outdoors(m, gap):
    """Spots on snow and ice, at the height of the very ground, wherever it is not too steep and nothing stands there."""
    import random
    rng = random.Random(11)
    around = []
    for s in m.solids:
        if s["look"] == "unseen" or s.get("part") == "lintel":
            continue
        (w, h, d), (a, b, c) = s["size"], s["at"]
        if s["turn"] != [0, 0, 0, 1]:
            r = math.hypot(w, d) / 2
            if s.get("part") == "ramp":
                around.append((a, b - 2.6, c, max(w, d) / 2 if w > d else w / 2, 5.4 + h, d / 2 if w < d else d / 2))
                if abs(s["turn"][1]) > .5:
                    around[-1] = (a, b - 2.6, c, d / 2, 5.4 + h, w / 2)
                continue
            w = d = 2 * r
        around.append((a, b, c, w / 2, h, d / 2))
    begins = [q["at"] for q in m.hunters + m.props]
    kinds = [(BIG, 1.1, 2.0), (LARGER, 1.0, 2.0), (ANY, .95, 1.7), (MID, .75, 1.5), (SMALLER, .7, 1.4), (TINY, .42, .8)]
    grounds = [(name, t, roof) for name, t, roof in m.grounds if not roof]
    ceilings = {name[:-8]: t for name, t, roof in m.grounds if roof}

    def solid_at(t, x, z):
        i, j = int((x - t.lo[0]) / t.cell), int((z - t.lo[1]) / t.cell)
        return 0 <= i < t.across - 1 and 0 <= j < t.deep - 1 and t.cover[j, i] != " "

    for name, t, _ in grounds:
        above = ceilings.get(name[:-6])
        step = (2.05 if name == "land" else 1.7) * gap
        x = W + 1.6
        while x < E - 1.6:
            z = N + 1.6
            while z < S - 1.6:
                order = kinds[rng.choice((0, 0, 1, 2, 3, 4)):]
                for tiers, r, tall in order:
                    done = False
                    for _ in range(3):
                        px, pz = x + rng.uniform(.1, .9) * step, z + rng.uniform(.1, .9) * step
                        if not all(solid_at(t, px + i * r, pz + j * r) for i in (-1, 0, 1) for j in (-1, 0, 1)):
                            continue
                        y, lean = t.at(px, pz), t.slope(px, pz, max(r * .8, .4))
                        if lean > (16 if r > .9 else 24) or max(abs(t.at(px + i * r, pz + j * r) - y) for i in (-1, 1) for j in (-1, 1)) > .5:
                            continue
                        if above is not None and min(above.at(px + i * r, pz + j * r) for i in (-1, 1) for j in (-1, 1)) < y + tall:
                            continue
                        if any(b < y + tall and b + h > y + .1 and abs(px - a) < w + r and abs(pz - c) < d + r for a, b, c, w, h, d in around):
                            continue
                        if any(math.dist((px, pz), (q[0], q[2])) < r + 1.6 and abs(q[1] - y) < 2 for q in begins):
                            continue
                        m.spot(px, y, pz, tiers, rng.choice((0, 0, 90, 20, -25)))
                        done = True
                        break
                    if done:
                        break
                z += step
            x += step
