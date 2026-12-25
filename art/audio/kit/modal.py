"""Struck objects, built the way they really ring: a short knock that sets a handful of tones going."""
import numpy as np

from .dsp import SR, bandpass, clock, lowpass, noise, seconds


def ring(freqs, gains, t60s, s, rng, spread=0.0):
    """Decaying tones. `spread` detunes each a little, so no two hits are the same."""
    t, out = clock(s), np.zeros(seconds(s))
    for f, g, d in zip(freqs, gains, t60s):
        f = f * (1 + rng.normal(0, spread))
        if f > SR * 0.45:
            continue
        out += g * np.exp(-6.9078 * t / max(d, 1e-3)) * np.sin(2 * np.pi * f * t + rng.uniform(0, 0.6))
    return out


def knock(length, rng, bright=8000, low=80):
    """The contact itself. Harder things touch for a shorter time and sound brighter."""
    n = seconds(length)
    x = noise(length * 3, rng)
    x[:] *= np.concatenate([np.hanning(2 * n)[n:] if n else [], np.zeros(max(len(x) - n, 0))])[:len(x)]
    return bandpass(x, low, bright, 1)


# Relative tones of simple shapes.
BAR = np.array([1, 2.756, 5.404, 8.933, 13.34, 18.64])          # A free metal or wooden bar.
PLATE = np.array([1, 1.59, 2.14, 2.30, 2.65, 2.92, 3.16, 3.50, 3.60, 4.06, 4.15, 4.83])  # A thin sheet.
SHELL = np.array([1, 2.0, 2.4, 3.0, 4.2, 5.4, 6.8, 8.2])        # Bells, pots and cups.
TUBE = np.array([1, 2.62, 4.95, 7.85, 11.3, 15.2])              # Short open tubes, such as cartridge cases.


def struck(base, shape, s, rng, t60=0.4, damping=1.0, tilt=0.7, spread=0.012, hit=0.0008, hit_gain=0.5, bright=9000):
    """A knock plus ringing. `damping` makes high tones die sooner, `tilt` makes them quieter."""
    f = base * shape
    gains = shape ** -tilt * (0.6 + 0.8 * rng.random(len(shape)))
    out = ring(f, gains, t60 / shape ** damping, s, rng, spread)
    out /= np.abs(out).max() + 1e-9
    k = knock(hit, rng, bright)
    out[:len(k)] += k[:len(out)] / (np.abs(k).max() + 1e-9) * hit_gain
    return out


def grit(s, rng, rate, bright=7000, low=600, grain=0.004, shape=None):
    """Many tiny random clicks: gravel, straw, splinters, small parts moving."""
    n = seconds(s)
    hits = (rng.random(n) < rate / SR).astype(float) * rng.exponential(1, n)
    if shape is not None:
        hits *= shape
    g = seconds(grain)
    grain_shape = np.exp(-np.arange(g) / (g / 5)) * rng.standard_normal(g)
    x = np.convolve(hits, grain_shape)[:n]
    return lowpass(bandpass(x, low, bright, 1), bright)
