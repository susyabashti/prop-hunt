"""The game's signature: seven notes that everything else is built on, and the big piece that shows them off.

They are the first notes of the menu tune, a leap up, two steps down and up again:

    in minor, on the hunt     A E . D C . D E
    in major, when you win    A E . D C#. D E A

The same players always bring them in, so that they are known by their voice too: a lone whistler, a western guitar, a
bell, and voices. Nothing in a match whistles, though. There the guitar plays them.
"""
import numpy as np

from actions import confetti
from kit import dsp
from kit.band import Piece, later, notes, repeat, swell
from kit.whistler import phrase
from players import choir, drum, guitar, roll, swelling_cymbal, who

HOOK = "A4 . E5 - - - D5 C5 | D5 - E5 - - - . ."
HOOK_WON = "A4 . E5 - - - D5 C#5 | D5 - E5 - A5 - - -"

THEME = """A4 . E5 - - - D5 C5 | D5 - E5 - A4 - - - | G4 . E5 - - - D5 C5 | D5 - B4 - G4 - - - |
           A4 . F5 - - - E5 D5 | E5 - G5 - C5 - - - | B4 - D5 - C5 - B4 - | A4 - - - - - . ."""
BRIDGE = """D4 - F4 - A4 - - - | G4 - F4 E4 - - . . | D4 - F4 - A4 - C5 - | B4 - A4 - E4 - - - |
            F4 - A4 - C5 - - - | B4 - G4 - D5 - - - | E5 - - - D5 - C5 - | B4 - - - G#4 - - -"""
# Root, fifth below or above it, and three notes for the middle and for the top.
CHORDS = {
    "am": ("A1", "E2", "A3+C4+E4", "E4+A4+C5"), "c": ("C2", "G1", "G3+C4+E4", "E4+G4+C5"), "g": ("G1", "D2", "G3+B3+D4", "D4+G4+B4"),
    "f": ("F1", "C2", "A3+C4+F4", "F4+A4+C5"), "e": ("E1", "B1", "G#3+B3+E4", "E4+G#4+B4"), "dm": ("D2", "A1", "A3+D4+F4", "F4+A4+D5"),
    "a": ("A1", "E2", "A3+C#4+E4", "E4+A4+C#5"), "d": ("D2", "A1", "A3+D4+F#4", "F#4+A4+D5"),
}
UNDER_THEME = ["am", "am", "c", "g", "f", "c", "e", "am"]
UNDER_BRIDGE = ["dm", "c", "dm", "e", "f", "g", "am", "e"]


def bars(chords, which, strength=0.6, length=3.95):
    """One held chord to a bar."""
    return [n for k, c in enumerate(chords) for n in later(notes(CHORDS[c][which], 4, strength, length / 4), k * 4)]


def whistles(p, rng, line, at, step, level, pan=-0.05, hall=0.5):
    """The lone whistler. Notes that touch are one breath."""
    tune = notes(line, step, 0.8, 0.97)
    breaths, last = [], None
    for b, n, l, s in tune:
        if last is None or b - last > step * 0.6:
            breaths.append([])
        breaths[-1].append((b, n, l, s))
        last = b + l
    for breath in breaths:
        first = breath[0][0]
        x = phrase([((b - first) * p.beat, l * p.beat, 440 * 2 ** ((n + 12 - 69) / 12), s) for b, n, l, s in breath], rng)
        p.add(x / dsp.peak(x) * 0.5, (at + first) * p.beat - 0.03, dsp.db(level), pan, hall)


def gallop(chords, octave=0, strength=0.55):
    """The horse: long, short, short."""
    out = []
    for k, c in enumerate(chords):
        root, fifth = CHORDS[c][:2]
        line = f"{root}! . {root} {root} {root} . {root} {root} {fifth}! . {root} {root} {root} . {root} {root}"
        out += later(notes(line, 0.25, strength, 0.9, 12 * octave), k * 4)
    return out


def strum(chords, strength=0.55):
    """The guitar's own pattern: the low string, and three times the thin ones."""
    out = []
    for k, c in enumerate(chords):
        root, fifth, mid, _ = CHORDS[c]
        a, b, d = mid.split("+")
        up = lambda n: n[:-1] + str(int(n[-1]) + 1)
        out += later(notes(f"{up(root)}! {a} {b} {d} {up(fifth)} {a} {d} {b}", 0.5, strength, 1.6), k * 4)
    return out


def theme(rng):
    """Two minutes, as the titles of a film: a lone whistle, a guitar, a ride, a duel, and everybody at once."""
    bpm = 112
    whole = 4 + 4 + 8 + 8 + 8 + 2 + 8 + 8 + 8
    p = Piece(bpm, whole * 4, rng, tail=5.0)
    at = lambda bar: bar * 4
    dawn, answer, ride, wide, duel, still, storm, storm2, won = np.cumsum([0, 4, 4, 8, 8, 8, 2, 8, 8]).tolist()

    # Dawn. A bell, a low string that never moves, and the seven notes, whistled.
    p.part(who("bells"), [(at(dawn), "A4", 8, 0.6), (at(answer), "A4", 8, 0.5), (at(ride) - 4, "E4", 6, 0.45)], -13, 0.15, 0.7)
    p.part(who("cello-long"), [(0, "A2", 15.5, 0.40), (0, "E3", 15.5, 0.32), (16, "A2", 15.5, 0.5), (16, "E3", 15.5, 0.45)], -15, 0.3, 0.5, release=1.2)
    p.part(who("violin-shake"), [(8, "E5", 8, 0.2), (16, "A5", 14, 0.22)], -25, -0.45, 0.6, release=1.0)
    whistles(p, rng, "A4 . E5 - - - D5 C5 | D5 - E5 - - - - . ", at(1), 0.5, -17, hall=0.8)
    p.part(who("jaw-harp"), [(b, -3.77, 2.5, 0.6) for b in (0.0, 8.0, 12.0, 16, 20, 24, 28)], -14, -0.35, 0.3)
    p.part(who("claves"), [(at(3) + 2, 0, 1, 0.4), (at(3) + 3, 0, 1, 0.5)], -17, 0.4, 0.7)
    # The guitar takes them over, two octaves down.
    guitar(p, later(notes("A2 . E3 - - - D3 C3 | D3 - E3 - A2 - - - | G2 . E3 - - - D3 C3 | D3 - B2 - E2 - - -", 0.5, 0.85, 1.6), at(answer)), -7, 0.1, 0.35, 0.5)
    p.part(who("bass-drum"), [(at(answer) + k * 4, 0, 2, 0.55) for k in range(4)] + [(at(ride) - 1, 0, 1, 0.5)], -9, 0, 0.4)
    p.part(who("side-stick"), later(drum("............x.xx" * 3 + "x.xxx.xxx.xxxxxx", 0.25, 0.5), at(answer)), -15, -0.15, 0.4)
    choir(p, [(at(answer) + 12, n, 3.6, 0.4) for n in ("E3", "B3", "E4")], -20, voices="hum")
    p.part(who("whip"), [(at(ride) - 1, 0, 1, 0.8)], -13, 0.35, 0.6)

    # The ride: guitar, horse, and the whole tune whistled.
    a = at(ride)
    guitar(p, later(strum(UNDER_THEME), a), -6, 0.28, 0.2)
    p.part(who("bass"), [n for k, c in enumerate(UNDER_THEME) for n in later(notes(f"{CHORDS[c][0]}! - {CHORDS[c][1]} -", 1, 0.65, 0.8), a + k * 4)], -9, 0.35, 0.2)
    whistles(p, rng, THEME, a, 0.5, -17.5, hall=0.6)
    p.part(who("side-stick"), later(repeat(drum("x.xxx.xxx.xxx.xx", 0.25, 0.42), 4, 8), a), -17, -0.2, 0.25)
    p.part(who("jaw-harp"), [(a + k * 2 + (1 if k % 2 else 0), -3.77 if k < 4 or k > 13 else 1.23, 0.9, 0.5) for k in range(0, 16) if k // 2 in (0, 1, 6, 7)], -17, -0.4, 0.2)
    p.part(who("frame"), later(repeat(drum("X.......x.....x.", 0.25, 0.5), 4, 8), a), -12, -0.05, 0.25)
    p.part(who("harp"), later(bars(UNDER_THEME, 2, 0.4), a), -17, -0.4, 0.5)
    choir(p, later([(4, "E4", 3.5, 0.5), (4, "A3", 3.5, 0.5), (12, "D4", 3.5, 0.5), (12, "G3", 3.5, 0.5), (20, "E4", 3.5, 0.55), (20, "G3", 3.5, 0.55), (28, "E4", 3.6, 0.6), (28, "C4", 3.6, 0.6), (28, "A3", 3.6, 0.6)], a), -18, voices="hum")

    # Wide country: horns and violins sing it, the strings take over the horse, and the voices answer at the end of every line.
    a = at(wide)
    p.part(who("horn"), later(notes(THEME, 0.5, 0.85, 0.96), a), -5.5, -0.3, 0.4, early=0.03)
    p.part(who("violin-long"), later(notes(THEME, 0.5, 0.7, 0.98), a), -9.5, -0.45, 0.4, release=0.3, early=0.05)
    guitar(p, later(strum(UNDER_THEME, 0.6), a), -9, 0.28, 0.2)
    p.part(who("cello-bow"), later(gallop(UNDER_THEME, 1), a), -12, 0.32, 0.2)
    p.part(who("bass-bow"), later(gallop(UNDER_THEME), a), -12, 0.45, 0.2)
    p.part(who("viola-shake"), later(bars(UNDER_THEME, 2, 0.45), a), -21, 0.1, 0.4, release=0.4)
    choir(p, later([n for k in (1, 3, 5, 7) for c in [UNDER_THEME[k]] for n in later(notes(CHORDS[c][2] + "! " + CHORDS[c][2] + "!", 1, 0.7, 0.8), k * 4 + 1.0) + later(notes(CHORDS[c][3], 1.0, 0.7, 1.0), k * 4 + 3.0)], a), -16)
    p.part(who("snare"), later(repeat(drum("x.xxx.xxx.xxx.xx", 0.25, 0.42), 4, 7) + later(drum("x.xxx.xxxxxxXXXX", 0.25, 0.5), 28), a), -13, 0.05, 0.3)
    p.part(who("bass-drum"), later(repeat(drum("X.......x.......", 0.25, 0.6), 4, 8), a), -8, 0, 0.3)
    p.part(who("timpani"), [(a + k * 4, n, 2, 0.6) for k, n in enumerate(("A2", "A2", "C3", "G2", "F2", "C3", "E2", "A2"))], -11, 0.1, 0.35)
    p.part(who("tambourine"), later(repeat(drum("....x.......x...", 0.25, 0.45), 4, 8), a), -21, -0.3, 0.3)
    swelling_cymbal(p, "1.5s", a, -17)

    # The duel: one trumpet, slow chords, the bell, and nobody moves.
    a = at(duel)
    p.part(who("trumpet-long"), later(swell(notes(BRIDGE, 0.5, 0.72, 0.97), [(0, 0.85), (16, 1.0), (28, 1.2)]), a), -8, 0.12, 0.6, release=0.2, early=0.03)
    p.part(who("cello-long"), later(swell([n for k, c in enumerate(UNDER_BRIDGE) for n in later(notes({"dm": "D3+A3", "c": "C3+G3", "e": "E3+B3", "f": "F3+C4", "g": "G2+D3", "am": "A2+E3"}[c], 4, 0.55, 0.99), k * 4)], [(0, 0.8), (31, 1.3)]), a), -14, 0.3, 0.45, release=0.5)
    p.part(who("violin-long"), later(swell(bars(UNDER_BRIDGE, 3, 0.5), [(0, 0.7), (31, 1.4)]), a), -20, -0.4, 0.5, release=0.5)
    choir(p, later(swell(bars(UNDER_BRIDGE, 2, 0.6), [(0, 0.55), (16, 0.8), (31, 1.35)]), a), -17, voices="hum")
    p.part(who("harp"), [(a + k * 4 + j * 0.5, n, 3, 0.45) for k, c in enumerate(UNDER_BRIDGE) for j, n in enumerate([CHORDS[c][0][:-1] + str(int(CHORDS[c][0][-1]) + 1)] + CHORDS[c][2].split("+") + CHORDS[c][3].split("+")[1:])], -14, -0.3, 0.5)
    p.part(who("bells"), [(a, "D5", 6, 0.5), (a + 16, "A4", 6, 0.55)], -17, 0.3, 0.7)
    p.part(who("bass-drum"), [(a + k * 4 + b, 0, 1, 0.45 + 0.05 * k) for k in range(8) for b in ((0, 3.5) if k < 6 else (0, 2, 3, 3.5))], -9, 0, 0.35)
    p.part(who("timpani"), [(a + k * 4, n, 3, 0.4 + 0.06 * k) for k, n in enumerate(("D3", "C3", "D3", "E2", "F2", "G2", "A2", "E2"))] + later([(b, "E2", 0.4, 0.3 + 0.6 * k / 16) for k, b in enumerate(np.arange(2, 4, 0.125))], a + 28), -10, 0.1, 0.4)
    p.part(who("claves"), later(repeat(drum("....x...", 0.5, 0.35), 4, 8), a), -23, 0.45, 0.6)
    p.part(who("horn"), later(notes("E4 - - - - - - -", 0.5, 0.7, 0.98), a + 28), -13, -0.35, 0.4)

    # Silence. Then the seven notes, alone.
    a = at(still)
    p.part(who("whip"), [(a, 0, 1, 1.0)], -7, 0.3, 0.8)
    p.part(who("bells"), [(a, "A4", 8, 0.8)], -11, -0.1, 0.8)
    whistles(p, rng, "A4 . E5 - - - D5 C5 | D5 - E5 - . . . .", a + 0.5, 0.5, -16, hall=0.9)
    p.part(who("snare"), roll(a + 5.5, 2.5, 0.15, 0.95), -9, 0.05, 0.35)
    p.part(who("timpani"), [(b, "E2", 0.4, 0.35 + 0.6 * (b - a - 6) / 2) for b in np.arange(a + 6, a + 8, 0.125)], -10, 0.1, 0.35)
    swelling_cymbal(p, "1.5s", at(storm), -10)

    # Everybody at once, twice: the second time the voices have the tune as well.
    for turn, a in enumerate((at(storm), at(storm2))):
        chords = UNDER_THEME if turn == 0 else ["am", "am", "c", "g", "f", "c", "f", "g"]
        tune = THEME if turn == 0 else """A4 . E5 - - - D5 C5 | D5 - E5 - A4 - - - | G4 . E5 - - - D5 C5 | D5 - B4 - G4 - - - |
                                          A4 . F5 - - - E5 D5 | E5 - G5 - C5 - - - | F5 - - - E5 - F5 - | G5 - - - A5 - B5 -"""
        line = notes(tune, 0.5, 0.88, 0.95)
        up = [(b, n + 12, l, s) for b, n, l, s in line]
        p.part(who("trumpet-long"), later(line, a), -7, 0.22, 0.35, early=0.03)
        p.part(who("trumpet"), later(line, a), -13, 0.28, 0.3)
        p.part(who("horn"), later([(b, n - (12 if n > 76 else 0), l, s) for b, n, l, s in line], a), -8, -0.3, 0.35, early=0.03)
        p.part(who("violin-long"), later(line, a), -10, -0.45, 0.35, release=0.25, early=0.05)
        p.part(who("violin-shake"), later(up if turn else line, a), -16, -0.5, 0.4, release=0.25, early=0.04)
        guitar(p, later([(b, n - 12, l * 1.3, s) for b, n, l, s in line], a), -7, 0.12, 0.25)
        choir(p, later(bars(chords, 2, 0.8) + bars(chords, 3, 0.75), a), -15 if turn == 0 else -14)
        if turn:
            choir(p, later(line, a), -13, release=0.2)
            p.part(who("glockenspiel"), later(up, a), -21, 0.45, 0.5)
        p.part(who("trombone-long"), later([n for k, c in enumerate(chords) for n in later(notes({"am": "A2+E3+A3", "c": "C3+G3+C4", "g": "G2+D3+G3", "f": "F2+C3+A3", "e": "E2+B2+G#3"}[c], 4, 0.75, 0.93), k * 4)], a), -11, 0.35, 0.3, early=0.03)
        p.part(who("trombone"), later([n for k, c in enumerate(chords) for n in later(notes({"am": ". A3+E4! A3+E4", "c": ". G3+E4! G3+E4", "g": ". G3+D4! G3+D4", "f": ". A3+F4! A3+F4", "e": ". G#3+E4! G#3+E4"}[c], 0.5, 0.75, 0.6), k * 4 + 2.5)], a), -14, 0.3, 0.3)
        p.part(who("tuba"), later([n for k, c in enumerate(chords) for n in later(notes(f"{CHORDS[c][0]}! - {CHORDS[c][1]} -", 1, 0.8, 0.8), k * 4)], a), -10, 0.4, 0.25)
        p.part(who("cello-bow"), later(gallop(chords, 1, 0.7), a), -9, 0.32, 0.2)
        p.part(who("bass-bow"), later(gallop(chords, 0, 0.7), a), -9, 0.45, 0.2)
        p.part(who("viola-bow"), later([(b, n, l, s) for b, n, l, s in gallop(["am"] * 0 + chords, 2, 0.6)], a), -14, 0.0, 0.25)
        p.part(who("snare"), later(repeat(drum("X.xxX.xxX.xxX.xx", 0.25, 0.6), 4, 7) + later(drum("X.xxX.xxXxxxXXXX", 0.25, 0.7), 28), a), -8, 0.05, 0.3)
        p.part(who("bass-drum"), later(repeat(drum("X.....x.X.....x." if turn else "X.......X.....x.", 0.25, 0.75), 4, 8), a), -5, 0, 0.3)
        p.part(who("tom"), later(repeat(drum("X..x..x.X..x..x.", 0.25, 0.6), 4, 8), a), -13, -0.25, 0.3)
        root = {"am": "A2", "c": "C3", "g": "G2", "f": "F2", "e": "E2"}
        p.part(who("timpani"), later([n for k, c in enumerate(chords) for n in ((k * 4, root[c], 1, 0.9), (k * 4 + 2, root[c], 1, 0.7), (k * 4 + 3.5, root[c], 0.5, 0.7))], a), -9, 0.1, 0.3)
        p.part(who("crash"), [(a, 0, 6, 0.85), (a + 16, 0, 5, 0.7)], -14, 0, 0.4)
        p.part(who("anvil"), later(repeat(drum("....x.......x...", 0.25, 0.6), 4, 8), a), -22, 0.4, 0.4)
        p.part(who("whip"), [(a + 7, 0, 1, 0.8), (a + 15, 0, 1, 0.8), (a + 23, 0, 1, 0.8)], -14, 0.35, 0.5)
        p.part(who("bells"), [(a, "A4", 6, 0.8), (a + 16, "F4", 6, 0.8)], -16, -0.2, 0.6)

    # Won: the seven notes in major, twice as slow, with everything there is. Then the whistler, walking off.
    a, top = at(won), at(won) + 12
    slow = later(notes("A4 - E5 - - - D5 C#5 | D5 - E5 - A5 - - - - -", 1, 0.95, 0.97), a)
    for name, level, pan in (("trumpet-long", -6, 0.2), ("horn", -8, -0.3), ("violin-long", -9, -0.45)):
        p.part(who(name), [(b, n - (12 if name == "horn" and n > 76 else 0), l, s) for b, n, l, s in slow], level, pan, 0.4, release=0.5, early=0.03)
    p.part(who("trumpet"), slow, -11, 0.28, 0.35)
    guitar(p, [(b, n - 12, l * 1.2, s) for b, n, l, s in slow], -8, 0.1, 0.3, 0.6)
    choir(p, slow, -12)
    grand = [("a", 0, 4), ("a", 4, 4), ("d", 8, 2), ("e", 10, 2), ("a", 12, 6)]
    choir(p, [(a + b, n, l, 0.9) for c, b, l in grand for w in (2, 3) for n in CHORDS[c][w].split("+")], -14, release=1.2)
    low = {"a": ("A1", "A2", "E3", "A3"), "d": ("D2", "D3", "A3", "D3"), "e": ("E1", "E2", "B2", "G#3")}
    p.part(who("tuba"), [(a + b, low[c][0], l, 0.9) for c, b, l in grand], -10, 0.4, 0.3)
    p.part(who("trombone-long"), [(a + b, n, l * 0.97, 0.9) for c, b, l in grand for n in low[c][1:]], -10, 0.35, 0.35, release=0.6, early=0.03)
    ride_on = gallop(["a", "a"], 0, 0.7) + later(gallop(["d"], 0, 0.75)[:6] + later(gallop(["e"], 0, 0.8)[:6], 2), 8)
    p.part(who("bass-bow"), later(ride_on, a), -10, 0.45, 0.25)
    p.part(who("cello-bow"), later([(b, n + 12, l, s) for b, n, l, s in ride_on], a), -10, 0.3, 0.25)
    p.part(who("violin-bow"), later([(b, m, l, s * 0.9) for b, n, l, s in ride_on for m in {9: (73, 76), 4: (71, 76) if b >= 10 else (73, 76), 2: (74, 78), 11: (71, 76)}[n % 12]], a), -17, -0.4, 0.3)
    p.part(who("timpani"), [(a + b, n, 1, 0.95) for b, n in ((0, "A2"), (2, "E2"), (4, "A2"), (6, "E2"), (8, "D3"), (10, "E2"), (11, "E2"))] + [(b, "A2", 0.5, 0.95 - 0.12 * (b - top)) for b in np.arange(top, top + 4, 0.125)], -8, 0.1, 0.4)
    p.part(who("snare"), later(drum("X.xxX.xxX.xxX.xx" * 2 + "X.xxX.xxX.xxXxxxX", 0.25, 0.7), a), -8, 0.05, 0.3)
    p.part(who("bass-drum"), [(a + b, 0, 3, 0.95) for b in (0, 2, 4, 6, 8, 10, 12)], -4, 0, 0.35)
    p.part(who("crash"), [(a, 0, 6, 0.9), (a + 8, 0, 4, 0.7), (top, 0, 9, 1.0)], -11, 0, 0.45)
    swelling_cymbal(p, "1.5s", top, -14)
    p.part(who("bells"), [(a, "A4", 8, 0.8), (top, "A4", 9, 0.95), (top, "E5", 9, 0.7)], -14, -0.2, 0.7)
    p.part(who("glockenspiel"), later(notes("A6 E6 C#6 E6 A6 E6 C#6 E6 A6", 0.25, 0.5, 2), top), -20, 0.4, 0.6)
    p.part(who("violin-shake"), [(top, n, 6, 0.8) for n in ("A5", "E5", "C#5")], -14, -0.45, 0.5, release=1.5)
    # Low strings stay, and the guitar and the whistle tip their hats.
    p.part(who("cello-long"), [(top + 6, "A2", 11, 0.4), (top + 6, "E3", 11, 0.35)], -15, 0.3, 0.5, release=2.5)
    whistles(p, rng, "A4 . E5 - - - - - - - . .", top + 8, 0.5, -19, hall=0.95)
    guitar(p, [(top + 13 + 0.5 * k, n, 6, 0.7 - 0.06 * k) for k, n in enumerate(("A2", "E3", "A3", "C#4"))], -12, 0.1, 0.5, 1.5)
    p.part(who("bells"), [(top + 15, "A4", 8, 0.5)], -15, 0.2, 0.9)
    return p.mix(size=2.2)


# ------------------------------------------------------------ A new level

STEP = 0.15                                        # Seconds. The notes of HOOK_WON after the lock, twice as fast as in the menu.
SLAM, HITS = 0.80, (0.0, 6 * STEP, 8 * STEP, 10 * STEP)  # The hits, in seconds after the lock. The last one is the big one. The picture follows them: kHits in game/ui/level_up.cpp.
XP = ("E4", "G4", "A4", "C5", "D5", "E5", "G5", "A5", "C6", "D6", "E6", "G#6")


def level_up(rng, locked):
    """Low strings and drums hold their breath. The badge slams in on the first of the seven notes and locks on the leap."""
    beat = 0.5
    p = Piece(120, (locked + 3.0) / beat, rng, tail=1.1, loose=0.002)
    t = lambda s: (locked + s) / beat              # Beats, from seconds after the lock.
    d, e, a = HITS[1:]
    p.part(who("cello-long"), [(0.05, "A2", t(0) - 0.1, 0.55), (0.05, "E3", t(0) - 0.1, 0.5)], -13, 0.3, 0.3, release=0.15)
    p.part(who("timpani"), [(b, "E2", 0.4, 0.25 + 0.65 * b / t(-0.24)) for b in np.arange(0.1, t(-0.24), 0.14)], -11, 0.1, 0.35)
    p.part(who("snare"), roll(0.3, t(0) - 0.35, 0.10, 0.75), -14, 0.05, 0.3)
    swelling_cymbal(p, "1.5s", t(0), -13)
    # The seven notes.
    lift = SLAM - locked
    line = [(lift, "A4", 0.20, 0.8), (0, "E5", 0.52, 0.9), (4 * STEP, "D5", 0.13, 1.0), (5 * STEP, "C#5", 0.13, 1.0), (d, "D5", 0.24, 0.9), (e, "E5", 0.24, 0.95), (a, "A5", 1.25, 1.0)]
    tune = [(t(s), n, l / beat, v) for s, n, l, v in line]
    under = lambda by, share=1.0: [(b, m - by, l * share, v) for (b, n, l, v) in tune for m in notes(n, 1)[0][1:2]]
    p.part(who("trumpet-long"), tune, -5.5, 0.2, 0.35, release=0.25, early=0.03)
    p.part(who("trumpet"), tune, -7, 0.25, 0.25)
    p.part(who("horn"), under(12), -7, -0.3, 0.35, release=0.3, early=0.03)
    p.part(who("violin-long"), tune, -10, -0.45, 0.35, release=0.3, early=0.05)
    guitar(p, under(12), -3, 0.05, 0.25, 0.15)
    whistle = phrase([(s - lift, l, 440 * 2 ** ((notes(n, 1)[0][1] + 12 - 69) / 12), v * 0.8) for s, n, l, v in line], rng)
    p.add(whistle / dsp.peak(whistle) * 0.5, SLAM - 0.03, dsp.db(-17), -0.1, 0.5)
    # Under it: one chord to every hit.
    hits = [(0, "a", 0.40), (d, "d", 0.24), (e, "e", 0.24), (a, "a", 1.35)]
    low = {"a": ("A1", "A2", "E3", "A3"), "d": ("D2", "D3", "A3", "D3"), "e": ("E1", "E2", "B2", "G#3")}
    choir(p, [(t(s), n, l / beat, 0.9) for s, c, l in hits for w in (2, 3) for n in CHORDS[c][w].split("+")] + [(t(a), "A5", 2.8, 0.9)], -13, release=0.3, early=0.07)
    p.part(who("trombone"), [(t(s), n, 0.6, 0.9) for s, c, l in hits for n in low[c][1:]], -11, 0.35, 0.3)
    p.part(who("trombone-long"), [(t(s), n, l / beat, 0.85) for s, c, l in (hits[0], hits[3]) for n in low[c][1:]], -12, 0.35, 0.3, release=0.4, early=0.03)
    p.part(who("tuba"), [(t(s), low[c][0], 0.8, 0.9) for s, c, l in hits], -10, 0.4, 0.25)
    p.part(who("violin-shake"), [(t(a), n, 3.0, 0.85) for n in ("C#5", "E5", "A5")], -18, -0.4, 0.4, release=0.9)
    p.part(who("timpani"), [(t(0), "A2", 1, 1.0), (t(d), "D3", 0.5, 0.85), (t(e), "E2", 0.5, 0.9), (t(a), "A2", 3, 1.0)], -7, 0.1, 0.35)
    p.part(who("bass-drum"), [(t(0), 0, 1.5, 0.9), (t(d), 0, 0.5, 0.7), (t(e), 0, 0.5, 0.75), (t(a), 0, 3, 1.0)], -4, 0, 0.3)
    p.part(who("snare"), [(t(s), 0, 1, v) for s, v in ((0, 0.9), (2 * STEP, 0.4), (3 * STEP, 0.5), (4 * STEP, 0.6), (5 * STEP, 0.6), (d, 0.85), (e, 0.85), (a, 0.95))], -10, 0.05, 0.3)
    p.part(who("crash"), [(t(0), 0, 1.0, 0.6), (t(a), 0, 5, 0.95)], -13, 0, 0.4)
    p.part(who("bells"), [(t(0), "E5", 1.2, 0.6), (t(a), "A4", 6, 0.95)], -13, -0.2, 0.6)
    p.part(who("glockenspiel"), [(t(a) + k * 0.24, n, 3, 0.5) for k, n in enumerate(("A6", "E6", "C#6", "E6", "A6"))], -23, 0.4, 0.6)
    p.add(confetti(rng, 1.2), locked + a, dsp.db(-19), 0.0, 0.3)
    # The guitar has the last word, and a whip.
    guitar(p, [(t(a + 0.84 + 0.14 * k), n, 2.5, 0.8) for k, n in enumerate(("A2", "E3", "A3"))], -10, 0.05, 0.35, 0.7)
    p.part(who("whip"), [(t(a + 1.12), 0, 1, 0.8)], -20, 0.3, 0.5)
    # The last hit is the one to remember: a little more on it, and a little less on what comes before and after.
    x = p.mix(size=1.3)
    at, gain = zip((0, 0), (locked, -1.5), (locked + e, -1.5), (locked + a - 0.06, 0), (locked + a - 0.03, 2), (locked + a + 0.35, 2), (locked + a + 1.2, -2.5), (locked + 9, -2.5))
    return x * dsp.db(np.interp(np.arange(len(x)) / dsp.SR, at, gain))[:, None]


def xp(rng, i):
    """The guitar climbs the notes of the tune. The first eight end at home, all twelve on the note that asks for the level-up."""
    p = Piece(120, 0.5, rng, tail=0.35, loose=0)
    guitar(p, [(0, XP[i], 0.5, 0.75)], -8, 0, 0.12, 0.15)
    p.part(who("marimba"), [(0, XP[i], 0.6, 0.6)], -7, 0, 0.15)
    return p.mix(size=0.5).mean(1)


def weapon_level(rng, slam, locked, step=0.11):
    """The same leap, and up, by the guitar alone. No long notes: a hunt has to stay audible. Nothing high, or it would pass for a whistle."""
    beat = 0.5
    p = Piece(120, (locked + 3 * step + 0.25) / beat, rng, tail=0.35, loose=0.001)
    line = [(slam, "A2", 0.13), (locked, "E3", 0.11), (locked + step, "D3", 0.11), (locked + 2 * step, "E3", 0.11), (locked + 3 * step, "A3", 0.3)]
    score = [(s / beat, n, l / beat, 0.7 + 0.07 * k) for k, (s, n, l) in enumerate(line)]
    guitar(p, score, -4, 0.05, 0.12, 0.15)
    p.part(who("guitar-muted"), [(b, notes(n, 1)[0][1] + 12, l, v) for b, n, l, v in score], -9, -0.15, 0.12)
    p.part(who("bass"), [(b, notes(n, 1)[0][1] - (12 if n != "A2" else 0), l, v) for b, n, l, v in score], -10, 0.2, 0.1)
    p.part(who("frame"), [(locked / beat, 0, 0.6, 0.6), ((locked + 3 * step) / beat, 0, 0.8, 0.8)], -10, 0, 0.15)
    p.part(who("side-stick"), [((locked + k * step) / beat, 0, 0.5, 0.35 + 0.1 * k) for k in range(4)], -19, -0.1, 0.15)
    return p.mix(size=0.6)
