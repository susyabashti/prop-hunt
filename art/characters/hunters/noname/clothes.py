"""No Name's clothes: a flat-topped felt hat, a striped shirt, an open vest lined with fleece, straight jeans over low boots, and a wool poncho thrown over his
left shoulder. The poncho is made like a real one: a heavy blanket that hangs over the right arm, and the rest of it lies folded round the shoulders."""
import math

import numpy as np

import cloth as c
import field
import fingers
import fit
import pbd
import shapes
import skel
import tailor
import tex
import where
from hunters.noname import body as body_
from skinpaint import step

# pieces of one row can be made at the same time; a later row needs the earlier ones
ORDER = [[["shirt"], ["vest"], ["boots", "gloves", "hat"]], [["trousers"], ["poncho"], ["scarf"]], [["fold"]]]
ME = "noname"


def waist(B):
    """The middle of the belt."""
    return B["pelvis"][1][2] + 0.046


def hat(H, B, body, bodies, nu=160):
    """A felt hat with a straight crown, flat on top, and a wide brim that is nearly level."""
    a, b, high = 0.091, 0.111, 0.108
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    s, k = np.sin(th), -np.cos(th)  # 0 is the front
    rows = []
    for r in np.linspace(0.04, 1.0, 13):  # the top: a shallow dish with a soft edge
        rim = np.exp(-((r - 0.86) / 0.12) ** 2)
        rows.append(np.stack([a * 0.885 * r * s, b * 0.90 * r * k, high - 0.0065 + 0.0060 * rim - 0.0060 * step(0.90, 1.0, r) + 0.0030 * r * k * -1], 1))
    for t in np.linspace(0.955, 0.0, 14):  # the side of the crown, a little wider at the foot
        w = 1 - 0.105 * t ** 1.15 + 0.012 * np.exp(-((t - 0.03) / 0.06) ** 2)
        rows.append(np.stack([a * w * s, b * w * k, np.full(nu, high * t - 0.006 * t ** 8)], 1))
    wide = 0.101 + 0.003 * np.cos(2 * th)
    n = np.stack([s / a, k / b], 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    for u in np.linspace(0.04, 1, 15):
        x, y = a * s + n[:, 0] * wide * u, b * k + n[:, 1] * wide * u
        lift = 0.019 * np.abs(s) ** 2.2 * u ** 2.2  # a slow rise to both sides
        edge = 0.0075 * step(0.66, 1.0, u)  # and the edge curls up
        dip = -0.014 * np.clip(-k, 0, 1) ** 2 * u ** 1.5 - 0.009 * np.clip(k, 0, 1) ** 2 * u ** 1.5
        rows.append(np.stack([x, y, lift + edge + dip - 0.0035 * np.sin(np.pi * u) + 0.0028 * u * np.sin(3 * th + 0.5) + 0.0020 * u * np.sin(5 * th + 2)], 1))
    P = np.concatenate(rows)
    P += tex.noise(P[None], 22, 8, 2)[0][:, None] * 0.0006
    t, q = math.radians(-5), math.radians(-2.5)
    R = np.array([[1, 0, 0], [0, math.cos(t), -math.sin(t)], [0, math.sin(t), math.cos(t)]]) @ np.array([[math.cos(q), 0, math.sin(q)], [0, 1, 0], [-math.sin(q), 0, math.cos(q)]])
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    return dict(x=P @ R.T + eyes + (0, 0.079, 0.046), F=shapes.grid(nu, len(rows))[:, ::-1], rest=P, row=np.repeat(np.arange(len(rows)), nu), theta=np.tile(th, len(rows)))


def shirt(H, B, body, bodies):
    """A striped cotton work shirt with long sleeves, tucked in. The cuffs are buttoned."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    neck, w = B["neck_01"][1], waist(B)
    limb = [i for i, k in enumerate(names) if k.split("_")[0] in ("upperarm", "lowerarm", *field.HAND)]
    hand = [i for i in limb if names[i].split("_")[0] in field.HAND]

    def keep(p, q):
        W = skel.weights()[0][q].mean(0)
        if p[2] > tailor.neckline(p[1], neck, -0.002) or W[hand].sum() > 0.55:
            return False
        for s in "lr":
            if W[n["lowerarm_" + s]] + W[n["hand_" + s]] > 0.45 and fit.frac(p, B, "lowerarm_" + s) > 0.985:
                return False
        return p[2] > w - 0.06 or W[limb].sum() > 0.5
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    arm = W[:, limb].sum(1)
    along = np.maximum(*(np.where((x[:, 0] > 0) == (s == "l"), fit.frac(x, B, "lowerarm_" + s), -1) for s in "lr"))
    flat = c.relax(x, F, 50, 0.6)
    low = step(w + 0.14, w + 0.02, x[:, 2]) * (1 - arm)
    ease = 0.009 + 0.012 * arm * step(0.90, 0.70, along) + 0.014 * (1 - arm) * step(neck[2] - 0.05, neck[2] - 0.22, x[:, 2]) * (1 - low)
    a_ = c.relax(flat + c.normals(flat, F) * ease[:, None], F, 25, 0.6)
    y, F2 = c.even(c.clear(a_, body, 0.0050), F, 9000, "shirt")
    x, W, arm, along = c.carry(a_, y, x, W, arm, along)
    F = F2
    m = y[F].mean(1)
    v0 = neck[2] - 0.055  # the top button is open
    cut = (m[:, 1] < neck[1]) & (m[:, 2] > v0) & (np.abs(m[:, 0]) < 0.003 + 0.030 * np.clip((m[:, 2] - v0) / 0.055, 0, 1.4) ** 0.8)
    y, F, W, arm, along = c.compact(y, tailor.sound(F[~cut], len(y)), W, arm, along)
    y = tailor.trimmed(y, F, 30)
    b = c.border(F, len(y)) > 0
    from scipy.spatial import cKDTree
    edge = cKDTree(y[b & (y[:, 2] > neck[2] - 0.20) & (np.abs(y[:, 0]) < 0.11)]).query(y)[0]
    pin = np.clip(np.maximum.reduce([step(w + 0.020, w - 0.005, y[:, 2]) * (arm < 0.3), 0.9 * step(0.030, 0.008, edge), 0.9 * step(0.84, 0.91, along) * (arm > 0.5)]), 0, 1)

    def longer(m, d):  # thin cotton: many folds, most of them above the cuff and round the elbow
        a = step(0.18, 0.23, np.abs(m[:, 0]))
        return 1 + (0.045 + 0.100 * a) * np.where(a > 0.5, np.abs(d[:, 0] * 0.55) + np.abs(d[:, 2] * 0.83), np.abs(d[:, 2])) ** 2 + fit.lived(m, 0.065, 0.034, 211)
    z = pbd.drape(y, F, y, pin, bodies, scale=longer, steps=110, name="shirt", bend=0.10)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], arm[:, None], along[:, None], W], 1), F)
    z, y, pin, arm, along, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7], A[:, 8], A[:, 9:]
    z = pbd.drape(z, F, y, pin, bodies, scale=longer, steps=50, name="shirt, fine", bend=0.05, self_gap=0.003)
    return dict(x=tailor.trimmed(z, F, 16), F=F, W=W, rest=y, arm=arm, along=along)


def vest(H, B, body, bodies):
    """Thick suede with the fleece left on inside: open in front, short, with deep armholes."""
    n, w = B["neck_01"][1], waist(B)
    thick = body_.SIZE["upper arm"] / 200 / np.pi

    def cut(m):
        ax, front = np.abs(m[:, 0]), m[:, 1] < n[1] - 0.005
        u = np.clip((m[:, 2] - w - 0.05) / (n[2] - w - 0.05), 0, 1)
        open_ = front & (ax < np.interp(u, [0, 0.10, 0.45, 0.75, 1.0], [0.040, 0.030, 0.030, 0.052, 0.088]))
        nape = ~front & (m[:, 2] > n[2] - 0.010) & (ax < 0.100)
        return tailor.armhole(m, B, thick) | open_ | nape | (ax < 0.100) & (m[:, 2] > n[2] + 0.006) | (m[:, 2] < w + np.where(front, 0.046, 0.050))
    return tailor.vest(H, B, body, bodies, cut, name="vest", out=0.031, gap=0.0185, bend=0.55, longer=0.012, seed=212)


def boots(H, B, body, bodies):
    """Low western boots with a stacked heel. The shape in shapes.py is made round one foot: move it to this one."""
    b, foot = c.surface(H, 1)[0], B["foot_l"][1]
    move, big = np.array([foot[0] - 0.190, foot[1] + 0.004, 0]), 1.02
    leg = (b[b[:, 0] > 0.02] - move) / big
    P, F, K, S, m = [], [], [], [], 0
    for s in "lr":
        for kind, (v, f) in enumerate(shapes.boot(s, leg, tall=0.265)):
            P.append(v * big + move * (1 if s == "l" else -1, 1, 1)), F.append(f + m), K.append(np.full(len(v), kind)), S.append(np.full(len(v), 1 if s == "l" else -1))
            m += len(v)
    return dict(x=np.concatenate(P), F=np.concatenate(F), kind=np.concatenate(K), side=np.concatenate(S))


def gloves(H, B, body, bodies):
    return fingers.gloves(H, B, start=0.90, loose=0.0008)


def trousers(H, B, body, bodies):
    """Old jeans with straight legs that fall over the boots."""
    return tailor.trousers(H, B, body, bodies, where.load(ME, "boots"), top=0.078, count=7600, ease=(0.0070, 0.019, 0.011), folds=(0.032, 0.042), drop=-0.084, slant=0.016, seed=213, leg=(0.071, 0.071, 0.075))


# ---------------------------------------------------------------- the neckerchief

def scarf(H, B, body, bodies, nu=170, nv=40):
    """A square of black cotton, folded into a band, laid low round the neck well clear of the beard, and tied in front. The band is wider than the room it has, so it falls into
    folds; both ends hang from the knot by their own weight. part: 0 = the band, 1 and 2 = the ends."""
    neck = B["neck_01"][1]
    C = np.array([0, neck[1] - 0.020])
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    shirt_ = where.load(ME, "shirt")
    near = lambda x: x[(np.hypot(x[:, 0], x[:, 1] - C[1]) < 0.125) & (np.abs(x[:, 2] - neck[2]) < 0.14)]
    pts = np.concatenate([near(c.surface(H, 1)[0]), near(shirt_["x"][shirt_["arm"] < 0.3])])
    middle = neck[2] + 0.001 - 0.036 * np.cos(th) - 0.003 * np.cos(2 * th)  # low in front, high on the nape
    offs = np.linspace(-0.034, 0.034, 21)
    R = np.array([field.profile(pts, C, middle + q, th, near=0.007) for q in offs])
    R = np.minimum(R, np.median(R, 0) + 0.012)
    for _ in range(4):
        R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
        R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
    put = lambda r, z: np.stack([r * np.sin(th)[None], C[1] - r * np.cos(th)[None], z], -1).reshape(-1, 3)
    X = put(R, middle + offs[:, None])
    N = c.normals(X, shapes.grid(nu, len(offs)))
    N = N * np.sign((N * (X - (0, C[1], 0)) * (1, 1, 0)).sum(1).mean())
    inside = pbd.Body(X, N, reach=0.05)
    v = np.linspace(0, 1, nv)[:, None]
    far = np.abs((th + np.pi) % (2 * np.pi) - np.pi)
    gather = 1 - 0.55 * np.exp(-(far / 0.30) ** 2)
    half = (0.0250 + 0.0020 * np.sin(2 * th + 0.8)) * gather
    z = middle + half * (2 * v - 1)
    wave = 2 * np.pi * (3.1 * v + 0.50 * np.sin(th + 0.5) * v + 0.20 * np.sin(2 * th + 1.7 + 3 * v) + 0.10 * np.sin(5 * th + 6 * v))  # folds that run round him slantwise
    base = np.array([np.interp(z[:, k] - middle[k], offs, R[:, k]) for k in range(nu)]).T
    roll = np.sqrt(np.clip(1 - (2 * v - 1) ** 2, 0, 1))  # the band is a flat roll: thick in the middle, and its edges turn in to the neck
    r = base + 0.0045 + 0.0080 * roll + 0.0078 * (0.8 + 0.3 * np.sin(3 * th + 4 * v)) * (1 + np.sin(wave)) / 2
    P = put(r, z)
    F = shapes.grid(nu, nv)
    if (c.normals(P, F) * (P - (0, C[1], 0)) * (1, 1, 0)).sum() < 0:
        F = F[:, ::-1]
    pin = np.maximum(0.9 * np.exp(-(np.repeat(far[None], nv, 0).ravel() / 0.10) ** 2), 0.50 * np.clip(-np.sin(wave).ravel(), 0, 1) ** 6)
    pin = np.maximum(pin, 0.7 * (np.repeat(np.minimum(v, 1 - v)[:, 0], nu) < 0.03))
    x = pbd.drape(P, F, P, pin, [inside], gap=0.0020, steps=60, iters=12, bend=0.07, shear=0.25, friction=0.6, self_gap=0.0022, gravity=2.0, name="neckerchief")
    x = c.relax(x, F, 2, 0.4)
    # the two ends, gathered in the knot and open below it
    d = np.array([0, -1.0, 0])
    knot_ = np.array([0.004, C[1] - np.interp(0, th, R[10]) - 0.0135, middle[0] - 0.001])
    sx, sN = shirt_["x"], c.normals(shirt_["x"], shirt_["F"])
    b, bF, _ = c.surface(H, 1)
    parts, faces, part, rests, m0 = [x], [F], [np.zeros(len(x))], [P], len(x)
    flat = []
    for j, (long, wide, lean, off) in enumerate(((0.058, 0.058, 0.34, 0.006), (0.050, 0.052, -0.42, -0.006))):
        n, m = 20, 20
        u, t = np.meshgrid(np.linspace(-1, 1, n), np.linspace(0, 1, m))
        ph = np.pi * 1.6 * (u + 0.2 * np.sin(2.6 * u + 1 + 2 * j)) + 0.8 * j + 0.5 * t
        room = 0.0065 + 0.0125 * t ** 0.8
        tip = long * (1 - 0.42 * np.abs(u - 0.25 * (1 - 2 * j)) ** 1.3)  # a corner of the square
        amp = np.sqrt(np.maximum((wide / 2) ** 2 - room ** 2, 0)) / (1.6 * 2) * 0.55
        q = knot_ + np.array([1.0, 0, 0]) * (off + u * room + lean * tip * t)[..., None] + d * (0.001 + 0.003 * (1 - j) + amp * np.sin(ph) * np.minimum(1, 0.25 + 2 * t))[..., None] - np.array([0, 0, 1.0]) * (0.006 + t * tip)[..., None]
        q, f = q.reshape(-1, 3), shapes.grid(n, m, closed=False)
        rest = np.stack([(u * wide / 2 * (0.35 + 0.65 * t ** 0.5)).ravel(), (t * tip).ravel(), np.zeros(n * m)], 1)
        y = pbd.drape(q, f, rest, step(0.16, 0.04, t).ravel(), [pbd.Body(sx, sN, reach=0.03), pbd.Body(b, c.normals(b, bF), reach=0.03), *flat], gap=0.0035, steps=70, iters=16, bend=0.14, shear=0.25, friction=0.4, self_gap=0.0024, gravity=1.5, seed=j, name=f"end {j}")
        ny = c.normals(y, f)
        if (ny @ d).mean() < 0:
            f, ny = f[:, ::-1], -ny
        flat.append(pbd.Body(c.relax(y, f, 20, 0.5) + d * 0.002, ny, reach=0.012))
        parts.append(y), faces.append(f + m0), part.append(np.full(len(y), j + 1)), rests.append(rest + knot_)
        m0 += len(y)
    return dict(x=np.concatenate(parts), F=np.concatenate(faces), rest=np.concatenate(rests), part=np.concatenate(part), knot=knot_, size=np.array([nu, nv]),
                v=np.r_[np.repeat(v[:, 0], nu), np.zeros(m0 - nu * nv)], th=np.r_[np.tile(th, nv), np.zeros(m0 - nu * nv)])


# ---------------------------------------------------------------- the poncho

ANG = np.linspace(-np.pi, np.pi, 241)[:-1]  # 0 in front, + to his left


class Mantle:
    """What a blanket over the shoulders lies on: at every height the body, the clothes and the arms, with a taut line round them."""

    def __init__(self, H, B, left, right, slope=0.0005, even=8):
        """left, right = how much of each arm is under it: for the front and the back of the left arm, and for the right one. In lengths of the upper arm; past 1 it is the forearm.
        slope = how much it closes in again below the widest place, for each 6 mm of height: a number, or one for each angle of ANG."""
        neck = B["neck_01"][1]
        names = skel.weights()[1]
        X = []
        for k in ("body", "shirt", "vest"):
            if k == "body":
                x, _, W = c.surface(H, 1)
            else:
                d = where.load(ME, k)
                x, W = d["x"], d["W"]
            arm = {s: W[:, [i for i, q in enumerate(names) if q.endswith("_" + s) and q.split("_")[0] in ("upperarm", "lowerarm", *field.HAND)]].sum(1) > 0.5 for s in "lr"}
            far = {s: np.where(W[:, [i for i, q in enumerate(names) if q.endswith("_" + s) and q.split("_")[0] in ("lowerarm", *field.HAND)]].sum(1) > 0.5, 1 + fit.frac(x, B, "lowerarm_" + s), fit.frac(x, B, "upperarm_" + s)) for s in "lr"}
            back = x[:, 1] > np.interp(far["l"], [0, 1], [B["upperarm_l"][1][1], B["lowerarm_l"][1][1]])
            ok = ~arm["l"] & ~arm["r"] | arm["l"] & (far["l"] < np.where(back, left[1], left[0])) | arm["r"] & (far["r"] < right)
            X.append(x[ok & (x[:, 2] < neck[2] + 0.055) & (x[:, 2] > 0.60)])
        X = np.concatenate(X)
        self.C = np.array([-0.02, neck[1] + 0.012])
        self.z = np.arange(neck[2] + 0.045, 0.66, -0.006)
        R = np.array([field.profile(X, self.C, z, ANG, near=0.009) for z in self.z])
        for i in range(1, len(R)):  # cloth hangs straight down from the widest place, or a little inwards
            R[i] = np.maximum(R[i], R[i - 1] - slope)
        for _ in range(even):
            R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
            R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
        self.R = R
        d = np.hypot(np.diff(R, axis=0), np.diff(self.z)[:, None])
        self.S = np.concatenate([np.zeros((1, len(ANG))), np.cumsum(d, 0)])  # length along the cloth from the neck

    def _look(self, T, th, k):
        """T at the angle th and the (broken) row k."""
        from scipy.ndimage import map_coordinates
        j = (np.mod(th + np.pi, 2 * np.pi)) / (2 * np.pi) * len(ANG)
        return map_coordinates(np.concatenate([T, T[:, :2]], 1), [np.clip(k, 0, len(T) - 1), j], order=1)

    def length(self, th, z):
        """How long the cloth is from the neck down to the height z."""
        return self._look(self.S, th, (self.z[0] - z) / 0.006)

    def at(self, th, s, out=0.0):
        """The place at the angle th and s metres from the neck, `out` metres off. Arrays of the same shape."""
        th, s = np.broadcast_arrays(th, s)
        lo, hi = np.zeros(s.shape), np.full(s.shape, len(self.z) - 1.0)
        for _ in range(18):
            mid = (lo + hi) / 2
            less = self._look(self.S, th.ravel(), mid.ravel()).reshape(s.shape) < s
            lo, hi = np.where(less, mid, lo), np.where(less, hi, mid)
        k = lo.ravel()
        q = lambda e: self._look(self.R, th.ravel(), np.clip(k + e, 0, len(self.z) - 1)).reshape(s.shape)
        r, z = q(0), self.z[0] - lo * 0.006
        dr, dz = q(2) - q(-2), -0.024
        ln = np.hypot(dr, dz)
        r, z = r + out * -dz / ln, z + out * dr / ln
        return np.stack([self.C[0] + r * np.sin(th), self.C[1] - r * np.cos(th), z], -1)


# how the blanket hangs, from its front edge (0) round his right arm and his back to the edge behind his left arm (1):
# the angle where each thread leaves the fold round the shoulders, the angle where it ends, and how high above the ground (on a man with hips at 1.036 m)
U = (0.0, 0.07, 0.18, 0.30, 0.42, 0.50, 0.60, 0.80, 1.0)
FROM = (62, 36, -4, -45, -84, -106, -134, -192, -246)
TO = (-42, -50, -66, -88, -108, -121, -137, -190, -243)
LOW = (1.000, 0.945, 1.010, 1.060, 1.000, 0.900, 0.765, 1.010, 1.255)


def poncho(H, B, body, bodies, nu=176, nv=74):
    """The part of the blanket that hangs."""
    M = Mantle(H, B, (0.0, 0.42), 1.72)
    u = np.linspace(0, 1, nu)
    soft = lambda v: np.convolve(np.pad(np.interp(u, U, v), 6, mode="reflect", reflect_type="odd"), np.ones(13) / 13, "valid")
    a0, a1 = np.radians(soft(FROM)), np.radians(soft(TO))
    low = np.interp(u, U, LOW)
    low = np.convolve(np.pad(low, 2, mode="reflect", reflect_type="odd"), np.ones(5) / 5, "valid") + B["pelvis"][1][2] - 1.036
    end = M.length(a1, low)
    s0 = 0.095
    q = np.linspace(0, 1, nv)[:, None]
    th = a0 + (a1 - a0) * q ** np.interp(u, [0, 0.10, 0.25], [0.58, 0.75, 0.92])  # the front edge soon turns away to his right
    s = s0 + (end - s0) * q
    free = step(0.20, 0.38, s)
    wave = 0.60 * np.sin(u * 44 + 0.7 * np.sin(u * 9)) + 0.40 * np.sin(u * 27 + 1.3)
    wave = wave * (1 - 0.75 * np.exp(-((u - 0.40) / 0.13) ** 4))  # smooth over the elbow
    P = M.at(th, s, 0.0085 + free * (0.012 + 0.036 * wave * step(0.0, 0.10, u)))
    P = P.reshape(-1, 3)
    F = shapes.grid(nu, nv, closed=False)
    if (c.normals(P, F) * (P - (*M.C, 0)) * (1, 1, 0)).sum() < 0:
        F = F[:, ::-1]
    layers = [*bodies]
    for k in ("shirt", "vest"):
        d = where.load(ME, k)
        layers.append(pbd.Body(d["x"], c.normals(d["x"], d["F"]), reach=0.05))
    Q = np.repeat(q[:, 0], nu)
    pin = np.maximum(step(0.10, 0.03, Q), 0.17 + 0.12 * step(0.24, 0.12, Q))  # held a little all over: a blanket that slips from the arm is a heap on the ground
    longer = lambda m, d: 1 + 0.012 * (1 - d[:, 2] ** 2) + fit.lived(m, 0.13, 0.022, 221)
    start = P.copy()
    for tree in [body, *(c.bvh(d["x"], d["F"]) for d in (where.load(ME, k) for k in ("shirt", "vest")))]:
        start = c.clear(start, tree, 0.007)
    x = pbd.drape(start, F, P, pin, layers, gap=0.0075, scale=longer, steps=45, iters=10, bend=0.30, self_gap=0.008, name="poncho", gravity=1.0)
    x = c.relax(x, F, 5, 0.5)
    u_, soft_ = np.tile(u, nv), c.relax(x, F, 110, 0.5)  # no dimples where it is stretched from the arm to the body
    k = np.maximum(np.exp(-((u_ - 0.07) / 0.06) ** 4 - ((Q - 0.72) / 0.16) ** 4), np.exp(-((u_ - 0.50) / 0.10) ** 4 - ((Q - 0.68) / 0.20) ** 4))
    x = x + (soft_ - x) * 0.95 * k[:, None]
    return dict(x=x, F=F, rest=P, q=Q, u=np.tile(u, nv), s=s.ravel(), low=np.tile(end, nv))


def fold(H, B, body, bodies, nu=236, nv=64):
    """The rest of the blanket, folded over and laid round the shoulders: thick wool in long soft folds that run round him slantwise and sink by their own weight."""
    M = Mantle(H, B, (0.34, 0.34), 0.34, slope=0.0060 * np.exp(-((ANG - np.radians(90)) / 0.80) ** 4), even=20)  # it lies close on his left arm
    th = np.linspace(-np.pi, np.pi, nu, endpoint=False)
    ring = M.at(np.r_[th, np.pi], np.full(nu + 1, 0.17))  # as many threads over each arm as its share of the way round
    way = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1) + 0.0022)]
    th = np.interp(np.linspace(0, way[-1], nu, endpoint=False), way, np.r_[th, np.pi])
    deg = np.degrees(th)
    neck = B["neck_01"][1]
    # its lower edge: level across the chest and the back, lower over the arms
    low = np.interp(deg, [-180, -140, -95, -60, -25, 0, 25, 55, 90, 140, 180], [-0.096, -0.104, -0.136, -0.130, -0.106, -0.098, -0.104, -0.122, -0.134, -0.112, -0.096]) + neck[2]
    for _ in range(6):
        low = (np.roll(low, 1) + 2 * low + np.roll(low, -1)) / 4
    end = M.length(th, low)
    first = 0.050 + 0.037 * np.cos(th) + 0.014 * np.clip(np.cos(th), 0, 1) ** 3
    q = np.linspace(0, 1, nv)[:, None]
    s = first + (end - first) * q
    wave = 2 * np.pi * (2.25 * q + 0.42 * np.sin(th + 0.9) * (0.3 + q) + 0.16 * np.sin(2 * th + 2.0 + 2 * q) + 0.06 * np.sin(5 * th + 5 * q) + 0.30)
    deep = 0.0120 * (0.72 + 0.34 * np.sin(2 * th + 0.4 + 3 * q)) * step(0.0, 0.10, q) * step(1.0, 0.86, q)
    thick = 0.0125 + 0.0085 * np.exp(-((q - 0.06) / 0.07) ** 2) + deep * (1 + np.sin(wave)) / 2 * 1.5 + 0.0030 * np.exp(-((q - 0.95) / 0.06) ** 2)
    hull, F = M.at(np.broadcast_to(th, s.shape), s, 0.0).reshape(-1, 3), shapes.grid(nu, nv)
    under = [c.bvh(d["x"], d["F"]) for d in (where.load(ME, k) for k in ("shirt", "vest"))]
    for soft in (70,):  # a blanket has no corners where an arm begins
        ring = hull.reshape(nv, nu, 3)
        for _ in range(soft):
            ring = (np.roll(ring, 1, 1) + 2 * ring + np.roll(ring, -1, 1)) / 4
        hull = ring.reshape(-1, 3)
    hull = c.relax(hull, F, 4, 0.5)
    out = lambda x, F: (c.normals(x, F)[5 * nu:9 * nu] * (x[5 * nu:9 * nu] - (*M.C, 0)) * (1, 1, 0)).sum() > 0
    if not out(hull, F):
        F = F[:, ::-1]
    hN = c.normals(hull, F)
    G = (hull + hN * thick.reshape(-1, 1)).reshape(nv, nu, 3)
    x = G.reshape(-1, 3)
    pin = np.maximum.reduce([np.repeat(step(0.05, 0.0, q[:, 0]), nu) * 0.8, 0.30 * np.clip(-np.sin(wave).ravel(), 0, 1) ** 5, np.full(len(x), 0.03)]) * (1 - 0.95 * np.tile(np.exp(-((np.degrees(th) - 88) / 50) ** 4), nv) * np.repeat(step(0.35, 0.70, q[:, 0]), nu))  # over his left arm it hangs free
    stiff = ~((np.abs(np.tile(np.degrees(th), nv) - 88) < 62) & (np.repeat(q[:, 0], nu) > 0.30))
    y = pbd.drape(x, F, x, pin, [pbd.Body(hull[stiff], hN[stiff], reach=0.03), *(pbd.Body(d["x"], c.normals(d["x"], d["F"]), reach=0.05) for d in (where.load(ME, k) for k in ("shirt", "vest", "poncho")))], gap=0.0075, scale=lambda m, d: 1 + fit.lived(m, 0.11, 0.030, 231), steps=100, iters=10, bend=0.26, shear=0.30, friction=0.6, self_gap=0.0070, gravity=1.6, name="fold")
    y = c.relax(y, F, 2, 0.4)
    p_ = where.load(ME, "poncho")
    under.append(c.bvh(p_["x"], p_["F"]))

    def even(y, times, from_, to):
        """Smoother along the hem, more so further down: thick wool makes no small hooks."""
        ring = y.reshape(nv, nu, 3)
        for _ in range(times):
            ring = (np.roll(ring, 1, 1) + 2 * ring + np.roll(ring, -1, 1)) / 4
        return y + (ring.reshape(-1, 3) - y) * np.repeat(step(from_, to, q[:, 0]), nu)[:, None]
    y = even(even(y, 9, -1.0, -0.5), 110, 0.55, 0.95)
    # over his left arm the hem lies on the sleeve, so that it goes with the arm and does not stand off like a cape
    from scipy.spatial import cKDTree
    d_ = where.load(ME, "shirt")
    arm_ = d_["x"][d_["arm"] > 0.6]
    aN = c.normals(d_["x"], d_["F"])[d_["arm"] > 0.6]
    far, i = cKDTree(arm_).query(y)
    hug = step(0.45, 0.95, np.repeat(q[:, 0], nu)) * np.exp(-((np.tile(np.degrees(th), nv) - 88) / 62) ** 4) * (y[:, 0] > 0.15)
    y = y + (arm_[i] + aN[i] * 0.0110 - y) * (0.85 * hug * step(0.011, 0.030, far) * step(0.16, 0.09, far))[:, None]
    for times, soft in ((40, 4), (14, 2), (5, 1)):
        for tree in under:
            away = c.clear(y, tree, 0.0035) - y
            y = y + even(away, 6, -1.0, -0.5)  # a push here lifts the wool beside it too, or the edge of the poncho below would pleat it
        y = c.relax(even(even(y, 4, -1.0, -0.5), times, 0.60, 0.90), F, soft, 0.5)
    # the inside of the roll, and the lower edge turned under
    Y = y.reshape(nv, nu, 3)
    a_, b_ = M.at(th, first - 0.004, 0.009), M.at(th, first + 0.004, 0.002)
    d_, e_ = Y[-1] - (Y[-1] - Y[-2]) * 0.4 - hN[-nu:] * 0.0045, Y[-4] - hN[-nu:] * 0.0060
    P = np.concatenate([b_[None], a_[None], Y, d_[None], e_[None]])
    x, F = P.reshape(-1, 3), shapes.grid(nu, len(P))
    if not out(x, F):
        F = F[:, ::-1]
    v = np.r_[-0.06, -0.03, q[:, 0], 1.03, 1.06]
    return dict(x=x, F=F, rest=np.concatenate([b_, a_, G.reshape(-1, 3), d_, e_]), v=np.repeat(v, nu), theta=np.tile(th, len(P)), s=np.concatenate([first, first, s.ravel(), end, end]))
