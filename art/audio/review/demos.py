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


def breath_demos():
    """Running until nothing is left, walking, and calming down, with the same rules as in game/audio/breathing.cpp."""
    for who in ("man", "woman"):
        parts, t, k = [], 0.0, 0
        while t < 12:
            running = t < 6
            level = -7 if running else -13
            parts.append((t, "steps/stone", (k * 2 + k // 3) % 6, level - (1.2 if k % 2 else 0), -0.12 if k % 2 else 0.12))
            t, k = t + (0.29 if running else 0.52), k + 1
        effort, following, out, k = 0.0, 0.0, False, 0
        for frame in range(14 * 60):
            t = frame / 60
            left = max(0, 1 - t / 6) if t < 6 else min(1, max(0, t - 6) / 5)
            needs = 1 if 6 <= t < 8.5 else np.clip((0.6 - left) / 0.6, 0, 1)
            effort = max(needs, needs + (effort - needs) * np.exp(-1 / 60 / 1.6))
            following -= 1 / 60
            if following > 0 or effort < 0.06:
                continue
            following = 0.92 + (0.50 - 0.92) * effort
            parts.append((t, f"breath/{who}-{'out' if out else 'in'}", k // 2, -13 * (1 - effort), 0))
            out, k = not out, k + 1
        yield who, f"A {who} runs, then walks", [scene(14.5, *parts) * dsp.db(7)]
    yield "crouched", "Walking, then crouched", [scene(6.5, *[(0.52 * i, "steps/stone", (i * 2 + i // 3) % 6, 0, (-1) ** i * 0.12) for i in range(5)],
                                                      *[(2.7 + 0.72 * i, "steps/stone", (i * 2 + 1) % 6, -12, (-1) ** i * 0.12) for i in range(5)])]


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
