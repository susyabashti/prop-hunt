"""Short scenes for the listening page: sounds put together the way the game will."""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kit import bank, dsp  # noqa: E402


@lru_cache(maxsize=400)
def get(id, i=0):
    s = bank.SOUNDS[id]
    x = s.render(i % s.variants) * dsp.db(s.gain)
    x.setflags(write=False)
    return x


def pan(x, side):
    """side -1 is left, 1 is right."""
    if x.ndim == 2:
        return x
    a = (side + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1) * 1.19


def scene(length, *parts):
    """parts: (time, sound id, take, level in dB, side)."""
    return dsp.place(length, *[(at, pan(get(id, take), side), dsp.db(level)) for at, id, take, level, side in parts])


GUNS = {
    # Shots a minute, shots in the demo burst, and the moments of reloading an empty gun, in seconds. These are the
    # times in the weapon animations. game/audio/match_sounds.cpp has the same ones.
    "mp5": dict(rate=780, burst=12, reload=[(0.42, "bolt-back"), (0.75, "magazine-release"), (0.89, "magazine-out"), (1.79, "magazine-in"), (2.22, "bolt-home")]),
    "m4a1-s": dict(rate=600, burst=9, reload=[(0.40, "magazine-release"), (0.56, "magazine-out"), (1.52, "magazine-in"), (2.095, "bolt-home")]),
    "ak-47": dict(rate=600, burst=9, reload=[(0.40, "magazine-release"), (0.60, "magazine-out"), (1.44, "magazine-hook"), (1.60, "magazine-in"), (2.27, "bolt-back"), (2.34, "bolt-home")]),
    "remington-870": dict(rate=68, burst=3, reload=[(0.65 + 0.48 * k, "shell-in") for k in range(4)] + [(2.55, "pump-back"), (2.82, "pump-forward")]),
    "desert-eagle": dict(rate=230, burst=5, reload=[(0.20, "magazine-release"), (0.28, "magazine-out"), (1.14, "magazine-in"), (1.625, "slide-home")]),
}


def shots(g, count, start=0.0, tail="tail-open", tail_level=-1.0, cases="stone"):
    d, out, gap = GUNS[g], [], 60 / GUNS[g]["rate"]
    pump = g == "remington-870"
    for k in range(count):
        at = start + k * gap
        out.append((at, f"weapons/{g}/fire", k, 0, 0))
        if tail:
            out.append((at + 0.012, f"weapons/{g}/{tail}", k, tail_level - (4 if gap < 0.15 and k < count - 1 else 0), 0))
        if pump:
            out += [(at + 0.24, f"weapons/{g}/pump-back", k, 0, 0.05), (at + 0.53, f"weapons/{g}/pump-forward", k, 0, 0.05)]
        lands = at + (0.36 if pump else 0) + 0.55 + 0.05 * (k % 3)
        out.append((lands, f"weapons/cases/{'hull' if pump else 'brass'}-{cases}", k, 0 if k > count - 5 else -4, 0.35 + 0.3 * (k % 3) / 2))
    return out


def weapon_demos(g):
    d = GUNS[g]
    gap = 60 / d["rate"]
    n = d["burst"]
    lead = min(t for t, _ in d["reload"]) - 0.05
    reload_end = max(t for t, _ in d["reload"]) - lead + 0.5
    yield "shot", "One shot", [scene(2.2, *[(at, id, take + k, level, side) for at, id, take, level, side in shots(g, 1)]) for k in range(3)]
    yield "burst", "A few shots" if g in ("remington-870", "desert-eagle") else "Burst", [scene(n * gap + 2.0, *shots(g, n))]
    yield "reload", "Reload", [scene(reload_end + 0.2, *[(t - lead, f"weapons/{g}/{m}", k, 0, -0.12 if "magazine" in m else 0.08) for k, (t, m) in enumerate(d["reload"])])]
    yield "inside", "Indoors", [scene(3 * max(gap, 0.12) + 1.6, *shots(g, 3 if gap < 0.5 else 2, tail="tail-inside", tail_level=0, cases="wood"))]
    far = 5 if gap < 0.3 else 2
    yield "distant", "Across the map", [scene(far * gap + 1.7, *[(k * gap, f"weapons/{g}/distant", k, -10, 0.45) for k in range(far)])]


def melee_demos():
    k, m = "weapons/karambit/", "weapons/mallet/"
    yield "karambit", "Karambit", [("draw", "Draw", [scene(0.9, (0, k + "draw", i, 0, 0)) for i in range(3)]),
                                   ("swing", "Swings", [scene(1.7, *[(0.48 * i, k + "swing", i, 0, (-0.4, 0.4, -0.2)[i]) for i in range(3)])]),
                                   ("spin", "Spin", [scene(0.9, (0, k + "spin", i, 0, 0)) for i in range(3)])]
    yield "mallet", "Workshop mallet", [("draw", "Pick up", [scene(0.7, (0, m + "draw", i, 0, 0)) for i in range(2)]),
                                        ("swing", "Swings", [scene(2.4, *[(0.8 * i, m + "swing", i, 0, (-0.4, 0.4, -0.2)[i]) for i in range(3)])]),
                                        ("spin", "Twirl", [scene(0.9, (0, m + "spin", i, 0, 0)) for i in range(2)])]


# ------------------------------------------------------------ Moments: hits, steps, props, menus and places

MATERIALS = [("wood", "Wood"), ("metal", "Metal and brass"), ("ceramic", "Ceramic"), ("glass", "Glass"), ("stone", "Stone"), ("fabric", "Cloth and hay"),
             ("rubber", "Rubber"), ("plaster", "Plaster wall"), ("water", "Water"), ("flesh", "A Hunter")]
GROUND = [("stone", "Stone"), ("wood", "Wooden floor"), ("soft", "Grass or a rug"), ("metal", "Metal"), ("water", "A puddle")]


def one(id, level=0.0, takes=None):
    """Every take of one sound, on its own."""
    return [pan(get(id, i), 0) * dsp.db(level) for i in range(takes or bank.SOUNDS[id].variants)]


def hit_demos():
    """Three bullets, the knife, then the thing coming apart."""
    for id, name in MATERIALS:
        parts = [(0.0, f"impacts/{id}/shot", 0, 0, 0), (0.42, f"impacts/{id}/shot", 1, 0, 0), (0.62, f"impacts/{id}/shot", 2, 0, 0), (1.25, f"impacts/{id}/blow", 0, 0, 0)]
        if f"impacts/{id}/break" in bank.SOUNDS:
            parts.append((2.0, f"impacts/{id}/break", 0, 0, 0))
        yield id, name, [scene(3.6 if len(parts) > 4 else 2.2, *parts)]


def answer_demos():
    """What a Hunter hears back: the shot is under it, as it is in a match."""
    def shot(answer, material, count=3):
        return [scene(1.8, (0, "weapons/m4a1-s/fire", k, -7, 0), (0.03, f"impacts/{material}/shot", k, -6, 0), (0.05, answer, k, 0, 0)) for k in range(count)]
    yield "living", "A living Prop", shot("hits/living", "wood")
    yield "pop", "You popped a Prop", [scene(3.0, (0, "weapons/m4a1-s/fire", k, -7, 0), (0.05, "hits/pop", k, 0, 0), (0.05, "moments/prop-popped", k, -2, 0)) for k in range(3)]
    yield "decoy", "A decoy", [scene(2.6, (0, "weapons/m4a1-s/fire", k, -7, 0), (0.05, "hits/decoy", k, 0, 0), (0.05, "moments/decoy-popped", k, -1, 0)) for k in range(3)]
    yield "scenery", "Ordinary scenery", shot("hits/scenery", "wood")


def walk(kind, ground, count, gap, level):
    takes = bank.SOUNDS[f"{kind}/{ground}"].variants
    return scene(count * gap + 0.5, *[(k * gap + (0.012 if k % 3 == 1 else 0), f"{kind}/{ground}", (k * 2 + k // 3) % takes, level - (1.2 if k % 2 else 0), -0.12 if k % 2 else 0.12) for k in range(count)])


def step_demos():
    for id, name in GROUND:
        walking, running = walk("steps", id, 4, 0.50, 5), walk("steps", id, 7, 0.31, 8)
        yield id, name, [dsp.place(5.2, (0, walking, 1), (2.1, running, 1))]
    yield "jump", "Jump and land", [scene(1.6, (0, "steps/jump", i, 9, 0), (0.55, f"steps/land-{g}", i, 4, 0)) for i, g in enumerate(("stone", "wood", "soft"))]


def sliding(ground, k, lasts=0.87, before=6, level=6.0, slope=0.0):
    """A run, a slide and a few steps on. The scrape gets quieter and lower with the speed, as in the game."""
    from slides import HIP
    gap, down = 0.29, before * 0.29
    n = dsp.seconds(lasts)
    speed = np.interp(np.arange(n) / n, [0, 0.16, 1], [6.5, 7.1, 3.2 + slope])
    on = get(f"steps/slide-{ground}-on", k)
    at = np.cumsum(0.72 + 0.28 * speed / 7.1) % (len(on) - 1)
    scrape = np.interp(at, np.arange(len(on)), on) * speed / 7.1
    scrape[:dsp.seconds(HIP)] = 0
    scrape = np.concatenate([scrape, np.zeros(dsp.seconds(0.02))])
    a, b = dsp.seconds(HIP), dsp.seconds(0.1)
    scrape[a:a + b] *= np.linspace(0, 1, b)
    scrape[n - b:n] *= np.linspace(1, 0, b)
    steps = [(i * gap, f"steps/{ground}", (i * 2 + i // 3) % 6, -1.2 if i % 2 else 0, -0.12 if i % 2 else 0.12) for i in range(before)]
    up = down + lasts - 0.04
    steps += [(up + 0.42 + i * gap, f"steps/{ground}", (i * 2 + 1) % 6, -1.2 if i % 2 else 0, 0.12 if i % 2 else -0.12) for i in range(3)]
    x = scene(up + 1.7, (down, f"steps/slide-{ground}", k, 0, 0), (up, f"steps/slide-{ground}-up", k, 0, 0), *steps)
    return dsp.limit(dsp.place(len(x) / dsp.SR, (0, x, 1), (down, pan(scrape, 0), 1)) * dsp.db(level), -1)


def slide_demos():
    for id, name in GROUND:
        yield id, name, [sliding(id, k) for k in range(2)]
    yield "downhill", "Down a slope, on stone", [sliding("stone", 0, lasts=2.2, before=4, slope=3.4)]
    yield "alone", "Only the scrape, on stone", one("steps/slide-stone-on", 4)


def prop_demos():
    for size, name, count, gap, level in (("tiny", "Tiny: a teacup or a duck", 9, 0.17, 12), ("medium", "Medium: a crate or a chair", 6, 0.30, 9), ("large", "Large: a cart or a rowboat", 4, 0.52, 6)):
        yield size, name, [dsp.place(count * gap + 1.4, (0, walk(f"props/{size}", g, count, gap, level), 1), (count * gap + 0.25, pan(get(f"props/{size}/land", i), 0) * dsp.db(level), 1)) for i, g in enumerate(("stone", "wood", "soft"))]


def clock_demos():
    yield "whistle-soon", "Your whistle is coming", [scene(4.2, *[(k * 1.0, "moments/whistle-soon", k, 8, 0) for k in range(3)], (3.0, "whistles/yoo-hoo", 0, 0, 0))]
    n = bank.SOUNDS["moments/last-ten"].variants
    yield "last-ten", "The last ten seconds", [dsp.place(10.4, *[(k * 1.0, pitched(get("moments/last-ten", k % n), k * 0.5), dsp.db(5)) for k in range(10)])]
    yield "countdown", "Three, two, one", [scene(3.6, *[(k * 1.0, "interface/countdown", k, 0, 0) for k in range(3)])]


def pitched(x, semitones):
    ratio = 2 ** (semitones / 12)
    x = pan(x, 0)
    at = np.arange(int(len(x) / ratio)) * ratio
    return np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in range(2)], 1)


def place_demos():
    """The bed of each place with the things that live there, eight to twelve decibels louder than in a match."""
    up = 12
    around = {
        "plaza": [("places/fountain", 0, 0.0, -9, -0.5), ("places/bell", 0, 6.0, 0, 0.7)],
        "tavern": [("places/lantern", 0, 0.0, 0, 0.5), ("places/creak", 0, 3.0, 0, -0.6), ("places/creak", 2, 9.5, -2, 0.4)],
        "cellar": [("places/drip", k % 4, t, 0, s) for k, (t, s) in enumerate([(1.2, -0.4), (4.1, 0.5), (6.0, -0.4), (9.3, 0.1), (11.7, -0.4)])],
        "attic": [("places/gears", 0, 0.0, -4, 0.5), ("places/creak", 1, 4.0, 0, -0.5), ("places/spring-toy", 0, 9.0, 0, -0.3)],
        "harbor": [("places/gull", 0, 2.0, 0, 0.6), ("places/rigging", 0, 5.2, 0, -0.6), ("places/creak", 3, 8.0, 0, 0.3), ("places/gull", 1, 10.0, -2, -0.4)],
    }
    for id, things in around.items():
        length = 14.0
        parts = [(0.0, stretch(f"places/{id}", 0, length), dsp.db(up))]
        for name, take, at, level, side in things:
            x = stretch(name, at, length) if bank.SOUNDS[name].loop else get(name, take)
            parts.append((at, pan(x, side), dsp.db(up + level)))
        yield id, bank.SOUNDS[f"places/{id}"].title, bank.SOUNDS[f"places/{id}"].say, [fades(dsp.place(length, *parts)[:dsp.seconds(length)], 0.8, 1.5)]


def stretch(id, start, end):
    x = get(id)
    n = dsp.seconds(end - start)
    return np.concatenate([x] * (n // len(x) + 1))[:n]


def fades(x, into, out):
    x = np.array(x, dtype=float)
    a, b = dsp.seconds(into), dsp.seconds(out)
    x[:a] *= (np.sin(np.linspace(0, np.pi / 2, a)) ** 2)[:, None]
    x[-b:] *= (np.cos(np.linspace(0, np.pi / 2, b)) ** 2)[:, None]
    return x


# ------------------------------------------------------------ A whole match in 45 seconds, mixed the way the game will

def small_match():
    def cut(id, a, b, into=0.05, out=0.3):
        x = pan(get(id), 0)
        return fades(np.concatenate([x, x])[dsp.seconds(a):dsp.seconds(b)], into, out)

    world, music, front = [], [], []
    w = lambda at, id, take=0, level=0.0, side=0.0: world.append((at, pan(get(id, take), side), dsp.db(level)))
    f = lambda at, id, take=0, level=0.0, side=0.0: front.append((at, pan(get(id, take), side), dsp.db(level)))
    # The end of hiding: you are a Prop, finding a place and leaving a decoy.
    music.append((0.0, cut("music/hiding", 22, 32.3, 0.6, 0.5), 1))
    f(0.6, "moments/change", 0, 2)
    for k in range(6):
        f(1.5 + 0.30 * k, "props/medium/stone", k, 2, 0.1 * (-1) ** k)
    f(3.6, "moments/decoy-placed", 0, 3)
    for k in range(4):
        f(4.4 + 0.30 * k, "props/medium/stone", k + 1, 2, 0.1 * (-1) ** k)
    f(6.0, "moments/lock", 0, 3)
    # The hunt. Now you hear it as a Hunter.
    out = 8.0
    music += [(out, get("music/hunters-out"), 1), (out + 1.5, cut("music/hunt", 0, 17.0, 1.0, 1.0), 1)]
    for k in range(13):
        f(out + 1.8 + 0.32 * k, "steps/stone", (k * 2 + k // 3) % 6, 0, 0.12 * (-1) ** k)
    calls = out + 6.4
    for k, (name, side, level) in enumerate((("fweet-fweet", -0.7, -4), ("over-here", 0.55, -1), ("fweeoo-whit", -0.2, -7))):
        w(calls + 0.45 * k, f"whistles/{name}", 0, level, side)
    for k in range(5):
        f(calls + 1.9 + 0.32 * k, "steps/stone", (k * 2 + 1) % 6, 0, 0.12 * (-1) ** k)
    a = calls + 3.6
    for at, answer, burst in ((a, "scenery", 3), (a + 1.6, "decoy", 3), (a + 4.0, "living", 4), (a + 6.0, "living", 3), (a + 8.0, "living", 5)):
        for k in range(burst):
            t = at + 0.1 * k
            f(t, "weapons/m4a1-s/fire", k, -3)
            if k == burst - 1:
                f(t + 0.01, "weapons/m4a1-s/tail-open", k, -5)
            w(t + 0.03, "impacts/wood/shot" if answer != "living" else "impacts/ceramic/shot", k, -6, 0.1)
            f(t + 0.05, f"hits/{answer}", k, -2 if answer == "living" else 0)
        if answer == "decoy":
            w(at + 0.3, "moments/decoy-popped", 0, -2, 0.1)
    caught = a + 8.45
    f(caught, "hits/pop", 0, -1)
    w(caught, "moments/prop-popped", 0, -3, 0.15)
    for k in range(18):
        t = a + 4.5 + 0.30 * k
        if t < caught - 0.2:
            w(t, "props/medium/stone", k % 5, -3, 0.25 * np.sin(k * 0.7))
            f(t + 0.1, "steps/stone", (k * 2) % 6, 0, 0.12 * (-1) ** k)
    beat = np.ceil((a + 4.05 - (out + 1.5)) / 0.5) * 0.5 + out + 1.5  # The chase comes in on a beat of the hunt.
    music.append((beat, cut("music/chase", 0, caught + 1.2 - beat, 0.5, 1.4), 1))
    # The last nine seconds, and time runs out.
    last = np.ceil(caught + 2.4)
    music.append((last, cut("music/frenzy", 21, 32.84, 1.2, 0.4), 1))
    for k in range(9):
        f(last + k, "moments/last-ten", k % 2, 0)
    length = last + 11.84 + 0.2
    bed = dsp.place(length, (0, fades(stretch("places/plaza", 0, length), 1, 1.5), 1), (0, fades(pan(stretch("places/fountain", 0, length), -0.5), 1, 1.5), dsp.db(-10)))
    under = bed[:dsp.seconds(length)] + dsp.place(length, *music)[:dsp.seconds(length)]
    # Everything behind the whistles steps back while they sound.
    t = np.arange(len(under)) / dsp.SR
    under *= dsp.db(-5 * np.clip(np.minimum((t - calls + 0.3) / 0.3, (calls + 2.6 - t) / 0.8), 0, 1))[:, None]
    return under + dsp.place(length, *world, *front)[:dsp.seconds(length)]
