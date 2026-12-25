"""A person whistling, made from recordings of people whistling.

A whistle is one clean tone with a little breath around it. `Syllable` takes a real one apart: how the pitch moved, and
the breathing, wavering loudness around that pitch. `sing` then puts it back together at any pitch and length, so our
own tunes keep the breath of a real person.
"""

import numpy as np
from scipy.ndimage import gaussian_filter1d

from . import dsp
from .dsp import SR, noise, seconds
from .sources import remembered, take

# (recording, start, end) in seconds.
SYLLABLES = {
    "flick": ("Human_whistling.ogg", 0.165, 0.350),   # A quick one, going up.
    "hoo": ("Human_whistling.ogg", 0.465, 0.660),     # Short and a little lower.
    "over": ("Human_whistling.ogg", 0.715, 1.420),    # Up, over and down again.
    "soft": ("Soft_whistle.ogg", 0.205, 0.560),
    "held": ("Soft_whistle.ogg", 2.020, 2.980),
    "down": ("Soft_whistle.ogg", 4.000, 4.860),       # A long way down.
    "whit": ("Wolf_whistle.ogg", 1.105, 1.370),       # Up, and stops.
    "warm": ("Unidentified_Tune.ogg", 1.660, 2.215),  # One held note.
    "tap": ("Unidentified_Tune.ogg", 1.195, 1.300),   # One short note.
    "push": ("Unidentified_Tune.ogg", 4.140, 4.515),
}
STEP = 96  # Pitch is measured every 2 ms.


@remembered
def _taken_apart(name):
    file, a, b = SYLLABLES[name]
    x = dsp.highpass(take("whistling", file)[seconds(a):seconds(b)], 500)
    n, size = 1024, 1 << 14
    padded = np.pad(x, n // 2)
    f = np.fft.rfftfreq(size, 1 / SR)
    near = (f > 650) & (f < 2600)
    pitch, strength = [], []
    for i in range(0, len(x), STEP):
        s = np.abs(np.fft.rfft(padded[i:i + n] * np.hanning(n), size)) * near
        k = int(np.argmax(s))
        pitch.append(f[k])
        strength.append(s[k])
    pitch, strength = np.array(pitch), np.array(strength)
    good = strength > strength.max() * 10 ** (-24 / 20)  # Where it is nearly silent, the pitch is a guess.
    at = np.arange(len(pitch))
    pitch = np.exp(np.interp(at, at[good], np.log(pitch[good])))
    pitch = np.exp(gaussian_filter1d(np.log(pitch), 4, mode="nearest"))
    f0 = np.interp(np.arange(len(x)), at * STEP, pitch)
    turn = np.exp(-2j * np.pi * np.cumsum(f0) / SR)
    around = x * turn                                    # The tone now stands still at 0 Hz, with its breath around it.
    around = dsp.lowpass(around.real, 320, 2) + 1j * dsp.lowpass(around.imag, 320, 2)
    around /= np.abs(around).max()
    around.setflags(write=False)
    return f0, around


def _stretched(x, n):
    at = np.linspace(0, len(x) - 1, n)
    k = np.arange(len(x))
    if np.iscomplexobj(x):
        return np.interp(at, k, x.real) + 1j * np.interp(at, k, x.imag)
    return np.interp(at, k, x)


def _voice(around, f, rng, air, edge):
    n = len(f)
    turn = 2 * np.pi * np.cumsum(f) / SR
    size = np.abs(around)
    x = (around * np.exp(1j * turn)).real + 0.022 * size * np.sin(2 * turn + 0.4)
    # The recordings lost their top end. Breath over the lips puts it back, and it is what tells ears where a sound is.
    fresh = lambda: noise(n / SR + 0.01, rng)[:n]
    hiss = dsp.sweep_band(fresh(), f * 2.6, 0.9)[:n] * 0.6 + dsp.bandpass(fresh(), 3200, 11000) * 0.7
    x += hiss * dsp.follow(size, 0.004, 0.02) * 0.075 * air
    t = (np.arange(n) - int(np.argmax(size > 0.25))) / SR
    x += dsp.bandpass(fresh(), 1800, 10000) * np.where(t >= 0, np.exp(-np.maximum(t, 0) / 0.007), 0) * 0.16 * edge
    return dsp.fade(x, 0.002, 0.012)


def _glide(points, n, quick=14):
    """Lips slide from note to note."""
    at, hz = zip(*points)
    f = np.interp(np.arange(n) / SR, at, np.log(hz))
    return np.exp(dsp.lowpass(np.pad(f, 2400, mode="edge"), quick, 1)[2400:-2400])


def sing(name, rng, length=None, pitch=None, by=0.0, air=1.0, edge=1.0):
    """One syllable. `pitch` is a list of (seconds, Hz) to replace its own. `by` shifts its own, in semitones."""
    f0, around = _taken_apart(name)
    n = seconds(length) if length else len(f0)
    f = _glide(pitch, n) if pitch else _stretched(f0, n) * 2 ** (by / 12)
    return _voice(_stretched(around, n), f, rng, air, edge)


def phrase(notes, rng, air=0.8):
    """Several notes in one breath: (start, length, Hz, loudness 0 to 1). Vibrato arrives late on long notes."""
    end = max(a + l for a, l, _, _ in notes)
    n = seconds(end + 0.06)
    _, held = _taken_apart("held")
    calm = held[seconds(0.10):seconds(0.85)]
    calm = calm / np.maximum(gaussian_filter1d(np.abs(calm), 1500), 1e-3)  # Its small unevenness, without its shape.
    loop, lap = [], 2400
    while sum(map(len, loop)) < n + lap:
        loop.append(calm if len(loop) % 2 == 0 else calm[::-1])
    texture = loop[0]
    for part in loop[1:]:
        ramp = np.sqrt(np.linspace(0, 1, lap))
        texture = np.concatenate([texture[:-lap], texture[-lap:] * ramp[::-1] + part[:lap] * ramp, part[lap:]])
    while len(texture) < n:
        texture = np.concatenate([texture, texture])
    points, loud, wave = [(0, notes[0][2] * 0.90)], [(0, 0.0)], np.zeros(n)
    t = np.arange(n) / SR
    for k, (a, l, hz, s) in enumerate(notes):
        points += [(a + 0.035, hz), (max(a + l - 0.03, a + 0.04), hz)]
        joined = k + 1 < len(notes) and notes[k + 1][0] - (a + l) < 0.03
        loud += [(a + 0.045, s), (max(a + l - 0.05, a + 0.05), s * 0.82), (a + l - 0.005, s * (0.55 if joined else 0.0))]
        wave += 0.011 * np.clip((t - a - 0.28) / 0.25, 0, 1) * (t < a + l)
    f = _glide(sorted(points), n) * (1 + wave * np.sin(2 * np.pi * 5.6 * t + 0.6 * np.sin(2 * np.pi * 0.7 * t)))
    at, level = zip(*sorted(loud))
    return _voice(texture[:n] * gaussian_filter1d(np.interp(t, at, level, right=0), 300), f, rng, air, 0.5)
