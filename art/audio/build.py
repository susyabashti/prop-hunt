#!/usr/bin/env python3
"""Makes the game's sounds. Everything lands in content/audio, ready to load.

    python3 build.py                 all sounds, about three minutes
    python3 build.py weapons/ak-47   only sounds whose name starts with this
    python3 build.py --list          only the list of sounds and the credits
    python3 build.py --to DIR --format mp3   for a listening page
"""
import argparse
import importlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from kit import bank, dsp, sources  # noqa: E402

MODULES = [m for m in ("whistles", "guns", "handling", "weapons", "impacts", "movement", "actions", "interface", "places", "slides", "breathing", "music") if (HERE / f"{m}.py").exists()]
CONTENT = HERE.parents[1] / "content" / "audio"
for _m in MODULES:
    importlib.import_module(_m)


def render(job):
    id, i, folder, kind = job
    s = bank.SOUNDS[id]
    x = s.render(i)
    file = Path(folder) / f"{s.files()[i]}.{kind}"
    dsp.write(file, x, {"ogg": dsp.OGG, "mp3": dsp.MP3, "wav": dsp.WAV}[kind])
    return dict(file=s.files()[i], id=id, seconds=round(len(x) / dsp.SR, 3), channels=1 if x.ndim == 1 else 2, bytes=file.stat().st_size,
                peak=round(float(dsp.to_db(dsp.peak(x))), 1), loud=round(dsp.loudness_overall(x) if s.loop or s.raw else dsp.loudness(x, s.window), 1),
                made_from=sorted(s.made_from))


def write_list(folder):
    """sounds.json tells the game what there is and how to play it. game/audio/sound_bank.h reads it."""
    rows = []
    for s in bank.SOUNDS.values():
        row = dict(id=s.id, files=s.files(), bus=s.bus, gain=s.gain, near=round(s.near, 2), far=round(s.far, 2), pitch=s.pitch, priority=s.priority)
        if s.stereo:
            row.pop("near"), row.pop("far")
            row["placed"] = False
        if s.falls != 0.85:
            row["falls"] = s.falls
        if s.walls != 1:
            row["walls"] = s.walls
        if s.loop:
            row["loop"] = True
        if s.lead:
            row["lead"] = round(s.lands(), 3)
        rows.append(json.dumps({k: v for k, v in row.items() if v != 0 or k == "placed"}))
    (folder / "sounds.json").write_text('{"format": 1, "sounds": [\n' + ",\n".join(rows) + "\n]}\n")


def write_credits(folder, made):
    """CREDITS.md says for every sound which recordings went into it, and who made them."""
    by_sound = {}
    for m in made:
        by_sound.setdefault(m["id"], set()).update(tuple(r) for r in m["made_from"])
    lines = ["# Where the sounds come from", "",
             "Written by `art/audio/build.py`. Every sound and all the music was made for this game by the code in",
             "`art/audio`. Some of it is built on the recordings below. All of them may be changed, published and sold with",
             "the game. Those marked CC BY or MIT ask for their makers to be named, here and on the game's Credits page",
             "(`content/licences/licences.json`). The others are in the public domain. We name them because they earned it.", "",
             "The licences: [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).", ""]
    for name, lib in sources.LIBRARIES.items():
        used = {file for rows in by_sound.values() for library, file in rows if library == name}
        lines += [f"- **{lib['title']}** by {lib['by']}. {lib['licence']} {len(used)} recordings used. <{lib['page']}>"]
    lines += ["", "## Sound by sound", "", "Sounds that are not listed are made by code alone.", ""]
    for id in bank.SOUNDS:
        if by_sound.get(id):
            lines.append(f"- `{id}`: " + ", ".join(f"{file.strip('/')} ({library})" for library, file in sorted(by_sound[id])))
    (folder / "CREDITS.md").write_text("\n".join(lines) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("only", nargs="*", help="names, or the start of names")
    p.add_argument("--to", default=str(CONTENT))
    p.add_argument("--format", default="ogg", choices=["ogg", "mp3", "wav"])
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--list", action="store_true")
    a = p.parse_args()
    folder, notes = Path(a.to), HERE / "made.json" if Path(a.to) == CONTENT else Path(a.to) / "made.json"
    folder.mkdir(parents=True, exist_ok=True)
    known = {m["file"]: m for m in json.loads(notes.read_text())} if notes.exists() else {}
    if a.list:
        write_list(folder)
        write_credits(folder, known.values())
        return
    jobs = [(s.id, i, a.to, a.format) for s in bank.SOUNDS.values() if not a.only or s.id.startswith(tuple(a.only)) for i in range(s.variants)]
    if not jobs:
        sys.exit("No sound has that name.")
    for library in sources.LIBRARIES:  # Once, before the work is shared out.
        sources.fetch(library)
    with ProcessPoolExecutor(a.jobs) as pool:
        made = list(pool.map(render, jobs, chunksize=1))
    known.update({m["file"]: m for m in made})
    current = {f for s in bank.SOUNDS.values() for f in s.files()}
    known = {k: known[k] for k in sorted(known) if k in current}
    notes.write_text("[\n" + ",\n".join(json.dumps(m) for m in known.values()) + "\n]\n")
    write_list(folder)
    write_credits(folder, known.values())
    for m in made:
        print(f"{m['file']:44s} {m['seconds']:6.2f} s  {m['loud']:6.1f} LUFS  peak {m['peak']:5.1f} dB  {m['bytes'] / 1024:7.1f} KB")
    print(f"{len(made)} files, {sum(m['bytes'] for m in made) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
