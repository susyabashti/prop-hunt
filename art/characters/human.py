"""A realistic person from the MakeHuman base mesh (public domain, CC0).

Human(age=…, muscle=…, …, targets={…}) gives the points of the base mesh in metres, Blender axes (Z up, facing -Y),
feet on the floor. The base mesh also carries helper shapes: eyes, teeth, tongue, lashes, joint markers and a clothes shell."""
import functools
import gzip
import importlib.util
import itertools
import json
import os

import numpy as np



def _data():
    """The body data inside the installed `anny` package (nothing of its code runs), or the folder in HUMAN_DATA."""
    if "HUMAN_DATA" in os.environ:
        return os.environ["HUMAN_DATA"]
    spec = importlib.util.find_spec("anny")
    if spec is None:
        raise SystemExit("The body data is missing: pip install --no-deps anny==0.6.2")
    return os.path.join(spec.submodule_search_locations[0], "data")


DATA = _data()
MH = DATA + "/mpfb2"
N = 19158


@functools.lru_cache(None)
def base():
    """Points, faces (0-based), texture coordinates and the group of every face."""
    v, vt, f, ft, g, name = [], [], [], [], [], ""
    for l in open(MH + "/3dobjs/base.obj"):
        p = l.split()
        if not p:
            continue
        if p[0] == "v":
            v.append([float(a) for a in p[1:4]])
        elif p[0] == "vt":
            vt.append([float(a) for a in p[1:3]])
        elif p[0] == "g":
            name = p[1]
        elif p[0] == "f":
            c = [q.split("/") for q in p[1:]]
            f.append([int(q[0]) - 1 for q in c])
            ft.append([int(q[1]) - 1 for q in c])
            g.append(name)
    return np.array(v, np.float64), np.array(vt, np.float64), f, ft, np.array(g)


def to_blender(v):
    return np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1) * 0.1


@functools.lru_cache(None)
def target(path):
    """Offsets of one shape target, as (vertex numbers, xyz in file units)."""
    for q in (f"{MH}/targets/{path}.target.gz", f"{DATA}/faceunits01/targets/{path}.target"):
        if os.path.exists(q):
            t = gzip.open(q, "rt").read() if q.endswith("gz") else open(q).read()
            r = [l.split() for l in t.splitlines() if l and l[0] != "#"]
            a = np.array([[float(x) for x in p[:4]] for p in r if len(p) >= 4]).reshape(-1, 4)
            return a[:, 0].astype(int), a[:, 1:]
    raise FileNotFoundError(path)


def _mix(value, low, mid, high):
    """Weights of three stops at 0, 0.5 and 1."""
    if value < 0.5:
        return {low: 1 - 2 * value, mid: 2 * value}
    return {mid: 2 - 2 * value, high: 2 * value - 1}


def macros(gender=1.0, age=0.5, muscle=0.5, weight=0.5, height=0.5, ideal=0.5, race=None):
    """Weighted macro targets. age: 0.5 is 25 years, 1.0 is 90."""
    race = race or {"caucasian": 1.0}
    G = {"male": gender, "female": 1 - gender}
    A = {"young": min(1, 2 - 2 * age), "old": max(0, 2 * age - 1)}
    M = _mix(muscle, "minmuscle", "averagemuscle", "maxmuscle")
    W = _mix(weight, "minweight", "averageweight", "maxweight")
    out = {}
    for (g, a), (h, b) in itertools.product(G.items(), A.items()):
        if a * b <= 1e-4:
            continue
        for r, c in race.items():
            out[f"macrodetails/{r}-{g}-{h}"] = a * b * c
        for (m, c), (w, d) in itertools.product(M.items(), W.items()):
            k = a * b * c * d
            if k <= 1e-4:
                continue
            out[f"macrodetails/universal-{g}-{h}-{m}-{w}"] = k
            if height != 0.5:
                out[f"macrodetails/height/{g}-{h}-{m}-{w}-{'max' if height > 0.5 else 'min'}height"] = k * abs(2 * height - 1)
            if ideal != 0.5:
                out[f"macrodetails/proportions/{g}-{h}-{m}-{w}-{'ideal' if ideal > 0.5 else 'uncommon'}proportions"] = k * abs(2 * ideal - 1)
    return out


def offsets(weights):
    d = np.zeros((N, 3))
    for k, w in weights.items():
        try:
            i, o = target(k)
        except FileNotFoundError:
            if k.startswith("macrodetails/"):
                continue
            raise
        np.add.at(d, i, o * w)
    return d


def expand(shape):
    """'nose/nose-hump': 0.4 -> the -incr or -decr file; 'both eyes/bag' style names cover left and right."""
    PAIRS = (("incr", "decr"), ("up", "down"), ("out", "in"), ("forward", "backward"), ("convex", "concave"), ("uncompress", "compress"))
    out = {}
    for k, w in shape.items():
        names = [k.replace("/*-", "/l-"), k.replace("/*-", "/r-")] if "/*-" in k else [k]
        for n in names:
            for hi, lo in PAIRS:
                p = f"{n}-{hi if w > 0 else lo}"
                if os.path.exists(f"{MH}/targets/{p}.target.gz"):
                    out[p] = out.get(p, 0) + abs(w)
                    break
            else:
                if not os.path.exists(f"{MH}/targets/{n}.target.gz"):
                    raise FileNotFoundError(n)
                out[n] = out.get(n, 0) + w
    return out


class Human:
    def __init__(self, tall=1.80, shape=None, **macro):
        v, *_ = base()
        self.raw = v + offsets(macros(**macro)) + offsets(expand(shape or {}))
        x = to_blender(self.raw)
        body = x[:13380]
        self.k = tall / (body[:, 2].max() - body[:, 2].min())
        self.lift = body[:, 2].min()
        self.x = (x - [0, 0, self.lift]) * self.k

    def moved(self, name, w=1.0):
        """Offsets in metres of a face movement, such as faceunits/jawOpen."""
        return to_blender(offsets({name: w})) * self.k

    def joint(self, name):
        _, _, f, _, g = base()
        i = np.unique(np.concatenate([f[k] for k in np.nonzero(g == "joint-" + name)[0]]))
        return self.x[i].mean(0)


def part(names):
    """Faces, uv faces of the given groups."""
    _, _, f, ft, g = base()
    names = (names,) if isinstance(names, str) else names
    k = [i for i in range(len(f)) if any(g[i].startswith(n) for n in names)]
    return [f[i] for i in k], [ft[i] for i in k]
