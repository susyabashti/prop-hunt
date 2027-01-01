"""Old Crow's clothes: a creased felt hat, a wool overcoat worn open, a waistcoat over a shirt and tie, wool trousers in riding boots. Cut after Eran's own pictures of him."""
import math

import numpy as np

import cloth as c
import field
import fit
import pbd
import sew
import shapes
import skel
import tailor
import tex
import where
from hunters.oldcrow import body as body_
from skinpaint import step

# pieces of one row can be made at the same time; a later row needs the earlier ones
ORDER = [[["shirt"], ["boots", "gloves", "hat"]], [["vest"], ["trousers"]], [["coat"]]]
BOOT = 0.350  # height of the boots


def waist(B):
    """Where the belt sits."""
    return B["pelvis"][1][2] + 0.052


def hem(B):
    """How low the coat reaches: to the knee, and cloth this heavy pulls it a little lower."""
    return B["calf_l"][1][2] + 0.125


def opening(z, w, neck, low):
    """The open front of the coat: its right and left edge at this height."""
    half = np.interp(z, [low, w - 0.10, w + 0.05, w + 0.25, neck - 0.10, neck + 0.03], [0.060, 0.026, 0.020, 0.024, 0.050, 0.074])
    off = np.interp(z, [low, w, neck], [0.0, -0.010, 0.0])  # nobody's coat hangs quite even
    return off - half, off + half


def shirt(H, B, body, bodies):
    return tailor.shirt(H, B, body, bodies, "shirt", sleeve=0.45, count=5200, ease=(0.005, 0.006, 0.008), folds=(0.030, 0.02), seed=211, up=0.012)


def boots(H, B, body, bodies):
    """Plain pull-on riding boots. The sole is thin under the arch, so that the heel stands out as a block of its own."""
    d = field.boots(H, tall=BOOT, ease=0.0095, flare=0.012)
    x, kind = d["x"], d["kind"]
    y, z = x[:, 1], x[:, 2]
    front = y[kind == 2].min()  # of the heel
    arch = step(front - 0.085, front - 0.025, y)
    low = (kind == 1) & (z < 0)
    z[low] = -0.016 + 0.022 * arch[low]
    z[(kind == 2) & (z > -0.015)] = 0.0070
    return d


def gloves(H, B, body, bodies):
    return fit.gloves(H, B, thick=0.0019, loose=0.0022)


def trousers(H, B, body, bodies):
    return field.bloused(H, B, body, bodies, where.load("oldcrow", "boots"), waist(B), seed=221, roomy=1.75, blouse=0.045, count=8600)


def vest(H, B, body, bodies):
    """A black wool waistcoat, buttoned up to the chest."""
    n, w = B["neck_01"][1], waist(B)
    thick = body_.SIZE["upper arm"] / 200 / np.pi

    def cut(m):
        front, ax = m[:, 1] < n[1] - 0.005, np.abs(m[:, 0])
        v0 = n[2] - 0.140
        vneck = front & (ax < 0.006 + 0.085 * np.clip((m[:, 2] - v0) / (n[2] - 0.010 - v0), 0, 1) ** 0.9) & (m[:, 2] > v0)
        nape = ~front & (m[:, 2] > n[2] + 0.002)
        low = np.where(front, w - 0.010 - 0.016 * np.exp(-((ax - 0.045) / 0.035) ** 2), w - 0.008)
        return tailor.armhole(m, B, thick) | vneck | nape | (ax < 0.075) & (m[:, 2] > n[2] + 0.010) | (m[:, 2] < low)
    return tailor.vest(H, B, body, bodies, cut, out=0.020, gap=0.0110, count=5000, seed=231, longer=0.014)


def hat(H, B, body, bodies, nu=160):
    """An old felt hat: a high crown, pinched in front and creased from front to back, and a wide brim that curls at the sides."""
    a, b, high = 0.091, 0.111, 0.134
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    s, k = np.sin(th), -np.cos(th)  # 0 is the front
    top = lambda y: high + 0.012 * np.clip(-y / b, -1, 1) - 0.006 * np.clip(y / b, 0, 1)  # higher in front
    crease = lambda x, y: 0.046 * np.exp(-(x / np.interp(y, [-0.09, 0.02, 0.07], [0.015, 0.030, 0.034])) ** 2) * step(0.098, 0.040, np.abs(y + 0.004))
    rows = []
    narrow = lambda t: np.array([1 - 0.30 * t ** 1.5, 1 - 0.15 * t ** 1.5])
    wx, wy = narrow(1.0)

    def dent(x, y, t):  # where two fingers and a thumb take it
        pinch = np.exp(-((np.abs(np.arctan2(x, -y)) - 0.62) / 0.34) ** 2) * np.exp(-((t - 0.80) / 0.30) ** 2)
        side = np.exp(-((np.abs(np.arctan2(x, -y)) - 1.95) / 0.45) ** 2) * np.exp(-((t - 0.78) / 0.22) ** 2)
        return x * (1 - 0.42 * pinch - 0.07 * side), y * (1 - 0.05 * pinch)
    for r in np.linspace(0.04, 1.0, 13):  # the top, from the middle outwards
        x, y = dent(a * wx * r * s, b * wy * r * k, 1.0 * r)
        rows.append(np.stack([x, y, top(y) - 0.013 * r ** 7 - crease(x, y)], 1))
    for t in np.linspace(0.93, 0.0, 14):  # the side of the crown
        fx, fy = narrow(t)
        x, y = dent(a * fx * s, b * fy * k, t)
        rows.append(np.stack([x, y, (top(b * wy * k) - 0.013) * t + 0.004 * t * (1 - t) * np.sin(4 * th)], 1))
    n = np.stack([s / a, k / b], 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    for u in np.linspace(0.04, 1, 15):  # the brim
        w = 0.110 + 0.004 * np.cos(2 * th)
        x, y = a * s + n[:, 0] * w * u, b * k + n[:, 1] * w * u
        curl = 0.027 * np.abs(s) ** 2.4 * u ** 2.3
        dip = -0.026 * np.clip(-k, 0, 1) ** 2 * u ** 1.5 - 0.006 * np.clip(k, 0, 1) ** 2 * u
        wave = 0.0045 * u * np.sin(3 * th + 2.0) + 0.0025 * u * np.sin(5 * th + 0.7)
        rows.append(np.stack([x * (1 - 0.08 * np.abs(s) ** 3 * u ** 2), y, curl + dip + wave - 0.002 * u], 1))
    P = np.concatenate(rows)
    P += tex.noise(P[None], 45, 7, 2)[0][:, None] * 0.0009
    t, q = math.radians(-6), math.radians(-2.5)
    R = np.array([[1, 0, 0], [0, math.cos(t), -math.sin(t)], [0, math.sin(t), math.cos(t)]]) @ np.array([[math.cos(q), 0, math.sin(q)], [0, 1, 0], [-math.sin(q), 0, math.cos(q)]])
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    return dict(x=P @ R.T + eyes + (0, 0.080, 0.050), F=shapes.grid(nu, len(rows))[:, ::-1], rest=P, row=np.repeat(np.arange(len(rows)), nu), theta=np.tile(th, len(rows)))


def coat(H, B, body, bodies):
    """A heavy overcoat in one piece from the neck to the knee, with its sleeves. It hangs from the shoulders, open in front, with a slit behind."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    neck, w, low, hips = B["neck_01"][1], waist(B), hem(B), B["pelvis"][1]
    limb = [i for i, k in enumerate(names) if k.split("_")[0] in ("upperarm", "lowerarm", *field.HAND)]
    hand = [i for i in limb if names[i].split("_")[0] in field.HAND]
    cut = w - 0.01  # from here down it is a skirt

    def keep(p, q):
        W = skel.weights()[0][q].mean(0)
        if p[2] > tailor.neckline(p[1], neck, 0.006) or W[hand].sum() > 0.55:
            return False
        for s in "lr":
            if W[n["lowerarm_" + s]] + W[n["hand_" + s]] > 0.45 and fit.frac(p, B, "lowerarm_" + s) > 0.985:
                return False
        return p[2] > cut or W[limb].sum() > 0.5
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    arm = W[:, limb].sum(1)
    along = np.maximum(*(np.where((x[:, 0] > 0) == (s == "l"), fit.frac(x, B, "lowerarm_" + s), -1) for s in "lr"))
    flat = c.relax(x, F, 80, 0.6)
    ease = 0.021 + 0.005 * arm - 0.004 * arm * step(0.60, 0.95, along) + 0.010 * (1 - arm) * step(neck[2] - 0.06, neck[2] - 0.22, x[:, 2])
    y = c.clear(c.relax(flat + c.normals(flat, F) * ease[:, None], F, 30, 0.6), body, 0.015)
    # the lower half: rings that go on from the edge at the waist
    edge = sew.loop(y, F, np.array([0, hips[1] - 0.15, cut]))
    assert len(edge) > 40 and abs(y[edge, 2].mean() - cut) < 0.03, "the edge at the waist was not found"
    C = np.array([0, hips[1] - 0.004])
    th = np.arctan2(y[edge, 0] - C[0], -(y[edge, 1] - C[1]))
    r0 = np.hypot(y[edge, 0] - C[0], y[edge, 1] - C[1])
    tr = where.load("oldcrow", "trousers")
    pts = np.concatenate([c.surface(H, 1)[0], tr["x"]])
    pts = pts[(pts[:, 2] < w + 0.05) & (np.abs(pts[:, 0]) < 0.24)]
    rows, ids, most = [y], [edge], r0
    nv = 44
    for j in range(1, nv + 1):
        t = j / nv
        z = y[edge, 2] + (low - y[edge, 2]) * t
        if z.mean() > hips[2] - 0.16:
            most = np.maximum(most, field.profile(pts, C, z.mean(), th, near=0.012) + 0.020)
        for _ in range(3):
            most = (np.roll(most, 1) + 2 * most + np.roll(most, -1)) / 4
        behind = step(-0.2, 0.9, -np.cos(th))
        r = most + (0.120 + 0.035 * behind) * t ** 1.1 + 0.006 * t * np.sin(7 * th + 0.8) + 0.004 * t * np.sin(12 * th)
        ids.append(np.arange(len(edge)) + sum(map(len, rows)))
        rows.append(np.stack([C[0] + r * np.sin(th), C[1] - r * np.cos(th), z], 1))
    skirt = np.concatenate([np.stack([p, np.roll(p, -1), np.roll(q, -1), q], 1) for p, q in zip(ids[:-1], ids[1:])])
    all_ = np.concatenate(rows)
    m = all_[skirt].mean(1)
    if ((np.cross(all_[skirt[:, 1]] - all_[skirt[:, 0]], all_[skirt[:, 2]] - all_[skirt[:, 0]]) * (m - (C[0], C[1], 0)))[:, :2]).sum() < 0:
        skirt = skirt[:, ::-1]
    whole = np.concatenate([F, skirt])
    far = np.full(len(all_) - len(y), -1.0)
    Wall = np.concatenate([W, np.tile(W[edge], (nv, 1))])
    armall, alongall = np.r_[arm, 0 * far], np.r_[along, far]
    z, F2 = c.even(all_, whole, 15500, "coat")
    W, arm, along = c.carry(all_, z, Wall, armall, alongall)
    y = z
    m = y[F2].mean(1)
    right, left = opening(m[:, 2], w, neck[2], low)
    gone = (m[:, 1] < neck[1] + 0.01) & (arm[F2].mean(1) < 0.3) & (m[:, 0] > right) & (m[:, 0] < left)
    gone |= (m[:, 1] > hips[1]) & (np.abs(m[:, 0]) < 0.0062) & (m[:, 2] < hips[2] - 0.055)
    y, F, W, arm, along = c.compact(y, tailor.sound(F2[~gone], len(y)), W, arm, along)
    for _ in range(2):
        y = tailor.trimmed(y, F, 30)
    v = where.load("oldcrow", "vest")
    bodies = [*bodies, pbd.Body(v["x"], c.normals(v["x"], v["F"]), reach=0.035)]
    N = c.normals(tr["x"], tr["F"])
    on = (N * (tr["x"] - (C[0], C[1], 0)) * (1, 1, 0)).sum(1) > 0.02  # only the outside of the legs, or the cloth is pulled in between them
    bodies.append(pbd.Body(tr["x"][on], N[on], reach=0.035))
    pin = np.clip(np.maximum(0.60 * step(neck[2] - 0.055, neck[2] - 0.015, y[:, 2]) * (arm < 0.5), 0.9 * step(0.80, 0.90, along) * (arm > 0.5)), 0, 1)
    # the armholes stay up under the arms: held by nothing, they slid down to the waist, and the coat became a cape
    for q in (-1, 1):
        mix = (np.abs(arm - 0.5) < 0.25) & (y[:, 0] * q > 0)
        pit = y[mix][np.argsort(y[mix][:, 2])[:12]].mean(0)
        pin = np.maximum(pin, 0.55 * np.exp(-(np.linalg.norm(y - pit, axis=1) / 0.060) ** 2))

    def longer(m, d):  # thick wool: few, broad folds, more of them in the sleeves
        a = step(0.19, 0.24, np.abs(m[:, 0])) * (m[:, 2] > w - 0.15)
        return 1 + (0.008 + 0.050 * a) * np.where(a > 0.5, np.abs(d[:, 0] * 0.55) + np.abs(d[:, 2] * 0.83), np.abs(d[:, 2])) ** 2 + fit.lived(m, 0.13, 0.026, 241)
    z = pbd.drape(y, F, y, pin, bodies, gap=0.0095, scale=longer, steps=110, name="coat", bend=0.32, self_gap=0.006)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], arm[:, None], along[:, None], W], 1), F)
    z, y, pin, arm, along, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7], A[:, 8], A[:, 9:]
    z = pbd.drape(z, F, y, pin, bodies, gap=0.0095, scale=longer, steps=35, name="coat, fine", bend=0.20, self_gap=0.004)
    z = c.relax(z, F, 3, 0.5)
    return dict(x=tailor.trimmed(z, F, 16), F=F, W=W, rest=y, arm=arm, along=along)
