"""What hands do with a weapon: magazines, bolts, slides, pumps and triggers.

Every one is cut from a recording of a real weapon in somebody's hands, made with the microphone right next to it.
Most are the very same weapon: a real AK-47, an AR-15, which has the bolt, magazine and catches of the M4A1-S, and a copy
of the Remington 870. The MP5's come from another 9 mm submachine gun, and the Desert Eagle's from a .45 pistol.

Each move has one moment that matters: the magazine catches, the bolt hits home. It is written down here for every
recording, and `lead` tells the game how long after the start it comes. So the click falls exactly where the hand is.
"""
from kit import dsp
from kit.bank import sound
from kit.dsp import db, fade, peak, place, seconds
from kit.sources import foley, take

AK, AR, SWEDISH, DALY, COLT, WALTHER, NOVA = "AK-47/C_", "AR-15/D_", "Carl Gustav M45:Swedish K/G_", "Charles Daly/H_", "1911/A_", "Walther PPQ/X_", "Nova/O_"

# Which recording, then in seconds: where the move begins, where it lands, and where it is over.
MOVES = {
    "ak-47": {
        "magazine-release": [(AK + "11", 0.230, 0.300, 0.415)],
        "magazine-out": [(AK + "11", 0.415, 0.465, 0.640)],
        "magazine-hook": [(AK + "10", 0.195, 0.222, 0.300)],       # The front lip of the magazine finds its catch.
        "magazine-in": [(AK + "10", 0.300, 0.308, 0.480)],
        "bolt-back": [(AK + "0", 0.285, 0.460, 0.610), (AK + "0", 1.230, 1.380, 1.550), (AK + "12", 0.200, 0.370, 0.490), (AK + "12", 0.870, 1.057, 1.220)],
        "bolt-home": [(AK + "1", 0.250, 0.355, 0.540), (AK + "1", 0.850, 0.957, 1.140), (AK + "13", 0.130, 0.216, 0.430)],
        "dry": [(AK + "7", 0.325, 0.339, 0.500)],
        "switch": [(AK + "3", 0.355, 0.366, 0.470), (AK + "3", 1.180, 1.189, 1.290)],
    },
    "m4a1-s": {
        "magazine-release": [(AR + "3", 1.440, 1.461, 1.545), (AR + "3", 5.705, 5.745, 5.805), (AR + "5", 1.190, 1.232, 1.310)],
        "magazine-out": [(AR + "3", 1.545, 1.620, 1.750), (AR + "3", 5.805, 5.928, 6.030)],
        "magazine-hook": [(AR + "4", 0.945, 0.955, 1.050), (AR + "2", 7.805, 7.828, 7.885)],
        "magazine-in": [(AR + "2", 7.945, 8.083, 8.270), (AR + "2", 1.910, 2.053, 2.200), (AR + "4", 1.215, 1.287, 1.480)],
        "magazine-tug": [(AR + "5", 1.635, 1.665, 1.770)],
        "bolt-back": [(AR + "6", 0.470, 0.596, 0.860), (AR + "9", 0.415, 0.563, 0.800)],
        "bolt-release": [(AR + "12", 0.283, 0.288, 0.306), (AR + "13", 0.338, 0.343, 0.356)],
        "bolt-home": [(AR + "12", 0.306, 0.330, 0.470), (AR + "13", 0.356, 0.389, 0.520), (AR + "11", 0.400, 0.432, 0.560)],
        "dry": [(AR + "16", 0.365, 0.379, 0.470)],
        "switch": [(AR + "19", 0.315, 0.330, 0.420)],
    },
    "mp5": {
        "magazine-release": [(SWEDISH + "9", 0.440, 0.468, 0.495)],
        "magazine-out": [(SWEDISH + "9", 0.490, 0.517, 0.600)],
        "magazine-hook": [(SWEDISH + "8", 0.360, 0.377, 0.440), (SWEDISH + "8", 1.705, 1.749, 1.830)],
        "magazine-in": [(SWEDISH + "8", 0.495, 0.523, 0.650), (SWEDISH + "8", 1.865, 1.892, 2.020)],
        "magazine-tug": [(SWEDISH + "9", 0.250, 0.262, 0.300)],
        "bolt-back": [(SWEDISH + "2", 0.660, 0.941, 1.070), (SWEDISH + "2", 4.720, 4.943, 5.110)],
        "bolt-lock": [(SWEDISH + "2", 1.070, 1.157, 1.320), (SWEDISH + "2", 5.130, 5.180, 5.340)],
        "bolt-slap": [(SWEDISH + "4", 0.995, 1.006, 1.060), (SWEDISH + "5", 0.555, 0.566, 0.610)],
        "bolt-home": [(SWEDISH + "3", 0.690, 0.717, 0.930), (SWEDISH + "3", 2.380, 2.408, 2.610)],
        "dry": [(WALTHER + "18", 0.560, 0.592, 0.700)],
        "switch": [(SWEDISH + "4", 1.070, 1.084, 1.200)],
    },
    "remington-870": {
        "pump-back": [(DALY + "2", 0.855, 1.012, 1.150), (DALY + "0", 1.300, 1.470, 1.620), (DALY + "6", 1.200, 1.351, 1.470)],
        "pump-home": [(DALY + "2", 1.153, 1.304, 1.430), (DALY + "1", 1.055, 1.169, 1.310), (DALY + "6", 1.475, 1.633, 1.760), (DALY + "5", 1.175, 1.286, 1.390)],
        "shell-port": [(DALY + "3", 3.385, 3.398, 3.460), (DALY + "3", 7.235, 7.251, 7.310), (DALY + "3", 0.900, 0.918, 0.970)],     # It finds the opening under the gun.
        "shell-in": [(DALY + "3", 3.505, 3.643, 3.720), (DALY + "3", 7.410, 7.568, 7.640), (DALY + "3", 1.090, 1.216, 1.290)],
        "shell-chamber": [(DALY + "7", 1.170, 1.290, 1.440), (NOVA + "7", 0.175, 0.222, 0.390)],                                   # Dropped into the open side.
        "dry": [(DALY + "8", 1.005, 1.015, 1.110)],
        "switch": [(DALY + "11", 0.390, 0.402, 0.480), (DALY + "11", 1.635, 1.648, 1.720)],
    },
    "desert-eagle": {
        "magazine-release": [(COLT + "3", 1.145, 1.154, 1.245), (COLT + "5", 0.195, 0.206, 0.300)],
        "magazine-out": [(COLT + "3", 1.245, 1.398, 1.470), (COLT + "5", 0.360, 0.435, 0.520)],
        "magazine-hook": [(COLT + "2", 0.890, 0.909, 0.955), (COLT + "4", 2.948, 2.960, 2.976)],
        "magazine-in": [(COLT + "4", 0.912, 0.934, 1.040), (COLT + "4", 2.976, 2.993, 3.100), (COLT + "2", 0.960, 0.977, 1.050)],
        "slide-back": [(COLT + "6", 0.585, 0.685, 0.800), (COLT + "6", 1.960, 2.094, 2.190), (COLT + "8", 0.395, 0.523, 0.650)],
        "slide-home": [(COLT + "15", 0.958, 0.987, 1.150), (COLT + "17", 0.895, 0.912, 1.080), (COLT + "18", 0.662, 0.679, 0.840)],
        "dry": [(COLT + "19", 0.692, 0.701, 0.840)],
        "switch": [(COLT + "30", 0.640, 0.671, 0.780)],
    },
}
# A heavier gun than the one that was recorded sounds a little lower, a lighter one a little higher.
SIZE = {"mp5": 1.10, "desert-eagle": 0.90}
TITLES = {
    "magazine-release": "magazine catch", "magazine-out": "magazine out", "magazine-hook": "magazine finds its place", "magazine-in": "magazine seats",
    "magazine-tug": "magazine tugged", "bolt-back": "bolt pulled back", "bolt-lock": "bolt locked back", "bolt-slap": "handle slapped down",
    "bolt-release": "bolt catch hit", "bolt-home": "bolt slams home", "slide-back": "slide back", "slide-home": "slide home", "pump-back": "pump back",
    "pump-home": "pump home", "shell-port": "shell at the opening", "shell-in": "shell pushed in", "shell-chamber": "shell dropped into the chamber", "dry": "empty click"}
QUIET = {"dry": -23, "magazine-release": -23, "magazine-hook": -23, "magazine-tug": -26, "magazine-out": -21, "shell-port": -25, "shell-in": -21, "shell-chamber": -21}
THRICE = ("pump-back", "pump-home", "shell-in")      # Heard so often that two variants would be noticed.


def moment(g, move, i):
    """One move, and when it lands. What was recorded only once is played a touch slower or faster the second time."""
    takes = MOVES[g][move]
    name, begin, lands, end = takes[i % len(takes)]
    speed = SIZE.get(g, 1) * (1, 0.96, 1.05)[i // len(takes) % 3]
    x = dsp.highpass(take("masters", f"{name}.wav"), 70)
    x = dsp.varispeed(fade(x[seconds(begin):seconds(end)], 0.004, min(0.05, (end - lands) / 2)), speed)
    # The scrape before the click and the ring after it are far quieter than the click itself, so they are brought up.
    x = dsp.lift(x / peak(x), -40, 0.22, 0.02)
    x, lands = dsp.drive(dsp.limit(x / peak(x) * db(7), 0, 0.0004, 0.02), db(3)), (lands - begin) / speed
    if move in ("bolt-slap", "bolt-release"):                     # The hand that hits it.
        x = place(0.12, (0, x, 0.8), (lands - 0.004, palm(i), 0.8))
    return x, lands


def palm(i):
    """A gloved hand that lands on something hard."""
    x = dsp.lowpass(dsp.highpass(foley(f"impact-sounds/impactPunch_medium_00{i % 5}"), 160), 3800)
    x = x[max(dsp.onset(x) - 40, 0):][:seconds(0.09)]
    return fade(x / peak(x), 0.0004, 0.05)


def cloth(i, s=0.4):
    """A sleeve that moves."""
    x = dsp.highpass(foley(f"rpg-audio/cloth{1 + i % 4}"), 180)[:seconds(s)]
    return fade(x / peak(x), 0.02, 0.1)


def drawn(g, i):
    """Up to the shoulder: a sleeve, hands closing around the weapon, and its loose parts."""
    x, at = moment(g, "switch", i)
    first = "pump-home" if g == "remington-870" else "magazine-in"
    settle, lands = moment(g, first, i)
    return place(0.62, (0, cloth(i), 0.35), (0.10, dsp.highpass(foley(f"rpg-audio/beltHandle{1 + i % 2}"), 200), 0.20), (0.30 - lands, dsp.lowpass(settle, 6000, 1), 0.55),
                 (0.34, cloth(i + 1, 0.25), 0.25), (0.42 - at, x, 0.50))


for _g, _name in (("mp5", "MP5"), ("m4a1-s", "M4A1-S"), ("ak-47", "AK-47"), ("remington-870", "Remington 870"), ("desert-eagle", "Desert Eagle")):
    for _m, _takes in MOVES[_g].items():
        if _m == "switch":                       # Only heard as part of other sounds.
            continue
        _n = max(3 if _m in THRICE else 2, len(_takes))
        sound(f"weapons/{_g}/{_m}", f"{_name}: {TITLES[_m]}", group=_g, variants=_n, bus="weapons", loud=QUIET.get(_m, -19), near=1.2, far=16, pitch=0.015, priority=6,
              window=0.05, lead=True)(lambda rng, i, g=_g, m=_m: moment(g, m, i))
    sound(f"weapons/{_g}/draw", f"{_name}: drawn", group=_g, variants=2, bus="weapons", loud=-23, near=1.2, far=16, pitch=0.02, priority=6, window=0.05)(lambda rng, i, g=_g: drawn(g, i))


# The hands themselves, the same for every weapon.
@sound("weapons/pouch", "A magazine out of its pouch", group="shared", variants=3, bus="weapons", loud=-26, near=1, far=9, pitch=0.03, priority=4)
def _(rng, i):
    flap = dsp.highpass(foley(f"rpg-audio/{('clothBelt', 'clothBelt2', 'handleSmallLeather')[i]}"), 200)
    return place(0.4, (0, cloth(i + 2, 0.3), 0.6), (0.03, flap / peak(flap), 0.6))


@sound("weapons/grab", "A hand back on the grip", group="shared", variants=3, bus="weapons", loud=-26, near=1, far=9, pitch=0.03, priority=4, lead=True)
def _(rng, i):
    leather = dsp.highpass(foley(f"rpg-audio/handleSmallLeather{'' if i % 2 else '2'}"), 150)
    return place(0.3, (0, cloth(i + 1, 0.15), 0.25), (0.02, palm(i + 1), 0.7), (0.025, leather / peak(leather), 0.4)), 0.022


@sound("weapons/shoulder", "A weapon back into the shoulder", group="shared", variants=3, bus="weapons", loud=-27, near=1, far=9, pitch=0.03, priority=4)
def _(rng, i):
    pad = dsp.lowpass(foley(f"rpg-audio/{('dropLeather', 'handleSmallLeather2', 'dropLeather')[i]}"), 1800)
    return place(0.4, (0, cloth(i, 0.3), 0.5), (0.05, pad / peak(pad), 0.6))


# An empty magazine on the ground: a thin steel box that lands on a corner, tips over and lies still.
BOX = [("Metal Thunk 1", "Plastic Clatter 1"), ("Metal Thunk 2", "Plastic Clatter 2"), ("Metal Thunk 3", "Plastic Clatter 4")]


def fallen(rng, i, soft):
    box, parts = [take("fabric", f"BB_Retail Therapy Sample Pack/{name}.wav") for name in BOX[i]], []
    box = [dsp.highpass(x[max(dsp.onset(x, 0.2) - 60, 0):], 180) for x in box]
    metal, body = (fade(x[:seconds(0.22)] / peak(x), 0.0004, 0.1) for x in box)
    for at, level in ((0, 1), (0.085 * rng.uniform(0.85, 1.2), 0.5), (0.19 * rng.uniform(0.9, 1.1), 0.22)):
        speed = rng.uniform(1.15, 1.35)
        parts += [(at, dsp.varispeed(metal, speed), 0.7 * level), (at, dsp.varispeed(body, speed), 0.6 * level)]
    x = place(0.5, *parts)
    thud = dsp.lowpass(foley(f"impact-sounds/impactSoft_medium_00{i}"), 1500)
    return x if not soft else place(0.5, (0, dsp.lowpass(x, 1800, 1), 0.4), (0, thud / peak(thud), 0.7))


for _s, _on in (("hard", "a hard floor"), ("soft", "a rug")):
    sound(f"weapons/magazine-falls-{_s}", f"An empty magazine falls on {_on}", group="shared", variants=3, bus="weapons", loud=-23 if _s == "hard" else -28, near=1.2, far=14, pitch=0.05,
          priority=4, window=0.05)(lambda rng, i, s=_s: fallen(rng, i, s == "soft"))


@sound("weapons/turn-over", "Turning a weapon in the light", group="shared", variants=3, bus="weapons", loud=-28, near=1, far=8, pitch=0.04)
def _(rng, i):
    # The small touches before somebody works the bolt.
    name, begin, end = ((DALY + "3", 0.635, 0.760), (DALY + "3", 3.090, 3.230), (DALY + "3", 7.025, 7.140))[i]
    touch = fade(dsp.highpass(take("masters", f"{name}.wav"), 90)[seconds(begin):seconds(end)], 0.003, 0.02)
    leather = foley(f"rpg-audio/handleSmallLeather{'' if i % 2 else '2'}")
    return place(0.6, (0, cloth(i), 0.6), (0.14, touch / peak(touch), 0.45), (0.25, leather / peak(leather), 0.35))
