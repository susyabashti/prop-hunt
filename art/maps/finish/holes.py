"""Finds what is in the layout but not in the finished model: python art/maps/finish/holes.py village

Looks straight down on every floor and step, and lists where nothing is drawn beside or under something a player can walk up to.
Then looks around from many places where players and small objects can be, and lists every solid whose drawn side is missing, so
that one looks out below the map.
"""
import importlib
import math
import os
import random
import sys
from collections import defaultdict

import bpy  # noqa: F401  It has to come before mathutils.
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from make import CUTOUTS, FINISH  # noqa: E402
from surfaces import bounds  # noqa: E402

FINE = .02          # Metres in one dot of the picture.
SMALLEST = .0012    # Square metres. Less than this is a joint between two stones.
BELOW, ABOVE = .10, .30  # How far what is drawn may lie from the floor.
EYES = (.12, .45, 1.6)  # A small object, a large one and a Hunter.
AROUND, LINES = 10, 160  # Places tried around every spot for each of those, and lines of sight from each place.
FEWEST = 3          # Fewer lines than this fell through a joint, not a hole.
SEEN_THROUGH = {"clear", "fall", "Grass", *CUTOUTS}


def holes(layout, mesh):
    x0, z0 = layout.lo[0], layout.lo[2]
    size = int((layout.hi[0] - x0) / FINE), int((layout.hi[2] - z0) / FINE)
    dot = lambda x, z: ((x - x0) / FINE, (z - z0) / FINE)
    boxes = [(bounds(s), s) for s in layout.solids if bounds(s) and not s.get("seeThrough")]
    floors = defaultdict(list)
    for (lo, hi), s in boxes:
        if s.get("part") in (None, "step") and s["look"] != "unseen":
            floors[round(float(hi[1]), 3)].append((lo, hi))
    stood = [s["at"] for s in [*layout.spots, *layout.hunters, *layout.props]]
    corners = []
    for _, p, _, _, t in mesh.pieces():
        q = p[t]
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        keep = np.abs(n[:, 1]) > .3 * np.linalg.norm(n, axis=1)
        corners.append(q[keep])
    corners = np.concatenate(corners)
    low, high = corners[:, :, 1].min(1), corners[:, :, 1].max(1)

    def picture(rects=(), triangles=()):
        im = Image.new("1", size)
        d = ImageDraw.Draw(im)
        for lo, hi in rects:
            d.rectangle([*dot(lo[0], lo[2]), *(v - 1 for v in dot(hi[0], hi[2]))], fill=1)
        for tri in triangles:
            d.polygon([dot(x, z) for x, _, z in tri], fill=1)
        return np.array(im)
    for y, rects in sorted(floors.items()):
        solid = picture([(lo, hi) for (lo, hi), s in boxes if lo[1] <= y + .02 and hi[1] > y + .02 and s.get("part") in (None, "step", "tower", "dovecote", "buttress", "fence", "false front", "cell wall", "landing", "hull", "door frame", "bulkhead", "nose side", "outer wall", "stall", "sea wall", "basin wall", "under ramp", "platform")])
        there = picture(triangles=corners[(high > y - BELOW) & (low < y + ABOVE)])
        gone = ndimage.binary_opening(picture(rects) & ~solid & ~there, iterations=1)
        # Only what can be seen from where players and objects are.
        rooms, _ = ndimage.label(~picture([(lo, hi) for (lo, hi), s in boxes if lo[1] < y + 1.2 and hi[1] > y + .3]))
        used = {rooms[int((z - z0) / FINE), int((x - x0) / FINE)] for x, h, z in stood if abs(h - y) < .5} - {0}
        seen = ndimage.binary_dilation(np.isin(rooms, list(used)), iterations=3)
        marks, n = ndimage.label(gone)
        for i, where in enumerate(ndimage.find_objects(marks), 1):
            area = (marks[where] == i).sum() * FINE * FINE
            if area > SMALLEST and (seen[where] & (marks[where] == i)).any():
                zs, xs = where
                yield area, y, x0 + xs.start * FINE, z0 + zs.start * FINE, x0 + xs.stop * FINE, z0 + zs.stop * FINE


def unseen_sides(layout, mesh, seed=1):
    """Solids that can be looked into, as the number of lines of sight that fall through, the solid and one of those lines."""
    rng = random.Random(seed)
    P, T, first = [], [], 0
    for mat, p, _, _, t in mesh.pieces():
        if mat.split(":")[0] not in SEEN_THROUGH:
            P.append(p)
            T.append(t + first)
            first += len(p)
    drawn = BVHTree.FromPolygons(np.concatenate(P).tolist(), np.concatenate(T).tolist(), all_triangles=True)

    def closed(at, way):
        at, way = Vector(at), Vector(way)
        while True:
            hit, n, _, _ = drawn.ray_cast(at, way)
            if hit is None or n.dot(way) < 0:  # The game draws only the front of a face.
                return hit is not None
            at = hit + way * 1e-4

    solids = [s for s in layout.solids if bounds(s)]
    lo, hi = (np.array([bounds(s)[i] for s in solids]) for i in (0, 1))
    shown = np.array([s["look"] != "unseen" for s in solids])

    def crossed(at, way):
        """How far along the line each solid begins, or infinity."""
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (lo - at) / way, (hi - at) / way
        near, far = np.minimum(a, b).max(1), np.maximum(a, b).min(1)
        return np.where((near <= far) & (far > 0), near, np.inf)

    missing = defaultdict(list)
    for spot in [*layout.spots, *layout.hunters, *layout.props]:
        stand = np.array(spot["at"]) + (0, .06, 0)
        for height in EYES:
            for _ in range(AROUND):
                eye = stand + (rng.uniform(-2, 2), height, rng.uniform(-2, 2))
                if ((lo < eye + .08) & (hi > eye - .08)).all(1).any() or crossed(stand, eye - stand + 1e-9).min() < 1:
                    continue  # Inside something, or behind a wall.
                off = Vector(eye - stand)
                if layout.grounds and drawn.ray_cast(Vector(stand), off.normalized(), off.length + .08)[0] is not None:
                    continue  # Below uneven ground, which is no solid.
                for _ in range(LINES):
                    turn, down = rng.uniform(0, 2 * math.pi), rng.uniform(-1, -.1)
                    flat = math.sqrt(1 - down * down)
                    way = np.array((flat * math.cos(turn), down, flat * math.sin(turn)))
                    if not closed(eye, way):
                        far = np.where(shown, crossed(eye, way), np.inf)
                        i = int(far.argmin())
                        missing[i if far[i] < np.inf else None].append((eye, eye + way * min(far[i], 9)))
    for i, lines in sorted(missing.items(), key=lambda m: -len(m[1])):
        if len(lines) >= FEWEST:
            yield len(lines), None if i is None else solids[i], *lines[len(lines) // 2]


if __name__ == "__main__":
    layout = importlib.import_module(sys.argv[1]).build()
    mesh = importlib.import_module(FINISH[sys.argv[1]]).build(layout).mesh
    found = sorted(holes(layout, mesh), reverse=True)
    for area, y, x0, z0, x1, z1 in found:
        print(f"{area:7.3f} m2 at height {y:5.2f}: x {x0:6.2f} to {x1:6.2f}, z {z0:6.2f} to {z1:6.2f}")
    sides = list(unseen_sides(layout, mesh))
    for n, s, eye, at in sides:
        what = "nothing" if s is None else f"{s['area']}: {s.get('part') or 'solid'} of {s['look']} at {tuple(round(float(v), 2) for v in s['at'])}, size {tuple(round(float(v), 2) for v in s['size'])}"
        print(f"{n:4} lines from {eye.round(2).tolist()} fall through at {at.round(2).tolist()}, {what}")
    print(f"{len(found)} holes in floors, {len(sides)} solids with a side missing")
    sys.exit(bool(found or sides))
