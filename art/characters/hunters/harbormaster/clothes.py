"""The Harbormaster's clothes: how each piece is cut and how it falls."""
import numpy as np
from mathutils import Vector

import cloth as c
import fit
import pbd
import shapes
import skel
import where
from hunters.harbormaster import body as body_
from skinpaint import step

ORDER = [[["jumper"], ["boots", "gloves", "hat"]], [["oilskins"]]]


def stand():
    H = body_.person()
    return H, skel.relaxed(H)


def waist(B):
    """Where the rope is tied."""
    return B["pelvis"][1][2] + 0.075


def collar_top(y, neck):
    """The jumper has a tall ribbed collar."""
    return neck[2] + 0.028 + 0.40 * (y - neck[1])


def arms(names):
    return [i for i, k in enumerate(names) if k.split("_")[0] in ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")]


def jumper(H, B, body, bodies):
    """A heavy cable-knit jumper with long sleeves that end over the gloves."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    neck, w, limb = B["neck_01"][1], B["pelvis"][1], arms(names)
    fingers = [i for i in limb if names[i].split("_")[0] not in ("upperarm", "lowerarm", "hand")]

    def keep(p, q):
        W = skel.weights()[0][q].mean(0)
        if p[2] > collar_top(p[1], neck) or W[fingers].sum() > 0.02:
            return False
        for s in "lr":
            if W[n["lowerarm_" + s]] + W[n["hand_" + s]] > 0.45 and fit.frac(p, B, "lowerarm_" + s) > 0.95:
                return False
        return p[2] > w[2] - 0.02 or W[limb].sum() > 0.5
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    arm = W[:, limb].sum(1)
    along = np.maximum(*(np.where((x[:, 0] > 0) == (s == "l"), fit.frac(x, B, "lowerarm_" + s), -1) for s in "lr"))
    cuff = step(0.72, 0.84, along) * (arm > 0.5)
    flat = c.relax(x, F, 40, 0.6)
    ease = 0.013 + 0.010 * arm + 0.008 * (1 - arm) * step(neck[2] - 0.05, neck[2] - 0.22, x[:, 2]) - 0.009 * cuff - 0.012 * (1 - arm) * step(w[2] + 0.20, w[2] + 0.12, x[:, 2])
    a_ = c.relax(flat + c.normals(flat, F) * ease[:, None], F, 25, 0.6)
    y, F2 = c.even(c.clear(a_, body, 0.008), F, 8200, "jumper")
    x, W, arm, cuff = c.carry(a_, y, x, W, arm, cuff)
    F = F2
    b = c.border(F, len(x))
    collar = step(0.080, 0.050, collar_top(x[:, 1], neck) - x[:, 2]) * step(0.13, 0.10, np.abs(x[:, 0]))
    pin = np.clip(np.maximum.reduce([step(w[2] + 0.050, w[2] + 0.030, x[:, 2]) * (arm < 0.3), 0.90 * collar, 0.75 * cuff, 0.9 * b * (arm > 0.5)]), 0, 1)

    def longer(m, d):  # thick wool: few, soft, deep folds
        a = step(0.18, 0.23, np.abs(m[:, 0]))
        return 1 + (0.030 + 0.075 * a) * np.where(a > 0.5, np.abs(d[:, 0] * 0.55) + np.abs(d[:, 2] * 0.83), np.abs(d[:, 2])) ** 2 + fit.lived(m, 0.10, 0.030, 71)
    z = pbd.drape(y, F, y, pin, bodies, gap=0.0065, scale=longer, steps=120, name="jumper", bend=0.24)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], arm[:, None], cuff[:, None], W], 1), F)
    z, y, pin, arm, cuff, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7], A[:, 8], A[:, 9:]
    z = pbd.drape(z, F, y, pin, bodies, gap=0.0065, scale=longer, steps=45, name="jumper, fine", bend=0.14, self_gap=0.004)
    k = step(0.045, 0.020, collar_top(z[:, 1], neck) - z[:, 2]) * (np.abs(z[:, 0]) < 0.13)
    z = c.relax(c.hem(z, F, 30), F, 12, 0.5, hold=1 - np.maximum(k, cuff))
    return dict(x=z, F=F, W=W, rest=y, arm=arm, cuff=cuff)


def bib_top(p, neck, w):
    """How high the oilskins reach: a tall bib in front, a lower one behind, scooped out under the arms."""
    ax = np.abs(p[..., 0])
    front = step(neck[1] + 0.030, neck[1] - 0.030, p[..., 1])
    high = (neck[2] - 0.150) * front + (neck[2] - 0.215) * (1 - front)
    low = w + 0.085
    return low + (high - low) * step(0.215, 0.125, ax)


def oilskins(H, B, body, bodies):
    """Bib-and-brace oilskin trousers: stiff, roomy, worn over the jumper and outside the boots."""
    names = skel.weights()[1]
    neck, w, knee, limb = B["neck_01"][1], waist(B), B["calf_l"][1][2], arms(names)
    hip = B["pelvis"][1]
    x, F, W = c.surface(H, 1, lambda p, q: 0.118 < p[2] < neck[2] - 0.06 and abs(p[0]) < 0.34 and skel.weights()[0][q].mean(0)[limb].sum() < 0.12)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    flat = c.relax(c.hem(x, F), F, 70, 0.6)
    z_ = x[:, 2]
    ease = 0.024 + 0.022 * step(hip[2] + 0.02, hip[2] - 0.20, z_) + 0.022 * step(knee + 0.16, knee - 0.12, z_)
    n_ = c.normals(flat, F)
    ease = ease * (1 - 0.70 * np.clip(-n_[:, 0] * np.sign(flat[:, 0]), 0, 1) * (z_ < hip[2] - 0.05))  # the width is on the outside, or the legs would rub
    a_ = c.relax(flat + n_ * ease[:, None], F, 90, 0.6)  # cut straight, with no shape of the leg in it
    for s, k in (("l", 1), ("r", -1)):  # relaxing drew the legs in: open them up again, away from each other
        m = (a_[:, 0] * k > 0) & (a_[:, 2] < hip[2])
        J = np.array([B[b + s][1] for b in ("foot_", "calf_", "thigh_")])
        cx, cy = (np.interp(a_[m, 2], J[:, 2], J[:, q]) for q in (0, 1))
        more = 0.26 * step(hip[2] - 0.03, hip[2] - 0.26, a_[m, 2])
        a_[m, 0] += more * (a_[m, 0] - cx + k * 0.062)
        a_[m, 1] += more * (a_[m, 1] - cy - 0.01)
    keep = a_[F].mean(1)
    a_, F, W = c.compact(a_, c.largest(F[keep[:, 2] < bib_top(keep, neck, w)], len(a_)), W)
    a_ = c.hem(a_, F, 40)
    y, F2 = c.even(c.clear(a_, body, 0.010), F, 7600, "oilskins")
    W, = c.carry(a_, y, W)
    F = F2
    y = c.hem(y, F, 20)
    j, q = where.load("harbormaster", "jumper"), where.load("harbormaster", "boots")
    up = q["F"][(q["kind"] == 0)[q["F"]].all(1)]
    trunk = j["arm"] < 0.55
    bodies = [*bodies, pbd.Body(j["x"][trunk], c.normals(j["x"], j["F"])[trunk], reach=0.03), pbd.Body(q["x"][q["kind"] == 0], c.normals(q["x"], up)[q["kind"] == 0], reach=0.03)]
    b = c.border(F, len(y)) > 0
    top = b & (y[:, 2] > w)
    pin = np.where(top & (np.abs(y[:, 0]) > 0.085) & (np.abs(y[:, 0]) < 0.135), 0.95, np.where(top, 0.5, 0))  # the braces hold the corners of the bib
    pin = np.maximum(pin, 0.6 * np.exp(-((y[:, 2] - w) / 0.014) ** 2))  # and the rope the waist
    loose = lambda z: step(w + 0.20, w + 0.03, z)  # the bib hangs flat, the slack is lower down
    longer = lambda m, d: 1 + (0.003 + 0.027 * loose(m[:, 2]) + 0.030 * step(hip[2] - 0.12, knee, m[:, 2]) * step(0.18, 0.28, m[:, 2])) * d[:, 2] ** 2 + 0.03 * np.abs(d[:, 0]) * np.exp(-((m[:, 2] - w) / 0.06) ** 2) + fit.lived(m, 0.11, 0.050, 72) * (0.15 + 0.85 * loose(m[:, 2]))
    z = pbd.drape(y, F, y, pin, bodies, gap=0.0055, scale=longer, steps=120, name="oilskins", bend=0.30)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], W], 1), F)
    z, y, pin, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7:]
    z = pbd.drape(z, F, y, pin, bodies, gap=0.0055, scale=longer, steps=45, name="oilskins, fine", bend=0.20, self_gap=0.004)
    # stiff cloth hangs straight over the chest, it does not follow the shape under it
    k = step(w + 0.09, w + 0.17, z[:, 2]) * step(0.0, -0.05, z[:, 1] - neck[1])
    z = z + k[:, None] * (c.relax(z, F, 160, 0.5) - z)
    z[:, 2] = np.maximum(z[:, 2], 0.004)  # the hems do not touch the ground
    m = k > 0
    z[m] = c.clear(z[m], c.bvh(j["x"], j["F"][trunk[j["F"]].all(1)]), 0.0060)
    return dict(x=z, F=F, W=W, rest=y, pin=pin)


def boots(H, B, body, bodies):
    P, F, K, S = [], [], [], []
    m = 0
    b = c.surface(H, 1)[0]
    for s in "lr":
        for kind, (v, f) in enumerate(shapes.rubber_boot(s, b, tall=0.225, flare=0.004)):
            P.append(v), F.append(f + m), K.append(np.full(len(v), kind)), S.append(np.full(len(v), 1 if s == "l" else -1))
            m += len(v)
    return dict(x=np.concatenate(P), F=np.concatenate(F), kind=np.concatenate(K), side=np.concatenate(S))


def gloves(H, B, body, bodies):
    return fit.gloves(H, B, thick=0.0024, loose=0.0012, start=0.80)


def hat(H, B, body, bodies, nu=120):
    """A knitted watch cap: a turned-up ribbed brim and a loose crown that slumps back a little."""
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    skull = c.bvh(*c.surface(H, 1)[:2])
    o = eyes + (0, 0.090, 0.020)
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    low = np.radians(np.interp(np.abs(np.degrees((th + np.pi) % (2 * np.pi) - np.pi)), [0, 40, 75, 100, 130, 180], [20, 17, 9, 5, -6, -14]))  # the edge: above the brows, over the tops of the ears, down at the back
    rows, kind, up = [], [], []

    def at(e, lift):
        d = np.stack([np.cos(e) * np.sin(th), -np.cos(e) * np.cos(th), np.sin(e)], 1)
        r = np.array([0.25 - skull.ray_cast(Vector(o + q * 0.25), Vector(-q))[3] for q in d])
        for _ in range(8):  # an ear pushes the wool out, it does not poke into it
            r = np.maximum(r, (np.roll(r, 1) + np.roll(r, -1)) / 2)
        for _ in range(6):
            r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
        return o + d * (r + lift)[:, None]
    wob = 0.0012 * np.sin(3 * th + 1) + 0.0008 * np.sin(7 * th)
    high = 0.052 + 0.003 * np.sin(2 * th + 0.6)  # the brim, in metres
    for t, lift in ((0.10, 0.0030), (0.0, 0.0040), (-0.03, 0.0080), (0.02, 0.0125), (0.15, 0.0145), (0.35, 0.0150), (0.60, 0.0150), (0.85, 0.0145), (0.97, 0.0128), (1.00, 0.0100), (0.93, 0.0075)):
        rows.append(at(low + t * high / 0.105, lift + wob)), kind.append(0), up.append(t)
    top = low + 0.93 * high / 0.105
    for t in np.linspace(0.03, 1.0, 16):
        e = top + (np.radians(89.0) - top) * t
        slump = 0.011 * np.sin(np.pi * min(t * 0.62, 1)) + 0.016 * np.exp(-((t - 0.78) / 0.30) ** 2) * step(-0.4, 0.9, -np.cos(th))
        rows.append(at(e, 0.0075 + slump + 0.0014 * np.sin(5 * th + 6 * t) * np.sin(np.pi * t))), kind.append(1), up.append(t)
    x, F = np.concatenate(rows), shapes.grid(nu, len(rows))
    if (c.normals(x, F)[-nu * 5:, 2]).mean() < 0:
        F = F[:, ::-1]
    r = len(rows)
    x = c.relax(x, F, 3, 0.4)
    q, mid = len(x) - nu + np.arange(0, nu, 2), len(x)  # the crown is gathered to a point
    lid = np.stack([q, q + 1, len(x) - nu + (q + 2 - len(x) + nu) % nu, np.full(len(q), mid)], 1)
    x = np.concatenate([x, x[-nu:].mean(0)[None]])
    F = np.concatenate([F, lid])
    if c.normals(x, F)[mid, 2] < 0:
        F[-len(q):] = F[-len(q):, ::-1]
    more = lambda k, last: np.r_[k, last]
    return dict(x=x, F=F, row=more(np.repeat(np.arange(r), nu), r - 1), kind=more(np.repeat(kind, nu), 1), t=more(np.repeat(up, nu), 1.0), theta=more(np.tile(th, r), 0.0))
