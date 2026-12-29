"""Boots, bodies and small things on snow and on ice, cut from recordings of real snow and real ice.

A step in snow is not a knock. The sole presses in for a tenth of a second while the snow under it packs together, which
is the crunch, and cold snow squeaks a little. Ice is the opposite: a hard, thin knock with a scrape, because the boot slips.
"""
import numpy as np

from impacts import china, kenney, unit
from kit import dsp
from kit.dsp import curve, decay, fade, place, seconds, tone
from kit.sources import take
from struck import CLODS, ICE_CHIPS, cut

# One boot in snow at a brisk walk, from where it touches to where it is still: file, from, to.
BOOTS = [("378056", a, b) for a, b in ((90.36, 90.66), (90.91, 91.20), (95.06, 95.38), (97.48, 97.76), (98.62, 98.95), (99.90, 100.24),
                                       (102.36, 102.66), (103.00, 103.28), (104.90, 105.18), (105.52, 105.82), (13.02, 13.38))]
# A block of packed snow that is pushed along: it squeaks.
SQUEAKS = "450862"
# Rubbing in snow, for slides, and a block of ice dragged over ice.
RUBBED = [(27.15, 28.10), (30.35, 31.45), (31.95, 32.75), (36.20, 37.15)]
DRAGGED = [(7.0, 8.4), (12.5, 13.4), (14.0, 15.0), (15.3, 17.0)]


def squeak(rng, i, s=0.16):
    """A short piece where the packed snow squeaks."""
    x = dsp.bandpass(take("freesound", SQUEAKS + ".flac"), 900, 6500)
    level = dsp.follow(x, 0.004, 0.05)
    spots = np.argsort(level[: len(x) - seconds(s + 0.1)][:: seconds(0.05)])[::-1]
    a = max(int(spots[(i * 3) % min(len(spots), 18)]) * seconds(0.05) - seconds(0.03), 0)
    n = seconds(s)
    return unit(x[a:a + n] * np.sin(np.pi * (np.arange(n) + 0.5) / n))


def boot(rng, i, speed=1.0):
    """The crunch of one step, with nothing of the step before or after it."""
    file, a, b = BOOTS[i % len(BOOTS)]
    x = dsp.highpass(take("freesound", file + ".flac")[seconds(a):seconds(b)], 70)
    return unit(fade(dsp.varispeed(x, speed * rng.uniform(0.95, 1.05)), 0.006, 0.09))


def press(rng, low=85, s=0.13):
    """The weight that goes into the snow: felt more than heard."""
    return tone(curve([(0, low * 1.25), (s, low * 0.65)], s, "exp")) * decay(s, s * 0.8, 0.012)


def snow_step(rng, i):
    deep = dsp.lowpass(boot(rng, i + 5, 0.72), 900)[:seconds(0.38)]
    return place(0.42, (0, boot(rng, i), 1), (0.012, fade(deep, 0, 0.16), 0.45), (0.015, press(rng), 0.16), (0.03, squeak(rng, i), 0.10))


def ice_step(rng, i):
    slip = seconds(rng.uniform(0.09, 0.13))
    drag = dsp.highpass(dragged(i), 700)
    a = int(rng.integers(0, len(drag) - slip))
    scrape = unit(drag[a:a + slip] * np.sin(np.pi * (np.arange(slip) + 0.5) / slip) ** 0.7)
    return place(0.42, (0, kenney("footstep_concrete", i, rng, 1.12), 0.62), (0, cut(ICE_CHIPS, i, rng.uniform(1.0, 1.15), low=500, lasts=0.10), 0.55), (0, china(rng, rng.uniform(1250, 1700), 0.05), 0.09),
                 (0.018, scrape, 0.30), (rng.uniform(0.055, 0.085), cut(ICE_CHIPS, i + 2, 1.3, low=1200, lasts=0.07), 0.22))


def dragged(i):
    a, b = DRAGGED[i % len(DRAGGED)]
    return dsp.highpass(take("freesound", "420634.flac"), 120)[seconds(a):seconds(b)]


def knock_in_snow(rng, pitch, i, low):
    """A thing that hops through snow: the lighter it is, the higher and the shorter its crunch."""
    size = np.clip(pitch / 420, 0.75, 2.2)
    x = boot(rng, i, 0.86 * size ** 0.62)
    x = fade(x[:seconds(0.30 / size ** 0.55)], 0.004, 0.05)
    parts = [(0, unit(x), 1), (0, dsp.lowpass(cut(CLODS, i, min(size, 1.5), lasts=0.10), 2600), 0.35)]
    return parts + ([(0, press(rng, 95, 0.18), low * 0.7)] if low else [])


def knock_on_ice(rng, pitch, i, low):
    from impacts import wood
    return [(0, wood(rng, pitch * 1.1, 0.04), 0.65), (0, cut(ICE_CHIPS, i, np.clip(pitch / 500, 0.9, 1.6), low=600, lasts=0.09), 0.6), (0, china(rng, pitch * 2.1, 0.04), 0.14)] + ([(0, press(rng, 110, 0.14), low)] if low else [])
