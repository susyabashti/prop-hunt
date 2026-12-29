"""A Hunter slides: out of a run, down on one hip, along the ground and up again.

Three sounds for every ground. The start holds the last stride, the boot and the shin touching the ground, the hip
landing after 0.30 seconds and the first scrape. `-on` is the scrape itself, a loop that lasts as long as the slide and that the game turns down with the speed.
`-up` is the Hunter getting back on their feet. The scrape is real cloth rubbed over real surfaces, cut into short
pieces that overlap, with real grit thrown in, so it never repeats a stroke.
"""
import numpy as np

from impacts import kenney, real, unit
from kit import dsp
from kit.bank import sound
from kit.dsp import curve, place, seconds
from kit.sources import foley, take
from movement import SURFACES, heel
from places import at, seamless, slow
from snow import DRAGGED, RUBBED
from struck import CLODS, ICE_CHIPS, RUBBLE, SPRAY, TREADS, cut

# Seconds from the last stride until boot, shin and hip are on the ground, as in the Hunters' animations.
# The hip's is in game/sim/slide.h too.
BOOT, SHIN, HIP = 0.15, 0.23, 0.30

# Long strokes without a gap: the recording, and from where to where in seconds.
SHOP, SAW = "BB_Retail Therapy Sample Pack/", "bb - Japanese Pull Saw (Oct 2021)/"
STROKES = {
    "cloth": [(SHOP + "Smooth Texture 1", 0.92, 2.43), (SHOP + "Scratchy Fabric 1", 1.92, 3.43), (SHOP + "Smooth Texture 2", 1.46, 2.48)],
    "coarse": [(SHOP + "Course Fabric 5", 0.06, 1.12), (SHOP + "Scratchy Fabric 2", 0.07, 0.54), (SHOP + "Course Fabric 3", 1.12, 1.52)],
    "hard": [(SHOP + "Smooth Texture 6", 0.44, 0.80), (SHOP + "Smooth Texture 7", 1.12, 1.50), (SHOP + "Smooth Texture 9", 0.27, 1.38)],
    "blade": [(SAW + "Scrape 01", 0.15, 1.30), (SAW + "Scrape 02", 0.25, 0.75)],
    "snow": [("94366.flac", a, b) for a, b in RUBBED],
    "ice": [("420634.flac", a, b) for a, b in DRAGGED],
}
STONES = ["75-cc0-breaking-falling-hit-sfx/bfh1_rock_falling_03", "75-cc0-breaking-falling-hit-sfx/bfh1_rock_falling_09", "80-CC0-RPG-SFX/stones_02", "80-CC0-RPG-SFX/stones_03"]
SPLASHES = [f"40-cc0-water-splash-slime-sfx/splash_{n:02d}" for n in (1, 5, 15)] + [f"100-cc0-sfx-2/sfx100v2_footstep_wet_{n:02d}" for n in (1, 2, 3)]


def stroke(kind, i):
    """One stroke without the hum of the room, and nearly as loud at its end as at its beginning."""
    name, a, b = STROKES[kind][i % len(STROKES[kind])]
    x = dsp.highpass(take("freesound", name) if name.endswith(".flac") else take("fabric", name + ".wav"), 180, 4)[seconds(a):seconds(b)]
    level = dsp.follow(x, 0.02, 0.09)
    return at(0, x / (level + level.max() * 0.05) ** 0.75)


def drag(rng, s, kind, speed=1.0):
    """Rubbing that goes on for `s` seconds, from short pieces of the strokes that overlap by half."""
    strokes = [dsp.varispeed(stroke(kind, i), speed * r) for i in range(len(STROKES[kind])) for r in (0.93, 1.06)]
    out, t = np.zeros(seconds(s + 0.4)), 0
    while t < seconds(s):
        n = seconds(rng.uniform(0.16, 0.30))
        x = strokes[rng.integers(len(strokes))]
        n = min(n, len(x))
        a = rng.integers(len(x) - n + 1)
        out[t:t + n] += x[a:a + n] * np.sin(np.pi * (np.arange(n) + 0.5) / n)
        t += n // 2
    return out[:seconds(s)]


def crumbs(rng, s, recordings, rate, length=0.04, speed=1.0):
    """Single small sounds cut out of recordings where something happens in them, thrown in at random."""
    out = np.zeros(seconds(s + 1))
    found = []
    for x in recordings:
        level = dsp.follow(x, 0.0005, 0.02)
        rises = np.where((level[480:] > 1.6 * level[:-480]) & (level[480:] > 0.06 * level.max()))[0]
        spots = rises[np.insert(np.diff(rises) > 240, 0, True)] if len(rises) else np.array([0])
        found.append((x / dsp.peak(x), spots))
    for t in np.cumsum(rng.exponential(1 / rate, int(s * rate * 2) + 8)):
        if t >= s:
            break
        x, spots = found[rng.integers(len(found))]
        n = seconds(length * rng.uniform(0.6, 1.6))
        grain = dsp.varispeed(x[spots[rng.integers(len(spots))]:][:n], speed * rng.uniform(0.85, 1.25))
        grain = grain * np.linspace(1, 0, len(grain)) ** 1.5 / (dsp.peak(grain) + 1e-9)
        i = seconds(t)
        out[i:i + len(grain)] += grain * min(rng.exponential(0.45), 1.6)
    return out[:seconds(s)]


def weight(rng, s, low, high, bumps):
    """A body on uneven ground: what is felt more than heard. The same strokes, much slower and so much deeper."""
    x = dsp.lowpass(dsp.highpass(drag(rng, s, "coarse", 0.42), low), high)
    x = x / (np.sqrt(np.mean(x ** 2)) + 1e-9) * 0.2
    return x * slow(rng, s, 1 / bumps, 0.25, 1.0) ** 1.4


def judder(rng, s, bumps, depth):
    """Nobody slides evenly: hip and heel skip over every edge in the ground."""
    fast = slow(rng, s, 1 / bumps, 0, 1) * 0.65 + slow(rng, s, 0.21, 0, 1) * 0.35
    return dsp.db(-depth * (1 - np.clip((fast - 0.2) / 0.6, 0, 1)))


def box(x, tones, q):
    """The ground rings along: boards or a metal floor."""
    return sum(dsp.resonate(x, f, q) * f ** -0.25 for f in tones)


def recorded(names):
    return [dsp.highpass(take("ground", n + ".ogg"), 150) for n in names]


def boot_in(i):
    return cut(TREADS, i, low=250)


def scrape(rng, surface, s):
    """Cloth, leather and gear on the ground at full speed."""
    skips = judder(rng, s, *{"stone": (17, 9), "wood": (21, 8), "soft": (9, 6), "metal": (19, 8), "water": (12, 6), "snow": (8, 5), "ice": (15, 5)}[surface])
    cloth, coarse = drag(rng, s, "cloth", 1.12) * skips ** 0.5, drag(rng, s, "coarse", 1.05) * skips ** 0.5
    hard = drag(rng, s, "hard", 1.0) * skips
    if surface == "stone":
        parts = [(-5, dsp.highpass(cloth, 700)), (-4, hard), (-9, coarse), (-8, dsp.highpass(crumbs(rng, s, recorded(STONES), 55), 900)), (-9, weight(rng, s, 70, 260, 13))]
    elif surface == "wood":
        boards = box(hard + 0.5 * coarse, [172, 268, 391, 560, 830], 5)
        knocks = crumbs(rng, s, [foley(f"impact-sounds/footstep_wood_{k:03d}") for k in range(5)], 13, 0.07, 0.95)
        parts = [(-6, dsp.lowpass(cloth, 7500)), (-3, boards), (-8, coarse), (-10, hard), (-10, knocks), (-10, weight(rng, s, 80, 240, 16))]
    elif surface == "soft":
        blades = crumbs(rng, s, [dsp.highpass(foley(f"impact-sounds/footstep_grass_{k:03d}"), 500) for k in range(5)], 48, 0.06)
        parts = [(-3, dsp.lowpass(coarse, 4200)), (-8, dsp.lowpass(cloth, 6000)), (-7, blades), (-9, weight(rng, s, 60, 210, 9))]
    elif surface == "metal":
        sheet = box(hard, [233, 412, 655, 1040, 1710, 2630], 9)
        rattle = crumbs(rng, s, [foley(f"impact-sounds/impactTin_medium_{k:03d}") for k in range(5)], 9, 0.09, 0.8)
        parts = [(-7, dsp.highpass(cloth, 600)), (-5, sheet), (-6, hard), (-14, dsp.lowpass(drag(rng, s, "blade", 0.8), 6500) * skips), (-13, rattle), (-10, weight(rng, s, 80, 300, 15))]
    elif surface == "snow":  # Snow is pushed ahead and packed underneath. It hisses, crunches and never rings.
        crunch = crumbs(rng, s, [boot_in(i) for i in range(5)], 26, 0.09, 0.95)
        parts = [(-3, drag(rng, s, "snow", 1.05) * skips ** 0.5), (-9, dsp.lowpass(drag(rng, s, "snow", 0.7), 1400)), (-7, crunch), (-15, dsp.lowpass(cloth, 5000)), (-9, weight(rng, s, 60, 200, 7))]
    elif surface == "ice":   # Fast, thin and nearly even, with chips flying.
        parts = [(-4, dsp.highpass(drag(rng, s, "ice", 1.15), 350) * skips ** 0.5), (-9, dsp.highpass(cloth, 900)), (-11, hard), (-13, crumbs(rng, s, [cut(ICE_CHIPS, i, low=700) for i in range(5)], 14, 0.06, 1.15)), (-11, weight(rng, s, 80, 260, 14))]
    else:
        spray = crumbs(rng, s, recorded(SPLASHES), 42, 0.13, 1.1)
        sheet = crumbs(rng, s, recorded(SPLASHES), 30, 0.30, 0.9)
        parts = [(-2, spray), (-10, sheet), (-7, dsp.lowpass(coarse, 2200)), (-10, dsp.lowpass(hard, 3000)), (-10, weight(rng, s, 70, 260, 11))]
    return sum(at(level, x) for level, x in parts)


def gear(rng, i, level=1.0):
    """Belt, pouches and what hangs on them."""
    belt = dsp.highpass(foley(f"rpg-audio/{('beltHandle1', 'beltHandle2', 'clothBelt')[i % 3]}"), 350)
    return unit(belt[:dsp.seconds(0.30)]) * level


def going_down(rng, surface, i):
    s = 1.10
    push = scrape(rng, surface, s)
    push = push / np.sqrt(np.mean(push ** 2)) * 0.13 * curve([(0, 0), (HIP - 0.02, 0), (HIP + 0.03, 1.25), (HIP + 0.14, 0.95), (HIP + 0.48, 0.38), (s, 0)], s)
    boot = dsp.highpass(scrape(rng, surface, 0.45), 450)  # Only a sole, so without the weight of the body.
    boot = boot / np.sqrt(np.mean(boot ** 2)) * 0.13 * curve([(0, 0), (0.03, 0.26), (SHIN - BOOT, 0.34), (HIP - BOOT, 0.50), (0.45, 0)], 0.45)
    drop = dsp.lowpass(cut([("185536", 0.165, 0.45)], 0, 0.8), 900)
    hip = {"soft": 0.75, "water": 0.7, "snow": 0.6}.get(surface, 1.0)
    parts = [(0, heel(rng, surface, i), 0.42), (0, push, 1), (BOOT, boot, 1), (0.03, unit(foley(f"rpg-audio/cloth{1 + i % 4}")), 0.18),
             (BOOT, heel(rng, surface, i + 1), 0.22), (SHIN, unit(kenney("impactSoft_medium", i, rng, 1.05)), 0.20),
             (HIP, unit(dsp.lowpass(kenney("impactPunch_heavy", i, rng, 0.9), 1500)), 0.62 * hip), (HIP, unit(kenney("impactSoft_heavy", i, rng, 0.95)), 0.40), (HIP, drop, 0.62 * hip),
             (HIP + 0.012, heel(rng, surface, i + 2), 0.38), (HIP + 0.015, gear(rng, i), 0.24), (HIP + 0.11, gear(rng, i + 1), 0.12)]
    if surface == "stone":
        parts += [(HIP + 0.02, cut(RUBBLE, i, 1.05, low=600), 0.13)]
    if surface == "water":
        parts += [(HIP - 0.01, real("opengameart/splash-5", rng.uniform(0.85, 1.0)), 0.75), (HIP + 0.05, real("opengameart/splash-2", rng.uniform(0.95, 1.1)), 0.45)]
    if surface == "snow":
        parts += [(HIP - 0.01, cut(CLODS, i, 0.78, hard=4), 0.85), (HIP + 0.10, cut(SPRAY, i, 1.0, low=400), 0.22)]
    if surface == "ice":
        parts += [(HIP, cut([("406079", 0.0, 0.3)], 0, 0.85, high=5000), 0.30), (HIP + 0.05, cut(ICE_CHIPS, i, 1.1, low=700), 0.16)]
    if surface == "wood":
        parts += [(HIP, kenney("impactPlank_medium", i, rng, 0.75), 0.34)]
    if surface == "metal":
        parts += [(HIP, unit(dsp.lowpass(kenney("impactPlate_heavy", i, rng, 0.7), 2600)), 0.34)]
    return place(s, *parts)


def getting_up(rng, surface, i):
    s = 0.55
    scuff = scrape(rng, surface, 0.22)
    scuff = scuff / np.sqrt(np.mean(scuff ** 2)) * 0.10 * curve([(0, 0.5), (0.06, 1), (0.22, 0)], 0.22)
    return place(s, (0, scuff, 1), (0.05, unit(foley(f"rpg-audio/cloth{1 + (i + 2) % 4}")), 0.30), (0.09, heel(rng, surface, i + 1), 0.55), (0.12, gear(rng, i + 2), 0.30), (0.27, heel(rng, surface, i + 4), 0.38))


for _s, _on in SURFACES.items():
    @sound(f"steps/slide-{_s}", f"A Hunter goes down into a slide on {_on}", group="slides", variants=3, bus="steps", loud=-17, near=2.2, far=34, pitch=0.04, priority=5)
    def _(rng, i, s=_s):
        return going_down(rng, s, i)

    @sound(f"steps/slide-{_s}-on", f"A Hunter slides along {_on}", group="slides", variants=2, bus="steps", loud=-23, near=2.0, far=30, pitch=0.03, priority=5, loop=True)
    def _(rng, i, s=_s):
        return seamless(scrape(rng, s, 3.4), 0.4)

    @sound(f"steps/slide-{_s}-up", f"A Hunter gets up from a slide on {_on}", group="slides", variants=3, bus="steps", loud=-25, near=1.8, far=24, pitch=0.05, priority=4)
    def _(rng, i, s=_s):
        return getting_up(rng, s, i)
