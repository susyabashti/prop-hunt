"""The things only a prop hunt has: turning into a barrel, leaving a decoy, popping into confetti."""
import numpy as np

from impacts import brass, chips, cork, kenney, pieces, real, rubbery, squeak, straw, tick, unit, wood, xylophone
from kit import dsp, modal
from kit.bank import sound
from kit.dsp import clock, curve, decay, fade, noise, place, seconds, tone
from kit.sources import foley, take

GLOCK = "Idiophones/Struck Idiophones/Glockenspiel/"


def bell(name, shift=0, longest=0.8):
    x = take("percussion", GLOCK + name)
    x = x[max(int(np.argmax(np.abs(x) > dsp.peak(x) * 0.1)) - 30, 0):]
    return fade(unit(dsp.semitones(x, shift)[:seconds(longest)]), 0, 0.1)


def puff(rng, s=0.30, bright=2600, dark=500):
    """A round cloud of smoke."""
    x = dsp.sweep_band(noise(s, rng, -2), curve([(0, dark), (s * 0.15, bright), (s, dark)], s, "exp"), 0.8)
    return unit(x * decay(s, s * 0.95, 0.010))


def boing(rng, base=150, s=0.55, wobble=11.0, up=1.0):
    """A big soft spring: buzzy, wobbling, and settling."""
    t = clock(s)
    f = base * (1 + 0.42 * np.exp(-t / 0.16) * np.sin(2 * np.pi * wobble * t + 0.6)) * curve([(0, 1), (s, 1 + 0.35 * up)], s)
    x = sum(tone(f * k) / k ** 0.9 for k in (1, 2, 3, 4, 5, 7))
    x = dsp.bell(dsp.drive(x, 1.4), 900, 5, 1.0) * (0.75 + 0.25 * tone(wobble * 2, s)) * decay(s, s * 0.95, 0.002)
    return unit(x)


def glitter(rng, s, count=14, climb=1.0):
    """Tiny bright pings running upward."""
    out = []
    for k in range(count):
        at = s * 0.75 * (k / count) ** 0.8 + rng.uniform(0, 0.012)
        f = 2300 * 2 ** (climb * k / count * 1.6 + rng.uniform(-0.12, 0.12))
        out.append((at, modal.ring([f, f * 2.76], [1, 0.3], [0.28, 0.12], 0.3, rng, 0.004), rng.uniform(0.3, 0.8) * (1 - 0.5 * k / count)))
    return unit(place(s + 0.25, *out))


def confetti(rng, s=0.9):
    """A paper burst, then hundreds of scraps fluttering down."""
    burst = unit(dsp.bandpass(noise(0.05, rng), 1200, 12000) * decay(0.05, 0.035, 0.0005))
    fall = unit(modal.grit(s, rng, 240, 12000, 3500, 0.0016, np.sin(np.pi * np.clip(clock(s) / s, 0, 1)) ** 0.6 * np.exp(-clock(s) / (s * 0.45))))
    return place(s, (0, burst, 0.8), (0.03, fall[:seconds(s - 0.03)], 0.42))


@sound("moments/change", "A Prop changes shape", group="moments", say="Smoke, sparkles and a bounce as it settles.", variants=4, loud=-19, near=2, far=24, pitch=0.05, priority=6)
def _(rng, i):
    return place(1.0, (0, puff(rng, 0.32), 0.7), (0.012, cork(rng, rng.uniform(0.9, 1.3)), 0.55), (0.06, boing(rng, rng.uniform(150, 200), 0.42, rng.uniform(11, 14)), 0.38), (0.05, glitter(rng, 0.5, 11), 0.20), (0.19, wood(rng, rng.uniform(500, 700), 0.05), 0.30))


@sound("moments/decoy-placed", "A decoy is left behind", group="moments", say="A soft pop and a small knock as it lands.", variants=3, loud=-24, near=1.5, far=16, pitch=0.05, priority=5)
def _(rng, i):
    return place(0.5, (0, cork(rng, 0.8), 0.8), (0, puff(rng, 0.2, 1800, 500), 0.35), (0.085, wood(rng, rng.uniform(420, 560), 0.06), 0.55), (0.150, wood(rng, rng.uniform(520, 660), 0.05), 0.22))


@sound("moments/decoy-popped", "A decoy bursts", group="moments", say="Confetti, comic stars and a big silly spring.", variants=4, loud=-14, near=3, far=45, pitch=0.04, priority=8)
def _(rng, i):
    spring = real(f"opengameart/spring-{1 + i}", rng.uniform(0.92, 1.08))
    stars = [(0.10 + 0.075 * k, bell(("glock_loud_G5_01.wav", "glock_loud_C6_01.wav", "glock_loud_G#6_01.wav")[k], (0, 0, -1)[k], 0.5), 0.26 - 0.05 * k) for k in range(3)]
    return place(1.25, (0, cork(rng, 1.25), 1), (0, confetti(rng), 0.62), (0.03, spring, 0.55), (0.035, boing(rng, 130, 0.75, 9.5, 1.6), 0.58), *stars)


@sound("moments/prop-popped", "A Prop is caught", group="moments", say="The biggest pop, a cloud, and a slide whistle that knows it is over.", variants=3, loud=-12, near=4, far=65, pitch=0.03, priority=9)
def _(rng, i):
    s = 0.62
    f = curve([(0, 1500), (0.05, 1650), (0.36, 820), (s, 420)], s, "exp") * (1 + 0.02 * np.sin(2 * np.pi * 7 * clock(s)))
    slide = unit((tone(f) + 0.12 * tone(3 * f) + 0.10 * dsp.bandpass(noise(s, rng), 1500, 6000)) * np.clip(clock(s) / 0.02, 0, 1) * np.clip((s - clock(s)) / 0.15, 0, 1))
    return place(1.5, (0, cork(rng, 1.8), 1), (0.002, unit(modal.knock(0.002, rng, 9000, 200)), 0.5), (0, puff(rng, 0.5, 2200, 350), 0.75), (0, confetti(rng, 1.1), 0.40), (0.10, slide, 0.40), (0.74, rubbery(rng, 150, 0.35), 0.40), (0.05, glitter(rng, 0.6, 12, -0.7), 0.14))


@sound("moments/flash", "A Prop's flash", group="moments", say="A hard bang with a sparkle in it.", variants=2, loud=-10, near=4, far=60, pitch=0.03, priority=9)
def _(rng, i):
    bang = unit(dsp.highpass(noise(0.12, rng), 900) * decay(0.12, 0.05, 0.0002))
    body = dsp.drive(tone(curve([(0, 220), (0.16, 60)], 0.25, "exp")) * decay(0.25, 0.2, 0.001), 2)
    echo = dsp.through(bang, dsp.room(0.9, 0.7, rng, bright=5000, stereo=False))
    return dsp.drive(place(1.2, (0, bang, 1), (0, body, 0.8), (0.004, unit(echo), 0.35), (0.02, glitter(rng, 0.7, 18), 0.22)), 1.6)


@sound("moments/ears-ringing", "Your ears after a flash", group="moments", bus="interface", say="A thin tone while the world sounds far away. It fades with your sight.", loud=-24, stereo=True, priority=9)
def _(rng, i):
    s = 3.2
    t = clock(s)
    env = np.clip(t / 0.02, 0, 1) * np.exp(-t / 1.0) * np.clip((s - t) / 0.5, 0, 1)
    left = tone(3150, s) + 0.5 * tone(3168, s) + 0.25 * tone(6310, s)
    right = tone(3162, s) + 0.5 * tone(3141, s) + 0.25 * tone(6290, s)
    return np.stack([left * env, right * env], 1)


@sound("moments/lock", "You lock in place", group="moments", say="A snug wooden click.", variants=2, loud=-24, near=1, far=7, pitch=0.03, priority=5)
def _(rng, i):
    return place(0.3, (0, wood(rng, 460, 0.05), 0.6), (0.035, wood(rng, 300, 0.10), 1), (0.036, real("rpg-audio/metalClick", 0.9), 0.18))


@sound("moments/unlock", "You let go", group="moments", say="The same click, backwards.", variants=2, loud=-25, near=1, far=7, pitch=0.03, priority=5)
def _(rng, i):
    return place(0.3, (0, wood(rng, 300, 0.05), 0.6), (0.035, wood(rng, 520, 0.08), 0.9), (0.004, real("rpg-audio/metalClick", 1.1), 0.15))


@sound("moments/no-room", "That does not fit here", group="moments", say="A double bonk against something solid.", variants=2, loud=-20, stereo=True, pitch=0.02, priority=7)
def _(rng, i):
    return place(0.4, (0, wood(rng, 230, 0.07), 1), (0, rubbery(rng, 170, 0.12), 0.4), (0.105, wood(rng, 195, 0.09), 0.9), (0.105, rubbery(rng, 145, 0.14), 0.35))


@sound("moments/hurt", "You are hit, as a Prop", group="moments", say="You rattle from the inside.", variants=4, loud=-14, stereo=True, pitch=0.03, priority=9)
def _(rng, i):
    shakes = [(0.02 + 0.043 * k + rng.uniform(0, 0.008), wood(rng, rng.uniform(420, 820), 0.04), 0.55 * 0.78 ** k) for k in range(7)]
    return place(0.65, (0, kenney("impactPunch_heavy", i, rng, 1.1), 1), (0, wood(rng, 210, 0.12), 0.7), (0.006, squeak(rng, 700, 0.10, 1.4), 0.30), *shakes)


@sound("moments/hunter-blinded", "A Hunter is dazzled", group="moments", say="A small dizzy flutter, so Props know it worked.", variants=2, loud=-22, near=2, far=20, pitch=0.04, priority=5)
def _(rng, i):
    s = 0.7
    f = 1100 * 2 ** (0.35 * np.sin(2 * np.pi * 5.5 * clock(s))) * curve([(0, 1.2), (s, 0.8)], s)
    return unit((tone(f) + 0.15 * tone(2 * f)) * np.sin(np.pi * clock(s) / s) ** 0.7)


@sound("moments/whistle-soon", "Your whistle is coming", group="moments", say="Three soft ticks in the last three seconds. Only you hear them.", variants=3, loud=-25, stereo=True, priority=8)
def _(rng, i):  # The takes are used in order: 3, 2, 1.
    x = take("percussion", "Idiophones/Struck Idiophones/Woodblock/wood_click_mp.wav")
    return place(0.3, (0, unit(dsp.semitones(x, -5 + 3 * i)[:seconds(0.25)]), 1))


@sound("moments/last-ten", "The last ten seconds", group="moments", say="A clock tick that gets a little higher every second.", variants=2, loud=-22, stereo=True, priority=8)
def _(rng, i):
    return place(0.25, (0, wood(rng, (900, 720)[i], 0.035), 1), (0.001, brass(rng, (2600, 2200)[i], 0.08), 0.25))
