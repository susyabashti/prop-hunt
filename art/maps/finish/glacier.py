"""The finished Frozen Layover. The land is in glacier_land.py, the plane in airliner.py, the station and the camp in observatory.py."""
import math

import numpy as np

import airliner
import glacier_land as G
import observatory
from builder import FACE, Finish
from layover import CELLAR, E, FL, HOLD, ICE, N, S, STATION, TOP, UP, W

ROOMS = observatory.ROOMS
LOOSE = {*airliner.NOT_WALLS, *observatory.NOT_WALLS, "boulder", "ice block", "fir trunk", "lintel", "shaft"} - {"hull", "nose", "tail bulkhead"}


def look(s, axis, sign, p):
    """What a piece of a flat wall or floor is covered with."""
    if s.get("part") in LOOSE:
        return None
    if s["look"].split(":")[0] in ("alloy", "velvet", "skin"):
        return airliner.look(s, axis, sign, p)
    return observatory.look(s, axis, sign, p)


def build(layout):
    f = Finish(layout, ROOMS, {})
    f.fine = .009
    G.lands(f)
    G.lintels(f)
    G.shaft(f, -20.6, -13.4, 1.0, layout.land.at(-19.3, -13.4))
    G.waterfall(f, 21.5, 2.9, 8.9, ICE, 8.7)
    G.mountains(f, (W, N), (E, S))
    f.surfaces(look, covers=lambda s: "loosely" if s.get("part") == "step" else s.get("part") not in LOOSE)
    airliner.build(f)
    observatory.build(f)
    things(f)
    return f


def fir(k, w, h, d, s):
    G.fir(k, w, h * 1.05, d)


def trunk(k, w, h, d, s):
    k.lathe([(w * .62, 0), (w * .5, .35), (w * .42, h)], "bark", sides=10, wobble=.05)


MAKERS = {**airliner.MAKERS, **observatory.MAKERS, "boulder": G.boulder, "ice block": G.ice_block, "fir": fir, "fir trunk": trunk}


def things(f):
    done = 0
    for s in [*f.solids, *f.layout.drawn]:
        make = MAKERS.get(s.get("part"))
        if not make:
            continue
        done += 1
        w, h, d = s["size"]
        yaw = FACE[s["face"]] if "face" in s else 0 if w >= d else 90
        a, b = (w, d) if yaw in (0, 180) else (d, w)
        k = f.maker(f"{s['part']}{done}")
        with k.placed(s["at"], yaw):
            make(k, a, h, b, {**s, "braces": f.braces(s)} if s["part"] == "post" else s)
