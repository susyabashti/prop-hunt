"""What things sound like when a bullet, a knife or a mallet hits them, and when they come apart.

Everything here is cut from recordings of the real thing: an axe going into wood and the wood splitting, windows, bottles
and bowls breaking, a hammer on sheet metal, stones and dirt coming down. Bullets that glance off are real bullets that
went past a microphone. Only rubber keeps the boing that code makes, because a toy that is hit should be funny.

A bullet is faster than anything a hand can do. So the recordings are played a little faster, the hit is pushed until it is
as hard as a real one, and what flies off comes a few thousandths of a second later.
"""
import numpy as np

from kit import dsp, modal
from kit.dsp import clock, curve, db, decay, fade, place, seconds, tone
from kit.sources import foley, take

CHOPS = [("537435", 0.277, 0.20), ("537435", 0.694, 0.24), ("537435", 0.990, 0.22)]
SPLINTERS = [("537436", t, 0.12) for t in (0.125, 0.252, 0.428, 0.478, 0.745, 0.948, 1.310, 1.560, 1.728)]
CRACKS = [("400645", t, 0.42) for t in (2.38, 7.12, 9.27, 11.42, 15.21, 17.30)]
SHEET = [("340536", t, 0.70) for t in (3.90, 5.10, 7.59, 26.06, 6.52, 2.59, 14.80, 36.55)]          # Struck hard, the ones that ring longest.
TIN = [("627525", t, 0.60) for t in (3.09, 4.47, 6.06, 7.45, 9.87, 12.42, 13.96, 15.55)]            # Thin and rusty: it rattles.
WINDOWS = [("590126", 19.24, 0.34), ("88948", 0.0, 0.40), ("173585", 0.02, 0.34), ("173576", 2.30, 0.40)]
BOTTLES = [("502999", t, 0.45) for t in (0.81, 5.10, 9.87, 19.48)]
SHARDS = [("179258", t, 0.35) for t in (0.41, 1.99, 2.40)]
BOWLS = [("438328", 1.22, 0.90), ("438328", 3.16, 1.05)]
RUBBLE = [("569738", t, s) for t, s in ((0.14, 0.38), (0.36, 0.42), (0.78, 0.36), (1.13, 0.40), (1.33, 0.36), (1.91, 0.45))]
GLANCES = [("109958", t, s) for t, s in ((0.128, 0.19), (0.478, 0.20), (1.318, 0.16), (2.565, 0.28), (3.340, 0.20), (4.060, 0.20))]   # From the moment it passes.
SPLASHES = [("524524", t, 0.55) for t in (0.55, 4.33, 7.88, 10.73, 12.15)]


def unit(x):
    return x / (dsp.peak(x) + 1e-9)


def cut(kind, i, speed=1.0, low=0, high=0, lasts=0, hard=0.0):
    """One moment of a recording at full level, from the hit itself. `hard` pushes it, in dB."""
    file, at, length = kind[i % len(kind)]
    x = take("freesound", f"{file}.flac")
    n = seconds(at)
    n = max(n + dsp.onset(x[n:n + seconds(0.06)], 0.3) - 24, 0)
    x = dsp.varispeed(x[n:n + seconds(lasts * speed if lasts else length)], speed)
    x = dsp.highpass(x, low) if low else x
    x = dsp.lowpass(x, high) if high else x
    x = fade(x, 0.0005, min(0.06, len(x) / dsp.SR * 0.4))
    return unit(dsp.limit(unit(x) * db(hard), 0, 0.0003, 0.03)) if hard else unit(x)


def kenney(kind, i, speed=1.0, low=0, high=0):
    x = foley(f"impact-sounds/{kind}_{i % 5:03d}")
    x = dsp.varispeed(x[max(dsp.onset(x, 0.12) - 40, 0):], speed)
    x = dsp.highpass(x, low) if low else x
    return unit(dsp.lowpass(x, high) if high else x)


def rubbery(rng, pitch, s=0.22):
    """A wobbling boink: the note dips and springs back."""
    f = curve([(0, pitch * 0.7), (0.018, pitch * 1.5), (0.06, pitch), (s, pitch * 0.85)], s, "exp") * (1 + 0.05 * np.sin(2 * np.pi * 26 * clock(s)) * np.exp(-clock(s) / 0.07))
    return dsp.drive(tone(f) + 0.35 * tone(2 * f) + 0.12 * tone(3 * f), 1.5) * decay(s, 0.17, 0.001)


def shot(m, rng, i):
    fast = rng.uniform(1.10, 1.28)
    glance = lambda level: [(0.004, cut(GLANCES, i, rng.uniform(0.9, 1.08), low=700), level)]
    if m == "wood":
        return place(0.60, (0, cut(CHOPS, i, fast, hard=9), 1), (0, kenney("impactWood_medium", i, 1.1), 0.55), (0.007, cut(SPLINTERS, i * 2, 1.05, low=900), 0.40),
                     (rng.uniform(0.05, 0.09), cut(SPLINTERS, i * 2 + 1, 1.2, low=1500), 0.22), (0.03, cut(CRACKS, i, 1.1, low=500), 0.22))
    if m == "metal":
        return place(1.0, (0, cut(CHOPS, i, 1.7, low=1500, lasts=0.02, hard=6), 0.7), (0, kenney("impactMetal_light", i, 1.1), 0.8), (0, dsp.lift(cut(SHEET, i, fast), -36, 0.30, 0.02), 1), (0.002, cut(TIN, i, 1.15, low=250), 0.3), *(glance(0.42) if i % 5 in (1, 3) else []))
    if m == "ceramic":
        return place(0.75, (0, cut(BOTTLES, i, 0.94, hard=6, lasts=0.22), 0.8), (0, kenney("impactPlate_light", i, 1.2), 0.75), (0, cut(CHOPS, i, 1.5, low=1200, lasts=0.03), 0.35),
                     (rng.uniform(0.06, 0.12), cut(SHARDS, i, 0.86), 0.16), (0.012, cut(RUBBLE, i, 1.3, low=1500), 0.22))
    if m == "glass":
        return place(0.85, (0, cut(WINDOWS, i, rng.uniform(1.0, 1.12), hard=6), 1), (rng.uniform(0.10, 0.18), cut(SHARDS, i, 1.1), 0.18))
    if m == "fabric":
        return place(0.5, (0, cut([("185536", 0.165, 0.35)], 0, fast), 0.9), (0, kenney("impactPunch_medium", i, 1.15), 0.75), (0, kenney("impactSoft_medium", i, 1.1), 0.5))
    if m == "rubber":
        return place(0.4, (0, kenney("impactGeneric_light", i, 0.95), 0.6), (0.001, rubbery(rng, rng.uniform(240, 330)), 0.85))
    if m == "stone":
        return place(0.85, (0, cut(CHOPS, i, 1.55, low=600, lasts=0.05, hard=9), 1), (0, kenney("impactMining", i, 1.45, low=120), 0.75), (0.005, cut(RUBBLE, i, 1.15, low=500, hard=4), 0.55),
                     (rng.uniform(0.16, 0.24), cut(RUBBLE, i + 3, 1.3, low=1200), 0.16), *(glance(0.6) if i % 5 in (1, 4) else []))
    if m == "plaster":
        return place(0.65, (0, cut(CHOPS, i + 1, 1.2, high=4500, lasts=0.05, hard=6), 0.8), (0, kenney("impactSoft_medium", i, 1.3), 0.6), (0, kenney("impactGeneric_light", i), 0.6),
                     (0.008, cut(RUBBLE, i + 1, 0.92, high=6500, hard=3), 0.45), (rng.uniform(0.14, 0.2), cut(RUBBLE, i + 4, 1.0, high=6000), 0.14))
    if m == "water":
        return place(0.75, (0, cut(SPLASHES, i, 1.2, hard=6), 1), (0, unit(foley(f"opengameart/splash-{2 if i % 2 else 5}")), 0.55))
    if m == "flesh":
        return place(0.35, (0, kenney("impactPunch_heavy", i, 1.25), 1), (0, cut([("185536", 0.165, 0.30)], 0, fast), 0.6))
    raise KeyError(m)


def blow(m, rng, i):
    """A knife, a mallet, or a thing that falls: slower and deeper, and nothing flies off."""
    k = lambda kind, speed=1.0, **f: kenney(kind, i, speed * rng.uniform(0.95, 1.05), **f)
    if m == "wood":
        return place(0.55, (0, k("impactWood_heavy", 1.05), 1), (0, cut(CHOPS, i, 0.85, high=5000), 0.6), (0, k("impactPlank_medium", 1.1), 0.5))
    if m == "metal":
        return place(1.2, (0, cut(SHEET, i + 3, 0.80), 0.9), (0, k("impactMetal_heavy"), 0.7), (0, k("impactTin_medium"), 0.4))
    if m == "ceramic":
        return place(0.5, (0, k("impactPlate_medium", 1.1), 1), (0, k("impactPlate_light", 0.8), 0.6))
    if m == "glass":
        return place(0.7, (0, k("impactGlass_medium", 1.1), 1), (0, k("impactGlass_heavy"), 0.5))
    if m == "fabric":
        return place(0.55, (0, k("impactPunch_heavy", 1.05), 1), (0, k("impactSoft_heavy"), 0.8), (0, cut([("185536", 0.165, 0.5)], 0, 0.95), 0.4))
    if m == "rubber":
        return place(0.45, (0, k("impactSoft_medium", 0.9), 0.6), (0.001, rubbery(rng, rng.uniform(170, 220), 0.30), 1))
    if m == "stone":
        return place(0.5, (0, k("impactMining", 1.1), 1), (0, cut(CHOPS, i, 1.3, low=500, lasts=0.05), 0.35), (0.006, cut(RUBBLE, i, 1.1, low=400), 0.12))
    if m == "plaster":
        return place(0.5, (0, k("impactSoft_heavy", 1.2), 0.9), (0, k("impactGeneric_light", 0.85), 0.6), (0.01, cut(RUBBLE, i + 1, 0.95, high=5000), 0.18))
    if m == "water":
        return place(0.65, (0, unit(foley(f"opengameart/splash-{5 if i % 2 else 2}")), 1), (0, cut(SPLASHES, i, 0.9), 0.5))
    if m == "flesh":
        return place(0.4, (0, k("impactPunch_heavy"), 1), (0, k("impactSoft_medium"), 0.6))
    raise KeyError(m)


def broken(m, rng, i):
    """Coming apart: the crack, then the pieces that bounce and settle."""
    if m == "ceramic":
        return place(1.5, (0, cut(BOWLS, i, (1.0, 1.0, 1.12)[i % 3], hard=8), 1), (0, kenney("impactPlate_heavy", i), 0.8), (0.01, cut(BOTTLES, i, 0.85, hard=4), 0.5), (0.45, cut(SHARDS, i, 0.8), 0.14))
    if m == "glass":
        x = [("173576", 0.0, 1.65), ("173585", 0.02, 1.45), ("590126", 19.24, 0.85)][i % 3]
        return place(1.7, (0, cut([x], 0, hard=7), 1), (0, cut(WINDOWS, i + 1, 1.05, hard=6), 0.6), (rng.uniform(0.6, 0.8), cut(SHARDS, i), 0.14))
    if m == "wood":
        planks = [(rng.uniform(0.2, 0.75), kenney("impactPlank_medium" if n % 2 else "impactWood_light", i + n, rng.uniform(0.95, 1.4)), rng.uniform(0.16, 0.42)) for n in range(6)]
        return place(1.2, (0, cut(CHOPS, i, 0.85, hard=9), 1), (0, kenney("impactWood_heavy", i), 0.9), (0.012, cut([("537436", (0.42, 0.74, 0.94)[i % 3], 0.75)], 0, 0.95, hard=5), 0.55),
                     (0.04, cut(CRACKS, i, 0.9, hard=5), 0.55), *planks)
    if m == "metal":
        falls = [(rng.uniform(0.18, 0.85), cut(TIN if n % 2 else SHEET, i * 3 + n, rng.uniform(1.1, 1.6), low=300), rng.uniform(0.10, 0.28)) for n in range(6)]
        return place(1.8, (0, cut([("460697", 0.0, 1.5)], 0, (1.0, 1.12, 0.9)[i % 3], hard=5), 0.8), (0, cut(TIN, i, 0.85, hard=6), 0.8), (0.05, unit(foley(f"rpg-audio/metalPot{1 + i % 3}")), 0.45), *falls)
    if m == "fabric":
        return place(0.9, (0, kenney("impactPunch_heavy", i, 0.95), 1), (0, cut([("185536", 0.165, 0.80)], 0, 0.8), 0.8), (0.02, kenney("impactSoft_heavy", i, 0.9), 0.6), (0.04, unit(foley(f"rpg-audio/cloth{1 + i % 4}")), 0.45))
    if m == "rubber":
        s = 0.42
        f = curve([(0, 900), (0.06, 1250), (0.2, 760), (s, 420)], s, "exp") * (1 + 0.06 * np.sin(2 * np.pi * 22 * clock(s)))
        squeal = dsp.bandpass(dsp.drive(tone(f) + 0.4 * tone(2 * f), 3), 500, 5000) * np.clip((s - clock(s)) / 0.1, 0, 1)
        return place(0.8, (0, unit(modal.knock(0.002, rng, 9000, 200)), 1), (0, rubbery(rng, 200, 0.3), 0.8), (0.03, unit(squeal), 0.45))
    raise KeyError(m)
