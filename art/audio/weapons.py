"""The weapons. Shots start from recordings of real guns, and the parts are built from struck and sliding metal.

Each gun has a dry shot, two tails (outdoors and indoors), a distant shot, and one sound for every moment in its
reload. The names of those moments match the events in the weapon animations.

Two guns were recorded for real: the AK-47, and an AR-15, which has the same action as the M4. I found no free recordings of the
MP5, the Remington 870 or the Desert Eagle, so they start from the closest guns that were recorded:
another 9 mm submachine gun, three other 12 gauge pump shotguns, and a .45 pistol with a .30-30 rifle under it.
"""
import numpy as np
from scipy import ndimage

from kit import dsp, modal
from kit.bank import sound
from kit.dsp import clock, curve, db, fade, noise, place, seconds, tone
from kit.sources import blade, foley, gun

# --- Shots ---


def onset(x, share=0.25):
    return int(np.argmax(np.abs(x) > dsp.peak(x) * share))


def blast(name, s=0.135, lead=0.0015):
    """The shot itself, from the close microphones, before the first echo comes back at 140 ms."""
    x = gun(name)
    x = x[max(onset(x) - seconds(lead), 0):][:seconds(s)]
    return fade(x / dsp.peak(x), 0.0003, 0.035)


def thump(s, high, low, t60, bend=0.018):
    """The push of air you feel more than hear."""
    f = curve([(0, high), (bend, (high * low) ** 0.5), (s, low)], s, "exp")
    return dsp.drive(tone(f) * dsp.decay(s, t60, 0.0012), 1.6)


def boom(rng, s, low, high, t60):
    """The body of a big shot: a wide, dark burst that outlasts the snap."""
    x = dsp.bandpass(noise(s, rng, -3), low, high) * dsp.decay(s, t60, 0.003)
    return x / dsp.peak(x)


def calm(x, begin=0.12):
    """Takes out the ticks of cases landing near the far microphones, which nobody would hear at a distance."""
    m = np.abs(x) if x.ndim == 1 else np.abs(x).max(1)
    fast = dsp.follow(m, 0.0003, 0.004)
    slow = np.interp(np.arange(len(m)), np.arange(0, len(m), 480), ndimage.median_filter(fast[::480], 13))
    g = np.minimum(1, 1.5 * slow / np.maximum(fast, 1e-9))
    g[:seconds(begin)] = 1
    g = ndimage.minimum_filter1d(g, 97)
    return x * (g if x.ndim == 1 else g[:, None])


def crack(rng, s=0.02, low=2500, t60=0.012):
    return dsp.highpass(noise(s, rng), low) * dsp.decay(s, t60, 0.0001) * 0.5


def metal(rng, pitch, s=0.12, ring=0.05, weight=0.6, sharp=1.0):
    """Steel meeting steel: a hard click, a short dull ring and the weight behind it."""
    plate = modal.struck(pitch, modal.PLATE, s, rng, t60=ring, damping=0.35, tilt=0.35, hit=0.0006, hit_gain=0.9 * sharp, bright=13000)
    body = modal.struck(pitch * 0.17, modal.BAR[:4], s, rng, t60=0.045, damping=0.5, tilt=0.6, hit=0.0015, hit_gain=0.5, bright=2500)
    return plate * 0.8 + body * weight


SHOTS = {
    # Which recordings, then: brightness, body, low push (gain, from, to, length), snap, and when the bolt is heard.
    "mp5": dict(near=["automatic/carl-gustav-m45-near-shot1", "automatic/carl-gustav-m45-near-shot2", "pistol/walther-ppq-near-shot2", "automatic/carl-gustav-m45-near-shot3", "pistol/walther-ppq-near-shot3"],
                mid=["automatic/carl-gustav-m45-mid-shot1", "automatic/carl-gustav-m45-mid-shot3", "pistol/walther-ppq-mid-shot1"],
                speed=1.06, mud=(520, -3.5), top=(5200, 3.5), low=(130, 1.5), push=(0.42, 165, 62, 0.10), snap=0.32, lift=0.34, drive=1.7,
                bolt=((0.024, 2900, 0.03), (0.058, 2350, 0.022)), dies=0.15, boom=(0.16, 260, 1500, 0.09), loud=-8.5),
    "m4a1-s": dict(near=["rifle/ar-15-near-shot1", "rifle/ar-15-near-shot2", "rifle/ar-15-near-shot1", "rifle/ar-15-near-shot2", "rifle/ar-15-near-shot1"],
                   mid=["rifle/ar-15-mid-shot1", "rifle/ar-15-mid-shot2", "rifle/ar-15-mid-shot1"], suppressed=True, loud=-12.5),
    "ak-47": dict(near=["automatic/ak-47-near-shot1", "automatic/ak-47-near-shot2", "automatic/ak-47-near-shot3", "automatic/ak-47-near-shot4", "automatic/ak-47-near-shot2"],
                  mid=["automatic/ak-47-mid-shot1", "automatic/ak-47-mid-shot2", "automatic/ak-47-mid-shot1"],
                  speed=1.0, mud=(560, -3), top=(4200, 3), low=(115, 3), push=(0.62, 150, 48, 0.15), snap=0.40, lift=0.36, drive=2.0,
                  bolt=((0.036, 1500, 0.05), (0.088, 1250, 0.055)), boom=(0.30, 170, 1300, 0.15), loud=-7.0),
    "remington-870": dict(near=["shotgun/mossberg-near-shot1", "shotgun/nova-near-shot1", "shotgun/model-12-near-shot1", "shotgun/mossberg-near-shot2"],
                          mid=["shotgun/mossberg-mid-shot1", "shotgun/nova-mid-shot1", "shotgun/model-12-mid-shot1"],
                          speed=0.93, mud=(480, -2), top=(3600, 2), low=(95, 4.5), push=(0.95, 125, 36, 0.26), snap=0.22, lift=0.46, drive=2.3, bolt=(), boom=(0.48, 110, 950, 0.27), loud=-6.0),
    "desert-eagle": dict(near=["pistol/1911-45-near-shot1", "pistol/1911-45-near-shot2", "pistol/1911-45-near-shot1", "pistol/1911-45-near-shot2"],
                         under=["rifle/marlin-336-near-shot1", "rifle/marlin-336-near-shot2"],
                         mid=["pistol/1911-45-mid-shot1", "pistol/1911-45-mid-shot3", "rifle/marlin-336-mid-shot1"],
                         speed=0.90, mud=(620, -2.5), top=(4000, 3.5), low=(105, 4), push=(0.85, 145, 42, 0.20), snap=0.42, lift=0.40, drive=2.2,
                         bolt=((0.030, 1700, 0.04), (0.074, 1350, 0.05)), boom=(0.34, 140, 1100, 0.19), loud=-6.5),
}


def close_shot(g, rng, i):
    d = SHOTS[g]
    if d.get("suppressed"):
        return quiet_shot(d, rng, i)
    x = blast(d["near"][i % len(d["near"])])
    if "under" in d:
        x = place(0.15, (0, x, 0.8), (0.0004, dsp.lowpass(blast(d["under"][i % len(d["under"])]), 2500), 0.75))
    x = dsp.varispeed(x, d["speed"] * (1 + rng.uniform(-0.018, 0.018)))
    x = dsp.lift(x, -46, d["lift"], 0.02)
    x *= np.exp(-6.9078 * np.maximum(np.arange(len(x)) / dsp.SR - 0.025, 0) / d.get("dies", 0.24))  # Lifted, but still dying away.
    x = dsp.bell(x, d["mud"][0], d["mud"][1], 0.9)
    x = dsp.shelf(dsp.shelf(x, d["top"][0], d["top"][1], high=True), d["low"][0], d["low"][1])
    gain, high, low, t60 = d["push"]
    s = max(len(x) / dsp.SR, t60 * 1.4)
    parts = [(0, x / dsp.peak(x), 1), (0.0015, thump(s, high * (1 + rng.uniform(-0.03, 0.03)), low, t60), gain), (0.001, crack(rng), d["snap"]),
             (0.002, boom(rng, s, *d["boom"][1:]), d["boom"][0])]
    parts += [(at * (1 + rng.uniform(-0.04, 0.04)), metal(rng, pitch), level) for at, pitch, level in d["bolt"]]
    x = dsp.highpass(place(s + 0.02, *parts), 28)
    return fade(dsp.drive(x / dsp.peak(x), d["drive"]), 0, 0.04)


def quiet_shot(d, rng, i):
    """Through a suppressor: the blast becomes a soft thud and a breath of gas, and the bolt is what you notice."""
    x = blast(d["near"][i % 2])
    x = dsp.varispeed(x, 0.94 * (1 + rng.uniform(-0.02, 0.02)))
    x = dsp.squash(x, -26, 5, 0.0002, 0.02)
    t = np.arange(len(x)) / dsp.SR
    muffled = dsp.lowpass(x, 1500, 2) * np.clip(t / 0.0025, 0, 1) * np.exp(-6.9078 * np.maximum(t - 0.018, 0) / 0.13)
    muffled /= dsp.peak(muffled)
    gas = dsp.sweep_band(noise(0.20, rng), curve([(0, 5200), (0.05, 3000), (0.20, 1500)], 0.20, "exp"), 0.8) * dsp.decay(0.20, 0.13, 0.004)
    snap = crack(rng, 0.012, 3800, 0.006)
    spring = modal.ring([1180, 1770, 2390, 3620], [1, 0.8, 0.7, 0.4], [0.16, 0.14, 0.12, 0.09], 0.22, rng, 0.02)
    j = lambda at: at * (1 + rng.uniform(-0.05, 0.05))
    return place(0.26, (0, muffled, 0.95), (0.001, thump(0.12, 170, 72, 0.075), 0.50), (0.0005, gas / dsp.peak(gas), 0.42), (0, snap / dsp.peak(snap), 0.40),
                 (j(0.018), metal(rng, 2500, ring=0.035, weight=0.5), 0.20), (j(0.066), metal(rng, 2050, ring=0.045, weight=0.7), 0.07), (j(0.070), spring, 0.012))


def outdoor_tail(g, rng, i):
    """What comes back from the walls and rooftops. This is the real echo from the far microphones."""
    d = SHOTS[g]
    x = gun(d["mid"][i % len(d["mid"])], mono=False)
    x = x[onset(x.mean(1)):]
    gap = seconds(0.075)
    x = x[gap:gap + seconds(1.7)]
    x = dsp.varispeed(x, d.get("speed", 1.0) * 0.97)
    if len(x) < seconds(1.6):
        x = np.vstack([x, np.zeros((seconds(1.6) - len(x), 2))])
    slap = blast(d["near"][0])
    early = np.zeros((seconds(1.75), 2))
    for side, times in enumerate(((0.052, 0.093, 0.171), (0.061, 0.108, 0.196))):  # A small plaza answers quickly.
        for k, at in enumerate(times):
            e = dsp.lowpass(slap, 2600 - 600 * k) * 0.30 * 0.62 ** k
            early[seconds(at):seconds(at) + len(e), side] += e
    wash = dsp.through(slap, dsp.room(1.7, 1.25, rng, bright=3800, start=0.05))
    wash = wash[:seconds(1.75)] / dsp.peak(wash)
    n = min(len(x), len(early), len(wash))
    out = calm(x[:n]) / dsp.peak(x) * 0.75 + early[:n] + wash[:n] * 0.40
    if d.get("suppressed"):
        out = dsp.lowpass(out, 1700)
    t = np.arange(n) / dsp.SR
    return dsp.highpass(out, 45) * (np.clip(t / 0.02, 0, 1) * np.exp(-1.9 * t))[:, None]


def indoor_tail(g, rng, i):
    """A wooden room: close walls, warm and quickly gone."""
    d = SHOTS[g]
    echo = dsp.room(0.75, 0.42, rng, bright=4200, start=0.003, early=((0.009, 0.8), (0.014, 0.7), (0.021, 0.5), (0.032, 0.4)))
    x = dsp.through(blast(d["near"][i % len(d["near"])]), echo)
    x = dsp.bell(dsp.bell(x, 210, 5, 1.2), 430, 3, 1.4)
    if d.get("suppressed"):
        x = dsp.lowpass(x, 1900)
    return dsp.highpass(x, 60)


def distant_shot(g, rng, i):
    """Heard across the map: the crack has gone and the echo has caught up."""
    d = SHOTS[g]
    x = gun(d["mid"][i % len(d["mid"])])
    x = x[max(onset(x) - 60, 0):][:seconds(1.5)]
    x = dsp.varispeed(x / dsp.peak(x), d.get("speed", 1.0))
    x = dsp.squash(calm(x), -20, 2, 0.0005, 0.05)
    x *= np.exp(-2.2 * np.arange(len(x)) / dsp.SR)
    x = dsp.lowpass(x, 900 if d.get("suppressed") else 2300, 2)
    s = len(x) / dsp.SR
    x = place(s, (0, x / dsp.peak(x), 1), (0.003, dsp.lowpass(thump(0.35, 120, 45, 0.3), 220), 0.5))
    return fade(dsp.shelf(x, 160, 2), 0.001, 0.4)


# --- Moving parts ---

def scrape(rng, s, begin, end, teeth=0, rough=0.5):
    """Metal sliding along metal. `teeth` is how many ridges pass per second."""
    n = noise(s, rng)
    x = dsp.sweep_band(n, curve([(0, begin), (s, end)], s, "exp"), 0.55)
    wobble = np.abs(dsp.lowpass(noise(s, rng), 160, 1))
    x *= (1 - rough) + rough * wobble / wobble.mean()
    if teeth:
        x *= 0.45 + 0.55 * (0.5 + 0.5 * tone(teeth, s)) ** 3
    return x / dsp.peak(x) * np.sin(np.pi * np.clip(clock(s) / s, 0, 1)) ** 0.5


def rattle(rng, s, pitch, count, level=0.4):
    """Loose parts settling."""
    return place(s, *[(rng.uniform(0, s * 0.7), metal(rng, pitch * rng.uniform(0.8, 1.5), 0.06, 0.03, 0.15), level * rng.uniform(0.2, 1)) for _ in range(count)])


def cloth(rng, i, level=1.0):
    x = dsp.highpass(foley(f"rpg-audio/cloth{1 + i % 4}"), 260)
    return x / dsp.peak(x) * level


def real(name, speed=1.0, low=0):
    """A recorded click or latch, trimmed to its start."""
    x = foley(name)
    x = dsp.varispeed(x[max(onset(x, 0.12) - 40, 0):], speed)
    x = dsp.highpass(x, low) if low else x
    return x / dsp.peak(x)


# How each gun's metal sounds: pitch of its parts, how long they ring, how heavy and how loose they are.
FEEL = {
    "mp5": dict(pitch=2500, ring=0.040, weight=0.55, loose=2, speed=1.12),
    "m4a1-s": dict(pitch=2850, ring=0.036, weight=0.50, loose=1, speed=1.18),
    "ak-47": dict(pitch=1550, ring=0.070, weight=0.90, loose=5, speed=0.90),
    "remington-870": dict(pitch=1350, ring=0.060, weight=1.10, loose=3, speed=0.82),
    "desert-eagle": dict(pitch=1700, ring=0.065, weight=1.00, loose=1, speed=0.88),
}


def part(g, rng, i, move):
    f = FEEL[g]
    p, r, w, v = f["pitch"] * rng.uniform(0.97, 1.03), f["ring"], f["weight"], f["speed"]
    hit = lambda k=1.0, ring=1.0, weight=1.0, sharp=1.0, s=0.16: metal(rng, p * k, s, r * ring, w * weight, sharp)
    loose = lambda s, level=0.35: rattle(rng, s, p * 1.4, f["loose"], level)
    latch = lambda level: (real("rpg-audio/metalLatch", v), level)
    if move == "magazine-release":
        return place(0.14, (0, hit(1.7, 0.5, 0.25), 0.7), (0.004, real("rpg-audio/metalClick", v * 1.15), 0.45), (0.03, hit(1.3, 0.6, 0.3), 0.4))
    if move == "magazine-out":
        return place(0.34, (0, scrape(rng, 0.13, 2400 * v, 4200 * v, 90), 0.34), (0.0, hit(1.2, 0.6, 0.4), 0.35), (0.115, hit(0.8, 0.9, 0.8), 0.45), (0.10, loose(0.2), 1), (0.05, cloth(rng, i), 0.12))
    if move == "magazine-hook":  # The front lip of the magazine finds its catch.
        return place(0.16, (0, hit(1.1, 0.7, 0.7), 0.6), (0.025, scrape(rng, 0.09, 3400 * v, 2300 * v), 0.25), (0.01, loose(0.12), 0.6))
    if move == "magazine-in":
        return place(0.30, (0, scrape(rng, 0.07, 3600 * v, 2200 * v, 110), 0.30), (0.068, hit(0.72, 1.0, 1.4), 1.0), (0.070, *latch(0.55)), (0.082, hit(1.9, 0.5, 0.2), 0.55), (0.09, loose(0.16), 0.8))
    if move == "bolt-back":
        return place(0.24, (0, hit(1.4, 0.6, 0.5), 0.45), (0.004, scrape(rng, 0.085, 1700 * v, 3300 * v, 70), 0.55), (0.082, hit(0.95, 1.1, 1.0), 0.80), (0.082, *latch(0.30)))
    if move == "bolt-home":
        spring = modal.ring([1180, 1770, 2390, 3620], [1, 0.8, 0.7, 0.4], [0.22, 0.18, 0.15, 0.10], 0.3, rng, 0.02)
        return place(0.32, (0, scrape(rng, 0.032, 3000 * v, 2000 * v), 0.45), (0.030, hit(0.80, 1.4, 1.5, 1.2, 0.22), 1.1), (0.031, real("rpg-audio/metalLatch", v * 0.9), 0.55),
                     (0.047, hit(1.25, 0.9, 0.5), 0.35), (0.034, spring, 0.05 if g == "m4a1-s" else 0.015), (0.05, loose(0.18), 0.7))
    if move == "slide-back":
        return place(0.24, (0, scrape(rng, 0.09, 1900 * v, 3400 * v), 0.55), (0.004, hit(1.5, 0.5, 0.3), 0.35), (0.088, hit(0.9, 1.0, 1.1), 0.85), (0.089, *latch(0.35)))
    if move == "slide-home":
        return place(0.30, (0, scrape(rng, 0.028, 3200 * v, 2100 * v), 0.40), (0.026, hit(0.74, 1.5, 1.6, 1.2, 0.24), 1.15), (0.027, real("rpg-audio/metalClick", v), 0.5), (0.040, hit(1.6, 0.8, 0.4), 0.30))
    if move == "pump-back":
        rack = dsp.highpass(real("rpg-audio/metalLatch", 0.70), 350)
        return place(0.30, (0, hit(1.3, 0.6, 0.7), 0.60), (0.006, scrape(rng, 0.10, 1300, 2700, 60, 0.7), 0.60), (0.0, rack[:seconds(0.14)], 0.35), (0.100, hit(0.80, 1.1, 1.5), 1.0), (0.102, *latch(0.45)), (0.1, loose(0.18), 1))
    if move == "pump-forward":
        return place(0.30, (0, scrape(rng, 0.085, 2700, 1400, 60, 0.7), 0.60), (0.080, hit(0.66, 1.3, 1.8, 1.2, 0.22), 1.15), (0.081, real("rpg-audio/metalLatch", 0.78), 0.60), (0.098, hit(1.5, 0.7, 0.4), 0.45), (0.1, loose(0.15), 0.6))
    if move == "shell-in":  # A shell pushed up into the tube, past the catch.
        return place(0.26, (0, modal.struck(620, modal.BAR[:4], 0.08, rng, t60=0.03, hit=0.002, bright=4000), 0.45), (0.01, scrape(rng, 0.10, 1500, 2600), 0.35),
                     (0.105, hit(1.5, 0.7, 0.6), 0.8), (0.107, real("rpg-audio/metalClick", 0.95), 0.6), (0.12, scrape(rng, 0.05, 2600, 3600), 0.14))
    if move == "dry":
        return place(0.12, (0, hit(1.9, 0.45, 0.35), 0.9), (0.001, real("rpg-audio/metalClick", v * 1.2), 0.5))
    if move == "draw":
        return place(0.55, (0, cloth(rng, i), 0.55), (0.06, real(f"rpg-audio/beltHandle{1 + i % 2}", 0.9), 0.20), (0.16, loose(0.25), 1.2), (0.27, hit(0.85, 0.7, 1.0), 0.50), (0.30, cloth(rng, i + 1), 0.25), (0.36, hit(1.3, 0.6, 0.4), 0.28))
    raise KeyError(move)


def thicken(x):
    """Rounds off the sharpest points, so small parts sound solid instead of clicky."""
    return dsp.drive(x / dsp.peak(x), 2.4)


NAMES = {"mp5": "MP5", "m4a1-s": "M4A1-S", "ak-47": "AK-47", "remington-870": "Remington 870", "desert-eagle": "Desert Eagle"}
MOVES = {
    "magazine-release": "Magazine catch", "magazine-out": "Magazine out", "magazine-hook": "Magazine hooks in", "magazine-in": "Magazine seats",
    "bolt-back": "Bolt pulled back", "bolt-home": "Bolt slams home", "slide-back": "Slide back", "slide-home": "Slide home",
    "pump-back": "Pump back", "pump-forward": "Pump forward", "shell-in": "Shell pushed in", "dry": "Empty click", "draw": "Drawn"}
LONG = ["magazine-release", "magazine-out", "magazine-in", "bolt-back", "bolt-home", "dry", "draw"]
PARTS = {"mp5": LONG, "m4a1-s": LONG, "ak-47": LONG[:2] + ["magazine-hook"] + LONG[2:],
         "remington-870": ["pump-back", "pump-forward", "shell-in", "dry", "draw"],
         "desert-eagle": ["magazine-release", "magazine-out", "magazine-in", "slide-back", "slide-home", "dry", "draw"]}
REACH = {"mp5": 85, "m4a1-s": 45, "ak-47": 110, "remington-870": 115, "desert-eagle": 105}

for _g, _n in NAMES.items():
    _loud = SHOTS[_g]["loud"]
    sound(f"weapons/{_g}/fire", f"{_n}, shot", group=_g, variants=len(SHOTS[_g]["near"]), bus="weapons", loud=_loud, near=4, far=REACH[_g], pitch=0.02, priority=9)(lambda rng, i, g=_g: close_shot(g, rng, i))
    sound(f"weapons/{_g}/tail-open", f"{_n}, outdoor echo", group=_g, variants=3, bus="weapons", loud=_loud - 11, near=6, far=REACH[_g], pitch=0.03, priority=6)(lambda rng, i, g=_g: outdoor_tail(g, rng, i))
    sound(f"weapons/{_g}/tail-inside", f"{_n}, indoor echo", group=_g, variants=2, bus="weapons", loud=_loud - 8, near=5, far=REACH[_g] * 0.7, pitch=0.03, priority=6)(lambda rng, i, g=_g: indoor_tail(g, rng, i))
    sound(f"weapons/{_g}/distant", f"{_n}, from across the map", group=_g, variants=3, bus="weapons", loud=_loud - 5, near=20, far=REACH[_g] * 1.3, pitch=0.03, priority=7)(lambda rng, i, g=_g: distant_shot(g, rng, i))
    for _m in PARTS[_g]:
        sound(f"weapons/{_g}/{_m}", f"{_n}: {MOVES[_m].lower()}", group=_g, variants=2, bus="weapons", loud=-19 if _m not in ("draw", "dry", "magazine-release", "magazine-hook") else -23,
              near=1.2, far=16, pitch=0.02, priority=6, window=0.05)(lambda rng, i, g=_g, m=_m: thicken(part(g, rng, i, m)))


@sound("weapons/turn-over", "Turning a gun in the light", group="shared", variants=3, bus="weapons", loud=-28, near=1, far=8, pitch=0.04)
def _(rng, i):
    return place(0.6, (0, cloth(rng, i), 0.7), (0.12, rattle(rng, 0.35, 2600, 4), 0.7), (0.25, real(f"rpg-audio/handleSmallLeather{'' if i % 2 else '2'}"), 0.35))


@sound("weapons/near-miss", "A shot that just missed you", group="shared", variants=4, bus="weapons", loud=-15, near=1.5, far=9, pitch=0.05, priority=7)
def _(rng, i):
    x = blade(f"flyby/crossbow-bolt-pass-{1 + i % 3}")
    c = int(np.argmax(dsp.follow(x, 0.002, 0.01)))
    x = x[max(c - seconds(0.09), 0):c + seconds(0.16)]
    x = dsp.varispeed(fade(x / dsp.peak(x), 0.03, 0.06), 1.35 + 0.1 * i)
    snap = crack(rng, 0.02, 2200, 0.010)
    return place(0.22, (0, dsp.highpass(x, 700), 0.8), (0.060, snap / dsp.peak(snap), 0.7))


# --- Cartridge cases landing ---

def bounces(rng, first, count, shrink):
    at, gap, level, out = 0.0, first * rng.uniform(0.85, 1.15), 1.0, []
    for _ in range(count):
        out.append((at, level))
        at += gap
        gap *= shrink * rng.uniform(0.8, 1.15)
        level *= rng.uniform(0.42, 0.62)
    return out


def brass(rng, surface):
    """A brass tube lands on its rim, its side, then rolls. Each touch rings it differently."""
    base = 3350 * rng.uniform(0.94, 1.06)
    ring = {"stone": 0.30, "wood": 0.17, "metal": 0.34, "soft": 0.05}[surface]
    parts = []
    for k, (at, level) in enumerate(bounces(rng, 0.17, {"stone": 5, "wood": 4, "metal": 5, "soft": 2}[surface], 0.62)):
        side = rng.uniform(0.9, 1.12)
        parts.append((at, modal.struck(base * side, modal.TUBE[:5], 0.35, rng, t60=ring * rng.uniform(0.6, 1.1), damping=0.45, tilt=rng.uniform(-0.1, 0.5), hit=0.0004, hit_gain=0.5, bright=15000), level))
        if surface == "wood":
            parts.append((at, modal.struck(rng.uniform(420, 560), modal.BAR[:4], 0.08, rng, t60=0.05, hit=0.0015, bright=4000), level * 0.55))
        if surface == "metal":
            parts.append((at, modal.struck(rng.uniform(900, 1100), modal.PLATE[:8], 0.25, rng, t60=0.2, hit=0.0006), level * 0.35))
        if surface == "soft":
            parts.append((at, dsp.lowpass(modal.knock(0.004, rng, 1800, 120), 1500) * 3, level * 0.7))
    if surface in ("stone", "metal"):
        roll = modal.grit(0.22, rng, 160, 12000, 3000, 0.002, np.linspace(1, 0, seconds(0.22)) ** 2)
        parts.append((parts[-1][0], roll / (dsp.peak(roll) + 1e-9), 0.05))
    return place(0.95, *parts)


def hull(rng, surface):
    """A plastic shotgun shell: a hollow tick with a little brass at one end."""
    parts = []
    for k, (at, level) in enumerate(bounces(rng, 0.19, {"stone": 4, "wood": 4, "metal": 4, "soft": 2}[surface], 0.6)):
        parts.append((at, modal.struck(rng.uniform(820, 1050), np.array([1, 1.9, 2.7, 4.1, 5.6]), 0.1, rng, t60=0.035, damping=0.3, tilt=0.4, hit=0.0010, hit_gain=0.8, bright=6000), level))
        if k % 2 == 0 and surface != "soft":
            parts.append((at + 0.001, modal.struck(2700 * rng.uniform(0.95, 1.05), modal.TUBE[:4], 0.15, rng, t60=0.09, hit=0.0004), level * 0.30))
        if surface == "wood":
            parts.append((at, modal.struck(rng.uniform(300, 380), modal.BAR[:4], 0.08, rng, t60=0.05, hit=0.0015, bright=3000), level * 0.6))
        if surface == "metal":
            parts.append((at, modal.struck(rng.uniform(700, 900), modal.PLATE[:8], 0.25, rng, t60=0.18), level * 0.35))
    return place(0.9, *parts)


for _kind, _make, _title in (("brass", brass, "Brass case"), ("hull", hull, "Shotgun shell")):
    for _s, _on in (("stone", "stone"), ("wood", "wood"), ("metal", "metal"), ("soft", "a rug")):
        sound(f"weapons/cases/{_kind}-{_s}", f"{_title} on {_on}", group="shared", variants=4, bus="weapons", loud=-26 if _s != "soft" else -31, near=1.0, far=12, pitch=0.05,
              priority=2, window=0.05)(lambda rng, i, make=_make, s=_s: make(rng, s))


# --- Knife and mallet ---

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
