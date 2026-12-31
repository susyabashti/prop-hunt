"""Menu sounds: paper, wood and a toy xylophone. Short, soft, and never in the way."""
import numpy as np

import celebrations
import handling
from actions import bell, glitter
from impacts import brass, china, cork, real, unit, wood, xylophone
from kit import dsp, modal
from kit.bank import sound
from kit.dsp import curve, decay, noise, place, seconds
from kit.sources import foley, take
from players import who
from weapons import cloth, metal

G5, C6, G6 = "Xylo_Hard_G5_ff_01_far.wav", "Xylo_Hard_C6_ff_01_far.wav", "Xylo_Hard_G6_ff_01_far.wav"


def paper(rng, i, speed=1.0):
    x = dsp.highpass(foley(f"rpg-audio/{('bookFlip1', 'bookFlip2', 'bookFlip3')[i % 3]}"), 500)
    return unit(dsp.varispeed(x, speed))


def ui(id, title, say, loud=-24, **options):
    return sound(f"interface/{id}", title, group="interface", say=say, bus="interface", loud=loud, stereo=True, priority=8, **options)


@ui("press", "Press a button", "A wooden button that travels and lands.", variants=3)
def _(rng, i):
    return place(0.12, (0, wood(rng, 760, 0.02), 0.35), (0.018, wood(rng, 520 + 25 * i, 0.045), 1), (0.018, unit(modal.knock(0.001, rng, 5000, 700)), 0.20))


@ui("hover", "Point at something", "Barely there.", loud=-36, variants=3)
def _(rng, i):
    return place(0.05, (0, wood(rng, 1150 + 60 * i, 0.018), 1))


@ui("back", "Go back", "The same button, lower.")
def _(rng, i):
    return place(0.14, (0, wood(rng, 560, 0.03), 0.6), (0.026, wood(rng, 390, 0.05), 1))


@ui("open", "A panel opens", "Paper sliding into place.", loud=-27, variants=2)
def _(rng, i):
    return place(0.4, (0, paper(rng, i, 1.15), 1), (0.10, wood(rng, 620, 0.03), 0.22))


@ui("close", "A panel closes", "The paper goes back.", loud=-28, variants=2)
def _(rng, i):
    x = paper(rng, i + 1, 1.35)
    return place(0.35, (0, x[::-1][:seconds(0.22)], 0.7), (0.17, wood(rng, 430, 0.04), 0.4))


@ui("tab", "Change tab", "A quick flick.", loud=-27, variants=2)
def _(rng, i):
    return place(0.16, (0, paper(rng, i, 1.9)[:seconds(0.10)], 0.6), (0.012, wood(rng, 820, 0.03), 0.8))


@ui("on", "Switch on", "Up.")
def _(rng, i):
    return place(0.18, (0, wood(rng, 560, 0.03), 0.8), (0.045, wood(rng, 840, 0.04), 1))


@ui("off", "Switch off", "Down.")
def _(rng, i):
    return place(0.18, (0, wood(rng, 840, 0.03), 0.8), (0.045, wood(rng, 560, 0.04), 1))


@ui("slide", "Move a slider", "One notch.", loud=-34, variants=2)
def _(rng, i):
    return place(0.04, (0, wood(rng, 980 + 40 * i, 0.014), 1))


@ui("ready", "Ready", "Two bright notes: you are in.", loud=-19)
def _(rng, i):
    return place(0.8, (0, wood(rng, 520, 0.04), 0.4), (0.01, xylophone(G5, 2, 0.5), 0.8), (0.10, xylophone(C6, 2, 0.7), 1))


@ui("not-ready", "Not ready after all", "The same two notes, the other way.", loud=-21)
def _(rng, i):
    return place(0.6, (0, xylophone(C6, 2, 0.4), 0.8), (0.10, xylophone(G5, 2, 0.5), 0.9))


@ui("match-found", "Match found", "A small fanfare on toy instruments.", loud=-15)
def _(rng, i):
    run = [(0, G5, 2), (0.09, C6, 2), (0.18, C6, 6), (0.27, G6, 2)]
    return place(1.6, *[(at, xylophone(n, s, 0.6), 0.75) for at, n, s in run], (0.38, xylophone(C6, 6, 0.8), 0.7), (0.38, xylophone(G6, 2, 0.8), 0.7), (0.38, bell("glock_loud_G5_01.wav", 7, 1.1), 0.35), (0.38, cork(rng, 1.1), 0.5), (0.40, glitter(rng, 0.7, 14), 0.16))


@ui("joined", "A friend joins", "A pop and a note.", loud=-22)
def _(rng, i):
    return place(0.5, (0, cork(rng, 0.8), 0.7), (0.05, xylophone(C6, 0, 0.45), 0.7))


@ui("left", "A friend leaves", "The note without the pop.", loud=-25)
def _(rng, i):
    return place(0.5, (0, xylophone(G5, 0, 0.4), 0.8), (0.0, wood(rng, 380, 0.05), 0.3))


@ui("wrong", "That did not work", "A gentle double knock.", loud=-21)
def _(rng, i):
    return place(0.35, (0, wood(rng, 260, 0.06), 1), (0.11, wood(rng, 245, 0.08), 1))


@ui("equip-weapon", "Choose a weapon", "Steel set down on wood.", loud=-20, variants=2)
def _(rng, i):
    return place(0.4, (0, cloth(rng, i), 0.3), (0.06, metal(rng, 1700, 0.14, 0.05, 1.0), 0.8), (0.062, wood(rng, 240, 0.08), 0.6), (0.11, metal(rng, 2600, 0.1, 0.04, 0.4), 0.3))


@ui("equip-finish", "Choose a finish", "A swipe of polish and a glint.", loud=-22, variants=2)
def _(rng, i):
    s = 0.22
    wipe = unit(dsp.sweep_band(noise(s, rng), curve([(0, 1800), (s, 5200)], s, "exp"), 0.7) * np.sin(np.pi * np.arange(seconds(s)) / seconds(s)))
    return place(0.8, (0, wipe, 0.45), (0.15, bell("glock_soft_G6_01.wav", 5 * i, 0.6), 0.6), (0.20, glitter(rng, 0.35, 7), 0.18))


@ui("equip-gloves", "Choose gloves", "Leather pulled tight.", loud=-23, variants=2)
def _(rng, i):
    return place(0.5, (0, unit(foley(f"rpg-audio/handleSmallLeather{'' if i else '2'}")), 0.9), (0.18, unit(foley(f"rpg-audio/beltHandle{1 + i}")), 0.3))


@ui("countdown", "Three, two, one", "The last seconds before a round.", loud=-18, variants=3)
def _(rng, i):  # The takes are used in order: 3, 2, 1.
    return place(0.4, (0, xylophone(G5, (-3, -3, 2)[i], 0.35), 1), (0, wood(rng, 420, 0.04), 0.5))


@ui("message", "A message", "One soft plink.", loud=-26)
def _(rng, i):
    return place(0.5, (0, bell("glock_soft_C6_01.wav", 4, 0.45), 1))


# A badge is unscrewed from its seat, the next one is pressed in and locked. The times are those in game/ui/level_up.cpp:
# whoever changes one of them has to change the other. `lead` keeps the silence before the first click. All the steel is real: parts of rifles that click, seat and lock.
LOOSE, GONE, SEATED, TURNS, LOCKED = 0.50, 0.62, 0.80, 0.92, 1.04


def landing(at, made, gain):
    """A recorded move, placed so that it lands at `at`."""
    x, lands = made
    return at - lands, unit(x), gain


def badge_changes(rng, fast=1.0, size=1.0):
    """Every part of it, as (when, sound, how loud). `size` is how heavy the badge is."""
    t = lambda at: at / fast
    click = lambda i: handling.moment("ak-47", "catch", i)
    tick = lambda i: handling.moment("m4a1-s", "switch", i)
    blow = dsp.lowpass(real("impact-sounds/impactMetal_heavy_002", 0.62), 2600)
    thump = modal.struck(74, modal.BAR[:3], 0.3, rng, t60=0.22, damping=0.4, tilt=0.8, hit=0.003, hit_gain=0.4, bright=900)
    s = t(SEATED - GONE)
    air = unit(dsp.sweep_band(noise(s, rng), curve([(0, 500), (s, 2600)], s, "exp"), 0.8) * np.linspace(0, 1, seconds(s)) ** 2)
    teeth = [landing(t(TURNS) + t(LOCKED - TURNS) * share, tick(i), 0.20 + 0.08 * i) for i, share in enumerate((0.0, 0.34, 0.62, 0.84))]
    return [
        landing(t(LOOSE * 0.18), click(0), 0.34), landing(t(LOOSE * 0.72), click(1), 0.42),      # Two clicks, and it is loose.
        landing(t(LOOSE) + 0.035, handling.moment("ak-47", "spring-out", 0), 0.26),              # It drops out.
        (t(GONE), air, 0.10 * size),
        landing(t(SEATED), handling.shut("ak-47", "carrier-in", 0), 0.62), (t(SEATED), blow, 0.62 * size), (t(SEATED), unit(thump), 0.55 * size),
        *teeth,
        landing(t(LOCKED), handling.shut("m4a1-s", "bolt-home", 0), 1.0), (t(LOCKED), unit(thump), 0.40 * size),
    ]


def over_music(piece, steel, share, loudest=1.0):
    """The steel with its music."""
    return place(len(piece) / dsp.SR, (0, unit(piece), loudest), *[(at, x, gain * share) for at, x, gain in steel])


@ui("level-up", "A new level", "A drum roll while the old badge is unscrewed. The new one slams into its seat and locks, and a fanfare bursts out: trumpets, drums, confetti.", loud=-15, lead=True)
def _(rng, i):
    return over_music(celebrations.royal(rng, LOCKED), badge_changes(rng), 0.5), 0


@ui("weapon-level", "A weapon's level", "The same badge, small and quick, and three rising notes on a xylophone. For the middle of a hunt.", loud=-21, lead=True)
def _(rng, i):
    opens, fast = 0.14, 1.9                         # The sign has to open first.
    steel = [(opens + at, x, gain) for at, x, gain in badge_changes(rng, fast, 0.45)]
    return over_music(celebrations.quick(rng, opens + LOCKED / fast, 0.11), steel, 0.6), 0


@ui("xp", "XP run into the bar", "Small wooden notes that climb while they are counted, all the way up when they reach a level.", loud=-31, variants=12)
def _(rng, i):  # The takes are used in order.
    note = who("marimba").play(64 + (0, 2, 5, 7, 9, 12, 14, 17, 19, 21, 24, 26)[i], 0.25, 0.5, rng)
    return place(0.35, (0, unit(note), 1), (0, unit(modal.knock(0.001, rng, 6000, 900)), 0.10))
