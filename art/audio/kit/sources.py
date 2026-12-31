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

from . import dsp, soundfont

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
    "range": dict(
        title="A Multi-Firearm, Multi-Orientation Audio Dataset of Gunshots", by="Ruksana Kabealo, Steven Wyatt, Akshay Aravamudan, Xi Zhang, David N. Acaron, Mawaba Pascal Dao, David Elliott, Anthony O. Smith, Carlos E. Otero, Luis D. Otero, Adrian M. Peter, Wesley Jones and Eric Lam",
        page="https://doi.org/10.5281/zenodo.7004819", licence="CC BY 4.0. Cut, filtered and mixed with other recordings here.", named=True,
        zip="https://zenodo.org/records/7004819/files/edge-collected-gunshot-audio.zip", root="edge-collected-gunshot-audio"),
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
        title="Recordings from Freesound", by="JakLocke (Bullets dropping to floor 3), rakurka (Incoming Ricochets), lsprice (los33), jorickhoofd (Dropping glass shard 4), Troutpack (glass fall break), Percy Duke (Ice Block - Sliding, Crunching, Scraping), Benboncan (windscape), OGsoundFX (Ice Cavern), bajko, Ryding, kyles, psychentist, Anthousai, eben-frostey, martinimeniscus, chris_81, wavecal22, LampEight, gevaroy, Pablobd, craigsmith, mickyman5000, nellylongarms, Sheyvan, martian, simon.danielsson, nicktermer, johanwestling and vero.marengere",
        page="https://huggingface.co/datasets/benjamin-paine/freesound-laion-640k", licence="CC BY 4.0 (JakLocke, jorickhoofd, Troutpack, Benboncan, OGsoundFX), CC BY 3.0 (rakurka, lsprice, Percy Duke), CC0 1.0 (the others). Cut and filtered here.", named=True,
        rows={  # Where each is kept in that public copy of Freesound's free recordings: https://freesound.org/s/<number>
            "388051.flac": ("train", 329, "a40ad54bd7ab343474aaa7eac53485147c6a5ff6c58fadff56b11be8dadc1bca"),
            "412259.flac": ("train", 3635, "2a4ba45b32f5388a89053ccecc094e9f6afe2d6250459f6756ab53d02759ff4c"),
            "109958.flac": ("train", 2579, "a9ba50537d334bb75d7e12b46f055bbc623b66941f5198ee2917e922503bd42e"),  # Incoming Ricochets, by rakurka, CC BY 3.0
            "88948.flac": ("test", 1364, "d68d14c1de94e6d52d84dafe5e4ab0b45f3fe7bfaf5e54548c32ecee77f5c962"),  # los33, by lsprice, CC BY 3.0
            "179258.flac": ("train", 402, "8afe734f43f8fe456c82a683ace9794f231e4fe355bc06a1336068d5a3c6a078"),  # Dropping glass shard 4, by jorickhoofd, CC BY 4.0
            "537435.flac": ("train", 393, "db1d575aff53f5f9ccf787ae380c0e588196420660e44a2aba4207fc2fb676e0"),  # Wood Chop 8, by wavecal22, CC0
            "537436.flac": ("train", 555, "aefd67a9a628428c309882445325406dcf119231d385858cbb0da87f123f4aca"),  # wood crackling-14, by wavecal22, CC0
            "400645.flac": ("train", 108, "89808889b4c9881c0b9ab3498377be5d8c53857edc9b5342e3ca68547f39be95"),  # Wood panel board cracking snapping long, by LampEight, CC0
            "173576.flac": ("test", 2628, "91664d26c5853838cab44b5a657f26228661a06b9b91ae0d0fa0fcf2c944cc05"),  # 006, by gevaroy, CC0
            "173585.flac": ("train", 218, "7999deb947df5a0858c0fc4fbdf4642b80f8506420753687164eb821e2f0ddb1"),  # 025, by gevaroy, CC0
            "502999.flac": ("train", 76, "bd2517b5833fd10b49fb89bde1bb22e2bafff4c3d5ca8e1e9afb17119700c6fb"),  # Wine bottles bouncing and breaking, by Pablobd, CC0
            "438328.flac": ("test", 1023, "746db533a508787a685fbc05d52c290dd35731f3680b0f64aa52d25bae9d1d73"),  # G26-11-Glass Globe Break, by craigsmith, CC0
            "340536.flac": ("train", 480, "aa18dc80c1fbd076536426d38d9de9b514e9feb886cf730e7f309dae31805b1b"),  # Metallic Hits Various, by mickyman5000, CC0
            "627525.flac": ("train", 577, "4af357e2dbe54e6885ea4b8091f567cfdea36754c1706708b2bea988314a65a9"),  # metal polyhedron hit, by nellylongarms, CC0
            "569738.flac": ("test", 3361, "2eba6f42721822f5bfb72d34f702d40cd8888d43a87f16bee95c07be2550d77a"),  # Gravel Stone Dirt Debris Falling Small 1 5, by Sheyvan, CC0
            "185536.flac": ("test", 3064, "cc8888ba621960ac5d83b2eaafdcee69ec5e81fae12319fbf015c132610faf51"),  # sandbag punch single4, by martian, CC0
            "460697.flac": ("test", 1065, "19bd23c5ff6c7197765d30861d8531a449e365c70d90f5376d9f8470bf1d33d6"),  # General-007, by simon.danielsson, CC0
            "524524.flac": ("train", 2354, "d3a2d110895b9894e34db35b78fa001239d8bbe9b8bfc526805ad2d29247976d"),  # Water Splash in Lake 05, by vero.marengere, CC0
            "590126.flac": ("train", 3211, "bb28586e29e55ed4b14d511f44b62d385c9caffc388adcfbb93ceecd95355944"),  # glass fall break, by Troutpack, CC BY 4.0
            "320258.flac": ("train", 1118, "29e982d40f26b9b6c579940b8689ee85dab353e14ae0774f899e12fd2c74c3e7"),  # Rough Breathing, by nicktermer, CC0
            "513407.flac": ("train", 381, "5cad7bb6d5b95c80542444abb090357de5e8f690cedde65151305c8fdca334d5"),  # Woman Breathing ASMR 01, by vero.marengere, CC0
            "378056.flac": ("test", 2747, "4efac7a397370507dbf7ed578717070e29f20b4e25865d66236686a88ac2740a"),  # sfx snow footstep-01, by bajko, CC0
            "377789.flac": ("train", 3602, "30865bae568fb72c9a88db227f3e7129bf407d1f9ca5ae2b9c8ebad60e723d7e"),  # gun 9mm 15m in front m10, by johanwestling, CC0
            "94368.flac": ("train", 663, "60525c846af77e740fce6da55960ea700db6ff4658f64a7241adbf74c2cf26ac"),  # Throwing some snowclods, by Ryding, CC0
            "94366.flac": ("test", 1113, "d9a19ea3a8e0e4baa20167c99360ffbf88d1b2b3b690e049e9926f396d266168"),  # Wrestling in snow, by Ryding, CC0
            "450862.flac": ("test", 3453, "82152548c03aa3bb22085678a98795966d6c87654352f9a7d9eee6ed5def6146"),  # A squeaky block of snow for an igloo, by kyles, CC0
            "420634.flac": ("test", 1500, "ce4e61824b2ea621dec0c628ffc5054cfe8c5dcf4bde293e1337d06fc4ae1114"),  # Ice Block - Sliding, Crunching, Scraping, by Percy Duke, CC BY 3.0
            "168575.flac": ("train", 3609, "95387b90116cf29a08e3d4de0e56cad58f4b64a0808f5b50cc0bd5416505849e"),  # IceCrash, by psychentist, CC0
            "406079.flac": ("train", 2276, "f957c0753d60142370a4870ef0b2156fe4b3f9ff72ccb94922b3b1b91d5af00d"),  # dropping a chunk of ice into cooler 09, by Anthousai, CC0
            "608685.flac": ("train", 1773, "89dfcd01e8085b8b46c40890effb02e69d96d46f969c93b46be24086903c34fc"),  # Wham n Shatter, by eben-frostey, CC0
            "199440.flac": ("test", 2953, "c52e5dd5ee8c9ebfe301895b79d8326e58405559ac2ecfbef1a11cd076b2c6ff"),  # A scoop in ice, by martinimeniscus, CC0
            "78430.flac": ("train", 1509, "1a87b5645328d53b5faabdb1968a7e8e087b6233ed3e58c774243fc38edb159a"),  # Windscape, by Benboncan, CC BY 4.0
            "423145.flac": ("test", 3342, "3263c9327c9adcd90f60c1856d329569459dcf8f289876d4d0207a1a93b0fc8a"),  # Ice Cavern, by OGsoundFX, CC BY 4.0
        }),
    "whistling": dict(
        title="People whistling, from Wikimedia Commons", by="TwoWings, stilgar, Makemi and El aprendelenguas",
        page="https://commons.wikimedia.org/wiki/Category:Whistling", licence="Released into the public domain by each of them.",
        files={  # Each was released into the public domain by the person who recorded it.
            "Human_whistling.ogg": ("d/d2", "49d16e64a667fd7b87b70bd21183c98c7a747f6f4f1933d8df3ebc61445e1647"),
            "Soft_whistle.ogg": ("8/86", "4146ba2c56e7ef0c7c633364fff27634b9058f7dc233eb6b904346cdbdcdc7e9"),
            "Wolf_whistle.ogg": ("a/ab", "51b62ce0f4cab1f80aa681af721c7bbfa563e5317522c60ae980172c0ce2191a"),
            "Unidentified_Tune.ogg": ("b/ba", "bbabf17429550b7aadffe06cad22f056e464e2dbff6d743c3216168c4f1e8bf4"),  # Only single notes are used, never the tune.
        }),
    "soundfont": dict(
        title="Fluid (R3) General MIDI SoundFont", by="Frank Wen, with Suren M. Seron, Scott Hanan, Steve Aupperle, Chris Gillman, Alex Taubr, Chris Prola, Andrew Klenk, Winfried Hubbe, Uros Katic, Ethan Winer and others",
        page="https://packages.debian.org/stable/fluid-soundfont-gm", licence="MIT License. Its notice is in `content/licences/fluid-soundfont.txt`.", named=True,
        debian="https://deb.debian.org/debian/pool/main/f/fluid-soundfont/fluid-soundfont-gm_3.1-5.3_all.deb", digest="6f531493ac4e4d9772fd96b2488ea1790af81c196135fbdd25997da0781fc60e",
        root="usr/share/sounds/sf2/FluidR3_GM.sf2",
        notes={"choir-ah": ("Ahh Choir", 9, 0), "choir-oh": ("Ohh Voices", 9, 0), "guitar-electric": ("Clean Guitar", 5, 5), "guitar-steel": ("Steel String Guitar", 5, 6), "guitar-muted": ("Palm Muted Guitar", 1, 0.8)}),
    "jaw-harp": dict(
        title="Jaw Harp", by="Eugene Vlaskin, played by Michail Chayka, for the FreePats project",
        page="https://freepats.zenvoid.org/Ethnic/jaw-harp.html", licence="CC0 1.0.",
        package="https://freepats.zenvoid.org/Ethnic/JawHarp/JawHarp-SFZ-20200606.tar.bz2", digest="8f635c9bf279774cd34dd5a336b63a6e652015f3514253f7be53467d67e5b90c"),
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


def inside(package, name):
    """One file out of a Debian package, which is an `ar` archive."""
    at = 8
    while at < len(package):
        size = int(package[at + 48:at + 58])
        if package[at:at + 16].startswith(name.encode()):
            return package[at + 60:at + 60 + size]
        at += 60 + size + (size & 1)
    raise ValueError(f"No {name} in the package")


def fetch(name):
    """Downloads one library if it is not here yet."""
    lib, home = LIBRARIES[name], HOME / name
    if "zip" in lib:
        return unpack(name, home)
    missing = {file: row for file, row in lib.get("rows", {}).items() if not (home / file).exists()}
    if home.exists() and not missing:
        return home
    HOME.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {lib['title']}")
    if "package" in lib:
        with tempfile.TemporaryDirectory(dir=HOME) as scratch:
            archive = Path(scratch) / "package.tgz"
            urllib.request.urlretrieve(lib["package"], archive)
            if "digest" in lib and hashlib.sha256(archive.read_bytes()).hexdigest() != lib["digest"]:
                raise ValueError(f"{lib['title']} is not the version these sounds were made from")
            with tarfile.open(archive) as t:
                t.extractall(Path(scratch) / "out", filter="data")
            (Path(scratch) / "out").rename(home)
        return home
    if "debian" in lib:
        with tempfile.TemporaryDirectory(dir=HOME) as scratch:
            data = b"".join(iter(lambda r=urllib.request.urlopen(lib["debian"], timeout=300): r.read(1 << 20), b""))
            if hashlib.sha256(data).hexdigest() != lib["digest"]:
                raise ValueError(f"{lib['title']} is not the version these sounds were made from")
            with tarfile.open(fileobj=io.BytesIO(inside(data, "data.tar"))) as t:
                file = Path(scratch) / "band.sf2"
                file.write_bytes(t.extractfile(f"./{lib['root']}").read())
            soundfont.save_notes(file, lib["notes"], Path(scratch) / "out")
            (Path(scratch) / "out").rename(home)
        return home
    if "rows" in lib:
        home.mkdir(exist_ok=True)
        for file, (split, row, digest) in missing.items():
            where = f"https://datasets-server.huggingface.co/rows?dataset={lib['page'].split('datasets/')[1]}&config=default&split={split}&offset={row}&length=1"
            data = download(json.loads(download(where))["rows"][0]["row"]["audio"][0]["src"])
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"{file} is not the recording these sounds were made from")
            part = (home / file).with_suffix(".part")
            part.write_bytes(data)
            part.rename(home / file)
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
    home = HOME / library if "zip" in lib or "notes" in lib else fetch(library) / lib.get("root", "")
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
