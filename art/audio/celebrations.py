"""The tiny celebration of a new level: a drum roll while the old badge comes loose, and a fanfare from the moment the new
one locks in. In the key of the other music. All three of them hit on the same beats, HITS, and so does the picture: whoever
changes the beats has to change kHits in game/ui/level_up.cpp.
"""
import numpy as np

from actions import boing, confetti, glitter
from impacts import cork, unit
from kit import dsp
from kit.band import Piece, later, notes
from kit.sources import take
from players import HIT, drum, roll, who

BPM = 136
HITS = (0.0, 1.0, 1.5, 2.0)                        # In beats after the badge has locked. The last one is the big one.
CHORDS = (("A", "C#", "E"), ("D", "F#", "A"), ("E", "G#", "B"), ("A", "C#", "E"))


def clap(rng, k, people=1.0):
    """Six people clapping once, not quite together."""
    out = [(rng.uniform(0, 0.022), unit(dsp.varispeed(take("percussion", f"{HIT}Claps/Clap_rr{1 + (k + j) % 6}.wav"), rng.uniform(0.92, 1.12))), 0.6 * people) for j in range(3)]
    return dsp.place(0.5, *out)


def gliss(first, steps, begins, ends, a, b, length=1.5):
    """A run up the scale of A major, faster and louder."""
    scale = [0, 2, 4, 5, 7, 9, 11]
    out = []
    for k in range(steps):
        share = (k / steps) ** 0.85
        out.append((begins + (ends - begins) * share, first + 12 * (k // 7) + scale[k % 7], length, a + (b - a) * k / steps))
    return out


def ends_on(p, player, hits, lengths, strength, level, pan, hall, **more):
    p.part(who(player), [(b, n, l, min(strength + 0.08 * k, 1)) for k, (b, names, l) in enumerate(zip(HITS_AT(p), hits, lengths)) for n in names.split("+")], level, pan, hall, **more)


def HITS_AT(p):
    return [p.lock + b for b in HITS]


def begin(rng, locked, beats=5.0, tail=1.4):
    p = Piece(BPM, locked * BPM / 60 + beats, rng, tail=tail, loose=0.003)
    p.lock = locked / p.beat                       # The beat on which the badge locks.
    return p


def party(p, rng, level=0.0, late=0.0):
    """Paper out of a cannon, on the last hit."""
    at = (p.lock + 2) * p.beat
    p.add(cork(rng, 0.8), at - 0.01, dsp.db(level - 10), -0.35, 0.3)
    p.add(cork(rng, 1.15), at + 0.09 + late, dsp.db(level - 13), 0.4, 0.3)
    p.add(confetti(rng, 1.2), at, dsp.db(level - 13), 0.0, 0.3)
    p.add(glitter(rng, 0.9, 18), at + 0.10, dsp.db(level - 22), 0.25, 0.6)


def royal(rng, locked):
    """Trumpets, horns and drums, with far too much pomp for one badge."""
    p = begin(rng, locked)
    t = p.lock
    p.part(who("snare"), roll(0.1, t - 0.1, 0.15, 0.85) + [(t + b, 0, 1, 0.9) for b in HITS] + roll(t + 0.5, 0.5, 0.3, 0.5, 0.25), -11, 0.05, 0.3)
    p.part(who("timpani"), [(t - 1, "E2", 0.5, 0.6), (t - 0.5, "E2", 0.5, 0.75), (t, "A2", 1, 0.95), (t + 1, "D3", 0.5, 0.8), (t + 1.5, "E2", 0.5, 0.85), (t + 2, "A2", 3, 1)], -7, 0.1, 0.35)
    ends_on(p, "trumpet", ("A4+C#5+E5", "A4+D5+F#5", "B4+E5+G#5"), (0.7, 0.4, 0.4), 0.82, -8, 0.2, 0.32)
    p.part(who("trumpet"), later(notes("E4 E4 E4", 1 / 3, 0.72, 0.6), t - 1), -10, 0.2, 0.3)
    p.part(who("trumpet-long"), [(t + 2, n, 1.7, 0.95) for n in ("C#5", "E5", "A5")], -9, 0.2, 0.35, early=0.03)
    p.part(who("horn"), [(t, "A3", 0.9, 0.8), (t, "E4", 0.9, 0.8), (t + 2, "C#4", 1.9, 0.9), (t + 2, "A4", 1.9, 0.9)], -9, -0.35, 0.35, early=0.03)
    ends_on(p, "trombone", ("A2+E3", "D3+A3", "E3+B3", "A2+E3+A3"), (0.6, 0.4, 0.4, 1.4), 0.8, -10, 0.35, 0.3)
    ends_on(p, "tuba", ("A1", "D2", "E2", "A1"), (0.6, 0.4, 0.4, 1.2), 0.8, -12, 0.4, 0.25)
    p.part(who("xylophone"), gliss(76, 8, t - 1, t, 0.4, 0.75) + later(notes("A6 E6 A6 C#7 A6 C#7 E7", 0.25, 0.65, 1.5), t + 2.25), -14, 0.4, 0.4)
    p.part(who("glockenspiel"), [(t + 2, "A6", 3, 0.7), (t + 2, "E6", 3, 0.6)], -16, -0.3, 0.5)
    p.part(who("crash"), [(t, 0, 1.5, 0.6), (t + 2, 0, 4, 0.85)], -14, 0.0, 0.4)
    party(p, rng)
    return p.mix(size=1.2)


def toybox(rng, locked):
    """The props' own band: xylophone, bells, harp, plucked strings, clapping, and a spring at the end."""
    p = begin(rng, locked)
    t = p.lock
    p.part(who("harp"), gliss(57, 16, 0.3, t, 0.4, 0.8, 2.0), -9, -0.3, 0.4)
    p.part(who("xylophone"), gliss(69, 12, t - 1.6, t, 0.35, 0.75) + [(t + b, n, 1.5, 0.85) for b, w in zip(HITS, ("E6", "F#6", "G#6", "A6+E6")) for n in w.split("+")]
           + later(notes("E6 . A6 E6 A6 C#7", 0.25, 0.7, 1.5), t + 2.25), -9, 0.3, 0.35)
    p.part(who("glockenspiel"), [(t + b, n, 2, 0.7) for b, n in zip(HITS, ("E6", "F#6", "G#6", "A6"))] + [(t + 2, "C#7", 3, 0.6)], -14, -0.25, 0.5)
    p.part(who("marimba"), [(t + b, n, 1, 0.8) for b, w in zip(HITS, ("A3+C#4+E4", "A3+D4+F#4", "B3+E4+G#4", "A3+C#4+E4+A4")) for n in w.split("+")], -9, -0.1, 0.3)
    ends_on(p, "violin", ("C#5+E5", "D5+F#5", "E5+G#5", "C#5+E5+A5"), (0.6,) * 4, 0.85, -10, -0.4, 0.3)
    ends_on(p, "bass", ("A1", "D2", "E2", "A1"), (0.8, 0.5, 0.5, 1.5), 0.85, -9, 0.4, 0.25)
    ends_on(p, "flute", ("E5", "F#5", "G#5", "A5"), (0.6, 0.4, 0.4, 0.6), 0.8, -11, 0.1, 0.35)
    ends_on(p, "clarinet", ("C#5", "D5", "E5", "E5"), (0.6, 0.4, 0.4, 0.6), 0.75, -12, -0.1, 0.3)
    p.part(who("tambourine"), [(t + b, 0, 1, 0.75) for b in HITS] + roll(t + 2, 1.2, 0.6, 0.2, 0.25), -16, 0.3, 0.3)
    p.part(who("woodblock"), roll(t - 1.5, 1.5, 0.25, 0.7, 0.25), -15, 0.2, 0.3)
    p.part(who("bass-drum"), [(t, 0, 1, 0.75), (t + 2, 0, 1.5, 0.9)], -8, 0.0, 0.25)
    p.part(who("triangle"), [(t + 2, 0, 3, 0.6)], -20, 0.5, 0.5)
    for k, b in enumerate(HITS):
        p.add(clap(rng, k), (t + b) * p.beat, dsp.db(-12 + 2 * (k == 3)), 0.1, 0.3)
        p.add(cork(rng, 0.9 + 0.12 * k), (t + b) * p.beat, dsp.db(-15), -0.2, 0.25)
    p.add(boing(rng, 220, 0.5, 13), (t + 3.75) * p.beat, dsp.db(-19), 0.0, 0.25)
    party(p, rng, -1)
    return p.mix(size=0.9)


def slide(player, low, high, s, strength, rng):
    """One long note that is pulled up to another, as only a trombone can."""
    x = who(player).play(high, s + 0.6, strength, rng)
    n = dsp.seconds(s)
    semis = np.concatenate([np.linspace(low - high, 0, n) ** 1.0, np.zeros(len(x))])
    at = np.cumsum(2 ** (semis / 12))
    at = at[at < len(x) - 1]
    return np.interp(at, np.arange(len(x)), x)[:n + dsp.seconds(0.03)]


def saloon(rng, locked):
    """A small brass band on a wooden stage: a trombone that slides up, muted trumpets, claps, and two last notes."""
    p = begin(rng, locked)
    t = p.lock
    glide = slide("trombone-long", 45, 57, 1.6 * p.beat, 0.85, rng)
    p.add(glide * np.linspace(0.35, 1, len(glide)), (t - 1.6) * p.beat, dsp.db(-9), 0.3, 0.25)
    p.part(who("side-stick"), roll(0.1, t - 0.1, 0.2, 0.7, 0.25), -15, -0.2, 0.25)
    p.part(who("snare"), roll(t - 1.6, 1.6, 0.2, 0.8) + later(drum("X..xX.X.X..xx.x.X...X", 0.25, 0.6), t), -12, 0.05, 0.25)
    ends_on(p, "trumpet", ("A4+C#5+E5", "A4+D5+F#5", "B4+E5+G#5", "C#5+E5+A5"), (0.6, 0.4, 0.4, 0.9), 0.85, -8, 0.2, 0.25)
    p.part(who("trumpet"), later(notes("E5 F#5 G#5 A5! . A5!", 0.25, 0.75, 0.6), t + 2.75), -9, 0.2, 0.25)
    p.part(who("trombone"), later(notes("E3+C#4 . . . E3+C#4! . A3+C#4!", 0.25, 0.75, 0.7), t + 2.5), -12, 0.35, 0.25)
    ends_on(p, "trombone", ("A2+E3", "D3+A3", "E3+B3", "A2+E3+A3"), (0.6, 0.4, 0.4, 0.7), 0.8, -10, 0.35, 0.25)
    p.part(who("tuba"), later(notes("A1! . . E2 D2! . E2! . A1! . . . E2 . . . A1! . A1!", 0.25, 0.8, 0.7), t), -8, 0.4, 0.2)
    p.part(who("clarinet"), gliss(69, 10, t - 0.9, t, 0.4, 0.8, 0.3) + later(notes("E6 . . E6 F#6 . G#6 . A6! . . E6 F#6 G#6 A6 . A6!", 0.25, 0.7, 0.7), t), -10, -0.25, 0.3)
    p.part(who("xylophone"), later(notes("E6 . . . F#6 . G#6 . A6! . . E6 F#6 G#6 A6! . A6!", 0.25, 0.65, 1.2), t), -13, 0.35, 0.3)
    p.part(who("bass-drum"), [(t, 0, 1, 0.8), (t + 2, 0, 1, 0.9), (t + 3.5, 0, 1, 0.8), (t + 4, 0, 1, 0.9)], -8, 0.0, 0.2)
    p.part(who("crash"), [(t, 0, 0.8, 0.5), (t + 2, 0, 1.5, 0.7), (t + 4, 0, 1.2, 0.6)], -16, 0.0, 0.3)
    for k, b in enumerate((0, 1, 1.5, 2, 2.5, 3, 3.5, 4)):
        p.add(clap(rng, k), (t + b) * p.beat, dsp.db(-13), -0.1 + 0.05 * k, 0.25)
    party(p, rng, -2)
    return p.mix(size=0.8)


def quick(rng, locked, beat):
    """The same rising line in half a second, for a weapon in the middle of a match. No long notes: a hunt has to stay audible."""
    p = Piece(60 / beat, locked / beat + 3, rng, tail=0.6, loose=0.002)
    t = locked / beat
    line = [(t, "E5"), (t + 1, "G#5"), (t + 2, "A5")]
    p.part(who("xylophone"), [(b, n, 2, 0.7 + 0.1 * k) for k, (b, n) in enumerate(line)] + [(t + 2, "E5", 2, 0.7)], -9, 0.15, 0.2)
    p.part(who("marimba"), [(t, "A3", 1, 0.7), (t + 1, "E4", 1, 0.7), (t + 2, "A3", 2, 0.85), (t + 2, "C#4", 2, 0.8)], -9, -0.15, 0.2)
    p.part(who("trumpet-mute"), [(t + 2, "C#5", 1.3, 0.7), (t + 2, "A4", 1.3, 0.7)], -15, 0.2, 0.2, early=0.02)
    p.part(who("snare"), roll(max(t - 2, 0), min(t, 2), 0.2, 0.5, 0.25) + [(t + 2, 0, 1, 0.6)], -18, 0, 0.2)
    p.add(cork(rng, 1.1), (t + 2) * beat, dsp.db(-14), 0, 0.2)
    p.add(clap(rng, 0), (t + 2) * beat, dsp.db(-18), 0, 0.2)
    return p.mix(size=0.6)
