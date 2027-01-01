"""Old Crow's game pieces and how each one is painted."""
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import field
import fit
import gear
import sew
import shapes
import skel
import stuff as st
import tailor
import where
from hunters.blackbeard.sheets import sleeve_panels, tin_star
from hunters.nonna.sheets import hangs
from hunters.oldcrow import body as look
from hunters.oldcrow import clothes as oc
from skinpaint import rgb, step

WOOL, FELT, BARK, INK, TAUPE, NAVY = "#3d3c3d", "#4a3022", "#35261d", "#19191b", "#75675a", "#171e2c"
HORN, BRASS, LEATHER = "#3a302a", "#a98a4e", "#4a3226"
UP = np.array([0, 0, 1.0])


# ---------------------------------------------------------------- shapes

def lapel(P, under, wide, side, rise, lift=0.0055, nv=9):
    """The turned-back part of a front edge. P = points on that edge, from where it starts to fold up to the collar; wide = how far it reaches at each of them;
    rise = how much it points upwards at each, in radians. Returns points (rows from the fold outwards) and faces."""
    m = len(P)
    rows = np.zeros((nv, m, 3))
    for i, p in enumerate(P):
        q = p.copy()
        got = under.on(q, 0.06)
        n = got[1] if got else np.array([0, -1.0, 0])
        k = np.array([side * np.cos(rise[i]), 0, np.sin(rise[i])])
        rows[0, i] = p - n * 0.001
        for j in range(1, nv):
            for _ in range(3):
                k = k - n * (k @ n)
                k /= np.linalg.norm(k)
                q = q + k * wide[i] / (nv - 1) / 3
                got = under.on(q, 0.06)
                if got:
                    q, n = got[0], got[1]
            f = j / (nv - 1)
            rows[j, i] = q + n * (lift * min(1, wide[i] / 0.02) + 0.0055 * np.sin(np.pi * min(f * 1.6, 1)) * min(1, wide[i] / 0.05) + 0.001)
    for _ in range(3):
        rows[:, 1:-1] = (rows[:, :-2] + 2 * rows[:, 1:-1] + rows[:, 2:]) / 4
    for _ in range(2):
        rows[1:-1] = (rows[:-2] + 2 * rows[1:-1] + rows[2:]) / 4
    x, F = rows.reshape(-1, 3), shapes.grid(m, nv, closed=False)
    N = c.normals(x, F)
    near = under.on(x[len(x) // 2], 0.08)[1]
    return x, F if N[len(x) // 2] @ near > 0 else F[:, ::-1]


def sew_button(r=0.0125, holes=True):
    """A horn button with a raised edge."""
    return sew.lathe([(r, 0.0), (r * 1.02, 0.0022), (r * 0.94, 0.0044), (r * 0.74, 0.0040), (r * 0.60, 0.0026), (0.0004, 0.0024)], 12)


PATCH = ((-0.0235, 0.0215), (-0.010, 0.0255), (0.007, 0.0250), (0.022, 0.0205), (0.0335, 0.0120), (0.0375, 0.0010), (0.0330, -0.0110), (0.0220, -0.0210), (0.0070, -0.0265), (-0.0070, -0.0245), (-0.0165, -0.0155), (-0.0215, -0.0030), (-0.0250, 0.0100))


def patch(H, eye, rings=7, n=26):
    """The leather over his right eye: a stiff, slightly domed piece that stands clear of the lid and the brow. Returns points, faces and how far each is from the middle."""
    x, F, _ = c.surface(H, 1)
    tree = c.bvh(x, F)
    o = st.smooth(np.array(PATCH + PATCH[:1]), 8)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))]
    t = np.linspace(0, L[-1], n, endpoint=False)
    o = np.stack([np.interp(t, L, o[:, j]) for j in range(2)], 1)
    mid = np.array([0.005, -0.001])
    k = np.r_[0.02, np.linspace(0.25, 1, rings - 1)]
    G = mid + (o - mid)[None] * k[:, None, None]
    X, Z = eye[0] - G[..., 0], eye[2] + G[..., 1]

    def front(u, z):
        h = tree.ray_cast(Vector((u, -1, z)), Vector((0, 1, 0)))[0]
        return h[1] if h is not None else eye[1]
    Y = np.array([[front(u, z) for u, z in zip(*q)] for q in zip(X, Z)])
    edge = Y[-1].copy()
    for _ in range(3):
        edge = (np.roll(edge, 1) + 2 * edge + np.roll(edge, -1)) / 4
    edge = np.minimum(edge, Y[-1]) - 0.0026
    # a smooth dome from edge to edge, pushed out as a whole until nothing is nearer than 3 mm
    A = np.column_stack([np.ones(n), X[-1] - eye[0], Z[-1] - eye[2]])
    flat = np.linalg.lstsq(A, edge, rcond=None)[0]
    plane = flat[0] + flat[1] * (X - eye[0]) + flat[2] * (Z - eye[2])
    off = (edge - plane[-1])[None] * k[:, None] ** 2
    high = 0.0105
    while True:
        D = plane + off - high * (1 - k[:, None] ** 2.4)
        if (D[:-1] < Y[:-1] - 0.0030).all() or high > 0.022:
            break
        high += 0.0005
    V = np.stack([X, D, Z], 2)
    back = V[-1] + (0, 0.0024, 0) - (V[-1] - V[-1].mean(0)) * 0.03
    V = np.concatenate([V.reshape(-1, 3), back])
    F = shapes.grid(n, rings + 1)
    if c.normals(V, F)[n * 3, 1] > 0:
        F = F[:, ::-1]
    F = a.tris(F)
    middle = np.stack([np.zeros(n - 2, int), np.arange(1, n - 1), np.arange(2, n)], 1)  # closes the smallest ring
    if np.cross(V[middle[5, 1]] - V[0], V[middle[5, 2]] - V[0])[1] > 0:
        middle = middle[:, ::-1]
    F = np.concatenate([F, middle])
    return V, F, np.r_[np.repeat(k, n), np.full(n, 1.05)], np.r_[np.tile(t, rings), t], o


def strap(H, eyes, eye, n=64, wide=0.0078, thick=0.0016):
    """The strap of the patch: from its inner corner over the left brow and the left ear, round the head, and back to its outer corner."""
    x, F, _ = c.surface(H, 1)
    tree = c.bvh(x, F)
    o = eyes + (0, 0.090, 0.0)
    th = np.radians(np.linspace(-14, 360 - 66, n))  # 0 in front, 90 at his left ear
    z = np.interp(np.degrees(th), [-14, 0, 20, 45, 80, 110, 180, 250, 280, 294], [0.0235, 0.0300, 0.0385, 0.0420, 0.0410, 0.0400, 0.0330, 0.0230, 0.0120, 0.0035])
    d = np.stack([np.sin(th), -np.cos(th), 0 * th], 1)
    rows = []
    for h in (-wide / 2, wide / 2):
        from_ = o + d * 0.25 + UP * (z + h)[:, None]
        r = np.array([0.25 - (tree.ray_cast(Vector(p), Vector(-q))[3] or 0.15) for p, q in zip(from_, d)])
        for _ in range(4):
            r = np.maximum(r, np.r_[r[0], (r[:-2] + r[2:]) / 2, r[-1]])
        for _ in range(3):
            r[1:-1] = (r[:-2] + 2 * r[1:-1] + r[2:]) / 4
        rows.append(r)
    lift = 0.0022 + 0.0020 * step(np.radians(50), np.radians(90), th)
    lift[:2] += 0.0016
    lift[-2:] += 0.0016
    lo, hi = (o + d * (r + lift)[:, None] + UP * (z + h)[:, None] for r, h in zip(rows, (-wide / 2, wide / 2)))
    V = np.concatenate([lo - d * thick, lo, hi, hi - d * thick])
    F = shapes.grid(n, 4, closed=False)
    if (c.normals(V, F)[n:2 * n] * d).sum() < 0:
        F = F[:, ::-1]
    return V, F


def feather(at, out, way, long=0.172, wide=0.034, n=15):
    """A crow's wing feather: a quill with a narrow vane in front and a wide one behind, split in two places. at = where it goes into the band, out = away from the hat, way = where it points."""
    t = np.linspace(0, 1, n)
    way, out = np.asarray(way, float) / np.linalg.norm(way), np.asarray(out, float)
    out = out - way * (out @ way)
    out /= np.linalg.norm(out)
    back = np.cross(way, out)
    if back[1] < 0:  # the wide vane looks backwards
        back = -back
    P = at + way * (t * long)[:, None] + back * (0.030 * t ** 2.0)[:, None] + out * (0.004 + 0.016 * np.sin(np.pi * 0.62 * t))[:, None]
    full = np.interp(t, [0, 0.10, 0.16, 0.30, 0.70, 0.90, 1.0], [0.0, 0.0, 0.45, 0.86, 1.0, 0.62, 0.04])
    a_, b_ = 0.36 * wide * full, 0.72 * wide * full
    b_ = b_ * np.where(np.isin(np.arange(n), (6, 11)), 0.66, 1)
    slant = way * 0.010  # the barbs slant towards the tip
    V = np.concatenate([P - back * a_[:, None] + slant * full[:, None] - out * (0.0035 * full)[:, None], P + out * 0.0010, P + back * b_[:, None] + slant * full[:, None] * 1.4 - out * (0.0060 * full)[:, None]])
    F = shapes.grid(n, 3, closed=False)
    if (c.normals(V, F) @ out).sum() < 0:  # its good side looks away from the hat
        F = F[:, ::-1]
    quill = shapes.tube(P[:11] + out * 0.0006, np.linspace(0.0019, 0.0008, 11), 4)
    return V, F, quill, np.tile(t, 3), np.repeat([-1.0, 0.0, 1.0], n)


# ---------------------------------------------------------------- the pieces

def CALM(H):
    """Under the patch and its strap the face keeps still, or a raised brow would come through."""
    e, x = H.joint("r-eye"), H.x
    d = np.linalg.norm((x - e) * (1, 0.6, 1), axis=1)
    return 1 - 0.92 * step(0.066, 0.038, d)


def hat_pieces(hat):
    """A regular mesh taken from the detailed one, the underside of the brim, and the edge between them."""
    out = []
    x, F, row = hat["x"], hat["F"], hat["row"]
    N = c.normals(x, F)
    nu = int((row == 0).sum())
    cols = np.arange(0, nu, 4)
    turn = np.stack([np.sin(hat["theta"]), np.cos(hat["theta"])], 1).astype(np.float32)
    hh = a.hi(x, F, rest=hat["rest"], row=row.astype(np.float32), ridge=sew.ridges(x, F, 8), th=turn)
    pick = [2, 5, 8, 10, 12, 14, 16, 19, 22, 24, 26, 28, 31, 35, 38, 41]
    ring = lambda q, r: np.array([q[k * nu + cols] for k in r]).reshape(-1, 3)
    y, T = ring(x, pick), a.tris(shapes.grid(len(cols), len(pick))[:, ::-1])
    T = np.concatenate([T, np.stack([np.zeros(len(cols) - 2, int), np.arange(1, len(cols) - 1), np.arange(2, len(cols))], 1)])
    mr = np.repeat(pick, len(cols))[T].mean(1)
    lab = np.where(mr < 12.9, 0, np.where(mr < 26, 1 + (T.min(1) % len(cols)) * 3 // len(cols), 4))
    out.append(a.Piece("hat", y, T, hh, lab, p_hat, 1.2, [(1, 2), (2, 3)], bone="head"))
    low = [27, 29, 32, 35, 38, 41]
    under = x - N * 0.0032
    ux, uF, ur, urow, ut = c.compact(under, F[(row >= 26)[F].all(1)][:, ::-1], hat["rest"], row, turn)
    out.append(a.Piece("hat under", ring(under, low), a.tris(shapes.grid(len(cols), len(low))), a.hi(ux, uF, rest=ur, row=urow.astype(np.float32), ridge=np.zeros(len(ux), np.float32), th=ut), np.zeros(2 * len(cols) * (len(low) - 1), int), p_hat, 0.95, bone="head"))
    q = np.arange(len(cols))
    ex = np.concatenate([x[41 * nu + cols], under[41 * nu + cols]])
    eF = np.stack([q + len(q), (q + 1) % len(q) + len(q), (q + 1) % len(q), q], 1)
    out.append(a.Piece("hat edge", ex, a.tris(eF), a.hi(ex, eF), np.tile((q > 0) + (q > 19).astype(int), 2), p_hatedge, 0.8, [(1, 2)], bone="head"))
    return out


def strip_grid(o, name, x, F, nu, nv, cols, rows, W, paint, edge, scale=1.0, **more):
    """A detailed sheet of nu by nv points as a light game mesh, with a turned edge. Returns its points and faces."""
    idx = np.array([[r * nu + k for k in cols] for r in rows]).ravel()
    f = shapes.grid(len(cols), len(rows), closed=False)
    if (c.normals(x[idx], f) * c.normals(x, F)[idx]).sum() < 0:
        f = f[:, ::-1]
    o.out.append(a.Piece(name, x[idx], a.tris(f), a.hi(x, F, **more), np.zeros(2 * len(f), int), paint, scale, W=W[idx]))
    v, g = sew.rim(x[idx], a.tris(f), c.normals(x[idx], f), 0.0042)
    o.add(name + " edge", v, g, edge, 0.5, W=sew.nearest(x, v, W)[0])
    return x[idx], f


def front_path(x, F, trunk, neck, w):
    """The open front of the coat as one line: up its left edge, round the neck, down the right one."""
    b = c.border(F, len(x)) > 0
    i = np.nonzero(b & trunk & (x[:, 0] > 0) & (x[:, 2] > w) & (x[:, 2] < w + 0.05) & (x[:, 1] < neck[1]) & (x[:, 0] < 0.20))[0]
    q = sew.loop(x, F, x[i[0]])
    p = x[q]
    on = (p[:, 2] > w + 0.01) & (p[:, 1] < neck[1] + 0.13)
    k = np.nonzero(on & ~np.roll(on, 1))[0]
    best = max((np.r_[p[s:], p[:s]][:int(np.argmin(np.r_[on[s:], on[:s], False]))] for s in k), key=lambda q: q[:, 2].max() * 10 + len(q) * 1e-4)
    return best if best[0, 0] > 0 else best[::-1]


def resampled(P, n):
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    s = np.linspace(0, L[-1], n)
    return np.stack([np.interp(s, L, P[:, j]) for j in range(3)], 1)


def into_boots(x, boots):
    """The ends of the trousers go down inside the boots, a little above their edge."""
    x = x.copy()
    for s in (1, -1):
        top = boots["x"][(boots["kind"] == 0) & (boots["side"] == s)]
        top = top[top[:, 2] > oc.BOOT - 0.004]
        C = top.mean(0)
        angle = lambda p: np.arctan2(p[:, 0] - C[0], C[1] - p[:, 1])
        on = np.nonzero((x[:, 0] * s > 0) & (x[:, 2] < oc.BOOT + 0.045))[0]
        o = np.argsort(angle(top))
        wide = np.interp(angle(x[on]), angle(top)[o], np.hypot(*(top[o, :2] - C[:2]).T), period=2 * np.pi) - 0.0085
        r = np.hypot(*(x[on, :2] - C[:2]).T)
        k = step(oc.BOOT + 0.040, oc.BOOT + 0.006, x[on, 2])
        x[on, :2] = C[:2] + (x[on, :2] - C[:2]) * ((r + (np.minimum(r, wide) - r) * k) / r)[:, None]
    return x


def pieces():
    H = look.person()
    B = skel.relaxed(H)
    o = field.Outfit(H, B)
    names = o.names
    shirt, vest, coat, trousers, boots, gloves, hat = (where.load("oldcrow", k) for k in ("shirt", "vest", "coat", "trousers", "boots", "gloves", "hat"))
    w, neck, hips = oc.waist(B), B["neck_01"][1], B["pelvis"][1]
    eyes, eye = (H.joint("l-eye") + H.joint("r-eye")) / 2, H.joint("r-eye")
    pelvis = np.eye(len(names))[names.index("pelvis")]
    for q in hat_pieces(hat):
        o.out.append(q)

    # ---- the overcoat
    x, F, arm, along, rest = coat["x"], coat["F"], coat["arm"], coat["along"], coat["rest"]
    F = c.largest(F[~((along > 0.955) & (arm > 0.5))[F].any(1)], len(x))
    trunk_ = tailor.without_legs(coat["W"], names, x[:, 2], hips[2])
    trunk_ = trunk_ + step(hips[2] + 0.11, hips[2] - 0.01, x[:, 2:]) * (hangs(x, B) - trunk_)  # from the hips down it swings with the legs
    W = coat["W"] + (trunk_ - coat["W"]) * step(0.45, 0.15, arm)[:, None]
    x, F, W, arm, along, rest = c.compact(x, F, W, arm, along, rest)
    W = sew.ease_weights(x, F, W, reach=0.05, it=80)
    h = a.hi(x, F, rest=rest, ridge=sew.ridges(x, F), arm=arm.astype(np.float32), along=along.astype(np.float32))
    y, T = a.lighter(x, F, 5600)
    m = y[T].mean(1)
    ra, = sew.nearest(x, m, arm)
    lab = sleeve_panels(m, ra, B)  # 2 to 7
    lab = np.where(lab < 0, np.where(m[:, 1] > neck[1] + 0.012, 1, np.where(m[:, 0] > 0, 0, 8) + np.where(m[:, 2] < w - 0.03, 9, 0)), lab)
    cw = sew.nearest(x, y, W)[0]
    o.out.append(a.Piece("coat", y, T, h, a.tidy(lab, T, 4, 15), lambda t: p_coat(t, B, w), 1.0, [(2, 3), (3, 4), (5, 6), (6, 7)], W=cw))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0060)
    o.add("coat edge", v, f, p_wooledge, 0.5, W=sew.nearest(y, v, cw)[0])
    cx, cF, cW, trunk = x, F, W, arm < 0.30
    ctree = c.bvh(cx, cF)
    border = (c.border(cF, len(cx)) > 0) & trunk & (cx[:, 1] < neck[1] + 0.13)
    line = cx[border]
    on_coat = lambda p, r=0.05: sew.blend(p, sew.nearest(cx, p, cW)[0], r)

    # ---- waistcoat and shirt: only what shows in the open front
    def shown(q, gap, far, only, over):
        x, k = fit.tuck(q["x"], q["F"], over, gap, 0.06, only)
        edge = cKDTree(line).query(x)[0]
        return x, k, edge
    vest["W"] = tailor.without_legs(sew.stiff(vest["W"], names), names, vest["x"][:, 2], hips[2])
    vx, k, edge = shown(vest, 0.0050, 0.03, None, dict(x=cx, F=cF))
    gone = (k > 0) & (edge > 0.045) | (edge > 0.045) & (np.abs(vx[:, 0]) > 0.145) | (vx[:, 1] > neck[1] + 0.03) | (vx[:, 2] < w - 0.014)
    near = cKDTree(cx).query(vx)[1]
    vW = np.where(((k > 0) | (edge < 0.012))[:, None], cW[near], vest["W"])
    vx, vF, vW, vrest = c.compact(vx, c.largest(vest["F"][~sew.hidden(vest["F"], gone)], len(vx)), vW, vest["rest"])
    vW = sew.ease_weights(vx, vF, vW, reach=0.05, it=60)
    h = a.hi(vx, vF, rest=vrest, ridge=sew.ridges(vx, vF))
    y, T = a.lighter(vx, vF, 900)
    vw = sew.nearest(vx, y, vW)[0]
    o.out.append(a.Piece("vest", y, T, h, np.zeros(len(T), int), lambda t: p_vest(t, w), 1.0, W=vw))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0040)
    o.add("vest edge", v, f, p_vestedge, 0.5, W=sew.nearest(y, v, vw)[0])
    vtree = c.bvh(vx, vF)

    sx, k, _ = shown(shirt, 0.0040, 0.03, shirt["arm"] < 0.6, dict(x=vest["x"], F=vest["F"]))
    sx, k2, edge = shown({**shirt, "x": sx}, 0.0085, 0.03, shirt["arm"] < 0.6, dict(x=cx, F=cF))
    vedge = cKDTree(vest["x"][c.border(vest["F"], len(vest["x"])) > 0]).query(sx)[0]
    gone = ((k > 0) & (vedge > 0.020)) | ((edge > 0.045) & (np.abs(sx[:, 0]) > 0.120)) | ((k2 > 0) & (edge > 0.03)) | (shirt["arm"] > 0.35) | (sx[:, 2] < neck[2] - 0.28) | (sx[:, 1] > neck[1] + 0.07)
    G = c.largest(shirt["F"][~sew.hidden(shirt["F"], gone)], len(sx))
    near = cKDTree(vx).query(sx)[1]
    sW = np.where((k > 0)[:, None], vW[near], tailor.without_legs(shirt["W"], names, sx[:, 2], hips[2]))
    sx, sF, sW, srest = c.compact(sx, G, sW, shirt["rest"])
    sW = sew.ease_weights(sx, sF, sW, reach=0.05, it=60)
    y, T = a.lighter(sx, sF, 420)
    o.out.append(a.Piece("shirt", y, T, a.hi(sx, sF, rest=srest, ridge=sew.ridges(sx, sF)), np.zeros(len(T), int), p_shirt, 0.9, W=sew.nearest(sx, y, sW)[0]))

    # ---- shirt collar and tie
    b = c.border(shirt["F"], len(shirt["x"])) > 0
    top = np.nonzero(b & (shirt["arm"] < 0.2) & (shirt["x"][:, 2] > neck[2] - 0.05) & (np.abs(shirt["x"][:, 0]) < 0.12))[0]
    q = sew.loop(shirt["x"], shirt["F"], shirt["x"][top[shirt["x"][top, 1].argmin()]])
    p = shirt["x"][q]
    p = np.roll(p, -int((p[:, 1] + 3 * np.abs(p[:, 0]) * (p[:, 1] < neck[1]) + 9 * (p[:, 1] > neck[1])).argmin()), 0)
    if p[len(p) // 8, 0] < 0:
        p = np.r_[p[:1], p[1:][::-1]]
    ring = p
    lay = tailor.Under((sx, sF), (vest["x"], vest["F"]))
    kx, kF, kt, kq = tailor.collar(ring, lay, neck, wide=0.048, point=0.070, start=0.028, stand=0.026, lean=30, lift=0.0040, nu=110, nv=16)
    kW = sew.blend(kx, sew.nearest(shirt["x"], kx, tailor.without_legs(shirt["W"], names, shirt["x"][:, 2], hips[2]))[0], 0.03)
    strip_grid(o, "collar", kx, kF, 110, 16, np.unique(np.r_[np.arange(0, 110, 6), 109]), [0, 2, 4, 6, 10, 15], kW, p_collar, p_shirtedge, 1.0, cq=kq.astype(np.float32))
    lay = tailor.Under((sx, sF), (vx, vF))
    mid = ring[0] * (0, 1, 1)
    knot_at = mid + (0, -0.014, -0.004)
    v, f = sew.lathe([(0.0004, 0.014), (0.0150, 0.0125), (0.0180, 0.006), (0.0155, -0.006), (0.0120, -0.0165), (0.0090, -0.020), (0.0004, -0.021)], 10)
    o.solid("tie knot", v * (1, 0.62, 1) + knot_at, np.asarray(f)[:, ::-1], p_tie, 1.1, at=mid)
    o.out[-1].W = np.repeat(sew.nearest(shirt["x"], mid[None], shirt["W"])[0], len(o.out[-1].x), 0)
    vline = tailor.front_edge(vest["x"], vest["F"], neck)
    vz = vline[vline[:, 1] < neck[1]][:, 2].min()  # the point of the waistcoat's neckline
    zs = np.linspace(knot_at[2] - 0.012, vz - 0.024, 12)
    us = np.linspace(-1, 1, 7)
    G = np.zeros((12, 7, 3))
    wide = np.interp(np.linspace(0, 1, 12), [0, 0.25, 1], [0.0115, 0.0190, 0.0275])
    stree, vest_tree = c.bvh(sx, sF), c.bvh(vest["x"], vest["F"])
    for i, z in enumerate(zs):
        for j, u in enumerate(us):
            X = u * wide[i] + 0.003 * np.sin(i * 0.4)
            hit = stree.ray_cast(Vector((X, -1, z)), Vector((0, 1, 0)))[0]
            G[i, j] = X, (hit[1] if hit is not None else G[i - 1, j, 1]), z
        G[i, :, 1] = G[i, :, 1].min() * 0.6 + G[i, :, 1] * 0.4 - 0.0065 - 0.0050 * (1 - us ** 2) * np.interp(i, [0, 4, 11], [1.6, 1, 0.5])
    G[0, :, 1] = np.minimum(G[0, :, 1], knot_at[1] + 0.002)
    for _ in range(3):
        G[1:-1] = (G[:-2] + 2 * G[1:-1] + G[2:]) / 4
    for i in range(12):  # its end goes in behind the waistcoat
        for j in range(7):
            hit = vest_tree.ray_cast(Vector((G[i, j, 0], -1, G[i, j, 2])), Vector((0, 1, 0)))[0]
            if hit is not None and hit[1] < neck[1]:
                G[i, j, 1] = max(G[i, j, 1], hit[1] + 0.0035)
    v, f = G.reshape(-1, 3), shapes.grid(7, 12, closed=False)
    if c.normals(v, f)[:, 1].mean() > 0:
        f = f[:, ::-1]
    o.add("tie", v, f, p_tie, 1.2, W=sew.nearest(sx, v, sW)[0])

    # ---- the turned-back fronts of the waistcoat and of the coat, and the coat's collar
    for s in (1, -1):
        e = vline[(vline[:, 0] * s > 0.002) & (vline[:, 1] < neck[1] + 0.005)]
        e = e[np.argsort(e[:, 2])]
        e = resampled(e[(e[:, 2] < neck[2] - 0.015)], 34)
        t = np.linspace(0, 1, 34)
        x, F = lapel(e, tailor.Under((vx, vF)), np.interp(t, [0, 0.12, 0.70, 0.80, 1], [0.002, 0.014, 0.044, 0.030, 0.034]), s, np.interp(t, [0, 0.6, 1], [-0.1, 0.25, 0.35]), 0.0030, 7)
        strip_grid(o, f"vest lapel{s}", x, F, 34, 7, [0, 4, 8, 14, 20, 24, 27, 33], [0, 2, 6], sew.blend(x, sew.nearest(vx, x, vW)[0], 0.03), lambda t: p_vest(t, w, False), p_vestedge, 0.9, rest=x)
    edge = front_path(cx, cF, trunk, neck, w)
    edge = resampled(edge, 240)
    for _ in range(6):
        edge[1:-1] = (edge[:-2] + 2 * edge[1:-1] + edge[2:]) / 4
    start, gorge = neck[2] - 0.285, neck[2] - 0.040
    under = tailor.Under((cx, cF))
    lap = []
    for s in (1, -1):
        e = edge[(edge[:, 0] * s > 0) & (edge[:, 1] < neck[1] + 0.02) & (edge[:, 2] > start) & (edge[:, 2] < gorge)]
        e = resampled(e[np.argsort(e[:, 2])], 48)
        t = np.linspace(0, 1, 48)
        x, F = lapel(e, under, np.interp(t, [0, 0.10, 0.45, 0.90, 1], [0.002, 0.024, 0.074, 0.122, 0.118]), s, np.interp(t, [0, 0.5, 1], [-0.25, 0.05, 0.30]), 0.0060, 11)
        xW = on_coat(x, 0.04)
        strip_grid(o, f"lapel{s}", x, F, 48, 11, [0, 3, 7, 12, 18, 24, 30, 36, 41, 44, 47], [0, 1, 3, 6, 8, 10], xW, lambda t: p_lapel(t), p_wooledge, 1.0, rest=x)
        lap.append((x, F, xW))
    half = np.nonzero(edge[:, 2] > gorge - 0.012)[0]
    ring = edge[half[0]:half[-1] + 1]
    lay = tailor.Under((cx, cF), *[(q[0], q[1]) for q in lap])
    kx, kF, kt, kq = tailor.collar(ring, lay, neck, wide=0.082, point=0.088, start=0.0, stand=0.036, lean=16, lift=0.0070, nu=120, nv=16, ring=False)
    kW = on_coat(kx, 0.03)
    where.save("oldcrow", "collar", x=kx, F=kF)
    strip_grid(o, "coat collar", kx, kF, 120, 16, np.unique(np.r_[0, 2, np.arange(5, 115, 5), 117, 119]), [0, 2, 3, 5, 8, 12, 15], kW, lambda t: p_lapel(t, True), p_wooledge, 1.1, rest=kx, cq=kq.astype(np.float32))

    # ---- buttons and pocket flaps of the coat
    fixed = lambda p, q: np.repeat(sew.nearest(cx, np.asarray(p, float)[None], cW)[0], len(q), 0)

    def front_at(u, z):
        hit, nr, *_ = ctree.ray_cast(Vector((u, -1, z)), Vector((0, 1, 0)))
        nr = np.array(nr)
        return np.array(hit), nr * (-1 if nr[1] > 0 else 1)
    for s in (1, -1):
        for i, z in enumerate((w + 0.265, w + 0.135, w + 0.005)):
            p, nr = front_at(s * (0.150 - 0.004 * i) - 0.006, z)
            v, f = sew_button(0.0150)
            o.solid(f"coat button{s}{i}", v @ sew.frame(nr).T + p + nr * 0.0005, f, p_horn, 1.0, at=p)
            o.out[-1].W = fixed(p, v)
        # a flap over each pocket, lower towards the back
        us, vs = np.linspace(0, 1, 9), np.linspace(0, 1, 4)
        G = np.zeros((4, 9, 3))
        C = np.array([0, hips[1] - 0.004])
        for j, v_ in enumerate(vs):
            for i, u in enumerate(us):
                an = s * np.radians(47 + 46 * u)
                d = np.array([np.sin(an), -np.cos(an), 0])
                z = w - 0.010 - 0.030 * u - 0.062 * v_ - 0.006 * v_ * np.sin(np.pi * u)
                hit, nr, *_ = ctree.ray_cast(Vector(np.array([*C, z]) + d * 0.6), Vector(-d))
                for try_ in range(3):  # not the sleeve beside it
                    if hit is not None and sew.nearest(cx, np.array(hit)[None], arm)[0][0] > 0.35:
                        hit, nr, *_ = ctree.ray_cast(hit - Vector(d) * 0.004, Vector(-d))
                G[j, i] = (np.array(hit) if hit is not None else G[j, i - 1]) + d * (0.0045 + 0.0035 * np.sin(np.pi * v_ * 0.6))
        G[0] -= 0.0045 * np.stack([np.sin(s * np.radians(47 + 46 * us)), -np.cos(s * np.radians(47 + 46 * us)), 0 * us], 1)
        v, f = G.reshape(-1, 3), shapes.grid(9, 4, closed=False)
        if (c.normals(v, f) @ np.array([s, -0.3, 0])).mean() < 0:
            f = f[:, ::-1]
        o.add(f"flap{s}", v, f, lambda t: p_lapel(t), 1.0, W=sew.nearest(cx, v, cW)[0], rest=v)
        r, g = sew.rim(v, a.tris(f), c.normals(v, f), 0.0042)
        o.add(f"flap edge{s}", r, g, p_wooledge, 0.5, W=sew.nearest(cx, r, cW)[0])

    # ---- buttons of the waistcoat
    for i, z in enumerate(np.linspace(w + 0.045, vz - 0.020, 6)):
        hit, nr, *_ = vtree.ray_cast(Vector((0.0, -1, z)), Vector((0, 1, 0)))
        if hit is None:
            continue
        nr = np.array(nr) * (-1 if nr[1] > 0 else 1)
        v, f = sew_button(0.0086)
        o.solid(f"vest button{i}", v @ sew.frame(nr).T + np.array(hit), f, p_horn, 0.9, at=hit)
        o.out[-1].W = np.repeat(sew.nearest(vx, np.array(hit)[None], vW)[0], len(v), 0)

    # ---- trousers, boots and belt
    q = trousers["x"] = into_boots(trousers["x"], boots)
    trousers["F"] = trousers["F"][~sew.hidden(trousers["F"], q[:, 2] < oc.BOOT - 0.008)]
    trousers["F"] = trousers["F"][~sew.hidden(trousers["F"], (q[:, 2] > hips[2] - 0.02) & ((q[:, 1] > hips[1] - 0.01) | (np.abs(q[:, 0]) > 0.165)))]
    o.trousers(trousers, w + 0.004, lambda t: field.canvas(t, o, w, BARK, seam="#241912", thread="#5d4a3a", patches=False, seed=261), 1900)
    bx, _, bW = c.surface(H, 1)
    shoes, uppers = tailor.shoe_pieces(boots, B, bW, bx, (lambda t: p_boot(t, B), p_sole, p_sole), (880, 180, 90), (1.05, 0.55, 0.6))
    o.out += shoes
    for s in (1, -1):
        _, _, y, T, bw = uppers[s]
        v, f = sew.rim(y, T, c.normals(y, T), 0.0060)
        o.add(f"boot rim{s}", v, f, lambda t: field.hide(t, "#3d2a20", "#8a6a4c"), 0.6, W=sew.nearest(y, v, bw)[0])
    round_ = np.concatenate([trousers["x"][trousers["x"][:, 2] > w - 0.05], shirt["x"][shirt["arm"] < 0.3]])
    keep = lambda v: np.repeat(pelvis[None], len(v), 0)
    at = o.belt(round_, w - 0.014, lambda t: field.belt_leather(t, "#3d281c", "#80603f", "#6d5236", seed=322), wide=0.036, thick=0.0042, n=40, name="belt", W=keep, gap=0.004)
    strap_ = o.out[-1]  # only what shows in the open front: behind, it would come through the coat when he bends
    m = strap_.x[strap_.F].mean(1)
    on = (m[:, 1] < hips[1]) & (np.abs(m[:, 0]) < 0.155)
    strap_.F, strap_.panel = strap_.F[on], np.unique(strap_.panel[on], return_inverse=True)[1].reshape(-1)
    v, f = field.prongs(0.052, 0.046, 1)
    o.on("buckle", v, f, lambda t: st.metal(t, BRASS, "#4a3317", 0.34, 1, 0.65), at(0.0, 0.0006), (0, -1, 0))
    o.out[-1].W, o.out[-1].bone = None, "pelvis"

    # ---- patch, strap and feather
    v, f, pr, ps, outline = patch(H, eye)
    o.add("patch", v, f, p_patch, 2.6, bone="head", pr=pr.astype(np.float32), ps=ps.astype(np.float32))
    v, f = strap(H, eyes, eye)
    i = np.arange(63)
    o.add("patch strap", v, f, p_strap, 1.3, bone="head", lab=np.tile(np.tile(i * 3 // 63, 3), 2))
    t0 = np.radians(74)
    d = np.array([np.sin(t0), -np.cos(t0), 0])
    low = hat["x"][(np.abs(hat["rest"][:, 2] - 0.015) < 0.006) & (hat["row"] > 12) & (hat["row"] < 26)]
    low = low[((low - low.mean(0)) @ d).argmax()]  # where the band sits on the crown, on his left
    v, f, quill, ft, fu = feather(low + d * 0.0005, d, (-0.13, 0.50, 0.86))
    o.add("feather", v, f, p_feather, 1.3, bone="head", ft=ft.astype(np.float32), fu=fu.astype(np.float32))
    o.add("quill", *quill, lambda t: dict(color=st.base(t, "#2b2724"), rough=np.full(len(t.P), 0.45, np.float32)), 0.6, bone="head")

    # ---- the brass star every Hunter wears, on the left of his coat
    k = lap[0][0][(np.abs(lap[0][0][:, 2] - neck[2] + 0.135) < 0.012)].mean(0)
    hit, nr, *_ = c.bvh(lap[0][0], lap[0][1]).ray_cast(Vector((k[0], -1, k[2])), Vector((0, 1, 0)))
    p, nr = np.array(hit), np.array(nr) * (-1 if nr[1] > 0 else 1)
    v, f = tin_star()
    o.solid("star", v @ sew.frame(nr).T + p + nr * 0.001, f, field.star, 1.4, at=p)
    o.out[-1].W = fixed(p, v)
    return H, B, o.out, [sew.glove(gloves, B, p_glove)]


# ---------------------------------------------------------------- how each piece is painted

def wool(t, U, V, wear=0.0, seed=3):
    """Heavy charcoal herringbone: rows of slanted threads that change direction every centimetre and a half, with pale flecks."""
    wide = 0.0150
    k = np.mod(U / wide, 2)
    zig = np.abs(k - 1) * wide
    thread = np.sin((V + 1.0 * zig) * 2 * np.pi / 0.0044)
    col = np.abs(np.mod(U / wide, 1) - 0.5)
    fuzz, big = st.n_(t.Q, 900, seed, 2), st.n_(t.Q, 7, seed + 1, 4, 0.6)
    C = st.shade(st.base(t, WOOL), 1 + 0.17 * thread + 0.12 * fuzz + 0.09 * big - 0.10 * step(0.46, 0.5, col))
    fleck = step(0.95, 1.5, st.n_(t.Q * (1, 1, 0.5), 420, seed + 2, 2))
    C = st.mix(C, "#8d877f", 0.24 * fleck)
    C = st.mix(C, "#6a5440", 0.22 * step(1.1, 1.6, st.n_(t.Q, 300, seed + 3, 2)))
    C = st.mix(C, "#77685a", np.clip(wear, 0, 0.55))
    return C, 0.00010 * thread + 0.00007 * fuzz, np.full(len(C), 0.95, np.float32)


def seamed(C, h, d, deep=1.0):
    """Two edges of thick cloth sewn together: a soft valley."""
    k = np.exp(-(d / 0.0016) ** 2)
    return st.shade(C, 1 - 0.50 * k * deep), h - 0.0011 * k * deep + 0.0006 * np.exp(-((d - 0.0045) / 0.0025) ** 2) * deep


def p_coat(t, B, w):
    rd, arm, along = t.get("ridge"), t.get("arm"), t.get("along")
    Q, P = t.Q, t.P
    neck = B["neck_01"][1]
    U, V = tailor.spread(Q, arm, B, 0.085)
    below = Q[:, 2] < w  # the skirt is wider, so its rows follow the angle
    dust = step(0.20, -0.02, P[:, 2] - t.P[:, 2].min()) * (0.35 + 0.45 * st.n_(P, 18, 91, 4))
    elbow = np.exp(-((along - 0.02) / 0.16) ** 2) * (arm > 0.5) * step(-0.1, 0.5, t.N[:, 1])
    wear = 0.45 * step(0.007, 0.0, t.hem) + np.clip(rd * 90, 0, 0.14) + 0.16 * elbow + 0.75 * np.clip(dust, 0, 1) + 0.10 * step(0.2, 1.2, st.n_(P, 9, 92, 4))
    C, h, r = wool(t, U, V, wear)
    C = st.shade(C, 1 - np.clip(-rd * 80, 0, 0.20))
    on = arm < 0.35
    slit = B["pelvis"][1][2] - 0.055
    back = np.where(on & (P[:, 1] > neck[1]) & (P[:, 2] > slit - 0.01), np.abs(P[:, 0]), 9)
    side = np.where(on, tailor.across(t, ([w - 0.5, w, neck[2] - 0.12, neck[2]], [B["pelvis"][1][1] + 0.01, B["pelvis"][1][1] + 0.01, neck[1] + 0.012, neck[1] + 0.012])), 9)
    hole, _ = tailor.armhole_seam(Q, arm, B, at=-0.010, r=0.10)
    for d in (back, side, hole):
        C, h = seamed(C, h, d)
    # a row of stitches round the sleeve's end and along all edges, a finger in
    k, g = st.stitch(t.hem, st.run(P), 0.0100, 0.0060, 0.0012)
    C, h = st.shade(C, 1 - 0.30 * g - 0.15 * k), h - 0.0006 * g
    # buttonholes near the open edge
    for z in (w + 0.265, w + 0.135, w + 0.005):
        e = np.where(on & (P[:, 1] < neck[1]), np.hypot(np.maximum(np.abs(t.hem - 0.026) - 0.011, 0), P[:, 2] - z), 9)
        C, h = st.shade(C, 1 - 0.65 * step(0.0024, 0.0010, e)), h - 0.0008 * step(0.0022, 0.0008, e) + 0.0005 * np.exp(-((e - 0.0032) / 0.0011) ** 2)
    return dict(color=C, rough=r, height=h)


def p_lapel(t, collar=False):
    P = t.P
    C, h, r = wool(t, P[:, 0] * 0.8 + P[:, 1] * 0.5 if not collar else np.arctan2(P[:, 0], -P[:, 1]) * 0.12, P[:, 2] + 0.3 * P[:, 0], 0.50 * step(0.006, 0.0, t.hem) + 0.12 * step(0.1, 1.2, st.n_(P, 16, 93, 4)), 13)
    k, g = st.stitch(t.hem, st.run(P), 0.0085, 0.0060, 0.0012)
    return dict(color=st.shade(C, 1 - 0.30 * g - 0.15 * k), rough=r, height=h - 0.0006 * g)


def p_wooledge(t):
    f = st.n_(t.P, 700, 5, 2)
    return dict(color=st.mix(st.shade(st.base(t, WOOL), 1 + 0.14 * f), "#77685a", 0.35), rough=np.full(len(f), 0.95, np.float32), height=0.00008 * f)


def p_vest(t, w, whole=True):
    Q = t.Q
    f, big = st.n_(Q, 900, 21, 2), st.n_(Q, 10, 22, 3)
    tw = np.sin((Q[:, 0] + Q[:, 2]) * 2 * np.pi / 0.0026)
    rd = t.get("ridge") if "ridge" in t.piece.hi else 0 * f
    C = st.shade(st.base(t, INK), 1 + 0.14 * f + 0.10 * tw + 0.12 * big)
    C = st.mix(C, "#4b4743", np.clip(0.06 + rd * 110, 0, 0.35) + 0.30 * step(0.004, 0.0, t.hem))
    k, g = st.stitch(t.hem, st.run(t.P), 0.0060, 0.0046, 0.0009)
    h = 0.00006 * f - 0.0004 * g
    if whole:  # where the left side lies over the right, and two small pockets
        d = np.abs(t.P[:, 0] - 0.016)
        C, h = st.shade(C, 1 - 0.55 * np.exp(-(d / 0.0013) ** 2)), h - 0.0008 * np.exp(-(d / 0.0014) ** 2) + 0.0007 * (t.P[:, 0] < 0.016)
        p = np.maximum(np.abs(np.abs(t.P[:, 0]) - 0.092) - 0.050, np.abs(t.P[:, 2] - w - 0.082) - 0.009)
        C, h = st.shade(C, 1 - 0.5 * step(0.0016, 0.0003, np.abs(p))), h + 0.0010 * (p < 0)
    return dict(color=st.shade(C, 1 - 0.2 * g), rough=np.full(len(C), 0.92, np.float32), height=h)


def p_vestedge(t):
    return dict(color=st.shade(st.base(t, "#3a3735"), 1 + 0.1 * st.n_(t.P, 600, 23, 2)), rough=np.full(len(t.P), 0.92, np.float32))


def p_shirt(t):
    C, h, r = st.cotton(t, TAUPE)
    rd = t.get("ridge") if "ridge" in t.piece.hi else 0 * r
    C = st.mix(C, "#9c8f80", np.clip(rd * 150, 0, 0.3))
    C = st.mix(C, "#50453b", np.clip(-rd * 130, 0, 0.35) + 0.15 * step(0.0, 1.2, st.n_(t.P, 12, 61, 3)))
    d = np.minimum(np.abs(np.abs(t.P[:, 0]) - 0.016), 9)
    k, g = st.stitch(d, t.P[:, 2], 0.0, 0.0036, 0.0009)
    return dict(color=st.shade(C, 1 - 0.2 * g), rough=r, height=h - 0.0002 * g)


def p_collar(t):
    C, h, r = st.cotton(t, TAUPE)
    C = st.mix(C, "#544a40", 0.30 * np.exp(-((t.get("cq") - 0.28) / 0.09) ** 2) + 0.25 * step(0.0035, 0.0, t.hem))
    k, g = st.stitch(t.hem, st.run(t.P), 0.0050, 0.0036, 0.0009)
    return dict(color=st.mix(st.shade(C, 1 - 0.22 * g), "#9a8c7c", 0.4 * k), rough=r, height=h - 0.0003 * g)


def p_shirtedge(t):
    C, h, r = st.cotton(t, TAUPE)
    return dict(color=C, rough=r, height=h)


def p_tie(t):
    """Old navy silk, printed with small pale leaves."""
    P = t.P
    u, v = P[:, 0], P[:, 2]
    a_, b_ = u * 0.8 + v * 0.6, -u * 0.6 + v * 0.8
    g = 0.0125
    i = np.floor(a_ / g + 0.5 * np.mod(np.floor(b_ / g), 2))
    x, y = (np.mod(a_ / g + 0.5 * np.mod(np.floor(b_ / g), 2), 1) - 0.5), np.mod(b_ / g, 1) - 0.5
    leaf = np.hypot(x - 0.35 * y ** 2, y * 0.55) - 0.15 * (1 - 1.5 * y)
    f = st.n_(P, 800, 31, 2)
    C = st.shade(st.base(t, NAVY), 1 + 0.10 * f + 0.10 * st.n_(P, 30, 32, 3))
    C = st.mix(C, "#66728a", 0.50 * step(0.03, -0.02, np.abs(leaf) - 0.03) * (0.7 + 0.3 * f))
    C = st.mix(C, "#6a4a3c", 0.45 * step(0.02, -0.02, np.hypot(x, y * 0.7) - 0.07))
    return dict(color=C, rough=np.full(len(C), 0.58, np.float32), height=0.00005 * f)


def p_horn(t):
    f = st.n_(t.P, 160, 41, 3)
    C = st.mix(st.shade(st.base(t, HORN), 1 + 0.18 * f), "#8a7763", 0.28 * step(0.3, 1.2, f))
    return dict(color=C, rough=np.full(len(C), 0.38, np.float32), height=0.00002 * f)


def worn_leather(t, wear, seed, col, worn):
    """Brown leather after twenty years outdoors: rubbed pale in spots, cracked where it bends."""
    C, h, r = st.leather(t, col, worn, wear, 1.3, 0.58, seed)
    blot = st.n_(t.P, 30, seed + 20, 4, 0.65)
    C = st.mix(C, worn, 0.20 * step(0.2, 1.3, blot))
    C = st.mix(C, "#241812", 0.28 * step(0.1, 1.2, -st.n_(t.P, 12, seed + 21, 3)))
    return C, h, np.clip(r + 0.08 * step(0.2, 1.3, blot), 0, 0.95)


def p_boot(t, B):
    x, y, z = t.P.T
    foot = B["foot_l"][1]
    scuff = np.clip(st.n_(t.P * (1, 0.5, 1), 60, 14, 3), 0, 1)
    toe = step(foot[1] - 0.06, foot[1] - 0.15, y)
    bend = np.exp(-((y - foot[1] + 0.075) / 0.026) ** 2) * step(0.03, 0.06, z)
    ankle = np.exp(-((z - 0.150) / 0.045) ** 2)
    w1, w2 = np.abs(st.n_(t.P * (0.5, 1.6, 1.0), 80, 15, 2)), np.abs(st.n_(t.P * (0.45, 0.55, 1.5), 34, 16, 2))
    crease = np.exp(-(w1 / 0.10) ** 2) * bend + np.exp(-(w2 / 0.16) ** 2) * ankle
    C, h, r = worn_leather(t, 0.55 * toe * (0.35 + scuff) + 0.35 * step(0.07, 0.0, z) * scuff + 0.22 * crease + 0.4 * step(0.006, 0.0, t.hem) * (z > 0.2), 11, "#35231b", "#7c5a40")
    C, h = st.shade(C, 1 - 0.35 * crease), h - 0.0020 * crease + 0.0016 * ankle * st.n_(t.P * (0.5, 0.5, 1.5), 30, 17, 2)
    # a seam up the side, and the front of the foot sewn over the shaft in a curve
    d, s = st.line(np.stack([y - foot[1], z], 1), st.smooth([(0.085, 0.085), (0.030, 0.078), (-0.022, 0.088), (-0.040, 0.130), (-0.066, 0.158)]))
    side = np.where(z > 0.085, np.abs(y - np.interp(z, [0.08, BOOT_TOP], [foot[1] + 0.012, B["calf_l"][1][1] + 0.014])) / np.sqrt(np.clip(1 - t.N[:, 1] ** 2, 0.1, 1)), 9)
    for q, a_ in ((d, s), (side, z)):
        cut = step(0.0016, 0.0003, q)
        C, h = st.shade(C, 1 - 0.50 * cut), h - 0.0007 * cut + 0.0005 * np.exp(-((q - 0.003) / 0.002) ** 2)
        for at in (0.0042, 0.0072) if q is d else (0.0042,):
            k, g = st.stitch(q, a_, at, 0.0042, 0.0010)
            C, h = st.mix(st.shade(C, 1 - 0.25 * g), "#8d7553", 0.6 * k), h - 0.0003 * g + 0.0003 * k
    k, g = st.stitch(np.where(z > 0.2, t.hem, 9), st.run(t.P), 0.0070, 0.0042, 0.0010)
    C, h = st.mix(st.shade(C, 1 - 0.25 * g), "#8d7553", 0.6 * k), h - 0.0003 * g
    dust = step(0.13, -0.01, z) * (0.35 + 0.35 * st.n_(t.P, 26, 18, 3))
    C = st.mix(C, "#80694f", np.clip(dust * 0.7, 0, 0.30))
    return dict(color=C, rough=np.clip(r + 0.25 * np.clip(dust, 0, 1), 0, 0.95), height=h)


BOOT_TOP = oc.BOOT


def p_sole(t):
    """Stacked leather with a pale thread along the welt."""
    C, h, r = st.leather(t, "#3b2b20", "#86694c", 0.45 * step(0.4, 1.0, np.abs(t.N[:, 2])), 1.0, 0.78, 8)
    side = np.abs(t.N[:, 2]) < 0.6
    lay = np.abs(np.mod(t.P[:, 2] / 0.0055, 1) - 0.5)
    C = st.shade(C, 1 - 0.30 * side * step(0.10, 0.02, lay))
    C = st.mix(C, "#8c785a", 0.25 * step(0.0, 1.0, st.n_(t.P, 40, 81, 3)))
    return dict(color=C, rough=r, height=h - 0.0003 * side * step(0.10, 0.02, lay))


def p_glove(t):
    return st.work_glove(t, LEATHER, "#7d5b44", "#5b4232")


def p_hat(t):
    row, rd = t.get("row"), t.get("ridge")
    th = np.arctan2(t.get("th")[:, 0], -t.get("th")[:, 1])
    C, h, r = st.felt(t, FELT, "#7d6149")
    big = st.n_(t.Q, 13, 17, 4, 0.65)
    C = st.mix(C, "#2b1c14", 0.45 * step(0.1, 1.2, big))
    C = st.mix(C, "#86644a", np.clip(rd * 130, 0, 0.45) + 0.35 * step(0.018, 0.0, t.hem) * step(-0.3, 0.8, st.n_(t.Q, 50, 18, 3)) * (row > 27) + 0.18 * step(0.3, 1.3, st.n_(t.Q, 24, 19, 4)))
    C = st.shade(C, 1 - np.clip(-rd * 90, 0, 0.35))
    z = t.Q[:, 2]
    crown = (row < 26.5) * (row > 12)
    sweat = step(0.040, 0.026, z + 0.005 * np.sin(5 * th) + 0.003 * st.n_(t.Q, 50, 20, 2)) * crown
    C = st.mix(C, "#2f2017", 0.45 * sweat)
    # a narrow leather band with a small slide on the left
    band = step(0.0255, 0.0250, np.abs(z - 0.0150) + 0.0135) * crown
    L, lh, lr = st.leather(t, "#4b2f22", "#85604a", 0.25 * step(0.0085, 0.0115, np.abs(z - 0.0150)), 1.0, 0.52, 27)
    for e in (0.0088,):
        k, g = st.stitch(np.abs(z - 0.0150), th * 0.1, e, 0.0042, 0.0009)
        L = st.mix(st.shade(L, 1 - 0.25 * g), "#7d6046", 0.5 * k)
    C, h, r = C + (L - C) * band[:, None], h * (1 - band) + (lh + 0.0016) * band, r * (1 - band) + lr * band
    C = st.shade(C, 1 - 0.40 * crown * (1 - band) * step(0.0165, 0.0118, np.abs(z - 0.0150)))
    return dict(color=C, rough=r, height=h)


def p_hatedge(t):
    C, h, r = st.felt(t, "#4d3324")
    return dict(color=st.mix(C, "#86644a", 0.3), rough=r, height=h)


def p_patch(t):
    """Black leather with a welted, stitched edge."""
    pr, ps = t.get("pr"), t.get("ps")
    C, h, r = st.leather(t, "#1b1a1b", "#4d4844", 0.30 * np.exp(-((pr - 0.90) / 0.05) ** 2) + 0.10 * step(0.2, 1.2, st.n_(t.P, 70, 51, 3)), 1.1, 0.46, 52, 1.6)
    rim = step(0.855, 0.885, pr)
    k, g = st.stitch(np.abs(pr - 0.815) * 0.030, ps, 0.0, 0.0034, 0.0008)
    C = st.mix(st.shade(C, 1 - 0.35 * g - 0.3 * np.exp(-((pr - 0.86) / 0.012) ** 2)), "#57504a", 0.65 * k)
    return dict(color=C, rough=r, height=h + 0.0009 * rim - 0.0003 * g + 0.0002 * k)


def p_strap(t):
    C, h, r = st.leather(t, "#1d1b1b", "#57504a", 0.25, 0.8, 0.55, 53)
    return dict(color=C, rough=r, height=h)


def p_feather(t):
    """Black with a blue gloss. The barbs slant from the quill to the edge, with a few gaps."""
    s, u = t.get("ft"), t.get("fu")
    q = s * 0.172 - 0.014 * np.abs(u)
    barb = np.sin(q * 2 * np.pi / 0.0016 + 1.5 * st.n_(t.P, 60, 56, 2))
    split = step(0.82, 1.1, np.sin(q * 2 * np.pi / 0.031 + 1.2)) * step(0.35, 0.9, np.abs(u))
    C = st.shade(st.base(t, "#17181d"), 1 + 0.22 * barb)
    C = st.mix(C, "#2c3c5c", 0.50 * step(-0.2, 1.0, st.n_(t.P, 24, 57, 2)) * step(0.05, 0.3, np.abs(u)))
    C = st.shade(C, 1 - 0.6 * split)
    return dict(color=C, rough=np.clip(0.34 + 0.10 * barb + 0.2 * split, 0.2, 0.9).astype(np.float32), height=0.00008 * barb - 0.0003 * split)


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, body, hand = pieces()
    return H, B, a.sheets(body=(body, res), gloves=(hand, res // 2))
