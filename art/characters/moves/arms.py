"""Hold, aim, fire, reload and swing. Clips made here move the body from the spine up; the legs come from gait.py and stand.py."""
import copy
import os
from types import SimpleNamespace

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, minimum_filter1d
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

import clasp
import clear
import gait
import joints
import slide
from body import FINGERS, FRONT, LEFT, SIDES, UP, carry, part_way, spin, turn, unit


def swing(D, d0, d):
    """Turn D a little further, the shortest way, so that the direction d0 of the model points to d."""
    a, b = unit(D @ d0), unit(d)
    ax = np.cross(a, b)
    s = np.linalg.norm(ax)
    return D if s < 1e-7 else turn(ax / s, np.degrees(np.arctan2(s, a @ b))) @ D


def grasp(body, s, h):
    """Turn a hand and its fingers like `h`, a hand of the first-person view, seen from the weapon. Returns the wrist and the turns."""
    at, bone = body.P0, lambda n: body.R0[n][:, 1]
    along0, across0 = at["middle_01_" + s] - at["hand_" + s], at["pinky_01_" + s] - at["index_01_" + s]
    H = carry(along0, across0, h["middle"][0][0] - h["wrist"], h["pinky"][0][0] - h["index"][0][0])
    D, got, want = {"hand_" + s: H}, [], []
    for f in FINGERS + ("thumb",):
        q, p = H, H @ (at[f"{f}_01_{s}"] - at["hand_" + s])
        for i in range(3):
            n = f"{f}_0{i + 1}_{s}"
            d0 = at[f"{f}_0{i + 2}_{s}"] - at[n] if i < 2 else bone(n)
            if f != "thumb" and i > 0:
                got.append(p), want.append(h[f][0][i])
            q = swing(q, d0, h[f][1][i])
            D[n] = q
            p = p + q @ d0
    # The hands differ a little in size. The joints that lie on the weapon decide where the hand goes.
    return np.mean(want, 0) - np.mean(got, 0), D


def put_hand(body, P, s, W, wrist, D, elbow):
    """Bring a hand to its place on the weapon W (turn, place). elbow: where that joint should point. It gives way when the forearm would have to turn
    further than a real one can, which is about a right angle to either side of the thumb pointing up."""
    R, at = W
    for n, d in D.items():
        P.D[n] = R @ d
    goal, elbow = R @ wrist + at, np.asarray(elbow, float)
    line = unit(goal - body.place(P, "upperarm_" + s))

    def strain(a):
        far = body.bend(P, "upperarm_" + s, "lowerarm_" + s, "hand_" + s, goal, turn(line, a) @ elbow)
        t = body.twisted(P, s)
        return max(-t - 82, t - 68, 0) / 9, far
    much, far = strain(0)
    if much > 0:
        near = 0.0
        for step in (8, 2, 0.5):
            tries = near + step * np.arange(-6 if step == 8 else -4, 7 if step == 8 else 5)
            near = min(tries, key=lambda a: strain(a)[0] ** 2 + (a / 26) ** 2)
        far = strain(near)[1]
    return far


def shoulders(P, C, left=(0, 0), right=(0, 0)):
    """Collar bones: forward and up, in degrees."""
    for s, (f, u) in (("l", left), ("r", right)):
        x = SIDES[s]
        P.D["clavicle_" + s] = C @ turn(UP, -x * f) @ turn(FRONT, x * u)


def trunk(body, P, chest, head, neck=None):
    """Spine and neck between the hips and the given chest and head."""
    H = body.turned(P, "pelvis")
    for n, t in (("spine_01", 0.30), ("spine_02", 0.62), ("spine_03", 1)):
        P.D[n] = part_way(H, chest, t)
    P.D["neck_01"], P.D["head"] = part_way(chest, head, 0.5) if neck is None else neck, head


def look(pitch=0.0, yaw=0.0, roll=0.0):
    """A turn from the way something points: pitch up, yaw to the left, roll to the right, in degrees."""
    return turn(UP, yaw) @ turn(LEFT, -pitch) @ turn(FRONT, roll)


def ease(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def within(x, low, high, much=0.2, soft=4):
    """x as long as it is between low and high, and only a fifth of what goes beyond."""
    return x + (1 - much) * soft * (np.logaddexp(0, (low - x) / soft) - np.logaddexp(0, (x - high) / soft))


def along_keys(times, values, t):
    return PchipInterpolator(times, np.array(values, float))(np.clip(t, times[0], times[-1]))


def weight(p, style, seconds, more):
    """How a weapon hangs behind the body at p of a stride of this many seconds. It is a mass on springy arms: they give way when a step catches the
    body, and pull it along when the shoulders turn. more: how much further than with empty hands the shoulders turn, in degrees."""
    k = gait.STYLES[style]

    def late(terms, hertz, damped=0.5):
        """Waves of the body, and how far the weapon is from where it would be without its weight."""
        z = 0
        for often, far, top in terms:
            r = often / seconds / hertz
            z += far * np.exp(2j * np.pi * often * (p - top)) * r * r / (1 - r * r + 2j * damped * r)
        return z.real
    twist = k["chest"]["twist"] + ((1, more, -0.03),)
    list_ = k["chest"]["list"] + ((1, -0.4 * more, 0.15),)
    up = late(k["up"], 4.2)
    return SimpleNamespace(chest=(more * gait.wave(p, -0.03), -0.4 * more * gait.wave(p, 0.15)), twist=late(twist, 3.0), list=late(list_, 3.0), up=up, dip=110 * up,
                           ahead=late(k["ahead"], 4.2), aside=0.0022 * late(twist, 3.0, 0.7))


# How long weapons are held, after the US Army's rifle manual (TC 3-22.9) and pictures of soldiers. The end of the stock is at the front of the right shoulder.
# ready: the low ready, muzzle down and ahead. lower: the same for a calm moment in a match, further down. across: at ease, across the body with the muzzle at
# the left knee. There the underside of the weapon looks away from the body, so the left hand lies over the handguard from outside.
# turn: up, to the left and roll, seen from the chest. stock: how far its end is from the hollow of the shoulder, to the left, up and ahead. elbows: how far the
# left and the right one point away from the body, in degrees. under and over: how the left hand differs from the way it holds the weapon in the first-person view,
# degrees round the weapon, metres along it and degrees across it; for `over` after it was turned to point back. right: how the right hand turns on the grip,
# degrees round it and up. Found by a search over all Hunters for wrists and forearms that turn no further than real ones, elbows near a right angle and nothing
# inside the chest.
# clear: where the wood begins. Behind it the charging handle flies back with every shot, so the left hand stays in front, even with a straighter arm.
HELD = {
    "mp5": dict(ready=((-18, 45, 15), (-0.013, -0.035, 0.040), (-8, 55)), lower=((-12, 4, 0), (18, -11)), aim=-15,
                across=((-58, 75, -16), (-0.013, -0.002, 0.039), (23, 62), (-14, -20)),
                under=(-15, 0.013, 14), over=(210, -0.050, -57)),
    "m4a1-s": dict(ready=((-18, 45, 8), (-0.015, -0.046, 0.011), (-8, 55)), lower=((-12, 4, 0), (14, -16)), aim=-15,
                   across=((-56, 76, -27), (-0.005, -0.010, 0.046), (24, 68), (-27, -20)),
                   under=(12, 0.016, 27), over=(215, -0.040, -62)),
    "radian-model-1": dict(ready=((-18, 45, 8), (-0.015, -0.046, 0.011), (-8, 55)), lower=((-12, 4, 0), (14, -16)), aim=-15,
                           across=((-56, 76, -27), (-0.005, -0.010, 0.046), (24, 68), (-27, -20)),
                           under=(12, 0.016, 27), over=(215, -0.040, -62)),
    "ak-47": dict(ready=((-18, 45, 7), (-0.007, -0.024, 0.030), (-8, 55)), lower=((-12, 4, 0), (14, -13)), aim=-15,
                  across=((-57, 76, -15), (-0.017, 0.003, 0.039), (26, 66), (-12, -20)),
                  under=(3, -0.013, 24), over=(203, 0.0, -67), clear=0.045),
    "remington-870": dict(ready=((-18, 45, 15), (-0.003, -0.045, -0.008), (-8, 59)), lower=((-12, 4, 0), (11, -17)), aim=-15,
                          across=((-51, 81, 2), (-0.036, 0.020, 0.046), (27, 56), (5, -32)),
                          under=(-9, -0.022, 26), over=(193, 0.028, -66)),
}
# Where they are while running fast, and other things a kind of weapon needs. sprint: turn, place of the grip from the neck, where the left and the right elbow point.
CARRY = dict(
    rifle=dict(sprint=((-14, 62, -6), (-0.130, -0.380, 0.225), ((0.95, -1.0, -0.70), (-0.95, -0.95, -0.95))),
               aim=(-0.12, -1.0, -0.2), back=(-0.035, 0.017)),
    pump=dict(sprint=((-4, 58, -10), (-0.140, -0.400, 0.215), ((0.95, -1.0, -0.60), (-1.05, -0.92, -0.60))),
              aim=(-0.40, -1.0, -0.2), back=(-0.045, 0.016), **{"raise": 36}),
)
# What of a weapon moves as others see it: the magazine or shell, and what goes back and forth. As MOVING in art/weapons/carried.py.
MOVING = {
    "mp5": dict(feed="magazine", action="charge"), "m4a1-s": dict(feed="magazine", action="bolt"), "ak-47": dict(feed="magazine", action="bolt"),
    "remington-870": dict(feed="shell", action="pump"), "desert-eagle": dict(feed="magazine", action="slide"),
    "glock-18": dict(feed="magazine", action="slide"), "radian-model-1": dict(feed="magazine", action="bolt"),
}
FAST = ("reload-fast", "reload-rush", "reload-race")  # The reloads for a fight. Not every weapon has all of them.
BEHIND = turn(UP, 180)
# How each weapon is reloaded in front of the face, once its first-person clips are there. rest: of a pistol that also rests high, ready in front of the chest:
# turn, place of the grip from the neck and chest. The others are raised from their own resting hold and go back into it.
# tilt: how many degrees it is rolled over while the magazine goes in, so that the well looks at the hand that comes from the waist, as on film. `rolled` is for
# a reload that the first-person view shows from further round, with an `off` of its own.
# belt: where the left wrist is at the side of the waist, from the hips, where the fingers point there, the way from the first to the last, and the elbow.
# pitch, yaw, roll: how far a rifle may be pointed up, swung and rolled to either side, in degrees.
# rock: how far the muzzle comes down while a magazine is rocked out of its well, and the left elbow then: the hand turns with the magazine.
# cock: how much lower it is held while its handle is pulled, so that the hand does not hide the face, and the left elbow then.
# palm: the reloads in which the palm hits the bolt catch, and how far that hand is turned towards the muzzle, in degrees.
# off: how much lower and closer than in the first-person view they are reloaded, in metres: at the height of the chin others still see the face.
BELT = ((0.235, 0.150, -0.040), (-0.20, -0.95, 0.10), (0.15, -0.1, -1), (1.0, 0.1, -0.4))
RIFLE = dict(pitch=(-90, 90), yaw=(12, 24), roll=(-12, 55), elbows=((0.20, -1, 0), (-0.60, -1, -0.1)), belt=BELT)
HIGH = {
    "glock-18": dict(rest=((-4, 6, 0), (-0.030, -0.200, 0.430), (-8, -8)), off=(-0.100, -0.020), elbows=((0.35, -1, 0), (-0.35, -1, 0)), belt=BELT, tilt=50, rolled=("reload-rush", (-0.160, 0))),
    "desert-eagle": dict(off=(-0.120, -0.010), elbows=((0.35, -1, 0), (-0.35, -1, 0)), belt=BELT, tilt=50),
    "radian-model-1": dict(RIFLE, off=(-0.120, -0.060), palm=(("reload-empty",), 70)),
    "m4a1-s": dict(RIFLE, off=(-0.120, -0.030), palm=(("reload-empty", "reload-fast-empty"), 70)),
    "ak-47": dict(RIFLE, off=(-0.150, -0.180), pitch=(-5, 21), yaw=(12, 24), roll=(-62, 55), rock=(18, (1, -0.3, 0)), cock=((-0.150, 0.060), (1, -0.3, 0))),
    "mp5": dict(RIFLE, off=(-0.120, -0.250), yaw=(2, 24)),
    "remington-870": dict(RIFLE, off=(-0.200, -0.120), pitch=(-5, 24), belt=((0.225, 0.175, 0.030), *BELT[1:]), yaw=(8, 20), roll=(-40, 68)),
}
LOW = ((0.55, -1, -0.1), (-0.8, -1, -0.25))  # The elbows with a pistol held low.
ASIDE = (-9, -18)  # The chest at the low ready.
# Crouched, the stock stays at the shoulder, and the muzzle a little below where they look and over the knee ahead. The legs bow the chest, on one knee and
# more on the move, so seen from there it points up. Turn of a long weapon, how far the elbows are off the body, and turn and place of a pistol.
CROUCHED = dict(kneel=((9, 32, 6), (4, 46), ((8, 6, 0), (-0.015, -0.25, 0.40))), creep=((24, 27, 6), (6, 42), ((24, 5, 0), (-0.015, -0.21, 0.40))))


def beside(left, right):
    """Where elbows point that are so many degrees off the body."""
    a, b = np.radians([left, right])
    return (np.sin(a), -np.cos(a), -0.25), (-np.sin(b), -np.cos(b), -0.25)


HOME = np.eye(3), np.zeros(3)  # A part of the weapon where it belongs.


class Weapon:
    """One weapon in the hands of one Hunter. Places are in metres for a person of the Marshal's size and grow with the person."""

    def __init__(self, body, hold, kind, stand, path=None):
        """path: the weapon as others see it. The hands are closed on that one, see clasp.py."""
        self.b, self.h, self.kind, self.stand, self.path = body, hold, kind, stand, path
        self.down = slide.moments_down(body, "left")
        self.drawn = {s: grasp(body, s, hold.hand(s)) for s in "lr"}
        self.size = body.hip / 0.987
        self.gun, self.blade, self.reach, self.slip = kind == "long", -36, 16, 0.0
        self.id, self.fetched, self.meeting, self.brought, self.rests = os.path.basename(path or "")[:-4], {}, {}, {}, None
        if kind in ("long", "pistol"):
            self.skin, self.solids = clasp.Hand(body, "l"), clear.pieces(path)
        if self.gun:  # The middle of the end of its stock.
            v, _ = clasp.mesh(path)
            self.shape = v
            end = v[v[:, 2] < v[:, 2].min() + 0.02, 1]
            self.butt = 0.5 * (end.min() + end.max())
        self.high = HIGH.get(self.id)
        self.aimed = self.running = self.hangs = None
        self.taken = {}  # The hands for looking up and down.
        if kind == "pistol":
            rest, low = ((self.high["rest"][:2], self.high["elbows"]) if self.high and "rest" in self.high else (((-32, 8, 0), (-0.015, -0.33, 0.39)), LOW))
            self.held = dict(ready=(*rest, low), **{n: (*how[2], low) for n, how in CROUCHED.items()})
        self.how = CARRY["pump" if "pump" in hold.at else "rifle"]
        if "raise" in self.how:  # In the first-person view the hand comes to the stock of a pump gun from above. Seen from outside that lifts the elbow far too high.
            wrist, D = self.drawn["r"]
            knuckles = wrist + D["hand_r"] @ body.offset("hand_r", "middle_01_r")
            R = turn(LEFT, -self.how["raise"])
            self.drawn["r"] = knuckles + R @ (wrist - knuckles), {n: R @ d for n, d in D.items()}
        self.first = self.drawn["l"]
        if self.gun:
            self.other = HELD[self.id]
            self.drawn["l"] = self.moved(*self.other["under"])
        self.hands = self.drawn
        self.settle()
        if self.gun:
            self.hold()
        if path:
            held = [self.aim(), self.ready()] if kind in ("long", "pistol") else []
            self.hands = {**self.drawn, **clasp.closed(body, path, hold, self.drawn, kind, self.forearms(held))}
            self.settle()
            if self.gun:
                self.hold()
        self.calm = self.hands
        if path and kind in ("long", "pistol"):
            self.spread("ready", "kneel", "creep", *(("low", "sprint") if self.gun else ()))
            self.spread_aim()
        if self.gun:
            around, along, across = self.other["over"]
            for back in np.arange(0, 0.07, 0.01):  # Short arms take it further back.
                loose = dict(l=self.moved(around, along - back, across, back=True), r=self.finger_off(*self.other["across"][3]))
                P = self.across(hands=loose)
                if np.linalg.norm(body.place(P, "hand_l") - body.place(P, "upperarm_l")) < (0.92 if "clear" in self.other else 0.80) * sum(body.arm["l"]):
                    break
            self.over = clasp.closed(body, path, hold, loose, kind, self.forearms([self.across(hands=loose)]), trigger=False, clear=self.other.get("clear"))
            self.spread("across")
            loose = dict(l=self.drawn["l"], r=self.finger_off(*self.other["lower"][1]))
            self.calm = {**clasp.closed(body, path, hold, loose, kind, self.forearms([self.lowered(hands=loose)]), trigger=False), "l": self.hands["l"]}
            (at, D), off = self.hands["r"], self.calm["r"][1]
            self.beside = dict(r=(at, {n: D["hand_r"] @ off["hand_r"].T @ off[n] if n.startswith("index") else d for n, d in D.items()}))
            self.upheld = self.upright()
            self.spread("raised")
        elif kind == "pistol" and path:
            self.calm = clasp.closed(body, path, hold, dict(r=self.finger_off()), "one hand", dict(r=()), trigger=False)

    def spread(self, *holds):
        """Every Hunter is as wide as what they wear. Here each hold is changed as little as it takes to have arms, hands and weapon outside all of that, with
        joints that turn no further than real ones, all through a stride: first the elbows swing out, then the weapon moves and turns. Running fast, the left
        hand also finds its own place round the handguard."""
        b = self.b
        phases = (0.05, 0.38, 0.72)
        made = dict(ready=lambda: [self.carry(p) for p in phases], low=lambda: [self.lowered()], across=lambda: [self.across()], kneel=lambda: [self.crouched()],
                    creep=lambda: [self.crouched(p) for p in phases], sprint=lambda: [self.sprint(p) for p in phases], raised=lambda: [self.raised(p) for p in phases])
        if "sprint" in holds:
            self.how = dict(self.how)
        v = self.shape[np.unique(np.floor(self.shape / 0.012).astype(int), axis=0, return_index=True)[1]] if self.gun else None
        for n in holds:
            if n == "raised":  # Here the weapon has its place beside the head, and only the right hand holds it.
                P = made[n]()
                self.upheld = (*self.upheld[:2], self.swung(P[0], "r", clear.WAYS[clear.arm_prices(b, {}, P, "r")[0].max(0).argmin()], self.upheld[2]))
                continue
            home = self.how if n == "sprint" else self.held
            (turned, at, elbows), hand = home[n], self.hands["l"]
            P = made[n]()[0]
            C = P.D["spine_03"]
            lines = [C.T @ unit(b.place(P, "hand_" + s) - b.place(P, "upperarm_" + s)) for s in "lr"]
            starts = [C.T @ unit(b.place(P, "lowerarm_" + s) - b.place(P, "upperarm_" + s)) for s in "lr"]
            solids = self.solids if n != "across" else {}

            def put(x):
                home[n] = tuple(turned + 10 * x[2:5]), tuple(at + 0.03 * x[5:8]), tuple(tuple(turn(l, 20 * a) @ e) for l, a, e in zip(lines, x[:2], starts))
                if n == "sprint":
                    self.running = dict(self.hands, l=self.round(hand, 25 * x[8], 0.02 * x[9]))
                return made[n]()

            def cost(x):
                out = [x * np.array([0.35, 0.35, 0.8, 0.5, 0.5, 0.4, 0.4, 0.4, 0.3, 0.5])[:len(x)]]
                if len(x) > 8:  # No further ahead than the handguard goes.
                    out.append([3 * max(x[9] - 1, 0)])
                made_ = put(x)
                if n == "sprint":  # Upper arms hang while they run with a long weapon, they do not stand out like wings.
                    out += [[max((P.D["spine_03"].T @ unit(b.place(P, f"lowerarm_{s}") - b.place(P, f"upperarm_{s}")))[1] + 0.35, 0) / 0.08 for s in "lr"] for P in made_]
                    out.append([max((P.D["weapon"] @ FRONT)[1] + 0.15, 0) / 0.05 for P in made_])  # And the muzzle points down.
                    out.append([2 * max(abs(x[0]) - 3.5, 0), 2 * max(abs(x[1]) - 3, 0)])  # An elbow turned all the way round wrings the sleeve.
                return np.concatenate(out + [clear.strains(b, P, solids, v, 0.20 if n == "sprint" else -0.10) for P in made_])
            x0 = np.zeros(10 if n == "sprint" else 8 if self.gun else 2)
            pad = lambda x: np.concatenate([x, np.zeros(8 - len(x))]) if len(x) < 8 else x
            fit = None
            # The left elbow a little further out. If that does not help, far out, or with the weapon further from the body.
            # A straight stock lies beside the forearm, so there the weapon may have to roll and point elsewhere.
            for start in ([0.3], [1.8], [1.0, 0, 1.0, -0.8, 0.6, 1.0, 1.2, 1.5], [1.8, 1.0, -3.0, 2.0, 2.0], [1.8, 0, 0, 0, 3.0], [3.3, -1.4, -0.9, -0.7, -0.7, 4.9, 0.6, 3.0]) if self.gun else ([0.3, -0.3],):
                if fit is None or fit.cost > (4 if len(start) not in (4, 5) else 15):
                    new = least_squares(lambda x: cost(pad(x)), np.pad(start, (0, len(x0) - len(start))).astype(float), diff_step=0.05, max_nfev=20 if n == "sprint" else 9)
                    fit = new if fit is None or new.cost < fit.cost else fit
            was, now = (clear.into(b, put(pad(x))) for x in (x0, fit.x))
            print(f"{self.id} {n}: {np.sum(cost(pad(x0)) ** 2):.0f} -> {2 * fit.cost:.1f}, mm inside {was} -> {now}, {np.round(fit.x, 1).tolist()}{'  ! look at this one' if fit.cost > 20 else ''}", flush=True)
            put(pad(fit.x))
            if n == "sprint":  # The fingers close on the weapon where the hand is now.
                x, held = fit.x, self.forearms(made[n]())
                loose = dict(l=self.round(self.drawn["l"], 25 * x[8], 0.02 * x[9]))
                self.running = dict(self.hands, l=clasp.closed(b, self.path, self.h, loose, self.kind, held)["l"])
        if not self.gun and "rest" in (self.high or {}):
            self.high = dict(self.high, elbows=self.held["ready"][2])
        self.rests = None

    def round(self, hand, around, along):
        """A hand that holds the front of a long weapon, further round it, in degrees, and further ahead, in metres."""
        (wrist, D), v = hand, self.shape
        knuckles = wrist + D["hand_l"] @ self.b.offset("hand_l", "middle_01_l")
        near = v[(np.abs(v[:, 2] - knuckles[2]) < 0.03) & (np.abs(v[:, 0]) < 0.05)]
        c, R = np.array([0, np.median(near[:, 1]), 0]), turn(FRONT, around)
        return c + R @ (wrist - c) + [0, 0, along], {n: R @ d for n, d in D.items()}

    def spread_aim(self):
        """The same for aiming, over everything between down and up. Here the sights say where the weapon is, so the elbows give way, and looking far down or
        up the left hand takes hold a little further round a long weapon."""
        b, pitches = self.b, [-80, -40, 0, 40, 80]
        P, n = [self.aim(p) for p in pitches], 4 if self.gun else 2
        C, hand = [Q.D["spine_03"] for Q in P], self.hands["l"]
        lines = [[D.T @ unit(b.place(Q, "hand_" + s) - b.place(Q, "upperarm_" + s)) for s in "lr"] for Q, D in zip(P, C)]
        joints_ = [[D.T @ unit(b.place(Q, "lowerarm_" + s) - b.place(Q, "upperarm_" + s)) for s in "lr"] for Q, D in zip(P, C)]

        def elbows(i, x):
            return [turn(l, 20 * a) @ e for l, a, e in zip(lines[i], x, joints_[i])]

        def posed(x):
            for i, (Q, v) in enumerate(zip(P, np.reshape(x, (-1, n)))):
                R = copy.copy(Q)
                R.D = dict(Q.D)
                hands = dict(self.hands, l=self.round(hand, 25 * v[2], 0.02 * v[3])) if self.gun and i != 2 else self.hands
                yield self.both(R, (Q.D["weapon"], Q.weapon), C[i], *elbows(i, v), hands=hands)

        def cost(x):
            steps = np.diff(np.reshape(x, (-1, n)), axis=0) * [0.5, 0.5, 0.5, 0.5][:n]
            return np.concatenate([np.tile([0.35, 0.35, 0.6, 0.6][:n], len(P)) * x, steps.ravel(), 3 * np.maximum(x[3::4] - 1.3, 0) if self.gun else [], *(clear.strains(b, Q, self.solids, None, -0.10) for Q in posed(x))])
        starts = ((0.5, -1.5, 0, 0), (1, -1.5, None, 0.5), (0, 0, 0, 0)) if self.gun else ((0.1, -0.1),)
        starts = [np.ravel([[(-p / 60 if v is None else v) for v in start] for p in pitches]) for start in starts]
        fit = min((least_squares(cost, np.array(start, float), diff_step=0.05, max_nfev=9) for start in starts), key=lambda r: r.cost)
        x = np.reshape(fit.x, (-1, n)) * (np.arange(len(P))[:, None] != 2) ** ([0, 0, 1, 1][:n])
        print(f"{self.id} aim: {np.sum(cost(np.zeros(n * len(P))) ** 2):.0f} -> {2 * fit.cost:.1f}, mm inside {clear.into(b, posed(np.zeros(n * len(P))))} -> {clear.into(b, posed(fit.x))}, {np.round(x, 1).tolist()}", flush=True)
        self.aimed = pitches, {s: [elbows(i, v)[k] for i, v in enumerate(x)] for k, s in enumerate("lr")}
        for p, v, Q in zip(pitches, x, posed(fit.x)):
            if n == 4 and np.abs(v[2:]).max() > 0.05:
                loose = dict(l=self.round(self.drawn["l"], 25 * v[2], 0.02 * v[3]))
                self.taken[p] = dict(self.hands, l=clasp.closed(b, self.path, self.h, loose, self.kind, self.forearms([Q]))["l"])

    def swung(self, P, s, degrees, elbow=None):
        """Where an elbow points, seen from the chest, once it swings so far from where it is in this pose. elbow: where it pointed, kept if it stays."""
        if degrees == 0 and elbow is not None:
            return elbow
        top, joint, hand = (self.b.place(P, f"{n}_{s}") for n in ("upperarm", "lowerarm", "hand"))
        line = unit(hand - top)
        side = joint - top
        return tuple(P.D["spine_03"].T @ turn(line, degrees) @ unit(side - line * (line @ side)))

    def aiming(self, pitch, elbows):
        """Where the elbows point while aiming."""
        if not self.aimed:
            return elbows
        return [np.array([np.interp(pitch, self.aimed[0], [e[k] for e in self.aimed[1][s]]) for k in range(3)]) for s in "lr"]

    def forearms(self, held):
        """How the forearms are turned in these poses, seen from the weapon."""
        return {s: [P.D["weapon"].T @ P.D["lowerarm_" + s] for P in held] for s in "lr"}

    def hold(self):
        """Turn, place of the grip from the neck and elbows for the holds in HELD, a finger's breadth clear of what this Hunter wears on the chest."""
        how, b, C = self.other, self.b, np.eye(3)
        P = self.stand()
        trunk(b, P, C, C)
        shoulders(P, C, (10, 2), (5, 2))
        joint, neck = b.place(P, "upperarm_r"), b.place(P, "neck_01")
        hollow = joint + (neck - joint) * [0.36, 0, 0.36] + np.array([0, 0.004, 0.088]) * self.size
        v = np.unique(np.round(self.shape, 2), axis=0)
        self.held = {}
        crouched = [(n, (turned, how["ready"][1], elbows)) for n, (turned, elbows, _) in CROUCHED.items()]
        for n, (turned, at, elbows) in (("ready", how["ready"]), ("low", (np.add(how["ready"][0], how["lower"][0]), *how["ready"][1:])), ("across", how["across"][:3]), *crouched):
            turned, reach = np.array(turned, float), 0.972
            for _ in range(12 if n != "across" else 1):
                R = look(*turned)
                o = hollow + np.array(at) * self.size - R @ np.array([0, self.butt, self.h.low[2]])
                o = o + FRONT * np.clip(0.010 - b.clear(v @ R.T + o - b.place(P, "spine_03")), -0.03, 0.06)
                if np.linalg.norm(o + R @ (self.hands["l"][0] - [0, 0, self.slip]) - b.place(P, "upperarm_l")) < reach * sum(b.arm["l"]):
                    break
                turned[1], reach = turned[1] + 2, 0.94  # A short arm would be locked straight: the weapon turns further across, which brings its front closer.
            self.held[n] = tuple(turned), tuple((o + R @ self.h.socket("grip") - neck) / self.size), beside(*elbows)

    def moved(self, around, along, across, back=False):
        """The left hand of the first-person view, before it is closed, turned round the weapon, moved along it and turned across it.
        back: first turned to the other end of the weapon, so that a hand from above has its thumb towards the body."""
        wrist, D = self.first
        v, h = self.shape, self.h.hand("l")
        z, low = h["middle"][0][0][2], min(p[1] for f in FINGERS for p in h[f][0])
        near = v[(np.abs(v[:, 2] - z) < 0.03) & (np.abs(v[:, 0]) < 0.05) & (v[:, 1] > low), 1]  # Without a magazine that curves forward below it.
        c, R = np.array([0, 0.5 * (near.min() + near.max()), z]), turn(FRONT, around)
        R = turn(R @ UP, across) @ R @ (turn(UP, 180) if back else np.eye(3))
        return c + R @ (wrist - c) + [0, 0, along], {n: R @ d for n, d in D.items()}

    def finger_off(self, around=0, up=0):
        """The right hand for a calm moment, before it is closed: loose on the grip, the first finger straight above the trigger."""
        (wrist, D), b = self.hands["r"], self.b
        if self.gun:
            c, R = self.h.socket("grip"), turn(unit(np.array([0, 0.95, 0.31])), around) @ turn(LEFT, up)
            wrist, D = c + R @ (wrist - c), {n: R @ d for n, d in D.items()}
        to = self.h.trigger() + [-0.024, 0.030, 0.050] - wrist - D["hand_r"] @ b.offset("hand_r", "index_01_r")
        straight = {f"index_0{i}_r": b.offset(f"index_0{i}_r", f"index_0{i + 1}_r") if i < 3 else b.R0["index_03_r"][:, 1] for i in (1, 2, 3)}
        return wrist, {**D, **{n: swing(D["hand_r"], d, to) for n, d in straight.items()}}

    def settle(self):
        """Turn the chest further, then bring the hand back along the weapon, until the left arm is long enough."""
        while self.gun and max(self.aim(p).far for p in (-80, -40, 0, 80)) > 0.985 and self.slip < 0.10:
            if self.blade > -42:
                self.blade, self.reach = self.blade - 2, min(self.reach + 1.2, 24)
            else:
                self.slip += 0.005

    def left(self, clip, t):
        """The left hand in a clip. As long as it holds the weapon in its usual way, it is closed on it as in the calm hold."""
        wrist, D = grasp(self.b, "l", self.h.hand("l", clip, t))
        (wrist0, D0), (wrist1, D1) = self.first, self.hands["l"]
        off = {n: np.degrees(np.linalg.norm(spin(D[n] @ D0[n].T))) for n in D}
        k = np.exp(-(off["hand_l"] / 18) ** 2 - (np.mean([a for n, a in off.items() if n != "hand_l"]) / 25) ** 2)
        wrist, D = wrist + k * (wrist1 - wrist0), {n: part_way(np.eye(3), D1[n] @ D0[n].T, k) @ d for n, d in D.items()}
        return self.gripping(clip, t, wrist, D) if self.high and clip.startswith("reload") else (wrist, D)

    def gripping(self, clip, t, wrist, D):
        """The hand of a clip that brings a new magazine: as long as it grips that as it did when it took it, it is this Hunter's own hand that is closed on it."""
        fine, held, seen = self.fetches(clip)
        if clip not in self.brought:
            away = np.array([np.linalg.norm(p) for _, p in seen])
            far = np.flatnonzero(held & (away > 0.13))
            self.brought[clip] = None
            if len(far):
                j = far[len(far) // 3]
                (R, p), (w0, d0) = seen[j], grasp(self.b, "l", self.h.hand("l", clip, fine[j]))
                start = R.T @ (w0 - p), {n: R.T @ d for n, d in d0.items()}
                self.brought[clip] = start, clasp.around(self.skin, self.solids["feed"], start)
        j = int(np.argmin(np.abs(fine - t)))
        if not self.brought[clip] or not held[j]:
            return wrist, D
        (R, p), ((w0, d0), (w1, d1)) = self.h.world(self.h.at[MOVING[self.id]["feed"]], clip, t), self.brought[clip]
        off = {n: np.degrees(np.linalg.norm(spin(R.T @ D[n] @ d0[n].T))) for n in D}
        k = np.exp(-(off["hand_l"] / 18) ** 2 - (np.mean([a for n, a in off.items() if n != "hand_l"]) / 25) ** 2 - (np.linalg.norm(R.T @ (wrist - p) - w0) / 0.03) ** 2)
        return wrist + k * R @ (w1 - w0), {n: R @ part_way(np.eye(3), d1[n] @ d0[n].T, k) @ R.T @ d for n, d in D.items()}

    def cradling(self, clip, t, part, wrist, D):
        """The hand that pushes shells into the tube. The first-person one comes around the weapon from behind, where no arm of the same body reaches.
        Here the shell lies in the hooked fingers as it does for the open port, and the hand comes from below and stays there when the shell goes in."""
        feed, h = self.h.at[MOVING[self.id]["feed"]], self.h
        at = {e["name"]: e["time"] for e in h.clips[clip][1]["events"]}
        if "cradle" not in self.brought:
            first = {e["name"]: e["time"] for e in h.clips["reload-empty"][1]["events"]}
            then = 0.4 * first["pouch"] + 0.6 * first["shell-chamber"]
            (R, p), (w, d) = h.world(feed, "reload-empty", then), grasp(self.b, "l", h.hand("l", "reload-empty", then))
            self.brought["cradle"] = clasp.around(self.skin, self.solids["feed"], (R.T @ (w - p), {n: R.T @ a for n, a in d.items()}))
        w, d = self.brought["cradle"]
        fine, held, seen = self.fetches(clip)
        j = int(np.argmin(np.abs(fine - t)))
        R, p = seen[j] if held[j] else HOME
        w = R @ w + p + UP * min(-0.03 - p[1], 0)  # Below the port.
        n = h.length(clip)
        k = dict(one=1, start=ease(0, 0.6 * n, t)).get(part, 1 - ease(0.4 * at.get("grab", n), at.get("grab", n), t))
        return wrist * (1 - k) + w * k, {m: part_way(D[m], R @ d[m], k) for m in D}

    # Two hands.

    def both(self, P, W, C, left, right, only="lr", hands=None):
        hands = hands or self.hands
        far = {}
        for s, e in (("l", left), ("r", right)):
            if s in only:
                wrist, D = hands[s]
                far[s] = put_hand(self.b, P, s, W, wrist - ([0, 0, self.slip] if s == "l" else 0), D, C @ np.asarray(e, float))
        P.D["weapon"], P.weapon, P.far = *W, max(far.values())
        return P

    def aim(self, pitch=0.0, kick=0.0, hands=None):
        """Shouldered and looking down the sights. kick: 1 is the full push of a shot."""
        return (self.shouldered if self.gun else self.reached)(pitch, kick, hands or self.taken.get(pitch) or self.hands)

    def shouldered(self, pitch, kick, hands):
        """The stock lies in the hollow between chest and shoulder. The head comes down to it, forward and to the side, until the eye is behind the sights, or a finger's breadth beside them."""
        P, k = self.stand(), 0.46 if pitch > 0 else 0.48
        C = look(k * pitch + 2.0 * kick, 0) @ look(-13, self.blade)
        up = 0.09 * pitch  # A shoulder follows its arm.
        shoulders(P, C, (self.reach, 9 + up), (12, 15 - (0.08 if pitch > 0 else 0.02) * pitch))
        trunk(self.b, P, C, C)
        place = lambda n: self.b.place(P, n)
        R = look(pitch + 2.2 * kick)
        line, side, over = R @ FRONT, R @ LEFT, R @ UP
        joint, neck = place("upperarm_r"), place("neck_01")
        stock, sight = np.array([0, self.butt, self.h.low[2]]), self.h.socket("sight")
        tilt = abs(np.sin(np.radians(pitch)))
        hollow = joint + (neck - joint) * [0.36, 0, 0.36] + C @ np.array([0, 0.004, 0.088]) * self.size
        at = hollow - R @ stock + line * (self.how["back"][pitch < 0] * tilt - 0.024 * kick)
        b = self.b

        def bowed(x):
            """x: neck forward and to the right, head down and to the right, in tens of degrees; the weapon to the left and up from the hollow, in centimetres."""
            N = C @ turn(UP, -0.6 * self.blade) @ turn(FRONT, 10 * x[1]) @ turn(LEFT, 10 * x[0])
            H = look(0.88 * pitch + 1.0 * kick - 10 * x[2], -5) @ turn(FRONT, 10 * x[3])
            eye = neck + N @ b.offset("neck_01", "head") + H @ b.offset("head", "eye_r")
            return N, H, eye, at + (side * x[4] + over * x[5]) * 0.01

        def cost(x):
            _, _, eye, o = bowed(x)
            off = eye - (o + R @ sight)
            return np.concatenate([[off @ side / 0.012, off @ over / 0.006], (x - [2.4 - 0.012 * pitch, 1.3, 0.7, 1.3, 0, 0]) / [1.1, 0.8, 0.5, 0.5, 1.6, 1.4]])
        x = least_squares(cost, [2.4, 1.3, 0.7, 1.3, 0, 0]).x
        N, H, eye, at = bowed(x)
        trunk(b, P, C, H, N)
        self.bowed = x
        left, right = self.aiming(pitch, (beside(self.other["aim"], 0)[0], self.how["aim"]))
        return self.both(P, (R, at), C, left, right, hands=hands)

    def reached(self, pitch, kick, hands):
        """A pistol goes out as far as the arms let it, elbows a little soft."""
        P, k = self.stand(), 0.46 if pitch > 0 else 0.48
        C = look(k * pitch + 2.0 * kick, 0) @ look(-11, -6)
        trunk(self.b, P, C, look(0.88 * pitch + 1.0 * kick, 0) @ look(-7, 0, 4))
        up = 0.09 * pitch
        shoulders(P, C, (15, 8 + up), (15, 8 + up))
        eye = 0.5 * (self.b.place(P, "eye_r") + self.b.place(P, "eye_l"))
        R = look(pitch + 9.0 * kick)
        line, sight = R @ FRONT, self.h.socket("sight")
        elbows = self.aiming(pitch, ((0.6, -1, 0), (-0.6, -1, 0)))
        near, far = 0.2, 0.7
        for _ in range(14):
            d = (near + far) / 2
            self.both(P, (R, eye + line * d - R @ sight), C, *elbows)
            near, far = (d, far) if P.far < 0.955 else (near, d)
        return self.both(P, (R, eye + line * (near - 0.05 * kick) - R @ sight), C, *elbows, hands=hands)

    def carried(self, turned, at, chest, head=(-2, 0), hands=None, elbows=None, only="lr", P=None):
        """Held in front of the body: how the weapon is turned and where its grip is, seen from the chest."""
        P = P or self.stand()
        elbows = elbows or self.held["ready"][2]
        C = look(*chest)
        trunk(self.b, P, C, look(*head))
        shoulders(P, C, (10, 2), (5, 2))
        R = C @ look(*turned)
        n = self.b.place(P, "neck_01")
        at = n + C @ np.asarray(at, float) * self.size - R @ self.h.socket("grip")
        if self.gun and "l" in only and (hands is None or hands is self.running):
            # A long weapon comes closer until the left hand reaches it.
            arm = self.b.length("upperarm_l", "lowerarm_l") + self.b.length("lowerarm_l", "hand_l")
            to = self.b.place(P, "upperarm_l") - (R @ ((hands or self.hands)["l"][0] - [0, 0, self.slip]) + at)
            at = at + unit(to) * max(np.linalg.norm(to) - 0.975 * arm, 0)
        return self.both(P, (R, at), C, *elbows, only=only, hands=hands)

    @property
    def rest(self):
        """The resting hold: turn of the weapon, place of its grip, chest."""
        return *self.held["ready"][:2], ASIDE if self.gun else (self.high or {}).get("rest", ((-8, -8),))[-1]

    def ready(self):
        return self.carried(*self.rest)

    def lowered(self, turned=(0, 0, 0), at=(0, 0, 0), hands=None, which="low"):
        """Calm. A little turned and moved, if so told."""
        t, p, elbows = self.held[which]
        return self.carried(tuple(np.add(t, turned)), tuple(np.add(p, at)), (0, 0), (0, 0), elbows=elbows, hands=hands or (self.calm if which == "low" else self.over))

    def across(self, turned=(0, 0, 0), at=(0, 0, 0), hands=None):
        """At ease, with the weapon across the body and the left hand over it."""
        return self.lowered(turned, at, hands, "across")

    def idle(self, who, seconds, hold=None):
        """Calm for as long as nothing happens. hold: lowered or across. Now and then the hands bring the weapon up a little and settle their grip, with the stock where it is."""
        return [self.at_rest(who, seconds, i / 10, hold) for i in range(round(seconds * 10) + 1)], dict(length=seconds)

    def at_rest(self, who, seconds, t, hold=None, breath=None, turned=(0, 0, 0), at=(0, 0, 0)):
        """One moment of idle(). breath: instead of its own. turned, at: how much further the weapon is turned and moved."""
        breath = -np.cos(2 * np.pi * t * 4 / seconds) if breath is None else breath
        lift = sum(np.exp(-((t - at - 0.3) / 0.45) ** 2) for _, at in who["hands"][:2])
        slow = np.sin(2 * np.pi * t / seconds), np.sin(4 * np.pi * t / seconds + 1)
        return (hold or self.lowered)(np.add((0.8 * breath + 8 * lift + 1.2 * slow[0], 1.5 * slow[1] - 4 * lift, 2 * slow[0]), turned),
                                      np.add((0.004 * slow[1], 0.004 * breath + 0.074 * lift, 0.004 * breath + 0.034 * lift), at))

    def carry(self, p):
        """The resting hold on the run, a stride from 0 to 1."""
        (up, side, roll), (x, y, z), (_, aside) = self.rest
        w = weight(p, "run", 0.69, more=2 if self.gun else 0)
        return self.carried((up + w.dip, side + w.twist, roll + w.list), (x + w.aside, y + w.up, z), (0, aside + w.chest[0], w.chest[1]))  # The legs bring the lean.

    def crouched(self, p=None):
        """On one knee, or at p of a crouched stride."""
        way = "kneel" if p is None else "creep"
        (up, side, roll), (x, y, z) = self.held[way][:2]
        w = weight(0 if p is None else p, "crouch", 0.81, more=2 if self.gun else 0)
        if p is None:
            w = SimpleNamespace(chest=(0, 0), twist=0, list=0, up=0, dip=0, aside=0)
        return self.carried((up + w.dip, side + w.twist, roll + w.list), (x + w.aside, y + w.up, z), (0, -14 + w.chest[0], w.chest[1]), elbows=self.held[way][2])

    def sprint(self, p):
        """Low across the body with the muzzle down to the left. The arms cannot swing, so the shoulders do."""
        (up, side, roll), (x, y, z), elbows = self.how["sprint"]
        w = weight(p, "sprint", 0.61, more=5)
        return self.carried((up + w.dip, side + w.twist, roll + w.list), (x + w.aside, y + w.up, z + w.ahead), (0, -8 + w.chest[0], w.chest[1]), elbows=elbows, hands=self.running)

    def upright(self):
        """The hold for raised(): turn, place of the grip from the neck and where the elbow points. The muzzle is straight up while they run, the wrist as
        straight as it gets, and the weapon stays clear of the head, of whatever is on it, and of the chest."""
        b, S = self.b, gait.stride(self.b, "sprint", "forward")[0]
        S = [S[round(k * (len(S) - 1) / 6)] for k in range(6)]
        v = self.shape[np.unique(np.floor(self.shape / 0.015).astype(int), axis=0, return_index=True)[1]]
        head, chest = (cKDTree(b.surface(*n)) for n in (("head", "neck_01"), ("spine_03", "spine_02", "spine_01", "clavicle_l", "clavicle_r")))
        # All of this is seen from the chest, as the clip is.
        lean = [P.D["spine_03"] for P in S]
        heads = [(C.T @ P.D["head"], C.T @ (b.place(P, "head") - b.place(P, "neck_01"))) for C, P in zip(lean, S)]
        middle = b.P0["spine_03"] - b.P0["neck_01"]
        along, arm = b.offset("hand_r", "middle_01_r"), b.offset("lowerarm_r", "hand_r")

        def pose(x):
            turned, at = (113 + 10 * x[0], 10 * x[1], -45 + 20 * x[2]), np.array([-0.240, 0.045, 0.210]) + 0.03 * x[3:6]
            return turned, tuple(at), beside(0, 16 + 12 * x[6])[1]

        def cost(x):
            turned, at, elbow = pose(x)
            P = self.stand(arms=True)
            trunk(b, P, np.eye(3), np.eye(3))
            shoulders(P, np.eye(3), right=(7, 5))
            R = look(*turned)
            o = b.place(P, "neck_01") + np.array(at) * self.size - R @ self.h.socket("grip")
            self.both(P, (R, o), np.eye(3), None, elbow, only="r", hands=self.beside)
            q = v @ R.T + o - b.place(P, "neck_01")
            near_head = min(head.query((q - t) @ H)[0].min() for H, t in heads)
            near_chest = np.sort(chest.query(q - middle)[0])[:4].mean()
            fore = unit(P.D["lowerarm_r"] @ arm)
            joint, wrist = b.place(P, "lowerarm_r") - b.place(P, "neck_01"), b.place(P, "hand_r") - b.place(P, "neck_01")
            stock = q[v[:, 2] < self.h.socket("grip")[2] - 0.07]  # It hangs beside the forearm.
            t = np.clip((stock - joint) @ (wrist - joint) / ((wrist - joint) @ (wrist - joint)), 0, 0.85)
            near_arm = np.linalg.norm(stock - joint - t[:, None] * (wrist - joint), axis=1).min()
            bent = np.degrees(np.arccos(fore @ unit(P.D["hand_r"] @ along)))
            wrung = np.degrees(joints.twist(P.D["lowerarm_r"].T @ P.D["hand_r"], unit(arm)))
            barrel = np.mean([C @ R @ FRONT for C in lean], 0)
            under = lambda d, least: max(least - d, 0) / 0.004
            return np.concatenate([[max(bent - 34, 0) / 9, max(abs(wrung) - 50, 0) / 12, max(0.47 - P.far, 0) / 0.03, 12 * barrel[0], 12 * (barrel[2] - 0.06), under(near_head, 0.045), under(near_chest, 0.016), under(near_arm, 0.058)], x * 0.55])
        # From two places, because a hat brim can stand in the way of the better one.
        return pose(min((least_squares(cost, x, diff_step=0.02, max_nfev=30) for x in (np.zeros(7), np.array([0, 0, 0, -1.5, 0.5, 0.5, 0]))), key=lambda r: r.cost).x)

    def raised(self, p):
        """The other way to sprint, as shooting courses teach it and soldiers do it: the muzzle straight up beside the head, the grip in front of the right
        shoulder and the elbow low. The left arm is free and swings for both, wide and far back. Compared with film of an instructor (youtu.be/up8ZN_PLgiU)."""
        (up, side, roll), (x, y, z), elbow = self.upheld
        w = weight(p, "sprint", 0.61, more=2)
        pump = gait.wave(p, 0.02)  # The right hand goes a little ahead with the left leg, and the muzzle stays behind it.
        chest = (0, 3 + w.chest[0], w.chest[1])
        P = self.stand(arms=True)
        self.carried((up + 0.8 * w.dip + 3.5 * pump, side + 0.6 * w.twist, roll), (x + w.aside, y + 1.2 * w.up, z + w.ahead + 0.022 * pump), chest, only="r", P=P)
        C = look(*chest)
        swing, bent = gait.STYLES["sprint"]["arms"]
        back, ahead = max(pump, 0), max(-pump, 0)
        shoulders(P, C, (6 * ahead - 9 * back, 3 + 4 * ahead + 2 * back), (7 + 3 * pump, 5))
        self.both(P, (P.D["weapon"], P.weapon), C, None, elbow, only="r", hands=self.beside)
        gait.loose_arm(self.b, P, "l", C, swing * (0.8 * ahead - 0.95 * back) - 4, bent + 16 * ahead - 38 * back, 15 + 17 * back, 26 * ahead + 4)
        P.D["hand_l"] = P.D["lowerarm_l"]
        self.b.curl(P, "l", gait.STYLES["sprint"]["fist"])
        return P

    out = 0.0  # Metres, see beside_gear().

    def slide(self, t):
        """In the right hand alone, up beside the chest, t seconds after going down. The left one is on the ground, see slide.py.
        The weapon floats while they fall and sinks when the hip meets the ground."""
        now = slide.through(self.down, t)
        C = slide.lean(now["chest"])
        float_, sink = np.exp(-((t - 0.15) / 0.07) ** 2), np.exp(-((t - 0.315) / 0.06) ** 2)
        P = self.stand(arms=True)
        trunk(self.b, P, C, C)
        shoulders(P, C, (0, 0), (4 + 6 * float_, 3 + 8 * float_ - 4 * sink))
        (up, side, roll), at = ((12, 13, 14), (-0.170, -0.275, 0.215)) if self.gun else ((8, 10, 10), (-0.12, -0.20, 0.40))
        R = look(up + 10 * float_ - 14 * sink, side + 5 * float_, roll)
        at = self.b.place(P, "neck_01") + C @ (np.array(at) + [-self.out, 0.035 * float_ - 0.040 * sink, 0]) * self.size - R @ self.h.socket("grip")
        return self.both(P, (R, at), C, None, (-0.9, -0.75, -0.55), only="r")

    def beside_gear(self, seconds):
        """How far out the weapon goes in a slide to keep the right arm and hand out of a coat or of what hangs on the belt. Nothing for whoever has room."""
        times = np.linspace(0.1, seconds, 10)
        for self.out in np.arange(0, 0.085, 0.01):
            arm = max(clear.into(self.b, [self.slide(t) for t in times])[2:])
            if arm <= 24:
                break
        print(f"{self.id} slide: {100 * self.out:.0f} cm further out, arm {arm} mm inside", flush=True)

    def fire(self, t):
        """One shot from the shoulder at time t, with whatever the left hand does to the weapon afterwards."""
        heavy = self.h.length("fire")
        kick = ease(0, 0.03, t) * np.exp(-max(t - 0.03, 0) / (0.045 + 0.13 * heavy)) * (2.6 if heavy > 0.6 else 1)
        return self.aim(0, kick * (1 - ease(heavy * 0.7, heavy, t)), hands=dict(self.hands, l=self.left("fire", t)))

    def mended(self, clip, times, poses, reload=False, shoulder=False):
        """These poses with the weapon out of the body and the left hand out of the weapon, and what the weapon's own parts do meanwhile: see gear().
        shoulder: the weapon stays where it is."""
        b, gear = self.b, lambda: self.gear(clip, times, poses if reload else None)
        parts = gear()
        solids = {n: s for n, s in self.solids.items() if n != "spare" or n in parts}
        near = np.round(np.linspace(0, len(times) - 1, max(round((times[-1] - times[0]) * clear.RATE), 1) + 1)).astype(int)
        # Shell after shell: the clips before and after come over to the pose in which a shell begins, and that one has to be made first.
        shells, kind = "reload-start" in self.h.clips, clip.rpartition("-")[2]
        meets = self.meeting.get(clip.rpartition("-")[0]) if shells and kind in ("start", "end") else None
        if meets:
            self.met(poses, meets, [1 - ease(0, min(0.25, times[-1]), t if kind == "end" else times[-1] - t) for t in times])

        def right():
            swings = clear.elbows(b, solids, [poses[i] for i in near], {n: [v[i] for i in near] for n, v in parts.items()},
                                  chest=bool(meets), still=None if not meets else 0 if kind == "end" else -1)
            for i, P in enumerate(poses):
                top = b.place(P, "upperarm_r")
                T = turn(unit(b.place(P, "hand_r") - top), np.interp(i, near, swings))
                for n in ("upperarm_r", "lowerarm_r"):
                    P.D[n] = T @ P.D[n]

        def left():
            way = clear.elbow_way(b, solids, [poses[i] for i in near], {n: [v[i] for i in near] for n, v in parts.items()})
            self.lead(poses, "l", [np.array([np.interp(i, near, way[:, k]) for k in range(3)]) for i in range(len(poses))])
        if not shoulder:
            right(), left()
            free, full = np.zeros(len(poses)), np.zeros(len(poses), bool)
            for i, (t, P) in enumerate(zip(times, poses)):
                fine, held, _ = self.fetches(clip) if reload else (times, np.zeros(len(times), bool), None)
                full[i] = held[np.argmin(np.abs(fine - t))]
                if not full[i]:  # Empty and away from the weapon it may go any way.
                    D, at = b.solve(P)
                    q = clear.Skin.on(b).points(D, at)["hand_l"][::3]
                    away = -max(clear.deep(s, (q - o) @ R).max() for R, o, s in clear.stands(P, solids, parts, i))
                    free[i] = ease(0.01, 0.05, away)
                free[i] = max(free[i], P.fetch)
            for P, (off, aside, arm) in zip(poses, clear.room(b, solids, poses, parts, self.h.socket("grip"), self.ready(), free=free)):
                if arm:
                    self.shifted(P, off, aside)
                    P.D.update(arm)
            # Then the left hand and its forearm out of the body, on its way to the belt or from the hip. The wide have their belt further out.
            off, swing = clear.beside(b, solids, [poses[i] for i in near], {n: [v[i] for i in near] for n, v in parts.items()}, free[near], self.ready())
            for i, P in enumerate(poses):
                o, a = np.array([np.interp(i, near, off[:, k]) for k in range(3)]), np.interp(i, near, swing)
                if abs(a) > 0.01 or np.linalg.norm(o) > 1e-5:
                    self.aside(P, o, a)
            if reload:
                for P, (off, *_) in zip(poses, clear.room(b, solids, poses, gear(), self.h.socket("grip"), self.ready(), True)):
                    if P.led and np.linalg.norm(off) > 1e-4:
                        self.aside(P, off, 0)
            parts = gear()
        seen = lambda P: (P.D["weapon"].T @ (b.place(P, "hand_l") - P.weapon), {n: P.D["weapon"].T @ b.turned(P, n) for n in self.skin.bones})
        way = clear.Way(self.skin, solids, [seen(poses[i]) for i in near], {n: [v[i] for i in near] for n, v in parts.items()})
        x = way.solve()
        if np.abs(x).max() > 1e-3:
            for i, P in enumerate(poses):
                D, wrist = clear.Way(self.skin, {}, [seen(P)], {}).pose(0, np.array([np.interp(i, near, x[:, k]) for k in range(27)]))
                self.shifted(P, left=(wrist, dict(zip(self.skin.bones, D))))
        if not shoulder:
            # An empty hand on its way goes with its forearm. Only on the weapon or a magazine it has to be turned as the clip has it.
            loose = gaussian_filter1d(minimum_filter1d(np.where(full, 0, free), 7, mode="nearest"), 1.5, mode="nearest")
            at = {e["name"]: e["time"] for e in self.h.clips[clip][1].get("events", [])}
            if self.high and reload and "magazine-drop" in at:  # So does one that has just let go, however close the old magazine still falls.
                drop, taken = at["magazine-drop"], next((t for t, held in zip(times, full) if held and t > at["magazine-drop"] + 0.04), times[-1])
                loose = np.maximum(loose, [ease(drop, drop + 0.07, t) * (1 - ease(taken - 0.12, taken - 0.05, t)) if at["pouch"] > drop else 0 for t in times])
            for P, k in zip(poses, loose):
                low, hand = (unit(P.D[n + "_l"] @ b.offset(n + "_l", to + "_l")) for n, to in (("lowerarm", "hand"), ("hand", "middle_01")))
                much = k * max(b.folded(P.D["lowerarm_l"], P.D["hand_l"], "l") - 0.75 * clear.FOLD, 0)
                if much > 0:
                    T = turn(unit(np.cross(hand, low)), much)
                    P.D.update({n: T @ P.D[n] for n in P.D if n.endswith("_l") and n.startswith(("hand", *FINGERS, "thumb"))})
        if not shoulder:  # A shot leaves the elbow where it is while aiming. It would flap with every one of a burst.
            left()
        if shells and kind not in ("start", "end", "empty"):
            self.meeting[clip] = copy.deepcopy(poses[0])
        return poses, parts

    def lead(self, poses, s, way):
        """Swing an elbow towards a place of its own in each pose. The hand stays."""
        for P, to in zip(poses, way):
            top, joint, hand = (self.b.place(P, f"{n}_{s}") for n in ("upperarm", "lowerarm", "hand"))
            line = unit(hand - top)
            was, now = (unit(v - line * (line @ v)) for v in (joint - top, to - top))
            T = turn(line, np.degrees(np.arctan2(line @ np.cross(was, now), was @ now)))
            for n in ("upperarm_", "lowerarm_"):
                P.D[n + s] = T @ P.D[n + s]

    def blow(self, times, second=False):
        """A whole blow. Its elbow has one way through all of it, and the hand passes in front of the chest as far off as the arm needs. Where things stand out
        on the chest, such as tools in a pocket, that is not enough: then the hand doesn't come as far across either."""
        b, tries = self.b, []
        for way, rounds in (((0, 1), 4), ((-2, 1), 6)):
            off = np.zeros((len(times), 2))
            for again in range(rounds):
                poses = [self.melee(t, second, a) for t, a in zip(times, off)]
                self.lead(poses, "r", clear.elbow_path(b, poses, "r"))
                into = []
                for P in poses:
                    D, at = b.solve(P)
                    arm = np.concatenate(list(clear.Skin.on(b).points(D, at, ("upper_r", "lower_r", "hand_r")).values()))
                    into.append(clear.most(clear.Worn.on(b).deep(arm[np.linalg.norm(arm - at["upperarm_r"], axis=1) > clear.ARMPIT], D, at) - 0.006))
                into = np.array(into) - max(into[0], into[-1])  # It begins and ends in the resting hold.
                tries.append((max(into.max(), 0.003), len(tries), poses, off.copy()))
                if into.max() < 0.003:
                    break
                near = gaussian_filter1d(maximum_filter1d(np.maximum(into, 0), 5), 1.5)
                off += np.outer(1.3 * near * np.minimum(1, np.minimum(np.arange(len(times)), np.arange(len(times))[::-1]) / 3), way)
            if min(k[0] for k in tries) < 0.02:
                break
        left, _, poses, off = min(tries, key=lambda k: k[:2])
        print(f"{self.id} blow: hand up to {1000 * off[:, 1].max():.0f} mm further ahead, {-1000 * off[:, 0].min():.0f} mm less far across, {1000 * left:.0f} mm left inside", flush=True)
        return poses

    def met(self, poses, goal, much):
        """Bring the weapon and both arms part of the way to where they are in another pose of the same body. much: how far, for each pose."""
        b, grip = self.b, self.h.socket("grip")
        at = lambda Q: Q.weapon + Q.D["weapon"] @ grip
        for P, k in zip(poses, much):
            if k > 0:
                self.shifted(P, (at(goal) - at(P)) * k, part_way(np.eye(3), goal.D["weapon"] @ P.D["weapon"].T, k))
                self.aside(P, (b.place(goal, "hand_l") - b.place(P, "hand_l")) * k, 0)
        for s, out in ("l", LEFT), ("r", -LEFT):
            wanted, angles, lines, sides = b.place(goal, f"lowerarm_{s}") - b.place(goal, f"upperarm_{s}"), [], [], []
            for P in poses:
                top, joint, hand = (b.place(P, f"{n}_{s}") for n in ("upperarm", "lowerarm", "hand"))
                line = unit(hand - top)
                was, now = (unit(v - line * (line @ v)) for v in (joint - top, wanted))
                angles.append(np.arctan2(line @ np.cross(was, now), was @ now)), lines.append(line), sides.append(was)
            # One way round for all of them, with the elbow outside and not through the body.
            angles, i = np.degrees(np.unwrap(angles)), int(np.argmax(much))
            ways = [angles + 360 * n for n in (-1, 0, 1) if abs(angles[i] + 360 * n) < 300]
            angles = min(ways, key=lambda a: abs(a[i]) / 90 - 1.5 * (turn(lines[i], a[i] / 2) @ sides[i]) @ (out - 0.5 * UP))
            for P, k, line, a in zip(poses, much, lines, angles):
                for n in ("upperarm", "lowerarm") if k > 0 else ():
                    P.D[f"{n}_{s}"] = turn(line, k * a) @ P.D[f"{n}_{s}"]

    def aside(self, P, off, swing):
        """Move the left hand by `off` in the game's space, with the magazine or shell that it holds, and swing the elbow, in degrees."""
        b, W = self.b, P.D["weapon"].T
        arm = clear.Arm(b, P, "l")
        A, B, _ = arm.to(arm.hand + off, swing)
        P.D["upperarm_l"], P.D["lowerarm_l"] = A @ arm.D[0], B @ arm.D[1]
        if P.led:
            P.led = P.led[0], P.led[1] + W @ (b.place(P, "hand_l") - arm.hand)

    def shifted(self, P, off=(0, 0, 0), aside=np.eye(3), left=None):
        """Move the weapon with both hands and turn it about its grip, or put the left hand elsewhere on it. The elbows stay as they are, as far as they can."""
        b, grip = self.b, P.D["weapon"] @ self.h.socket("grip")
        W = aside @ P.D["weapon"], P.weapon + np.asarray(off, float) + grip - aside @ grip
        for s in "lr" if left is None else "l":
            bones = [n for n in P.D if n.endswith("_" + s) and n.startswith(("hand", *FINGERS, "thumb"))]
            wrist, D = left if left is not None else (P.D["weapon"].T @ (b.place(P, "hand_" + s) - P.weapon), {n: P.D["weapon"].T @ P.D[n] for n in bones})
            top, hand, joint = (b.place(P, n + s) for n in ("upperarm_", "hand_", "lowerarm_"))
            put_hand(b, P, s, W, wrist, D, joint - top - unit(hand - top) * (unit(hand - top) @ (joint - top)))
        P.D["weapon"], P.weapon = W

    def reload(self, clip, t):
        """The weapon goes where the first-person clip has it and the left hand does what it does there. Off that screen it fetches from the belt."""
        n, part = self.h.length(clip), self.part(clip)
        jolt = sum((1.0 if e["name"].endswith(("in", "home", "slap")) else -0.7) * np.exp(-(t - e["time"]) / 0.06) * np.sin(min((t - e["time"]) / 0.05, 1) * np.pi / 2)
                   for e in self.h.clips[clip][1].get("events", []) if t >= e["time"] and e["name"] not in ("ready", "grab", "shot", "spare", "swap"))
        up = 1 if part in ("one", "end") else ease(0, 0.15, t)
        return self.before_eyes(clip, t, up * (1 if part in ("one", "start") else 1 - ease(n - 0.32, n - 0.02, t)), jolt)

    def before_eyes(self, clip, t, w, jolt):
        """A weapon is reloaded in front of the face, where the first-person clip has it, with that turn and those hands. Arms, shoulders and head follow.
        So do shooters on film, whether they flick the magazine out, roll the pistol over or stay on their target. w: how far it is up from the resting hold."""
        b, h = self.b, self.h
        at = {e["name"]: e["time"] for e in h.clips[clip][1]["events"]}
        near = lambda a, c, soft=0.12: ease(a - soft, a, t) * (1 - ease(c, c + soft, t))
        down = self.reaching(clip, t, 0.03)  # The left hand is at the belt: that shoulder goes back and down with it.
        part, n = self.part(clip), h.length(clip)
        if part:  # The eyes stay on the port from the first shell to the last.
            watch = dict(one=1, start=ease(0.05, n, t), end=1 - ease(0, 0.25, t)).get(part) if part != "empty" else near(at["pouch"] + 0.08, at["shell-chamber"], 0.10)
        else:
            watch = near(at["pouch"] + 0.08, at["magazine-in"], 0.10)  # A glance at the well.
        chest = np.array([-10 - 4.0 * down + 2.6 * jolt, -9 + 16 * down - 4 * watch, 8.0 * down])
        still = self.rest[2]
        chest = tuple(np.array([*still, 0]) * (1 - w) + chest * w)
        P, C = self.stand(), look(*chest)
        trunk(b, P, C, look(-3 * w - 2 * (1 - w)))
        eye = 0.5 * (b.place(P, "eye_r") + b.place(P, "eye_l"))  # Before the head turns to the well: the hands do not follow a glance.
        trunk(b, P, C, look(-3 * w - 2 * (1 - w) - 13 * watch * w + 1.5 * jolt, -4 * watch * w, 3 * w))
        shoulders(P, C, (10 + 4 * w - 16 * down, 2 + 5 * w + 9 * down), (5 + 5 * w, 2 + 6 * w))
        grip = h.socket("grip")
        V, v = h.weapon(clip, t)
        off = np.array(self.high["off"], float)
        much = near(min(at["magazine-drop"], at["pouch"]), at["magazine-in"] + 0.03) if "magazine-in" in at else 0
        if "rolled" in self.high and clip.startswith(self.high["rolled"][0]):
            off += much * (np.array(self.high["rolled"][1]) - off)
        rock = near(at["magazine-out"], at["magazine-drop"], 0.10) if "rock" in self.high else 0
        cock = near(at["magazine-in"] + 0.18, at["bolt-home"], 0.14) if "cock" in self.high and "bolt-back" in at and not clip.startswith("reload-rush") else 0
        if cock:
            off += cock * np.array(self.high["cock"][0])
        if "tilt" in self.high:
            ahead = V @ FRONT
            level = unit(UP - ahead * (ahead @ UP))
            G = turn(ahead, (self.high["tilt"] - np.degrees(np.arctan2(V @ UP @ np.cross(ahead, level), V @ UP @ level))) * much)
            V, v = G @ V, v + V @ grip - G @ V @ grip
        if self.gun:
            # To show its port or its handle to the player, the first-person view swings a rifle across the screen. Others see it stay on its line, stock at the shoulder.
            S = BEHIND @ V
            f, u = S @ FRONT, S @ UP
            level = unit(UP - f * (f @ UP))
            yaw, roll = np.degrees([np.arctan2(f[0], f[2]), np.arctan2(u @ np.cross(f, level), u @ level)])
            S = BEHIND @ look(within(np.degrees(np.arcsin(f[1])), *self.high["pitch"]) - (self.high["rock"][0] * rock if rock else 0), within(yaw, *self.high["yaw"]), within(roll, *self.high["roll"]))
            V, v = S, v + (V - S) @ grip
        R0, o0 = self.resting
        R0, o0 = C @ R0, b.place(P, "neck_01") + C @ o0
        R1, o1 = BEHIND @ V, eye + BEHIND @ (V @ grip + v) * self.size + UP * (off[0] + 0.010 * jolt) + FRONT * off[1]
        R = part_way(R0, R1, w)
        o = o0 * (1 - w) + o1 * w - R @ grip
        wrist, D = self.left(clip, t)
        if self.gun and clip in self.high.get("palm", ((),))[0]:  # The palm on the bolt catch: with the fingers along the rifle the forearm can come from behind.
            c, q = h.socket("catch"), turn(LEFT, self.high["palm"][1] * near(at["bolt-release"], at["bolt-home"], 0.3))
            wrist, D = c + q @ (wrist - c), {n: q @ d for n, d in D.items()}
        if rock:  # The hand slips around the magazine by a part of what that turns.
            q = part_way(np.eye(3), h.world(h.at[MOVING[self.id]["feed"]], clip, t)[0].T, 0.4 * rock)
            c = np.mean([h.hand("l", clip, t)[f][0][1] for f in ("index", "middle", "ring", "pinky", "thumb")], axis=0)
            wrist, D = c + q @ (wrist - c), {n: q @ d for n, d in D.items()}
        if part in ("start", "one", "end"):
            wrist, D = self.cradling(clip, t, part, wrist, D)
        P.hurry = clip.startswith(FAST)
        P.fetch = k = self.reaching(clip, t)
        place, points, across, elbow = self.high["belt"]
        if k > 0:
            waist = b.place(P, "pelvis") + b.turned(P, "pelvis") @ np.array(place) * self.size
            H = carry(b.P0["middle_01_l"] - b.P0["hand_l"], b.P0["pinky_01_l"] - b.P0["index_01_l"], points, across)
            q = part_way(D["hand_l"], R.T @ H, k) @ D["hand_l"].T
            D = {m: q @ d for m, d in D.items()}
            there = wrist * (1 - k) + R.T @ (waist - o) * k
            P.led = q, there - q @ wrist
            wrist = there
        left, right = self.high["elbows"]
        if "rest" not in self.high:  # From the resting hold and back into it.
            left, right = (np.array(a) * (1 - w) + np.array(c) * w for a, c in zip(self.held["ready"][2], (left, right)))
        for much, which in ((rock, "rock"), (cock, "cock")):
            if much:
                left = np.array(left) * (1 - much) + np.array(self.high[which][1]) * much
        left = np.array(left) * (1 - k) + np.array(elbow) * k
        return self.both(P, (R, o), C, left, right, hands=dict(self.hands, l=(wrist, D)))

    @property
    def resting(self):
        """Turn of the weapon and place of its grip from the neck in the resting hold, seen from the chest."""
        if not self.rests:
            P = self.ready()
            C = P.D["spine_03"].T
            self.rests = C @ P.D["weapon"], C @ (P.weapon + P.D["weapon"] @ self.h.socket("grip") - self.b.place(P, "neck_01"))
        return self.rests

    def part(self, clip):
        """Which part of loading shell by shell a clip is, if its weapon is loaded that way: `start`, `one` shell, `end`, or `empty`, the one that goes into the open port."""
        kind = clip.rpartition("-")[2]
        return None if "reload-start" not in self.h.clips else kind if kind in ("start", "end", "empty") else "one"

    def reaching(self, clip, t, soft=0.0):
        """How far the left hand is at the side of the waist. It is there well before the clip's `pouch`, while the old magazine falls, and leaves with the new one."""
        at = {e["name"]: e["time"] for e in self.h.clips[clip][1]["events"]}
        part, n = self.part(clip), self.h.length(clip)
        if part == "empty":
            return ease(at["pump-back"] + 0.02, at["pouch"] - 0.03, t) * (1 - ease(at["pouch"] + 0.01, at["shell-chamber"] - 0.04, t))
        if part == "one":  # It begins and ends with a shell in the hand at the belt.
            return 1 - ease(0, at["shell-port"], t) + ease(at["shell-in"] + 0.02, n - 0.02, t)
        if part:
            return ease(0.02, n, t) if part == "start" else 1 - ease(0, at["grab"], t)
        off = min(at["pouch"] + 0.02, at["magazine-hook"] - 0.118)
        come = off - 0.08 - soft
        go = max(come - 0.22, 0.02)
        if at["magazine-drop"] < at["pouch"]:  # It pulls the old one out of its well, and only then goes.
            go = max(go, at["magazine-drop"] - soft)
            come = max(come, go + 0.17)
            off = max(off, come + 0.02)
        return ease(go, come, t) * (1 - ease(off, at["magazine-hook"] + 0.02 + soft, t))

    def spare(self, clip):
        """From when to when a clip shows the next magazine beside the old one, if it does."""
        at = {e["name"]: e["time"] for e in self.h.clips[clip][1].get("events", [])}
        return (at["spare"], at["swap"]) if "spare" in at else None

    def fetches(self, clip):
        """At which times the left hand holds the magazine or shell, and where that is in the first-person view."""
        if clip not in self.fetched:
            h, n = self.h, round(self.h.length(clip) * 120) + 1
            times = np.linspace(0, h.length(clip), n)
            seen = [h.world(h.at["spare" if self.spare(clip) else MOVING[self.id]["feed"]], clip, t) for t in times]
            hand = [h.world(h.at["left-wrist"], clip, t) for t in times]
            out = np.array([np.linalg.norm(p) for _, p in seen])
            inside = [(H.T @ R, H.T @ (p - o)) for (R, p), (H, o) in zip(seen, hand)]
            near = np.array([np.linalg.norm(p) < 0.3 for _, p in inside])
            still = np.array([np.linalg.norm(a[1] - b[1]) < 0.003 and np.linalg.norm(a[0] - b[0]) < 0.02 for a, b in zip(inside, inside[1:])])
            held = near & (out > 0.001) & (np.append(still, False) | np.append(False, still))
            for j in np.flatnonzero([np.linalg.norm(b[1] - a[1]) > 0.1 for a, b in zip(seen, seen[1:])]) + 1:
                held[j:j + 4] |= near[j:j + 4] & held[j:j + 4].any()  # The next one starts in the hand.
            self.fetched[clip] = times, held, seen
        return self.fetched[clip]

    def gear(self, clip, times, poses=None):
        """What `feed`, `action` and `spare` of the carried weapon do in a clip, seen from the weapon: per part the turns and the places.
        poses: those of a reload."""
        parts = MOVING[self.id]
        out = {name: [self.h.world(self.h.at[part], clip, t) for t in times] for name, part in parts.items()}
        if poses:
            if self.spare(clip):
                fine, held, seen = self.fetches(clip)
                first = self.spare(clip)[0]
                out["spare"] = [at if t >= first else HOME for t, at in zip(times, self.followed(clip, times, poses, fine, held, seen))]
                # Nobody takes the old one out, it is knocked out or falls.
                out["feed"] = self.followed(clip, times, poses, fine, np.zeros(len(fine), bool), [self.h.world(self.h.at[parts["feed"]], clip, t) for t in fine])
            else:
                fine, held, seen = self.fetches(clip)
                out["feed"] = self.followed(clip, times, poses, fine, held, seen)
        return out

    def followed(self, clip, times, poses, fine, held, seen):
        """A magazine or shell in a reload, which is `seen` in the first-person view at the times `fine`. In the hand it goes where the hand goes, and let go of it falls straight down. A shell is not seen before it is in the hand."""
        # Both views agree on where down is, and the first-person one looks along -Z.
        view = lambda j: (lambda V, at: (V @ seen[j][0], V @ seen[j][1] + at))(*self.h.weapon(clip, fine[j]))
        drop = next((e["time"] for e in self.h.clips[clip][1].get("events", []) if e["name"] == "magazine-drop"), None) if self.high else None
        out, last, flight = [], None, None
        for i, (t, P) in enumerate(zip(times, poses)):
            j, W, o = int(np.argmin(np.abs(fine - t))), P.D["weapon"], P.weapon
            R, p = seen[j]
            if held[j]:
                q, d = P.led or HOME
                R, p = q @ R, q @ p + d
                flight, drop = None, drop if drop is None or t < drop else np.inf  # The next one is in the hand.
            elif "shell" in self.h.at:
                R, p = seen[j] if held[:j].any() else HOME
            elif flight and np.linalg.norm(p) < 1e-3:  # From here on this is the new one in its well, which had been shown beside it.
                flight, drop = None, np.inf
            elif flight:
                R, p = flight(t, j)
                R, p = W.T @ R, W.T @ (p - o)
            elif np.linalg.norm(p) > 0.10 and drop is None:  # Until then it slides down its well.
                (R0, p0), (R1, p1), (Rl, pl) = view(last), view(j), before
                R, p = W.T @ BEHIND @ R1 @ R0.T @ BEHIND.T @ Rl, W.T @ (pl + BEHIND @ (p1 - p0) - o)
                out.append((R, p))
                continue
            elif drop is not None and t >= drop - 1e-6 and i and not flight:
                flight = self.flight(clip, fine, seen, view, j, t, (W, o, R, p), (poses[i - 1].D["weapon"], poses[i - 1].weapon, times[i - 1]))
            last, before = j, (W @ R, W @ p + o)
            out.append((R, p))
        return out

    def flight(self, clip, fine, seen, view, j, t0, now, then):
        """Turn and place of an old magazine at a time after t0, when nothing holds it any more. It keeps the speed it had with this weapon, which moves and is tilted
        in its own way here, and takes along what the first-person view gives it on top: the push out of the well, or the flick."""
        (W, o, R, p), (W0, o0, t), G = now, then, UP * 9.81
        V, v = self.h.weapon(clip, fine[j])
        Q, step = W @ (BEHIND @ V).T, 2
        V0, v0 = self.h.weapon(clip, fine[j - step])
        dt = fine[j] - fine[j - step]
        after = (view(j + step)[1] - view(j)[1]) / (fine[j + step] - fine[j]) + G * (fine[j + step] - fine[j]) / 2
        push = BEHIND @ (after - ((V - V0) @ seen[j][1] + v - v0) / dt)
        speed = ((W - W0) @ p + o - o0) / (t0 - t) + Q @ push
        Rj = view(j)[0]

        def at(t, k):
            s = t - t0
            return Q @ BEHIND @ view(k)[0] @ Rj.T @ BEHIND.T @ Q.T @ W @ R, W @ p + o + speed * s - G * s * s / 2
        return at

    def draw(self, t, seconds):
        """Up from the hip, ready after `seconds`."""
        w = ease(0, seconds, t) ** 0.8
        turned, at, chest = self.rest
        low = ((-62, 6, 0), (-0.20, -0.52, 0.27), (-9, -18)) if self.gun else ((-80, 0, 0), (-0.22, -0.56, 0.12), (-6, -14))
        v = [tuple(np.asarray(a, float) * (1 - w) + np.asarray(b, float) * w) for a, b in zip(low, (turned, at, chest))]
        elbows = self.held["ready"][2]
        if not self.gun:  # Beside the hip the hand lies straight below the shoulder, and there the elbow goes back and out, never before the belly.
            elbows = elbows[0], tuple((1 - w) * np.array([-0.9, -0.5, -1]) + w * unit(np.asarray(elbows[1], float)))
        P = self.carried(*v, head=(-2 - 10 * (1 - w), 0), elbows=elbows)
        # The left hand comes in at the end.
        k = 1 - ease(0.35 * seconds, 0.95 * seconds, t)
        if k > 0:
            Q = self.stand(arms=True)
            for n in ("clavicle", "upperarm", "lowerarm", "hand"):
                P.D[n + "_l"] = part_way(P.D[n + "_l"], Q.D.get(n + "_l", Q.D["lowerarm_l"]), k)
        return P

    # One hand.

    def in_hand(self, P):
        """Close the right hand on the weapon, wherever that hand is."""
        rel, D = self.calm["r"]
        R = self.b.turned(P, "hand_r") @ D["hand_r"].T
        for n, d in D.items():
            P.D[n] = R @ d
        P.D["weapon"], P.weapon = R, self.b.place(P, "hand_r") - R @ rel
        return P

    def beside(self, P, out, turned):
        """In the right hand as well, but with the arm so many degrees out from the body and the hand turned to the outside, for whoever wears a wide skirt."""
        along = unit(self.b.place(P, "hand_r") - self.b.place(P, "lowerarm_r"))
        for n in [n for n in P.D if n.endswith("_r") and n.startswith(("upperarm", "lowerarm", "hand", *FINGERS, "thumb"))]:
            q = turn(along, turned * (0 if n.startswith("upperarm") else 0.5 if n.startswith("lowerarm") else 1))
            P.D[n] = turn(FRONT, -out) @ q @ P.D[n]
        return self.in_hand(P)

    def grip(self, wrist, points, across, chest, head=(-2, 0), left=None, P=None, off=(0, 0)):
        """wrist, points and across: where the right hand is, where its knuckles point and the way from its first to its last finger, seen from the chest.
        left: the same for an empty left hand."""
        P = P or self.stand(arms=True)
        C = look(*chest)
        trunk(self.b, P, C, look(*head))
        shoulders(P, C, (4, 1), (6, 2))
        n, at0 = self.b.place(P, "neck_01"), self.b.P0
        rel, D = self.hands["r"]
        H = C @ carry(at0["middle_01_r"] - at0["hand_r"], at0["pinky_01_r"] - at0["index_01_r"], points, across)
        R = H @ D["hand_r"].T
        at = n + C @ (np.asarray(wrist, float) * self.size + LEFT * off[0] + FRONT * off[1])
        self.both(P, (R, at - R @ rel), C, (0, 0, 0), (-0.75, -1, -0.35), only="r")
        if left:
            wrist, points, across = left
            H = C @ carry(at0["middle_01_l"] - at0["hand_l"], at0["pinky_01_l"] - at0["index_01_l"], points, across)
            fist = {"hand_l": H}
            for f in FINGERS:
                q = H
                for i, a in ((1, 48), (2, 62), (3, 40)):
                    q = q @ turn(at0["pinky_01_l"] - at0["index_01_l"], self.b.closes * a)
                    fist[f"{f}_0{i}_l"] = q
            put_hand(self.b, P, "l", (np.eye(3), np.zeros(3)), n + C @ np.asarray(wrist, float) * self.size, fist, C @ np.array([0.75, -1, -0.3]))
        return P

    GUARD = ((0.125, -0.17, 0.26), (-0.30, 0.62, 0.72), (0.15, -0.8, 0.6))

    def melee(self, t=None, second=False, off=(0, 0)):
        """The stance with a knife or a mallet, or a blow at time t. off: how much further to the left and from the chest the hand is, in metres."""
        P = self.struck(t, second, off)
        if self.kind != "knife":  # The left arm hangs, outside of what this Hunter wears.
            if self.hangs is None:
                self.hangs = clear.outward(self.b, [self.struck()], "l")
            clear.hanging(self.b, P, "l", self.hangs)
        return P

    def struck(self, t=None, second=False, off=(0, 0)):
        knife = self.kind == "knife"
        rest = [(-0.17, -0.235, 0.255), (0.30, 0.42, 0.86), (0.10, -0.90, 0.42), (-5, -16)] if knife else [(-0.215, -0.33, 0.215), (0.12, 0.30, 0.95), (0.05, -0.95, 0.30), (-4, -12)]
        if t is None:
            return self.grip(*rest, left=self.GUARD if knife else None)
        if knife and not second:  # From the right, across.
            keys = [(0, *rest), (0.045, (-0.31, -0.12, 0.17), (0.0, 0.55, 0.83), (0.5, -0.75, 0.4), (-3, -26)),
                    (0.10, (0.01, -0.13, 0.45), (0.45, 0.25, 0.86), (0.85, -0.35, -0.35), (-10, 8)),
                    (0.19, (0.20, -0.27, 0.27), (0.80, -0.10, 0.60), (0.55, -0.60, -0.55), (-9, 20)), (0.46, *rest)]
        elif knife:  # And back again.
            keys = [(0, *rest), (0.05, (0.13, -0.16, 0.28), (0.75, 0.35, 0.56), (0.5, -0.80, -0.2), (-6, 14)),
                    (0.10, (0.0, -0.13, 0.45), (0.15, 0.2, 0.97), (-0.35, -0.85, 0.2), (-9, -6)),
                    (0.19, (-0.33, -0.20, 0.30), (-0.45, 0.10, 0.88), (-0.45, -0.85, -0.1), (-5, -30)), (0.46, *rest)]
        else:  # Over the shoulder and down.
            # The hand goes up in front of the shoulder and around it: no arm folds so far that it could pass closer.
            keys = [(0, *rest), (0.055, (-0.275, -0.10, 0.19), (0.04, 0.76, 0.60), (0.03, -0.45, 0.88), (1, -21)), (0.115, (-0.265, 0.09, 0.035), (-0.05, 0.86, -0.35), (0.0, 0.35, 0.94), (5, -28)),
                    (0.20, (-0.055, -0.155, 0.43), (0.18, -0.12, 0.98), (0.05, -0.98, -0.15), (-17, 6)),
                    (0.30, (0.03, -0.42, 0.33), (0.25, -0.75, 0.60), (0.0, -0.60, -0.80), (-22, 14)), (0.46, (0.0, -0.44, 0.30), (0.22, -0.55, 0.80), (0.0, -0.80, -0.55), (-16, 8)),
                    (0.78, *rest)]
        T = [k[0] for k in keys]
        wrist, points, across, chest = (along_keys(T, [k[i] for k in keys], t) for i in (1, 2, 3, 4))
        return self.grip(wrist, points, across, chest, head=(chest[0] * 0.3 - 1, chest[1] * 0.1), left=self.GUARD if knife else None, off=off)


def dazzled(body, stand, t, seconds):
    """Bent over, the left arm in front of the eyes."""
    a = 2 * np.pi * t / seconds
    P = stand(arms=True)
    C = look(-13 + 2 * np.sin(a), -6 + 4 * np.sin(a + 1), 3 * np.cos(a))
    trunk(body, P, C, look(-30 + 3 * np.sin(2 * a + 0.5), -14 + 5 * np.sin(a)))
    shoulders(P, C, (14, 9), (0, 0))
    size, at0 = body.hip / 0.987, body.P0
    eyes = 0.5 * (body.place(P, "eye_l") + body.place(P, "eye_r"))
    H = P.D["head"]
    hand = H @ carry(at0["middle_01_l"] - at0["hand_l"], at0["pinky_01_l"] - at0["index_01_l"], [-0.93, 0.33, 0.12], [-0.25, -0.85, 0.4])
    wrist = eyes + H @ np.array([0.095, -0.025 + 0.008 * np.sin(2 * a), 0.125]) * size
    body.relax(P)
    fingers = {}
    for f in FINGERS + ("thumb",):
        for i in (1, 2, 3):
            n = f"{f}_0{i}_l"
            fingers[n] = hand @ body.turned(P, "hand_l").T @ P.D[n]
    put_hand(body, P, "l", (np.eye(3), np.zeros(3)), wrist, {"hand_l": hand, **fingers}, C @ np.array([0.9, -0.55, 0.45]))
    return P


KINDS = {"mp5": "long", "m4a1-s": "long", "ak-47": "long", "remington-870": "long", "desert-eagle": "pistol", "glock-18": "pistol", "karambit": "knife", "mallet": "mallet", "radian-model-1": "long"}
