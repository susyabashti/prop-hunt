"""What the Lookout wears, cut on the body and draped."""
import numpy as np

import cloth as c
import fingers
import fit
import field
import pbd
import skel
import where
from hunters.lookout import body as body_
from skinpaint import step

ORDER = [[["boots", "gloves", "headband"], ["tank"]], [["trousers"], ["vest"]]]


def waist(B):
    """Where the belt sits."""
    return B["pelvis"][1][2] + 0.055


def boots(H, B, body, bodies):
    return field.boots(H, tall=0.215, ease=0.0085)


def gloves(H, B, body, bodies):
    return fingers.gloves(H, B, start=0.93)


def headband(H, B, body, bodies):
    return field.headband(H, low=13.5)


def trousers(H, B, body, bodies):
    return field.bloused(H, B, body, bodies, where.load("lookout", "boots"), waist(B), seed=74, roomy=1.45, blouse=0.17)


def armhole(m, B, grow=0.0):
    """Where the arm comes out of a sleeveless garment."""
    sh = B["upperarm_l"][1]
    thick = body_.SIZE["upper arm"] / 200 / np.pi
    return (np.abs(m[:, 0]) > 0.066 + thick - grow) & (((m[:, 1] - sh[1] - 0.004) / (thick + 0.034 + grow)) ** 2 + ((m[:, 2] - sh[2] + 0.045) / (thick + 0.080 + grow)) ** 2 < 1)


def tank(H, B, body, bodies):
    """A ribbed tank top with a deep neck."""
    n, w = B["neck_01"][1], B["pelvis"][1]
    names = skel.weights()[1]
    arm = [names.index(k) for k in ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r")]
    x, F, W = c.surface(H, 1, lambda p, q: abs(p[0]) < 0.27 and w[2] - 0.09 < p[2] < n[2] + 0.03)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    y = c.relax(x, F, 16, 0.6)
    y = c.clear(y + c.normals(y, F) * 0.0055, body, 0.0035)
    y, F2 = c.even(y, F, 5600, "tank")
    W, = c.carry(x, y, W)
    F = F2
    m = y[F].mean(1)
    ax, front = np.abs(m[:, 0]), m[:, 1] < n[1] - 0.004
    low = np.where(front, n[2] - 0.118, n[2] - 0.060)  # the lowest point of the neck
    neck = (ax < 0.092) & (m[:, 2] > low + 0.10 * (ax / 0.092) ** 3.2)
    cut = (W[F].mean(1)[:, arm].sum(1) > 0.55) | armhole(m, B, 0.014) | (ax > 0.165) & (m[:, 2] > B["upperarm_l"][1][2] - 0.05) | neck | (m[:, 2] < w[2] - 0.055)
    y, F, W = c.compact(y, c.largest(F[~cut], len(y)), W)
    for _ in range(2):
        y = c.hem(y, F)
    y = c.clear(y, body, 0.0035)
    pin = 0.8 * step(n[2] - 0.05, n[2] - 0.01, y[:, 2]) + step(w[2] - 0.02, w[2] - 0.045, y[:, 2])
    longer = lambda q, d: 1 + 0.045 * d[:, 2] ** 2 * step(n[2] - 0.20, n[2] - 0.30, q[:, 2]) + fit.lived(q, 0.055, 0.055, 9)
    z = pbd.drape(y, F, y, np.clip(pin, 0, 1), bodies, gap=0.0035, scale=longer, steps=120, iters=16, gravity=0.4, bend=0.06, name="tank", self_gap=0.004)
    A, F = c.catmull(np.concatenate([z, y, W], 1), F)
    return dict(x=A[:, :3], rest=A[:, 3:6], W=A[:, 6:], F=F)


def vest(H, B, body, bodies):
    """A padded vest, worn open: stiff panels, a low collar, deep armholes. It ends above the belt."""
    n, w = B["neck_01"][1], B["pelvis"][1]
    names = skel.weights()[1]
    arm = [names.index(k) for k in ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r")]
    flat, F, W = fit.torso(H, B)
    y = c.relax(flat + c.normals(flat, F) * 0.034, F, 30, 0.6)
    y = c.clear(y, body, 0.019)
    y, F2 = c.even(y, F, 6000, "vest")
    W, = c.carry(flat, y, W)
    F = F2
    m = y[F].mean(1)
    ax, front = np.abs(m[:, 0]), m[:, 1] < n[1] - 0.005
    top, hem = n[2] - 0.004, w[2] + np.where(front, 0.098, 0.090)
    open_ = front & (ax < 0.040 + 0.045 * np.clip((m[:, 2] - hem) / (top - hem), 0, 1) ** 1.6)
    nape = ~front & (ax < 0.074) & (m[:, 2] > n[2] + 0.002)
    cut = (W[F].mean(1)[:, arm].sum(1) > 0.55) | armhole(m, B) | (ax > 0.176) & (m[:, 2] > B["upperarm_l"][1][2] - 0.05) | open_ | nape | (ax < 0.080) & (m[:, 2] > n[2] + 0.010) | (m[:, 2] < hem)
    y, F, W = c.compact(y, c.largest(F[~cut], len(y)), W)
    for _ in range(3):
        y = c.hem(y, F)
    y = c.clear(y, body, 0.019)
    pin = 0.10 + 0.6 * step(n[2] - 0.06, n[2] - 0.01, y[:, 2])
    longer = lambda q, d: 1.0 + 0.022 * d[:, 2] ** 2 + fit.lived(q, 0.10, 0.030, 15)
    z = pbd.drape(y, F, y, pin, bodies, gap=0.0175, scale=longer, steps=110, bend=0.55, name="vest", self_gap=0.006)
    A, F = c.catmull(np.concatenate([z, y, W], 1), F)
    return dict(x=A[:, :3], rest=A[:, 3:6], W=A[:, 6:], F=F)
