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


def sew_button(r=0.0125, n=12):
    """A horn button with a raised edge."""
    return sew.lathe([(r, 0.0), (r * 1.02, 0.0022), (r * 0.92, 0.0044), (r * 0.66, 0.0027), (0.0004, 0.0024)], n)


def button(o, name, at, nr, r, W, n=12, turn=0.0, lift=0.0005):
    """One button sewn on at a point of the cloth, with four holes and the thread in them (p_button)."""
    v, f = sew_button(r, n)
    M = sew.frame(nr)
    at = np.asarray(at, float)
    o.solid(name, v @ M.T + at + nr * lift, f, lambda t: p_button(t, (t.P - at) @ M, r, turn), 2.2, at=at)
    o.out[-1].W = np.repeat(np.asarray(W).reshape(1, -1), len(v), 0)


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
    P = at + way * (t * long)[:, None] + back * (0.030 * t ** 2.0)[:, None] + out * (0.018 * np.sin(np.pi * 0.62 * t) - 0.0035 * step(0.10, 0.0, t))[:, None]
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


def flat_front(x, F, w, hips, it=140):
    """Trousers that hang straight from the belt in front: the cloth spans the hollows beside the fly and under it."""
    from scipy.sparse import coo_matrix
    n = len(x)
    E = np.concatenate([F[:, [i, (i + 1) % F.shape[1]]] for i in range(F.shape[1])])
    E = np.unique(np.sort(np.concatenate([E, E[:, ::-1]]), 1), axis=0)
    A = coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
    A = A.multiply(1 / np.maximum(np.asarray(A.sum(1)), 1)).tocsr()
    z = x[:, 2] - w
    k = step(0.125, 0.070, np.abs(x[:, 0])) * step(-0.300, -0.240, z) * step(-0.020, -0.060, z) * step(hips[1] - 0.005, hips[1] - 0.045, x[:, 1])
    y = x.copy()
    for _ in range(it):
        y = y + k[:, None] * 0.6 * (A @ y - y)
    lost = (x - y)[:, 1]
    y[:, 1] += np.clip(lost, None, 0) * 0.5  # smoothing draws it in, and it has to stay in front of the body
    return y


def on_side(W, x, names, B):
    """The coat is wide under the arm, and low down its side lies so close to the sleeve that it took a part of its weights from the arm.
    It would be pulled out to a point when the elbow goes back, so there it goes with the chest."""
    limb = [i for i, k in enumerate(names) if k.startswith(("clavicle", "upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"))]
    a_ = W[:, limb].sum(1)
    top = B["upperarm_l"][1][2]
    low = step(top - 0.14, top - 0.24, x[:, 2])
    new = a_ + (step(0.55, 0.95, a_) - a_) * low
    W = W.copy()
    W[:, limb] *= (new / np.maximum(a_, 1e-6))[:, None]
    rest = [i for i in range(len(names)) if i not in limb]
    have = W[:, rest].sum(1)
    W[:, rest] *= ((1 - new) / np.maximum(have, 1e-6))[:, None]
    return W / W.sum(1, keepdims=True)


def tails(x, rest, B):
    """The skirt of the coat: below the slit behind, each tail follows its own leg. They lie over one another, so where the cloth was cut tells them apart."""
    W = hangs(x, B)
    names = skel.weights()[1]
    l, r = names.index("thigh_l"), names.index("thigh_r")
    hips = B["pelvis"][1]
    k = step(hips[2] - 0.03, hips[2] - 0.15, rest[:, 2]) * (rest[:, 1] > hips[1]) * step(0.16, 0.10, np.abs(rest[:, 0]))
    both = W[:, l] + W[:, r]
    mine = step(-0.012, 0.012, rest[:, 0])
    W[:, l] += (both * mine - W[:, l]) * k
    W[:, r] = both - W[:, l]
    return W


def straight_ends(x, F, arm, along, B):
    """The sleeves were cut between the cloth's squares, which leaves steps. This moves their ends to one clean line."""
    x = x.copy()
    for s, side in (("l", 1), ("r", -1)):
        e = np.nonzero((c.border(F, len(x)) > 0) & (arm > 0.5) & (along > 0.5) & (x[:, 0] * side > 0))[0]
        d = B[f"hand_{s}"][1] - B[f"lowerarm_{s}"][1]
        d = d / np.linalg.norm(d)
        q = x[e] @ d
        x[e] += (np.median(q) - q)[:, None] * d
    return x


def hanging(x, rest, arm, hips):
    """Heavy wool hangs straight from the hips: takes the small level waves out of the skirt and leaves the folds that run down."""
    k = step(hips[2] + 0.02, hips[2] - 0.10, x[:, 2]) * (arm < 0.3)
    i = np.nonzero(k > 0)[0]
    flat = np.stack([np.arctan2(rest[:, 0], -rest[:, 1]) * 0.30 / 0.008, rest[:, 2] / 0.050], 1)
    far = np.nonzero((arm < 0.3) & (x[:, 2] < hips[2] + 0.15))[0]
    d, n = cKDTree(flat[far]).query(flat[i], k=90, workers=4)
    n = far[n]
    q = flat[n] - flat[i][:, None]
    g = np.exp(-d ** 2 / 2)
    M = np.concatenate([np.ones(q.shape[:2] + (1,)), q], 2)
    A = np.einsum("nki,nk,nkj->nij", M, g, M) + 1e-6 * np.eye(3)
    y = np.linalg.solve(A, np.einsum("nki,nk,nkj->nij", M, g, x[n]))[:, 0]
    x = x.copy()
    x[i] += (y - x[i]) * k[i, None]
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
    W0 = on_side(coat["W"], x, names, B)
    trunk_ = tailor.without_legs(W0, names, x[:, 2], hips[2])
    trunk_ = trunk_ + step(hips[2] + 0.11, hips[2] - 0.01, x[:, 2:]) * (tails(x, rest, B) - trunk_)  # from the hips down it swings with the legs
    W = W0 + (trunk_ - W0) * step(0.45, 0.15, arm)[:, None]
    x, F, W, arm, along, rest = c.compact(x, F, W, arm, along, rest)
    x = hanging(straight_ends(x, F, arm, along, B), rest, arm, hips)
    W = sew.ease_weights(x, F, W, reach=0.05, it=80)
    h = a.hi(x, F, rest=rest, ridge=sew.ridges(x, F), arm=arm.astype(np.float32), along=along.astype(np.float32))
    y, T = a.lighter(x, F, 5600)
    bend, held = sew.nearest(x, y, along, arm)  # a single point that stands out at the elbow becomes a spike when he bends it
    y = y + (c.relax(y, T, 5, 0.5) - y) * (step(0.45, 0.20, np.abs(bend - 0.02)) * (held > 0.5))[:, None]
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
    cut = tailor.front_edge(vest["x"], vest["F"], neck)
    vz = cut[cut[:, 1] < neck[1]][:, 2].min()  # the point of the waistcoat's neckline
    rows = np.linspace(w + 0.045, vz - 0.020, 6)  # its buttons
    vest["W"] = tailor.without_legs(sew.stiff(vest["W"], names), names, vest["x"][:, 2], hips[2])
    vx, k, edge = shown(vest, 0.0050, 0.03, None, dict(x=cx, F=cF))
    gone = (k > 0) & (edge > 0.048) | (edge > 0.070) & (np.abs(vx[:, 0]) > 0.145) | (vx[:, 1] > neck[1] + 0.03) | (vx[:, 2] < w - 0.014)
    near = cKDTree(cx).query(vx)[1]
    vx = vx - c.normals(cx, cF)[near] * (0.011 * k * step(0.003, 0.018, edge))[:, None]  # well clear of the coat as soon as that covers it
    vW = np.where(((k > 0) | (edge < 0.012))[:, None], cW[near], vest["W"])
    vx, vF, vW, vrest = c.compact(vx, c.largest(vest["F"][~sew.hidden(vest["F"], gone)], len(vx)), vW, vest["rest"])
    vW = sew.ease_weights(vx, vF, vW, reach=0.05, it=60)
    h = a.hi(vx, vF, rest=vrest, ridge=sew.ridges(vx, vF))
    y, T = a.lighter(vx, vF, 900)
    vw = sew.nearest(vx, y, vW)[0]
    o.out.append(a.Piece("vest", y, T, h, np.zeros(len(T), int), lambda t: p_vest(t, w, rows), 1.0, W=vw))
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
        strip_grid(o, f"vest lapel{s}", x, F, 34, 7, [0, 4, 8, 14, 20, 24, 27, 33], [0, 2, 6], sew.blend(x, sew.nearest(vx, x, vW)[0], 0.03), lambda t: p_vest(t, w), p_vestedge, 0.9, rest=x)
    edge = front_path(cx, cF, trunk, neck, w)
    edge = resampled(edge, 240)
    for _ in range(6):
        edge[1:-1] = (edge[:-2] + 2 * edge[1:-1] + edge[2:]) / 4
    front = edge[edge[:, 1] < neck[1]]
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
    kx, kF, kt, kq = tailor.collar(ring, lay, neck, wide=0.082, point=0.088, start=0.0, stand=0.036, lean=16, lift=0.0105, nu=120, nv=16, ring=False)
    # on his left the coat's edge bends, and the corner of the collar would fold over itself: it takes the shape of the other corner
    g = kx.reshape(16, 120, 3)
    u = step(34, 20, np.arange(40))[None, :, None]
    g[:, :40] = g[:, :40] * (1 - u) + (g[:, ::-1][:, :40] * (-1, 1, 1)) * u
    for j in range(8, 16):
        for i in range(34):
            hit = lay.on(g[j, i], 0.03)
            if hit:
                g[j, i] += hit[1] * max(0.0105 - (g[j, i] - hit[0]) @ hit[1], 0)
    g[8:, 1:38] = (g[8:, :37] + 2 * g[8:, 1:38] + g[8:, 2:39]) / 4
    kx = g.reshape(-1, 3)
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
        for i, z in enumerate((w + 0.238, w + 0.122, w + 0.006)):
            half_ = front[(front[:, 0] * s > 0) & (np.abs(front[:, 2] - z) < 0.02)]
            p, nr = front_at(half_[:, 0].mean() + s * 0.044, z)
            button(o, f"coat button{s}{i}", p, nr, 0.0150, fixed(p, p[None]), 14, 0.3 * i - 0.2 * s, 0.0040 if i == 2 else 0.0008)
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
        fit_ = np.stack([q.ravel() for q in np.broadcast_arrays(1.0, us[None], vs[:, None], us[None] ** 2, us[None] * vs[:, None])], 1)
        out = np.stack([np.sin(s * np.radians(47 + 46 * us)), -np.cos(s * np.radians(47 + 46 * us)), 0 * us], 1)
        far = ((G - [*C, 0]) * out).sum(2)
        good = np.ones(far.size, bool)
        for _ in range(4):  # it lies over the folds and does not follow each
            flat = fit_ @ np.linalg.lstsq(fit_[good], far.ravel()[good], rcond=None)[0]
            good = np.abs(far.ravel() - flat) < 0.007
        flat += np.clip(far.ravel() - flat, 0, 0.007).max()
        G[:, :, :2] = C + out[None, :, :2] * flat.reshape(far.shape)[..., None]
        G[0] -= 0.0045 * np.stack([np.sin(s * np.radians(47 + 46 * us)), -np.cos(s * np.radians(47 + 46 * us)), 0 * us], 1)
        v, f = G.reshape(-1, 3), shapes.grid(9, 4, closed=False)
        if (c.normals(v, f) @ np.array([s, -0.3, 0])).mean() < 0:
            f = f[:, ::-1]
        fW = np.clip(fit_ @ np.linalg.lstsq(fit_, sew.nearest(cx, v, cW)[0], rcond=None)[0], 0, None)  # it moves as one piece
        fW /= fW.sum(1, keepdims=True)
        o.add(f"flap{s}", v, f, lambda t: p_lapel(t), 1.0, W=fW, rest=v)
        r, g = sew.rim(v, a.tris(f), c.normals(v, f), 0.0042)
        o.add(f"flap edge{s}", r, g, p_wooledge, 0.5, W=sew.nearest(v, r, fW)[0])

    # ---- buttons of the waistcoat
    for i, z in enumerate(rows):
        hit, nr, *_ = vtree.ray_cast(Vector((0.0, -1, z)), Vector((0, 1, 0)))
        if hit is None:
            continue
        nr = np.array(nr) * (-1 if nr[1] > 0 else 1)
        button(o, f"vest button{i}", hit, nr, 0.0086, sew.nearest(vx, np.array(hit)[None], vW)[0], 10, 0.35 * i, 0.0)

    # ---- trousers, boots and belt
    fly = w - 0.058 - 0.036 * np.arange(4)
    q = trousers["x"] = into_boots(trousers["x"], boots)
    trousers["F"] = trousers["F"][~sew.hidden(trousers["F"], q[:, 2] < oc.BOOT - 0.008)]
    trousers["F"] = trousers["F"][~sew.hidden(trousers["F"], (q[:, 2] > hips[2] - 0.02) & ((q[:, 1] > hips[1] - 0.01) | (np.abs(q[:, 0]) > 0.165)))]
    trousers["x"] = flat_front(trousers["x"], trousers["F"], w, hips)
    o.trousers(trousers, w + 0.004, lambda t: p_trousers(t, o, w, fly), 1900)
    # four buttons close the front, and the belt runs through loops
    tx, tF, tW = trousers["x"], trousers["F"], trousers["W"]
    ttree = c.bvh(tx, tF)

    def on_front(u, z):
        hit, nr, *_ = ttree.ray_cast(Vector((u, -1, z)), Vector((0, 1, 0)))
        nr = np.array(nr)
        return np.array(hit), nr * (-1 if nr[1] > 0 else 1)
    for i, z in enumerate(fly):
        p, nr = on_front(FLY, z)
        button(o, f"fly button{i}", p, nr, 0.0078, sew.nearest(tx, p[None], tW)[0], 9, 0.5 * i, 0.0002)
    bx, _, bW = c.surface(H, 1)
    shoes, uppers = tailor.shoe_pieces(boots, B, bW, bx, (lambda t: p_boot(t, B), p_sole, p_sole), (880, 180, 90), (1.05, 0.55, 0.6))
    o.out += shoes
    for s in (1, -1):
        _, _, y, T, bw = uppers[s]
        v, f = sew.rim(y, T, c.normals(y, T), 0.0060)
        o.add(f"boot rim{s}", v, f, lambda t: field.hide(t, "#3d2a20", "#8a6a4c"), 0.6, W=sew.nearest(y, v, bw)[0])
    round_ = np.concatenate([trousers["x"][trousers["x"][:, 2] > w - 0.05], shirt["x"][shirt["arm"] < 0.3]])
    keep = lambda v: np.repeat(pelvis[None], len(v), 0)
    at = o.belt(round_, w - 0.014, lambda t: dict(field.belt_leather(t, "#3d281c", "#80603f", "#6d5236", seed=322), cloth="leather"), wide=0.036, thick=0.0042, n=40, name="belt", W=keep, gap=0.004)
    strap_ = o.out[-1]  # only what shows in the open front: behind, it would come through the coat when he bends
    m = strap_.x[strap_.F].mean(1)
    on = (m[:, 1] < hips[1]) & (np.abs(m[:, 0]) < 0.155)
    strap_.F, strap_.panel = strap_.F[on], np.unique(strap_.panel[on], return_inverse=True)[1].reshape(-1)
    for s in (1, -1):  # a loop on each side of the buckle
        v, f = loop_of_cloth()
        o.on(f"belt loop{s}", v, f, lambda t, L: p_loop(t, L), at(s * 0.46, 0.0), (np.sin(s * 0.40), -np.cos(s * 0.40), 0), lift=0.0006)
        o.out[-1].W, o.out[-1].bone = None, "pelvis"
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
    low = hat["x"][(np.abs(hat["rest"][:, 2] - 0.021) < 0.006) & (hat["row"] > 12) & (hat["row"] < 26)]
    low = low[((low - low.mean(0)) @ d).argmax()]  # where the band sits on the crown, on his left
    v, f, quill, ft, fu = feather(low + d * 0.0005, d, (-0.13, 0.50, 0.86))
    o.add("feather", v, f, p_feather, 1.3, bone="head", ft=ft.astype(np.float32), fu=fu.astype(np.float32))
    o.add("quill", *quill, lambda t: dict(color=st.base(t, "#2b2724"), rough=np.full(len(t.P), 0.45, np.float32)), 0.6, bone="head")

    # ---- a small buckle on the band, on his right
    t1 = np.radians(-112)
    d = np.array([np.sin(t1), -np.cos(t1), 0])
    low = hat["x"][(np.abs(hat["rest"][:, 2] - 0.014) < 0.004) & (hat["row"] > 12) & (hat["row"] < 26)]
    low = low[((low - low.mean(0)) @ d).argmax()]
    v, f = field.prongs(0.052, 0.052, 1)
    o.on("hat buckle", v * 0.50, f, lambda t: st.metal(t, "#8d8478", "#2c2622", 0.40, 5, 0.75), low, d, scale=1.6, bone="head", lift=0.0012)

    # ---- the brass star every Hunter wears, on the left of his coat
    k = lap[0][0][(np.abs(lap[0][0][:, 2] - neck[2] + 0.135) < 0.012)].mean(0)
    hit, nr, *_ = c.bvh(lap[0][0], lap[0][1]).ray_cast(Vector((k[0], -1, k[2])), Vector((0, 1, 0)))
    p, nr = np.array(hit), np.array(nr) * (-1 if nr[1] > 0 else 1)
    v, f = tin_star()
    o.solid("star", v @ sew.frame(nr).T + p + nr * 0.001, f, field.star, 1.4, at=p)
    o.out[-1].W = fixed(p, v)
    return H, B, o.out, [sew.glove(gloves, B, p_glove)]


# ---------------------------------------------------------------- how each piece is painted

def wool(t, wear=0.0, seed=3):
    """Heavy charcoal wool, darker and paler in clouds, with pale flecks. Its rows of slanted threads come from the shared fabrics."""
    fuzz, big = st.n_(t.Q, 260, seed, 3), st.n_(t.Q, 7, seed + 1, 4, 0.6)
    C = st.shade(st.base(t, WOOL), 1 + 0.06 * fuzz + 0.09 * big)
    C = st.mix(C, "#8d877f", 0.16 * step(0.95, 1.5, st.n_(t.Q * (1, 1, 0.5), 420, seed + 2, 2)))
    C = st.mix(C, "#77685a", np.clip(wear, 0, 0.55))
    return C, 0.00003 * fuzz, np.full(len(C), 0.95, np.float32)


def hide(t, col, worn, wear=0.0, rough=0.5, seed=0):
    """Leather without its grain, which comes from the shared fabrics: clouds, rubbed edges and scuffs."""
    big, mid = st.n_(t.P, 14, seed + 3, 3), st.n_(t.P, 60, seed + 4, 3)
    k = np.clip(wear + 0.10 * big, 0, 1)
    scuff = step(0.45, 1.3, st.n_(t.P, 95, seed + 7, 4, 0.65)) * step(0.0, 0.9, big + 0.4)
    C = st.mix(st.shade(st.base(t, col), 1 + 0.09 * big + 0.09 * mid), worn, k * (0.75 + 0.25 * mid))
    return st.mix(C, worn, 0.30 * scuff), 0.00005 * mid, np.clip(rough + 0.10 * k + 0.07 * mid + 0.10 * scuff, 0.2, 0.95).astype(np.float32)


def seamed(C, h, d, deep=1.0):
    """Two edges of thick cloth sewn together: a soft valley."""
    k = np.exp(-(d / 0.0016) ** 2)
    return st.shade(C, 1 - 0.50 * k * deep), h - 0.0011 * k * deep + 0.0006 * np.exp(-((d - 0.0045) / 0.0025) ** 2) * deep


def p_coat(t, B, w):
    rd, arm, along = t.get("ridge"), t.get("arm"), t.get("along")
    Q, P = t.Q, t.P
    neck = B["neck_01"][1]
    dust = step(0.20, -0.02, P[:, 2] - t.P[:, 2].min()) * (0.35 + 0.22 * st.n_(P, 40, 91, 4))
    elbow = np.exp(-((along - 0.02) / 0.16) ** 2) * (arm > 0.5) * step(-0.1, 0.5, t.N[:, 1])
    wear = 0.45 * step(0.007, 0.0, t.hem) + np.clip(rd * 90, 0, 0.14) + 0.16 * elbow + 0.75 * np.clip(dust, 0, 1) + 0.10 * step(0.2, 1.2, st.n_(P, 9, 92, 4))
    C, h, r = wool(t, wear)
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
    C, h = buttonholes(C, h, t.hem - 0.027, P[:, 2], (w + 0.238, w + 0.122, w + 0.006), 0.0120, on & (P[:, 1] < neck[1]), "#5b554f")
    return dict(color=C, rough=r, height=h, cloth="herringbone")


def p_lapel(t, collar=False):
    P = t.P
    C, h, r = wool(t, 0.50 * step(0.006, 0.0, t.hem) + 0.12 * step(0.1, 1.2, st.n_(P, 16, 93, 4)), 13)
    k, g = st.stitch(t.hem, st.run(P), 0.0085, 0.0060, 0.0012)
    return dict(color=st.shade(C, 1 - 0.30 * g - 0.15 * k), rough=r, height=h - 0.0006 * g, cloth="herringbone")


def p_wooledge(t):
    f = st.n_(t.P, 700, 5, 2)
    return dict(color=st.mix(st.shade(st.base(t, WOOL), 1 + 0.14 * f), "#77685a", 0.35), rough=np.full(len(f), 0.95, np.float32), height=0.00003 * f, cloth="wool")


def p_vest(t, w, rows=None):
    Q = t.Q
    f, big = st.n_(Q, 260, 21, 2), st.n_(Q, 10, 22, 3)
    rd = t.get("ridge") if "ridge" in t.piece.hi else 0 * f
    C = st.shade(st.base(t, INK), 1 + 0.05 * f + 0.12 * big)
    C = st.mix(C, "#4b4743", np.clip(0.06 + rd * 110, 0, 0.35) + 0.30 * step(0.004, 0.0, t.hem))
    k, g = st.stitch(t.hem, st.run(t.P), 0.0060, 0.0046, 0.0009)
    h = 0.00003 * f - 0.0004 * g
    if rows is not None:  # where the left side lies over the right, and two small pockets
        d = np.abs(t.P[:, 0] - 0.016)
        C, h = st.shade(C, 1 - 0.55 * np.exp(-(d / 0.0013) ** 2)), h - 0.0008 * np.exp(-(d / 0.0014) ** 2) + 0.0007 * (t.P[:, 0] < 0.016)
        p = np.maximum(np.abs(np.abs(t.P[:, 0]) - 0.092) - 0.050, np.abs(t.P[:, 2] - w - 0.082) - 0.009)
        C, h = st.shade(C, 1 - 0.5 * step(0.0016, 0.0003, np.abs(p))), h + 0.0014 * (p < 0)
        k2, g2 = st.stitch(np.where(p < 0, -p, 9), t.P[:, 0] + t.P[:, 2], 0.0022, 0.0034, 0.0008)
        C, h = st.shade(C, 1 - 0.25 * g2 + 0.20 * k2), h - 0.0003 * g2
        C, h = buttonholes(C, h, t.P[:, 0] - 0.0085, t.P[:, 2], rows, 0.0062, t.N[:, 1] < 0, "#33312f")
    return dict(color=st.shade(C, 1 - 0.2 * g), rough=np.full(len(C), 0.92, np.float32), height=h, cloth="wool")


def p_vestedge(t):
    return dict(color=st.shade(st.base(t, "#3a3735"), 1 + 0.1 * st.n_(t.P, 600, 23, 2)), rough=np.full(len(t.P), 0.92, np.float32), cloth="wool")


def shirting(t):
    C = st.shade(st.base(t, TAUPE), 1 + 0.05 * st.n_(t.Q, 11, 4, 3) + 0.03 * st.n_(t.Q, 120, 5, 2))
    return C, np.zeros(len(C), np.float32), np.full(len(C), 0.90, np.float32)


def p_shirt(t):
    C, h, r = shirting(t)
    rd = t.get("ridge") if "ridge" in t.piece.hi else 0 * r
    C = st.mix(C, "#9c8f80", np.clip(rd * 150, 0, 0.3))
    C = st.mix(C, "#50453b", np.clip(-rd * 130, 0, 0.35) + 0.15 * step(0.0, 1.2, st.n_(t.P, 12, 61, 3)))
    d = np.minimum(np.abs(np.abs(t.P[:, 0]) - 0.016), 9)
    k, g = st.stitch(d, t.P[:, 2], 0.0, 0.0036, 0.0009)
    return dict(color=st.shade(C, 1 - 0.2 * g), rough=r, height=h - 0.0002 * g, cloth="cotton canvas")


def p_collar(t):
    C, h, r = shirting(t)
    C = st.mix(C, "#544a40", 0.30 * np.exp(-((t.get("cq") - 0.28) / 0.09) ** 2) + 0.25 * step(0.0035, 0.0, t.hem))
    k, g = st.stitch(t.hem, st.run(t.P), 0.0050, 0.0036, 0.0009)
    return dict(color=st.mix(st.shade(C, 1 - 0.22 * g), "#9a8c7c", 0.4 * k), rough=r, height=h - 0.0003 * g, cloth="cotton canvas")


def p_shirtedge(t):
    C, h, r = shirting(t)
    return dict(color=C, rough=r, height=h, cloth="cotton canvas")


def p_tie(t):
    """Old navy silk, printed with small pale leaves."""
    P = t.P
    u, v = P[:, 0], P[:, 2]
    # slanted rows of small leaves, each with a stem, on a ground of thin stripes
    a_, b_ = u * 0.80 + v * 0.60, -u * 0.60 + v * 0.80
    g = 0.0115
    row = np.floor(b_ / g)
    x, y = (np.mod(a_ / g + 0.5 * np.mod(row, 2), 1) - 0.5) * g, (np.mod(b_ / g, 1) - 0.5) * g
    y0 = np.clip(0.5 + y / 0.0064, 0, 1)
    half = 0.0019 * np.sin(np.pi * y0 ** 0.8)
    leaf = step(0.00025, -0.00025, np.abs(x) - half) * (np.abs(y) < 0.0032) * (1 - 0.7 * step(0.0003, 0.0001, np.abs(x)))
    stem = step(0.0004, 0.0002, np.abs(x)) * (y < -0.0030) * (y > -0.0046)
    f = st.n_(P, 200, 31, 2)
    C = st.shade(st.base(t, NAVY), 1 + 0.05 * f + 0.10 * st.n_(P, 30, 32, 3) + 0.10 * (np.mod(b_ / 0.0023, 1) < 0.5))
    C = st.mix(C, "#8893a6", 0.62 * np.maximum(leaf, 0.7 * stem) * (0.85 + 0.15 * f))
    return dict(color=C, rough=np.full(len(C), 0.50, np.float32), height=0 * f, cloth="silk")


def buttonholes(C, h, u, z, rows, half, on, thread):
    """Slits across the cloth, sewn round with close stitches. u = sideways from the middle of each, half = half as long."""
    for at in rows:
        e = np.where(on, np.hypot(np.maximum(np.abs(u) - half, 0), z - at), 9)
        sewn = np.exp(-((e - 0.0019) / 0.0010) ** 2)
        tooth = 0.5 + 0.5 * np.sin(u * 2 * np.pi / 0.0011)
        C = st.mix(C, thread, 0.75 * sewn * (0.6 + 0.4 * tooth))
        C = st.shade(C, 1 - 0.80 * step(0.0011, 0.0005, e))
        h = h + 0.0005 * sewn * (0.8 + 0.2 * tooth) - 0.0009 * step(0.0012, 0.0005, e)
    return C, h


FLY = -0.012  # how far to the side of the middle the front of the trousers closes


def p_trousers(t, o, w, fly):
    """Brown wool trousers of the 1870s: a button fly, slanted pockets, a waistband, and a crease worn flat long ago."""
    d = field.canvas(t, o, w, BARK, seam="#1f1610", thread="#4b3a2d", patches=False, seed=261, weave=False)
    C, h = d["color"], d["height"]
    x, z = t.P[:, 0], t.P[:, 2] - w
    fr = t.N[:, 1] < 0.1
    fleck = st.n_(t.Q, 420, 271, 2)
    C = st.mix(C, "#7b6550", 0.22 * step(0.9, 1.6, fleck))
    C = st.mix(C, "#1d1510", 0.22 * step(0.9, 1.6, -fleck))
    # the flap over the buttons ends at FLY, and a curved seam holds it: down beside the middle, then round to it
    end = -0.215
    edge = np.where(fr & (z < -0.036) & (z > end), np.abs(x - FLY + 0.014), 9)
    line, along = st.line(np.stack([x, z], 1), st.smooth([(0.036, -0.036), (0.036, -0.100), (0.034, -0.150), (0.024, -0.190), (0.000, end)]))
    line = np.where(fr, line, 9)
    flap = fr * (x > FLY - 0.014) * step(0.050, 0.046, x) * (z < -0.036) * (z > end)
    h = h + 0.0011 * flap * step(-0.014, -0.0115, x - FLY)
    C, h = st.shade(C, 1 - 0.60 * np.exp(-(edge / 0.0014) ** 2) * (x < FLY - 0.0135) - 0.18 * np.exp(-(edge / 0.005) ** 2) * (x < FLY - 0.0135)), h - 0.0005 * np.exp(-(edge / 0.0012) ** 2)
    C, h = buttonholes(C, h, x - FLY, t.P[:, 2], fly, 0.0088, fr & (np.abs(x - FLY) < 0.014), "#5a4635")
    # pockets that slant from the waistband to the side seam, and the waistband
    d_, s_ = st.line(np.stack([np.abs(x), z], 1), np.array([(0.098, -0.036), (0.138, -0.180)]))
    pocket = np.where(fr & (z < -0.034) & (z > -0.182), d_, 9)
    band = np.where(z > -0.06, np.abs(z + 0.036), 9)
    for q, a_ in ((pocket, s_), (band, x), ):
        cut = step(0.0017, 0.0003, q)
        C, h = st.shade(C, 1 - 0.55 * cut), h - 0.0008 * cut + 0.0006 * np.exp(-((q - 0.0035) / 0.0024) ** 2)
    for q, a_, off in ((line, along, 0.0), (line, along, 0.0055), (pocket, s_, 0.0050), (band, x, 0.0040), (edge, z, 0.0035)):
        k, g = st.stitch(q, a_, off, 0.0040, 0.0010)
        C, h = st.mix(st.shade(C, 1 - 0.38 * g), "#6b5543", 0.60 * k), h - 0.0005 * g + 0.0002 * k
    # bars of thread where it would tear
    for bx, bz, wide in ((0.006, end + 0.004, 0.006), (0.102, -0.046, 0.005), (0.135, -0.172, 0.005)):
        e = np.maximum(np.abs(np.abs(x) - bx if bx > 0.05 else x - bx) - wide, np.abs(z - bz) - 0.0013)
        C, h = st.mix(C, "#6b5543", 0.8 * step(0.0006, 0.0, np.where(fr, e, 9))), h + 0.0006 * step(0.0006, 0.0, np.where(fr, e, 9))
    return dict(d, color=C, height=h, cloth="tweed")


def loop_of_cloth():
    """A belt loop lying flat: a strip that bulges over the belt and is sewn down at both ends."""
    y = np.array([-0.028, -0.0265, -0.019, 0.019, 0.0265, 0.028])
    z = np.array([-0.0040, 0.0002, 0.0046, 0.0046, 0.0002, -0.0040])
    V = np.array([(x, q, r - (0.0022 if abs(x) > 0.005 else 0)) for q, r in zip(y, z) for x in (-0.0058, -0.0044, 0.0044, 0.0058)])
    return V, shapes.grid(4, len(y), closed=False)


def p_loop(t, L):
    C = st.shade(st.base(t, BARK), 1 + 0.06 * st.n_(t.P, 200, 281, 2))
    k, g = st.stitch(0.0058 - np.abs(L[:, 0]), L[:, 1], 0.0018, 0.0038, 0.0009)
    bar = step(0.0016, 0.0010, np.abs(np.abs(L[:, 1]) - 0.0245))
    C = st.mix(st.shade(C, 1 - 0.3 * g), "#6b5543", np.maximum(0.6 * k, 0.75 * bar))
    return dict(color=C, rough=np.full(len(C), 0.93, np.float32), height=-0.0003 * g + 0.0004 * bar, cloth="tweed")


def p_button(t, L, r, turn):
    """Horn with four holes, and waxed thread crossed through them."""
    d = p_horn(t)
    a_ = np.cos(turn) * L[:, 0] + np.sin(turn) * L[:, 1], np.cos(turn) * L[:, 1] - np.sin(turn) * L[:, 0]
    q = 0.24 * r
    hole = np.hypot(np.abs(a_[0]) - q, np.abs(a_[1]) - q)
    wire = np.minimum(np.where(np.abs(a_[1]) < q, np.abs(np.abs(a_[0]) - q), 9), 9)
    C = st.shade(d["color"], 1 - 0.85 * step(0.10 * r, 0.06 * r, hole))
    C = st.shade(C, 1 - 0.45 * np.exp(-((np.hypot(L[:, 0], L[:, 1]) / r - 0.68) / 0.06) ** 2))
    C = st.mix(C, "#a89a86", 0.85 * step(0.065 * r, 0.035 * r, wire))
    return dict(d, color=C, height=d["height"] - 0.0006 * step(0.10 * r, 0.05 * r, hole) + 0.0004 * step(0.07 * r, 0.03 * r, wire))


def p_horn(t):
    f = st.n_(t.P, 160, 41, 3)
    C = st.mix(st.shade(st.base(t, HORN), 1 + 0.18 * f), "#8a7763", 0.28 * step(0.3, 1.2, f))
    return dict(color=C, rough=np.full(len(C), 0.38, np.float32), height=0.00002 * f)


def worn_leather(t, wear, seed, col, worn):
    """Brown leather after twenty years outdoors: rubbed pale in spots, cracked where it bends."""
    C, h, r = hide(t, col, worn, wear, 0.58, seed)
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
    return dict(color=C, rough=np.clip(r + 0.25 * np.clip(dust, 0, 1), 0, 0.95), height=h, cloth="worn leather")


BOOT_TOP = oc.BOOT


def p_sole(t):
    """Stacked leather with a pale thread along the welt."""
    C, h, r = hide(t, "#3b2b20", "#86694c", 0.45 * step(0.4, 1.0, np.abs(t.N[:, 2])), 0.78, 8)
    side = np.abs(t.N[:, 2]) < 0.6
    lay = np.abs(np.mod(t.P[:, 2] / 0.0055, 1) - 0.5)
    C = st.shade(C, 1 - 0.30 * side * step(0.10, 0.02, lay))
    C = st.mix(C, "#8c785a", 0.25 * step(0.0, 1.0, st.n_(t.P, 40, 81, 3)))
    return dict(color=C, rough=r, height=h - 0.0003 * side * step(0.10, 0.02, lay))


def p_glove(t):
    return dict(st.work_glove(t, LEATHER, "#7d5b44", "#5b4232", grain=0), cloth="leather")


def felt(t, col, dust="#a58c6c"):
    big = st.n_(t.Q, 14, 2, 4, 0.6)
    C = st.mix(st.shade(st.base(t, col), 1 + 0.10 * big), dust, 0.16 * np.clip(big + 0.2, 0, 1))
    return C, np.zeros(len(C), np.float32), np.full(len(C), 0.96, np.float32)


def p_hat(t):
    row, rd = t.get("row"), t.get("ridge")
    th = np.arctan2(t.get("th")[:, 0], -t.get("th")[:, 1])
    C, h, r = felt(t, FELT, "#7d6149")
    big = st.n_(t.Q, 13, 17, 4, 0.65)
    C = st.mix(C, "#2b1c14", 0.45 * step(0.1, 1.2, big))
    C = st.mix(C, "#86644a", np.clip(rd * 130, 0, 0.45) + 0.35 * step(0.018, 0.0, t.hem) * step(-0.3, 0.8, st.n_(t.Q, 50, 18, 3)) * (row > 27) + 0.18 * step(0.3, 1.3, st.n_(t.Q, 24, 19, 4)))
    C = st.shade(C, 1 - np.clip(-rd * 90, 0, 0.35))
    z = t.Q[:, 2]
    crown = (row < 26.5) * (row > 12)
    sweat = step(0.040, 0.026, z + 0.005 * np.sin(5 * th) + 0.003 * st.n_(t.Q, 50, 20, 2)) * crown
    C = st.mix(C, "#2f2017", 0.45 * sweat)
    # a narrow leather band with a small slide on the left
    band = step(0.0105, 0.0100, np.abs(z - 0.0140)) * crown
    L, lh, lr = hide(t, "#4b2f22", "#85604a", 0.25 * step(0.0070, 0.0100, np.abs(z - 0.0140)), 0.52, 27)
    for e in (0.0074,):
        k, g = st.stitch(np.abs(z - 0.0140), th * 0.1, e, 0.0042, 0.0009)
        L = st.mix(st.shade(L, 1 - 0.25 * g), "#7d6046", 0.5 * k)
    C, h, r = C + (L - C) * band[:, None], h * (1 - band) + (lh + 0.0016) * band, r * (1 - band) + lr * band
    C = st.shade(C, 1 - 0.40 * crown * (1 - band) * step(0.0150, 0.0103, np.abs(z - 0.0140)))
    return dict(color=C, rough=r, height=h, cloth=[("felt", 0.45), ("leather", band)])


def p_hatedge(t):
    C, h, r = felt(t, "#4d3324")
    return dict(color=st.mix(C, "#86644a", 0.3), rough=r, height=h, cloth=[("felt", 0.45)])


def p_patch(t):
    """Black leather with a welted, stitched edge."""
    pr, ps = t.get("pr"), t.get("ps")
    C, h, r = hide(t, "#1b1a1b", "#4d4844", 0.30 * np.exp(-((pr - 0.90) / 0.05) ** 2) + 0.10 * step(0.2, 1.2, st.n_(t.P, 70, 51, 3)), 0.46, 52)
    rim = step(0.855, 0.885, pr)
    k, g = st.stitch(np.abs(pr - 0.815) * 0.030, ps, 0.0, 0.0034, 0.0008)
    C = st.mix(st.shade(C, 1 - 0.35 * g - 0.3 * np.exp(-((pr - 0.86) / 0.012) ** 2)), "#57504a", 0.65 * k)
    return dict(color=C, rough=r, height=h + 0.0009 * rim - 0.0003 * g + 0.0002 * k, cloth="leather")


def p_strap(t):
    C, h, r = hide(t, "#1d1b1b", "#57504a", 0.25, 0.55, 53)
    return dict(color=C, rough=r, height=h, cloth="leather")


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
    small = ("hat", "tie", "collar", "belt", "buckle", "patch", "feather", "quill", "boot", "shoe", "button", "star", "loop", "prong")  # on a sheet of their own, so that they are sharp
    gear_ = [p for p in body if any(q in p.name for q in small) and not p.name.startswith("coat")]  # the coat's own things have to stay with it, see hanging() in joints.py
    for p in body:
        if any(q in p.name for q in ("buckle", "prong", "star")):  # hard things keep sharp edges
            p.own["N"] = a.crisp(p.x, p.F)
        elif "button" in p.name:  # and these are round all over
            p.own["N"] = a.crisp(p.x, p.F, 85)
        if any(q in p.name for q in ("buckle", "prong", "star", "button")):
            p.scale *= 1.5
    return H, B, a.sheets(body=([p for p in body if p not in gear_], res), gear=(gear_, res), gloves=(hand, res // 2))
