"""Blackbeard's clothes: a three cornered hat, a worn leather coat over an open shirt, breeches in tall boots. Cut after coats and hats of about 1715."""
import numpy as np

import cloth as c
import field
import fingers
import fit
import pbd
import shapes
import skel
import tailor
import where
from hunters.blackbeard import body as body_
from skinpaint import step

# pieces of one row can be made at the same time; a later row needs the earlier ones
ORDER = [[["shirt"], ["boots", "gloves", "hat"]], [["breeches"], ["coat"]], [["skirt"]], [["sash"]]]
BOOT = 0.450  # height of the boots


def waist(B):
    """Where the belt sits."""
    return B["pelvis"][1][2] + 0.070


def hem(B):
    """How low the coat reaches: to the knee."""
    return B["calf_l"][1][2] - 0.035


def opening(z, w, neck):
    """Half the width of the open front of the coat."""
    return np.interp(z, [w - 0.06, w + 0.02, w + 0.16, neck - 0.10, neck + 0.03], [0.052, 0.050, 0.058, 0.082, 0.096])


def shirt(H, B, body, bodies):
    """Washed-out linen, open at the throat."""
    return tailor.shirt(H, B, body, bodies, "shirt", sleeve=0.45, opening=(0.20, 0.050), count=5200, ease=(0.006, 0.006, 0.007), folds=(0.055, 0.02), seed=151)


def boots(H, B, body, bodies):
    return field.boots(H, tall=BOOT, ease=0.0085, flare=0.010)


def gloves(H, B, body, bodies):
    return fingers.gloves(H, B, start=0.86, loose=0.0016)


def breeches(H, B, body, bodies):
    return field.bloused(H, B, body, bodies, where.load("blackbeard", "boots"), waist(B), seed=161, roomy=0.8, blouse=0.03, count=8000)


CHORDS = ((0.0, 0.125), (125.0, 0.125), (-125.0, 0.125))  # where the brim is turned up: which way each side faces (0 = front), and how far from the middle


def folded(x, y, turn=80, bend=0.013):
    """Points of a flat brim after its three sides are turned up. Returns x, y and the height."""
    z = np.zeros_like(x)
    for f, d in CHORDS:
        nx, ny = np.sin(np.radians(f)), -np.cos(np.radians(f))
        s = np.maximum(x * nx + y * ny - d, 0)
        a = np.radians(turn - (0 if f == 0 else 6))
        k = np.minimum(s / bend, a)
        out = bend * np.sin(k) + np.maximum(s - bend * a, 0) * np.cos(a)
        z += bend * (1 - np.cos(k)) + np.maximum(s - bend * a, 0) * np.sin(a)
        x, y = x + nx * (out - s), y + ny * (out - s)
    return x, y, z


def hat(H, B, body, bodies, nu=160):
    """A felt hat with a low round crown and a wide brim, turned up on three sides."""
    import math

    import tex
    a, b, high = 0.091, 0.111, 0.108
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    s, k = np.sin(th), -np.cos(th)  # 0 is the front
    rows = []
    for r in np.linspace(0.04, 1.0, 13):  # the top, from the middle outwards
        rows.append(np.stack([a * 0.80 * r * s, b * 0.82 * r * k, np.full(nu, high - 0.019 * r ** 2.6)], 1))
    for t in np.linspace(0.92, 0.0, 14):  # the side of the crown
        w = 1 - 0.20 * np.clip(t, 0, 1) ** 2.4
        rows.append(np.stack([a * w * s, b * w * k, np.full(nu, (high - 0.019) * t ** 0.9)], 1))
    an = np.degrees(np.arctan2(s, -k))
    wide = np.interp(np.abs(an), [0, 30, 62, 92, 125, 152, 180], [0.243, 0.243, 0.234, 0.221, 0.225, 0.213, 0.203])
    wide = np.convolve(np.r_[wide[-6:], wide, wide[:6]], np.ones(13) / 13, "valid")
    e = np.stack([a * s, b * k], 1)
    g = np.stack([s, k], 1) * wide[:, None]
    for u in np.linspace(0.04, 1, 15):
        x, y = (e * (1 - u) + g * u).T
        x, y, z = folded(x, y)
        # the points hang, the front bends round the head, and nothing about old felt is even
        z = z - 0.95 * np.maximum(np.abs(x) - 0.085, 0) ** 1.35 + 0.003 * u * np.sin(3 * th + 1.1) + 0.0025 * u * np.sin(7 * th)
        y = y + 1.15 * x ** 2 * step(0.05, -0.05, y) + 0.0035 * u * np.sin(5 * th + 0.4)
        rows.append(np.stack([x, y, z], 1))
    P = np.concatenate(rows)
    P += tex.noise(P[None], 40, 5, 2)[0][:, None] * 0.0010
    t, q = math.radians(-6), math.radians(3)
    R = np.array([[1, 0, 0], [0, math.cos(t), -math.sin(t)], [0, math.sin(t), math.cos(t)]]) @ np.array([[math.cos(q), 0, math.sin(q)], [0, 1, 0], [-math.sin(q), 0, math.cos(q)]])
    row = np.repeat(np.arange(len(rows)), nu)
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    return dict(x=P @ R.T + eyes + (0, 0.079, 0.043), F=shapes.grid(nu, len(rows))[:, ::-1], rest=P, row=row, theta=np.tile(th, len(rows)))


def coat(H, B, body, bodies):
    """The upper half of the coat, with its sleeves: thick old leather, open in front, held by the belt."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    neck, w = B["neck_01"][1], waist(B)
    limb = [i for i, k in enumerate(names) if k.split("_")[0] in ("upperarm", "lowerarm", *field.HAND)]
    hand = [i for i in limb if names[i].split("_")[0] in field.HAND]

    def keep(p, q):
        W = skel.weights()[0][q].mean(0)
        if p[2] > tailor.neckline(p[1], neck, 0.004) or W[hand].sum() > 0.55:
            return False
        for s in "lr":
            if W[n["lowerarm_" + s]] + W[n["hand_" + s]] > 0.45 and fit.frac(p, B, "lowerarm_" + s) > 0.985:
                return False
        return p[2] > w - 0.055 or W[limb].sum() > 0.5
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    arm = W[:, limb].sum(1)
    along = np.maximum(*(np.where((x[:, 0] > 0) == (s == "l"), fit.frac(x, B, "lowerarm_" + s), -1) for s in "lr"))
    flat = c.relax(x, F, 60, 0.6)
    ease = 0.015 + 0.006 * arm + 0.004 * arm * step(0.72, 0.88, along) * -1 + 0.009 * (1 - arm) * step(neck[2] - 0.06, neck[2] - 0.20, x[:, 2]) - 0.007 * (1 - arm) * step(w + 0.14, w + 0.03, x[:, 2])
    a_ = c.relax(flat + c.normals(flat, F) * ease[:, None], F, 30, 0.6)
    y, F2 = c.even(c.clear(a_, body, 0.011), F, 8600, "coat")
    x, W, arm, along = c.carry(a_, y, x, W, arm, along)
    m = y[F2].mean(1)
    cut = (m[:, 1] < neck[1] + 0.01) & (np.abs(m[:, 0]) < opening(m[:, 2], w, neck[2]))
    y, F, W, arm, along = c.compact(y, tailor.sound(F2[~cut], len(y)), W, arm, along)
    for _ in range(2):
        y = tailor.trimmed(y, F, 30)
    shirt_ = where.load("blackbeard", "shirt")
    on = shirt_["arm"] < 0.4
    used = on[shirt_["F"]].all(1)
    sx, sF = c.compact(shirt_["x"], shirt_["F"][used])[:2]
    bodies = [*bodies, pbd.Body(sx, c.normals(sx, sF), reach=0.03)]
    b = c.border(F, len(y)) > 0
    pin = np.clip(np.maximum.reduce([step(w + 0.030, w + 0.005, y[:, 2]) * (arm < 0.3), 0.55 * step(neck[2] - 0.055, neck[2] - 0.015, y[:, 2]) * (arm < 0.5), 0.9 * step(0.80, 0.90, along) * (arm > 0.5)]), 0, 1)

    def longer(m, d):  # heavy leather: few, broad folds
        a = step(0.18, 0.23, np.abs(m[:, 0]))
        return 1 + (0.030 + 0.085 * a) * np.where(a > 0.5, np.abs(d[:, 0] * 0.55) + np.abs(d[:, 2] * 0.83), np.abs(d[:, 2])) ** 2 + fit.lived(m, 0.10, 0.036, 171)
    z = pbd.drape(y, F, y, pin, bodies, gap=0.0095, scale=longer, steps=120, name="coat", bend=0.24)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], arm[:, None], along[:, None], W], 1), F)
    z, y, pin, arm, along, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7], A[:, 8], A[:, 9:]
    z = pbd.drape(z, F, y, pin, bodies, gap=0.0095, scale=longer, steps=45, name="coat, fine", bend=0.14, self_gap=0.004)
    return dict(x=tailor.trimmed(z, F, 16), F=F, W=W, rest=y, arm=arm, along=along)


def skirt(H, B, body, bodies, nu=210, nv=64):
    """The lower half of the coat, from the belt to the knee: open in front, with a slit behind and pleats at the sides."""
    w, low = waist(B), hem(B)
    br = where.load("blackbeard", "breeches")
    top = where.load("blackbeard", "coat")
    pts = np.concatenate([c.surface(H, 1)[0], br["x"], top["x"][(top["arm"] < 0.2)]])
    pts = pts[(pts[:, 2] < w + 0.05) & (np.abs(pts[:, 0]) < 0.23)]
    v = np.linspace(-1, 1, nu)  # along the cloth: from the edge on his right round the back to the edge on his left
    C = np.array([0, B["pelvis"][1][1] - 0.004])
    full = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    most, rows = None, []
    zs = np.linspace(w, low, nv)
    for z in zs:
        t = (w - z) / (w - low)
        if most is None or z > B["pelvis"][1][2] - 0.14:
            r = field.profile(pts, C, z, full, near=0.012) + 0.005 + 0.006 * min(1, t * 8)
            most = r if most is None else np.maximum(most, r)
        for _ in range(3):
            most = (np.roll(most, 1) + 2 * most + np.roll(most, -1)) / 4
        a0 = np.radians(17 + 26 * t)  # the front opens a little more the lower it is
        th = np.pi + v * (np.pi - a0)  # 0 in front, pi behind
        r = np.interp(np.mod(th, 2 * np.pi), np.r_[full, 2 * np.pi], np.r_[most, most[:1]])
        side = np.exp(-((np.abs(v) - 0.47) / 0.16) ** 2)
        pleat = side * np.sin(v * 50) * 0.022 * np.clip(t * 4, 0, 1) + 0.008 * np.sin(v * 21 + 1.0) * t
        r = r + 0.150 * t ** 1.05 * (0.70 + 0.45 * side) + pleat
        rows.append(np.stack([r * np.sin(th), C[1] - r * np.cos(th), np.full(nu, z)], 1))
    P = np.concatenate(rows)
    F = shapes.grid(nu, nv, closed=False)
    q, u = np.repeat(np.linspace(0, 1, nv), nu), np.tile(v, nv)
    slit = (np.abs(u[F].mean(1)) < 1.2 / nu) & (q[F].mean(1) > 0.30)
    F = F[~slit]
    if (c.normals(P, F)[::7] * (P[::7] - (C[0], C[1], 0)) * (1, 1, 0)).sum() < 0:
        F = F[:, ::-1]
    on = br["x"][:, 2] < w
    N = c.normals(br["x"], br["F"])
    on &= (N * (br["x"] - (C[0], C[1], 0)) * (1, 1, 0)).sum(1) > 0.02  # only the outside of the legs, or the cloth is pulled in between them
    bodies = [pbd.Body(br["x"][on], N[on], reach=0.035)]
    pin = step(0.045, 0.010, q)
    longer = lambda m, d: 1 + fit.lived(m, 0.12, 0.016, 181)
    x = pbd.drape(P, F, P, pin, bodies, gap=0.009, scale=longer, steps=70, iters=12, bend=0.34, self_gap=0.007, name="skirt")
    x = c.relax(x, F, 4, 0.5)
    return dict(x=x, F=F, rest=P, q=q, u=u, C=C, w=w)


KNOT = 1.02  # where the sash is tied: this far round from the front to his left, in radians
WIDE = (0.084, -0.066)  # how far the sash reaches above and below the middle of the belt
BELT = 0.029  # half the height of the belt


def sash(H, B, body, bodies, nu=230, nv=70):
    """A long silk sash, wound round the coat, squeezed by the belt and tied on his left. Its cloth is half as wide again as the room it has, so it falls into folds; both ends hang down from the knot by their own weight."""
    w, hips = waist(B), B["pelvis"][1]
    coat_, skirt_, shirt_ = (where.load("blackbeard", k) for k in ("coat", "skirt", "shirt"))
    pts = np.concatenate([coat_["x"][coat_["arm"] < 0.3], skirt_["x"], shirt_["x"][shirt_["arm"] < 0.3]])
    pts = pts[np.abs(pts[:, 2] - w) < 0.16]
    C = np.array([0, hips[1] - 0.004])
    th = np.linspace(0, 2 * np.pi, nu, endpoint=False)
    zs = np.linspace(w - 0.11, w + 0.13, 49)
    R = np.array([field.profile(pts, C, z, th, near=0.008) for z in zs])  # tight cloth goes straight over the open front and every hollow
    for _ in range(3):
        R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
        R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
    ring = lambda R_, z: np.stack([R_ * np.sin(th)[None], C[1] - R_ * np.cos(th)[None], np.repeat(z[:, None], nu, 1)], -1).reshape(-1, 3)
    X = ring(R, zs)
    N = c.normals(X, shapes.grid(nu, len(zs)))
    N = N * np.sign((N * (X - (0, C[1], 0)) * (1, 1, 0)).sum(1).mean())
    inside = pbd.Body(X, N, reach=0.05)
    at = lambda z: np.array([np.interp(z, zs, R[:, k]) for k in range(nu)])
    # the belt pushes from outside
    bz = np.linspace(w - BELT, w + BELT, 13)
    Rb = np.array([at(z) for z in bz])
    Rb = np.repeat(Rb.mean(0)[None], len(bz), 0) * 0.5 + Rb * 0.5 + 0.0095
    bX = ring(Rb, bz)
    out = (bX - (0, C[1], 0)) * (1, 1, 0)
    belt = pbd.Body(bX, -out / np.linalg.norm(out, axis=1, keepdims=True), reach=0.0068)
    # the cloth in accordion folds that run round him, deeper in some places, and gathered where it is tied
    v = np.linspace(0, 1, nv)[:, None]
    far = np.abs((th - KNOT + np.pi) % (2 * np.pi) - np.pi)
    gather = 1 - 0.42 * np.exp(-(far / 0.34) ** 2)
    up, down = WIDE[0] * (1 + 0.10 * np.sin(2 * th + 0.8)) * gather, WIDE[1] * (1 + 0.10 * np.sin(3 * th + 2.0)) * (0.80 + 0.20 * gather)
    z = w + down + (up - down) * v
    wave = 2 * np.pi * (6.4 * v + 0.75 * np.sin(th + 0.6) * v + 0.33 * np.sin(2 * th + 2.1 + 3 * v) + 0.17 * np.sin(5 * th + 7 * v))
    base_ = np.array([np.interp(z[:, k], zs, R[:, k]) for k in range(nu)]).T
    deep = 0.0105 * (0.75 + 0.35 * np.sin(3 * th + 4 * v))
    r = base_ + 0.0050 + deep * (1 + np.sin(wave)) / 2 * 1.5
    P = np.stack([r * np.sin(th)[None], C[1] - r * np.cos(th)[None], z], -1).reshape(-1, 3)
    F = shapes.grid(nu, nv)
    if (c.normals(P, F) * (P - (0, C[1], 0)) * (1, 1, 0)).sum() < 0:
        F = F[:, ::-1]
    tight = lambda m, d: 1 - 0.012 * (1 - np.abs(d[:, 2])) ** 2 * (np.hypot(d[:, 0], d[:, 1]) > 0.7)  # it was pulled tight round him
    pin = np.maximum(0.9 * np.exp(-(np.repeat(far[None], nv, 0).ravel() / 0.07) ** 2), 0.55 * np.exp(-((z.ravel() - w) / 0.017) ** 4))  # what the knot and the belt hold
    pin = np.maximum(pin, 0.50 * np.clip(-np.sin(wave).ravel(), 0, 1) ** 6)  # every turn lies tight on the one before, and only the cloth between them is loose
    pin = np.maximum(pin, 0.6 * (np.repeat(np.minimum(v, 1 - v)[:, 0], nu) < 0.02))
    x = pbd.drape(P, F, P, pin, [inside, belt], gap=0.0026, scale=tight, steps=70, iters=12, bend=0.06, shear=0.25, friction=0.6, self_gap=0.0036, gravity=3.0, name="sash")
    x = c.relax(x, F, 2, 0.4)
    way = (x - (0, C[1], 0)) * (1, 1, 0)
    x = x + way / np.linalg.norm(way, axis=1, keepdims=True) * 0.011 * step(w - 0.022, w - 0.044, x[:, 2])[:, None]  # the skirts of the coat move under it
    # its two ends
    low = skirt_["x"]
    lN = c.normals(low, skirt_["F"])
    lN *= np.sign((lN * (low - (0, C[1], 0)) * (1, 1, 0)).sum(1).mean())
    kr = np.interp(KNOT, th, at(w - 0.055))
    d, side = np.array([np.sin(KNOT), -np.cos(KNOT), 0]), np.array([np.cos(KNOT), np.sin(KNOT), 0])
    knot_ = np.array([0, C[1], w - 0.052]) + d * (kr + 0.016)
    ends = {}
    for j, (long, wide, lean, off) in enumerate(((0.420, 0.170, 0.10, -0.012), (0.320, 0.150, -0.20, 0.016))):
        n, m = 34, int(long / 0.0060)
        u, t = np.meshgrid(np.linspace(-1, 1, n), np.linspace(0, 1, m))
        ph = np.pi * (2.3 + 0.4 * j) * (u + 0.20 * np.sin(2.6 * u + 1.0 + 2 * j)) + 0.8 * j + 0.9 * np.sin(2.4 * t + j) + 0.5 * u * t
        room = 0.015 + (0.056 + 0.006 * j) * t ** 0.7  # half the width it takes up: gathered in the knot, open further down
        amp = np.sqrt(np.maximum((wide / 2) ** 2 - room ** 2, 0)) / (2.3 * 2)
        q = knot_ + side * (off + u * room + lean * long * t)[..., None] + d * (0.004 + 0.008 * j + amp * (1 + np.sin(ph)) * np.minimum(1, 0.35 + 2 * t) + 0.05 * t)[..., None] - np.array([0, 0, 1.0]) * (t * long)[..., None]
        q = q.reshape(-1, 3)
        f = shapes.grid(n, m, closed=False)
        rest = np.stack([np.tile(np.linspace(-wide / 2, wide / 2, n), m), np.repeat(np.linspace(0, long, m), n), np.zeros(n * m)], 1)
        bodies_ = [pbd.Body(low, lN, reach=0.06), inside] + ([pbd.Body(flat, c.normals(flat, ends["F0"]), reach=0.02)] if j else [])
        hold = step(0.05, 0.015, t).ravel()
        y = pbd.drape(q, f, rest, hold, bodies_, gap=0.0045, steps=110, iters=22, bend=0.05, shear=0.20, friction=0.25, self_gap=0.0034, gravity=2.0, seed=j, name=f"sash end {j}")
        ny = c.normals(y, f)
        if (ny @ d).mean() < 0:
            f, ny = f[:, ::-1], -ny
        ends[f"x{j}"], ends[f"F{j}"], ends[f"size{j}"] = y, f, np.array([n, m])
        flat = c.relax(y, f, 80, 0.6) + d * 0.006  # the other one lies on this without catching in its folds
    return dict(x=x, F=F, rest=P, v=np.repeat(v[:, 0], nu), th=np.tile(th, nv), size=np.array([nu, nv]), C=C, knot=knot_, d=d, side=side, **ends)
