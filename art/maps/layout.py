"""Building blocks for map layouts.

A layout says where the walls, floors, stairs and hiding places of a map are. It is the single source for
what players bump into (`map.json`) and for the finished art, so the two cannot drift apart.

Metres, +Y up, north is -Z, east is +X. The origin is at the height of the main ground in the middle of the map.
"""
import json
import math
import random
from dataclasses import dataclass, field

BIG, MID, TINY = [1], [2], [3]
ANY, LARGER, SMALLER = [1, 2, 3], [1, 2], [2, 3]
BODY, TALL, STEP = 0.62, 1.8, 0.32   # A Hunter with a little room, and the highest step they walk over.


def r3(v):
    return [round(float(a), 4) + 0.0 for a in v]


def turn(axis, degrees):
    """A rotation as x, y, z, w."""
    h = math.radians(degrees) / 2
    s = math.sin(h)
    return [axis[0] * s, axis[1] * s, axis[2] * s, math.cos(h)]


def times(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return [aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz]


@dataclass
class Opening:
    """A hole in a wall. `at` runs along the wall. `kind` is door, arch, window or gap."""
    at: float
    width: float
    sill: float = 0.0
    head: float = 2.3
    kind: str = "door"


@dataclass
class Layout:
    id: str
    name: str
    lo: tuple
    hi: tuple
    sun_heading: float
    solids: list = field(default_factory=list)
    drawn: list = field(default_factory=list)      # Seen but not bumped into, such as awnings.
    openings: list = field(default_factory=list)
    spots: list = field(default_factory=list)
    hunters: list = field(default_factory=list)
    props: list = field(default_factory=list)
    zones: list = field(default_factory=list)
    lamps: list = field(default_factory=list)
    waters: list = field(default_factory=list)     # Pools that can be swum in, each filled to the top of its box.
    grounds: list = field(default_factory=list)    # Uneven ground: a name, a Terrain and whether it is a ceiling. See terrain.py.
    ground_materials: dict = field(default_factory=dict)   # What each letter of a Terrain's cover is: a material and a look.
    sounds: list = field(default_factory=list)     # What can be heard all the time, and from where.
    reflection: dict | None = None                 # Where the picture that shiny things reflect is taken, if not in the middle.
    ways: list = field(default_factory=list)       # Doorways cut out of a block by `carve`, as two corners each.
    flights: list = field(default_factory=list)    # Where the feet are on every stair, to check that nobody hits their head.
    places: list = field(default_factory=list)     # Named places, for people and for the bots' report.
    floor: str = "ground"                          # The storey that new pieces belong to.
    area: str = ""
    sky: dict | None = None                        # Colours of its own for the sky: top, low and haze.
    hunt_seconds: float = 0                        # How long a hunt lasts on a map that needs more time than others.

    # ---------------------------------------------------------------- shapes

    def add(self, shape, size, at, look, material, q=(0, 0, 0, 1), see_through=False, solid=True, **more):
        piece = dict(shape=shape, size=r3(size), at=r3(at), turn=r3(q), material=material, look=look,
                     floor=self.floor, area=self.area, **more)
        if see_through:
            piece["seeThrough"] = True
        assert min(size) > 0, piece
        (self.solids if solid else self.drawn).append(piece)
        return piece

    def box(self, lo, hi, look="plaster", material=None, **k):
        size = [b - a for a, b in zip(lo, hi)]
        at = [(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2]
        return self.add("box", size, at, look, material or MATERIAL[look.split(":")[0]], **k)

    def cylinder(self, at, width, height, look="stone", material=None, depth=None, **k):
        return self.add("cylinder", [width, height, depth or width], at, look, material or MATERIAL[look.split(":")[0]], **k)

    # ---------------------------------------------------------------- parts of a building

    def wall_x(self, x0, x1, z0, z1, y0, y1, openings=(), look="plaster", **k):
        """A wall that runs along X and is z0 to z1 thick."""
        self._wall(x0, x1, y0, y1, openings, lambda a, b, lo, hi: self.box((a, lo, z0), (b, hi, z1), look, **k), ("x", (z0 + z1) / 2, z1 - z0))

    def wall_z(self, z0, z1, x0, x1, y0, y1, openings=(), look="plaster", **k):
        """A wall that runs along Z and is x0 to x1 thick."""
        self._wall(z0, z1, y0, y1, openings, lambda a, b, lo, hi: self.box((x0, lo, a), (x1, hi, b), look, **k), ("z", (x0 + x1) / 2, x1 - x0))

    def _wall(self, a, b, y0, y1, openings, put, where):
        cursor = a
        for o in sorted(openings, key=lambda o: o.at):
            left, right = o.at - o.width / 2, o.at + o.width / 2
            if left - cursor > 0.01:
                put(cursor, left, y0, y1)
            if o.sill > 0.01:
                put(left, right, y0, y0 + o.sill)
            if y0 + o.head < y1 - 0.01:
                put(left, right, y0 + o.head, y1)
            self.openings.append(dict(kind=o.kind, axis=where[0], along=o.at, across=where[1], thick=where[2], width=o.width,
                                      sill=y0 + o.sill, head=min(y0 + o.head, y1), floor=self.floor, area=self.area))
            cursor = right
        if b - cursor > 0.01:
            put(cursor, b, y0, y1)

    def slab(self, rect, y0, y1, holes=(), look="paving", **k):
        """A floor with rectangular holes. Rectangles are x0, z0, x1, z1."""
        for x0, z0, x1, z1 in minus(rect, holes):
            self.box((x0, y0, z0), (x1, y1, z1), look, **k)

    def stairs(self, start, direction, width, height, tread=0.30, rise=0.20, look="stone", under=None, thick=0.36, closed=0.7, **k):
        """Steps that go up from `start`, the middle of the foot. The last rise is onto the floor above.

        `under` is the height that the steps are solid down to. Without it they are a hanging flight, which is `closed`
        down to the floor where it hangs lower than this, because a small Prop's view has no room there.
        """
        n = round(height / rise)
        rise = height / n
        dx, dz = {"+x": (1, 0), "-x": (-1, 0), "+z": (0, 1), "-z": (0, -1)}[direction]
        k["down"] = "-+"[direction[0] == "-"] + direction[1]
        for i in range(n - 1):
            top = start[1] + rise * (i + 1)
            low = under if under is not None else top - thick if top - thick - start[1] >= closed else start[1]
            a, b = tread * i, tread * (i + 1)
            c = [(start[0] + dx * a, start[2] + dz * a), (start[0] + dx * b, start[2] + dz * b)]
            half = width / 2
            x0, x1 = min(p[0] for p in c) - (half if dz else 0), max(p[0] for p in c) + (half if dz else 0)
            z0, z1 = min(p[1] for p in c) - (half if dx else 0), max(p[1] for p in c) + (half if dx else 0)
            self.box((x0, low, z0), (x1, top, z1), look, part="step", closed=low == start[1], **k)
            self.flights.append(((x0 + x1) / 2 - dx * tread / 2 - dx * BODY / 2, top, (z0 + z1) / 2 - dz * tread / 2 - dz * BODY / 2))
        return tread * (n - 1)

    def bumps(self):
        """What a Hunter would hit their head on while walking up a stair, as pairs of the feet and the solid."""
        half, found = BODY / 2, []
        for x, y, z in self.flights:
            for s in self.solids:
                (w, h, d), (a, b, c) = s["size"], s["at"]
                if s.get("part") not in ("rail", "step") and b < y + TALL and b + h > y + STEP and abs(a - x) < half + w / 2 - .01 and abs(c - z) < half + d / 2 - .01:
                    found.append(((round(x, 1), round(y, 1), round(z, 1)), s["look"]))
        return found

    def ramp(self, low, high, width, thick=0.16, look="wood", under=None, **k):
        """A sloping board whose top runs from the point `low` to the point `high`, along X or Z.

        `under` is the height that it is closed down to, so that nobody gets caught beneath it.
        """
        dx, dy, dz = (b - a for a, b in zip(low, high))
        run = math.hypot(dx, dz)
        length, slope = math.hypot(run, dy), math.degrees(math.atan2(dy, run))
        yaw = math.degrees(math.atan2(dx, dz))                  # +Z of the board points uphill.
        q = times(turn((0, 1, 0), yaw), turn((1, 0, 0), -slope))
        mid = [(a + b) / 2 for a, b in zip(low, high)]
        s, c = math.sin(math.radians(slope)), math.cos(math.radians(slope))
        up = (-dx / run * s, c, -dz / run * s)
        at = [m - u * thick for m, u in zip(mid, up)]
        if under is not None:
            along, n = 2 if abs(dz) > abs(dx) else 0, round(run / 0.4)
            for i in range(n):
                a = [p + (q - p) * i / n for p, q in zip(low, high)]
                b = [p + (q - p) * (i + 1) / n for p, q in zip(low, high)]
                top = a[1] - thick / c + 0.02
                if top - under > 0.05:
                    lo, hi = [min(a[0], b[0]), under, min(a[2], b[2])], [max(a[0], b[0]), top, max(a[2], b[2])]
                    lo[2 - along] -= width / 2 - 0.02
                    hi[2 - along] += width / 2 - 0.02
                    self.box(lo, hi, look, part="under ramp")
        return self.add("box", (width, thick, length), at, look, MATERIAL[look.split(":")[0]], q=q, part="ramp", **k)

    def rail(self, a, b, height=0.95, look="iron", thick=0.06, **k):
        """A railing or fence that shots and eyes pass through, from a to b along X, Z or a stair."""
        dx, dy, dz = (q - p for p, q in zip(a, b))
        run = math.hypot(dx, dz)
        if abs(dy) < 0.01:
            lo = [min(a[0], b[0]) - (thick / 2 if abs(dx) < .01 else 0), a[1], min(a[2], b[2]) - (thick / 2 if abs(dz) < .01 else 0)]
            hi = [max(a[0], b[0]) + (thick / 2 if abs(dx) < .01 else 0), a[1] + height, max(a[2], b[2]) + (thick / 2 if abs(dz) < .01 else 0)]
            return self.box(lo, hi, look, see_through=True, part="rail", **k)
        # A sloping rail is a leaning box as long as the flight.
        length, slope = math.hypot(run, dy), math.degrees(math.atan2(dy, run))
        q = times(turn((0, 1, 0), math.degrees(math.atan2(dx, dz))), turn((1, 0, 0), -slope))
        return self.add("box", (thick, height, length), [(p + r) / 2 for p, r in zip(a, b)], look, MATERIAL[look.split(":")[0]], q=q, see_through=True, part="rail", **k)

    def edge_wall(self, rect, y0=None, y1=None):
        """An unseen wall at the edge of the world."""
        x0, z0, x1, z1 = rect
        self.box((x0, y0 if y0 is not None else self.lo[1], z0), (x1, y1 if y1 is not None else self.hi[1] + 3, z1), "unseen", see_through=True)

    def gable(self, rect, y, rise, ridge, look="tile", behind=False):
        """A pitched roof that is only drawn. `ridge` is the axis its top runs along. `behind` adds the house it sits on."""
        x0, z0, x1, z1 = rect
        self.add("gable", (x1 - x0, rise, z1 - z0), ((x0 + x1) / 2, y, (z0 + z1) / 2), look, "ceramic", solid=False, ridge=ridge)
        if behind:
            self.box((x0 + .35, 0, z0 + .35), (x1 - .35, y, z1 - .35), "plaster:cream", solid=False)

    def pyramid(self, rect, y, rise, look="tile"):
        x0, z0, x1, z1 = rect
        self.add("pyramid", (x1 - x0, rise, z1 - z0), ((x0 + x1) / 2, y, (z0 + z1) / 2), look, "ceramic", solid=False)

    def carve(self, lo, hi, voids, look="plaster", **k):
        """A solid block with rooms, passages and holes cut out of it, each given by its two corners.

        `look` may be a function that says what a piece is made of from its two corners.
        """
        self.ways += [v for v in voids if min(v[1][0] - v[0][0], v[1][2] - v[0][2]) <= .8 and v[1][1] - v[0][1] > 1.6]
        ys = sorted({lo[1], hi[1], *(min(max(v[i][1], lo[1]), hi[1]) for v in voids for i in (0, 1))})
        layers = []
        for a, b in zip(ys, ys[1:]):
            holes = [(v[0][0], v[0][2], v[1][0], v[1][2]) for v in voids if v[0][1] < (a + b) / 2 < v[1][1]]
            rects = minus((lo[0], lo[2], hi[0], hi[2]), holes)
            if layers and layers[-1][2] == rects:
                layers[-1][1] = b
            else:
                layers.append([a, b, rects])
        for a, b, rects in layers:
            for x0, z0, x1, z1 in rects:
                ends = (x0, a, z0), (x1, b, z1)
                self.box(*ends, look(*ends) if callable(look) else look, **k)

    # ---------------------------------------------------------------- what the rules need

    def spot(self, x, y, z, tiers=ANY, yaw=0):
        self.spots.append(dict(at=r3((x, y + 0.35, z)), tiers=list(tiers), yaw=yaw, area=self.area))

    def scatter(self, seed, apart=1.0, under_ramps=False):
        """Gives a function that spreads spots evenly over a level, clear of whatever stands there and of where rounds begin.

        It takes the name of the place, its rectangle, its height, the metres between spots and, if not all sizes are
        wanted, which. `apart` stretches every one of those gaps: fewer objects help the Hunters. Things keep away from
        whatever is above and below a ramp, unless `under_ramps` lets them stand under roofs and landings that lean.
        """
        rng = random.Random(seed)
        flats = [s for s in self.solids if s["turn"] == [0, 0, 0, 1]]

        def reach(s):
            """The size and the foot of a solid, with a leaning one taken a little too large."""
            (w, h, d), (a, b, c) = s["size"], s["at"]
            if s["turn"] == [0, 0, 0, 1]:
                return w, h, d, a, b, c
            if s.get("part") != "ramp":
                w = d = math.hypot(w, d) * .75
                return w, h, d, a, b, c
            x, y, z, q = s["turn"]
            along_x = abs(y) > .3 and abs(abs(y) - .7) < .2
            high = d / 2 * abs(2 * (y * z - x * q)) if under_ramps else 2.5
            return (d, h + 2 * high, w, a, b - high, c) if along_x else (w, h + 2 * high, d, a, b - high, c)

        around = [reach(s) for s in self.solids]

        def free(x, y, z, r, tall):
            return not any(b < y + tall and b + h > y + .12 and abs(x - a) < w / 2 + r and abs(z - c) < d / 2 + r for w, h, d, a, b, c in around)

        def held(x, y, z, r):
            return all(any(abs(s["at"][1] + s["size"][1] - y) < .12 and abs(x + i * r - s["at"][0]) <= s["size"][0] / 2 and abs(z + j * r - s["at"][2]) <= s["size"][2] / 2 for s in flats)
                       for i in (-1, 1) for j in (-1, 1))

        starts = [s["at"] for s in self.hunters + self.props]
        kinds = [(BIG, 1.15, 2.0), (LARGER, 1.1, 2.0), (ANY, 1.0, 1.7), (MID, .75, 1.5), (SMALLER, .7, 1.4), (TINY, .42, .8)]

        def fill(area, rect, y, gap, only=None):
            self.area = area
            x0, z0, x1, z1 = rect
            gap *= apart
            nx, nz = max(1, round((x1 - x0) / gap)), max(1, round((z1 - z0) / gap))
            for i in range(nx):
                for j in range(nz):
                    order = [k for k in kinds if only is None or k[0] in only]
                    first = rng.choice((0, 0, rng.randrange(len(order))))   # Large things are what is hard to place.
                    for tiers, r, tall in order[first:] + [k for k in order if k[1] < order[first][1]]:
                        for _ in range(4):
                            x, z = x0 + (i + rng.uniform(.18, .82)) * (x1 - x0) / nx, z0 + (j + rng.uniform(.18, .82)) * (z1 - z0) / nz
                            if free(x, y, z, r, tall) and held(x, y, z, min(r, .5)) and all(math.dist((x, z), (s[0], s[2])) > r + 1.5 or abs(s[1] - y) > 2 for s in starts):
                                self.spot(x, y, z, tiers, rng.choice((0, 0, 90, 20, -25)))
                                break
                        else:
                            continue
                        break
        return fill

    def thin(self, apart):
        """Leave out spots that crowd another one, since each gathers up to three smaller things around it.

        Spots that can hold something large are kept first. On a table or shelf half the distance is enough.
        """
        kept = []
        for s in sorted(self.spots, key=lambda s: s["tiers"]):
            gap = apart if s["tiers"] != TINY else apart / 2
            if all(math.dist(s["at"], k["at"]) >= gap for k in kept):
                kept.append(s)
        self.spots = [s for s in self.spots if s in kept]

    def water(self, lo, hi):
        self.waters.append(dict(lo=r3(lo), hi=r3(hi)))

    def zone(self, name, sound, lo, hi):
        self.zones.append(dict(name=name, sound=sound, lo=r3(lo), hi=r3(hi)))

    def sound(self, sound, at):
        self.sounds.append(dict(sound=sound, at=r3(at)))

    def lamp(self, at, radius=5.0, colour="#ffb45e", strength=1.0, flicker=False):
        self.lamps.append(dict(at=r3(at), radius=radius, colour=colour, strength=strength, flicker=flicker, area=self.area))

    def place(self, name, at, says, loud=False):
        self.places.append(dict(name=name, at=r3(at), says=says, area=self.area, floor=self.floor, loud=loud))

    # ---------------------------------------------------------------- writing it down

    def uneven(self):
        return [t.piece(name, self.ground_materials, ceiling) for name, t, ceiling in self.grounds]

    def game(self, solids=None):
        """What the game loads. Everything about looks is left to the model beside it. `solids` are used instead of the layout's own."""
        keep = ("shape", "size", "at", "turn", "material", "seeThrough", "corners")
        return dict(format=1, id=self.id, name=self.name, bounds=dict(lo=r3(self.lo), hi=r3(self.hi)), sunHeading=self.sun_heading, **(dict(huntSeconds=self.hunt_seconds) if self.hunt_seconds else {}), **(dict(sky=self.sky) if self.sky else {}),
                    solids=[{k: s[k] if k != "corners" else " ".join(map(str, s[k])) for k in keep if k in s and not (k == "turn" and s[k] == [0, 0, 0, 1])} for s in (self.solids if solids is None else solids)],
                    **(dict(grounds=[{**{k: v for k, v in g.items() if k != "name"}, "materials": [{k: v for k, v in mm.items() if k != "look"} for mm in g["materials"]]} for g in self.uneven()]) if self.grounds else {}), **(dict(water=self.waters) if self.waters else {}),
                    spots=[{k: s[k] for k in ("at", "tiers", "yaw")} for s in self.spots],
                    spawns=dict(hunters=self.hunters, props=self.props), zones=self.zones, sounds=self.sounds,
                    lamps=[{k: v for k, v in l.items() if k != "area"} for l in self.lamps], **(dict(reflection=self.reflection) if self.reflection else {}))

    def everything(self):
        return dict(id=self.id, name=self.name, lo=self.lo, hi=self.hi, solids=self.solids, grounds=self.uneven(), drawn=self.drawn, waters=self.waters, openings=self.openings, spots=self.spots,
                    hunters=self.hunters, props=self.props, zones=self.zones, lamps=self.lamps, places=self.places)


# What each look is made of, for shot marks and sounds.
MATERIAL = dict(paving="stone", stone="stone", trim="stone", earth="stone", plaster="plaster", brick="ceramic", tile="ceramic", clay="ceramic",
                wood="wood", dark="wood", canvas="fabric", hay="fabric", iron="metal", copper="metal", leaf="fabric", water="water", unseen="stone",
                paint="wood", velvet="fabric", brass="metal", glass="glass", sand="stone", planks="wood", timber="wood", hull="wood",
                shingle="wood", rope="fabric", ice="glass", steel="metal", cork="wood", card="wood", paper="fabric", enamel="ceramic", foam="rubber", oak="wood",
                cherry="wood", snow="snow", skin="metal", alloy="metal", seat="fabric", frozen="ice")


def minus(rect, holes):
    """The rectangle without the holes, as few rectangles as a simple sweep gives."""
    x0, z0, x1, z1 = rect
    zs = sorted({z0, z1, *(min(max(h[k], z0), z1) for h in holes for k in (1, 3))})
    rows = []
    for a, b in zip(zs, zs[1:]):
        if b - a < 1e-6:
            continue
        mid, spans, cursor = (a + b) / 2, [], x0
        for h in sorted(h for h in holes if h[1] < mid < h[3]):
            if h[0] > cursor + 1e-6:
                spans.append((cursor, min(h[0], x1)))
            cursor = max(cursor, h[2])
        if cursor < x1 - 1e-6:
            spans.append((cursor, x1))
        if rows and rows[-1][2] == spans and abs(rows[-1][1] - a) < 1e-9:
            rows[-1][1] = b
        else:
            rows.append([a, b, spans])
    return [(s, a, e, b) for a, b, spans in rows for s, e in spans if e - s > 1e-6]


def write(path, data):
    """One entry per line, so that a change to one wall is a change to one line."""
    def rows(v, pad):
        if isinstance(v, list) and v and isinstance(v[0], dict):
            return "[\n" + ",\n".join(pad + "  " + json.dumps(x, ensure_ascii=False) for x in v) + "\n" + pad + "]"
        return json.dumps(v, ensure_ascii=False)
    out = []
    for k, v in data.items():
        if k == "spawns":
            out.append('  "spawns": {\n' + ",\n".join(f'    "{t}": {rows(w, "    ")}' for t, w in v.items()) + "\n  }")
        else:
            out.append(f'  "{k}": {rows(v, "  ")}')
    with open(path, "w") as f:
        f.write("{\n" + ",\n".join(out) + "\n}\n")
