"""Bake props to content/props/<map>/. Usage: python art/props/bake.py [--jobs N] [map or prop ...]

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


def load():
    import importlib
    from kit.catalog import MAPS, PROPS
    for m in MAPS:
        if os.path.exists(os.path.join(HERE, m + ".py")):
            importlib.import_module(m)
    return PROPS


def one(slug, out, spp, scale):
    import bpy
    from kit import build, export
    d = load()[slug]
    s = build.reset()
    if os.environ.get("BAKE_THREADS"):
        s.render.threads_mode = "FIXED"
        s.render.threads = int(os.environ["BAKE_THREADS"])
    facts = export.bake(slug, os.path.join(out, d["map"]), spp, scale)
    print("FACTS", json.dumps({slug: facts}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--spp", type=int, default=16)
    ap.add_argument("--scale", type=float, default=1.0, help="texture size, for quick tests")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--one")
    a = ap.parse_args()
    if a.one:
        return one(a.one, a.out, a.spp, a.scale)
    props = load()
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
                write_catalog(props, facts, a.out)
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


if __name__ == "__main__":
    sys.exit(main())
