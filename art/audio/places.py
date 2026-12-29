"""The background of each place. Nobody should notice it, and everybody should miss it when it stops.

Beds are long stereo loops with no bird calls or whistles near the ear: those would sound like Props. Single sounds
(a gull, a creak, a far bell) are placed around the listener now and then by the game. Things that make noise, such as
the fountain, have a loop of their own at the spot where they stand.
"""
import numpy as np

from impacts import brass, china, real, unit, wood
from kit import dsp, modal
from kit.bank import sound
from kit.dsp import SR, clock, curve, decay, noise, place, seconds, tone
from kit.sources import foley, take

LONG = 32.0


def seamless(x, overlap=2.0):
    """Folds the end over the beginning, so the loop has no seam."""
    n = seconds(overlap)
    up = np.sin(np.linspace(0, np.pi / 2, n))
    up = up if x.ndim == 1 else up[:, None]
    out = x[:-n].copy()
    out[:n] = x[:n] * up + x[-n:] * up[::-1]
    return out


def at(level, x):
    """A layer at a set loudness, so a mix reads as a list of levels in dB."""
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-12) * dsp.db(level)


def slow(rng, s, period, lo=0.0, hi=1.0):
    """A value that wanders between lo and hi."""
    n = int(s / period) + 3
    x = np.interp(np.arange(seconds(s)) / SR, np.arange(n) * period, rng.random(n))
    x = dsp.lowpass(x - x.mean(), 1.5 / period, 1) + x.mean()
    return lo + (hi - lo) * np.clip(x, 0, 1)


def breeze(rng, s, low, high, gusts=6.0):
    """Moving air, a little different in each ear."""
    out = []
    base = slow(rng, s, gusts)
    for _ in range(2):
        swell = 0.35 + 0.65 * (0.7 * base + 0.3 * slow(rng, s, gusts * 0.4)) ** 1.5
        f = np.exp(np.log(low) + (np.log(high) - np.log(low)) * swell)
        out.append(dsp.sweep_band(noise(s, rng, -2), f, 0.9) * swell)
    return np.stack(out, 1)


def leaves(rng, s, density=1.0):
    out = []
    for _ in range(2):
        gust = slow(rng, s, 5.0) ** 2
        out.append(dsp.bandpass(noise(s, rng), 2800, 9000) * gust * (0.6 + 0.4 * slow(rng, s, 0.15)) * density)
    return np.stack(out, 1)


def cicadas(rng, s):
    """Heat, far away."""
    t = clock(s)
    out = []
    for side in range(2):
        rate = 41 + 3 * side
        x = dsp.bandpass(noise(s, rng), 4300 + 300 * side, 5600 + 300 * side) * (0.5 + 0.5 * np.sin(2 * np.pi * rate * t)) ** 2
        out.append(x * slow(rng, s, 7.0, 0.1, 1.0) ** 1.5)
    return np.stack(out, 1)


def lapping(rng, s, period=3.4):
    """Small waves against posts: a wash, then a few bloops."""
    out = np.zeros((seconds(s) + SR * 4, 2))
    t = 0.0
    while t < s:
        n = rng.uniform(1.8, 2.8)
        wash = dsp.sweep_band(noise(n, rng, -2), curve([(0, 380), (n * 0.35, 1300 * rng.uniform(0.8, 1.2)), (n, 420)], n, "exp"), 0.9) * np.sin(np.pi * clock(n) / n) ** 2
        side = rng.uniform(0.25, 0.75)
        a = seconds(t)
        for ear, g in enumerate((np.sqrt(1 - side), np.sqrt(side))):
            out[a:a + len(wash), ear] += wash * g * rng.uniform(0.6, 1)
        for _ in range(rng.integers(1, 5)):
            d = rng.uniform(0.05, 0.12)
            f0 = rng.uniform(260, 520)
            drop = tone(curve([(0, f0), (d, f0 * rng.uniform(1.6, 2.6))], d, "exp")) * decay(d, d, 0.006) * rng.uniform(0.02, 0.08)
            b = a + seconds(rng.uniform(0.3, n))
            pan = rng.uniform(0.2, 0.8)
            out[b:b + len(drop), 0] += drop * (1 - pan)
            out[b:b + len(drop), 1] += drop * pan
        t += period * rng.uniform(0.7, 1.3)
    return out[:seconds(s)]


def hum(rng, s, low, high):
    """The sound of a room with nothing in it."""
    return np.stack([dsp.bandpass(noise(s, rng, -4), low, high) for _ in range(2)], 1)


def bed(id, title, say, loud=-38):
    return sound(f"places/{id}", title, group="beds", say=say, bus="ambience", loud=loud, loop=True, stereo=True, priority=3)


@bed("plaza", "Village plaza", "Warm air, leaves in the cypress trees and cicadas somewhere past the walls.")
def _(rng, i):
    s = LONG + 2
    return seamless(at(-30, breeze(rng, s, 220, 700)) + at(-36, leaves(rng, s)) + at(-43, cicadas(rng, s)))


@bed("tavern", "Tavern", "A warm, boxy room. The street is a murmur behind the shutters.", loud=-41)
def _(rng, i):
    s = LONG + 2
    street = dsp.lowpass(breeze(rng, s, 200, 500), 600)
    return seamless(at(-32, hum(rng, s, 80, 320)) + at(-34, street))


@bed("cellar", "Stone alley and cellar", "Cool, still air with a stone ring to it.", loud=-42)
def _(rng, i):
    s = LONG + 2
    air = np.stack([sum(dsp.resonate(noise(s, rng, -2), f, 9) for f in (142, 231, 367)) for _ in range(2)], 1)
    return seamless(at(-34, hum(rng, s, 70, 220)) + at(-32, air * slow(rng, s, 6, 0.5, 1)[:, None]))


@bed("attic", "Clockwork attic", "Wind at the skylight and a clock a few rooms away, ticking and tocking.", loud=-39)
def _(rng, i):
    s = LONG + 2
    wind = breeze(rng, s, 260, 780, 7.0)
    ticks = np.zeros((seconds(s) + SR, 2))
    for k in range(int(s)):  # One second apart, so the loop keeps time.
        x = wood(rng, (1150, 860)[k % 2] * rng.uniform(0.995, 1.005), 0.05)
        x = dsp.lowpass(x, 2600)
        a = SR * k
        ticks[a:a + len(x), 0] += x * 0.8
        ticks[a + 16:a + 16 + len(x), 1] += x * 0.5
    echo = dsp.room(0.8, 0.6, rng, bright=2500)
    wet = np.stack([dsp.through(ticks[:, e], echo[:, e]) for e in range(2)], 1)[:seconds(s)]
    return seamless(at(-33, wind) + at(-37, ticks[:seconds(s)]) + at(-39, wet) + at(-40, hum(rng, s, 70, 240)))


@bed("harbor", "Harbor pier", "Small waves against the posts and an evening breeze off the water.")
def _(rng, i):
    s = LONG + 2
    return seamless(at(-30, lapping(rng, s)) + at(-35, breeze(rng, s, 220, 640)))


# Real wind on open ground, without the parts where something hums along. Real ice caves have hardly any wind and a few drops.
WIND = [(0.2, 4.6), (10.3, 13.2), (27.4, 29.9), (18.6, 20.4)]


def recorded_wind(rng, s, speeds=(0.72, 0.95), low=70, high=5200):
    """Pieces of one recording that melt into each other, different ones in each ear."""
    wind = dsp.highpass(take("freesound", "78430.flac"), low)
    out = np.zeros((seconds(s), 2))
    for ear in range(2):
        t = -seconds(rng.uniform(0, 2))
        while t < len(out):
            a, b = WIND[rng.integers(len(WIND))]
            x = dsp.varispeed(wind[seconds(a):seconds(b)], rng.uniform(*speeds))
            x = x / (np.sqrt(np.mean(x ** 2)) + 1e-9) * np.sin(np.pi * (np.arange(len(x)) + 0.5) / len(x))
            i, j = max(t, 0), min(t + len(x), len(out))
            out[i:j, ear] += x[i - t:j - t]
            t += len(x) // 2
    return dsp.lowpass(out.T, high).T if high else out


@bed("glacier", "Open snow", "Steady cold wind over open snow, with grains of snow driven along. Snow swallows everything else.", loud=-38)
def _(rng, i):
    s = LONG + 2
    wind = recorded_wind(rng, s) * slow(rng, s, 6.0, 0.35, 1.0)[:, None]
    grains = np.stack([dsp.bandpass(noise(s, rng), 4200, 11000) * slow(rng, s, 3.5) ** 2 * slow(rng, s, 0.12, 0.4, 1) for _ in range(2)], 1)
    return seamless(at(-30, wind) + at(-45, grains))


@bed("ice-cave", "Inside the ice", "Still air in a hard blue tunnel. The wind stays outside, a long way off.", loud=-42)
def _(rng, i):
    s = LONG + 2
    cave = dsp.highpass(take("freesound", "423145.flac"), 60)[seconds(0.8):seconds(11.6)]
    out = np.zeros((seconds(s), 2))
    for ear in range(2):
        t = -seconds(3 + 2 * ear)
        while t < len(out):
            x = dsp.varispeed(cave, rng.uniform(0.86, 1.0))
            x = x * np.sin(np.pi * (np.arange(len(x)) + 0.5) / len(x))
            a, b = max(t, 0), min(t + len(x), len(out))
            out[a:b, ear] += x[a - t:b - t]
            t += len(x) // 2
    return seamless(at(-30, dsp.lowpass(out.T, 6000).T) + at(-38, dsp.lowpass(recorded_wind(rng, s).T, 420).T))


# --- Things that make noise where they stand ---

def spot(id, title, say, loud, near, far):
    return sound(f"places/{id}", title, group="spots", say=say, bus="ambience", loud=loud, loop=True, near=near, far=far, priority=4)


def pouring(rng, s, thin):
    """Water falling into water, built from thousands of tiny bubbles."""
    out = np.zeros(seconds(s) + SR)
    count = int(s * 1100)
    at = np.sort(rng.random(count)) * s
    for t in at:
        d = rng.uniform(0.006, 0.030)
        f0 = np.exp(rng.uniform(np.log(500 * thin), np.log(3800 * thin)))
        n = seconds(d * 3)
        q = np.arange(n) / SR
        x = np.sin(2 * np.pi * (f0 * q + f0 * 0.25 / d * q * q / 2)) * np.exp(-q / d * 2.2)
        a = seconds(t)
        out[a:a + n] += x * (f0 / 900) ** -0.6 * rng.uniform(0.1, 0.6)
    return out[:seconds(s)]


@spot("fountain", "The fountain", "Four thin streams falling into the basin.", -26, 2.0, 22)
def _(rng, i):
    s = 12.0
    spray = dsp.bandpass(noise(s, rng), 1500, 8000) * slow(rng, s, 0.08, 0.6, 1.0)
    return seamless(at(-26, pouring(rng, s, 1.0)) + at(-34, spray), 1.5)


@spot("gears", "The big gears", "Wooden teeth meeting, slow and even.", -31, 2.0, 18)
def _(rng, i):
    beat, count = 0.75, 16
    parts = []
    for k in range(count):
        parts += [(k * beat, wood(rng, 210 * (1, 1.06, 0.97, 1.03)[k % 4], 0.10), 0.9), (k * beat + 0.05, brass(rng, 520 * (1, 0.94)[k % 2], 0.25, 0.001), 0.10), (k * beat + 0.36, wood(rng, 340, 0.05), 0.30)]
    turning = dsp.bandpass(noise(beat * count, rng, -3), 90, 420) * (0.5 + 0.5 * tone(1 / beat, beat * count)) * 2.5
    x = place(beat * count + 1, *parts)
    n = seconds(beat * count)
    x[:len(x) - n] += x[n:]  # The last ring carries over to the first beat.
    return at(-26, x[:n]) + at(-36, turning)


@spot("lantern", "An oil lantern", "A tiny flutter of flame, close up.", -40, 0.8, 5)
def _(rng, i):
    s = 8.0
    return seamless(dsp.bandpass(noise(s, rng, -3), 90, 700) * slow(rng, s, 0.09, 0.1, 1) ** 2 + modal.grit(s, rng, 5, 7000, 1500, 0.001) * 0.4, 1.0)


# --- Now and then ---

def once(id, title, say, variants, loud, far=60, near=6):
    return sound(f"places/{id}", title, group="moments", say=say, variants=variants, bus="ambience", loud=loud, near=near, far=far, pitch=0.05, priority=2)


def afar(x, rng, t60=1.6, bright=1800, dry=0.35):
    """Pushes a sound far away: dull, with more echo than sound."""
    wet = dsp.through(unit(x), dsp.room(t60 * 1.2, t60, rng, bright=bright, stereo=False, start=0.02))
    return place((len(wet) + 1) / SR, (0, dsp.lowpass(unit(x), bright), dry), (0, unit(wet), 1))


@once("creak", "Old beams", "Wood that has been holding up a roof for a hundred years.", 4, -34)
def _(rng, i):
    s = rng.uniform(0.6, 1.1)
    rate = curve([(0, rng.uniform(16, 26)), (s * 0.6, rng.uniform(45, 75)), (s, rng.uniform(20, 32))], s)
    phase = np.cumsum(rate) / SR
    clicks = np.diff(np.floor(phase), prepend=0) * (0.6 + 0.4 * rng.random(len(phase)))
    body = sum(dsp.resonate(clicks, f * rng.uniform(0.93, 1.07), 14) * g for f, g in ((310, 1), (690, 0.7), (1220, 0.4), (2050, 0.2)))
    return afar(body * np.sin(np.pi * clock(s) / s) ** 0.6, rng, 0.5, 2600, 1.0)


@once("gull", "A gull, far out", "Long falling cries, well away from the pier.", 3, -36, 90, 15)
def _(rng, i):
    calls, at = [], 0.0
    for k in range(int(rng.integers(3, 6))):
        s = rng.uniform(0.30, 0.55)
        top = rng.uniform(1150, 1350)
        f = curve([(0, top * 0.72), (s * 0.18, top), (s * 0.5, top * 0.92), (s, top * 0.62)], s, "exp")
        x = sum(tone(f * h) * g for h, g in ((1, 0.5), (2, 1), (3, 0.7), (4, 0.3), (5, 0.15))) * (1 + 0.3 * tone(68, s)) * np.sin(np.pi * clock(s) / s) ** 0.5
        calls.append((at, x, rng.uniform(0.6, 1)))
        at += s + rng.uniform(0.08, 0.25)
    return afar(place(at + 0.2, *calls), rng, 1.4, 2200, 0.5)


@once("bell", "The church bell", "One slow stroke from the other side of town.", 2, -34, 140, 30)
def _(rng, i):
    base = 196.0
    x = modal.ring([base * r for r in (0.5, 1, 1.19, 1.5, 2, 2.52, 3.01, 4.1)], [0.5, 0.9, 0.7, 0.4, 0.8, 0.3, 0.25, 0.12], [6, 5, 4, 3, 2.6, 1.6, 1.2, 0.7], 5.0, rng, 0.001)
    return afar(x * np.clip(clock(5.0) / 0.004, 0, 1), rng, 2.2, 2400, 0.6)


@once("drip", "A drip", "One drop, in a stone room.", 4, -33, 30, 2)
def _(rng, i):
    s = 0.09
    f0 = rng.uniform(700, 1200)
    x = tone(curve([(0, f0), (0.012, f0 * 0.9), (s, f0 * 1.7)], s, "exp")) * decay(s, 0.08, 0.002)
    return afar(x, rng, 1.1, 5200, 1.0)


@once("rigging", "Rigging", "Rope and a loose shackle against a mast.", 3, -36, 50, 5)
def _(rng, i):
    hits = [(0.0, 1), (rng.uniform(0.25, 0.5), 0.6), (rng.uniform(0.7, 1.1), 0.35)]
    return afar(place(1.6, *[(t, brass(rng, 980 * rng.uniform(0.97, 1.03), 0.5, 0.0006), g) for t, g in hits], *[(t + 0.01, wood(rng, 330, 0.08), g * 0.5) for t, g in hits]), rng, 0.9, 3000, 0.9)


@once("spring-toy", "A toy that will not stay quiet", "Something on a shelf unwinds by itself.", 2, -36, 24, 3)
def _(rng, i):
    n = 14
    gaps = np.cumsum(0.045 * 1.11 ** np.arange(n))
    return afar(place(gaps[-1] + 0.3, *[(t, unit(modal.struck(1900 * rng.uniform(0.98, 1.02), modal.BAR[:4], 0.06, rng, t60=0.03)), 0.5 + 0.5 * rng.random()) for t in gaps]), rng, 0.4, 3200, 1.0)


@once("gust", "A gust round the wreck", "Wind that finds a hole in the metal and moans, low and far off.", 3, -35, 80, 10)
def _(rng, i):
    a, b = ((5.6, 9.9), (15.9, 18.3), (22.8, 26.0))[i]
    x = dsp.bandpass(take("freesound", "78430.flac")[seconds(a):seconds(b)], 110, 1500)
    x = dsp.varispeed(x, 0.62)  # Well below any whistle of a Prop.
    return afar(x * np.sin(np.pi * (np.arange(len(x)) + 0.5) / len(x)) ** 0.7, rng, 1.2, 1800, 0.9)


@once("ice-groan", "The ice moves", "A deep crack somewhere inside the glacier.", 3, -34, 90, 12)
def _(rng, i):
    file, a, b = (("168575", 0.0, 1.6), ("406079", 0.0, 1.0), ("608685", 0.0, 1.1))[i]
    x = dsp.varispeed(dsp.highpass(take("freesound", f"{file}.flac")[seconds(a):seconds(b)], 60), 0.34)
    return afar(dsp.lowpass(x, 900) * np.exp(-clock(len(x) / SR)[:len(x)] / 0.9), rng, 2.0, 1800, 0.7)


@once("icicle", "Icicles", "A few splinters of ice come loose and tinkle down.", 3, -36, 30, 3)
def _(rng, i):
    x = dsp.highpass(take("freesound", "423145.flac"), 1200)[seconds((12.05, 12.35, 12.05)[i]):seconds(12.75)]
    return afar(dsp.varispeed(x, (0.85, 1.0, 1.12)[i]) * np.linspace(1, 0.2, len(dsp.varispeed(x, (0.85, 1.0, 1.12)[i]))), rng, 1.3, 6500, 1.0)
