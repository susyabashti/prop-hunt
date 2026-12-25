"""Bake props to content/props/<map>/. Usage: python art/props/bake.py [--jobs N] [map or prop ...]

`python art/props/bake.py clutter` bakes the small loose things to content/clutter/ in the same way.

Needs Python 3.13 with the `bpy` package (pip install bpy==5.3.1)."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.normpath(os.path.join(HERE, "../../content/props"))
LOOSE = os.path.normpath(os.path.join(HERE, "../../content/clutter"))


def load():
    import importlib
    from kit.catalog import MAPS, PROPS
    for m in MAPS:
        if os.path.exists(os.path.join(HERE, m + ".py")):
            importlib.import_module(m)
    return PROPS


def load_clutter():
    import clutter  # noqa: F401  (it registers its things)
    from kit.catalog import CLUTTER
    return CLUTTER


def one(slug, out, spp, scale):
    import bpy
    from kit import build, export
    d = load().get(slug)
    folder = os.path.join(out, d["map"]) if d else out
    if not d:
        load_clutter()
    s = build.reset()
    if os.environ.get("BAKE_THREADS"):
        s.render.threads_mode = "FIXED"
        s.render.threads = int(os.environ["BAKE_THREADS"])
    facts = export.bake(slug, folder, spp, scale)
    print("FACTS", json.dumps({slug: facts}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--spp", type=int, default=16)
    ap.add_argument("--scale", type=float, default=1.0, help="texture size, for quick tests")
    ap.add_argument("--out", help="folder to write to, instead of content/props or content/clutter")
    ap.add_argument("--one")
    a = ap.parse_args()
    if a.one:
        return one(a.one, a.out, a.spp, a.scale)
    props = load()
    loose = load_clutter()
    if any(n == "clutter" or n in loose for n in a.names):
        props, a.names = loose, [n for n in a.names if n != "clutter"]
    a.out = a.out or (LOOSE if props is loose else OUT)
    write = write_kinds if props is loose else write_catalog
    todo = [s for s, d in props.items() if not a.names or s in a.names or d["map"] in a.names]
    todo.sort(key=lambda s: props[s]["tier"])
    env = dict(os.environ, BAKE_THREADS="1" if a.jobs > 1 else "")
    running, facts, failed = {}, {}, []
    logs = tempfile.mkdtemp()
    while todo or running:
        while todo and len(running) < a.jobs:
            s = todo.pop(0)
            cmd = [sys.executable, __file__, "--one", s, "--spp", str(a.spp), "--scale", str(a.scale),
                   "--out", a.out]
            log = open(os.path.join(logs, s), "w+")
            running[s] = (subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env), log, time.time())
        time.sleep(0.5)
        for s, (p, log, t0) in list(running.items()):
            if p.poll() is None:
                continue
            del running[s]
            log.seek(0)
            lines = log.read().splitlines()
            got = [l for l in lines if l.startswith("FACTS ")]
            if got:
                facts.update(json.loads(got[0][6:]))
                write(props, facts, a.out)
                print(f"baked {s} in {time.time() - t0:.0f}s", facts[s], flush=True)
            else:
                failed.append(s)
                print("FAILED", s, "\n".join(lines[-12:]), flush=True)
    return 1 if failed else 0


def write_catalog(props, facts, out):
    """content/props/<map>/props.json: what the game needs to know about each prop."""
    for m in {props[s]["map"] for s in facts}:
        path = os.path.join(out, m, "props.json")
        old = {p["id"]: p for p in json.load(open(path))["props"]} if os.path.exists(path) else {}
        for s, f in facts.items():
            d = props[s]
            if d["map"] == m:
                w, dep, h = f["size"]
                old[s] = {"id": s, "name": d["name"], "tier": d["tier"], "hp": d["hp"], "model": s + ".glb",
                          "sizeMetres": {"width": w, "depth": dep, "height": h}, "collision": d["body"],
                          "sound": d["sound"], "triangles": f["tris"], "textureSize": f["texture"]}
        order = [s for s, d in props.items() if d["map"] == m and s in old]
        json.dump({"map": m, "props": [old[s] for s in order]}, open(path, "w"), indent=1)


def write_kinds(things, facts, out):
    """content/clutter/clutter.json: what the game needs to know about each small loose thing."""
    path = os.path.join(out, "clutter.json")
    old = {k["id"]: k for k in json.load(open(path))["kinds"]} if os.path.exists(path) else {}
    for s, f in facts.items():
        d = things[s]
        w, dep, h = f["size"]
        old[s] = {"id": s, "name": d["name"], "model": s + ".glb", "shape": d["shape"], "size": [w, h, dep],
                  "grams": d["grams"], "material": d["material"], "triangles": f["tris"]}
        if d["flutters"]:
            old[s]["flutters"] = True
    kinds = ",\n".join("  " + json.dumps(old[s]) for s in things if s in old)
    open(path, "w").write('{"format": 1, "kinds": [\n' + kinds + "\n]}\n")


if __name__ == "__main__":
    sys.exit(main())
