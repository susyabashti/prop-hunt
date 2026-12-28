"""How the karambit swings on the first finger. The finger goes through the ring, so the knife is a pendulum whose pivot
moves with the hand: it turns because the hand throws or circles it, and because of its own weight. Nothing turns it
by itself."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation

from roster.keys import VIEW

GRAVITY = 9810.0  # mm/s², down in the picture
STEP = 1 / 240
CHANNELS = ("x", "y", "z", "yaw", "pitch", "roll")


class Knife:
    def __init__(self, name, grip, ring, middle, spread=55.0):
        """grip, ring: the sockets of those names. middle: the knife's centre of mass. spread: its radius of gyration about
        that, in mm. All in the knife's own axes; the finger lies along x."""
        eye = np.eye(4)
        eye[:3, :3] = Rotation.from_euler("YXZ", VIEW[name]["turn"], degrees=True).as_matrix()
        eye[:3, 3] = VIEW[name]["eye"]
        self.base = np.linalg.inv(eye)
        self.grip, self.ring, self.middle = (np.array(p, float) for p in (grip, ring, middle))
        self.pivot = (self.base @ np.append(self.grip, 1))[:3]
        r = self.middle - self.ring
        self.arm = r / np.linalg.norm(r)
        self.length = (r @ r + spread ** 2) / np.linalg.norm(r)  # of the simple pendulum that swings the same

    def hand(self, weapon):
        """t -> where the keys of the weapon have it at that moment, as a matrix from its own axes to the picture's."""
        track = PchipInterpolator([t for t, _ in weapon], np.array([[k[c] for c in CHANNELS] for _, k in weapon], float), axis=0)

        def at(t):
            d = track(min(max(t, weapon[0][0]), weapon[-1][0]))
            move, turn, back = np.eye(4), np.eye(4), np.eye(4)
            move[:3, 3], back[:3, 3] = self.pivot + d[:3], -self.pivot
            turn[:3, :3] = Rotation.from_euler("YXZ", d[3:], degrees=True).as_matrix()
            return move @ turn @ back @ self.base
        return at

    def swing(self, weapon, t0, t1, angle=0.0, speed=0.0, damping=1.6):
        """The knife let swing round the finger from t0 to t1, starting at this angle (degrees) and speed (degrees a
        second) while the hand does what the keys of the weapon say: [(t, angle)], sixty a second."""
        at = self.hand(weapon)
        times = t0 + np.arange(int(round((t1 - t0) / STEP)) + 1) * STEP
        frames = [at(t) for t in times]
        soft = lambda v: np.convolve(np.pad(v, 4, "edge"), np.ones(9) / 9, "valid")  # flesh takes the corners off
        where = np.array([(M @ np.append(self.ring, 1))[:3] for M in frames])
        pull = np.stack([soft(np.gradient(np.gradient(where[:, i], STEP), STEP)) for i in range(3)], 1)
        rolled = np.unwrap([Rotation.from_matrix(M[:3, :3] @ frames[0][:3, :3].T).as_rotvec() @ M[:3, 0] for M in frames])  # the finger's own turn
        rolled = soft(np.gradient(np.gradient(rolled, STEP), STEP))
        th, om, out = np.radians(angle), np.radians(speed), []
        for i, t in enumerate(times):
            M = frames[i]
            if i % 4 == 0 or i == len(times) - 1:
                out.append((round(float(t), 4), float(np.degrees(th))))
            arm = M[:3, :3] @ Rotation.from_rotvec([th, 0, 0]).apply(self.arm)
            om += STEP * (np.cross(arm, np.array((0, -GRAVITY, 0)) - pull[i]) @ M[:3, 0] / self.length - damping * om - rolled[i])
            th += STEP * om
        return out

    def flick(self, release, catch, t0, span, before=.14, after=.08):
        """How the hand must go to throw the knife at t0 so that it comes down span seconds later where the pose `catch` has
        it: keys of the weapon around t0. At t0 the hand, and the knife in it, move and turn exactly as the knife then flies.
        release: the pose at t0. before, after: how long the hand takes to get up to that speed, and to stop."""
        at = lambda pose: self.hand([(0, pose), (1, pose)])(0)
        start, end = at(release), at(catch)
        held = np.append(self.middle, 1)
        a, b = (start @ held)[:3], (end @ held)[:3]
        speed = (b - a) / span - np.array((0, -GRAVITY, 0)) * span / 2
        spin = (Rotation.from_matrix(end[:3, :3]) * Rotation.from_matrix(start[:3, :3]).inv()).as_rotvec() / span
        rest = (self.base @ held)[:3] - self.pivot
        keys, last = [], np.array([release[c] for c in ("yaw", "pitch", "roll")], float)
        for tau in np.arange(-round(before * 60), round(after * 60) + 1) / 60:
            d = before if tau < 0 else after
            gone = (tau + d / np.pi * np.sin(np.pi * tau / d)) / 2  # fastest at the throw itself
            turn = Rotation.from_rotvec(spin * gone) * Rotation.from_matrix(start[:3, :3]) * Rotation.from_matrix(self.base[:3, :3]).inv()
            euler = turn.as_euler("YXZ", degrees=True)
            last = euler + 360 * np.round((last - euler) / 360)
            move = a + speed * gone - self.pivot - turn.apply(rest)
            keys.append((round(float(t0 + tau), 4), dict(zip(CHANNELS, map(float, (*move, *last))))))
        return keys

    def toss(self, weapon, t0, t1, angle, more=0):
        """The knife thrown from the hand at t0 and caught at t1: its middle falls freely in between, and it turns at an even
        speed about one axis, from how it lay in the hand (at this angle round the finger) to how the hand has it at t1.
        more: whole turns on top of that, the same way round. Spin keys, sixty a second."""
        at = self.hand(weapon)
        held = Rotation.from_euler("X", angle, degrees=True)
        start, end = at(t0), at(t1)
        inside = self.ring + held.apply(self.middle - self.ring)  # the middle, in the hand
        a, b = (start @ np.append(inside, 1))[:3], (end @ np.append(inside, 1))[:3]
        span, down = t1 - t0, np.array((0, -GRAVITY, 0))
        first = (b - a) / span - down * span / 2
        was = Rotation.from_matrix(start[:3, :3]) * held
        turned = (Rotation.from_matrix(end[:3, :3]) * was.inv()).as_rotvec()
        turned = turned * (1 + more * 2 * np.pi / np.linalg.norm(turned))
        keys, last = [], np.array((0.0, angle, 0.0))
        frames = int(round(span * 60))
        for i in range(frames + 1):
            u = span * i / frames
            M = at(t0 + u)
            middle = a + first * u + down * u * u / 2
            world = Rotation.from_rotvec(turned * u / span) * was
            turn = (Rotation.from_matrix(M[:3, :3]).inv() * world)
            yaw, pitch, roll = turn.as_euler("YXZ", degrees=True)
            # the same turn has two names, each to within whole circles: the one nearest the last
            names = [np.array((yaw, pitch, roll)), np.array((yaw + 180, 180 - pitch, roll + 180))]
            names = [n + 360 * np.round((last - n) / 360) for n in names]
            last = min(names, key=lambda n: np.abs(n - last).sum())
            here = (np.linalg.inv(M) @ np.append(middle, 1))[:3]
            shift = here - self.ring - turn.apply(self.middle - self.ring)
            keys.append((round(float(t0 + u), 4), dict(x=float(shift[0]), y=float(shift[1]), z=float(shift[2]),
                                                       yaw=float(last[0]), pitch=float(last[1]), roll=float(last[2]))))
        return keys
