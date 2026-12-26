"""The Tinker's clothes: how each piece is cut and how it falls."""
import numpy as np
from scipy.spatial import cKDTree

import cloth as c
import fit
import pbd
import shapes
import skel
import where
from hunters.tinker import body as body_
from skinpaint import step

ORDER = [[["shirt"], ["boots", "gloves"]], [["trousers"]], [["apron"]]]


def stand():
    H = body_.person()
    return H, skel.relaxed(H)


def waist(B):
    """Where the tool belt sits."""
    return B["pelvis"][1][2] + 0.085


def collar_top(y, neck):
    return neck[2] - 0.004 + 0.42 * (y - neck[1])


def profile(points, C, z, th, near=0.012, hull=True):
    """How far the points at height z reach out from the middle line, in every direction."""
    q = points[np.abs(points[:, 2] - z) < near]
    a, r = np.arctan2(q[:, 0] - C[0], -(q[:, 1] - C[1])), np.hypot(q[:, 0] - C[0], q[:, 1] - C[1])
    out = np.array([np.max(r[np.abs((a - t + np.pi) % (2 * np.pi) - np.pi) < 0.12], initial=0.02) for t in th])
    if hull:  # stiff things do not follow the hollows
        p, n = np.stack([out * np.sin(th), -out * np.cos(th)], 1), np.stack([np.sin(th), -np.cos(th)], 1)
        far = (p @ n.T).max(0)
        out = np.array([np.min(far / np.maximum(n @ k, 1e-3) + 1e3 * (n @ k < 0.15)) for k in n])
    return out


def hands(names):
    return [i for i, k in enumerate(names) if k.split("_")[0] in ("hand", "thumb", "index", "middle", "ring", "pinky")]


def shirt(H, B, body, bodies):
    """A cotton work shirt tucked into the trousers, with the sleeves rolled above the elbow."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    neck, w, hand = B["neck_01"][1], B["pelvis"][1], hands(names)

    def keep(p, q):
        W = skel.weights()[0][q].mean(0)
        if p[2] > collar_top(p[1], neck) or W[hand].sum() > 0.05:
            return False
        for s in "lr":
            if W[n["lowerarm_" + s]] > 0.45 or (W[n["upperarm_" + s]] > 0.4 and fit.frac(p, B, "upperarm_" + s) > 0.90):
                return False
        return p[2] > w[2] - 0.06 and abs(p[0]) < 0.36
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    arm = W[:, [n[k] for k in ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r")]].sum(1)
    low = step(w[2] + 0.12, w[2] + 0.02, x[:, 2]) * (1 - arm)
    flat = c.relax(x, F, 45, 0.6)
    ease = 0.010 + 0.018 * arm + 0.016 * (1 - arm) * step(neck[2] - 0.05, neck[2] - 0.22, x[:, 2]) * (1 - low)
    a_ = c.relax(flat + c.normals(flat, F) * ease[:, None], F, 25, 0.6)
    y, F2 = c.even(c.clear(a_, body, 0.005), F, 7600, "shirt")
    x, W, arm = c.carry(a_, y, x, W, arm)
    F = F2
    b = c.border(F, len(x))
    collar = step(0.055, 0.030, collar_top(x[:, 1], neck) - x[:, 2]) * step(0.12, 0.09, np.abs(x[:, 0]))
    pin = np.clip(np.maximum.reduce([step(w[2] + 0.015, w[2] - 0.005, x[:, 2]) * (arm < 0.3), 0.85 * collar, 0.8 * b * (arm > 0.5)]), 0, 1)

    def longer(m, d):  # extra length makes the folds
        a = step(0.15, 0.20, np.abs(m[:, 0]))
        return 1 + (0.045 + 0.05 * a) * np.where(a > 0.5, np.abs(d[:, 0] * 0.55) + np.abs(d[:, 2] * 0.83), np.abs(d[:, 2])) ** 2 + fit.lived(m, 0.07, 0.030, 51)
    z = pbd.drape(y, F, y, pin, bodies, scale=longer, steps=120, name="shirt", bend=0.10)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], arm[:, None], W], 1), F)
    z, y, pin, arm, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7], A[:, 8:]
    z = pbd.drape(z, F, y, pin, bodies, scale=longer, steps=55, name="shirt, fine", bend=0.05, self_gap=0.003)
    k = step(0.045, 0.020, collar_top(z[:, 1], neck) - z[:, 2]) * (np.abs(z[:, 0]) < 0.12)
    z = c.relax(c.hem(z, F, 30), F, 15, 0.5, hold=1 - k)
    # the last centimetre of the sleeves curls up: cut it off
    near = cKDTree(y[c.border(F, len(z)) > 0]).query(y)[0] < 0.012
    z, F, W, y, arm = c.compact(z, F[~(near & (arm > 0.5))[F].any(1)], W, y, arm)
    return dict(x=c.hem(z, F, 16), F=F, W=W, rest=y, arm=arm)


def trousers(H, B, body, bodies):
    """Roomy canvas trousers, turned up over the boots."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    w, knee = B["pelvis"][1], B["calf_l"][1][2]
    away = [*hands(names), n["lowerarm_l"], n["lowerarm_r"]]
    x, F, W = c.surface(H, 1, lambda p, q: 0.095 < p[2] < w[2] + 0.085 and abs(p[0]) < 0.32 and skel.weights()[0][q].mean(0)[away].sum() < 0.1)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    flat = c.relax(x, F, 60, 0.6)
    z_ = x[:, 2]
    ease = 0.008 + 0.017 * step(w[2] - 0.08, w[2] - 0.28, z_) + 0.010 * step(knee + 0.20, knee, z_)
    y = c.clear(c.relax(flat + c.normals(flat, F) * ease[:, None], F, 30, 0.6), body, 0.004)
    z, F2 = c.even(y, F, 6800, "trousers")
    x, W = c.carry(y, z, x, W)
    y, F = z, F2
    pin = step(w[2] + 0.050, w[2] + 0.075, x[:, 2])
    q = where.load("tinker", "boots")
    up = q["F"][(q["kind"] == 0)[q["F"]].all(1)]
    bodies = [*bodies, pbd.Body(q["x"][q["kind"] == 0], c.normals(q["x"], up)[q["kind"] == 0], reach=0.03)]
    longer = lambda m, d: 1 + (0.030 + 0.040 * step(w[2] - 0.15, knee, m[:, 2]) * step(0.20, 0.28, m[:, 2])) * d[:, 2] ** 2 + fit.lived(m, 0.075, 0.050, 52)
    z = pbd.drape(y, F, y, pin, bodies, scale=longer, steps=120, name="trousers", bend=0.10)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], W], 1), F)
    z, y, pin, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7:]
    z = pbd.drape(z, F, y, pin, bodies, scale=longer, steps=55, name="trousers, fine", bend=0.06, self_gap=0.003)
    return dict(x=z, F=F, W=W, rest=y, pin=pin)


def apron(H, B, body, bodies, nu=92, nv=96):
    """A heavy leather apron: a bib, held by the tool belt, and a skirt down to the knees."""
    s, t = where.load("tinker", "shirt"), where.load("tinker", "trousers")
    below = np.concatenate([s["x"][s["arm"] < 0.3], t["x"]])
    neck, w, knee = B["neck_01"][1], waist(B), B["calf_l"][1][2]
    C = np.array([0, B["pelvis"][1][1] - 0.004])
    top, low = neck[2] - 0.115, knee + 0.045
    zs, u = np.linspace(top, low, nv), np.linspace(-1, 1, nu)
    th = np.linspace(-np.pi, np.pi, 181)[:-1]
    R = np.array([profile(below, C, z, th) for z in zs]) + 0.011
    # leather spans from the chest to the belt and hangs from there
    at = np.abs(zs - w).argmin()
    for i in range(at + 1, nv):
        R[i] = np.maximum(R[i], R[i - 1] + 0.0004)
    for _ in range(6):
        R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
        R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
    half = np.interp(zs, [low, w - 0.10, w + 0.01, w + 0.09, w + 0.16, top], [0.262, 0.250, 0.228, 0.160, 0.118, 0.100])
    rows = []
    for z, r, h in zip(zs, R, half):
        p = np.stack([C[0] + r * np.sin(th), C[1] - r * np.cos(th)], 1)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        L -= np.interp(0, th, L)
        rows.append(np.stack([np.interp(u * h, L, p[:, 0]), np.interp(u * h, L, p[:, 1]), np.full(nu, z)], 1))
    P = np.concatenate(rows)
    F = shapes.grid(nu, nv, closed=False)[:, ::-1]
    U, Z = np.tile(u, nv), np.repeat(zs, nu)
    held = np.clip(1.4 * np.exp(-((Z - w) / 0.016) ** 2), 0, 1)
    pin = np.maximum(held, step(0.030, 0.008, top - Z) * step(0.55, 0.85, np.abs(U)))
    under = [pbd.Body(q["x"], c.normals(q["x"], q["F"])) for q in (s, t)]
    longer = lambda m, d: 1 + 0.010 * np.abs(d[:, 0]) + fit.lived(m, 0.12, 0.016, 53)
    x = pbd.drape(P, F, P, pin, under, gap=0.0065, scale=longer, steps=120, iters=14, bend=0.55, self_gap=0.006, name="apron")
    x = c.relax(x, F, 4, 0.5)
    return dict(x=x, F=F, rest=P, u=U, z=Z, half=np.repeat(half, nu), C=C, w=w, top=top)


def boots(H, B, body, bodies):
    P, F, K, S = [], [], [], []
    m = 0
    b = c.surface(H, 1)[0]
    for s in "lr":
        for kind, (v, f) in enumerate(shapes.rubber_boot(s, b, tall=0.205, ease=0.0065, flare=0.004)):
            P.append(v), F.append(f + m), K.append(np.full(len(v), kind)), S.append(np.full(len(v), 1 if s == "l" else -1))
            m += len(v)
    return dict(x=np.concatenate(P), F=np.concatenate(F), kind=np.concatenate(K), side=np.concatenate(S))


def gloves(H, B, body, bodies):
    """Stitched leather work gloves with a short loose cuff."""
    return fit.gloves(H, B, thick=0.0023, loose=0.0075, start=0.74, full=(0.98, 0.76))
