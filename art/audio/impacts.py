"""What things sound like when they are hit.

Every material has a bullet hit (`shot`), a knife or mallet hit (`blow`) and, for materials that props are made of, a
`break`. The names match the materials in the game code. Hits on a living Prop add `hits/living` on top, so the
material is always heard and the squeak always means the same thing. The hits themselves are in `struck.py`.
"""
import numpy as np

from kit import dsp, modal
from kit.bank import sound
from kit.dsp import clock, curve, decay, fade, noise, place, seconds, tone
from kit.sources import foley, take
from struck import blow, broken, rubbery, shot, unit

XYLOPHONE = "Idiophones/Struck Idiophones/Xylophone/Hard Mallets/"


def real(name, speed=1.0, low=0, high=0):
    """A recorded knock, trimmed to its start and at full level."""
    x = foley(name)
    x = dsp.varispeed(x[max(dsp.onset(x, 0.12) - 40, 0):], speed)
    x = dsp.highpass(x, low) if low else x
    x = dsp.lowpass(x, high) if high else x
    return x / dsp.peak(x)


def kenney(kind, i, rng, speed=1.0, **filters):
    return real(f"impact-sounds/{kind}_{i % 5:03d}", speed * rng.uniform(0.95, 1.05), **filters)


def chips(rng, s, rate, low, high, grain=0.0015):
    """Small bits flying off, thick at first and then thinning out."""
    return unit(modal.grit(s, rng, rate, high, low, grain, np.exp(-clock(s) / (s * 0.3))))


def dust(rng, s, bright, dark):
    return unit(dsp.sweep_band(noise(s, rng), curve([(0, bright), (s, dark)], s, "exp"), 0.7) * decay(s, s * 0.9, 0.004))


def pieces(rng, s, count, make, spread=0.35, first=0.0, fall=0.55):
    """Many pieces landing: most at once, the rest straggling, each quieter than the last."""
    at = np.sort(first + rng.exponential(spread, count) * s * 0.6)
    return [(t, make(), (0.25 + 0.75 * rng.random()) * np.exp(-t / (s * fall))) for t in at if t < s * 0.9]


# --- Small made-up things, for steps, menus and moments. Nothing here is in a bullet hit. ---

def wood(rng, pitch, t60=0.07):
    """A hollow thock: a few dull tones in a box that keeps them for a moment."""
    x = modal.struck(pitch, np.array([1, 1.62, 2.41, 3.9, 5.7, 8.1]), 0.35, rng, t60=t60 * 1.9, damping=0.75, tilt=0.55, hit=0.0013, hit_gain=0.45, bright=5000)
    return unit(dsp.drive(unit(x), 1.5))


def brass(rng, pitch, t60=0.9, hard=0.0004):
    return modal.struck(pitch, modal.PLATE, max(0.35, t60 * 1.2), rng, t60=t60, damping=0.55, tilt=0.45, hit=hard, hit_gain=0.8, bright=14000)


def china(rng, pitch, t60=0.11):
    return modal.struck(pitch, np.array([1, 1.47, 2.09, 2.56, 3.39, 4.72]), 0.30, rng, t60=t60, damping=0.6, tilt=0.35, hit=0.0004, hit_gain=0.7, bright=13000)


def glass(rng, pitch, t60=0.25):
    return modal.struck(pitch, modal.SHELL[:6], 0.45, rng, t60=t60, damping=0.5, tilt=0.35, hit=0.0003, hit_gain=0.5, bright=16000)


def straw(rng, s=0.4):
    return unit(modal.grit(s, rng, 900, 10000, 2600, 0.0012, np.sin(np.pi * np.clip(clock(s) / s, 0, 1)) ** 0.7 * np.exp(-clock(s) / (s * 0.45))))


MATERIALS = {"wood": "Wood", "metal": "Metal and brass", "ceramic": "Ceramic", "glass": "Glass", "fabric": "Cloth and hay", "rubber": "Rubber", "stone": "Stone", "plaster": "Plaster wall", "water": "Water", "snow": "Snow", "ice": "Ice", "flesh": "A Hunter"}
BREAKS = ("wood", "metal", "ceramic", "glass", "fabric", "rubber", "snow", "ice")

for _m, _n in MATERIALS.items():
    sound(f"impacts/{_m}/shot", f"{_n}: hit by a bullet", group=_m, variants=5 if _m != "flesh" else 3, bus="impacts", loud=-15 if _m not in ("fabric", "plaster", "snow") else (-17 if _m == "snow" else -16), near=2.5, far=45, pitch=0.05, priority=5)(lambda rng, i, m=_m: shot(m, rng, i))
    sound(f"impacts/{_m}/blow", f"{_n}: hit by the knife or mallet", group=_m, variants=3, bus="impacts", loud=-16 if _m != "snow" else -19, near=2, far=28, pitch=0.05, priority=5)(lambda rng, i, m=_m: blow(m, rng, i))
    if _m in BREAKS:
        sound(f"impacts/{_m}/break", f"{_n}: coming apart", group=_m, variants=3, bus="impacts", loud=-13, near=3, far=50, pitch=0.04, priority=6)(lambda rng, i, m=_m: broken(m, rng, i))


# --- What the Hunter who fired is told ---

def xylophone(note, shift=0, longest=0.5):
    x = take("percussion", XYLOPHONE + note)
    x = dsp.semitones(x[max(dsp.onset(x, 0.1) - 30, 0):], shift)[:seconds(longest)]
    return fade(unit(x), 0, 0.06)


def tick(rng, bright=1.0):
    """The hitmarker: two tiny clicks, the second a little higher."""
    a = modal.struck(2600 * bright, np.array([1, 1.7, 2.6]), 0.04, rng, t60=0.012, damping=0.3, tilt=0.2, hit=0.0004, hit_gain=0.8, bright=15000)
    b = modal.struck(3500 * bright, np.array([1, 1.7, 2.6]), 0.04, rng, t60=0.012, damping=0.3, tilt=0.2, hit=0.0004, hit_gain=0.8, bright=15000)
    return place(0.07, (0, a, 0.8), (0.022, b, 1))


def squeak(rng, pitch, s=0.13, up=1.7):
    """A rubber toy squeezed fast: a reedy tone that jumps up and falls back."""
    t = clock(s)
    f = curve([(0, pitch * 0.75), (s * 0.35, pitch * up), (s * 0.7, pitch * up * 0.93), (s, pitch * 0.9)], s, "exp") * (1 + 0.012 * dsp.lowpass(noise(s, rng), 90, 1) * 10)
    x = tone(f) + 0.55 * tone(2 * f) + 0.40 * tone(3 * f) + 0.18 * tone(4 * f)
    x = dsp.bell(dsp.drive(x, 1.6), 2700, 5, 1.2) + dsp.bandpass(noise(s, rng), 2500, 9000) * 0.12
    return unit(x * np.sin(np.pi * np.clip(t / s, 0, 1)) ** 0.45)


@sound("hits/living", "You hit a living Prop", group="hits", say="A rubbery squeak and a bright wooden chime over the material, with a crisp tick.", variants=5, bus="hits", loud=-14, near=3, far=45, pitch=0.03, priority=9)
def _(rng, i):
    lead = i % 2 == 0  # The squeak and the chime take turns in front.
    note, shift = (("Xylo_Hard_C6_ff_01_far.wav", 2), ("Xylo_Hard_C6_ff_01_far.wav", 4), ("Xylo_Hard_G5_ff_01_far.wav", 2), ("Xylo_Hard_C6_ff_01_far.wav", 7), ("Xylo_Hard_C6_ff_01_far.wav", 0))[i]
    return place(0.55, (0, tick(rng), 0.60), (0.004, squeak(rng, rng.uniform(820, 1080), 0.12 + 0.02 * (i % 3), rng.uniform(1.5, 1.9)), 0.85 if lead else 0.45), (0.010, xylophone(note, shift), 0.45 if lead else 0.85))


@sound("hits/pop", "You popped a Prop", group="hits", say="The tick, a cork pop and a quick run up the xylophone.", variants=3, bus="hits", loud=-12, stereo=True, pitch=0.0, priority=10)
def _(rng, i):
    run = ((0, "Xylo_Hard_G5_ff_01_far.wav", 2), (0.065, "Xylo_Hard_C6_ff_01_far.wav", 2), (0.130, "Xylo_Hard_C6_ff_01_far.wav", (6, 9, 4)[i]), (0.195, "Xylo_Hard_G6_ff_01_far.wav", 7 - (i % 2) * 5))
    return place(0.95, (0, tick(rng, 0.9), 0.7), (0.004, cork(rng, 1.0), 0.9), *[(0.05 + at, xylophone(n, sh, 0.6), 0.55 + 0.12 * k) for k, (at, n, sh) in enumerate(run)])


@sound("hits/decoy", "You hit a decoy", group="hits", say="A hollow, silly bonk. You have been fooled.", variants=3, bus="hits", loud=-16, stereo=True, pitch=0.03, priority=8)
def _(rng, i):
    return place(0.45, (0, tick(rng, 0.62), 0.35), (0, wood(rng, rng.uniform(420, 500), 0.12), 0.8), (0.004, rubbery(rng, rng.uniform(300, 350), 0.3), 0.6))


@sound("hits/scenery", "You hit ordinary scenery", group="hits", say="A dry, low tock. Nobody home.", variants=3, bus="hits", loud=-21, stereo=True, pitch=0.03, priority=7)
def _(rng, i):
    return place(0.14, (0, wood(rng, rng.uniform(560, 640), 0.03), 1), (0, unit(modal.knock(0.0015, rng, 2500, 300)), 0.4))


def cork(rng, size=1.0):
    """The pop itself: a mouth-shaped rush of air. Bigger is lower."""
    s = 0.09 * size
    f = curve([(0, 330 / size), (0.018 * size, 520 / size), (s, 1050 / size)], s, "exp")
    return unit(tone(f) * decay(s, 0.075 * size, 0.0008) + 0.35 * dsp.bandpass(noise(s, rng), 900, 6000) * decay(s, 0.02, 0.0003))
