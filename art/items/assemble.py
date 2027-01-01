"""Puts the page "Items" together in art/items/build, ready to be published or opened through a local web server.

python assemble.py GAME      GAME is a folder in which cmake has built the game.
python assemble.py GAME --stills    Draws the pictures of all weapons anew, too. About three minutes.

The finished page of art/weapons (build/page there, see its README) has to be there: the 3D view and its models come from it.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT, WEAPONS, TO = HERE.parents[1], HERE.parent / "weapons", HERE / "build"
PICTURES = ROOT / "content/ui/pictures"


def item_list(game: Path) -> list[dict]:
    """What tools/item_list.cpp finds in the game's tables."""
    program = TO.parent / "item_list"
    libraries = ["game/libgame.a", "game/libstb_vorbis.a", "platforms/common/libnetwork.a", "platforms/common/libnetcode.a", "_deps/opus-build/libopus.a", "_deps/joltphysics-build/libJolt.a"]
    subprocess.run(["c++", "-std=c++20", "-O1", f"-I{ROOT / 'game'}", str(ROOT / "tools/item_list.cpp"), *(str(game / l) for l in libraries), "-pthread", "-o", str(program)], check=True)
    out = subprocess.run([str(program), str(ROOT / "content")], check=True, capture_output=True, text=True).stdout
    program.unlink()
    return json.loads(out)


def as_planned(items: list[dict]) -> list[dict]:
    """The five rarities and the barrels of planned.json, which the game does not have yet. Goes once its tables say the same."""
    plan, out = json.loads((HERE / "planned.json").read_text()), []
    for item in items:
        new = plan.get(item["id"]) if item["type"] in ("skin", "gloves") else None
        if item["type"] == "skin" and item["weapon"] != new.get("weapon", item["weapon"]):
            continue
        if new:
            item |= {"rarity": new["rarity"], "barrel": new["barrel"], "how": f"{new['barrel']} barrels, and leveling up"}
        item["rarity"] = {"Fine": "Uncommon", "Earned": ""}.get(item.get("rarity"), item.get("rarity", ""))
        out.append(item)
    return out


def main() -> None:
    game, built = Path(sys.argv[1]).resolve(), WEAPONS / "build/page"
    for folder in ("lib", "assets", "pictures"):
        (TO / folder).mkdir(parents=True, exist_ok=True)
    items = as_planned(item_list(game))
    (TO / "items.json").write_text("[\n" + ",\n".join(json.dumps(i, ensure_ascii=False) for i in items) + "\n]\n")
    for f in (HERE / "page").iterdir():
        shutil.copy(f, TO)
    for name in ("data", "effects", "finish", "firstperson", "hands", "model", "recoil", "stage", "studio"):
        shutil.copy(WEAPONS / f"page/{name}.js", TO)
    for f in (built / "moves.js", *(built / "lib").iterdir()):
        shutil.copy(f, TO / "lib" if f.parent.name == "lib" else TO)
    guns = [i["id"] for i in items if i["type"] == "weapon"]
    cuts = ("field", "driver", "fingerless")
    wanted = ["plaza-light.webp", *(f"{g}{end}" for g in guns for end in (".json", "-masks.jpg", "-detail.webp")), *(f"hands-{c}{end}" for c in cuts for end in (".json", "-masks.webp", "-detail.webp")), *(f.name for f in (built / "assets").glob("art-*.webp"))]
    for name in wanted:
        shutil.copy(built / "assets" / name, TO / "assets")
    for name in ("earned-badges", "prop-gifts", *(f"pair-{i['id']}" for i in items if i["type"] == "gloves")):
        shutil.copy(PICTURES / f"{name}.webp", TO / "pictures")
    for f in (HERE / "hunters").iterdir():
        shutil.copy(f, TO / "pictures")
    if "--stills" in sys.argv:
        running = [subprocess.Popen(["node", str(HERE / "stills.mjs"), str(built), str(TO / "pictures"), *guns[n::3]]) for n in range(3)]
        if any([p.wait() for p in running]):
            sys.exit("A picture failed")
    missing = [i["id"] for i in items if i["type"] == "skin" and not (TO / f"pictures/{i['weapon']}--{i['id']}.webp").exists()]
    if missing:
        sys.exit(f"Without a picture: {missing}. Run it with --stills.")
    size = sum(f.stat().st_size for f in TO.rglob("*") if f.is_file())
    print(f"{len(items)} items, {size / 1e6:.0f} MB in {TO}")


if __name__ == "__main__":
    main()
