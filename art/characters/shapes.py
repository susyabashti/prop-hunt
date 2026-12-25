"""Real-size things to wear, built from measurements of the person: hat, neckerchief, boots, gloves, belt."""
import math

import numpy as np

import cloth as c
import pbd
import tex
from skinpaint import step


def grid(nu, nv, closed=True):
    """Quads of a sheet: nu points round, nv rows."""
    i = np.arange(nv - 1)[:, None] * nu
    j = np.arange(nu if closed else nu - 1)[None]
    a, b = i + j, i + (j + 1) % nu
    return np.stack([a, b, b + nu, a + nu], -1).reshape(-1, 4)


def hat(centre, a, b, tilt=-4, nu=160):
    """A felt hat with a pinched crown and a curled brim. a, b = half width and half depth of the opening."""
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    s, k = np.sin(th), -np.cos(th)  # x, y: 0 is the front
    rows, kind = [], []
    H = 0.112
    crease = lambda x, y: 0.034 * np.exp(-(x / 0.020) ** 2) * step(0.105, 0.03, np.abs(y - 0.005))
    # inside top, from the middle outwards
    for r in np.linspace(0.04, 1.0, 13):
        x, y = a * 0.80 * r * s, b * 0.84 * r * k
        z = H + 0.012 * (np.abs(y) / b) ** 2 * np.where(y < 0, 1.0, 0.3) - 0.030 * r ** 7 * 0.45 - crease(x, y)
        rows.append(np.stack([x, y, z], 1))
    # side of the crown
    for t in np.linspace(0.93, 0.0, 14):
        w = 1 - 0.20 * t ** 1.6
        x, y = a * w * s, b * (1 - 0.16 * t ** 1.6) * k
        pinch = np.exp(-((np.abs(th - np.pi) - (np.pi - 0.62)) / 0.36) ** 2) * np.exp(-((t - 0.78) / 0.27) ** 2)
        x, y = x * (1 - 0.20 * pinch), y * (1 - 0.055 * pinch)
        z = H * t - 0.013 * t ** 9
        rows.append(np.stack([x, y, z + 0 * x], 1))
    # brim
    for u in np.linspace(0.04, 1, 15):
        w = 0.083 + 0.006 * np.cos(2 * th)
        n = np.stack([s / a, k / b], 1)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        x, y = a * s + n[:, 0] * w * u, b * k + n[:, 1] * w * u
        curl = 0.040 * np.abs(s) ** 2.6 * u ** 2.0
        dip = -0.015 * np.abs(k) ** 2 * u ** 1.4
        wave = 0.0035 * u * np.sin(3 * th + 0.8) + 0.002 * u * np.sin(5 * th)
        x = x * (1 - 0.10 * np.abs(s) ** 3 * u ** 2)
        rows.append(np.stack([x, y, curl + dip + wave - 0.002 * u], 1))
    P = np.concatenate(rows)
    F = grid(nu, len(rows))[:, ::-1]  # outwards
    P += tex.noise(P[None], 55, 5, 2)[0][:, None] * 0.0006
    t = math.radians(tilt)
    R = np.array([[1, 0, 0], [0, math.cos(t), -math.sin(t)], [0, math.sin(t), math.cos(t)]])
    row = np.repeat(np.arange(len(rows)), nu)
    return P @ R.T + centre, F, dict(row=row, crown=row < 27, theta=np.tile(th, len(rows)), local=P, R=R)


def thick(P, F, t, inner=True):
    """Give a sheet some thickness by adding its back and a rim."""
    N = c.normals(P, F)
    n = len(P)
    E = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2)
    k = np.sort(E, 1)
    u, inv, cnt = np.unique(k[:, 0] * n + k[:, 1], return_inverse=True, return_counts=True)
    rim = E[cnt[inv.ravel()] == 1]
    Q = np.concatenate([P, P - N * t])
    G = [F, np.stack([rim[:, 1], rim[:, 0], rim[:, 0] + n, rim[:, 1] + n], 1)]
    if inner:
        G.insert(1, F[:, ::-1] + n)
    return Q, np.concatenate(G)


def neckerchief(neck, bodies, nu=168, nv=50, seed=3):
    """A big silk scarf tied at the back: it hangs loose in front in soft folds and ends in a point."""
    (cx, cy, cz), a, b = neck
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    s, k = np.sin(th), -np.cos(th)
    fr = np.abs((th + np.pi) % (2 * np.pi) - np.pi) / np.pi  # 0 front, 1 back
    f = np.clip(1 - fr / 0.70, 0, 1)
    L = 0.050 + 0.155 * f ** 1.15
    rows = []
    for q in np.linspace(0, 1, nv):
        d = q * L
        roll = 0.013 * np.sin(np.pi * np.clip(q * 2.2, 0, 1))
        out = 0.007 + 0.020 * f + roll + 0.78 * d * (0.55 + 0.45 * fr)
        rows.append(np.stack([cx + (a + out) * s, cy + (b + out) * k, cz - 0.020 * f - 0.62 * d + 0.012 * fr], 1))
    P = np.concatenate(rows)
    F = grid(nu, nv)[:, ::-1]
    q = np.repeat(np.linspace(0, 1, nv), nu)
    F_ = np.tile(fr, nv)
    pin = 0.9 * step(0.70, 0.90, F_) * step(0.5, 0.2, q)
    longer = lambda m, d: 1.0 + 0.08 * np.abs(d[:, 0]) + 0.05 * np.clip(tex.noise(m[None], 15, seed, 2)[0], -0.4, 1.3)
    P0 = P.copy()
    P = pbd.drape(P, F, P0, pin, bodies, gap=0.0045, scale=longer, steps=170, bend=0.11, self_gap=0.0075, name="neckerchief", gravity=1.3)
    return P, F, dict(q=q, theta=np.tile(th, nv), rest=P0)


def settle(x, q, solids, collar, centre, gap=0.004):
    """The nape of a neckerchief: smooth round the neck, without the solver's crumples, and inside the collar of what is worn over it.
    solids = what to stay clear of, collar = points of the garment's neckline."""
    n = int((q == q[0]).sum())
    y = x.reshape(-1, n, 3).copy()
    fr = np.abs((np.arange(n) / n * 2 + 1) % 2 - 1)[None]  # 0 front, 1 back
    back = step(0.40, 0.58, fr)
    w = np.maximum(back, 0.35 * step(0.20, 0.0, q[::n])[:, None])[..., None]
    turn = lambda p: np.arctan2(p[..., 0] - centre[0], p[..., 1] - centre[1])  # 0 at the nape
    k = np.argsort(turn(collar))
    a, r, z = turn(collar)[k], np.hypot(*(collar[k, :2] - centre[:2]).T), collar[k, 2]
    b = np.linspace(-2.2, 2.2, 89)
    near = np.exp(-((a[None] - b[:, None]) / 0.10) ** 2) + 1e-9
    r, z = (near * r).sum(1) / near.sum(1), (near * z).sum(1) / near.sum(1)

    def smooth(times):
        nonlocal y
        for _ in range(times):
            y += w * ((np.roll(y, 1, 1) + np.roll(y, -1, 1)) / 2 - y) * 0.5
    smooth(220)
    for _ in range(4):
        d = y[..., :2] - centre[:2]
        r0, t = np.hypot(d[..., 0], d[..., 1]), turn(y)
        most = np.interp(t, b, r) - 0.007 + 0.55 * np.maximum(y[..., 2] - np.interp(t, b, z) - 0.004, 0)
        f = 1 + (np.minimum(most / r0, 1) - 1) * back
        y[..., :2] = centre[:2] + d * f[..., None]
        for solid in solids:
            _, m, push = solid.push(y.reshape(-1, 3), gap)
            y = (y.reshape(-1, 3) + m * push[:, None]).reshape(y.shape)
        smooth(14)
    return y.reshape(-1, 3)


GROUND = -0.022  # boots lift the foot off the floor by this much


def boot(side, leg, n=36, tall=0.335):
    """A western boot round the foot of the base body (left foot at x = +0.19). Returns upper, sole and heel.
    leg = points of the left lower leg, so that the shaft follows the calf."""
    X0 = 0.192
    i = np.interp
    sole = lambda y: i(y, [-0.27, -0.23, -0.17, -0.10, -0.02, 0.07], [-0.006, -0.012, -0.0155, -0.013, 0.007, 0.009])
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    se = lambda t, p: np.sign(t) * np.abs(t) ** p
    R = []
    ys = [-0.2655, -0.264, -0.258, -0.248, -0.234, -0.215, -0.192, -0.168, -0.144, -0.120, -0.098, -0.078]
    w = [0.004, 0.0105, 0.0185, 0.0255, 0.0325, 0.0395, 0.0455, 0.0495, 0.0500, 0.0475, 0.0440, 0.0410]
    top = [0.004, 0.009, 0.015, 0.021, 0.027, 0.034, 0.042, 0.052, 0.064, 0.078, 0.093, 0.110]
    bend = lambda y: 0.006 * np.exp(-((y + 0.16) / 0.06) ** 2) - 0.004 * np.clip((-0.2 - y) / 0.06, 0, 1)
    for y, a, t in zip(ys, w, top):
        z0 = sole(y) - 0.012
        c0, h = (t + z0) / 2, (t - z0) / 2
        x = a * se(np.sin(th), 0.86)
        z = c0 + h * se(np.cos(th), 0.92)
        R.append(np.stack([X0 + bend(y) + x * np.where(z > c0, 1 - 0.18 * ((z - c0) / h) ** 2, 1), np.full(n, y), z], 1))
    tip = R[0].mean(0)
    R.insert(0, tip + (R[0] - tip) * 0.04 - (0, 0.0015, 0))  # closes the toe
    P = np.array([-0.074, 0.122])
    for f in np.linspace(12, 90, 11):
        f = np.radians(f)
        d = np.array([np.sin(f), -np.cos(f)])
        far = i(np.degrees(f), [0, 20, 40, 52, 65, 80, 90], [0.130, 0.146, 0.172, 0.176, 0.153, 0.133, 0.127])
        a = i(np.degrees(f), [0, 30, 55, 90], [0.0400, 0.0365, 0.0350, 0.0420])
        m = P + d * far / 2
        x = a * se(np.sin(th), 0.9)
        r = far / 2 * se(np.cos(th), 0.95)
        R.append(np.stack([X0 + x, m[0] - d[0] * r, m[1] - d[1] * r], 1))
    zs = np.linspace(0.145, tall, 9)
    Q = np.array([[q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max()] for q in (leg[np.abs(leg[:, 2] - z) < 0.016] for z in zs)])
    for _ in range(3):
        Q[1:-1] = (Q[:-2] + 2 * Q[1:-1] + Q[2:]) / 4
    ease = i(zs, [0.145, 0.22, tall], [0.006, 0.010, 0.012])
    cx, cy = Q[:, :2].mean(1), Q[:, 2:].mean(1)
    ax, ay = np.ptp(Q[:, :2], axis=1) / 2 + ease, np.ptp(Q[:, 2:], axis=1) / 2 + ease
    k = i(zs, [0.145, 0.20], [0.0, 1.0])  # blend from the ankle to the calf
    cx, ax = X0 * (1 - k) + cx * k, 0.0430 * (1 - k) + np.maximum(ax, 0.050) * k
    cy, ay = -0.0105 * (1 - k) + cy * k, 0.0640 * (1 - k) + np.maximum(ay, 0.060) * k
    for a, b, c0, c1, z in zip(ax, ay, cx, cy, zs):
        up = i(z, [0.22, tall], [0, 1])
        # the top edge dips at the sides and rises front and back
        R.append(np.stack([c0 + a * np.sin(th), c1 - b * np.cos(th), z + up * 0.020 * (np.abs(np.cos(th)) ** 1.5 - 0.45)], 1))
    V = np.concatenate(R)
    V[:, 2] = np.where(V[:, 1] < 0.09, np.maximum(V[:, 2], sole(V[:, 1])), V[:, 2])
    F = grid(n, len(R))
    kind = np.zeros(len(V))
    # sole with a welt: one smooth line round the foot, a little wider than the boot
    m = 20
    Y = -0.2655 + 0.3345 * (1 - np.cos(np.linspace(0, np.pi, m) ** 0.96 * np.pi ** 0.04)) / 2
    half = np.interp(Y, ys + [-0.050, -0.020, 0.010, 0.030], w + [0.0372, 0.0350, 0.0348, 0.0345])
    back = Y > 0.030
    half[back] = 0.0345 * np.sqrt(np.clip(1 - ((Y[back] - 0.030) / 0.0390) ** 2, 0.004, 1))
    half[0] = 0.0035
    o = np.concatenate([np.stack([X0 + bend(Y) + half, Y], 1), np.stack([X0 + bend(Y) - half, Y], 1)[::-1]])
    for _ in range(2):
        o = (np.roll(o, 1, 0) + 4 * o + np.roll(o, -1, 0)) / 6
    t_ = np.roll(o, -1, 0) - np.roll(o, 1, 0)
    n_ = np.stack([t_[:, 1], -t_[:, 0]], 1) / np.linalg.norm(t_, axis=1, keepdims=True)
    outline = o + n_ * (0.0042 + 0.0008 * step(0.03, -0.05, o[:, 1]))[:, None]

    def slab(o, z1, z0, shrink=1.0):
        m = len(o)
        c0 = o.mean(0)
        lo = c0 + (o - c0) * shrink
        A = np.concatenate([np.column_stack([o, z1]), np.column_stack([lo, z0])])
        k = np.arange(m)
        S = [np.stack([k, (k + 1) % m, (k + 1) % m + m, k + m], 1)]
        h = m // 2
        a = np.arange(h - 1)
        for off, fl in ((0, 1), (m, -1)):
            q = np.stack([a, a + 1, m - 2 - a, m - 1 - a], 1) + off
            S.append(q[:, ::-1] if fl > 0 else q)
        return A, np.concatenate(S)[:, ::-1]
    z1 = sole(outline[:, 1]) + 0.0045
    So = slab(outline, z1, z1 - 0.0095)
    yh = 0.004 + 0.066 * np.sin(np.linspace(0, np.pi / 2, 9))
    hh = 0.0345 * np.sqrt(np.clip(1 - (np.maximum(yh - 0.032, 0) / 0.0385) ** 2, 0.02, 1)) + 0.0015
    ho = np.concatenate([np.stack([X0 + hh, yh], 1), np.stack([X0 - hh, yh], 1)[::-1]])
    He = slab(ho, sole(ho[:, 1]) - 0.0045, np.full(len(ho), GROUND), 0.90)
    out = [(V, F), So, He]
    if side == "r":
        out = [(v * (-1, 1, 1), f[:, ::-1]) for v, f in out]
    return out


def belt(path_radius, z, w=0.042, t=0.0045, n=72, tilt=0.0):
    """A strap round the waist. path_radius(theta) = distance from the axis (x, y)."""
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    C, r = path_radius(th)
    prof = np.array([(0.0, -0.5), (0.7, -0.5), (1.0, -0.42), (1.0, 0.42), (0.7, 0.5), (0.0, 0.5)])
    d = np.stack([np.sin(th), -np.cos(th)], 1)
    V = []
    for o, h in prof:
        xy = C + d * (r + o * t)[:, None]
        V.append(np.column_stack([xy, z + h * w + tilt * (xy[:, 1])]))
    V = np.concatenate(V)
    return V, grid(n, len(prof)), th
