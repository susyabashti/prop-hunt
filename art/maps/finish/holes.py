"""Finds floors that are in the layout but not in the finished model: python art/maps/finish/holes.py village

Looks straight down on every floor and step, and lists where nothing is drawn beside or under something a player can walk up to.
"""
import importlib
import os
import sys
from collections import defaultdict

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from make import FINISH  # noqa: E402
from surfaces import bounds  # noqa: E402

FINE = .02          # Metres in one dot of the picture.
SMALLEST = .0012    # Square metres. Less than this is a joint between two stones.
BELOW, ABOVE = .10, .30  # How far what is drawn may lie from the floor.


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
        solid = picture([(lo, hi) for (lo, hi), s in boxes if lo[1] <= y + .02 and hi[1] > y + .02 and s.get("part") in (None, "step", "tower", "dovecote", "buttress")])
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


if __name__ == "__main__":
    layout = importlib.import_module(sys.argv[1]).build()
    found = sorted(holes(layout, importlib.import_module(FINISH[sys.argv[1]]).build(layout).mesh), reverse=True)
    for area, y, x0, z0, x1, z1 in found:
        print(f"{area:7.3f} m2 at height {y:5.2f}: x {x0:6.2f} to {x1:6.2f}, z {z0:6.2f} to {z1:6.2f}")
    print(f"{len(found)} holes")
    sys.exit(bool(found))
