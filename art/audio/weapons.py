"""What flies and falls around a shot, and the two weapons that make none: the karambit and the mallet.

The shots are in guns.py, and what hands do with a gun is in handling.py.
"""
import numpy as np
from scipy import ndimage

from kit import dsp, modal
from kit.bank import sound
from kit.dsp import clock, curve, fade, noise, peak, place, seconds
from kit.sources import blade, foley, remembered, take
from struck import CLODS, TREADS, cut


# --- A shot that just missed ---

CRACKS = (2, 13, 9, 53)


@sound("weapons/near-miss", "A shot that just missed you", group="shared", variants=4, bus="weapons", loud=-17, near=1.5, far=9, pitch=0.05, priority=7)
def _(rng, i):
    """Real bullets going past a microphone 80 metres from the rifle. They outrun their own bang, which is cut off here:
    the game plays that one where the shooter stands. Then the air closing behind it, from a crossbow bolt."""
    x = take("field", f"12-oh_farm-spike_m4_556-BOB-jQ_7j9hZCGf9-{CRACKS[i]}.wav")
    begin = int(np.argmax(np.abs(x) > 0.2)) - seconds(0.001)
    x = fade(dsp.highpass(x[begin:begin + seconds(0.08)], 260), 0.0004, 0.05)
    air = blade(f"flyby/crossbow-bolt-pass-{1 + i % 3}")
    centre = int(np.argmax(dsp.follow(air, 0.002, 0.01)))
    air = dsp.highpass(dsp.varispeed(fade(air[max(centre - seconds(0.04), 0):centre + seconds(0.16)], 0.03, 0.1), 1.35 + 0.1 * i), 700)
    return dsp.drive(place(0.2, (0, x / peak(x), 1), (0.002, air / peak(air), 0.28)), 3)


# --- Cartridge cases landing ---

@remembered
def bounce(k):
    """One touch of a real brass case that fell on a hard floor and hopped until it lay still."""
    at = (0.186, 0.389, 0.524, 0.627, 0.719, 0.797, 0.838, 0.872, 0.903, 1.0)
    x = dsp.highpass(take("freesound", "412259.flac"), 300)[seconds(at[k]):seconds(at[k + 1]) - 40]
    return fade(x / peak(x), 0.0004, 0.02)


def hops(rng, count, first, shrink):
    """When each touch comes and how loud it is. Every hop is shorter and softer than the one before."""
    at, gap, level = 0.0, first * rng.uniform(0.85, 1.15), 1.0
    for _ in range(count):
        yield at, level
        at += gap
        gap *= shrink * rng.uniform(0.8, 1.15)
        level *= rng.uniform(0.45, 0.68)


def recorded(name, rng, low=100):
    x = dsp.highpass(foley(name) if "/" in name else take("fabric", f"BB_Retail Therapy Sample Pack/{name}.wav"), low)
    x = x[max(dsp.onset(x, 0.2) - 40, 0):][:seconds(0.3)]
    return fade(dsp.varispeed(x / peak(x), rng.uniform(0.94, 1.08)), 0.0004, 0.05)


# What the ground adds to the case itself.
UNDER = {"wood": ("impact-sounds/impactWood_light_00{}", 0.42), "metal": ("impact-sounds/impactMetal_light_00{}", 0.30), "soft": ("impact-sounds/impactSoft_medium_00{}", 0.8)}


def brass(rng, on):
    """Thin and bright on stone, shorter on wood, and almost nothing on a rug."""
    size, parts = rng.uniform(0.92, 1.10), []
    for k, (at, level) in enumerate(hops(rng, {"stone": 8, "wood": 6, "metal": 7, "soft": 2}[on], 0.19, 0.70)):
        x = dsp.varispeed(bounce(min(k + int(rng.integers(0, 2)), 8)), size * rng.uniform(0.96, 1.04))
        if on == "wood":
            x = dsp.lowpass(x, 9000, 1) * np.exp(-14 * np.arange(len(x)) / dsp.SR)
        if on == "soft":
            x = dsp.lowpass(x, 2200, 1) * np.exp(-45 * np.arange(len(x)) / dsp.SR) * 0.5
        parts.append((at, x, level))
        if on in UNDER:
            name, share = UNDER[on]
            parts.append((at, recorded(name.format(int(rng.integers(0, 5))), rng), level * share))
    return place(1.3, *parts)


def hull(rng, on):
    """A plastic tube with a brass foot: a hollow tick, and now and then the foot."""
    parts = []
    for k, (at, level) in enumerate(hops(rng, {"stone": 6, "wood": 5, "metal": 5, "soft": 2}[on], 0.17, 0.66)):
        x = dsp.varispeed(recorded(f"Plastic Thump {1 + int(rng.integers(0, 12))}", rng, 250), 1.5)
        parts.append((at, dsp.lowpass(x, 1500, 1) if on == "soft" else x, level))
        if k % 2 == 0 and on != "soft":
            parts.append((at + 0.001, dsp.varispeed(bounce(int(rng.integers(1, 4))), 0.8), level * 0.35))
        if on in UNDER:
            name, share = UNDER[on]
            parts.append((at, recorded(name.format(int(rng.integers(0, 5))), rng), level * share))
    return place(1.2, *parts)


def into_snow(rng, i, heavy):
    """A hot case drops into snow and is gone: one small crunch, without a single hop."""
    x = cut(TREADS, i, 1.55 if heavy else 1.85, low=300, lasts=0.12)
    return place(0.3, (0, x, 1), (0, cut(CLODS, i, 1.5 if heavy else 1.7, low=250, lasts=0.07), 0.6))


for _kind, _make, _title in (("brass", brass, "Brass case"), ("hull", hull, "Shotgun shell")):
    for _s, _on in (("stone", "stone"), ("wood", "wood"), ("metal", "metal"), ("soft", "a rug"), ("snow", "snow")):
        sound(f"weapons/cases/{_kind}-{_s}", f"{_title} on {_on}", group="shared", variants=5, bus="weapons", loud={"soft": -31, "snow": -33}.get(_s, -26), near=1.0, far=12, pitch=0.05,
              priority=2, window=0.05)(lambda rng, i, make=_make, s=_s: make(rng, s) if s != "snow" else into_snow(rng, i, make is hull))


# --- The karambit and the mallet ---

def cloth(rng, i, level=1.0):
    x = dsp.highpass(foley(f"rpg-audio/cloth{1 + i % 4}"), 260)
    return x / peak(x) * level


def real(name, low=0):
    """A recorded touch, trimmed to its start."""
    x = foley(name)
    x = x[max(dsp.onset(x, 0.12) - 40, 0):]
    x = dsp.highpass(x, low) if low else x
    return x / peak(x)


def metal(rng, pitch, s=0.12, ring=0.05, weight=0.6, sharp=1.0):
    """Steel meeting steel: a hard click, a short dull ring and the weight behind it."""
    plate = modal.struck(pitch, modal.PLATE, s, rng, t60=ring, damping=0.35, tilt=0.35, hit=0.0006, hit_gain=0.9 * sharp, bright=13000)
    body = modal.struck(pitch * 0.17, modal.BAR[:4], s, rng, t60=0.045, damping=0.5, tilt=0.6, hit=0.0015, hit_gain=0.5, bright=2500)
    return plate * 0.8 + body * weight


def swing(name, speed, top=9000, lands=0.10):
    """A real blade cutting the air. `lands` is when the blow arrives, which is where the air is loudest."""
    x = dsp.lowpass(dsp.varispeed(blade(name), speed), top)
    centre = int(np.argmax(ndimage.uniform_filter1d(np.abs(x), seconds(0.03))))
    x = place(lands + 0.24, (lands - centre / dsp.SR, x, 1))
    return fade(x / dsp.peak(x), lands * 0.7, 0.12)


@sound("weapons/karambit/draw", "Karambit, drawn", group="melee", variants=3, bus="weapons", loud=-20, near=1.2, far=14, pitch=0.03)
def _(rng, i):
    x = blade(f"shing/dagger-draw-fast-{1 + i}")
    x = x / dsp.peak(x)
    return place(0.75, (0, x[:seconds(0.7)], 1), (0, cloth(rng, i), 0.12))


@sound("weapons/karambit/swing", "Karambit, swing", group="melee", variants=4, bus="weapons", loud=-22, near=1.5, far=14, pitch=0.05)
def _(rng, i):
    x = swing(f"chop/dagger-swing-{1 + i}", 1.12)
    edge = modal.ring([3900, 6250, 8800], [1, 0.6, 0.4], [0.35, 0.25, 0.2], 0.3, rng, 0.01)
    return place(0.38, (0, x, 1), (0.10, edge, 0.02))


@sound("weapons/karambit/spin", "Karambit, spun on the finger", group="melee", variants=3, bus="weapons", loud=-25, near=1, far=8, pitch=0.04)
def _(rng, i):
    s, turns = 0.62, 4
    t = clock(s)
    rate = curve([(0, 5), (0.2, 8.5), (s, 5.5)], s)
    phase = np.cumsum(rate) / dsp.SR
    air = dsp.sweep_band(noise(s, rng), 1500 + 1500 * (0.5 + 0.5 * np.cos(2 * np.pi * phase)), 0.5) * (0.25 + 0.75 * (0.5 + 0.5 * np.cos(2 * np.pi * phase)) ** 2)
    ticks = [(float(t[min(int(np.argmax(phase >= k + 0.5)), len(t) - 1)]), metal(rng, 4200, 0.05, 0.03, 0.1), 0.35) for k in range(turns) if phase[-1] > k + 0.5]
    catch = metal(rng, 2900, 0.1, 0.06, 0.4)
    return place(0.72, (0, air / dsp.peak(air) * np.sin(np.pi * t / s) ** 0.5, 0.6), *ticks, (0.60, catch, 0.7), (0.60, cloth(rng, i)[:seconds(0.1)], 0.3))


@sound("weapons/karambit/catch", "Karambit, caught in the glove", group="melee", variants=3, bus="weapons", loud=-23, near=1, far=9, pitch=0.04)
def _(rng, i):
    hand = real("rpg-audio/handleSmallLeather")[:seconds(0.14)]
    return place(0.3, (0.004, metal(rng, 2700 + 220 * i, 0.12, 0.05, 0.5), 0.75), (0, cloth(rng, i)[:seconds(0.09)], 0.55), (0.012, hand, 0.45))


@sound("weapons/karambit/wipe", "Karambit, the blade drawn between two fingers", group="melee", variants=2, bus="weapons", loud=-29, near=0.8, far=6, pitch=0.04)
def _(rng, i):
    s = 0.36
    t = clock(s)
    drag = dsp.sweep_band(noise(s, rng), curve([(0, 2400), (0.22, 4200), (s, 6400)], s), 0.6) * curve([(0, 0), (0.06, 0.7), (0.26, 1), (0.32, 0.25), (s, 0)], s)
    leather = cloth(rng, i + 1)[:len(t)]
    edge = modal.ring([3900, 6250, 8800], [1, 0.6, 0.4], [0.3, 0.22, 0.18], 0.3, rng, 0.01)
    return place(0.62, (0, drag / dsp.peak(drag), 0.8), (0.02, leather, 0.45), (0.29, edge, 0.05))


@sound("weapons/mallet/swing", "Mallet, swing", group="melee", variants=4, bus="weapons", loud=-22, near=1.5, far=14, pitch=0.05)
def _(rng, i):
    return dsp.shelf(swing(f"chop/axe-swing-{1 + i}", 0.80, 4500, lands=0.20), 300, 4)


@sound("weapons/mallet/draw", "Mallet, picked up", group="melee", variants=2, bus="weapons", loud=-23, near=1.2, far=12, pitch=0.04)
def _(rng, i):
    tap = modal.struck(310, modal.BAR[:5], 0.2, rng, t60=0.08, hit=0.002, bright=4500)
    return place(0.45, (0, cloth(rng, i), 0.5), (0.20, tap, 0.8), (0.24, real("rpg-audio/handleSmallLeather"), 0.35))


@sound("weapons/mallet/spin", "Mallet, twirled", group="melee", variants=2, bus="weapons", loud=-25, near=1, far=8, pitch=0.04)
def _(rng, i):
    x = place(0.75, *[(0.16 * k, swing(f"chop/axe-swing-{1 + (i + k) % 5}", 1.0 + 0.06 * k, 3800), 0.6) for k in range(3)])
    slap = modal.struck(260, modal.BAR[:4], 0.12, rng, t60=0.05, hit=0.003, bright=2500)
    return place(0.8, (0, x, 1), (0.62, slap, 0.8), (0.62, cloth(rng, i)[:seconds(0.12)], 0.4))


@sound("weapons/mallet/thwack", "Mallet, struck into the glove", group="melee", variants=3, bus="weapons", loud=-19, near=1.2, far=16, pitch=0.04)
def _(rng, i):
    palm = real(f"impact-sounds/impactPunch_medium_00{i}")
    wood = modal.struck(235 + 14 * i, modal.BAR[:5], 0.25, rng, t60=0.07, damping=0.8, hit=0.0015, bright=3200)
    return place(0.4, (0, palm, 1), (0, wood, 0.6), (0.004, real("rpg-audio/handleSmallLeather")[:seconds(0.16)], 0.4), (0, cloth(rng, i)[:seconds(0.1)], 0.3))


@sound("weapons/mallet/creak", "Mallet, the head wrenched on its handle", group="melee", variants=3, bus="weapons", loud=-29, near=0.8, far=7, pitch=0.04)
def _(rng, i):
    s = 0.24
    rate = curve([(0, 40), (s * 0.6, 120 + 12 * i), (s, 55)], s)
    clicks = np.diff(np.floor(np.cumsum(rate) / dsp.SR), prepend=0) * (0.6 + 0.4 * rng.random(seconds(s)))
    wood = sum(dsp.resonate(clicks, f * rng.uniform(0.93, 1.07), 14) * g for f, g in ((420, 1), (930, 0.7), (1650, 0.4), (2700, 0.2)))
    wood = wood * np.sin(np.pi * clock(s) / s) ** 0.6
    return place(0.32, (0, wood / peak(wood), 0.8), (0, cloth(rng, i + 2)[:seconds(s)], 0.25))


@sound("weapons/mallet/catch", "Mallet, caught by the handle", group="melee", variants=3, bus="weapons", loud=-22, near=1, far=10, pitch=0.04)
def _(rng, i):
    hand = real(f"impact-sounds/impactSoft_medium_00{i}")
    wood = modal.struck(190 + 10 * i, modal.BAR[:4], 0.2, rng, t60=0.06, hit=0.002, bright=2600)
    return place(0.35, (0, hand, 0.9), (0.002, wood, 0.55), (0.008, real("rpg-audio/handleSmallLeather")[:seconds(0.14)], 0.5))
