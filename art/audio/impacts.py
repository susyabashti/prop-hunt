"""What things sound like when they are hit.

Every material has a bullet hit (`shot`), a knife or mallet hit (`blow`) and, for materials that props are made of, a
`break`. The names match the materials in the game code. Hits on a living Prop add `hits/living` on top, so the
material is always heard and the squeak always means the same thing.
"""
import numpy as np

from kit import dsp, modal
from kit.bank import sound
from kit.dsp import clock, curve, decay, fade, noise, place, seconds, tone
from kit.sources import foley, take
from weapons import onset

XYLOPHONE = "Idiophones/Struck Idiophones/Xylophone/Hard Mallets/"


def real(name, speed=1.0, low=0, high=0):
    """A recorded knock, trimmed to its start and at full level."""
    x = foley(name)
    x = dsp.varispeed(x[max(onset(x, 0.12) - 40, 0):], speed)
    x = dsp.highpass(x, low) if low else x
    x = dsp.lowpass(x, high) if high else x
    return x / dsp.peak(x)


def kenney(kind, i, rng, speed=1.0, **filters):
    return real(f"impact-sounds/{kind}_{i % 5:03d}", speed * rng.uniform(0.95, 1.05), **filters)


def unit(x):
    return x / (dsp.peak(x) + 1e-9)


def chips(rng, s, rate, low, high, grain=0.0015):
    """Small bits flying off, thick at first and then thinning out."""
    return unit(modal.grit(s, rng, rate, high, low, grain, np.exp(-clock(s) / (s * 0.3))))


def dust(rng, s, bright, dark):
    return unit(dsp.sweep_band(noise(s, rng), curve([(0, bright), (s, dark)], s, "exp"), 0.7) * decay(s, s * 0.9, 0.004))


def pieces(rng, s, count, make, spread=0.35, first=0.0, fall=0.55):
    """Many pieces landing: most at once, the rest straggling, each quieter than the last."""
    at = np.sort(first + rng.exponential(spread, count) * s * 0.6)
    return [(t, make(), (0.25 + 0.75 * rng.random()) * np.exp(-t / (s * fall))) for t in at if t < s * 0.9]


# --- Pieces, one for each material ---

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


def rubbery(rng, pitch, s=0.22):
    """A wobbling boink: the note dips and springs back."""
    f = curve([(0, pitch * 0.7), (0.018, pitch * 1.5), (0.06, pitch), (s, pitch * 0.85)], s, "exp") * (1 + 0.05 * np.sin(2 * np.pi * 26 * clock(s)) * np.exp(-clock(s) / 0.07))
    return dsp.drive(tone(f) + 0.35 * tone(2 * f) + 0.12 * tone(3 * f), 1.5) * decay(s, 0.17, 0.001)


def straw(rng, s=0.4):
    return unit(modal.grit(s, rng, 900, 10000, 2600, 0.0012, np.sin(np.pi * np.clip(clock(s) / s, 0, 1)) ** 0.7 * np.exp(-clock(s) / (s * 0.45))))


# --- Bullet hits ---

def shot(m, rng, i):
    k = lambda kind, speed=1.0, **f: kenney(kind, i, rng, speed, **f)
    if m == "wood":
        return place(0.55, (0, k("impactWood_medium", 1.15), 0.85), (0, wood(rng, rng.uniform(330, 470)), 0.95), (0, unit(modal.knock(0.0008, rng, 9000, 1500)), 0.35),
                     (0.006, chips(rng, 0.22, 260, 2200, 9500), 0.32), (rng.uniform(0.09, 0.14), wood(rng, rng.uniform(1300, 1900), 0.03), 0.16), (rng.uniform(0.17, 0.25), wood(rng, rng.uniform(1500, 2300), 0.03), 0.10))
    if m == "metal":
        return place(1.4, (0, k("impactMetal_light", 1.0), 0.55), (0, brass(rng, rng.uniform(560, 900), 1.0), 0.75), (0.0004, brass(rng, rng.uniform(2300, 3100), 0.6), 0.38), (0, k("impactMetal_medium", 1.1), 0.45))
    if m == "ceramic":
        return place(0.6, (0, k("impactPlate_light", 1.25), 0.45), (0, china(rng, rng.uniform(1500, 2100), 0.14), 0.9), (0.001, chips(rng, 0.16, 120, 3000, 12000, 0.001), 0.25),
                     *pieces(rng, 0.45, 5, lambda: china(rng, rng.uniform(2800, 5200), 0.05), 0.5, 0.06))
    if m == "glass":
        return place(0.8, (0, k("impactGlass_light", 1.2), 0.5), (0, glass(rng, rng.uniform(1900, 2700), 0.35), 0.85), (0.001, chips(rng, 0.14, 160, 5000, 15000, 0.0008), 0.25),
                     *pieces(rng, 0.55, 6, lambda: glass(rng, rng.uniform(3800, 7600), 0.12), 0.5, 0.05))
    if m == "fabric":
        return place(0.5, (0, k("impactPunch_medium", 1.15), 0.95), (0, k("impactSoft_medium", 1.1), 0.7), (0, unit(modal.knock(0.002, rng, 2600, 300)), 0.25), (0.012, straw(rng, 0.34), 0.20))
    if m == "rubber":
        return place(0.4, (0, k("impactGeneric_light", 0.95), 0.5), (0.001, rubbery(rng, rng.uniform(240, 330)), 0.9), (0, unit(modal.knock(0.001, rng, 6000, 800)), 0.25))
    if m == "stone":
        thud = k("impactMining", 1.35, low=110)[:seconds(0.16)]
        parts = [(0, fade(thud, 0, 0.12), 0.5), (0, unit(modal.knock(0.0009, rng, 13000, 1500)), 1.0), (0, china(rng, rng.uniform(900, 1300), 0.05), 0.6),
                 (0.001, dust(rng, 0.24, 5200, 1500), 0.55), (0.004, chips(rng, 0.36, 380, 2200, 11000, 0.002), 0.75), *pieces(rng, 0.6, 5, lambda: china(rng, rng.uniform(1700, 3200), 0.03), 0.5, 0.08)]
        if i % 4 == 3:  # Now and then one glances off.
            s = 0.55
            f = curve([(0, 3400), (0.12, 3000), (s, 1500)], s, "exp") * (1 + 0.012 * np.sin(2 * np.pi * 34 * clock(s)))
            parts.append((0.012, tone(f) * np.exp(-clock(s) / 0.16) * np.clip(clock(s) / 0.02, 0, 1), 0.22))
        return place(0.75, *parts)
    if m == "plaster":
        return place(0.5, (0, k("impactGeneric_light", 1.0), 0.8), (0, k("impactSoft_medium", 1.3), 0.5), (0, unit(modal.knock(0.001, rng, 7000, 900)), 0.35), (0.003, dust(rng, 0.24, 3400, 900), 0.40), (0.015, chips(rng, 0.34, 210, 900, 6000, 0.002), 0.40))
    if m == "water":
        s = 0.12
        plip = tone(curve([(0, 420), (0.02, 380), (s, 1250 * rng.uniform(0.85, 1.2))], s, "exp")) * decay(s, 0.11, 0.004)
        return place(0.6, (0, real(f"opengameart/splash-{2 if i % 2 else 5}", rng.uniform(1.0, 1.25)), 0.9), (0.05, plip, 0.5), (0.16, dsp.varispeed(plip, 1.4), 0.22))
    if m == "flesh":
        return place(0.35, (0, k("impactPunch_heavy", 1.25), 1), (0, unit(modal.knock(0.002, rng, 3000, 300)), 0.2))
    raise KeyError(m)


# --- Knife and mallet hits: slower, deeper, no flying chips ---

def blow(m, rng, i):
    k = lambda kind, speed=1.0, **f: kenney(kind, i, rng, speed, **f)
    if m == "wood":
        return place(0.55, (0, k("impactWood_heavy", 1.05), 0.8), (0, wood(rng, rng.uniform(210, 290), 0.11), 1), (0, k("impactPlank_medium", 1.1), 0.5), (0.01, chips(rng, 0.12, 120, 1800, 7000), 0.14))
    if m == "metal":
        return place(1.6, (0, k("impactMetal_heavy"), 0.6), (0, brass(rng, rng.uniform(330, 520), 1.3, 0.0008), 0.9), (0, k("impactTin_medium"), 0.4))
    if m == "ceramic":
        return place(0.5, (0, k("impactPlate_medium", 1.1), 0.8), (0, china(rng, rng.uniform(900, 1250), 0.18), 0.7))
    if m == "glass":
        return place(0.7, (0, k("impactGlass_medium", 1.1), 0.8), (0, glass(rng, rng.uniform(1200, 1600), 0.40), 0.7))
    if m == "fabric":
        return place(0.55, (0, k("impactPunch_heavy", 1.05), 1), (0, k("impactSoft_heavy", 1.0), 0.8), (0.015, straw(rng, 0.40), 0.16))
    if m == "rubber":
        return place(0.45, (0, k("impactSoft_medium", 0.9), 0.6), (0.001, rubbery(rng, rng.uniform(170, 220), 0.30), 1))
    if m == "stone":
        return place(0.5, (0, k("impactMining", 1.1), 0.9), (0, china(rng, rng.uniform(600, 850), 0.05), 0.5), (0, unit(modal.knock(0.0012, rng, 8000, 900)), 0.5), (0.01, chips(rng, 0.2, 90, 2000, 8000), 0.18))
    if m == "plaster":
        return place(0.5, (0, k("impactSoft_heavy", 1.2), 0.9), (0, k("impactGeneric_light", 0.85), 0.6), (0.01, chips(rng, 0.3, 160, 800, 4500, 0.002), 0.28))
    if m == "water":
        return place(0.65, (0, real(f"opengameart/splash-{5 if i % 2 else 2}", rng.uniform(0.75, 0.9)), 1))
    if m == "flesh":
        return place(0.4, (0, k("impactPunch_heavy", 1.0), 1), (0, k("impactSoft_medium", 1.0), 0.6))
    raise KeyError(m)


# --- Things coming apart ---

def shatter(rng, piece, low, high, count, s, body):
    """Breaks in two beats: the crack, then a shower of pieces that bounce and settle."""
    crash = [(rng.exponential(0.018), piece(rng, np.exp(rng.uniform(np.log(low * 0.6), np.log(high * 0.7))), rng.uniform(0.08, 0.22)), rng.uniform(0.35, 1)) for _ in range(12)]
    rain = pieces(rng, s, count, lambda: piece(rng, np.exp(rng.uniform(np.log(low), np.log(high))), rng.uniform(0.03, 0.12)), 0.33, 0.04)
    late = [(rng.uniform(0.4, 0.85) * s, piece(rng, rng.uniform(low, high * 0.8), 0.10), rng.uniform(0.06, 0.16)) for _ in range(5)]
    return place(s, (0, body, 1), (0, unit(modal.knock(0.001, rng, 14000, 1500)), 0.9), (0.002, chips(rng, 0.28, 420, low, 15000, 0.001), 0.40), *crash, *rain, *late)


def broken(m, rng, i):
    k = lambda kind, speed=1.0, n=0, **f: kenney(kind, i + n, rng, speed, **f)
    if m == "ceramic":
        return shatter(rng, china, 1300, 5200, 46, 1.15, unit(place(0.6, (0, k("impactPlate_heavy"), 1), (0.012, k("impactGlass_heavy", 1.1), 0.7))) * 1.3)
    if m == "glass":
        return shatter(rng, glass, 2300, 8200, 60, 1.25, unit(place(0.6, (0, k("impactGlass_heavy", 1.1), 1), (0.010, k("impactGlass_medium", 1.25), 0.8))) * 1.0)
    if m == "wood":
        cracks = [(t, wood(rng, rng.uniform(260, 620), 0.06), g) for t, g in ((0, 1), (0.026, 0.8), (0.055, 0.9), (0.10, 0.5))]
        planks = [(rng.uniform(0.18, 0.75), kenney("impactPlank_medium" if n % 2 else "impactWood_light", i + n, rng, rng.uniform(0.95, 1.4)), rng.uniform(0.16, 0.42)) for n in range(6)]
        return place(1.2, (0, k("impactWood_heavy"), 1), (0.02, real("opengameart/hammer-1", 0.85), 0.5), (0, unit(modal.knock(0.001, rng, 10000, 1200)), 0.7), *cracks, (0.004, chips(rng, 0.45, 420, 1500, 9000), 0.60), *planks)
    if m == "metal":
        falls = [(rng.uniform(0.16, 0.8), brass(rng, rng.uniform(700, 1900), 0.45), rng.uniform(0.10, 0.30)) for _ in range(6)]
        return place(1.9, (0, k("impactMetal_heavy"), 0.8), (0, brass(rng, rng.uniform(260, 380), 1.4, 0.0008), 1), (0.05, real(f"rpg-audio/metalPot{1 + i % 3}", 0.95), 0.6), *falls)
    if m == "fabric":
        puff = dsp.sweep_band(noise(0.35, rng, -3), curve([(0, 900), (0.35, 350)], 0.35, "exp"), 0.8) * decay(0.35, 0.3, 0.012)
        return place(0.9, (0, k("impactPunch_heavy", 0.95), 1), (0, unit(puff), 0.8), (0.02, straw(rng, 0.7), 0.40), (0.05, unit(foley(f"rpg-audio/cloth{1 + i % 4}")), 0.35))
    if m == "rubber":
        s = 0.42
        f = curve([(0, 900), (0.06, 1250), (0.2, 760), (s, 420)], s, "exp") * (1 + 0.06 * np.sin(2 * np.pi * 22 * clock(s)))
        squeal = dsp.bandpass(dsp.drive(tone(f) + 0.4 * tone(2 * f), 3), 500, 5000) * np.clip((s - clock(s)) / 0.1, 0, 1)
        return place(0.8, (0, unit(modal.knock(0.002, rng, 9000, 200)), 1), (0, rubbery(rng, 200, 0.3), 0.8), (0.03, unit(squeal), 0.45))
    raise KeyError(m)


MATERIALS = {"wood": "Wood", "metal": "Metal and brass", "ceramic": "Ceramic", "glass": "Glass", "fabric": "Cloth and hay", "rubber": "Rubber", "stone": "Stone", "plaster": "Plaster wall", "water": "Water", "flesh": "A Hunter"}
BREAKS = ("wood", "metal", "ceramic", "glass", "fabric", "rubber")

for _m, _n in MATERIALS.items():
    sound(f"impacts/{_m}/shot", f"{_n}: hit by a bullet", group=_m, variants=5 if _m != "flesh" else 3, bus="impacts", loud=-15 if _m not in ("fabric", "plaster") else -16, near=2.5, far=45, pitch=0.05, priority=5)(lambda rng, i, m=_m: shot(m, rng, i))
    sound(f"impacts/{_m}/blow", f"{_n}: hit by the knife or mallet", group=_m, variants=3, bus="impacts", loud=-16, near=2, far=28, pitch=0.05, priority=5)(lambda rng, i, m=_m: blow(m, rng, i))
    if _m in BREAKS:
        sound(f"impacts/{_m}/break", f"{_n}: coming apart", group=_m, variants=3, bus="impacts", loud=-13, near=3, far=50, pitch=0.04, priority=6)(lambda rng, i, m=_m: broken(m, rng, i))


# --- What the Hunter who fired is told ---

def xylophone(note, shift=0, longest=0.5):
    x = take("percussion", XYLOPHONE + note)
    x = dsp.semitones(x[max(onset(x, 0.1) - 30, 0):], shift)[:seconds(longest)]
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
