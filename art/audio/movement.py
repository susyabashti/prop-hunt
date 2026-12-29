"""Steps, landings and the small noises of props on the move.

Hunters wear boots and sound like real people. Props sound like what they weigh: tiny ones patter, large ones thud and
rumble. Everything is made per surface: stone, wood, soft (rugs, grass and hay), metal, water,
snow and ice. The last two are in `snow.py`.
"""
import numpy as np

from impacts import brass, china, chips, kenney, real, straw, unit, wood
from kit import dsp, modal
from kit.bank import sound
from kit.dsp import clock, curve, decay, noise, place, tone
from kit.sources import foley
from snow import ice_step, knock_in_snow, knock_on_ice, snow_step
from struck import CLODS, cut

SURFACES = {"stone": "stone", "wood": "wood", "soft": "a rug or grass", "metal": "metal", "water": "a puddle", "snow": "snow", "ice": "ice"}


def leather(rng, i, level=1.0):
    x = dsp.highpass(foley(f"rpg-audio/{('handleSmallLeather', 'handleSmallLeather2', 'cloth1', 'cloth3')[i % 4]}"), 500)
    return unit(x[:dsp.seconds(0.22)]) * level


def heel(rng, surface, i):
    """One boot: the heel lands, then the sole rolls down."""
    roll = rng.uniform(0.055, 0.085)
    if surface == "stone":
        edge = unit(modal.knock(0.0010, rng, 7500, 900))
        sole = unit(dsp.bandpass(noise(0.07, rng), 1600, 6500) * decay(0.07, 0.05, 0.010))
        return place(0.30, (0, kenney("footstep_concrete", i, rng), 0.9), (0, edge, 0.40), (0, china(rng, rng.uniform(700, 900), 0.02), 0.16), (roll, sole, 0.20), (roll, kenney("footstep_concrete", i + 2, rng, 1.2), 0.35), (0.01, chips(rng, 0.10, 90, 2500, 9000), 0.06))
    if surface == "wood":
        return place(0.38, (0, kenney("footstep_wood", i, rng), 0.95), (0, wood(rng, rng.uniform(150, 200), 0.09), 0.45), (0, unit(modal.knock(0.0014, rng, 5000, 500)), 0.28), (roll, kenney("footstep_wood", i + 2, rng, 1.2), 0.38))
    if surface == "soft":
        return place(0.34, (0, kenney("footstep_carpet", i, rng), 1), (roll, kenney("footstep_carpet", i + 1, rng, 1.1), 0.4), (0.004, straw(rng, 0.18), 0.05))
    if surface == "metal":
        return place(0.55, (0, kenney("footstep_concrete", i, rng), 0.7), (0, brass(rng, rng.uniform(300, 420), 0.35, 0.001), 0.45), (roll, brass(rng, rng.uniform(430, 560), 0.22, 0.001), 0.16))
    if surface in ("snow", "ice"):
        return snow_step(rng, i) if surface == "snow" else ice_step(rng, i)
    s = 0.10
    drop = tone(curve([(0, 380), (0.02, 340), (s, 1050 * rng.uniform(0.85, 1.2))], s, "exp")) * decay(s, 0.09, 0.004)
    return place(0.45, (0, real(f"opengameart/splash-{2 if i % 2 else 5}", rng.uniform(1.25, 1.6)), 0.7), (0, kenney("footstep_concrete", i, rng, 0.95), 0.5), (rng.uniform(0.07, 0.13), drop, 0.22), (rng.uniform(0.16, 0.22), drop, 0.10))


for _s, _on in SURFACES.items():
    @sound(f"steps/{_s}", f"A Hunter's step on {_on}", group="steps", variants=6, bus="steps", loud=-23, near=1.8, far=26, pitch=0.05, priority=4, window=0.08)
    def _(rng, i, s=_s):
        return place(0.6, (0, heel(rng, s, i), 1), (0.03, leather(rng, i), 0.05))

    @sound(f"steps/land-{_s}", f"A Hunter lands on {_on}", group="steps", variants=3, bus="steps", loud=-18, near=2.2, far=32, pitch=0.04, priority=5)
    def _(rng, i, s=_s):
        weight = tone(curve([(0, 130), (0.12, 55)], 0.16, "exp")) * decay(0.16, 0.14, 0.002)
        if s == "snow":  # Both boots go in deep, and what they throw up comes down again.
            return place(0.85, (0, heel(rng, s, i), 1), (0.03, heel(rng, s, i + 3), 0.9), (0, cut(CLODS, i, 0.8), 0.75), (0, weight, 0.45), (0.16, cut(CLODS, i + 2, 1.2, low=700), 0.12), (0.03, leather(rng, i), 0.12))
        return place(0.75, (0, heel(rng, s, i), 1), (0.022, heel(rng, s, i + 3), 0.8), (0, weight, 0.7), (0.03, leather(rng, i), 0.18), (0.10, leather(rng, i + 1), 0.10))


@sound("steps/jump", "A Hunter jumps", group="steps", variants=3, bus="steps", loud=-26, near=1.6, far=18, pitch=0.05, priority=4)
def _(rng, i):
    push = unit(dsp.bandpass(noise(0.09, rng), 900, 4500) * decay(0.09, 0.07, 0.015))
    return place(0.4, (0, push, 0.35), (0.02, leather(rng, i), 0.8), (0.05, unit(foley(f"rpg-audio/cloth{2 + i % 3}")), 0.5))


# --- Props on the move ---

def knock_on(rng, surface, pitch, i, low):
    """Something wooden and hollow touching the ground. `low` is how much weight is behind it."""
    if surface == "stone":
        parts = [(0, wood(rng, pitch, 0.05), 0.8), (0, china(rng, pitch * 1.9, 0.02), 0.25), (0, kenney("impactGeneric_light", i, rng, 1.2), 0.4)]
    elif surface == "wood":
        parts = [(0, wood(rng, pitch * 0.85, 0.09), 1), (0, kenney("impactWood_light", i, rng, 1.1), 0.5)]
    elif surface == "soft":
        parts = [(0, kenney("footstep_carpet", i, rng, 1.2), 0.9), (0, dsp.lowpass(wood(rng, pitch * 0.8, 0.03), 900), 0.4)]
    elif surface == "metal":
        parts = [(0, wood(rng, pitch, 0.05), 0.6), (0, brass(rng, pitch * 1.4, 0.25, 0.0008), 0.45)]
    elif surface == "snow":
        return place(0.5, *knock_in_snow(rng, pitch, i, low))
    elif surface == "ice":
        return place(0.5, *knock_on_ice(rng, pitch, i, low))
    else:
        parts = [(0, real(f"opengameart/splash-{2 if i % 2 else 5}", rng.uniform(1.5, 1.9) - low * 0.6), 0.7), (0, wood(rng, pitch, 0.04), 0.45)]
    if low:
        parts.append((0, tone(curve([(0, 105), (0.10, 48)], 0.2, "exp")) * decay(0.2, 0.18, 0.002), low))
    return place(0.5, *parts)


def patter(rng, s, i):
    """Tiny feet that are not there: two or three quick taps for every stride."""
    n = 2 + (i % 3 == 0)
    return place(0.35, *[(k * rng.uniform(0.045, 0.060), knock_on(rng, s, rng.uniform(900, 1350), i + k, 0), rng.uniform(0.6, 1)) for k in range(n)])


def shuffle(rng, s, i):
    """A medium prop hops along: one knock, then its other edge."""
    return place(0.5, (0, knock_on(rng, s, rng.uniform(380, 520), i, 0.15), 1), (rng.uniform(0.07, 0.10), knock_on(rng, s, rng.uniform(480, 640), i + 1, 0), 0.5))


def rumble(rng, s, i):
    """A large prop: a heavy thud and the ground complaining about it."""
    n = 0.46
    if s == "snow":  # It ploughs through instead of knocking on something.
        from slides import drag
        plough = unit(drag(rng, n, "snow", 0.85)) * np.sin(np.pi * clock(n) / n) ** 0.8
        return place(0.8, (0, knock_on(rng, s, 210, i, 0.5), 1), (0.02, plough, 0.5), (rng.uniform(0.14, 0.19), knock_on(rng, s, 300, i + 1, 0.12), 0.6), (rng.uniform(0.28, 0.34), knock_on(rng, s, 380, i + 2, 0), 0.3))
    turns = 0.45 + 0.55 * np.abs(tone(rng.uniform(13, 18), n))
    shape = np.sin(np.pi * clock(n) / n) ** 0.8 * turns
    low = unit(dsp.bandpass(noise(n, rng, -4), 45, {"wood": 420, "metal": 700}.get(s, 260)) * shape)
    boards = unit(dsp.bandpass(noise(n, rng, -2), 260, {"soft": 700, "stone": 2200}.get(s, 1500)) * shape)  # So small speakers hear it too.
    return place(0.8, (0, knock_on(rng, s, rng.uniform(200, 260), i, 0.55), 1), (0, kenney("impactWood_heavy", i, rng, 1.0), 0.6), (0.0, low, 0.40), (0.01, boards, 0.26 if s != "soft" else 0.14),
                 (rng.uniform(0.13, 0.18), knock_on(rng, s, rng.uniform(270, 340), i + 1, 0.15), 0.6), (rng.uniform(0.27, 0.33), knock_on(rng, s, rng.uniform(330, 420), i + 2, 0), 0.28))


SIZES = {"tiny": ("A tiny Prop scurries", patter, -28, 16), "medium": ("A medium Prop hops", shuffle, -25, 22), "large": ("A large Prop lumbers", rumble, -21, 32)}
for _t, (_n, _make, _loud, _far) in SIZES.items():
    for _s, _on in SURFACES.items():
        @sound(f"props/{_t}/{_s}", f"{_n} on {_on}", group=_t, variants=5, bus="steps", loud=_loud, near=1.5, far=_far, pitch=0.06, priority=4, window=0.08)
        def _(rng, i, s=_s, make=_make):
            return make(rng, s, i)

    @sound(f"props/{_t}/land", f"{_n.split(' ')[0]} {_t} Prop lands", group=_t, variants=3, bus="steps", loud=_loud + 5, near=2, far=_far + 8, pitch=0.05, priority=5)
    def _(rng, i, t=_t):
        pitch, low = {"tiny": (820, 0.1), "medium": (340, 0.4), "large": (160, 1.1)}[t]
        return place(0.7, (0, knock_on(rng, "wood", pitch, i, low), 1), (rng.uniform(0.10, 0.13), knock_on(rng, "wood", pitch * 1.25, i + 1, 0), 0.32), (rng.uniform(0.19, 0.23), knock_on(rng, "wood", pitch * 1.35, i + 2, 0), 0.12))

    @sound(f"props/{_t}/land-snow", f"{_n.split(' ')[0]} {_t} Prop lands in snow", group=_t, variants=3, bus="steps", loud=_loud + 4, near=2, far=_far + 4, pitch=0.05, priority=5)
    def _(rng, i, t=_t):
        pitch, low, deep = {"tiny": (820, 0.1, 1.45), "medium": (420, 0.4, 1.05), "large": (260, 0.9, 0.75)}[t]
        return place(0.8, (0, knock_on(rng, "snow", pitch, i, low), 1), (0, cut(CLODS, i, deep), 0.8), (rng.uniform(0.12, 0.16), knock_on(rng, "snow", pitch * 1.4, i + 2, 0), 0.25))
