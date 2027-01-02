"""Build a Hunter: python art/characters/build.py marshal [--size 2048] [--fast] [--clothes]

Writes build/characters/<id>.glb and <id>.blend. The first run also cuts and drapes the clothes and keeps them;
--clothes makes them again. --fast leaves out the occlusion bake, for a quick look."""
import argparse
import importlib
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from scipy.spatial import cKDTree

import beard
import cloth
import face
import hair
import head as game
import pbd
import rig
import skel
import skinpaint
import where

T0 = time.time()


def say(*k):
    print(f"{time.time() - T0:5.1f}", *k, flush=True)


def drape(who, names):
    """Cut these pieces and let them fall."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mod = importlib.import_module(f"hunters.{who}.clothes")
    H = importlib.import_module(f"hunters.{who}.body").person()
    B = skel.relaxed(H)
    x, F, _ = cloth.surface(H, 1)
    tree, solid = cloth.bvh(x, F), [pbd.Body(x, cloth.normals(x, F))]
    for k in names:
        where.save(who, k, **getattr(mod, k)(H, B, tree, solid))
        say(k, "ready")


def clothes(who, again):
    """Every piece, several at a time."""
    env = {**os.environ, "OMP_NUM_THREADS": "1"}
    for row in importlib.import_module(f"hunters.{who}.clothes").ORDER:
        todo = [names for names in row if again or any(where.load(who, k) is None for k in names)]
        jobs = [subprocess.Popen([sys.executable, os.path.abspath(__file__), who, "--drape", ",".join(names)], env=env) for names in todo]
        if any(j.wait() for j in jobs):
            sys.exit("a piece of clothing failed")
    say("clothes")


def under_hat(o, hat, row):
    """Tuck the scalp behind the felt just inside the crown and drop what nobody can see. Returns the points kept."""
    rim = hat["x"][hat["row"] == row]
    x = rig.points(o)
    near = np.linalg.norm(x[:, None, :2] - rim[None, :, :2], axis=2).argmin(1)
    above = x[:, 2] - rim[near, 2]
    n = cloth.normals(hat["x"], hat["F"])
    i = cKDTree(hat["x"]).query(x)[1]
    out = ((x - hat["x"][i]) * n[i]).sum(1)
    push = np.where((above > -0.004) & (above < 0.05), np.maximum(out + 0.0070, 0), 0)
    o.data.vertices.foreach_set("co", (x - n[i] * push[:, None]).astype(np.float32).ravel())
    return rig.remove(o, np.nonzero(above > 0.020)[0].tolist())


def expressions(H, look):
    """How every point of the body moves for each expression."""
    less = getattr(look, "LESS", {})  # a face that is angry at rest gives some of that up for other expressions
    return {k: face.moves(H, v) - face.moves(H, less.get(k, {})) for k, v in face.EXPRESSIONS.items()}


def hair_mesh(who, H, D, ao, names, look, m, hat):
    """All hair as one object. It moves with the skin it grows from."""
    mat = rig.material(f"{who}-hair", *beard.painted(look), hair=True, value=getattr(look, "HAIR_ROUGH", 0.42), one_sided=getattr(look, "HAIR_ONE_SIDED", False))
    parts, move = [], []
    for q in look.hair(H, m["P"], m["N"], m["mask"], hat=(hat["x"], cloth.normals(hat["x"], hat["F"])) if hat else None):
        q.data.materials.append(mat)
        x = rig.points(q)
        if hasattr(look, "hangs"):  # hair so long that it lies on the chest
            rig.weigh(q, ao, look.hangs(H, x, names), names)
        else:
            rig.fixed(q, ao, "head")
        parts.append(q)
        if q.name.startswith(("hair", "bun")):  # nothing on the scalp moves
            move.append({k: np.zeros_like(x) for k in D})
            continue
        per = q["per"]
        root = x.reshape(-1, per, 3)[:, :2].mean(1)
        move.append({k: np.repeat(face.carried(H, d, root), per, 0) for k, d in D.items()})
    hairs = rig.join(f"{who}-hair", parts)
    rig.expressions(hairs, {k: np.concatenate([q[k] for q in move]) for k in D})
    return hairs


def build(who, size=2048, fast=False):
    me, look, sheets_ = (importlib.import_module(m) for m in (f"hunters.{who}", f"hunters.{who}.body", f"hunters.{who}.sheets"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    H, B, sheets = sheets_.build(size)
    W, names = skel.weights()
    say("clothes painted")
    ao = rig.skeleton(who, B, {s: H.joint(f"{s}-eye") for s in "lr"})
    D = expressions(H, look)
    if hasattr(sheets_, "CALM"):  # under a mask only a part of the face moves
        D = {k: d * sheets_.CALM(H)[:, None] for k, d in D.items()}

    wear, masks = [], []
    for k, (o, ps, m) in sheets.items():
        o.name = o.data.name = f"{who}-{k}"
        o.data.materials.append(rig.material(f"{who}-{k}", m["color"], m["normal"], m["rough"], None if k == "skin" else m["metal"], skin=k == "skin"))
        rig.weigh(o, ao, rig.piece_weights(ps, names), names)
        (masks if k in getattr(sheets_, "MOVES", ()) else wear).append(o)

    # head with bare forearms, eyes, teeth and tongue
    body = getattr(H, "bare", None)  # the skin of a bare chest, which goes on under the neck
    o, use, m, _ = game.head(H, size, B, body=body, lash=hair.lashes(H)[0], **look.SKIN)
    o.data.materials.append(rig.material(f"{who}-head", m["color"], m["normal"], m["rough"], skin=True))
    hat = where.load(who, "hat")
    if hat:
        use = use[under_hat(o, hat, me.HAT_ROW)]
    if hasattr(sheets_, "COVER"):  # nobody sees what a mask hides
        use = use[rig.remove(o, np.nonzero(sheets_.COVER(H, rig.points(o)))[0].tolist())]
    if hasattr(sheets_, "TUCK"):
        o.data.vertices.foreach_set("co", sheets_.TUCK(H, rig.points(o)).astype(np.float32).ravel())
    rig.weigh(o, ao, W[use], names)
    if body:  # the edge of the head stays on the body, whatever the face does
        still = skinpaint.step(0.004, 0.040, body.line.query(rig.points(o))[0])[:, None]
        for d in D.values():
            d[use] *= still
    eye, relief = face.sheet(game.eye_texture(**look.EYES), **getattr(look, "TEETH", {}))
    wet = rig.material(f"{who}-eyes", eye, relief, rough=np.where(np.arange(eye.shape[1])[None] * 2 < eye.shape[1], 0.25, 0.45).repeat(eye.shape[0], 0).astype(np.float32), coat=getattr(look, "EYE_WET", 1.0))
    if hasattr(look, "EYE_WET"):  # less of the sky in them, so that dark eyes stay dark
        wet.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.15
    parts, move = [o], [{k: d[use] for k, d in D.items()}]
    for s in "lr":
        e = game.eyeball(H, s)
        e.data.materials.append(wet)
        rig.fixed(e, ao, "eye_" + s)
        parts.append(e)
        move.append({k: np.zeros((len(e.data.vertices), 3)) for k in D})
    t, tu = face.mouth(H)
    t.data.materials.append(wet)
    t.data.materials.append(o.data.materials[0])
    rig.fixed(t, ao, "head")
    parts.append(t)
    move.append({k: d[tu] for k, d in D.items()})
    for q in masks:  # cloth on the face moves with the skin under it
        parts.append(q)
        move.append({k: face.carried(H, d, rig.points(q)) for k, d in D.items()})
    head = rig.join(f"{who}-head", parts)
    rig.expressions(head, {k: np.concatenate([q[k] for q in move]) for k in D})

    hairs = hair_mesh(who, H, D, ao, names, look, m, hat)
    say("face, hair and expressions")

    every = [head, hairs, *wear]
    count = {q.name: sum(len(p.vertices) - 2 for p in q.data.polygons) for q in every}
    say("triangles", sum(count.values()), count)
    if not fast:
        flesh, cloth_ = [head, *(q for q in wear if q.name.endswith("-skin"))], [q for q in wear if not q.name.endswith("-skin")]
        for n, a in {**rig.occlusion(flesh, reach=0.10, floor=0.42), **rig.occlusion(cloth_, both=True)}.items():
            if n.endswith("-eyes"):  # teeth are only seen in an open mouth, and the bake sees it closed
                n2 = a.shape[1] // 2
                a[:, n2:] = np.where(np.arange(a.shape[0])[:, None] < 0.24 * a.shape[0], 0.40, 0.70)
            rig.add_occlusion(bpy.data.materials[n], a)
        say("occlusion")
    rig.lift(ao, every, -me.GROUND)
    rig.pose(ao, me.STAND)
    for s, k in me.CURL.items():
        rig.curl(ao, k, s)
    bpy.ops.wm.save_as_mainfile(filepath=where.out(who + ".blend"), compress=False)
    f = where.out(who + ".glb")
    rig.export(f, [ao, *every])
    rig.pack(f, fabrics={f"{who}-{k}": m["fabric"] for k, (_, _, m) in sheets.items() if "fabric" in m})
    for step in ("joints.py", "moves/idle.py", "folds.py"):
        subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), step), f], check=True)
    say("finished", f, f"{os.path.getsize(f) / 1e6:.1f} MB")


def only_hair(who, path, size=1024):
    """Give a finished model new hair, a beard for instance, and leave everything else as it is. Takes half a minute."""
    import graft
    me, look = (importlib.import_module(m) for m in (f"hunters.{who}", f"hunters.{who}.body"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    H = look.person()
    B = skel.relaxed(H)
    ao = rig.skeleton(who, B, {s: H.joint(f"{s}-eye") for s in "lr"})
    _, _, m, _ = game.head(H, size, B, lash=hair.lashes(H)[0], **look.SKIN)
    o = hair_mesh(who, H, expressions(H, look), ao, skel.weights()[1], look, m, where.load(who, "hat"))
    rig.lift(ao, [o], -me.GROUND)
    f = where.out(who + "-only-hair.glb")
    rig.export(f, [ao, o])
    rig.pack(f)
    graft.hair(path, f)
    os.remove(f)
    say("new hair in", path)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("who")
    p.add_argument("--size", type=int, default=2048)
    p.add_argument("--fast", action="store_true")
    p.add_argument("--clothes", action="store_true")
    p.add_argument("--hair", metavar="GLB", help="only make the hair again and put it into this finished model")
    p.add_argument("--drape")
    q = p.parse_args()
    if q.drape:
        drape(q.who, q.drape.split(","))
    elif q.hair:
        only_hair(q.who, q.hair)
    else:
        clothes(q.who, q.clothes)
        build(q.who, q.size, q.fast)
