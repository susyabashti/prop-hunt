#!/usr/bin/env python3
"""Writes game/sim/prop_table.inc from each map's props.json, so the rules use the sizes of the real models.

Usage: tools/make_prop_table.py content/props
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAPS = ["village", "workshop", "harbor", "kitchen", "gulch", "baths", "layover", "lido"]


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    source = pathlib.Path(sys.argv[1])
    lines = ["// Written by tools/make_prop_table.py from each map's props.json. Do not edit by hand.",
             "// id, name, map, tier, health, shape, size (width, height, depth), sound"]
    seen = {}
    for name in MAPS:
        for prop in json.loads((source / name / "props.json").read_text())["props"]:
            if seen.setdefault(prop["id"], name) != name:
                sys.exit(f'{seen[prop["id"]]} and {name} both have "{prop["id"]}". Pictures, pieces and words go by the id alone, so each needs its own.')
            size = prop["sizeMetres"]
            lines.append('{"%s", "%s", MapId::k%s, %d, %d, SolidShape::Kind::k%s, {%.3ff, %.3ff, %.3ff}, Material::k%s},' % (
                prop["id"], prop["name"], name.capitalize(), prop["tier"], prop["hp"], prop["collision"].capitalize(),
                size["width"], size["height"], size["depth"], prop["sound"].capitalize()))
    (ROOT / "game/sim/prop_table.inc").write_text("\n".join(lines) + "\n")
    print(f"{len(lines) - 2} props")


main()
