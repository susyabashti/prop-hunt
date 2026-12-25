"""A small orchestra: recorded single notes, played from a score.

A score is a list of notes (beat, pitch, length in beats, strength 0 to 1). Pitches are names such as "F#3", where C4 is
middle C. Each player picks the closest recording, tunes it, and never plays the same recording twice in a row.
"""
import re
from functools import lru_cache

import numpy as np

from . import dsp
from .dsp import SR, seconds
from .sources import fetch, path, take

STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
NAME = re.compile(r"(?<![A-Za-z])([A-G])(#?)(-?\d)(?![0-9])")


def midi(name):
    if not isinstance(name, str):
        return name
    m = re.fullmatch(r"([A-G])([#b]?)(-?\d)", name)
    return STEPS[m[1]] + {"#": 1, "b": -1, "": 0}[m[2]] + 12 * (int(m[3]) + 1)


def hertz(m):
    return 440 * 2 ** ((m - 69) / 12)


def heard_pitch(x, guess, near=(-12, 0, 12, 24), wide=0.7):
    """How far the recording is from `guess`, in semitones, within `wide` of each of the `near` offsets."""
    a = int(np.argmax(np.abs(x))) + seconds(0.03)
    w = x[a:a + seconds(0.4)]
    if len(w) < seconds(0.08):
        w = x[:seconds(0.4)]
    n = 1 << 18
    spec = np.abs(np.fft.rfft(w * np.hanning(len(w)), n))
    spec = np.sqrt(spec / (spec.max() + 1e-12))
    best = (-99, 0)
    for offset in near:
        for d in np.arange(-wide, wide + 0.01, 0.05):
            f = hertz(guess + offset + d)
            on = sum(spec[int(round(f * h * n / SR))] * 0.8 ** (h - 1) for h in range(1, 7) if f * h < 20000)
            off = sum(spec[int(round(f * (h + 0.5) * n / SR))] * 0.8 ** h for h in range(0, 6) if f * (h + 0.5) < 20000)  # An octave too low hits every other one.
            score = on - (0.8 * off if len(near) > 1 else 0)
            if score > best[0]:
                best = (score, offset + d)
    return best[1]


def begin(x, share=0.04):
    return max(int(np.argmax(np.abs(x) > dsp.peak(x) * share)) - 40, 0)


class Player:
    """One instrument. `pattern` picks its files; `v` and `rr` in the names are strength and repeats."""

    def __init__(self, library, folder, pattern=r".*", tuned=True, octave=None, body=0.25, depth=None):
        self.library, self.folder, self.tuned, self.body = library, folder, tuned, body
        self.depth = depth or (22 if tuned else 14)  # dB between the softest and the loudest playing.
        root = fetch(library) / folder
        names = sorted(f.name for f in root.iterdir() if f.suffix == ".wav" and re.search(pattern, f.name))
        assert names, f"{folder} has nothing like {pattern}"
        self.notes = []
        for name in names:
            v = re.search(r"_vl?(\d+)", name)
            strength = int(v[1]) if v else {"pp": 1, "p": 1, "soft": 1, "mp": 2, "med": 2, "medium": 2, "mf": 3, "f": 4, "loud": 4, "ff": 5, "fff": 6}.get((re.search(r"_(pp|p|mp|mf|fff|ff|f|soft|medium|med|loud)[_\d.]", name) or [0, "mf"])[1], 2)
            pitch = None
            if tuned:
                m = NAME.search(name.replace("_", " "))
                pitch = midi(m[1] + m[2] + m[3])
            self.notes.append([pitch, strength, name])
        if tuned:
            self.shift = octave if octave is not None else self._octave()
            for n in self.notes:
                n[0] += self.shift
        self.turn = 0

    def _octave(self):
        """Libraries disagree about which octave middle C is in, so listen to a few notes and let them vote."""
        some = self.notes[:: max(1, len(self.notes) // 9)]
        votes = [12 * round(heard_pitch(self._raw(n[2]), n[0]) / 12) for n in some]
        return max(set(votes), key=votes.count)

    @lru_cache(maxsize=400)
    def _raw(self, name):
        x = take(self.library, f"{self.folder}/{name}", counts=False)  # play() counts the ones that are heard.
        return x[begin(x):]

    @lru_cache(maxsize=100)
    def _cents(self, pitch):
        """How sharp this note was recorded. The middle of all its takes, because short notes are hard to measure."""
        return float(np.median([heard_pitch(self._raw(n[2]), pitch, (0,)) for n in self.notes if n[0] == pitch]))

    @lru_cache(maxsize=1500)
    def _note(self, name, pitch, want):
        x = self._raw(name)
        if self.tuned:
            x = dsp.semitones(x, want - pitch - self._cents(pitch))
        elif want:
            x = dsp.semitones(x, want)
        loud = np.sqrt(np.mean(x[:seconds(self.body)] ** 2))
        return x / (loud + 1e-9) * 0.1

    def play(self, pitch, length, strength, rng, release=0.12):
        """`pitch` for drums is a shift in semitones."""
        self.turn += 1
        want = midi(pitch) if self.tuned else (pitch or 0)
        if self.tuned:
            near = min(abs(n[0] - want) for n in self.notes)
            pool = [n for n in self.notes if abs(n[0] - want) == near]
        else:
            pool = self.notes
        layers = sorted({n[1] for n in pool})
        layer = layers[min(int(strength * len(layers)), len(layers) - 1)]
        pool = [n for n in pool if n[1] == layer]
        n = pool[self.turn % len(pool)]
        path(self.library, f"{self.folder}/{n[2]}")
        x = self._note(n[2], n[0], want)
        keep = min(len(x), seconds(length + release))
        x = x[:keep].copy()
        r = min(seconds(release), keep)
        x[-r:] *= np.linspace(1, 0, r) ** 2
        return x * dsp.db(-self.depth * (1 - strength) + rng.uniform(-0.8, 0.8))


def notes(text, step=0.5, strength=0.7, hold=0.9, shift=0):
    """Reads a line of music. Each word lasts one `step`: a pitch, '.' for silence, '-' to hold, '!' after a pitch for an
    accent, '?' for a softer note, and '+' joins pitches into a chord. Bars may be separated with '|'."""
    out, beat = [], 0.0
    for word in text.replace("|", " ").split():
        if word == "-":
            for n in out[::-1]:
                if n[0] != last:
                    break
                n[2] += step
        elif word != ".":
            s = strength + (0.2 if "!" in word else 0) - (0.22 if "?" in word else 0)
            last = beat
            for p in word.strip("!?").split("+"):
                out.append([beat, (midi(p) + shift) if re.match("[A-G]", p) else float(p), step * hold, min(max(s, 0.05), 1)])
        beat += step
    return [tuple(n) for n in out]


def later(score, beats):
    return [(b + beats, *rest) for b, *rest in score]


def repeat(score, every, times):
    return [n for k in range(times) for n in later(score, k * every)]


def softer(score, by):
    return [(b, p, l, min(max(s * by, 0.02), 1)) for b, p, l, s in score]


def swell(score, points):
    """Changes strength along the way. `points` are (beat, factor)."""
    b0, f0 = zip(*points)
    return [(b, p, l, min(max(s * float(np.interp(b, b0, f0)), 0.02), 1)) for b, p, l, s in score]


class Piece:
    """Everything that plays together: parts with a seat, a level and a share of the hall."""

    def __init__(self, bpm, beats, rng, tail=3.0, loose=0.006):
        self.beat, self.rng, self.loose = 60 / bpm, rng, loose
        self.n = seconds(beats * self.beat)
        self.dry = np.zeros((self.n + seconds(tail + 6), 2))
        self.wet = np.zeros_like(self.dry)
        self.tail = tail
        self.seated = set()

    def add(self, x, at, gain=1.0, pan=0.0, hall=0.25):
        a = seconds(at)
        if a < 0:
            x, a = x[-a:], 0
        x = x[:len(self.dry) - a]
        if x.ndim == 1:
            s = (pan + 1) * np.pi / 4
            x = np.stack([x * np.cos(s), x * np.sin(s)], 1) * 1.2
        self.dry[a:a + len(x)] += x * gain
        self.wet[a:a + len(x)] += x * gain * hall

    def part(self, player, score, level=0.0, pan=0.0, hall=0.25, release=0.12, early=0.0, eq=None):
        if id(player) not in self.seated:  # Every piece starts from the first take, whatever was played before it.
            self.seated.add(id(player))
            player.turn = 0
        bus = np.zeros(len(self.dry))
        for beat, pitch, length, strength in score:
            x = player.play(pitch, length * self.beat, strength, self.rng, release)
            a = max(seconds(beat * self.beat - early + self.rng.normal(0, self.loose)), 0)
            x = x[:len(bus) - a]
            bus[a:a + len(x)] += x
        self.add(eq(bus) if eq else bus, 0, dsp.db(level), pan, hall)

    def mix(self, loop=False, size=1.5, bright=5200):
        echo = dsp.room(size * 1.3, size, np.random.default_rng(7), bright=bright, early=((0.013, 0.5), (0.021, 0.42), (0.034, 0.35), (0.049, 0.25)), start=0.012)
        wet = np.stack([dsp.through(self.wet[:, e], echo[:, e])[:len(self.dry)] for e in range(2)], 1)
        x = dsp.highpass(self.dry + wet, 32)
        if loop:  # What still rings at the end belongs over the beginning.
            out = x[:self.n].copy()
            rest = x[self.n:]
            out[:len(rest)] += rest[:self.n]
            return out
        return dsp.fade(x[:self.n + seconds(self.tail)], 0, min(self.tail, 1.5))
