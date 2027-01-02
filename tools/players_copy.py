#!/usr/bin/env python3
"""Makes the copy of the Mac app that players get.

The app that a build makes has links to this folder and to the build's. The copy has everything inside, except what no
player's Mac would read: the original pictures in the models, which all have a compressed copy, and compressed pictures
that nothing uses any more. On the same disk the copy takes hardly any room, because macOS shares what is the same.

    tools/players_copy.py "build/platforms/macos/A Fistful of Props.app" players

At the end it gives the copy's id. A server that is started with -copies only lets the copies play whose ids are in its
list, so add the id there before anybody gets the copy. To see the id of a copy again:

    tools/players_copy.py --id "players/A Fistful of Props.app"
"""
import argparse
import hashlib
import json
import pathlib
import struct
import subprocess
import sys

MARK = 0x31504850  # As kMark in platforms/macos/metal/pictures.mm.
MEASUREMENTS, COLOURS, INTERFACE = 0, 1, 2
JSON_CHUNK, BINARY_CHUNK = 0x4E4F534A, 0x004E4942


def packed_name(kind, picture):
    return hashlib.sha256(struct.pack("<II", MARK, kind) + picture).digest()[:16]


def file_of(name):
    return name.hex() + ".astc4x4.lzfse"


def stand_in(picture):
    """As PictureStandIn in platforms/macos/metal/pictures.h."""
    return b"PropHuntStandIn1" + packed_name(MEASUREMENTS, picture) + packed_name(COLOURS, picture) + hashlib.sha256(picture).digest()


def padded(data, filler=b"\0"):
    return data + filler * (-len(data) % 4)


def without_pictures(glb, packed):
    """The model with stand-ins, and the compressed pictures it uses. A picture without a compressed copy stays."""
    if len(glb) < 28 or glb[:4] != b"glTF":
        raise ValueError("this is not a .glb file")
    length, kind = struct.unpack_from("<II", glb, 12)
    size, second = struct.unpack_from("<II", glb, 20 + length) if len(glb) >= 28 + length else (0, 0)
    if kind != JSON_CHUNK or second != BINARY_CHUNK or 28 + length + size != len(glb):
        raise ValueError("it is not made of one description and one block of numbers")
    model, numbers = json.loads(glb[20:20 + length]), glb[28 + length:]
    pictures = {i["bufferView"] for i in model.get("images", [])}
    used, out = set(), bytearray()
    for n, view in enumerate(model.get("bufferViews", [])):
        start = view.get("byteOffset", 0)
        data = numbers[start:start + view["byteLength"]]
        if n in pictures:
            copies = {f for f in (file_of(packed_name(k, data)) for k in (MEASUREMENTS, COLOURS)) if f in packed}
            used |= copies
            if copies:
                data = stand_in(data)
        view["byteOffset"], view["byteLength"] = len(out), len(data)
        out += padded(data)
    if model.get("buffers"):
        model["buffers"][0]["byteLength"] = len(out)
    text = padded(json.dumps(model, separators=(",", ":"), ensure_ascii=False).encode(), b" ")
    body = struct.pack("<II", len(text), JSON_CHUNK) + text + struct.pack("<II", len(out), BINARY_CHUNK) + out
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body, used


def size_of(folder):
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())


def id_of(app):
    """As copy_id in platforms/macos/app/own_files.mm."""
    about = subprocess.run(["codesign", "--display", "--verbose=4", str(app)], check=True, capture_output=True, text=True).stderr
    return next(line.removeprefix("CDHash=") for line in about.splitlines() if line.startswith("CDHash="))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("app", type=pathlib.Path, help="the app that a finished build made")
    parser.add_argument("into", type=pathlib.Path, nargs="?", help="the folder for the copy")
    parser.add_argument("--id", action="store_true", help="only give the id of a copy that was made before")
    options = parser.parse_args()
    if options.id:
        return print(id_of(options.app))
    if not options.into:
        parser.error("where should the copy go?")
    inside = options.app / "Contents/Resources"
    for name in ("content", "packed-pictures", "packed-light", "hunter-pictures"):
        if not (inside / name).is_dir():
            sys.exit(f"{options.app} has no {name}. Is the build finished?")
    copy = options.into / options.app.name
    if copy.exists():
        sys.exit(f"{copy} is there already. Move it away first.")
    options.into.mkdir(parents=True, exist_ok=True)
    # -c shares what is the same with the original, and -L follows the links.
    subprocess.run(["cp", "-cRL", str(options.app), str(copy)], check=True)

    resources = copy / "Contents/Resources"
    packed = {f.name for f in (resources / "packed-pictures").iterdir()}
    used = {file_of(packed_name(INTERFACE, f.read_bytes())) for f in (resources / "pictures").iterdir() if f.is_file()}
    used.add(file_of(packed_name(MEASUREMENTS, (resources / "content/fabrics/fabrics.jpg").read_bytes())))
    saved = 0
    for model in sorted((resources / "content").rglob("*.glb")):
        before = model.read_bytes()
        try:
            after, its = without_pictures(before, packed)
        except (ValueError, KeyError) as problem:
            sys.exit(f"{model}: {problem}")
        used |= its
        saved += len(before) - len(after)
        model.write_bytes(after)
    for name in packed - used:
        (resources / "packed-pictures" / name).unlink()
    subprocess.run(["codesign", "--force", "--sign", "-", str(copy)], check=True, capture_output=True)
    print(f"{copy} has {size_of(copy) / 1e6:.0f} MB. Without the original pictures the models take {saved / 1e6:.0f} MB less, "
          f"and {len(packed - used)} compressed pictures were not used any more.")
    print(f"Its id for the list of a server: {id_of(copy)}")


if __name__ == "__main__":
    main()
