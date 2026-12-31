"""The sound of the opening: python3 art/opening/sound.py

Writes content/ui/opening/film.ogg, and opens.ogg for the moment when the film opens onto the game. The two are apart, because
the game may take a little longer to load, and because a player can skip the film. The times are those of FilmTimes in
game/ui/opening.h. The recordings are all in the public domain and are downloaded the first time. Needs NumPy, SciPy and ffmpeg.
"""
import os
import subprocess
import urllib.parse
import urllib.request

import numpy as np
from scipy.signal import butter, sosfilt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "../../content/ui/opening")
KEPT = os.path.join(os.environ.get("PROP_HUNT_AUDIO_SOURCES", os.path.expanduser("~/.cache/prop-hunt-audio")), "opening")

VCSL = "https://raw.githubusercontent.com/sgossner/VCSL/c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e/"            # Versilian Community Sample Library.
BURNES = "https://raw.githubusercontent.com/Robj1925/free-sfx-library/813cc8a0956de622a273504a2d173e1462894e3b/sounds/lavender-cc0-sounds/"  # Ben Burnes, and rubberduck.
SWORD = "https://raw.githubusercontent.com/blkpanfa/sidekick-sounds/a3feb1228cb2613effffb58afd052ba2a63cc147/sword/chop/"  # The Free Firearm Sound Library.
RECORDINGS = {
    "bd1.wav": VCSL + "Membranophones/Struck Membranophones/Bass Drum 1/BDrumNew_hit_v7_rr1_Sum.wav",
    "bd2.wav": VCSL + "Membranophones/Struck Membranophones/Bass Drum 2/bassdrum_hit_ff.wav",
    "fd.wav": VCSL + "Membranophones/Struck Membranophones/Frame Drum/HDrumL_Hit_v3_rr1_Sum.wav",
    "clave.wav": VCSL + "Idiophones/Struck Idiophones/Claves/Legacy/claves_ff.wav",
    "gong.wav": VCSL + "Idiophones/Struck Idiophones/Gong 1/gong_f.wav",
    "hb1.wav": VCSL + "Idiophones/Struck Idiophones/Hand Bells, Nepalese/HB_1.wav",
    "slash.wav": BURNES + "Micro Pack - Organic Wooshes/Slash.wav",
    "unsh.wav": BURNES + "Micro Pack - Kitchen Knives/Big Knife - Unsheath 1.wav",
    "splash01.ogg": BURNES + "100-CC0-SFX/splash_01.ogg",
    "splash02.ogg": BURNES + "100-CC0-SFX/splash_02.ogg",
    "plop.ogg": BURNES + "100-CC0-SFX/plop_01.ogg",
    "kat1.flac": SWORD + "katana-swing-1.flac",
    "kat2.flac": SWORD + "katana-swing-2.flac",
    **{f"sw{i}.wav": BURNES + f"Micro Pack - Organic Wooshes/Swish {i}.wav" for i in range(1, 6)},
}
R = 48000
N = int(9.0 * R)
mix = np.zeros((N, 2))
rng = np.random.default_rng(4)


def rec(name, speed=1.0, a=0, b=None):
    """One recording, between two moments and at another speed."""
    file = os.path.join(KEPT, name)
    if not os.path.exists(file):
        os.makedirs(KEPT, exist_ok=True)
        urllib.request.urlretrieve(urllib.parse.quote(RECORDINGS[name], safe=":/"), file)
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", file, "-ac", "1", "-ar", str(R), "-f", "f32le", "-"], capture_output=True, check=True).stdout, "f4").astype(float)
    x = x[int(a * R):None if b is None else int(b * R)]
    if speed != 1:
        x = np.interp(np.arange(0, len(x) - 1, speed), np.arange(len(x)), x)
    return x / np.abs(x).max()


def band(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], "bandpass", fs=R, output="sos"), x)


def fade(x, i=.004, o=.03):
    x = x.copy()
    i, o = min(int(i * R), len(x)), min(int(o * R), len(x))
    x[:i] *= np.linspace(0, 1, i)
    x[-o:] *= np.linspace(1, 0, o) ** 2
    return x


def norm(x):
    return x / np.abs(x).max()


def sweep(x, t, db, p0, p1):
    """Adds a sound that crosses from one side to the other, -1 to 1."""
    a = int(t * R)
    x = x[:N - a]
    th = (np.linspace(p0, p1, len(x)) + 1) * np.pi / 4
    v = 10 ** (db / 20) * 1.2
    mix[a:a + len(x), 0] += x * np.cos(th) * v
    mix[a:a + len(x), 1] += x * np.sin(th) * v


def put(x, t, db, pan=0):
    sweep(x, t, db, pan, pan)


def drop():
    """One drop into still water in a wide valley: a recording, the note of the bubble it leaves, and their echoes."""
    t = np.arange(int(1.3 * R)) / R
    pitch = 620 + 420 * (1 - np.exp(-t * 22))
    note = np.sin(2 * np.pi * np.cumsum(pitch) / R) * np.exp(-t * 16)
    plop = rec("plop.ogg", .8)
    note[:len(plop)] += plop * .9
    x = np.zeros(len(t))
    for after, much in ((0, 1), (.043, .62), (.071, .55), (.128, .5), (.19, .38), (.262, .3), (.37, .2), (.5, .12), (.68, .06)):
        k = int(after * R)
        x[k:] += note[:len(note) - k] * much
    return fade(norm(x), .001, .05)


def whoosh(n, t, L, speed, db, p0=0, p1=0, lo=150, peak=.5):
    w = band(rec(n, speed), lo, 9000)[:int(L * R)]
    k = len(w)
    sweep(norm(w) * np.interp(np.arange(k), [0, k * peak, k], [0, 1, 0]) ** 1.3, t, db, p0, p1)


UP, HIT, CUT = 3.55, 5.0, 6.1
T = np.arange(N) / R
put(drop(),.45,-10)
put(fade(rec('hb1.wav',.673,0,3),.004,2.4),.47,-19,.1)
# wind over the lake (made by computer)
env=np.interp(T,[0,.4,.8,2.0,2.1,2.55,2.65,3.45,3.5,3.6,4.2,4.9,5.0,9],[0,0,.25,.45,.2,.2,.9,1,.4,.8,.18,.05,0,0])
gust=1+.35*np.sin(T*2.9)+.2*np.sin(T*6.1+1)
for c in (0,1):
    mix[:,c]+=norm(band(rng.standard_normal(N),180,1100))*env*gust*10**(-19/20)
# light, very fast feet: drum and water
steps=[.65+(-5+(25+2.8*n)**.5)/1.4 for n in range(1,26)]
for i,t in enumerate([t for t in steps if t<3.43]):
    near=np.interp(t,[.9,2.0,2.05,2.55,2.62,3.4],[-14,-9,-17,-15,-8,-6])
    pan=np.interp(t,[.8,2.0,2.6,2.61],[-.8,.8,.6,0])
    put(fade(rec('fd.wav',1.0+.07*(i%2)+.012*i,0,.3),.001,.2),t,near,pan)
    put(fade(rec(f'splash0{1+i%2}.ogg',1.6+.15*(i%3),0,.3),.002,.18),t+.005,near-7,pan)
    if t>2.6: whoosh(f'sw{1+i%5}.wav',t-.02,.20,.9,-14,.3,-.6,300,.3)
# the look under the hat: a hit of wood, a drum, and steel ringing with the glint
put(fade(rec('clave.wav',.7,0,.5),.0005,.3),2.04,-9)
put(fade(rec('bd1.wav',.8,0,1.2),.001,.8),2.04,-7)
whoosh('sw3.wav',1.94,.35,.7,-10,-.7,.7,150,.3)
put(fade(rec('kat1.flac',.9),.002,.15),2.26,-13,.3)
put(fade(rec('hb1.wav',1.8,0,1.4),.002,.9),2.28,-21,.3)
# off the water
put(fade(rec('bd2.wav',1.0,0,1.6),.001,1.1),UP,-4)
put(fade(rec('fd.wav',.7,0,.8),.001,.5),UP,-9)
put(fade(rec('splash01.ogg',.75,0,1.0),.002,.5),UP+.01,-6)
whoosh('sw3.wav',UP-.02,.8,.42,-6,0,0,90,.25)
for k,(t,sp) in enumerate([(3.74,.95),(3.85,1.0),(3.97,.92),(4.11,.82)]):
    whoosh(f'sw{1+k}.wav',t-.05,.22,sp,-9-k,-.7*(-1)**k,.7*(-1)**k,250,.45)
# the blade, a held breath, the fall
put(fade(rec('unsh.wav',1.1,1.0,1.9),.02,.3),4.16,-13,-.2)
put(fade(rec('kat2.flac',1.0),.002,.2),4.50,-12,-.3)
put(fade(rec('hb1.wav',1.8,0,1.6),.002,1.0),4.52,-20,-.3)
whoosh('sw5.wav',HIT-.30,.30,.6,-6,-.4,.5,150,.75)
g=rec('gong.wav',1.05,0,.8)[::-1]
g=g*np.linspace(0,1,len(g))**3
put(fade(norm(g),.2,.012),HIT-len(g)/R,-13)
# the landing
put(fade(rec('slash.wav',.7),.001,.1),HIT-.02,-7,.2)
put(fade(rec('kat1.flac',.6),.002,.2),HIT,-11,.3)
put(fade(rec('bd2.wav',.78,0,3),.001,1.8),HIT,-1)
put(fade(rec('bd1.wav',.66,0,2),.001,1.2),HIT,-6)
put(fade(rec('fd.wav',.72,0,1.2),.001,.6),HIT,-9)
put(fade(rec('splash02.ogg',.6),.002,.5),HIT+.02,-9,.2)
put(fade(rec('gong.wav',.94,0,4),.01,2.6),HIT+.01,-13,.1)
whoosh('sw3.wav',HIT+.08,.6,.45,-10,.6,-.6,100,.2)
film, mix = mix, np.zeros((N, 2))
# the ring opens the game
whoosh('sw3.wav',CUT-.12,1.0,.36,-9,0,0,80,.35)
put(fade(rec('splash01.ogg',.6,0,1.2),.05,.6),CUT,-14)

opens = mix


def finish(x, part_of, name, a, b):
    """The echo of a small room, the level, and the file."""
    ir = np.random.default_rng(5).standard_normal((int(.7 * R), 2)) * np.exp(-np.linspace(0, 7, int(.7 * R)))[:, None]
    n = N + len(ir)
    room = [np.fft.rfft(band(ir[:, c], 200, 5000), n) for c in (0, 1)]

    def wet(y):
        return np.stack([np.fft.irfft(np.fft.rfft(y[:, c], n) * room[c], n)[:N] for c in (0, 1)], 1)

    whole = wet(part_of)                     # Both parts keep the levels that they have together.
    echo = np.abs(part_of).max() / np.abs(whole).max() * .2
    loudest = np.abs(part_of + whole * echo).max()
    y = np.tanh((x + wet(x) * echo) / loudest * 1.25) * .8 / np.tanh(1.25)
    y = y[int(a * R):int(b * R)]
    last = int(.6 * R)
    y[-last:] *= np.linspace(1, 0, last)[:, None]
    os.makedirs(OUT, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(R), "-ac", "2", "-i", "-", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
                    "-c:a", "libvorbis", "-q:a", "6", os.path.join(OUT, name)], input=y.astype("f4").tobytes(), check=True)
    print(f"{name}: {len(y) / R:.2f} s, loudest {20 * np.log10(np.abs(y).max()):.1f} dB")


finish(film, film + opens, "film.ogg", 0, 8.8)
finish(opens, film + opens, "opens.ogg", CUT - .12, CUT + 1.6)  # Begins a moment before the hole does, as kOpensEarly in the Mac app's app/opening_view.mm.
