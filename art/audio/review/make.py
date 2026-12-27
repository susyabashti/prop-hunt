#!/usr/bin/env python3
"""Puts the listening page together in a folder, ready to publish.

    python3 make.py OUT --pictures FOLDER --weapons FOLDER --rounds FOLDER --range FOLDER --before FOLDER

The pictures are the approved map pictures (village-hero.webp ...) and the weapon side views. The rounds are
what the game's own engine plays in a practice match:

    match_sound ROUNDS/hunter.wav hunter 90 5 CONTENT
    match_sound ROUNDS/prop.wav prop 90 8 CONTENT

The range is every weapon as the player hears it in the game, before a change (RANGE/old) and after it (RANGE/new):

    shooting_range RANGE/new CONTENT
"""
import argparse
import json
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import build  # noqa: E402,F401  (loads every sound)
import demos  # noqa: E402
from kit import bank, dsp  # noqa: E402

OUT = None

# Where a Prop could be hiding in each map picture, in percent, and what is standing there.
MAPS = [
    dict(id="village", name="Village plaza", alt="The village plaza with a fountain, a market cart and three plastered houses", pins=[
        (67.2, 62, "Amphora"), (10.8, 62, "Wine barrel"), (23.8, 60, "Lemon tree"), (59.2, 60, "Flower planter"), (44.8, 60, "Painted plate"),
        (17.8, 70, "Market cart"), (37.0, 67, "Tavern chair"), (34.2, 80, "Copper washbasin"), (93.6, 70, "Bread crate")]),
    dict(id="workshop", name="Toy workshop", alt="The attic workshop with a rocking horse, giant gears and toys", pins=[
        (48.6, 66, "Rocking horse"), (65.3, 64, "Easel"), (73.3, 94, "Paint bucket"), (28.3, 60.4, "Rubber duck"), (85.2, 82, "Toy train"),
        (75.0, 74, "Nutcracker"), (26.7, 72, "Velvet armchair"), (43.3, 60, "Lantern cage"), (95.6, 84, "Toolbox")]),
    dict(id="harbor", name="Harbor pier", alt="The harbor pier with a tavern, boats and nets", pins=[
        (11.0, 84, "Rowboat"), (62.2, 67, "Fishing crate"), (35.4, 62, "Anchor"), (47.8, 88, "Message in a bottle"), (71.6, 65, "Life buoy"),
        (98.0, 60, "Rum cask"), (43.9, 69, "Coil of rope"), (77.0, 77, "Treasure chest"), (64.1, 81, "Grog mug")]),
]
# The part of each recorded round worth hearing, in seconds.
ROUNDS = [("hunter", "As a Hunter", 73, 89), ("prop", "As a Prop", 52, 73)]
GUNS = {
    "mp5": ("MP5", "Quick, dry cracks, with the bolt hammering between them.",
            "Real recordings: a Carl Gustav M45 submachine gun close up, an H&K P30L pistol across a field, and the M45's own bolt and magazine. All fire the MP5's 9 mm cartridge. Nobody I found has published a free recording of an MP5."),
    "m4a1-s": ("M4A1-S", "The silencer takes the crack away. What is left is a hard cough of gas and the bolt slamming.",
               "Real recordings: rifles with silencers, close up and across a field, and the bolt, magazine and catches of an AR-15, which are the same as the M4A1's."),
    "ak-47": ("AK-47", "A hard crack that rolls out over the field, and loose steel.",
              "Real recordings: an AK-47 through three microphones close up, an SKS with the same cartridge across a field, and the AK-47's own bolt and magazine."),
    "remington-870": ("Remington 870", "A wide boom, then the pump.",
                      "Real recordings: a Remington 870 fired two metres away, a copy of it close up, another 12 gauge across a field, and the copy's own pump and shells."),
    "desert-eagle": ("Desert Eagle", "Far bigger than a pistol should be, with a heavy slide.",
                     "Real recordings: a .45 pistol close up, a big .45-70 rifle across a field for its size, and the pistol's own slide and magazine. Nobody I found has published a free recording of a Desert Eagle."),
    "glock-18": ("Glock-18", "A short, sharp crack, light and quick.",
                 "Real recordings: a Glock 17 on an outdoor range, the same pistol without the switch to automatic fire, and close up a Walther PPQ, a very similar 9 mm pistol, with its own slide and magazine."),
    "radian-model-1": ("Radian Model 1", "The M4A1-S without its silencer: a dry, hard crack that rolls away over the fields.",
                       "Real recordings: two AR-15 rifles, which is what this one is. One close up with its bolt, magazine and lever, one with a 16 inch barrel in an open field."),
}
# What was recorded on the range in the game.
SCENES = [("one-outside", "One shot, outside"), ("burst-outside", "Several shots, outside"), ("one-inside", "One shot, in a room"), ("burst-inside", "Several shots, in a room"),
          ("near", "Another player, 8 m away"), ("away", "Another player, 25 m away"), ("far", "Another player, 50 m away"), ("reload", "Reload when empty")]
RANGE = BEFORE = None


def old_and_new(sheet, name, before, after):
    """The same thing before and after a change, both turned up by the same amount if it is a quiet one."""
    ears = [x.mean(1) if x.ndim == 2 else x for x in (before, after)]
    up = dsp.db(max(0, -22 - max(dsp.loudness(x) for x in ears)))
    return dict(name=name, new=[sheet.add(after * up)], old=[sheet.add(before * up)])


def shape(x, n=72):
    """The outline of a sound, for drawing: n levels from 0 to 99."""
    m = np.abs(x) if x.ndim == 1 else np.abs(x).max(1)
    parts = np.array_split(m, n)
    v = np.array([np.sqrt((p ** 2).mean()) if len(p) else 0 for p in parts])
    v = np.clip((dsp.to_db(v / (v.max() + 1e-9)) + 30) / 30, 0.03, 1)
    return [int(99 * a) for a in v]


class Sheet:
    """Many sounds in one file, one after the other, so the page loads few files."""

    GAP = 0.15

    def __init__(self, name):
        self.name, self.parts, self.at = name, [], 0.05

    def add(self, x):
        x = dsp.limit(x if x.ndim == 2 else np.stack([x, x], 1), -1.0)
        heard = np.flatnonzero(np.abs(x).max(1) > dsp.peak(x) * 0.004)  # No waiting for silence to end.
        x = dsp.fade(x[:heard[-1] + dsp.seconds(0.05)], 0, 0.02)
        take = dict(src=f"sounds/{self.name}.mp3", at=round(self.at, 4), s=round(len(x) / dsp.SR, 3), w=shape(x))
        self.parts.append((self.at, x, 1.0))
        self.at += len(x) / dsp.SR + self.GAP
        return take

    def write(self):
        dsp.write(OUT / "sounds" / f"{self.name}.mp3", dsp.place(self.at, *self.parts), dsp.MP3)


def row(kind, s, sheet, x=None):
    """One sound with its own approval."""
    return dict(id=f"{kind}-{s.id.split('/')[-1]}", name=s.title, say=s.say, takes=[sheet.add(s.render(0) if x is None else x)])


def whistles(_):
    sheet = Sheet("whistles")
    items = [row("whistle", s, sheet) for s in bank.SOUNDS.values() if s.id.startswith("whistles/")]
    sheet.write()
    return items


def weapon(g):
    name, say, origin = GUNS[g]
    sheet = Sheet(g)
    pairs = [old_and_new(sheet, title, *[dsp.read(RANGE / when / f"{g}-{scene}.wav") for when in ("old", "new")]) for scene, title in SCENES]
    parts = []
    for s in bank.SOUNDS.values():
        key = s.id.split("/")[-1]
        if s.id.startswith(f"weapons/{g}/") and not key.startswith(("fire", "tail", "distant")):
            parts.append(dict(id=key, name=s.title.split(": ")[1].capitalize(), takes=[sheet.add(s.render(i)) for i in range(s.variants)]))
    sheet.write()
    return dict(id=f"weapon-{g}", name=name, say=say, origin=origin, picture=f"img/{g}.webp", pairs=pairs, plays=[], parts=parts)


def melee(_):
    text = dict(karambit=("Real blades: drawn from a scabbard and swung through the air.", "Built from recordings of real daggers."),
                mallet=("A slower, rounder swing with weight in it.", "Built from recordings of an axe being swung."))
    out = []
    for id, name, plays in demos.melee_demos():
        sheet = Sheet(id)
        out.append(dict(id=f"weapon-{id}", name=name, say=text[id][0], origin=text[id][1], picture=f"img/{id}.webp", parts=[],
                        plays=[dict(id=k, name=n, takes=[sheet.add(x) for x in takes]) for k, n, takes in plays]))
        sheet.write()
    return out


def cases(_):
    sheet, plays = Sheet("cases"), []
    for kind, label in (("brass", "Brass"), ("hull", "Shotgun shell")):
        for surface, on in (("stone", "stone"), ("wood", "wood"), ("metal", "metal"), ("soft", "a rug")):
            s = bank.SOUNDS[f"weapons/cases/{kind}-{surface}"]
            plays.append(dict(id=f"{kind}-{surface}", name=f"{label} on {on}", takes=[sheet.add(s.render(i) * 3) for i in range(3)]))
    s = bank.SOUNDS["weapons/near-miss"]
    plays.append(dict(id="near-miss", name="A shot that just missed", takes=[sheet.add(s.render(i)) for i in range(3)]))
    sheet.write()
    return dict(id="weapon-cases", name="Cases and near misses", say="Real cartridge cases dropping, and real bullets going by. All of these are new. They are louder here than in the game.", plays=plays)


KNOCKS = (("wood", "Wood"), ("stone", "Stone"), ("metal", "Metal"), ("glass", "Glass"), ("ceramic", "Ceramic"), ("plaster", "Plaster wall"), ("water", "Water"))


def knocks(_):
    """Every bullet hit before and after the change, five in a row as when somebody misses."""
    sheet, pairs = Sheet("knocks"), []
    after = lambda id, i: bank.SOUNDS[id].render(i)
    before = lambda id, i: dsp.read(BEFORE / f"{id}-{i + 1}.ogg")
    row = lambda get, id, n, gap: dsp.place(n * gap + 1.4, *[(k * gap, demos.pan(get(id, k), 0), 1.6) for k in range(n)])
    for m, name in KNOCKS:
        pairs.append(old_and_new(sheet, name, row(before, f"impacts/{m}/shot", 5, 0.42), row(after, f"impacts/{m}/shot", 5, 0.42)))
    for m, name in KNOCKS[:1] + KNOCKS[2:5]:
        pairs.append(old_and_new(sheet, f"{name} falls apart", row(before, f"impacts/{m}/break", 2, 1.5), row(after, f"impacts/{m}/break", 2, 1.5)))
    sheet.write()
    return dict(id="weapon-hits", name="What bullets hit", pairs=pairs, plays=[], say="Five bullets into each. Now and then one glances off stone or metal and whines away.",
                origin="Real recordings: an axe in wood, a hammer on sheet metal, breaking windows, bottles and bowls, falling stones, and real bullets that glanced past a microphone.")


def even(x, target=-17.0):
    """Quiet sounds are played louder here than in the game, or you could not judge them."""
    return dsp.limit(x * dsp.db(target - dsp.loudness(x.mean(1) if x.ndim == 2 else x)), -1.0)


def card(id, name, say, plays, parts=(), origin=None):
    sheet = Sheet(id)
    out = dict(id=id, name=name, say=say, plays=[dict(id=k, name=n, takes=[sheet.add(x) for x in takes]) for k, n, takes in plays],
               parts=[dict(id=k, name=n, takes=[sheet.add(x) for x in takes]) for k, n, takes in parts])
    sheet.write()
    return dict(out, origin=origin) if origin else out


def alone(ids, target=-17.0):
    """(id, title, takes) of sounds on their own."""
    for id in ids:
        s = bank.SOUNDS[id]
        yield id.split("/")[-1], s.title, [even(demos.pan(demos.get(id, i), 0), target) for i in range(s.variants)]


def hits(_):
    return dict(id="hits", name="Hits", cards=[
        card("moment-answers", "What was it?", "Your shot tells you what you hit. A living Prop squeaks and chimes. A decoy makes fun of you. Plain scenery is a dry tock.", demos.answer_demos()),
        card("moment-materials", "What is it made of?", "Two or three bullets, then the knife, then the thing coming apart.", demos.hit_demos())])


def match(_):
    m = "moments/"
    return dict(id="match", name="Props and Hunters", cards=[
        card("moment-slide", "A Hunter slides", "New. A run, the slide and up again. The hip lands, cloth and gear scrape along the ground, and the scrape gets quieter and lower as the Hunter slows down. Press again to hear another take.", demos.slide_demos()),
        card("moment-breath", "Out of breath", "New. Whoever runs for too long breathes harder and harder, has to walk, and calms down again. Two voices, a man's and a woman's. Crouched steps are much quieter.", demos.breath_demos()),
        card("moment-prop", "Being a Prop", "Changing shape, leaving a decoy, locking in place and getting hit.",
             alone([m + k for k in ("change", "decoy-placed", "hurt", "lock", "unlock", "no-room")])),
        card("moment-flash", "The flash", "The bang, what a Hunter's ears do after it, and the small flutter that tells Props it worked.", alone([m + k for k in ("flash", "ears-ringing", "hunter-blinded")])),
        card("moment-clock", "The clock", "Soft ticks before your own whistle, and the last seconds of a round.", demos.clock_demos()),
        card("moment-steps", "Hunters on foot", "Walking, then running, on each kind of ground. Louder here than in the game.", demos.step_demos()),
        card("moment-moving", "Props on the move", "Heavier Props make more noise. Press again to hear the next kind of ground: stone, wood, grass.", demos.prop_demos())])


def places(_):
    sheet, rows = Sheet("places"), []
    for id, name, say, takes in demos.place_demos():
        rows.append(dict(id=f"place-{id}", name=name, say=say, takes=[sheet.add(takes[0])]))
    sheet.write()
    return dict(id="places", name="Places", say="Louder here than in the game, where they sit far behind everything else.", rows=rows)


def menus(_):
    i = "interface/"
    main = ("match-found", "ready", "not-ready", "joined", "left", "message", "wrong", "equip-weapon", "equip-finish", "equip-gloves")
    small = ("press", "hover", "back", "open", "close", "tab", "on", "off", "slide")
    return dict(id="menus", name="Menus", cards=[card("moment-menus", "Buttons and panels", "Wood, paper and toy instruments, so the menus feel like things you can touch.",
                                                      alone([i + k for k in main]), alone([i + k for k in small], -21.0))])


def tune(id):
    s, sheet = bank.SOUNDS[id], Sheet(id.replace("/", "-"))
    x = dsp.limit(demos.pan(s.render(0), 0) * dsp.db(-2 if s.loud > -15 else 0), -1.0)
    out = dict(row("music", s, sheet, x), loop=s.loop)
    sheet.write()
    return out


def rounds(folder):
    sheet, plays = Sheet("rounds"), []
    for id, name, start, end in ROUNDS:
        rate, x = wavfile.read(Path(folder) / f"{id}.wav")
        assert rate == dsp.SR
        x = x[int(start * rate):int(end * rate)] / (32768 if x.dtype == np.int16 else 1)
        plays.append(dict(name=name, takes=[sheet.add(dsp.fade(x, 0.3, 1.2))]))
    sheet.write()
    return dict(name="From a real round", say="Recorded in the game, in a practice match with computer players. As a Hunter, the Props whistle and you hunt them. As a Prop, you whistle, get hit and are found. Listen for what comes from behind a wall.", plays=plays)


def whole_match(_):
    sheet = Sheet("music-in-a-match")
    out = dict(name="A match in 40 seconds", say="You hide as a Prop, then you hunt. The chase swells in when you hit one, and the last seconds climb to the end.", takes=[sheet.add(demos.small_match() * dsp.db(3))])
    sheet.write()
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("out")
    p.add_argument("--pictures", required=True)
    p.add_argument("--weapons", required=True)
    p.add_argument("--rounds", required=True)
    p.add_argument("--range", required=True)
    p.add_argument("--before", required=True, help="content/audio from before the change")
    a = p.parse_args()
    global OUT, RANGE, BEFORE
    RANGE, BEFORE = Path(a.range), Path(a.before)
    OUT = Path(a.out)
    (OUT / "img").mkdir(parents=True, exist_ok=True)
    shutil.rmtree(OUT / "sounds", ignore_errors=True)
    (OUT / "sounds").mkdir()
    for f in ("index.html", "styles.css", "app.js"):
        shutil.copy(HERE / f, OUT / f)
    for m in MAPS:
        shutil.copy(Path(a.pictures) / f"{m['id']}-hero.webp", OUT / "img" / f"{m['id']}.webp")
    for g in [*GUNS, "karambit", "mallet"]:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(Path(a.weapons) / f"{g}.webp"), "-vf", "scale='min(900,iw)':-2", str(OUT / "img" / f"{g}.webp")], check=True)
    tunes = [k for k in bank.SOUNDS if k.startswith("music/")]
    with ProcessPoolExecutor(4) as pool:  # Started after OUT is set, so every worker has it.
        t, demo = pool.map(tune, tunes), pool.submit(whole_match, 0)
        ro = pool.submit(rounds, a.rounds)
        w, g, me, ca, kn = pool.submit(whistles, 0), pool.map(weapon, GUNS), pool.submit(melee, 0), pool.submit(cases, 0), pool.submit(knocks, 0)
        mo = [pool.submit(f, 0) for f in (hits, match, places, menus)]
        catalog = dict(whistles=w.result(), maps=[dict(m, picture=f"img/{m['id']}.webp") for m in MAPS], guns=list(g), melee=me.result(), hits=kn.result(), cases=ca.result(),
                       moments=[f.result() for f in mo], music=dict(rounds=ro.result(), demo=demo.result(), items=list(t)))
    (OUT / "catalog.json").write_text(json.dumps(catalog, separators=(",", ":")))
    print(f"{len(list((OUT / 'sounds').iterdir()))} sound files, {sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()) / 1e6:.1f} MB in {OUT}")


if __name__ == "__main__":
    main()
