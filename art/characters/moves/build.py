"""Make every movement of a Hunter: python moves/build.py <model.glb> <folder with the weapons> <moves.glb>"""
import copy
import os
import sys

import numpy as np

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import air
import arms
import clear
import crouch
import gait
import gltf
import joins
import joints
import show
import slide
import stand
from body import FINGERS, Body, to_quat
from hands import Hold
from where import hunter

TRUNK = ["spine_01", "spine_02", "spine_03", "neck_01", "head"]
ARM = {s: [f"{n}_{s}" for n in ("clavicle", "upperarm", "lowerarm", "hand", *(f"{f}_0{i}" for f in (*FINGERS, "thumb") for i in (1, 2, 3)))] for s in "lr"}
LEGS = ["pelvis"] + [f"{n}_{s}" for s in "lr" for n in ("thigh", "calf", "foot", "ball")]
HELPERS = joints.NAMES
WHOLE = LEGS + TRUNK + [n for s in "lr" for n in ARM[s][:4]]


def main(model, weapons, out, *only):
    """only: clips to make, all if there are none. "show" makes the clips of show.py instead, for all weapons or for those named after it."""
    b = Body(model)
    nodes = [{k: v for k, v in n.items() if k in ("name", "translation", "rotation", "children")} for n in b.g["nodes"] if "mesh" not in n]
    # Meshes stay in the model's own file.
    old = [i for i, n in enumerate(b.g["nodes"]) if "mesh" not in n]
    new = {i: k for k, i in enumerate(old)}
    for n in nodes:
        n["children"] = [new[c] for c in n.get("children", []) if c in new]
        if not n["children"]:
            del n["children"]
    node = {n["name"]: i for i, n in enumerate(nodes)}
    nodes.append(dict(name="weapon"))
    node["weapon"] = len(nodes) - 1
    nodes[node["hand_r"]].setdefault("children", []).append(node["weapon"])
    nodes[node["weapon"]]["children"] = [len(nodes) + i for i in range(3)]
    for part in ("feed", "action", "spare"):  # Of the weapon: art/weapons/carried.py.
        node[part] = len(nodes)
        nodes.append(dict(name=part))
    root = new[b.g["scenes"][0]["nodes"][0]]
    w = gltf.Writer(nodes, [root], nodes[root]["name"] + "-moves")

    wanted = lambda name: not only or any(name.startswith(o) for o in only)

    def add(name, poses, info, bones, moves=False, gear=None):
        """gear: turns and places of the weapon's own parts, one for each pose."""
        if not wanted(name):
            return
        put(name, tracks_of(poses, info, bones, moves, gear), info)

    def tracks_of(poses, info, bones, moves=False, gear=None):
        tracks = b.tracks(poses, bones, info["length"], moves)
        for part, seen in (gear or {}).items():
            q, v = np.array([to_quat(R) for R, _ in seen]), np.array([p for _, p in seen])
            if np.abs(v).max() > 1e-4 or np.abs(q[:, :3]).max() > 1e-4:
                t = np.linspace(0, info["length"], len(poses))
                tracks[part, "rotation"], tracks[part, "translation"] = (t, q), (t, v)
        return tracks

    def put(name, tracks, info):
        w.clip(name, {(node[n], p): v for (n, p), v in tracks.items()}, info)

    who = nodes[root]["name"]
    if only and only[0] == "show":
        guns, only = only[1:] or tuple(arms.KINDS), ()
        add("idle", *stand.idle(b, who), WHOLE + ["eye_l", "eye_r"] + ARM["l"][4:] + ARM["r"][4:] + HELPERS, True)
        for gun in guns:
            kind = arms.KINDS[gun]
            g = arms.Weapon(b, Hold(f"{weapons}/{gun}.glb"), kind, lambda arms=False: stand.stand(b, arms=arms), f"{weapons}/carried/{gun}.glb")
            poses, info = stand.idle(b, who)
            bones = WHOLE + ["eye_l", "eye_r"] + ARM["l"][4:] + ARM["r"][4:] + HELPERS
            ways = hunter(who).WAYS
            if kind == "long":
                poses = show.together(b, poses, g.idle(ways, stand.SECONDS, g.across)[0])
            else:
                poses = [g.beside(P, *ways["beside"]) if "beside" in ways else g.in_hand(P) for P in poses]
            add(f"idle-{gun}", poses, info, bones, True)
            first = poses[0]
            add(f"picked-{gun}", *show.picked(b, who, lambda: copy.deepcopy(first)), bones, True)
            for name in show.HABITS:
                add(f"{name}-{gun}", *show.habit(b, who, name, g), bones, True)
        return w.save(out)
    everything = WHOLE + ["eye_l", "eye_r"] + ARM["l"][4:] + ARM["r"][4:]
    add("idle", *stand.idle(b, who), everything, True)
    n = stand.READY_SECONDS
    add("stand", [stand.stance(b, arms=True, t=t) for t in np.linspace(0, n, 57)], dict(length=n), everything, True)
    for style in gait.STYLES:
        for way in gait.WAYS if style != "sprint" else ["forward"]:
            poses, info = gait.stride(b, style, way)
            add(style if style == "sprint" else f"{style}-{way}", poses, info, WHOLE + ARM["l"][4:] + ARM["r"][4:], True)
    for name in ("jump", "reach", "fall", "land"):
        add(name, *getattr(air, name)(b), WHOLE + ARM["l"][4:] + ARM["r"][4:], True)
    for name, poses, info in (*crouch.clips(b), *slide.clips(b)):
        add(name, poses, info, WHOLE + ARM["l"][4:] + ARM["r"][4:], True)
    both = TRUNK + ARM["l"] + ARM["r"]
    right = ["hand_r", *ARM["r"][4:]]
    still = lambda p: [p, p]
    times = lambda seconds, fps=30: np.linspace(0, seconds, max(2, round(seconds * fps) + 1))
    over = lambda f, seconds, fps=30: [f(t) for t in times(seconds, fps)]
    calm = {arms: stand.stance(b, arms=arms) for arms in (False, True)}
    quiet = lambda arms=False: copy.deepcopy(calm[arms])
    n = 1.6
    add("dazzled", over(lambda t: arms.dazzled(b, quiet, t, n), n, 15), dict(length=n), TRUNK + ARM["l"])
    for gun, kind in arms.KINDS.items():
        if only and not any(gun in o for o in only):
            continue
        g = arms.Weapon(b, Hold(f"{weapons}/{gun}.glb"), kind, quiet, f"{weapons}/carried/{gun}.glb")
        blow = g.h.clips["fire"][1]
        if kind in ("knife", "mallet"):
            add(f"ready-{gun}", still(g.melee()), dict(length=1.0), both)
            add(f"swing-{gun}", g.blow(times(blow["length"], 60)), dict(length=blow["length"], events=blow["events"]), both)
            if kind == "knife":
                add(f"swing-2-{gun}", g.blow(times(blow["length"], 60), True), dict(length=blow["length"], events=blow["events"]), both)
            add(f"grip-{gun}", still(g.in_hand(quiet(True))), dict(length=1.0), right)
            continue
        print(gun, "chest", g.blade, "hand back", round(g.slip, 3))
        add(f"ready-{gun}", still(g.ready()), dict(length=1.0), both)
        add(f"carry-{gun}", [g.carry(p) for p in np.linspace(0, 1, 21)], dict(length=1.0), both)
        add(f"kneel-{gun}", still(g.crouched()), dict(length=1.0), both)
        add(f"creep-{gun}", [g.crouched(p) for p in np.linspace(0, 1, 21)], dict(length=1.0), both)
        if wanted(f"slide-{gun}"):
            g.beside_gear(slide.DOWN)
        add(f"slide-{gun}", over(g.slide, slide.DOWN, 60), dict(length=slide.DOWN), ARM["r"])
        if kind == "long":
            add(f"low-{gun}", *g.idle(hunter(who).WAYS, stand.SECONDS), ARM["l"] + ARM["r"])
            add(f"sprint-{gun}", [g.sprint(p) for p in np.linspace(0, 1, 21)], dict(length=1.0), both)
            add(f"raised-{gun}", clear.apart(b, [g.raised(p) for p in np.linspace(0, 1, 21)], "l"), dict(length=1.0), both)
        else:
            add(f"grip-{gun}", still(g.in_hand(quiet(True))), dict(length=1.0), right)
        for p in (-80, -40, 0, 40, 80):
            add(f"aim-{gun}" + (f"{'-up' if p > 0 else '-down'}-{abs(p)}" if p else ""), still(g.aim(p)), dict(length=1.0, pitch=p), both)
        if wanted(f"fire-{gun}"):
            poses, gear = g.mended("fire", times(blow["length"], 60), over(g.fire, blow["length"], 60), shoulder=True)
            add(f"fire-{gun}", poses, dict(length=blow["length"], events=blow["events"]), both, gear=gear)
        ready = next(e["time"] for e in g.h.clips["draw"][1]["events"] if e["name"] == "ready")
        if wanted(f"draw-{gun}"):
            add(f"draw-{gun}", g.mended("draw", times(ready), over(lambda t: g.draw(t, ready), ready))[0], dict(length=ready), both)
        shells = "reload-start" in g.h.clips
        made = {}
        for clip, (_, x) in sorted(g.h.clips.items(), key=lambda c: c[0].endswith(("-start", "-end"))):  # Those go on from the others.
            if clip.startswith("reload") and wanted(f"{clip}-{gun}"):
                poses, gear = g.mended(clip, times(x["length"], 60), over(lambda t: g.reload(clip, t), x["length"], 60), reload=True)
                info = dict(length=x["length"], events=x["events"])
                made[clip] = tracks_of(poses, info, both, gear=gear), info
        for one in ("reload", *arms.FAST):
            three = [f"{one}{part}" for part in ("-start", "", "-end")]
            if shells and all(clip in made for clip in three):
                together = joins.joined(*(made[clip][0] for clip in three), [made[clip][1]["length"] for clip in three])
                made.update({clip: (tracks, made[clip][1]) for clip, tracks in zip(three, together)})
        for clip, (tracks, info) in made.items():
            put(f"{clip}-{gun}", tracks, info)
    w.save(out)


if __name__ == "__main__":
    main(*sys.argv[1:])
