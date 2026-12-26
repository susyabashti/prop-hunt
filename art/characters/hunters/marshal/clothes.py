"""The Marshal's clothes: how each piece is cut and how it falls."""
import numpy as np

import cloth as c
import fit
import pbd
import shapes
import skel
import where
from hunters.marshal import body as body_
from skinpaint import step

# pieces of one row can be made at the same time; a later row needs the earlier ones
ORDER = [[["shirt"], ["jeans"], ["vest", "hat", "boots", "gloves"]], [["scarf", "belt"]]]
WAIST = stand_z = None  # set when the outfit is put together

def stand():
    H = body_.person()
    B = skel.relaxed(H)
    return H, B


def collar_top(y, neck):
    """The band collar closes round the neck: low in front, higher at the back."""
    return neck[2] - 0.012 + 0.42 * (y - neck[1])


def shirt(H, B, body, bodies):
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    neck, waist = B["neck_01"][1], B["pelvis"][1]

    def keep(p, q):
        W = skel.weights()[0][q].mean(0)
        if p[2] > collar_top(p[1], neck):
            return False
        for s in "lr":
            if W[n["lowerarm_" + s]] + W[n["hand_" + s]] > 0.45 and fit.frac(p, B, "lowerarm_" + s) > 0.36:
                return False
            if W[n["hand_" + s]] > 0.3 or any(W[n[f + s]] > .2 for f in ("thumb_01_", "index_01_", "middle_01_", "ring_01_", "pinky_01_")):
                return False
        return p[2] > waist[2] - 0.06
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    arm = W[:, [n[k] for k in ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r")]].sum(1)
    low = step(waist[2] + 0.10, waist[2] - 0.02, x[:, 2]) * (1 - arm)
    flat = c.relax(x, F, 40, 0.6)
    N = c.normals(flat, F)
    ease = 0.010 + 0.017 * arm + 0.018 * (1 - arm) * step(neck[2] - 0.05, neck[2] - 0.22, x[:, 2]) * (1 - low)
    y = c.relax(flat + N * ease[:, None], F, 25, 0.6)
    y = c.clear(y, body, 0.005)
    y, F2 = c.even(y, F, 9000, "shirt")
    x, W, arm, low = c.carry(c.relax(flat + N * ease[:, None], F, 25, 0.6), y, x, W, arm, low)
    F = F2
    collar = step(0.055, 0.030, collar_top(x[:, 1], neck) - x[:, 2]) * step(0.12, 0.09, np.abs(x[:, 0]))
    b = c.border(F, len(x))
    cuff = np.zeros(len(x))
    for s in "lr":
        t = fit.frac(x, B, "lowerarm_" + s)
        cuff = np.maximum(cuff, step(0.26, 0.34, t) * (W[:, n["lowerarm_" + s]] > 0.3))
    shoulder = step(0.03, 0.0, np.abs(x[:, 1] - neck[1])) * step(neck[2] - 0.10, neck[2] - 0.03, x[:, 2]) * 0.0
    pin = np.clip(np.maximum.reduce([step(waist[2] + 0.015, waist[2] - 0.005, x[:, 2]) * (arm < 0.3), 0.85 * collar, 0.6 * cuff * b, shoulder]), 0, 1)
    def longer(m, d):  # extra length down the body and along the sleeves makes the folds
        a = step(0.17, 0.22, np.abs(m[:, 0]))
        along = np.where(a > 0.5, np.abs(d[:, 0] * 0.55) + np.abs(d[:, 2] * 0.83), np.abs(d[:, 2])) ** 2
        return 1 + (0.040 + 0.095 * a) * along + fit.lived(m, 0.07, 0.030, 1)
    z = pbd.drape(y, F, y, pin, bodies, scale=longer, steps=120, name="shirt", bend=0.10)
    if True:
        A, F = c.catmull(np.concatenate([z, y, pin[:, None], arm[:, None], W], 1), F)
        z, y, pin, arm, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7], A[:, 8:]
        z = pbd.drape(z, F, y, pin, bodies, scale=longer, steps=60, name="shirt, fine", bend=0.05, self_gap=0.003)
        top = step(0.045, 0.020, collar_top(z[:, 1], neck) - z[:, 2]) * (np.abs(z[:, 0]) < 0.12)
        z = c.relax(c.hem(z, F, 30), F, 15, 0.5, hold=1 - top)  # an even band round the neck
    return dict(x=z, F=F, W=W, rest=y, pin=pin, arm=arm)


def jeans(H, B, body, bodies):
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    waist = B["pelvis"][1]

    def keep(p, q):
        return p[2] < waist[2] + 0.035 and p[2] > 0.085 and abs(p[0]) < 0.32 and skel.weights()[0][q].mean(0)[[n[k] for k in ("hand_l", "hand_r", "lowerarm_l", "lowerarm_r")]].sum() < 0.1 and p[2] > 0.085
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    flat = c.relax(x, F, 40, 0.6)
    N = c.normals(flat, F)
    knee = B["calf_l"][1][2]
    # a straight cut: close at the hips, a hand's width of room at the knee, full down to the boots, less where the legs meet
    leg = step(waist[2] - 0.08, waist[2] - 0.24, x[:, 2])
    inner = np.clip(-N[:, 0] * np.sign(x[:, 0]), 0, 1) * step(knee, waist[2] - 0.20, x[:, 2])
    ease = 0.007 + (0.011 * leg + 0.010 * step(knee + 0.22, knee + 0.02, x[:, 2])) * (1 - 0.6 * inner) - 0.026 * step(0.40, 0.325, x[:, 2])
    y = c.relax(flat + N * ease[:, None], F, 30, 0.6)
    y = c.clear(y, body, 0.004)
    z, F2 = c.even(y, F, 6500, "jeans")
    x, W = c.carry(y, z, x, W)
    y, F = z, F2
    pin = np.maximum(step(waist[2] + 0.005, waist[2] + 0.025, x[:, 2]), step(0.335, 0.300, x[:, 2]))  # held by the belt and inside the boots
    longer = lambda m, d: 1 + (0.045 + 0.050 * step(waist[2] - 0.15, knee, m[:, 2]) + 0.110 * np.exp(-((m[:, 2] - 0.41) / 0.07) ** 2)) * d[:, 2] ** 2 + fit.lived(m, 0.075, 0.055, 2)
    z = pbd.drape(y, F, y, pin, bodies, scale=longer, steps=120, name="jeans", bend=0.10)
    if True:
        A, F = c.catmull(np.concatenate([z, y, pin[:, None], W], 1), F)
        z, y, pin, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7:]
        z = pbd.drape(z, F, y, pin, bodies, scale=longer, steps=60, name="jeans, fine", bend=0.06, self_gap=0.003)
    return dict(x=z, F=F, W=W, rest=y, pin=pin)


def hat(H, B, body, bodies):
    e = (H.joint("l-eye") + H.joint("r-eye")) / 2
    x, F, info = shapes.hat(e + (0, 0.077, 0.058), 0.079, 0.099, tilt=-5)
    return dict(x=x, F=F, rest=info["local"], row=info["row"], theta=info["theta"])


def scarf(H, B, body, bodies):
    n = B["neck_01"][1]
    s = where.load("marshal", "shirt")
    under = [*bodies, pbd.Body(s["x"], c.normals(s["x"], s["F"]))]
    x, F, info = shapes.neckerchief(((0, n[1] - 0.018, n[2] + 0.022), 0.068, 0.078), under)
    v = where.load("marshal", "vest")
    line = v["x"][c.border(v["F"], len(v["x"]))]
    line = line[(line[:, 2] > n[2] - 0.06) & (np.abs(line[:, 0]) < 0.115)]
    x = shapes.settle(c.relax(x, F, 3, 0.5), info["q"], under, line, np.array([0, n[1] - 0.018]))
    return dict(x=x, F=F, rest=info["rest"], q=info["q"], theta=info["theta"])


def vest(H, B, body, bodies):
    """A leather waistcoat over the shirt: open neck in a deep V, closed below with buttons, points at the front."""
    n, w = B["neck_01"][1], B["pelvis"][1]
    names = skel.weights()[1]
    arm = [names.index(k) for k in ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r")]
    flat, F, W = fit.torso(H, B)
    y = c.relax(flat + c.normals(flat, F) * 0.024, F, 25, 0.6)
    y = c.clear(y, body, 0.013)
    y, F2 = c.even(y, F, 5200, "vest")
    W, = c.carry(flat, y, W)
    F = F2
    m = y[F].mean(1)
    a = W[F].mean(1)[:, arm].sum(1)
    front = m[:, 1] < n[1] - 0.005
    top = n[2] - 0.010
    ax = np.abs(m[:, 0])
    v0 = w[2] + 0.245
    vneck = front & (ax < 0.010 + 0.090 * np.clip((m[:, 2] - v0) / (top - v0), 0, 1) ** 0.85) & (m[:, 2] > v0)
    nape = ~front & (m[:, 2] > n[2] + 0.004)
    hemz = np.where(front, w[2] + 0.066 - 0.026 * np.exp(-((ax - 0.050) / 0.035) ** 2), w[2] + 0.048)
    sh = B["upperarm_l"][1]
    thick = body_.SIZE["upper arm"] / 200 / np.pi
    hole = (ax > 0.070 + thick) & (((m[:, 1] - sh[1] - 0.004) / (thick + 0.032)) ** 2 + ((m[:, 2] - sh[2] + 0.050) / (thick + 0.083)) ** 2 < 1)
    cut = (a > 0.55) | hole | (ax > 0.168) & (m[:, 2] > sh[2] - 0.05) | vneck | nape | (ax < 0.078) & (m[:, 2] > n[2] + 0.012) | (m[:, 2] < hemz)
    y, F, W = c.compact(y, c.largest(F[~cut], len(y)), W)
    for _ in range(2):
        y = c.hem(y, F)
    y = c.clear(y, body, 0.013)
    pin = 0.6 * step(n[2] - 0.05, n[2] - 0.01, y[:, 2])
    long_ = lambda q, d: 1.0 + 0.030 * d[:, 2] ** 2 + fit.lived(q, 0.09, 0.034, 5)
    z = pbd.drape(y, F, y, pin, bodies, gap=0.0135, scale=long_, steps=120, bend=0.35, name="vest", self_gap=0.006)
    # nothing of the navel shows through leather
    soft = c.relax(z, F, 40, 0.6)
    k = np.exp(-((z[:, 0] / 0.045) ** 2 + ((z[:, 2] - w[2] - 0.115) / 0.055) ** 2)) * (z[:, 1] < w[1])
    z = z + (soft - z) * np.clip(1.6 * k, 0, 1)[:, None]
    A, F = c.catmull(np.concatenate([z, y, W], 1), F)
    return dict(x=A[:, :3], rest=A[:, 3:6], W=A[:, 6:], F=F)


def boots(H, B, body, bodies):
    P, F, K, S = [], [], [], []
    m = 0
    for s in "lr":
        b = c.surface(H, 1)[0]
        for kind, (v, f) in enumerate(shapes.boot(s, b[b[:, 0] > 0.02])):
            P.append(v), F.append(f + m), K.append(np.full(len(v), kind)), S.append(np.full(len(v), 1 if s == "l" else -1))
            m += len(v)
    return dict(x=np.concatenate(P), F=np.concatenate(F), kind=np.concatenate(K), side=np.concatenate(S), rest=np.concatenate(P))


def belt(H, B, body, bodies):
    j = where.load("marshal", "jeans")
    z = B["pelvis"][1][2] - 0.004
    q = j["x"]
    q = q[np.abs(q[:, 2] - z) < 0.022]
    C = np.array([0, (q[:, 1].min() + q[:, 1].max()) / 2])

    def rad(th):
        a = np.arctan2(q[:, 0], -(q[:, 1] - C[1]))
        r = np.hypot(q[:, 0], q[:, 1] - C[1])
        out = np.array([r[np.abs((a - t + np.pi) % (2 * np.pi) - np.pi) < 0.07].max() for t in th])
        for _ in range(4):
            out = (np.roll(out, 1) + 2 * out + np.roll(out, -1)) / 4
        return C, out + 0.0025
    x, F, th = shapes.belt(rad, z)
    return dict(x=x, F=F, rest=x, C=C, z=z, th=th, r=rad(th)[1])


def gloves(H, B, body, bodies):
    return fit.gloves(H, B)
