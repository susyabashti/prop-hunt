"""The music. A sneaky little western, played by an orchestra that is trying to keep quiet.

Everything in a match runs at 120 beats a minute, so one second is two beats: the countdown ticks land on the beat, the
30 seconds of hiding and the 30 seconds of frenzy are exactly 15 bars each, and the 60 second hunt loop fits the hunt
three times. The game starts each piece from the match clock, so the last note lands when the time runs out.

Nothing in a match whistles. That would sound like a Prop.
"""
import numpy as np

from kit import dsp
from kit.band import Piece, Player, later, notes, repeat, softer, swell
from kit.bank import sound
from kit.dsp import SR, seconds
from kit.sources import take
from kit.whistler import phrase

BPM = 120
STRINGS, BRASS, REEDS = "Strings/", "Brass/", "Woodwinds/"
HIT, SKIN = "Idiophones/Struck Idiophones/", "Membranophones/Struck Membranophones/"

_band = {}
WHO = {
    "bass": ("orchestra", STRINGS + "Solo Contrabass/Pizz"), "bass-bow": ("orchestra", STRINGS + "Solo Contrabass/Spic"),
    "cello": ("orchestra", STRINGS + "Cello Section/pizzT"), "cello-bow": ("orchestra", STRINGS + "Cello Section/spic"), "cello-long": ("orchestra", STRINGS + "Cello Section/susvib"),
    "viola": ("orchestra", STRINGS + "Viola Section/pizz"), "viola-bow": ("orchestra", STRINGS + "Viola Section/spic"), "viola-shake": ("orchestra", STRINGS + "Viola Section/trem"),
    "violin": ("orchestra", STRINGS + "Violin Section/Pizz"), "violin-bow": ("orchestra", STRINGS + "Violin Section/Spic"), "violin-long": ("orchestra", STRINGS + "Violin Section/susVib"), "violin-shake": ("orchestra", STRINGS + "Violin Section/Trem"),
    "harp": ("orchestra", STRINGS + "Harp"),
    "horn": ("orchestra", BRASS + "F Horn/sus"), "horn-short": ("orchestra", BRASS + "F Horn/stac"), "trombone": ("orchestra", BRASS + "Tenor Trombone/stac"), "trombone-long": ("orchestra", BRASS + "Tenor Trombone/sus"),
    "trumpet": ("orchestra", BRASS + "Trumpet/stac"), "trumpet-long": ("orchestra", BRASS + "Trumpet/susvib"), "trumpet-mute": ("orchestra", BRASS + "Trumpet/harmonM-sus"), "tuba": ("orchestra", BRASS + "Tuba/stac"),
    "bassoon": ("orchestra", REEDS + "Bassoon/stac"), "clarinet": ("orchestra", REEDS + "Clarinet/stac"), "flute": ("orchestra", REEDS + "Flute/stac"),
    "marimba": ("percussion", HIT + "Marimba"), "xylophone": ("percussion", HIT + "Xylophone/Medium Mallets"), "glockenspiel": ("percussion", HIT + "Glockenspiel"), "bells": ("percussion", HIT + "Tubular Bells 1"),
}
DRUMS = {
    "woodblock": (HIT + "Woodblock", r"wood_click_(f|mp|pp)"), "claves": (HIT + "Claves", r"Claves1"), "shaker-down": (HIT + "Shaker, Small", r"HighFaster_Down"), "shaker-up": (HIT + "Shaker, Small", r"HighFaster_Up"),
    "bongo-high": (SKIN + "Bongos", r"BongoH_HitMuted1"), "bongo-low": (SKIN + "Bongos", r"BongoL_Hit1"), "frame": (SKIN + "Frame Drum", r"HDrumL_Hit_"), "frame-small": (SKIN + "Frame Drum", r"HDrumS_HitMuted"),
    "cajon": (HIT + "Cajon", r"hit1"), "cajon-slap": (HIT + "Cajon", r"hit3"), "snare": (SKIN + "Snare Drum, Rope Tension/Hi", r"."), "snare-roll": (SKIN + "Snare Drum, Modern 1", r"rollSN"), "side-stick": (SKIN + "Snare Drum, Rope Tension", r"sidestick"),
    "bass-drum": (SKIN + "Bass Drum 1", r"."), "tom": (SKIN + "Tom 2/Mallet", r"HitM"), "tom-high": (SKIN + "Tom 1/Mallet", r"HitM"), "tambourine": (HIT + "Tambourine 1", r"Hit"), "triangle": (HIT + "Triangles", r"Triangle1_HitM_"),
    "whip": (HIT + "Slapstick", r"slapstick_rr"), "crash": (HIT + "Clash Cymbals 1", r"(mf|ff)"), "guiro": (HIT + "Guiro", r"Guiro_(Fast|Hit)"), "anvil": (HIT + "Brake Drum", r"BrakeDrum1_Hammer"),
}
# The timpani were recorded at whatever pitch each drum sat at, so theirs are measured.
TIMPANI = {1: 41.55, 2: 46.80, 3: 49.53, 4: 52.46, 5: 54.60}


def who(name):
    if name not in _band:
        if name == "timpani":
            p = Player("percussion", SKIN + "Timpani 1/Hit", tuned=False)
            p.notes = [[TIMPANI[int(n[2][7])], n[1], n[2]] for n in p.notes]
            p.tuned, p.depth, p._cents = True, 16, lambda pitch: 0.0
            _band[name] = p
        elif name in WHO:
            _band[name] = Player(*WHO[name])
        else:
            _band[name] = Player("percussion", DRUMS[name][0], DRUMS[name][1], tuned=False, body=0.08)
    return _band[name]


def drum(pattern, step=0.25, strength=0.7, pitch=0, length=1.0):
    """A drum line: X loud, x normal, o soft, '.' silence. Spaces are only for reading."""
    level = {"X": min(strength + 0.25, 1), "x": strength, "o": strength * 0.6, ",": strength * 0.35}
    return [(k * step, pitch, length, level[c]) for k, c in enumerate(pattern.replace(" ", "").replace("|", "")) if c != "."]


def roll(start, beats, a, b, step=0.125, pitch=0):
    n = int(beats / step)
    return [(start + k * step, pitch, 0.4, a + (b - a) * (k / n) ** 1.3) for k in range(n)]


def swelling_cymbal(piece, name, ends_at, level, pan=0.1):
    """A cymbal roll that peaks on a beat."""
    x = take("percussion", HIT + f"Suspended Cymbal 1/susCymb1_cresc_{name}.wav")
    top = int(np.argmax(dsp.follow(np.abs(x), 0.02, 0.05)))
    piece.add(x / dsp.peak(x), ends_at * piece.beat - top / SR, dsp.db(level), pan, 0.3)


def chord(words, step=4.0, strength=0.6, hold=0.95):
    return notes(words, step, strength, hold)


# ------------------------------------------------------------ Hiding: 15 bars, 30 seconds

CREEP = "A3 . C4 . E4! . . D4 | . C4 . B3 . A3 . . | B3 . D4 . F4! . . E4 | . D4 . C4 . B3 . G#3"
ANSWER = "E4 . E4 F#4 . E4 . C4 | . A3 . . E4 . C4 . | D4 . D4 E4 . D4 . B3 | . G#3 . . E3! . . ."
HIGHER = "A4 . A4 F4 . D4 . F4 | . E4 . . C4 . A3 . | F4 . F4 E4 . C4 . A3 | . B3 . D4 . G#4! . ."
RUN = "A3 C4 E4 . B3 D4 F4 . | C4 E4 G4 . D4 F4 G#4 . | A4! . G#4! . E4! . . ."


def hiding(rng):
    p = Piece(BPM, 60, rng, tail=2.5)
    motif = notes(CREEP, 0.5, 0.55, 0.5)
    p.part(who("viola"), swell(motif, [(0, 1.0), (16, 1.1)]), -5, -0.20, 0.30)
    p.part(who("violin"), later(softer(notes(CREEP, 0.5, 0.5, 0.5, 12), 0.8), 0)[8:], -14, -0.45, 0.35)
    p.part(who("bassoon"), later(notes(ANSWER, 0.5, 0.6, 0.5, -12), 16), -10, 0.15, 0.30)
    p.part(who("clarinet"), later(notes(ANSWER, 0.5, 0.5, 0.45), 16), -11, -0.05, 0.35)
    p.part(who("violin"), later(notes(HIGHER, 0.5, 0.62, 0.5), 32), -9, -0.40, 0.30)
    p.part(who("glockenspiel"), later(notes("E6 . . . . . . . | . . . . C6 . . . | A5 . . . . . . . | . . . . . G#5 . .", 0.5, 0.35), 32), -19, 0.35, 0.5)
    p.part(who("flute"), later(notes(". . . . . . A5 . | . . . . . . E5 . | . . . . . . C5 . | . . . . . . . .", 0.5, 0.45, 0.4), 32), -15, 0.05, 0.4)
    run = later(notes(RUN, 0.5, 0.65, 0.5), 48)
    grows = [(48, 0.72), (60, 1.0)]
    p.part(who("violin"), swell(run, grows), -10, -0.40)
    p.part(who("cello"), swell(later(notes(RUN, 0.5, 0.65, 0.5, -12), 48), grows), -11, 0.35)
    p.part(who("bassoon"), later(notes(RUN, 0.5, 0.6, 0.45, -12), 48), -12, 0.15)
    # The walking bass, and the marimba that never quite stops.
    walk = "A1 . . . E2 . . . | A1 . . . E2 . G1 . | D2 . . . B1 . . . | E1 . . . G#1 . B1 ."
    b = notes(walk, 0.5, 0.65, 0.8) + later(notes(walk, 0.5, 0.65, 0.8), 16)
    b += later(notes("D2 . . . A1 . . . | A1 . . . C2 . . . | F1 . . . C2 . . . | E1 . . . B1 . G#1 .", 0.5, 0.7, 0.8), 32)
    b += later(notes("A1 . . . B1 . . . | C2 . . . D2 . . . | E2! . E1! . E1! . . .", 0.5, 0.8, 0.8), 48)
    p.part(who("bass"), b, -10.5, 0.45, 0.22)
    p.part(who("cello"), [(t + 1.0, n + 12, 0.4, s * 0.7) for t, n, _, s in b if t < 48], -11, 0.30, 0.25)
    am, dm, e7, f = "A2 E3 A3 E3 C4 E3 A3 E3", "D3 A3 D4 A3 F4 A3 D4 A3", "E3 B3 D4 B3 G#3 B3 D4 B3", "F2 C3 A3 C3 F3 C3 A3 C3"
    m = " | ".join([am, am, dm.replace("D3 A3 D4", "B2 F3 D4"), e7] * 2 + [dm, am, f, e7])
    p.part(who("marimba"), swell(notes(m, 0.5, 0.42, 0.9), [(0, 1.0), (8, 1.1), (32, 1.2), (48, 1.2)]), -8, -0.30, 0.28)
    p.part(who("marimba"), later(notes("A3 E3 A3 C4 B3 F3 B3 D4 | C4 G3 C4 E4 D4 G#3 D4 F4", 0.5, 0.6), 48), -11, -0.30)
    # A clock on the wall: tick on the second.
    p.part(who("woodblock"), later(drum("x...o..." * 13 + "x.o.x.o." * 2, 0.25, 0.42, -4), 0)[4:], -17, 0.25, 0.35)
    p.part(who("triangle"), later(drum("........x......." * 8, 0.25, 0.3), 16), -26, 0.5, 0.5)
    p.part(who("shaker-up"), later(drum("..o...o." * 14, 0.25, 0.4), 16), -22, -0.5, 0.2)
    p.part(who("guiro"), [(31.0, 0, 1, 0.4), (47.0, 0, 1, 0.5)], -23, 0.5, 0.3)
    p.part(who("timpani"), [(56, "E2", 1, 0.55), (57, "E2", 1, 0.6), (58, "E2", 1.5, 0.75)], -13, 0.1, 0.4)
    p.part(who("snare-roll"), [(58.5, 0, 1.4, 0.3)], -20, 0.05, 0.3)
    swelling_cymbal(p, "1.5s", 60, -18)
    return p.mix(size=1.1)


# ------------------------------------------------------------ The hunt: 30 bars, 60 seconds, around and around

def hunt(rng):
    p = Piece(BPM, 120, rng)
    bars = 30
    clave = drum("x..x..x. ..x.x...".replace(" ", ""), 0.5, 0.5)
    p.part(who("claves"), [n for k in range(0, bars, 2) if k % 8 != 6 for n in later(clave, k * 4)], -21, 0.40, 0.35)
    p.part(who("shaker-down"), repeat(drum("o...x...o...x...", 0.25, 0.5), 4, bars), -18, -0.45, 0.15)
    p.part(who("shaker-up"), repeat(drum("..o...o...o...o.", 0.25, 0.45), 4, bars), -19, -0.45, 0.15)
    p.part(who("woodblock"), repeat(drum("x.......o.......", 0.25, 0.45, -5) + later(drum("....,.......,...", 0.25, 0.45, -9), 0), 4, bars), -17, 0.15, 0.4)
    low = drum("x.....o...x.....", 0.25, 0.55)
    p.part(who("frame"), repeat(low, 4, bars), -13, -0.10, 0.25)
    p.part(who("cajon"), [n for k in range(bars) if 8 <= k < 24 for n in later(drum("x.....x...o.....", 0.25, 0.45), k * 4)], -17, 0.05, 0.15)
    p.part(who("bongo-high"), [n for k in range(bars) if k >= 8 for n in later(drum(("..o..o.x..o...o.", "..o..o.x..x.xoo.")[k % 4 == 3], 0.25, 0.45), k * 4)], -17, 0.30, 0.2)
    p.part(who("bongo-low"), [n for k in range(bars) if k >= 8 for n in later(drum(("......x.........", "......x.......x.")[k % 2], 0.25, 0.45), k * 4)], -16, 0.35, 0.2)
    p.part(who("side-stick"), [n for k in range(bars) if 16 <= k < 24 for n in later(drum("....x.......x..o", 0.25, 0.4), k * 4)], -22, -0.2, 0.3)
    p.part(who("tom"), [n for k in (7, 15, 23, 29) for n in later(drum("........x..x..x.", 0.25, 0.5), k * 4)], -16, -0.25, 0.3)
    # A few low notes, so it still belongs to the same tune.
    line = "A1 . . . . . . . | . . . . . . E1 G1 | A1 . . . . . . . | . . . . C2 . B1 ."
    other = "D2 . . . . . . . | . . . . . . C2 . | A1 . . . . . . . | . . . . E1 . G#1 ."
    b = notes(line, 0.5, 0.5, 0.9) + later(notes(line, 0.5, 0.5, 0.9), 16) + later(notes(other, 0.5, 0.5, 0.9), 32) + later(notes(line, 0.5, 0.5, 0.9), 48)
    b += later(notes(other, 0.5, 0.55, 0.9), 64) + later(notes(line, 0.5, 0.55, 0.9), 80) + later(notes("F1 . . . . . . . | . . . . . . C2 . | D2 . . . . . . . | . . . . A1 . D2 . | E1 . . . . . . . | E1 . . . G#1 . B1 .", 0.5, 0.55, 0.9), 96)
    p.part(who("bass"), b, -16, 0.35, 0.25)
    drops = "A3 . . E4 . . . . | . . . . . . . ." 
    p.part(who("marimba"), later(notes(drops, 0.5, 0.35), 28) + later(notes("F3 . . D4 . . . . | . . . . . . . .", 0.5, 0.35), 60) + later(notes("E3 . . C4 . B3 . . | . . . . . . . .", 0.5, 0.35), 92), -9, -0.35, 0.45)
    return p.mix(loop=True, size=0.9, bright=3800)


# ------------------------------------------------------------ The chase: 8 bars over the hunt

TUNE = """A3 - . A3 E4! - - - | . E4 D4 C4 D4 - C4 - | A3 - . A3 F4! - - - | . F4 E4 D4 B3 - - - |
          D4 - . D4 A4! - - - | . A4 G4 F4 G4 - E4 - | F4 - A4 - B4! - G#4 - | E4! . E4! . E4! E4! E4! ."""


def chase(rng):
    p = Piece(BPM, 32, rng)
    tune = notes(TUNE, 0.5, 0.72, 0.92)
    p.part(who("horn"), tune, -8, -0.35, 0.30, release=0.10, early=0.02)
    p.part(who("trombone-long"), notes(TUNE, 0.5, 0.6, 0.85, -12), -14, 0.30, 0.25, release=0.10, early=0.02)
    chords = {"am": "A4+C5+E5", "f": "A4+C5+F5", "g": "G4+B4+D5", "dm": "A4+D5+F5", "c": "G4+C5+E5", "e": "G#4+B4+E5"}
    stab = lambda c: f". . . {chords[c]}! . . {chords[c]} ."
    order = ["am", "am", "f", "g", "dm", "c", "turn", None]
    turn = f". . . {chords['f']}! . . {chords['e']} ."
    p.part(who("trumpet"), notes(" | ".join(turn if c == "turn" else stab(c) if c else f"{chords['e']}! . {chords['e']}! . {chords['e']}! {chords['e']}! {chords['e']}! ." for c in order), 0.5, 0.68, 0.5), -12, 0.20, 0.28)
    roots = ["A1", "A1", "F1", "G1", "D2", "C2", "F1", "E1"]
    fifth = {"A1": "E2", "F1": "C2", "G1": "D2", "D2": "A1", "C2": "G1", "E1": "B1"}
    p.part(who("tuba"), notes(" | ".join(f"{r}! . . . {fifth[r] if r != 'F1' or k != 6 else 'E2'} . . ." for k, r in enumerate(roots)), 0.5, 0.65, 0.8), -9, 0.40, 0.2)
    up = lambda n: n[:-1] + str(int(n[-1]) + 1)
    gallop = lambda n: f"{n}! . {n} {n} {n} . {n} {n} {n}! . {n} {n} {n} . {n} {n}"
    half = lambda a, b: " ".join(gallop(a).split()[:8] + gallop(b).split()[8:])  # Bar 7 turns the corner in the middle.
    ride = lambda names: notes(" | ".join(half(n, m) for n, m in names), 0.25, 0.58, 0.9)
    pairs = [(r, "E1" if k == 6 else r) for k, r in enumerate(roots)]
    p.part(who("cello-bow"), ride([(up(a), up(b)) for a, b in pairs]), -9, 0.30, 0.2)
    p.part(who("bass-bow"), ride(pairs), -10, 0.45, 0.2)
    p.part(who("viola-bow"), ride([("E4", "E4"), ("E4", "E4"), ("F4", "F4"), ("D4", "D4"), ("F4", "F4"), ("E4", "E4"), ("F4", "E4"), ("E4", "E4")]), -13, -0.1, 0.25)
    snare = "X.xxX.xxX.xxX.xx" * 3 + "X.xxX.xxX.xxXxxx" + "X.xxX.xxX.xxX.xx" * 3 + "X...X...X.X.Xxxx"
    p.part(who("snare"), drum(snare, 0.25, 0.55), -5, 0.05, 0.22)
    p.part(who("bass-drum"), drum("X.......x......." * 7 + "X...X...X.X.X...", 0.25, 0.65), -6, 0.0, 0.25)
    p.part(who("timpani"), [(k * 4, {"A1": "A2", "F1": "F2", "G1": "G2", "D2": "D3", "C2": "C3", "E1": "E2"}[r], 1.5, 0.7) for k, r in enumerate(roots)] + [(28 + b, "E2", 0.6, 0.8) for b in (1, 2, 2.5, 3)], -9, 0.1, 0.3)
    p.part(who("tambourine"), drum("....x.......x..." * 8, 0.25, 0.5), -20, -0.3, 0.2)
    return p.mix(loop=True, size=1.0)


# ------------------------------------------------------------ The last 30 seconds: 15 bars, one long climb

def frenzy(rng):
    p = Piece(BPM, 60, rng, tail=3.0)
    keys = ["A"] * 4 + ["B"] * 4 + ["C#"] * 4  # The floor rises a whole step every four bars.
    step = {"A": 0, "B": 2, "C#": 4}
    ramp = [(0, 0.95), (16, 1.0), (32, 1.08), (48, 1.08), (60, 1.2)]
    riff = notes("A2! A2 C3 A2 E3 A2 D3 C3", 0.5, 0.6, 0.6)
    low, high = [], []
    for k, key in enumerate(keys):
        part = [(b, n + step[key], l, s) for b, n, l, s in riff]
        low += later(part, k * 4)
        if k >= 4:
            high += later([(b + 0.25 * j, n + 12 + (0 if j == 0 else 0), 0.2, s * (0.9 if j == 0 else 0.6)) for b, n, l, s in part for j in (0, 1)], k * 4)
    # Then five chords of two beats over a held E, each a step higher: E, F, G, F and E on top.
    climb = later(notes("E3! F3 E3 G#3 B3 G#3 E3 G#3 F3! A3 C4 A3 F3 A3 C4 A3 G3! B3 D4 B3 G3 B3 D4 B3 A3! C4 F4 C4 A3 C4 F4 C4 B3! E4 G#4 E4 B3! E4! G#4! B4!", 0.25, 0.75, 0.8), 48)
    p.part(who("cello-bow"), swell(low + [n for n in climb], ramp), -8, 0.30, 0.2)
    p.part(who("bass-bow"), swell([(b, n - 12, l, s) for b, n, l, s in low] + [(48 + k * 0.5, 40, 0.4, 0.8) for k in range(20)], ramp), -9, 0.45, 0.2)
    p.part(who("violin-bow"), swell([(b, n + 12, l, s) for b, n, l, s in high] + [(b, n + 24, l, s) for b, n, l, s in climb], ramp), -13, -0.40, 0.28)
    p.part(who("viola-bow"), swell(high + [(b, n + 12, l, s) for b, n, l, s in climb], ramp), -13, -0.15, 0.25)
    # Drums: more of everything, every four bars.
    p.part(who("timpani"), swell([n for k, key in enumerate(keys) for n in later([(0, 45 + step[key], 1, 0.75), (1.5, 45 + step[key], 0.5, 0.55), (2, 45 + step[key], 1, 0.65), (3.5, 40 + step[key], 0.5, 0.6)], k * 4)] + roll(48, 10, 0.35, 0.85, 0.125, 40), ramp), -7, 0.1, 0.3)
    p.part(who("bass-drum"), swell(repeat(drum("X.....x.x.....x.", 0.25, 0.65), 4, 12) + later(drum("X...x...X...x...X.x.X.x.X.x.X.x.X.X.X.X.", 0.25, 0.75), 48), ramp), -4, 0.0, 0.25)
    p.part(who("snare"), swell(repeat(drum("..o.x.oo..o.x.ox", 0.25, 0.5), 4, 4) + later(repeat(drum("x.ooX.oox.ooX.xx", 0.25, 0.55), 4, 4), 16) + later(repeat(drum("xoxoXoxoxoxoXxxx", 0.25, 0.62), 4, 4), 32) + roll(48, 10, 0.45, 0.85, 0.125), ramp), -7, 0.05, 0.22)
    p.part(who("tom"), swell(later(repeat(drum("..xx....x.xx....", 0.25, 0.6), 4, 8), 16) + later(drum("x.xxx.xxx.xxx.xxxxxxxxxxxxxxxxxxXXXXXXXX", 0.25, 0.7), 48), ramp), -7, -0.35, 0.25)
    p.part(who("tom-high"), swell(later(repeat(drum("......xx......xx", 0.25, 0.6), 4, 4), 32), ramp), -9, 0.35, 0.25)
    p.part(who("anvil"), later(repeat(drum("....x.......x...", 0.25, 0.5), 4, 4), 32) + later(drum("x...x...x...x...x...x...x...x...x.x.x.x.", 0.25, 0.6), 48), -19, 0.45, 0.3)
    p.part(who("woodblock"), drum("x.o." * 60, 0.25, 0.6, -2), -14, 0.25, 0.3)  # The clock, louder now.
    # Brass: warnings first, then the wall.
    hits = [(16 + 4 * k + b, n + step[keys[4 + k]], 0.45, 0.72) for k in range(8) for b in ((0, 1.5) if k < 4 else (0, 1.5, 3)) for n in (57, 60, 64)]
    p.part(who("trombone"), swell(hits, ramp), -11, 0.30, 0.25)
    p.part(who("horn-short"), swell([(b, n + 7 if n % 12 == 4 else n, l, s) for b, n, l, s in hits], ramp), -11, -0.35, 0.3)
    p.part(who("trumpet"), swell([(b, n + 12, l, s) for b, n, l, s in hits if b >= 32], ramp), -13, 0.15, 0.28)
    wall = later(notes("G#3+B3+E4 A3+C4+F4 B3+D4+G4 C4+F4+A4 B3+E4+G#4", 2, 0.75, 0.9), 48)
    p.part(who("trombone-long"), wall, -16, 0.30, 0.25)
    p.part(who("horn"), [(b, n + 12, l, s) for b, n, l, s in wall], -15, -0.35, 0.3)
    p.part(who("violin-shake"), later(notes("E5+G#5 F5+A5 G5+B5 A5+C6 G#5+B5", 2, 0.75, 1.0), 48), -14, -0.4, 0.35)
    swelling_cymbal(p, "4s", 16, -20)
    swelling_cymbal(p, "4s", 32, -17)
    swelling_cymbal(p, "7.5s", 58, -10)
    for beat, level in ((16, -20), (32, -17), (48, -15)):
        p.part(who("crash"), [(beat, 0, 4, 0.6)], level, 0.1, 0.35)
    # Two beats of held breath, and time is up.
    for beat, s in ((58, 0.85), (58.5, 0.7), (59, 0.85), (59.5, 0.95), (60, 1.0)):
        last = beat == 60
        p.part(who("timpani"), [(beat, "A2" if last else "E2", 3 if last else 0.5, s)], -10, 0.1, 0.35)
        p.part(who("bass-drum"), [(beat, 0, 3, s)], -7, 0.0, 0.35)
        for name, chordal, level, pan in (("trombone", ("A2", "E3", "A3") if last else ("E3", "G#3", "B3"), -15.5, 0.3), ("horn-short", ("A3", "E4", "A4") if last else ("B3", "E4", "G#4"), -15, -0.35), ("trumpet", ("A4", "E5", "A5") if last else ("G#4", "B4", "E5"), -16, 0.15), ("tuba", ("A1",) if last else ("E2",), -14, 0.4)):
            p.part(who(name), [(beat, n, 0.5, s) for n in chordal], level, pan, 0.35)
    p.part(who("crash"), [(60, 0, 5, 0.95)], -11, 0.0, 0.4)
    p.part(who("bells"), [(60, "A5", 5, 0.7)], -17, -0.2, 0.5)
    return p.mix(size=1.3)


# ------------------------------------------------------------ Menu: the whole tune, out in the open

THEME = """A4 . E5 - - - D5 C5 | D5 - E5 - A4 - - - | G4 . E5 - - - D5 C5 | D5 - B4 - G4 - - - |
           A4 . F5 - - - E5 D5 | E5 - G5 - C5 - - - | B4 - D5 - C5 - B4 - | A4 - - - - - . ."""
THEME_END = "E5 - G#5 - B5 - G#5 - | A5 - - - - - . ."
BRIDGE = """D4 - F4 - A4 - - - | G4 - F4 E4 - - . . | D4 - F4 - A4 - C5 - | B4 - A4 - E4 - - - |
            F4 - A4 - C5 - - - | B4 - G4 - D5 - - - | E5 - - - D5 - C5 - | B4 - - - G#4 - - -"""
MENU_CHORDS = {"Am": ("A2", "A3+C4+E4"), "C": ("C3", "G3+C4+E4"), "G": ("G2", "G3+B3+D4"), "F": ("F2", "A3+C4+F4"), "E": ("E2", "G#3+B3+E4"), "Dm": ("D3", "A3+D4+F4")}


def whistled(p, score, rng, level, pan, hall):
    """The tune, whistled by a person an octave above where it is written, with a breath between phrases."""
    breath = []
    for k, (b, n, l, s) in enumerate(score):
        breath.append((b, n, l, s))
        last = k + 1 == len(score) or score[k + 1][0] - (b + l) > 0.45
        if last:
            t0 = breath[0][0]
            x = phrase([((at - t0) * p.beat, length * p.beat, 440 * 2 ** ((note - 57) / 12), min(1.0, 0.55 + 0.6 * loud)) for at, note, length, loud in breath], rng, air=0.6)
            p.add(x * 0.1, t0 * p.beat, dsp.db(level), pan, hall)
            breath = []


def menu(rng):
    p = Piece(100, 128, rng)
    order = ["Am"] * 4 + ["Am", "Am", "C", "G", "F", "C", "E", "Am"] * 2 + ["Dm", "Am", "Dm", "Am", "F", "G", "E", "E"] + ["Am", "C", "E", "E"]
    bass, strum, pad = [], [], []
    for k, c in enumerate(order):
        root, ch = MENU_CHORDS[c]
        ns = ch.split("+")
        bass += later(notes(f"{root} . . . {ns[0]} . . .", 0.5, 0.6, 0.9), 4 * k)
        for at in (1, 1.5, 3, 3.5):  # Boom, chicka, boom, chicka.
            strum += [(4 * k + at + 0.022 * j, n, 0.5, 0.42 if at % 1 == 0 else 0.30) for j, n in enumerate(notes(" ".join(ns), 0, 0.5) and ns)]
        pad += [(4 * k, n, 4, 0.35) for n in ns]
    from kit.band import midi
    strum = [(b, midi(n), l, s) for b, n, l, s in strum]
    p.part(who("bass"), [(b, n - 12, l, s) for b, n, l, s in bass], -4, 0.25, 0.2)
    p.part(who("harp"), bass, -7, -0.25, 0.25)
    p.part(who("harp"), strum, -5, -0.30, 0.25)
    whole = notes(THEME, 0.5, 0.7, 0.95)
    second = [n for n in whole if n[0] < 24] + later(notes(THEME_END, 0.5, 0.75, 0.95), 24)
    whistled(p, later(whole, 16) + later(second, 48), rng, -12, 0.05, 0.40)
    p.part(who("violin-long"), [(b, midi(n) + 12 if midi(n) < 60 else midi(n), l, s) for b, n, l, s in pad if 48 <= b < 80], -20, -0.45, 0.4, release=0.35)
    p.part(who("cello-long"), [(b, n, l, s) for b, n, l, s in pad if 48 <= b < 112], -17, 0.35, 0.35, release=0.35)
    p.part(who("trumpet-long"), later(notes(BRIDGE, 0.5, 0.62, 0.95), 80), -12, 0.20, 0.45, early=0.02)
    p.part(who("horn"), later([(b, n - 12, l, s * 0.8) for b, n, l, s in notes(BRIDGE, 0.5, 0.6, 0.95) if b >= 16], 80), -14, -0.35, 0.4)
    # A lazy march underneath.
    p.part(who("snare"), [n for k in range(4, 32) for n in later(drum(("....o..o....o.oo", "....o..o..ooo.oo")[k % 4 == 3], 0.25, 0.6), 4 * k)], -9, 0.1, 0.3)
    p.part(who("bass-drum"), repeat(drum("x.......o.......", 0.25, 0.6), 4, 32), -6, 0.0, 0.25)
    p.part(who("tambourine"), [n for k in range(12, 28) for n in later(drum("....x.......x...", 0.25, 0.6), 4 * k)], -16, -0.4, 0.3)
    p.part(who("claves"), [(b, 0, 1, 0.6) for b in (3, 7, 11, 13, 14, 15)], -14, 0.45, 0.45)
    p.part(who("whip"), [(80, 0, 1, 0.7), (112, 0, 1, 0.6)], -9, 0.3, 0.5)
    p.part(who("bells"), [(0, "A5", 6, 0.6), (80, "D6", 6, 0.6), (112, "A5", 6, 0.6)], -15, -0.3, 0.6)
    p.part(who("marimba"), later(notes("A3 C4 E4 A4 . . . . | . . . . . . . . | A3 C4 E4 G4 . . . . | . . . . E4 D4 C4 B3", 0.5, 0.4), 0) + later(notes("A3 C4 E4 A4 . . . . | G3 C4 E4 G4 . . . . | G#3 B3 D4 E4 . . . . | . . . . E4 D4 C4 B3", 0.5, 0.45), 112), -4, -0.15, 0.4)
    p.part(who("timpani"), roll(110, 2, 0.15, 0.6, 0.125, 40) + [(112, "A2", 2, 0.6)], -13, 0.1, 0.35)
    return p.mix(loop=True, size=1.6)


# ------------------------------------------------------------ Short pieces

def hunters_out(rng):
    p = Piece(BPM, 6, rng, tail=1.8)
    call = notes("A3! E4 A4! - - .", 0.5, 0.85, 0.95)
    p.part(who("horn"), call, -6, -0.3, 0.4, early=0.03)
    p.part(who("trumpet"), notes(". . A4+C5+E5! . A4+C5+E5! .", 0.5, 0.8, 0.5), -10, 0.25, 0.35)
    p.part(who("snare"), drum("X.xxX.xxX...X...", 0.25, 0.7), -10, 0.05, 0.3)
    p.part(who("timpani"), [(0, "A2", 1, 0.7), (1, "A2", 1, 0.8), (2, "A2", 2, 0.95)], -8, 0.1, 0.35)
    p.part(who("whip"), [(3, 0, 1, 0.9)], -9, 0.0, 0.5)
    return p.mix(size=1.2)


def round_won(rng):
    p = Piece(BPM, 8, rng, tail=2.4)
    p.part(who("trumpet"), notes("E4 A4 C#5 E5! . C#5 E5! .", 0.25, 0.8, 0.7) + [(2, n, 1.2, 0.95) for n in ("C#5", "E5", "A5")], -8, 0.2, 0.35)
    p.part(who("horn"), [(0, "A3", 1.6, 0.7), (2, "E4", 2, 0.85), (2, "A4", 2, 0.85)], -8, -0.35, 0.35, early=0.03)
    p.part(who("trombone"), [(2, n, 1, 0.85) for n in ("A2", "E3", "A3")], -9, 0.35, 0.3)
    p.part(who("xylophone"), notes("A5 C#6 E6 A6", 0.125, 0.6, 1.5) + later(notes("A6 E6 A6 C#7", 0.25, 0.6, 1.5), 2.5), -13, 0.4, 0.4)
    p.part(who("snare"), roll(0.5, 1.5, 0.3, 0.8) + [(2, 0, 1, 0.9)], -13, 0.05, 0.3)
    p.part(who("timpani"), [(0, "E2", 0.6, 0.7), (2, "A2", 3, 0.95)], -7, 0.1, 0.35)
    p.part(who("crash"), [(2, 0, 4, 0.8)], -15, 0.0, 0.4)
    return p.mix(size=1.3)


def round_lost(rng):
    """Four muted steps down, and a tuba sitting on the last one."""
    p = Piece(BPM, 8, rng, tail=1.8)
    p.part(who("trumpet-mute"), [(0, "E4", 0.8, 0.7), (1, "D#4", 0.8, 0.7), (2, "D4", 0.8, 0.7), (3, "C#4", 2.4, 0.75)], -8, 0.15, 0.35, early=0.03)
    p.part(who("bassoon"), notes("C3 . B2 . A#2 . A2 . . .", 0.5, 0.7, 0.6), -10, -0.2, 0.3)
    p.part(who("tuba"), [(3, "A1", 0.6, 0.6), (5.5, "A1", 0.5, 0.75)], -8, 0.35, 0.3)
    p.part(who("viola"), notes("A3+C4 . A3+B3 . G3+A#3 . G3+A3 . . . . A3", 0.5, 0.55, 0.5), -12, -0.3, 0.35)
    p.part(who("woodblock"), [(5.5, -7, 0.5, 0.7)], -16, 0.2, 0.4)
    return p.mix(size=1.0)


def match_won(rng):
    """The menu tune turns its hat around and smiles."""
    p = Piece(BPM, 16, rng, tail=3.5)
    tune = "A4 . E5 - - - D5 C#5 | D5 - E5 - F#5 - G#5 - | A5! - - - E5 - C#5 - | A5! - - - - - . ."
    p.part(who("trumpet-long"), notes(tune, 0.5, 0.85, 0.95), -8, 0.2, 0.4, early=0.02)
    p.part(who("horn"), notes(tune, 0.5, 0.8, 0.95, -12), -9, -0.35, 0.4, early=0.02)
    p.part(who("violin-long"), [(0, "C#5", 4, 0.6), (0, "E5", 4, 0.6), (4, "D5", 4, 0.7), (4, "F#5", 4, 0.7), (8, "E5", 8, 0.85), (8, "A5", 8, 0.85)], -18, -0.45, 0.4, release=0.5)
    p.part(who("trombone-long"), [(0, "A2", 3.8, 0.6), (0, "E3", 3.8, 0.6), (4, "D3", 1.9, 0.7), (6, "E3", 1.9, 0.75), (8, "A2", 7, 0.85), (8, "E3", 7, 0.85)], -11, 0.35, 0.3)
    p.part(who("tuba"), notes("A1 . E2 . A1 . E2 . | D2 . A1 . E2 . B1 . | A1! . E2 . A1 . E2 . | A1! . . . . . . .", 0.5, 0.75, 0.8), -8, 0.4, 0.25)
    p.part(who("snare"), drum("X.xxX.xxX.xxX.xx" * 2 + "X.xxX.xxX.xxXxxx" + "X...............", 0.25, 0.6) + roll(13, 3, 0.2, 0.5), -8, 0.05, 0.3)
    p.part(who("bass-drum"), drum("X...x...X...x..." * 3 + "X...", 0.25, 0.65), -6, 0.0, 0.3)
    p.part(who("timpani"), [(0, "A2", 1, 0.8), (4, "D3", 1, 0.8), (6, "E3", 1, 0.8), (8, "A2", 1, 0.9), (12, "A2", 3, 1.0)], -8, 0.1, 0.35)
    p.part(who("glockenspiel"), later(notes("A6 E6 C#6 E6 A6 E6 C#6 E6 | A6", 0.5, 0.5, 1.5), 8), -17, 0.4, 0.5)
    p.part(who("bells"), [(8, "A5", 6, 0.7), (12, "A5", 6, 0.8)], -17, -0.2, 0.5)
    p.part(who("crash"), [(0, 0, 4, 0.6), (8, 0, 4, 0.8), (12, 0, 6, 0.95)], -14, 0.0, 0.4)
    return p.mix(size=1.6)


def match_lost(rng):
    """The same tune on a marimba, a long way off, with its hat in its hands."""
    p = Piece(80, 14, rng, tail=3.0)
    tune = "A4 . E5 - - - D5 C5 | D5 - C5 - B4 - - . | A4 - - . E4 - A3 -"
    p.part(who("marimba"), notes(tune, 0.5, 0.5, 1.8), -8, -0.1, 0.5)
    p.part(who("clarinet"), [(11.0, "E4", 0.6, 0.4)], -16, 0.2, 0.5)
    p.part(who("harp"), notes("A2 . E3 . A3 . . . | E2 . B2 . G#3 . . . | A2 . E3 . A3 . . .", 0.5, 0.4, 3), -12, 0.25, 0.4)
    p.part(who("cello-long"), [(0, "A2", 4, 0.35), (4, "E3", 4, 0.35), (8, "A2", 5, 0.35)], -16, 0.35, 0.45, release=1.0)
    p.part(who("bass"), [(12, "A1", 2, 0.5)], -10, 0.3, 0.4)
    return p.mix(size=2.0)


# `loud` is the loudness of the file. `gain` is where it sits in the game: the hunt stays far under the world.
def piece(id, title, say, make, loop=False, loud=-18, gain=0.0):
    sound(f"music/{id}", title, group="music", say=say, bus="music", loud=loud, gain=gain, loop=loop, stereo=True, window=0.4 if not loop else 0.1, priority=10)(lambda rng, i, m=make: m(rng))


piece("menu", "Main menu", "The whole tune: a whistler, a lazy march and a trumpet that thinks it is in a duel.", menu, loop=True, gain=-4)
piece("hiding", "Hiding", "Tiptoeing pizzicato and marimba over a ticking clock. Exactly 30 seconds, and it ends as the Hunters come out.", hiding, loud=-17, gain=-6)
piece("hunters-out", "The Hunters are out", "A horn call and the crack of a whip.", hunters_out, loud=-14, gain=-4)
piece("hunt", "The hunt", "Light percussion that stays under the world, so you can listen.", hunt, loop=True, loud=-22, gain=-10)
piece("chase", "The chase", "Brass and snare swell over the hunt when a Prop you have hit runs off nearby.", chase, loop=True, gain=-6)
piece("frenzy", "The last 30 seconds", "One long climb. The final note lands as time runs out.", frenzy, loud=-13, gain=-5)
piece("round-won", "Round won", "A quick salute.", round_won, loud=-14, gain=-4)
piece("round-lost", "Round lost", "Four steps down and a tuba.", round_lost, loud=-16, gain=-4)
piece("match-won", "Match won", "The tune in a major key, with everybody playing.", match_won, loud=-13, gain=-4)
piece("match-lost", "Match lost", "The tune on a marimba, hat in hand.", match_lost, loud=-18, gain=-4)
