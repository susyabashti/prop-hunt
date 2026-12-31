"""Who plays the music: every instrument and drum by its short name, and how drums are written down."""
import numpy as np

from kit import dsp
from kit.band import Player
from kit.dsp import SR
from kit.sources import take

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
    "guitar": ("soundfont", "guitar-electric"), "guitar-steel": ("soundfont", "guitar-steel"), "guitar-muted": ("soundfont", "guitar-muted"),
    "choir-left": ("soundfont", "choir-ah", r"left"), "choir-right": ("soundfont", "choir-ah", r"right"),
    "hum-left": ("soundfont", "choir-oh", r"left"), "hum-right": ("soundfont", "choir-oh", r"right"),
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
        elif name == "jaw-harp":
            _band[name] = Player("jaw-harp", "JawHarp-SFZ-20200606/samples", r"harp(15|16|17|18|19|20|21)\.", tuned=False, body=0.3)
        elif name in WHO:
            sung = WHO[name][0] == "soundfont"                      # Their octaves are known. Voices take a while to open.
            _band[name] = Player(*WHO[name], octave=0 if sung else None, body=1.0 if "choir" in WHO[name][1] else 0.25)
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


def twang(x):
    """What the amplifier of a western guitar does: a hard, wiry edge, a slow shiver, and a coil of springs that rings after it."""
    x = dsp.lowpass(dsp.bell(dsp.highpass(x, 70), 1900, 2.5, 0.8), 5200)
    x = dsp.drive(x / (dsp.peak(x) + 1e-9), 1.6)
    t = np.arange(len(x)) / SR
    x = x * (1 - 0.30 * (0.5 + 0.5 * np.sin(2 * np.pi * 5.6 * t)))
    spring = dsp.room(1.9, 2.3, np.random.default_rng(3), bright=3400, early=((0.034, 0.6), (0.071, 0.5), (0.108, 0.4)), stereo=False, start=0.03)
    y = x + 0.42 * dsp.bandpass(dsp.through(x, spring)[:len(x)], 250, 4200)
    return y / (dsp.peak(y) + 1e-9) * dsp.peak(x) * 0.35


def guitar(piece, score, level, pan=0.0, hall=0.2, release=0.25, wire=-5):
    """The western guitar: a steel one through the amplifier, and an electric one under it that is all wire. `wire` is how much."""
    piece.part(who("guitar-steel"), score, level, pan, hall, release, eq=twang)
    piece.part(who("guitar"), score, level + wire, pan, hall, release, eq=twang)


def choir(piece, score, level, hall=0.5, release=0.5, voices="choir", early=0.09):
    """Two rows of singers, one on each side."""
    for side, pan in (("left", -0.65), ("right", 0.65)):
        piece.part(who(f"{voices}-{side}"), score, level, pan, hall, release, early)


def swelling_cymbal(piece, name, ends_at, level, pan=0.1):
    """A cymbal roll that peaks on a beat."""
    x = take("percussion", HIT + f"Suspended Cymbal 1/susCymb1_cresc_{name}.wav")
    top = int(np.argmax(dsp.follow(np.abs(x), 0.02, 0.05)))
    piece.add(x / dsp.peak(x), ends_at * piece.beat - top / SR, dsp.db(level), pan, 0.3)
