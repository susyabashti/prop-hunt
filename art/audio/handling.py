"""What hands do with a weapon: magazines, bolts, slides, pumps and triggers.

Every one is cut from a recording of a real weapon in somebody's hands, made with the microphone right next to it.
Most are the very same weapon: a real AK-47, an AR-15, which is what the M4A1-S and the Radian Model 1 are, and a copy
of the Remington 870. The MP5's come from another 9 mm submachine gun, the Desert Eagle's from a .45 pistol,
and the Glock-18's from a Walther PPQ, which is built much like it. The lever for single shots or full auto is a Bersa's
safety for the Glock-18, which also sits on the slide of a small pistol, and a real AR-15's for the Radian Model 1.

Each move has one moment that matters: the magazine catches, the bolt hits home. It is written down here for every
recording, and `lead` tells the game how long after the start it comes. So the click falls exactly where the hand is.
"""
import numpy as np

from kit import dsp
from kit.bank import sound
from kit.dsp import db, fade, peak, place, seconds
from kit.sources import foley, take
from struck import CLODS, TREADS, cut

AK, AR, SWEDISH, DALY, COLT, WALTHER, NOVA = "AK-47/C_", "AR-15/D_", "Carl Gustav M45:Swedish K/G_", "Charles Daly/H_", "1911/A_", "Walther PPQ/X_", "Nova/O_"
BERSA = "Bersa/F_"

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
        # The show inspection: the catch of the cover, then cover, recoil spring and bolt carrier out and back in.
        "catch": [(AK + "8", 0.255, 0.261, 0.360), (AK + "9", 0.345, 0.354, 0.450), (AK + "9", 0.550, 0.557, 0.650)],
        "cover-off": [(AK + "14", 0.235, 0.374, 0.450), (AK + "2", 0.270, 0.403, 0.475)],
        "spring-out": [(AK + "14", 0.495, 0.567, 0.660), (AK + "2", 0.480, 0.559, 0.660)],
        "carrier-out": [(AK + "14", 1.110, 1.305, 1.420), (AK + "2", 1.105, 1.216, 1.380)],
        "carrier-in": [(AK + "14", 1.440, 1.514, 1.700), (AK + "2", 1.420, 1.492, 1.680)],
        "spring-in": [(AK + "6", 0.355, 0.365, 0.480), (AK + "5", 0.760, 0.815, 0.920)],
        "cover-on": [(AK + "7", 0.320, 0.339, 0.520), (AK + "5", 0.095, 0.107, 0.260)],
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
        # The show inspection. Pins and hinges are heard as another part of the same rifle that slides in aluminium and clicks: its stock.
        "pin-out": [(AR + "18", 3.420, 3.507, 3.640), (AR + "17", 0.560, 0.648, 0.800)],
        "pin-in": [(AR + "18", 0.360, 0.503, 0.660), (AR + "17", 10.560, 10.655, 10.800)],
        "hinge-open": [(AR + "17", 2.150, 2.285, 2.460), (AR + "18", 1.710, 1.852, 2.020)],
        "hinge-shut": [(AR + "17", 12.640, 12.775, 12.960), (AR + "17", 11.640, 11.765, 11.950)],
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
        # The show inspection. The pin and the stock are heard as the stock of the recorded AR-15, which slides and clicks;
        # the bolt group as the bolt of the Swedish K, and its spring as the one of the AK-47.
        "pin-out": [(AR + "18", 3.420, 3.507, 3.640), (AR + "17", 0.560, 0.648, 0.800)],
        "pin-in": [(AR + "18", 0.360, 0.503, 0.660), (AR + "17", 10.560, 10.655, 10.800)],
        "stock-off": [(AR + "17", 2.150, 2.285, 2.460), (AR + "18", 1.710, 1.852, 2.020)],
        "stock-on": [(AR + "17", 12.640, 12.775, 12.960), (AR + "17", 11.640, 11.765, 11.950)],
        "carrier-out": [(SWEDISH + "2", 0.660, 0.941, 1.070), (SWEDISH + "2", 4.720, 4.943, 5.110)],
        "spring-out": [(AK + "14", 0.495, 0.567, 0.660), (AK + "2", 0.480, 0.559, 0.660)],
        "carrier-in": [(SWEDISH + "3", 0.690, 0.717, 0.930), (SWEDISH + "3", 2.380, 2.408, 2.610)],
    },
    "remington-870": {
        "pump-back": [(DALY + "2", 0.855, 1.012, 1.150), (DALY + "0", 1.300, 1.470, 1.620), (DALY + "6", 1.200, 1.351, 1.470)],
        "pump-home": [(DALY + "2", 1.153, 1.304, 1.430), (DALY + "1", 1.055, 1.169, 1.310), (DALY + "6", 1.475, 1.633, 1.760), (DALY + "5", 1.175, 1.286, 1.390)],
        "shell-port": [(DALY + "3", 3.385, 3.398, 3.460), (DALY + "3", 7.235, 7.251, 7.310), (DALY + "3", 0.900, 0.918, 0.970)],     # It finds the opening under the gun.
        "shell-in": [(DALY + "3", 3.505, 3.643, 3.720), (DALY + "3", 7.410, 7.568, 7.640), (DALY + "3", 1.090, 1.216, 1.290)],
        "shell-chamber": [(DALY + "7", 1.170, 1.290, 1.440), (NOVA + "7", 0.175, 0.222, 0.390)],                                   # Dropped into the open side.
        "dry": [(DALY + "8", 1.005, 1.015, 1.110)],
        "switch": [(DALY + "11", 0.390, 0.402, 0.480), (DALY + "11", 1.635, 1.648, 1.720)],
        # The show inspection. The cap clicks over its spring like the safety of the recorded gun; the barrel comes out and goes
        # back as the stock of the AR-15 slides; the fore-end with the bolt is the recorded pump itself.
        "cap-off": [(DALY + "11", 0.390, 0.402, 0.480), (DALY + "11", 1.635, 1.648, 1.720)],
        "cap-on": [(DALY + "11", 1.635, 1.648, 1.720), (DALY + "11", 0.390, 0.402, 0.480)],
        "barrel-off": [(AR + "18", 1.710, 1.852, 2.020), (AR + "17", 2.150, 2.285, 2.460)],
        "barrel-on": [(AR + "17", 11.640, 11.765, 11.950), (AR + "17", 12.640, 12.775, 12.960)],
        "latch": [(DALY + "8", 1.005, 1.015, 1.110), (DALY + "11", 0.390, 0.402, 0.480)],
        "action-off": [(DALY + "0", 1.300, 1.470, 1.620), (DALY + "6", 1.200, 1.351, 1.470)],
        "action-on": [(DALY + "5", 1.175, 1.286, 1.390), (DALY + "2", 1.153, 1.304, 1.430)],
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
        # The show inspection. The lock turns with the click of the recorded AR-15's pin; the barrel and the slide, the
        # two heavy pieces of steel, come off and go on as its stock does and as the bolt of the Swedish K.
        "lock-turn": [(AR + "17", 10.560, 10.655, 10.800), (AR + "18", 3.420, 3.507, 3.640)],
        "barrel-off": [(AR + "18", 1.710, 1.852, 2.020), (AR + "17", 2.150, 2.285, 2.460)],
        "barrel-on": [(AR + "17", 11.640, 11.765, 11.950), (AR + "17", 12.640, 12.775, 12.960)],
        "slide-off": [(SWEDISH + "2", 4.720, 4.943, 5.110), (SWEDISH + "2", 0.660, 0.941, 1.070)],
        "slide-on": [(SWEDISH + "3", 2.380, 2.408, 2.610), (SWEDISH + "3", 0.690, 0.717, 0.930)],
    },
    "glock-18": {
        "magazine-release": [(WALTHER + "3", 0.770, 0.823, 0.880), (WALTHER + "5", 1.335, 1.368, 1.400)],
        "magazine-out": [(WALTHER + "3", 0.950, 1.062, 1.110), (WALTHER + "5", 1.488, 1.585, 1.640)],
        "magazine-hook": [(WALTHER + "2", 0.640, 0.729, 0.750), (WALTHER + "4", 0.845, 0.897, 0.918)],
        "magazine-in": [(WALTHER + "2", 0.750, 0.763, 0.890), (WALTHER + "4", 0.918, 0.957, 1.015)],
        "slide-back": [(WALTHER + "6", 0.770, 0.897, 1.000), (WALTHER + "7", 1.062, 1.158, 1.270), (WALTHER + "8", 0.845, 0.942, 1.030)],
        "slide-home": [(WALTHER + "15", 0.655, 0.682, 0.800), (WALTHER + "16", 0.897, 0.922, 1.040), (WALTHER + "17", 1.145, 1.175, 1.290)],
        "dry": [(WALTHER + "18", 0.560, 0.592, 0.700), (WALTHER + "19", 0.822, 0.835, 0.940)],
        "switch": [(WALTHER + "16", 0.896, 0.904, 0.914), (WALTHER + "15", 0.654, 0.661, 0.673)],                               # The catch that lets the slide go.
        "selector": [(BERSA + "22", 0.800, 0.833, 0.950)],
        # The show inspection. The tabs of the slide lock click like the pins of the recorded AR-15, and the slide comes off
        # and goes on as the bolt of the Swedish K does.
        "lock-down": [(AR + "17", 10.560, 10.655, 10.800), (AR + "18", 3.420, 3.507, 3.640)],
        "lock-up": [(AR + "18", 0.360, 0.503, 0.660), (AR + "17", 10.560, 10.655, 10.800)],
        "slide-off": [(SWEDISH + "2", 4.720, 4.943, 5.110), (SWEDISH + "2", 0.660, 0.941, 1.070)],
        "slide-on": [(SWEDISH + "3", 2.380, 2.408, 2.610), (SWEDISH + "3", 0.690, 0.717, 0.930)],
    },
    "radian-model-1": {
        "selector": [(AR + "19", 0.306, 0.328, 0.440), (AR + "20", 0.350, 0.370, 0.480), (AR + "19", 1.078, 1.097, 1.210)],
    },
}
# The same rifle in other clothes, so the same AR-15, but with its bolt let go in other recordings of it.
MOVES["radian-model-1"] = {
    **MOVES["m4a1-s"],
    "bolt-back": [(AR + "14", 0.440, 0.561, 0.680), (AR + "15", 0.235, 0.321, 0.420)],
    "bolt-home": [(AR + "7", 0.362, 0.383, 0.520), (AR + "13", 1.215, 1.244, 1.380), (AR + "15", 0.498, 0.521, 0.660)],
    "switch": [(AR + "20", 0.350, 0.370, 0.480)],
    "selector": [(AR + "19", 0.306, 0.328, 0.440), (AR + "20", 0.350, 0.370, 0.480), (AR + "19", 1.078, 1.097, 1.210)],
}
# A heavier gun than the one that was recorded sounds a little lower, a lighter one a little higher.
SIZE = {"mp5": 1.10, "desert-eagle": 0.90, "radian-model-1": 1.04}
# And so does a smaller or a bigger part than the one that was recorded.
PART = {"pin-out": 1.35, "pin-in": 1.35, "hinge-open": 0.86, "hinge-shut": 0.86, "cover-off": 1.15, "spring-out": 1.2, "spring-in": 1.2,
        "carrier-out": 0.9, "carrier-in": 0.9, "lock-down": 1.35, "lock-up": 1.35}
TITLES = {
    "magazine-release": "magazine catch", "magazine-out": "magazine out", "magazine-hook": "magazine finds its place", "magazine-in": "magazine seats",
    "magazine-tug": "magazine tugged", "bolt-back": "bolt pulled back", "bolt-lock": "bolt locked back", "bolt-slap": "handle slapped down",
    "bolt-release": "bolt catch hit", "bolt-home": "bolt slams home", "slide-back": "slide back", "slide-home": "slide home", "pump-back": "pump back",
    "pump-home": "pump home", "shell-port": "shell at the opening", "shell-in": "shell pushed in", "shell-chamber": "shell dropped into the chamber", "dry": "empty click",
    "selector": "lever for single shots or full auto",
    "pin-out": "pin drawn out", "pin-in": "pin pushed home", "hinge-open": "swung open", "hinge-shut": "snapped shut",
    "catch": "cover catch pushed", "cover-off": "cover torn off", "cover-on": "cover slapped on", "spring-out": "recoil spring pulled out",
    "spring-in": "recoil spring pushed in", "carrier-out": "bolt carrier torn out", "carrier-in": "bolt carrier rammed home",
    "cap-off": "magazine cap spun off", "cap-on": "magazine cap spun on", "barrel-off": "barrel taken off", "barrel-on": "barrel put on",
    "latch": "shell latch pressed", "action-off": "fore-end and bolt ripped off", "action-on": "fore-end and bolt run back on",
    "stock-off": "stock ripped off", "stock-on": "stock driven home",
    "lock-turn": "barrel lock swung", "slide-off": "slide drawn off", "slide-on": "slide run back on",
    "lock-down": "slide lock pulled down", "lock-up": "slide lock snaps up"}
QUIET = {"dry": -23, "catch": -20, "spring-out": -19, "spring-in": -19, "magazine-release": -23, "magazine-hook": -23, "magazine-tug": -26, "magazine-out": -21, "shell-port": -25, "shell-in": -21, "shell-chamber": -21, "selector": -21}
# The bolt or slide that slams shut ends every reload, so it is the loudest thing in it.
SHUTS = {("m4a1-s", "bolt-home"), ("m4a1-s", "hinge-shut"), ("radian-model-1", "bolt-home"), ("mp5", "bolt-home"), ("ak-47", "bolt-home"), ("desert-eagle", "slide-home"), ("glock-18", "slide-home")}
OPENS = {("m4a1-s", "bolt-back"), ("radian-model-1", "bolt-back"), ("mp5", "bolt-back"), ("ak-47", "bolt-back"), ("desert-eagle", "slide-back"), ("glock-18", "slide-back")}
# Let go from locked back, the bolt or slide runs home on its rails. For every variant: a recording of that steel sliding,
# where it begins, how fast it is played, and which hand lets it go.
RUNS = {
    "m4a1-s": ("bolt-run", "bolt catch hit, the bolt runs home", "bolt-release", "bolt-home", [(AR + "10", 0.232, 1.0), (AR + "10", 0.203, 1.07), (AR + "10", 0.216, 0.94)]),
    "mp5": ("bolt-run", "handle slapped down, the bolt runs home", "bolt-slap", "bolt-home", [(SWEDISH + "2", 0.625, 1.05), (SWEDISH + "2", 0.610, 1.12), (SWEDISH + "2", 0.632, 1.0)]),
    "desert-eagle": ("slide-run", "slide catch pressed, the slide runs home", None, "slide-home", [(COLT + "7", 0.196, 0.90), (COLT + "8", 0.396, 0.90), (COLT + "7", 1.042, 0.86)]),
    "glock-18": ("slide-run", "slide catch pressed, the slide runs home", None, "slide-home", [(WALTHER + "21", 0.728, 0.90), (WALTHER + "21", 2.655, 0.90), (WALTHER + "23", 0.855, 0.85)]),
}
RUNS["radian-model-1"] = RUNS["m4a1-s"]
# In the show inspection nothing is placed either: a hand strikes the pin through, and the rifle is torn open.
STRUCK = {"pin-out": -16, "pin-in": -16, "hinge-open": -15, "latch": -18, "lock-turn": -16, "lock-down": -19, "lock-up": -18}
# Big parts torn out and rammed home: as heavy as a bolt that shuts, and the hand's own blow is a sound of its own.
TORN = {"cover-off": -16, "cover-on": -15, "carrier-out": -16, "carrier-in": -15, "stock-off": -16, "stock-on": -15, "barrel-off": -16, "barrel-on": -15,
        "slide-off": -16, "slide-on": -15, "action-off": -16, "action-on": -15}
SPUN = {"cap-off": -19, "cap-on": -19}           # A cap spun with three flicks of the wrist: a click for each.
RUN = 0.10                                          # From the click to the slam. A real one takes half of that, too short for an ear to follow.
THRICE = ("pump-back", "pump-home", "shell-in")      # Heard so often that two variants would be noticed.


def moment(g, move, i):
    """One move, and when it lands. What was recorded only once is played a touch slower or faster the second time."""
    takes = MOVES[g][move]
    name, begin, lands, end = takes[i % len(takes)]
    speed = SIZE.get(g, 1) * PART.get(move, 1) * (1, 0.96, 1.05)[i // len(takes) % 3]
    x = dsp.highpass(take("masters", f"{name}.wav"), 70)
    x = dsp.varispeed(fade(x[seconds(begin):seconds(end)], 0.004, min(0.05, (end - lands) / 2)), speed)
    # The scrape before the click and the ring after it are far quieter than the click itself, so they are brought up.
    x = dsp.lift(x / peak(x), -40, 0.22, 0.02)
    x, lands = dsp.drive(dsp.limit(x / peak(x) * db(7), 0, 0.0004, 0.02), db(3)), (lands - begin) / speed
    if move in ("bolt-slap", "bolt-release"):                     # The hand that hits it.
        x = place(0.12, (0, x, 0.8), (lands - 0.004, palm(i), 0.8))
    return x, lands


def shut(g, move, i):
    """Half a kilo of steel driven home by its spring. A microphone this close hears a click, and somebody with the weapon at
    the shoulder a slam: so the same recording lies below it, slower and dark, and the ring of the spring after it stays."""
    takes = MOVES[g][move]
    name, begin, lands, end = takes[i % len(takes)]
    speed = SIZE.get(g, 1) * PART.get(move, 1) * (1, 0.96, 1.05)[i // len(takes) % 3]
    whole = dsp.highpass(take("masters", f"{name}.wav"), 70)
    x = dsp.varispeed(fade(whole[seconds(begin):seconds(end + 0.20)], 0.004, 0.15), speed)
    x, at = x / peak(x), (lands - begin) / speed
    x = dsp.lift(x, -46, 0.34, 0.03)
    slow = 0.62 * speed
    weight = dsp.lowpass(dsp.varispeed(fade(whole[seconds(lands - 0.006):seconds(lands + 0.11)], 0.002, 0.06), slow), 750)
    x = place(len(x) / dsp.SR + 0.02, (0, x / peak(x), 1), (at - 0.006 / slow, weight / peak(weight), 0.85))
    return dsp.drive(dsp.limit(x / peak(x) * db(10), 0, 0.0004, 0.02), db(4)), at


def struck(g, move, i):
    """As heavy as a bolt that shuts, and for a pin the hand that rams it is heard with it."""
    x, at = shut(g, move, i)
    return (x if move == "hinge-open" else place(len(x) / dsp.SR + 0.05, (0, x, 0.8), (at - 0.006, palm(i), 1))), at


def spun(g, move, i):
    """Three clicks, one for every flick of the wrist, as long apart as the flicks are."""
    x, lands = moment(g, move, i)
    y, again = moment(g, move, i + 1)
    return place(0.34 + len(x) / dsp.SR + 0.08, (0, x, 0.8), (lands + 0.17 - again, y, 0.9), (0.34, x, 1.0)), lands


def run(g, i, caught=True):
    """The catch gives, the steel scrapes forward faster and faster, and slams shut. Lands on the catch, or, when a hand lets
    go of the handle and nothing clicks, on the slam."""
    _, _, catch, home, slides = RUNS[g]
    name, begin, speed = slides[i % len(slides)]
    scrape = dsp.highpass(take("masters", f"{name}.wav"), 150)[seconds(begin):seconds(begin + RUN * speed)]
    scrape = dsp.varispeed(scrape, speed)
    scrape = scrape / np.maximum(dsp.follow(scrape, 0.0005, 0.006), 1e-5) ** 0.9          # As loud all the way, before it gathers speed.
    scrape = fade(scrape, 0.006, 0.003) * db(np.linspace(-13, 0, len(scrape)))
    scrape = dsp.limit(scrape / np.sqrt(np.mean(scrape ** 2)) * db(-18 if home == "slide-home" else -20), -4, 0.0004, 0.01)
    slam, lands = shut(g, home, i)
    if not caught:
        return place(RUN + len(slam) / dsp.SR, (0, scrape, 1), (RUN - lands, slam, 1)), RUN
    click, gives = moment(g, catch, i) if catch else (dsp.varispeed(moment(g, "switch", i)[0], 1.1), moment(g, "switch", i)[1] / 1.1)
    at = 0.034
    return place(at + RUN + len(slam) / dsp.SR, (at - gives, click, 0.42), (at, scrape, 1), (at + RUN - lands, slam, 1)), at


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


for _g, _name in (("mp5", "MP5"), ("m4a1-s", "M4A1-S"), ("ak-47", "AK-47"), ("remington-870", "Remington 870"), ("desert-eagle", "Desert Eagle"), ("glock-18", "Glock-18"), ("radian-model-1", "Radian Model 1")):
    for _m, _takes in MOVES[_g].items():
        if _m in ("switch", "selector"):         # The first is only heard as part of other sounds, the second follows below.
            continue
        _n = max(3 if _m in THRICE or _m in STRUCK or _m in TORN or (_g, _m) in SHUTS else 2, len(_takes))
        _loud = -14 if (_g, _m) in SHUTS else -17 if (_g, _m) in OPENS else {**QUIET, **STRUCK, **TORN, **SPUN}.get(_m, -19)
        sound(f"weapons/{_g}/{_m}", f"{_name}: {TITLES[_m]}", group=_g, variants=_n, bus="weapons", loud=_loud, near=1.2, far=16, pitch=0.015, priority=6,
              window=0.05, lead=True)(lambda rng, i, g=_g, m=_m: run(g, i, False) if (g, m) == ("mp5", "bolt-home") else (spun if m in SPUN else shut if (g, m) in SHUTS or m in TORN else struck if m in STRUCK else moment)(g, m, i))
    if _g in RUNS:
        sound(f"weapons/{_g}/{RUNS[_g][0]}", f"{_name}: {RUNS[_g][1]}", group=_g, variants=3, bus="weapons", loud=-14, near=1.2, far=16, pitch=0.015, priority=6,
              window=0.05, lead=True)(lambda rng, i, g=_g: run(g, i))
    sound(f"weapons/{_g}/draw", f"{_name}: drawn", group=_g, variants=2, bus="weapons", loud=-23, near=1.2, far=16, pitch=0.02, priority=6, window=0.05)(lambda rng, i, g=_g: drawn(g, i))

for _g, _name in (("glock-18", "Glock-18"), ("radian-model-1", "Radian Model 1")):
    sound(f"weapons/{_g}/selector", f"{_name}: {TITLES['selector']}", group=_g, variants=3, bus="weapons", loud=QUIET["selector"], near=1.2, far=16, pitch=0.015, priority=6,
          window=0.05, lead=True)(lambda rng, i, g=_g: moment(g, "selector", i))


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


# --- In a hurry. Under fire nothing is placed any more: it is struck, and everything somebody wears moves with it. ---

def box(name, speed, lasts=0.12):
    """Two hollow metal things that meet."""
    x = take("fabric", f"BB_Retail Therapy Sample Pack/{name}.wav")
    x = dsp.highpass(x[max(dsp.onset(x, 0.2) - 60, 0):], 180)
    return dsp.varispeed(fade(x[:seconds(lasts * speed)] / peak(x), 0.0004, 0.05), speed)


@sound("weapons/ak-47/magazine-knock", "AK-47: a full magazine knocks the empty one out", group="ak-47", variants=3, bus="weapons", loud=-18, near=1.2, far=16, pitch=0.015, priority=6,
       window=0.05, lead=True)
def _(rng, i):
    """The full one strikes the catch and the back of the empty one. The catch gives, and the empty one is torn off its hook."""
    strike, lands = moment("ak-47", "magazine-in", i)
    catch, gives = moment("ak-47", "magazine-release", i)
    out, comes = moment("ak-47", "magazine-out", i)
    at = max(lands, gives, 0.03)
    return place(0.34, (at - lands, strike, 0.9), (at, box(f"Metal Thunk {1 + i}", rng.uniform(1.25, 1.4)), 0.55), (at + 0.012 - gives, catch, 0.5), (at + 0.050 - comes, out, 0.55)), at


@sound("weapons/glock-18/magazine-slam", "Glock-18: magazine slammed home", group="glock-18", variants=3, bus="weapons", loud=-17, near=1.2, far=16, pitch=0.015, priority=6,
       window=0.05, lead=True)
def _(rng, i):
    """Driven in with the heel of the hand: the same click as the calm one, with the weight of the whole pistol behind it."""
    slam, lands = shut("glock-18", "magazine-in", i)
    slam, lands = fade(slam[seconds(lands - 0.013):], 0.005, 0.01), 0.013                 # Its way in is heard before, in magazine-hook.
    return place(len(slam) / dsp.SR + 0.02, (0, slam, 1), (lands - 0.004, palm(i + 1), 0.5)), lands


@sound("weapons/slap", "A palm drives a magazine home", group="shared", variants=4, bus="weapons", loud=-22, near=1, far=12, pitch=0.03, priority=5, lead=True)
def _(rng, i):
    return place(0.16, (0.004, palm(i), 1), (0.004, box(f"Good Thunk {1 + i % 3}", rng.uniform(1.1, 1.3), 0.08), 0.35)), 0.005


@sound("weapons/hurry", "Sleeves and gear in a quick movement", group="shared", variants=4, bus="weapons", loud=-25, near=1, far=9, pitch=0.04, priority=4)
def _(rng, i):
    sleeve = dsp.highpass(take("fabric", f"BB_Retail Therapy Sample Pack/Course Fabric {1 + i}.wav"), 200)
    sleeve = sleeve[max(dsp.onset(sleeve, 0.2) - 200, 0):][:seconds(0.34)]
    gear = dsp.highpass(foley(f"rpg-audio/beltHandle{1 + i % 2}"), 300)[:seconds(0.3)]
    return place(0.36, (0, fade(sleeve / peak(sleeve), 0.015, 0.16), 0.8), (0.03, fade(gear / peak(gear), 0.004, 0.15), 0.4))


# An empty magazine on the ground: a thin steel box that lands on a corner, tips over and lies still.
BOX = [("Metal Thunk 1", "Plastic Clatter 1"), ("Metal Thunk 2", "Plastic Clatter 2"), ("Metal Thunk 3", "Plastic Clatter 4")]


def landed(rng, i, soft):
    """One touch of an old magazine with the ground. It is a real object in the game, so its bounces come one by one."""
    box = [take("fabric", f"BB_Retail Therapy Sample Pack/{name}.wav") for name in BOX[i]]
    box = [dsp.highpass(x[max(dsp.onset(x, 0.2) - 60, 0):], 180) for x in box]
    metal, body = (dsp.varispeed(fade(x[:seconds(0.22)] / peak(x), 0.0004, 0.1), rng.uniform(1.15, 1.35)) for x in box)
    x = place(0.26, (0, metal, 0.7), (0, body, 0.6))
    thud = dsp.lowpass(foley(f"impact-sounds/impactSoft_medium_00{i}"), 1500)
    return x if not soft else place(0.3, (0, dsp.lowpass(x, 1800, 1), 0.4), (0, thud / peak(thud), 0.7))


def sunk(rng, i):
    """A magazine that drops into snow stays where it lands: one soft crunch, and a little steel under it."""
    steel = dsp.highpass(take("fabric", f"BB_Retail Therapy Sample Pack/{BOX[i][0]}.wav"), 180)
    steel = dsp.lowpass(steel[max(dsp.onset(steel, 0.2) - 60, 0):][:seconds(0.09)], 2600)
    return place(0.35, (0, cut(CLODS, i + 1, 1.15), 1), (0, cut(TREADS, i, 1.25, lasts=0.16), 0.5), (0.002, fade(steel / peak(steel), 0.0004, 0.05), 0.22))


for _s, _on in (("hard", "a hard floor"), ("soft", "a rug"), ("snow", "snow")):
    sound(f"weapons/magazine-lands-{_s}", f"An old magazine lands on {_on}", group="shared", variants=3, bus="weapons", loud={"hard": -23, "snow": -27}.get(_s, -28), near=1.2, far=14, pitch=0.05,
          priority=4, window=0.05)(lambda rng, i, s=_s: landed(rng, i, s == "soft") if s != "snow" else sunk(rng, i))


@sound("weapons/turn-over", "Turning a weapon in the light", group="shared", variants=3, bus="weapons", loud=-28, near=1, far=8, pitch=0.04)
def _(rng, i):
    # The small touches before somebody works the bolt.
    name, begin, end = ((DALY + "3", 0.635, 0.760), (DALY + "3", 3.090, 3.230), (DALY + "3", 7.025, 7.140))[i]
    touch = fade(dsp.highpass(take("masters", f"{name}.wav"), 90)[seconds(begin):seconds(end)], 0.003, 0.02)
    leather = foley(f"rpg-audio/handleSmallLeather{'' if i % 2 else '2'}")
    return place(0.6, (0, cloth(i), 0.6), (0.14, touch / peak(touch), 0.45), (0.25, leather / peak(leather), 0.35))
