"""The whistles living Props cannot help making: one small set, the same on every map.

All six are a person whistling, taken from real recordings, so they belong together and nobody mistakes them for the
room. Hunters aim by them, so every one starts with a crisp edge, carries some bright breath, and is equally loud.
The match picks one by its place in this list.
"""
from kit.bank import sound
from kit.dsp import place
from kit.whistler import phrase, sing


def whistle(id, title, say):
    return sound(f"whistles/{id}", title, group="whistles", say=say, loud=-15.0, bus="whistle", near=3.0, far=110.0, falls=0.6, walls=0.6, pitch=0.045, priority=10, window=0.12)


@whistle("fweet-fweet", "Fweet-fweet!", "Two quick ones, the second a little higher.")
def _(rng, i):
    return place(0.60, (0, sing("whit", rng, 0.24, by=-1), 1), (0.29, sing("flick", rng, 0.24, by=3), 1))


@whistle("yoo-hoo", "Yoo-hoo", "High, then low, like calling over a garden wall.")
def _(rng, i):
    high = sing("soft", rng, 0.30, pitch=[(0, 1500), (0.05, 1740), (0.20, 1765), (0.30, 1700)])
    low = sing("warm", rng, 0.48, pitch=[(0, 1480), (0.05, 1400), (0.36, 1397), (0.48, 1330)])
    return place(0.84, (0, high, 1), (0.33, low, 1))


@whistle("fwip-hoo-fweeoo", "Fwip, hoo, fweeoo", "Three in a row. The last one goes up, over and down.")
def _(rng, i):
    return place(1.02, (0, sing("flick", rng, 0.17), 0.9), (0.24, sing("hoo", rng, 0.17), 0.9), (0.45, sing("over", rng, 0.56), 1))


@whistle("fweeoo-whit", "Fweeoo-whit?", "A long slide down and a flick up, like a question.")
def _(rng, i):
    fall = sing("down", rng, 0.52, pitch=[(0, 1650), (0.06, 1950), (0.14, 1960), (0.46, 1130), (0.52, 1100)])
    return place(0.84, (0, fall, 1), (0.56, sing("whit", rng, 0.25, by=1), 1))


@whistle("our-tune", "Our tune", "The start of the menu music, whistled by somebody who should be hiding.")
def _(rng, i):
    d, a, g, f = 1174.7, 1760.0, 1568.0, 1396.9
    return phrase([(0, 0.17, d, 0.85), (0.20, 0.36, a, 1), (0.56, 0.13, g, 0.85), (0.69, 0.13, f, 0.85), (0.82, 0.30, g, 0.95)], rng, air=1.1)


@whistle("over-here", "Over here!", "Three steps up, and the last one held with a wobble.")
def _(rng, i):
    return phrase([(0, 0.12, 1046.5, 0.9), (0.16, 0.12, 1396.9, 0.9), (0.32, 0.56, 1760.0, 1)], rng, air=1.2)
