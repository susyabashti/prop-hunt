"""The shots. Every one is a recording of a real gun going off. Nothing in them is made by code.

A shot is far louder than any microphone or speaker can follow. What we know as the sound of one is a recording that was
pushed: the bang is held down, and the ground, the walls and the hills that answer it come up. So each shot here is
put together from two recordings of the same kind of gun:

- close: two or three microphones around the shooter at once, for the snap of the powder and the working parts;
- open: one recorder 15 metres away in a field, where the shot opens up and rolls out.

A shot is then cut in two. `fire` is the bang. What follows is `tail-open`, `tail-snow` or `tail-inside`, depending on where it goes off.
Indoors that is a real room: the answer that a shot in a room got, from a recording made there.

The AK-47 is a real AK-47, with an SKS, which fires the same cartridge, in the field. The M4A1-S is a rifle with a silencer
and the bolt of an AR-15. The Remington 870 is a copy of it close by, and a real 870 and another 12 gauge further off.
Nobody has published free recordings of an MP5 or a Desert Eagle. The MP5 is a submachine gun and an H&K pistol, both
for the same 9 mm cartridge. The Desert Eagle is a .45 pistol close by, with a .45-70 rifle for its size.
The Glock-18 is a Glock 17 on a shooting range, which is the same pistol without the switch to automatic fire. Close by
it is a Walther PPQ, for the same cartridge and just as large, also with a striker and a frame of plastic.
The Radian Model 1 is an AR-15 in every sense: a real one close by, and another with a 16 inch barrel in the field.
"""
import numpy as np
from scipy import ndimage

from kit import dsp
from kit.bank import sound
from kit.dsp import SR, db, fade, peak, seconds
from kit.sources import remembered, take

LEAD = 0.002        # Every recording begins this long before the bang, so that they can be laid on each other.
LONG = 1.6

SAVAGE, SWEDISH, DALY = "Savage 10 .300 Blackout", "Carl Gustav M45:Swedish K", "Charles Daly"


def field(gun, left, right, clips):
    """Both sides of one recorder in the field. The two sides were published as separate files."""
    return [(f"{gun}-ALICE-{left}-{n}.wav", f"{gun}-ALICE-{right}-{n}.wav") for n in clips]


def shooting_range(*shots):
    """Two shots from the same place on a range, one for each side. Each is a recording, and the second where the shot is in it."""
    return [tuple((f"glock_17_9mm_caliber/{name}.wav", at) for name, at in pair) for pair in shots]


GUNS = {
    # close: (behind, right of and in front of the shooter), and how many shots are in that recording. open: see above, and how fast it is played.
    "ak-47": dict(
        name="AK-47", loud=-7.0, far=110,
        close=[(("AK-47/C_39", "AK-47/C_45", "AK-47/C_25"), 5), (("AK-47/C_42", "AK-47/C_48", "AK-47/C_28"), 5)],
        open=field("14-oh_farm-norinco_sks", "CGQDN3Sb9qo5", "MLFY3TErS9EO", (3, 4, 12, 21, 18, 5)), speed=0.97),
    "m4a1-s": dict(
        name="M4A1-S", loud=-11.0, far=45, silenced=True,
        close=[((f"{SAVAGE}/T_28", None, f"{SAVAGE}/T_29"), 2), ((f"{SAVAGE}/T_30", None, f"{SAVAGE}/T_31"), 2)],
        open=field("15-oh_farm-lmt_ar10", "5HOGInLkOAq1", "RHHeuXPO7N5v", (12, 35, 31, 19, 24, 23)), speed=1.06),
    "mp5": dict(
        name="MP5", loud=-8.5, far=85,
        close=[((f"{SWEDISH}/G_26", None, f"{SWEDISH}/G_25"), 3), ((f"{SWEDISH}/G_32", None, f"{SWEDISH}/G_31"), 3)],
        open=field("17-oh_farm-hk_P30L", "n2BSCiwWJ5aY", "GA_xXMuRBFB2", (3, 2, 4, 5)) + field("17-oh_farm-hk_P30L", "ZqFDwfoCsvH9", "Ra4ytZz6kt6l", (0, 6)), speed=1.0),
    "remington-870": dict(
        name="Remington 870", loud=-6.0, far=115,
        close=[((f"{DALY}/H_18", None, f"{DALY}/H_19"), 2), ((f"{DALY}/H_20", None, f"{DALY}/H_21"), 2)],
        beside=field("7-ny_gravel_pit-remington_870_12ga", "4liFG7KqjkZR", "IZVvC9mvoYIY", (13, 16, 25, 10)),
        open=field("7-oh_farm-benelli_m4", "mTFqUDeisOwx", "qKvFGVH668dt", (14, 12, 9, 13)), speed=0.95),
    "desert-eagle": dict(
        name="Desert Eagle", loud=-6.5, far=105,
        close=[(("1911/A_35", "1911/A_37", None), 2), (("1911/A_36", "1911/A_38", "1911/A_42"), 2)],
        open=field("11-oh_farm-marlin_1895", "1HZ5gY2x9qyy", "b8pfDHtboKB8", (2, 0, 1, 8)), speed=1.04),
    "glock-18": dict(
        name="Glock-18", loud=-8.0, far=90, lift=120,
        close=[(("Walther PPQ/X_38", None, "Walther PPQ/X_39"), 3), (("Walther PPQ/X_40", None, "Walther PPQ/X_41"), 3)],
        beside=shooting_range(
              (("634b3867-947e-4884-a063-e903a674e36b_v0", 1.657), ("e31def2b-3a48-4963-9538-b4b0f23f1bf2_v0", 1.75)),
              (("7299a191-0fe2-4e5f-95a0-9a96a80207b9_v0", 3.637), ("1fbde55f-15ba-4137-9d20-c9ed6cbf0f06_v0", 2.168)),
              (("38b6848e-00da-4fd3-ac1d-5073cdbe0366_v0", 2.963), ("37dc7a62-1511-4902-a743-4233ddcc92ec_v0", 1.612)),
              (("63ad0e9a-02d2-4b6c-9921-525767ab502b_v0", 1.727), ("bc2ffbf7-02f2-43de-8d9a-92bcad324f61_v1", 1.75))),
        open=shooting_range(
              (("24ed6f76-c141-4366-a98c-f09596a4e5c0_v7", 1.713), ("954f92f3-f301-405f-8ab1-85adeb9df8eb_v0", 1.33)),
              (("24ed6f76-c141-4366-a98c-f09596a4e5c0_v4", 0.144), ("8b94cbfb-1e86-4adb-a90a-1f485c39df9e_v0", 5.469)),
              (("24ed6f76-c141-4366-a98c-f09596a4e5c0_v5", 0.462), ("880cac70-86c1-4369-8fce-808a92d86844_v1", 1.714)),
              (("261df355-2117-47fd-b48d-a2978969b866_v0", 1.713), ("880cac70-86c1-4369-8fce-808a92d86844_v0", 1.664)),
              (("b5507c10-2cf1-4e65-8696-4ebcbde59485_v0", 1.601), ("3fe57c53-ba00-4e91-b719-8239eebdbebd_v0", 2.517)),
              (("24ed6f76-c141-4366-a98c-f09596a4e5c0_v3", 0.327), ("ec7abd44-1013-48d0-bc3a-dd8e0a40c49b_v0", 2.022))), speed=1.0),
    "radian-model-1": dict(
        name="Radian Model 1", loud=-7.0, far=110,
        close=[(("AR-15/D_27", "AR-15/D_28", "AR-15/D_31"), 3), (("AR-15/D_29", "AR-15/D_30", "AR-15/D_32"), 2)],
        open=field("12-oh_farm-spike_m4_556", "TcUw0m_Y2pBD", "_D30t3lA_dYO", (10, 14, 17, 12, 2, 1)), speed=1.0),
}


# --- Taking the recordings apart ---

def bangs(x):
    """Where each shot in a recording begins."""
    loud = np.abs(x) if x.ndim == 1 else np.abs(x).max(1)
    found = []
    for k in np.flatnonzero(loud > 0.3 * loud.max()):
        if not found or k - found[-1] > 1.2 * SR:
            found.append(int(k))
    return found


def cut(x, begin, end, s=LONG):
    """From just before a bang, always the same length."""
    x = x[max(begin - seconds(LEAD), 0):min(end, begin + seconds(s))]
    x = fade(x, 0, min(0.35, len(x) / SR / 3))
    return np.vstack([x, np.zeros((seconds(s + LEAD) - len(x), x.shape[1]))]) / peak(x)


def quiet_ticks(x, begin=0.12):
    """Takes out the cases that landed near a microphone. The game lets them fall by itself, where they really land."""
    m = np.abs(x).max(1)
    fast = dsp.follow(m, 0.0003, 0.004)
    slow = np.interp(np.arange(len(m)), np.arange(0, len(m), 480), ndimage.median_filter(fast[::480], 13))
    g = np.minimum(1, 1.5 * slow / np.maximum(fast, 1e-9))
    g[:seconds(begin)] = 1
    return x * ndimage.minimum_filter1d(g, 97)[:, None]


@remembered
def microphone(name, which):
    """One shot, as one of the close microphones heard it."""
    x = take("masters", f"{name}.wav", mono=False)
    at = bangs(x)
    return cut(x, at[which], at[which + 1] - seconds(0.08) if which + 1 < len(at) else len(x))


@remembered
def close(g, i):
    """One shot, heard by every close microphone at the same time."""
    for mics, shots in GUNS[g]["close"]:
        if i < shots:
            break
        i -= shots
    behind, right, front = mics
    x = microphone(behind, i)
    if right:                                # Next to the action, so this one brings the bolt.
        x = x + 0.7 * microphone(right, i)
    if front:                                # A little further off, and a little later.
        late = seconds(0.0045)
        x = x + 0.6 * np.vstack([np.zeros((late, 2)), microphone(front, i)[:-late]])
    return dsp.highpass(quiet_ticks(x) / peak(x), 35)


def shots(g):
    return sum(n for _, n in GUNS[g]["close"])


@remembered
def recorder(left, right, speed):
    """One shot in the open. The two sides are laid so that they begin together, as they did."""
    sides, begins = [], []
    for name in (left, right):
        if isinstance(name, tuple):          # Several shots are in one recording, so look at this one only.
            name, at = name
            x = take("range", name)[max(seconds(at) - 480, 0):seconds(at + LONG + 0.4)]
            x = x / peak(x)
        else:
            x = take("field", name)
        sides.append(x), begins.append(bangs(x)[0])
    n = min(len(x) - b for x, b in zip(sides, begins))
    x = np.stack([x[max(b - seconds(LEAD * speed), 0):b + n] for x, b in zip(sides, begins)], 1)
    x = dsp.highpass(dsp.varispeed(x, speed), 32)
    return cut(np.vstack([np.zeros((seconds(LEAD), 2)), x[seconds(LEAD):]]), seconds(LEAD), len(x))


def push(x, hold, drive, release=0.035):
    """What a recorder does to a shot. `hold` dB of turning down the bang, then `drive` dB of tape."""
    x = dsp.limit(x / peak(x) * db(hold), 0, 0.0004, release)
    return dsp.drive(x, db(drive))


def shares(n, begin, end):
    """1 at first, then falling to 0 between two moments."""
    t = np.arange(n) / SR - LEAD
    return np.cos(np.clip((t - begin) / (end - begin), 0, 1) * np.pi / 2)[:, None] ** 2


# --- Putting a shot together ---

@remembered
def whole(g, i):
    """The full shot outdoors, from the bang to the last of the echo."""
    d = GUNS[g]
    near = push(close(g, i % shots(g)), *((9, 7) if d.get("silenced") else (14, 11)))
    n = len(near)
    x = recorder(*d["open"][i % len(d["open"])], d["speed"])
    if "lift" in d:
        # These were made with telephones, which boom and hiss, close to walls that answer at once. So they begin quieter, behind the bang,
        # and are gone before the hiss is heard.
        x = dsp.highpass(x, d["lift"]) * (0.35 + 0.65 * (1 - shares(n, 0.02, 0.13))) * shares(n, 0.5, 1.4)
    if d.get("silenced"):
        # The silencer takes the crack away. What is left in the open is soft and dull.
        x = dsp.lowpass(x, 2600, 1) * 0.45
        x = x + near * (0.15 + 0.85 * shares(n, 0.05, 0.14))
    else:
        x = x + near * (0.30 + 0.60 * shares(n, 0.03, 0.12))
    if "beside" in d:
        b = recorder(*d["beside"][i % len(d["beside"])], 1.0)
        x = x + 0.55 * b * shares(n, 0.05, 0.16)
    x = push(x, 3, 4, 0.06)
    return dsp.shelf(x, 150, 1.5)


BANG = (0.05, 0.19)      # The bang gives way to the echo between these moments.


def fire(g, i):
    x = whole(g, i)
    return (x * shares(len(x), *BANG))[:seconds(BANG[1] + LEAD)]


def tail_open(g, i):
    """The rest of the same shot, and what a small square with walls around it answers on top."""
    x = whole(g, i)
    n = len(x)
    out = x * (1 - shares(n, *BANG))
    bang = x[:seconds(0.09)] * shares(seconds(0.09), 0.02, 0.085)
    for side, walls in enumerate((((0.041, 0.26), (0.083, 0.17), (0.139, 0.10)), ((0.052, 0.23), (0.097, 0.16), (0.171, 0.09)))):
        for k, (at, level) in enumerate(walls):
            back = dsp.lowpass(bang[:, side], 4200 - 1100 * k, 1) * level
            out[seconds(at):seconds(at) + len(back), side] += back
    return out


ROLLS = (0.625, 6.873, 10.748, 15.320)      # Where the shots begin in the recording of open country below.


@remembered
def country(k):
    """How open country answers a shot: no wall anywhere near, only woods and hills far away, for two seconds. The bang itself is left out.

    It was a pistol, so it is played slower, as deep as a rifle. The treble is gone first, as it is over snow."""
    x = take("freesound", "377789.flac", mono=False)[seconds(ROLLS[k % len(ROLLS)]):][:seconds(3.1)]
    x = dsp.highpass(dsp.varispeed(x / peak(x), 0.80), 55)
    t = np.arange(len(x)) / SR
    return x * (np.clip((t - 0.05) / 0.12, 0, 1) * np.clip((3.6 - t) / 1.8, 0, 1) ** 1.5)[:, None]


def tail_snow(g, i):
    """The rest of the same shot over a snowfield. Snow takes the treble away and there is no wall close by. What rolls on is the land around.

    The first try had this roll cut down to almost nothing, and the shot sounded like a cap going off. A snowfield between mountains
    is not silent: the slopes and the ice cliffs give the bang back, softly and spread out, never as a second bang."""
    x = whole(g, i)
    roll = country(i)
    n, m = len(x), len(roll)
    soft = GUNS[g].get("silenced")
    out = np.zeros((m, 2))
    out[:min(n, m)] = (dsp.shelf(x, 3200, -4, high=True) * (1 - shares(n, *BANG)) * shares(n, 0.35, 1.3))[:m]
    level = db(-13 if soft else 0) * GUNS[g].get("roll", 1.0)
    out += roll * 0.36 * level
    for side, (at, share) in enumerate(((0.33, 0.30), (0.52, 0.24))):       # The cliffs, first on one side and then on the other.
        a = seconds(at + 0.05 * (i % 3))
        swell = np.clip((np.arange(m - a) / SR - 0.08) / 0.30, 0, 1)      # Many faces of ice at many distances: it swells, it doesn't knock.
        late = dsp.lowpass(country(i + 1 + side), 1900, 1)[:m - a, side] * swell * share * level * 1.2
        out[a:, side] += late
        out[a:, 1 - side] += late * 0.45
    return dsp.lowpass(out, 5000, 1) if soft else out


@remembered
def answer():
    """What a room does to a sound. A shot is so short that a recording of one in a room is that room's echo.

    Two shots in the same building, one for each ear. The colour of that gun is taken out, so ours keeps its own."""
    x = take("freesound", "388051.flac")
    sides = []
    for k in bangs(dsp.highpass(x, 100)):
        y = dsp.highpass(x[k:k + seconds(1.1)], 110)
        spectrum = np.fft.rfft(y, 2 * len(y))
        f = np.fft.rfftfreq(2 * len(y), 1 / SR)
        # Its loudness in broad bands, to divide by.
        bands = np.geomspace(90, 16000, 30)
        level = [np.sqrt((np.abs(spectrum[(f > b / 1.25) & (f < b * 1.25)]) ** 2).mean()) for b in bands]
        spectrum *= np.exp(-np.interp(np.log(np.maximum(f, 1)), np.log(bands), np.log(level)))
        y = np.fft.irfft(spectrum)[:len(y)] * np.clip(np.arange(len(y)) / 40, 0, 1)
        sides.append(y)
    t = np.arange(len(sides[0])) / SR
    both = np.stack([sides[0], sides[1] * np.exp(-3.6 * t)], 1)       # The second was made with a door open, and rings on.
    return both / np.sqrt((both ** 2).sum(0))


def tail_inside(g, i):
    d = GUNS[g]
    bang = whole(g, i)[:seconds(0.05)] * shares(seconds(0.05), 0.008, 0.045)
    x = dsp.through(bang, answer())
    x = push(x, 5, 3, 0.08)
    return dsp.highpass(x, 60) if not d.get("silenced") else dsp.lowpass(x, 5000, 1)


def distant(g, i):
    """Across the map the snap is gone. The air and the houses let the low part through, and the echo has caught up."""
    x = push(dsp.lowpass(whole(g, i), 1500, 1), 8, 3, 0.09)
    t = np.arange(len(x)) / SR
    return dsp.lowpass(x, 3200, 1) * np.clip(t / 0.004, 0, 1)[:, None]


for _g, _d in GUNS.items():
    _is = dict(group=_g, bus="weapons")
    sound(f"weapons/{_g}/fire", f"{_d['name']}, shot", variants=6, loud=_d["loud"], near=4, far=_d["far"], pitch=0.015, priority=9, **_is)(lambda rng, i, g=_g: fire(g, i))
    sound(f"weapons/{_g}/tail-open", f"{_d['name']}, outdoor echo", variants=4, loud=_d["loud"] - 5, near=6, far=_d["far"], pitch=0.02, priority=6, **_is)(lambda rng, i, g=_g: tail_open(g, i))
    sound(f"weapons/{_g}/tail-snow", f"{_d['name']}, echo over a snowfield", variants=4, loud=_d["loud"] - 5, near=6, far=_d["far"] * 1.2, pitch=0.02, priority=6, **_is)(lambda rng, i, g=_g: tail_snow(g, i))
    sound(f"weapons/{_g}/tail-inside", f"{_d['name']}, indoor echo", variants=4, loud=_d["loud"] - 4, near=5, far=_d["far"] * 0.7, pitch=0.02, priority=6, **_is)(lambda rng, i, g=_g: tail_inside(g, i))
    sound(f"weapons/{_g}/distant", f"{_d['name']}, from across the map", variants=4, loud=_d["loud"] - 5, near=20, far=_d["far"] * 1.3, pitch=0.02, priority=7, **_is)(lambda rng, i, g=_g: distant(g, i))
