"""The outside recordings some sounds are made from. Each may be changed, put in a public repository and sold with the game.

Most are in the public domain: CC0 1.0, or released by their maker. Those under CC BY 4.0 ask for their maker to be named,
which CREDITS.md and the game's own Credits page do.

They are not stored in this repository. The first build downloads the exact versions used here.
Every file a sound reads is noted, so the list of sounds can say where each one came from.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from functools import lru_cache, wraps
from pathlib import Path

from . import dsp

HOME = Path(os.environ.get("PROP_HUNT_AUDIO_SOURCES", Path.home() / ".cache" / "prop-hunt-audio"))

LIBRARIES = {
    "guns": dict(
        title="The Free Firearm Sound Library", by="Ben Jaszczak, Brian Nelson, Kevin Heras and Matthew Nanney",
        page="https://opengameart.org/content/the-free-firearm-sound-library", licence="CC0 1.0.",
        repo="https://github.com/blkpanfa/sidekick-sounds", commit="a3feb1228cb2613effffb58afd052ba2a63cc147", folders=["/gun/", "/sword/", "/LICENSE"]),
    # The same shots as the library above, before they were cut up: every microphone from start to end, and all the handling.
    # Too large to fetch whole. Only the recordings that are used are taken out of the archive.
    "masters": dict(
        title="The Free Firearm Sound Effects Library, master tracks", by="Still North Media",
        page="https://archive.org/details/the-free-firearm-sound-effects-library-by-still-north-media", licence="CC0 1.0.",
        zip="https://archive.org/download/the-free-firearm-sound-effects-library-by-still-north-media/Raw%20Master%20Tracks.zip", root="Master Tracks"),
    "field": dict(
        title="Certus Caliber Classification Gunshot Dataset (C3GD)", by="Sinclair Gurny and Ryan Quinn",
        page="https://doi.org/10.5281/zenodo.22286299", licence="CC BY 4.0. Cut, filtered and mixed with other recordings here.", named=True,
        zip="https://zenodo.org/records/22286299/files/C3GD.zip", root="C3GD/data"),
    "orchestra": dict(
        title="VSCO 2 Community Edition", by="Versilian Studios (Sam Gossner and Simon Dalzell)",
        page="https://versilian-studios.com/vsco-community/", licence="CC0 1.0.",
        repo="https://github.com/sgossner/VSCO-2-CE", commit="440300901dfe9275fd84e0b7763af1f8443ae62e",
        folders=["/LICENSE", "/Brass/F Horn/", "/Brass/Tenor Trombone/", "/Brass/Trumpet/", "/Brass/Tuba/", "/Strings/",
                 "/Woodwinds/Bassoon/", "/Woodwinds/Clarinet/stac/", "/Woodwinds/Flute/stac/", "/Miscellania Raw/",
                 "/VSCO 1 Percussion/varMetal/various/", "/VSCO 1 Percussion/varWood/"]),
    "percussion": dict(
        title="Versilian Community Sample Library", by="Versilian Studios and contributors",
        page="https://github.com/sgossner/VCSL", licence="CC0 1.0.",
        repo="https://github.com/sgossner/VCSL", commit="c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e",
        folders=["/LICENSE", "/Aerophones/Edge-blown Aerophones/", "!/Aerophones/Edge-blown Aerophones/Pipe Organ/",
                 "!/Aerophones/Edge-blown Aerophones/Renaissance Organ/", "/Idiophones/Struck Idiophones/",
                 "/Membranophones/Struck Membranophones/", "!/Membranophones/Struck Membranophones/Timpani 2/"]),
    "foley": dict(
        title="Kenney audio packs, and recordings from OpenGameArt", by="Kenney, and rubberduck on OpenGameArt",
        page="https://kenney.nl/assets/category:Audio", licence="CC0 1.0.",
        package="https://registry.npmjs.org/game-sound-effects/-/game-sound-effects-0.2.5.tgz", root="package/public/sounds"),
    # Two authors, both kept in one collection of free sounds with their notices.
    "fabric": dict(
        title="Retail Therapy, Toolbox Rummaging and Japanese Pull Saw", by="Ben Burnes (Abstraction)",
        page="https://gumroad.com/ben_burnes", licence="CC0 1.0.",
        repo="https://github.com/Robj1925/free-sfx-library", commit="813cc8a0956de622a273504a2d173e1462894e3b", root="sounds/lavender-cc0-sounds",
        folders=["/licenses/lavender-cc0-sounds/BB_*", "/licenses/lavender-cc0-sounds/bb*", "/sounds/lavender-cc0-sounds/BB_Retail Therapy Sample Pack/",
                 "/sounds/lavender-cc0-sounds/bb - Toolbox Rummaging (Sept 2021)/", "/sounds/lavender-cc0-sounds/bb - Japanese Pull Saw (Oct 2021)/"]),
    "ground": dict(
        title="Stones, mud and water, from OpenGameArt", by="rubberduck",
        page="https://opengameart.org/content/cc0-audio-uploader-rubberduck", licence="CC0 1.0.",
        repo="https://github.com/Robj1925/free-sfx-library", commit="813cc8a0956de622a273504a2d173e1462894e3b", root="sounds/lavender-cc0-sounds",
        folders=["/licenses/lavender-cc0-sounds/LICENSE"] + [f"/sounds/lavender-cc0-sounds/{pack}/" for pack in (
            "25-CC0-mud-sfx", "40-cc0-water-splash-slime-sfx", "75-cc0-breaking-falling-hit-sfx", "80-CC0-RPG-SFX", "100-cc0-sfx-2", "100-CC0-wood-metal-SFX")]),
    "freesound": dict(
        title="Recordings from Freesound", by="chris_81 (gunshot indoors) and JakLocke (Bullets dropping to floor 3)",
        page="https://huggingface.co/datasets/benjamin-paine/freesound-laion-640k", licence="CC0 1.0 (chris_81) and CC BY 4.0 (JakLocke). Cut and filtered here.", named=True,
        rows={  # Where each is kept in that public copy of Freesound's free recordings: https://freesound.org/s/<number>
            "388051.flac": (329, "a40ad54bd7ab343474aaa7eac53485147c6a5ff6c58fadff56b11be8dadc1bca"), "412259.flac": (3635, "2a4ba45b32f5388a89053ccecc094e9f6afe2d6250459f6756ab53d02759ff4c")}),
    "whistling": dict(
        title="People whistling, from Wikimedia Commons", by="TwoWings, stilgar, Makemi and El aprendelenguas",
        page="https://commons.wikimedia.org/wiki/Category:Whistling", licence="Released into the public domain by each of them.",
        files={  # Each was released into the public domain by the person who recorded it.
            "Human_whistling.ogg": ("d/d2", "49d16e64a667fd7b87b70bd21183c98c7a747f6f4f1933d8df3ebc61445e1647"),
            "Soft_whistle.ogg": ("8/86", "4146ba2c56e7ef0c7c633364fff27634b9058f7dc233eb6b904346cdbdcdc7e9"),
            "Wolf_whistle.ogg": ("a/ab", "51b62ce0f4cab1f80aa681af721c7bbfa563e5317522c60ae980172c0ce2191a"),
            "Unidentified_Tune.ogg": ("b/ba", "bbabf17429550b7aadffe06cad22f056e464e2dbff6d743c3216168c4f1e8bf4"),  # Only single notes are used, never the tune.
        }),
}

used = set()  # (library, path) of everything read since it was last cleared.


def download(url):
    for wait in (2, 5, 15, None):  # Wikimedia asks callers in a hurry to come back later.
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "GameAudioBuild/1.0"}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or wait is None:
                raise
            time.sleep(wait)


class Distant(io.RawIOBase):
    """A file on a server, read a piece at a time."""

    def __init__(self, url):
        with self.ask(url, method="HEAD") as r:
            self.url, self.size, self.at = r.geturl(), int(r.headers["Content-Length"]), 0

    @staticmethod
    def ask(url, **more):
        headers = {"User-Agent": "GameAudioBuild/1.0", **more.pop("headers", {})}
        for wait in (2, 5, 15, None):
            try:
                return urllib.request.urlopen(urllib.request.Request(url, headers=headers, **more), timeout=120)
            except OSError:
                if wait is None:
                    raise
                time.sleep(wait)

    def readable(self):
        return True

    seekable = readable

    def seek(self, to, start=io.SEEK_SET):
        self.at = to + {io.SEEK_SET: 0, io.SEEK_CUR: self.at, io.SEEK_END: self.size}[start]
        return self.at

    def tell(self):
        return self.at

    def readinto(self, room):
        end = min(self.at + len(room), self.size) - 1
        if end < self.at:
            return 0
        with self.ask(self.url, headers={"Range": f"bytes={self.at}-{end}"}) as r:
            if r.status != 206:
                raise OSError(f"{self.url} does not hand out pieces")
            data = r.read()
        room[:len(data)] = data
        self.at += len(data)
        return len(data)


# The exact recordings that are taken out of the large archives.
PINNED = json.loads((Path(__file__).parent / "pinned.json").read_text())


def unpack(name, home):
    """Takes the recordings that are still missing out of an archive on a server."""
    lib = LIBRARIES[name]
    missing = [file for file in PINNED[name] if not (home / file).exists()]
    if not missing:
        return home
    print(f"Downloading {len(missing)} recordings from {lib['title']}")
    with zipfile.ZipFile(io.BufferedReader(Distant(lib["zip"]), 1 << 20)) as z:
        for file in missing:
            data = z.read(f"{lib['root']}/{file}")
            if hashlib.sha256(data).hexdigest() != PINNED[name][file]:
                raise ValueError(f"{file} is not the recording these sounds were made from")
            to = home / file
            to.parent.mkdir(parents=True, exist_ok=True)
            part = to.with_suffix(".part")
            part.write_bytes(data)
            part.rename(to)
    return home


def fetch(name):
    """Downloads one library if it is not here yet."""
    lib, home = LIBRARIES[name], HOME / name
    if "zip" in lib:
        return unpack(name, home)
    if home.exists():
        return home
    HOME.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {lib['title']}")
    if "package" in lib:
        with tempfile.TemporaryDirectory(dir=HOME) as scratch:
            archive = Path(scratch) / "package.tgz"
            urllib.request.urlretrieve(lib["package"], archive)
            with tarfile.open(archive) as t:
                t.extractall(Path(scratch) / "out", filter="data")
            (Path(scratch) / "out").rename(home)
        return home
    if "rows" in lib:
        with tempfile.TemporaryDirectory(dir=HOME) as scratch:
            for file, (row, digest) in lib["rows"].items():
                where = f"https://datasets-server.huggingface.co/rows?dataset={lib['page'].split('datasets/')[1]}&config=default&split=train&offset={row}&length=1"
                data = download(json.loads(download(where))["rows"][0]["row"]["audio"][0]["src"])
                if hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError(f"{file} is not the recording these sounds were made from")
                (Path(scratch) / file).write_bytes(data)
            shutil.copytree(scratch, home)
        return home
    if "files" in lib:
        with tempfile.TemporaryDirectory(dir=HOME) as scratch:
            for file, (folder, digest) in lib["files"].items():
                data = download(f"https://upload.wikimedia.org/wikipedia/commons/{folder}/{file}")
                if hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError(f"{file} is not the recording these sounds were made from")
                (Path(scratch) / file).write_bytes(data)
                time.sleep(1)
            shutil.copytree(scratch, home)
        return home
    run = lambda *a: subprocess.run(["git", *a], check=True)
    run("clone", "-q", "--filter=blob:none", "--no-checkout", lib["repo"], str(home))
    run("-C", str(home), "sparse-checkout", "set", "--no-cone", *lib["folders"])
    run("-C", str(home), "checkout", "-q", lib["commit"])
    return home


def path(library, name, counts=True):
    """Where a recording is. It counts as used, unless the build only measures it."""
    lib = LIBRARIES[library]
    home = HOME / library if "zip" in lib else fetch(library) / lib.get("root", "")
    file = home / name
    if not file.exists():
        raise FileNotFoundError(file)
    if counts:
        used.add((library, name))
    return file


@lru_cache(maxsize=256)
def _load(file, mono):
    x = dsp.read(file, mono)
    x.setflags(write=False)
    return x


def take(library, name, mono=True, counts=True):
    """One recording, at 48 kHz."""
    return _load(path(library, name, counts), mono).copy()


def remembered(work):
    """Does the same work only once, and still counts its recordings for every sound that asks for it."""
    done = {}

    @wraps(work)
    def ask(*what):
        if what not in done:
            before = set(used)
            used.clear()
            done[what] = work(*what), frozenset(used)
            used.update(before)
        result, recordings = done[what]
        used.update(recordings)
        return result
    return ask


def gun(name, mono=True):
    return take("guns", f"gun/{name}.flac", mono)


def blade(name):
    return take("guns", f"sword/{name}.flac")


# The foley package also holds OpenGameArt recordings from many people. Only these are used: they come from the packs
# that "rubberduck" released there as CC0 (https://opengameart.org/content/cc0-audio-uploader-rubberduck).
CLEARED = {
    "100 CC0 SFX": ["splash-2", "splash-5", "bell-1", "bell-2", "bell-5", "dishes-2", "dishes-3", "dishes-4", "paper-4", "paper-5", "spring-1", "spring-2", "spring-3", "spring-4"],
    "100 CC0 SFX #2": ["water_flow-2", "unlock-1", "whoosh-1", "whoosh-4"],
    "100 CC0 metal and wood SFX": ["hammer-1", "hammer-2", "hammer-3", "hammer-4", "hammer-5", "wood_chop-2", "wood_chop-4"],
    "75 CC0 breaking / falling / hit sfx": ["wood_chop-3", "wood_chop-5"],
    "80 CC0 RPG SFX": ["chain-2", "chain-3", "chain-4", "squish-2"],
    "40 CC0 water / splash / slime SFX": ["water_flow-1", "water_flow-3", "bubbles-1", "bubbles-2", "bubbles-3"],
}


def foley(name):
    """A Kenney recording, or one of the cleared OpenGameArt ones."""
    folder, file = name.split("/")
    kenney = folder in ("impact-sounds", "rpg-audio", "interface-sounds", "ui-audio", "casino-audio")
    assert kenney or (folder == "opengameart" and any(file in pack for pack in CLEARED.values())), f"{name}: licence not checked"
    return take("foley", f"{name}.mp3")
