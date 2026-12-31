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
