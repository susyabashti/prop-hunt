"""What the moves are written with: where the eye is with each weapon, and short ways to say where a hand goes."""
from scipy.spatial.transform import Rotation

from roster.holds import FREE, HOLDS

OFFSCREEN = dict(at=(-150, -330, -200), palm=(.5, .8, -.2), fingers=(.1, .2, -1), angles=FREE["curled"])

VIEW = {
    "remington-870": dict(fov=50, eye=(165, 250, -410), turn=(174.0, -5, 2), elbows=dict(left=(-190, -380, -100), right=(400, -150, 60))),
    "mallet": dict(fov=50, eye=(250, 189, -313), turn=(153.1, 17.7, -17.3), elbows=dict(left=(-170, -380, -60), right=(270, -430, -40))),
    "karambit": dict(fov=50, eye=(-199, -123, 122), turn=(-75.8, 33.2, -162.2), elbows=dict(left=(-170, -380, -60), right=(260, -420, -60))),
    "glock-18": dict(fov=50, eye=(170, 230, -380), turn=(175.2, -4.5, 1), elbows=dict(left=(-170, -380, -60), right=(240, -360, 40))),
    "desert-eagle": dict(fov=50, eye=(170, 235, -400), turn=(175.2, -4.5, 1), elbows=dict(left=(-170, -380, -60), right=(240, -360, 40))),
    "mp5": dict(fov=50, eye=(215, 322, -425), turn=(175.0, -4.5, 6.0), elbows=dict(left=(-100, -400, -100), right=(330, -380, 50))),
    "ak-47": dict(fov=37.8, eye=(130.5, 278.7, -365), turn=(175.53, -6.746, 2.629), elbows=dict(left=(-105, -400, -110), right=(230, -300, 40))),
    "m4a1-s": dict(fov=50, eye=(158.1, 279.6, -389.5), turn=(171.6, -4.0, .6), elbows=dict(left=(-130, -400, -80), right=(230, -300, 50))),
    "radian-model-1": dict(fov=50, eye=(158.1, 279.8, -319), turn=(171.6, -4.0, .6), elbows=dict(left=(-130, -400, -80), right=(230, -300, 50))),
}


def on(hold, part, **k):
    return dict(hold=hold, on=part, **k)


# the fingers as they come off a magazine: loosened, not fanned out
LOOSENED = {f"{f}-finger-phalanx-{p}": (a, 0, 0) for f, bends in dict(index=(14, 22, 8), middle=(14, 34, 14), ring=(12, 38, 16), pinky=(20, 42, 20)).items()
            for p, a in zip(("proximal", "intermediate", "distal"), bends)}


def near(hold, part, *off, **k):
    """The open hand beside a hold (off: mm in the weapon's space), about to close or just let go."""
    return on(hold, part, off=off, fingers_like="open", **k)


def fetch(t, hold, part):
    """The keys with which a hand takes a part up at t. Until then the hand does not care where the part is: the old one may
    still be falling."""
    return [(t, on(hold, part, when=t)), (t + .004, on(hold, part))]


def gripped(clip, part="magazine"):
    """A reload in which the left hand brings the new magazine in its fist, not on its palm. Wherever its keys say "magazine", the hold for one that sits
    in the weapon, it takes the hold "bring" from the belt to the well, the first finger along the front. That finger gives way as the magazine goes in, then the
    others, and the palm drives it home in the hold "seat"."""
    left, home = clip["hands"]["left"], next((e[0] for e in clip.get("events", []) if e[1] == "magazine-in"), None)
    ours = lambda key: isinstance(key[1], dict) and key[1].get("hold") == part
    if home is None or not any(map(ours, left)):
        return clip
    pick = next(k[0] for k in left if ours(k))
    lifted = {"index-finger-phalanx-proximal": (-10, -8, 0), "index-finger-phalanx-intermediate": (8, 0, 0)}
    way = [*fetch(pick, "bring", part), (home - .115, on("bring", part)), (home - .080, on("bring", part, angles=lifted)), (home - .030, on("seat", part)), (home + .035, on("seat", part))]
    after = [(k[0], dict(k[1], hold="seat"), *k[2:]) if ours(k) else k for k in left if k[0] > home + .036]
    return dict(clip, hands=dict(clip["hands"], left=[*(k for k in left if k[0] < pick), *way, *after]))


def both(loaded, emptied, old_gone, name="reload", **parts):
    """The two reloads of a weapon. With a round in the chamber only the magazine changes. An empty weapon has to be made
    ready to fire as well: its old magazine shows no rounds until it is gone, and some parts start somewhere else."""
    return {name: loaded, name + "-empty": dict(emptied, empty=old_gone, parts={**emptied["parts"], **parts})}


TIMED = ("parts", "elbows", "hands")
ACTION = ("bolt", "charge", "slide", "safety", "hammer", "bolt-catch")  # what moves only to chamber a round


def retimed(clip, to, keep=lambda t: True):
    """The same clip with every moment t at to(t), without the keys that keep(t) turns down. The first key always stays."""
    def keys(rows):
        rows = [r for i, r in enumerate(rows) if i == 0 or keep(r[0])]
        return [(to(r[0]), *(dict(x, when=to(x["when"])) if isinstance(x, dict) and "when" in x else x for x in r[1:])) for r in rows]

    out = dict(clip, length=to(clip["length"]), weapon=keys(clip["weapon"]), events=[(to(e[0]), *e[1:]) for e in clip["events"] if keep(e[0])])
    out.update({group: {name: keys(rows) for name, rows in clip[group].items()} for group in TIMED if group in clip})
    if "falls" in clip:
        out["falls"] = {part: dict(f, at=to(f["at"]), until=to(f["until"])) for part, f in clip["falls"].items()}
    if "spare" in clip:
        out["spare"] = tuple(map(to, clip["spare"]))
    if "empty" in clip:
        out["empty"] = to(clip["empty"])
    return out


def brisk(clip, a, b, trip):
    """The same reload with a shorter way to the belt: what happens between a and b, while the old magazine is falling and the hand
    is out of sight, now takes `trip` seconds. The weapon is ready at the same moment as before, because the rest, which the player
    sees, takes that much longer. A bolt or a slide still runs home in its own time, which its sound was made for."""
    when = {e[1]: e[0] for e in clip["events"]}
    ready, home = when["ready"], when.get("bolt-home", when.get("slide-home"))
    run = [(home - RUN, home)] if home else []
    k = (ready - trip - RUN * len(run)) / (ready - (b - a) - RUN * len(run))
    marks, now = [(0, 0)], 0
    for start, end, takes in [(a, b, trip), *((*r, RUN) for r in run)]:
        now += (start - marks[-1][0]) * k
        marks += [(start, now), (end, now + takes)]
        now += takes
    marks.append((ready, ready))

    def to(t):
        for (t0, n0), (t1, n1) in zip(marks, marks[1:]):
            if t <= t1:
                return round(n0 + (t - t0) * (n1 - n0) / (t1 - t0), 4)
        return t

    return retimed(clip, to)


def jump(clip, a, b, by):
    """Leaves out what happens between a and b, and has the rest come later (or sooner) by so many seconds."""
    return retimed(clip, lambda t: t + by if t >= b else t, lambda t: t <= a or t >= b)


def go_on(clip, until, length, weapon, left, elbow=(), right=(), parts={}, events=()):
    """The clip up to a moment, and then something else."""
    old = retimed(clip, lambda t: t, lambda t: t <= until)
    grown = lambda group, more: {name: [*old[group].get(name, [(0, {})]), *more.get(name, ())] for name in {**old[group], **more}}
    out = dict(old, length=length, weapon=[*old["weapon"], *weapon], parts=grown("parts", parts), events=[*old["events"], *events],
               hands=grown("hands", dict(left=left, right=right)))
    # an elbow stays where it is until it is called for
    out["elbows"] = grown("elbows", dict(left=[(until, old["elbows"]["left"][-1][1]), *elbow] if old["elbows"]["left"][-1][0] < until else elbow))
    return out


RUN = .10  # seconds that a bolt or a slide takes from the catch to its slam, so that an eye and an ear can follow it


def runs(t, back):
    """The keys of a bolt or a slide that is let go at t and runs home, faster and faster. back: how far it stood open."""
    return [(t, back), (t + .015, back), (t + .06, {c: v * .62 for c, v in back.items()}), (t + RUN, dict.fromkeys(back, 0))]


def settled(t, k=1.0):
    """The weapon comes back into the shoulder at t, a little too far, and comes to rest. k: how hard."""
    return [(t, dict(x=4 * k, y=-7 * k, z=-5 * k, yaw=-k, pitch=-1.7 * k, roll=-2.4 * k)), (t + .14, dict(x=-k, y=1.9 * k, z=4.5 * k, yaw=.2 * k, pitch=.5 * k, roll=.7 * k)), (t + .42, REST)]


def chambered(clip, until, weapon, left, grab, k=1.0):
    """The same reload with a round in the chamber: nothing is cocked. After `until` the weapon and the hand go straight home,
    by way of these keys, and the hand closes at `grab`."""
    out = go_on(clip, until, grab + .42, [*weapon, *settled(grab, k)], [*left, (grab + .42, left[-1][1])], [(grab, dict(x=0, y=0, z=0))],
                [(grab, "safe"), (grab + .18, "grip")], events=[(grab, "grab"), (grab + .05, "shoulder", .6), (grab + .18, "ready")])
    return dict(out, parts={name: [(0, {})] if name in ACTION else rows for name, rows in clip["parts"].items()},
                events=sorted([e for e in out["events"] if not e[1].startswith(("bolt", "slide"))] + [e for e in clip["events"] if e[1] == "swap"], key=lambda e: e[0]))


def cocked(name):
    """The pose a weapon is in while its handle is pulled, and where the elbow goes. The hold was made for these."""
    held = HOLDS[name]["charge"]["held"]
    return {k: v for k, v in held.items() if k != "elbow"}, dict(zip("xyz", held["elbow"]))


def let_go(t, hold, part):
    """The keys with which a hand lets go of a part at t, so that it does not follow the part home."""
    return [(t, on(hold, part)), (t + .004, on(hold, part, when=t))]


REST = dict(x=0, y=0, z=0, yaw=0, pitch=0, roll=0)


def seen(name, pose, x, y, z):
    """A shift given as the player sees it (right, up, back, mm), as shifts of a part while the weapon is held in this pose."""
    turn = Rotation.from_euler("YXZ", [pose[k] for k in ("yaw", "pitch", "roll")], degrees=True) * Rotation.from_euler("YXZ", VIEW[name]["turn"], degrees=True).inv()
    return dict(zip("xyz", turn.inv().apply([x, y, z]).round(1).tolist()))
