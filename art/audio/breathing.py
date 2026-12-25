"""A Hunter who has run too far. Real people, out of breath, one breath at a time.

The game decides when each one comes: `game/audio/breathing.h` lets them follow each other faster and louder the less
breath is left. So a breath in and a breath out are separate sounds, about half a second long, and no two in a row are the same.
"""
import numpy as np
from scipy import signal

from kit import dsp
from kit.bank import sound
from kit.dsp import SR, fade, seconds
from kit.sources import take

# The recording, where it is silent, and where each breath begins and ends. The long ones are cut in two.
VOICES = {
    "man": dict(file="320258", quiet=(15.3, 16.4), speed=1.03,
                into=[(7.42, 8.06), (11.24, 11.98), (13.66, 14.30), (1.40, 2.06), (6.45, 7.12)], out=[(8.13, 8.75), (12.13, 12.80), (14.38, 15.00), (2.10, 2.62), (4.08, 4.62)]),
    "woman": dict(file="513407", quiet=(11.6, 13.4), speed=1.0,
                  into=[(3.70, 4.30), (4.30, 4.95), (7.95, 8.60), (8.55, 9.20)], out=[(5.04, 5.72), (9.74, 10.46), (1.42, 2.08)]),
}


def without_hiss(x, quiet):
    """Takes the noise of the microphone out, learned from where nobody breathes."""
    size = dict(nperseg=1024, noverlap=768)
    _, _, S = signal.stft(x, SR, **size)
    _, _, Q = signal.stft(quiet, SR, **size)
    floor = np.sqrt((np.abs(Q) ** 2).mean(1, keepdims=True))
    keep = np.clip(1 - (1.8 * floor / (np.abs(S) + 1e-9)) ** 2, 0.03, 1)
    _, y = signal.istft(S * signal.convolve2d(keep, np.ones((3, 5)) / 15, mode="same", boundary="symm"), SR, **size)
    return y[:len(x)]


def breath(who, way, i):
    v = VOICES[who]
    whole = take("freesound", f"{v['file']}.flac")
    a, b = v[way][i % len(v[way])]
    x = without_hiss(whole[seconds(max(a - 0.1, 0)):seconds(b + 0.1)], whole[seconds(v["quiet"][0]):seconds(v["quiet"][1])])[seconds(0.1):][:seconds(b - a)]
    x = dsp.varispeed(dsp.highpass(x, 160), v["speed"])
    # A breath in swells and stops. A breath out comes all at once and runs dry.
    x = fade(x, 0.16, 0.07) if way == "into" else fade(x, 0.03, 0.30)
    x = dsp.lift(x / dsp.peak(x), -24, 0.25, 0.05)
    return x / dsp.peak(x)


for _who, _v in VOICES.items():
    for _way, _name, _loud in (("into", "in", -29), ("out", "out", -27)):
        sound(f"breath/{_who}-{_name}", f"A {_who} out of breath breathes {_name}", group="breath", variants=len(_v[_way]), bus="steps", loud=_loud, near=1.6, far=28, pitch=0.03,
              priority=4)(lambda rng, i, who=_who, way=_way: breath(who, way, i))
