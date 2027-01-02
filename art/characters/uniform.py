"""Soldiers' clothes, cut and draped: a combat shirt with long sleeves and a collar that stands up. Trousers come from tailor.py (straight) and field.py (tucked into the boots)."""
import numpy as np
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import field
import fit
import gear
import mounts
import pbd
import sew
import shapes
import shell
import skel
import stuff as st
import tailor
from ink import Ink
from skinpaint import step

ARMS = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")


def limbs(names):
    return [i for i, k in enumerate(names) if k.split("_")[0] in ARMS]


def collar_top(y, neck, high):
    """How high the collar stands: lower under the chin than at the nape."""
    return neck[2] + high + 0.36 * (y - neck[1])


def combat_shirt(H, B, body, bodies, high=0.034, sleeve=0.965, room=0.004, arms=0.014, neckroom=0.0045, folds=(0.030, 0.070), lived=0.022, seed=91, count=8600, name="shirt"):
    """A shirt made to be worn under a plate carrier: close on the body, roomy in the sleeves, tucked into the trousers.
    high = height of the collar above the base of the neck, sleeve = where the sleeves end on the forearm, room = on the body, arms = more of it in the sleeves."""
    names = skel.weights()[1]
    n = {k: i for i, k in enumerate(names)}
    neck, w, limb = B["neck_01"][1], B["pelvis"][1], limbs(names)
    fingers = [i for i in limb if names[i].split("_")[0] not in ("upperarm", "lowerarm", "hand")]

    def keep(p, q):
        W = skel.weights()[0][q].mean(0)
        if p[2] > collar_top(p[1], neck, high) or W[fingers].sum() > 0.02:
            return False
        for s in "lr":
            if W[n["lowerarm_" + s]] + W[n["hand_" + s]] > 0.45 and fit.frac(p, B, "lowerarm_" + s) > sleeve:
                return False
        return p[2] > w[2] - 0.05 or W[limb].sum() > 0.5
    x, F, W = c.surface(H, 1, keep)
    x, F, W = c.compact(x, c.largest(F, len(x)), W)
    x = c.hem(x, F)
    arm = W[:, limb].sum(1)
    along = np.maximum(*(np.where((x[:, 0] > 0) == (s == "l"), fit.frac(x, B, "lowerarm_" + s), -1) for s in "lr"))
    cuff = step(0.80, 0.90, along) * (arm > 0.5)
    low = step(w[2] + 0.10, w[2] + 0.03, x[:, 2]) * (1 - arm)
    up = step(0.060, 0.040, collar_top(x[:, 1], neck, high) - x[:, 2]) * (np.abs(x[:, 0]) < 0.12)
    flat = c.relax(x, F, 36, 0.6)
    ease = 0.0065 + arms * arm * (1 - 0.72 * cuff) + room * (1 - arm) * (1 - low) + neckroom * up
    a_ = c.relax(flat + c.normals(flat, F) * ease[:, None], F, 22, 0.6)
    y, F2 = c.even(c.clear(a_, body, 0.0045), F, count, name)
    x, W, arm, cuff = c.carry(a_, y, x, W, arm, cuff)
    F = F2
    b = c.border(F, len(x))
    gap = collar_top(y[:, 1], neck, high) - y[:, 2]
    collar = step(0.066, 0.046, gap) * step(0.13, 0.10, np.abs(y[:, 0]))
    pin = np.clip(np.maximum.reduce([step(w[2] + 0.030, w[2] + 0.005, y[:, 2]) * (arm < 0.3), 0.92 * collar, 0.75 * cuff, 0.9 * b * (arm > 0.5)]), 0, 1)

    def longer(m, d):  # the sleeves are cut long and pushed up a little: most folds are round the elbow
        a = step(0.18, 0.23, np.abs(m[:, 0]))
        return 1 + (folds[0] + (folds[1] - folds[0]) * a) * np.where(a > 0.5, np.abs(d[:, 0] * 0.55) + np.abs(d[:, 2] * 0.83), np.abs(d[:, 2])) ** 2 + fit.lived(m, 0.075, lived, seed)
    z = pbd.drape(y, F, y, pin, bodies, gap=0.0045, scale=longer, steps=120, name=name, bend=0.11)
    A, F = c.catmull(np.concatenate([z, y, pin[:, None], arm[:, None], cuff[:, None], W], 1), F)
    z, y, pin, arm, cuff, W = A[:, :3], A[:, 3:6], A[:, 6], A[:, 7], A[:, 8], A[:, 9:]
    z = pbd.drape(z, F, y, pin, bodies, gap=0.0045, scale=longer, steps=50, name=name + ", fine", bend=0.06, self_gap=0.003)
    k = step(0.064, 0.046, collar_top(z[:, 1], neck, high) - z[:, 2]) * (np.abs(z[:, 0]) < 0.12)
    z = c.relax(c.hem(z, F, 30), F, 12, 0.5, hold=1 - np.maximum(k, cuff))
    z = c.untie(z, F)
    return dict(x=z, F=F, W=W, rest=y, arm=arm, cuff=cuff)


# ---------------------------------------------------------------- where a point is on a sleeve or a leg

def on_arm(Q, B):
    """For points of a shirt as it was cut: metres down the arm from the shoulder, metres round it (0 on its outside, + to the front), and where the elbow and the wrist are."""
    left = Q[:, 0] > 0
    down, round_ = np.zeros(len(Q), np.float32), np.zeros(len(Q), np.float32)
    for s in "lr":
        m = left == (s == "l")
        a0, a1, w = B["upperarm_" + s][1], B["lowerarm_" + s][1], B["lowerarm_" + s][2]
        L = np.linalg.norm(a1 - a0)
        q = Q[m]
        best = None
        for p, e, off in ((a0, a1, 0.0), (a1, w, L)):
            l = np.linalg.norm(e - p)
            ax = (e - p) / l
            t = (q - p) @ ax
            o = np.array([1.0 if s == "l" else -1.0, 0, 0.45])
            o -= ax * (o @ ax)
            o /= np.linalg.norm(o)
            f = np.cross(ax, o)
            f *= -np.sign(f[1])
            r = q - p - ax * t[:, None]
            an = np.arctan2(r @ f, r @ o)
            if best is None:
                best = t + off, an
            else:
                k = np.clip((best[0] - L + 0.02) / 0.04, 0, 1)
                best = best[0] * (1 - k) + (t + off) * k, np.where(k > 0.5, an, best[1])
        down[m], round_[m] = best[0], best[1] * 0.056
    return down, round_, np.linalg.norm(B["lowerarm_l"][1] - B["upperarm_l"][1]), np.linalg.norm(B["lowerarm_l"][2] - B["lowerarm_l"][1]) + np.linalg.norm(B["lowerarm_l"][1] - B["upperarm_l"][1])


def on_leg(P, B):
    """For points of trousers: metres round the leg, 0 in front, + to the outside, and the radius used."""
    ax = np.abs(P[:, 0])
    z = [B["foot_l"][1][2], B["calf_l"][1][2], B["thigh_l"][1][2] - 0.06]
    cx, cy = (np.interp(P[:, 2], z, [B["foot_l"][1][i], B["calf_l"][1][i], B["thigh_l"][1][i]]) for i in (0, 1))
    r = np.interp(P[:, 2], z, [0.078, 0.078, 0.100])
    return (np.arctan2(ax - cx, -(P[:, 1] - cy)) * r).astype(np.float32), r.astype(np.float32)


# ---------------------------------------------------------------- pieces for the game

def raised(x, F, k, high):
    """Pockets stand off the cloth: k says where."""
    return x + c.normals(c.relax(x, F, 6, 0.6), F) * (high * k)[:, None]


def over_gloves(x, F, near, gloves, gap, close, most=0.0062):
    """The ends of the sleeves lie round the gloves, not in them. near = 0 to 1, where to look; close = 0 to 1, where the cuff is buttoned and stands off by no more than `most`."""
    t, k = c.bvh(gloves["x"], gloves["F"]), near > 0
    A = c.neighbours(F, len(x))
    A = A.multiply(1 / np.maximum(np.asarray(A.sum(1)), 1)).tocsr()
    x = np.array(x, float)
    for i in range(12):
        d = np.zeros_like(x)
        d[k] = c.clear(x[k], t, gap) - x[k]
        for j in np.flatnonzero(close > 0):
            q, n = t.find_nearest(x[j])[:2]
            h = (x[j] - np.array(q)) @ np.array(n)
            if h > most:
                d[j] -= np.array(n) * ((h - most) * close[j])
        for _ in range(8):  # what is pushed takes its surroundings along, the edge too
            d = 0.4 * d + 0.6 * (A @ d)
        x += 1.6 * d * near[:, None]
        if i in (5, 9):
            x += (c.hem(x, F, 12) - x) * near[:, None]
    return x


def shirt_pieces(q, B, rig, paint, edge, count=4200, pocket=None, over=(0.0, 0.0), hide=True, gloves=None, untied=30):
    """The shirt as one piece with flat sleeves. What the plates cover for good is left out. pocket(down, round) = where pockets stand off the sleeves. untied = rounds of parting folds that cross in the light mesh; many of them draw a narrow cuff together."""
    names = skel.weights()[1]
    x, F, arm = q["x"].copy(), q["F"], q["arm"]
    hips, neck = B["pelvis"][1], B["neck_01"][1]
    down, round_, elbow, wrist = on_arm(q["rest"], B)
    if pocket is not None:
        x = raised(x, F, pocket(down, round_) * (arm > 0.45), 0.0040)
    if gloves is not None:
        x = c.untie(over_gloves(x, F, step(wrist - 0.100, wrist - 0.080, down) * (arm > 0.5), gloves, 0.0036, step(wrist - 0.062, wrist - 0.044, down) * (arm > 0.5)), F, 30)
    W = np.array(q["W"], float)
    W0 = tailor.without_legs(W, names, x[:, 2], hips[2])
    W = W0 * step(0.60, 0.40, arm)[:, None] + W * (1 - step(0.60, 0.40, arm))[:, None]
    legs = [i for i, k in enumerate(names) if k.split("_")[0] in ("thigh", "calf")]
    W[:, names.index("pelvis")] += W[:, legs].sum(1) * (arm < 0.5)
    W[:, legs] *= (arm >= 0.5)[:, None]
    hang = (arm > 0.5) & (np.abs(x[:, 0]) > 0.24)  # a hanging sleeve takes nothing from the hips beside it
    off = [i for i, k in enumerate(names) if k in ("pelvis", "spine_01", "spine_02", *(names[j] for j in legs))]
    W[np.ix_(hang, off)] = 0
    W /= W.sum(1, keepdims=True)
    k = step(rig.lo - 0.05, rig.lo + 0.01, x[:, 2]) * step(rig.hi + 0.05, rig.hi - 0.03, x[:, 2]) * step(0.40, 0.12, arm)
    W = W * (1 - k)[:, None] + rig.by_height(x) * k[:, None]  # under the plates it moves with them
    gone = (x[:, 2] < over[0]) & (arm < 0.5)
    if hide:
        for m in (rig.front, rig.back):
            d = (x - m.at) @ m.z
            u, v = m.uv(x).T
            gone |= (arm < 0.35) & (d > -0.14) & (np.abs(u) < np.interp(v, [-0.14, 0.05, 0.13], [0.085, 0.085, 0.035])) & (v > -0.135) & (v < 0.125)
    G = sew.largest_parts(F[~gone[F].all(1)], len(x), 400)
    x, G, W, rest, arm, cuff, down, round_ = c.compact(x, G, W, q["rest"], arm, q["cuff"], down, round_)
    W = sew.ease_weights(x, G, W, reach=0.05, it=60)
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G), arm=arm, down=down, round=round_)
    y, T = a.lighter(x, G, count)
    y = c.untie(y, T, untied)
    if gloves is not None:
        ya, yd = sew.nearest(x, y, arm, down)
        low = (yd > wrist - 0.085) & (ya > 0.5)
        y[low] = c.clear(y[low], c.bvh(gloves["x"], gloves["F"]), 0.0022)
    m = y[T].mean(1)
    ra, rr, rd = sew.nearest(x, m, arm, round_, down)
    lab = (m[:, 1] > neck[1] + 0.010).astype(int)
    lab = np.where(ra > 0.45, np.where(m[:, 0] > 0, 2, 5) + np.digitize(rr, (-0.060, 0.060)), lab)
    w = np.array(sew.nearest(x, y, W)[0])
    # where a sleeve lies against the body, its elbow must not follow the chest
    below = np.array([n.startswith(("lowerarm", "hand")) for n in names])
    trunk = np.array([n.startswith(("spine", "pelvis", "clavicle", "neck", "thigh")) for n in names])
    k = (w[:, below].sum(1) > 0.05) & (w[:, trunk].sum(1) > 0)
    w[np.ix_(k, trunk)] = 0
    w[k] /= w[k].sum(1, keepdims=True)
    out = [a.Piece("shirt", y, T, h, a.tidy(lab, T), paint, 1.0, [(2, 3), (3, 4), (5, 6), (6, 7)], W=w)]
    v, f = sew.rim(y, T, c.normals(y, T), 0.0060)
    mid = v[f].mean(1)
    f = f[(mid[:, 2] > neck[2] - 0.04) | (np.abs(mid[:, 0]) > 0.30)]
    v, f, rw = c.compact(v, f, sew.nearest(y, v, w)[0])
    out.append(a.Piece("shirt edge", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), edge, 0.6, W=rw))
    return out


def trouser_pieces(x, F, W, rest, B, paint, count=4200, pocket=None, high=0.006, scale=0.95, middle=False):
    """Trousers as one piece of four panels. middle = edges along the seam in the middle, for a fly seen from close up."""
    if pocket is not None:
        u, r = on_leg(x, B)
        x = raised(x, F, pocket(u, x[:, 2]), high)
    h = a.hi(x, F, rest=rest, ridge=sew.ridges(x, F))
    y, T = a.lighter(x, F, count)
    if middle:
        y, T = a.along_middle(y, T, x)
    m = y[T].mean(1)
    lab = a.tidy((m[:, 0] < 0) * 2 + (m[:, 1] > np.interp(m[:, 2], *tailor.side_line(B))), T)
    return a.Piece("trousers", y, T, h, lab, paint, scale, W=sew.nearest(x, y, W)[0])


def sole(q, s, lugs=24, high=0.038, floor=-0.020, lip=0.0025):
    """A thick lugged sole under one boot: a smooth band above, blocks with gaps between them below, and a hollow in front of the heel. floor = how far the ground is below the foot, lip = how far its upper edge reaches in to the leather. Returns points and triangles."""
    p = q["x"][(q["side"] == s) & (q["kind"] > 0)]
    y0, y1 = p[:, 1].min() - 0.002, p[:, 1].max() + 0.004
    y = y0 + (y1 - y0) * (1 - np.cos(np.linspace(0, np.pi, 24))) / 2
    near = [p[np.abs(p[:, 1] - np.clip(v, y0 + 0.012, y1 - 0.012)) < 0.014] for v in y]
    lo, hi = np.array([(k[:, 0].min(), k[:, 0].max()) for k in near]).T
    for _ in range(2):
        lo[1:-1], hi[1:-1] = (lo[:-2] + 2 * lo[1:-1] + lo[2:]) / 4, (hi[:-2] + 2 * hi[1:-1] + hi[2:]) / 4
    mid, half = (lo + hi) / 2, (hi - lo) / 2 + 0.0035
    front, back = (y - y0) / 0.050, (y1 - y) / 0.036  # round at both ends
    half = half * np.sqrt(np.clip(1 - np.clip(1 - front, 0, 1) ** 2.4, 0, 1)) * np.sqrt(np.clip(1 - np.clip(1 - back, 0, 1) ** 2.4, 0, 1))
    ring = np.concatenate([np.stack([mid - half, y], 1), np.stack([mid + half, y], 1)[1:-1][::-1]])
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.concatenate([ring, ring[:1]]), axis=0), axis=1))]
    n = lugs * 4
    t = (np.arange(n) + np.tile([-0.35, 0.35, -0.35, 0.35], lugs)) / n * L[-1]
    R = np.stack([np.interp(np.mod(t, L[-1]), L, np.r_[ring[:, j], ring[0, j]]) for j in (0, 1)], 1)
    way = mounts.inwards(R)
    cut = np.where(np.arange(n) % 4 >= 2, 1.0, 0.0)  # every second block is a gap
    heel = y1 - 0.082
    arch = np.exp(-((R[:, 1] - heel) / 0.020) ** 4)
    toe = step(y0 + 0.045, y0 - 0.005, R[:, 1])
    z0 = 0.0085 * np.maximum(cut * 0.9, arch) + 0.0035 * toe
    rows = [np.column_stack([R + way * (0.0035 * cut + 0.002)[:, None], z0]), np.column_stack([R + way * (0.0035 * cut)[:, None], np.maximum(z0, 0.0015 + 0.0035 * toe)]),
            np.column_stack([R + way * (0.0035 * cut)[:, None], 0.0115 + 0.002 * toe]), np.column_stack([R, 0.0135 + 0.002 * toe]), np.column_stack([R, np.full(n, high - 0.003) + 0.002 * toe]), np.column_stack([R + way * lip, np.full(n, high) + 0.002 * toe])]
    if lip > 0.0025:  # a flat welt between its rounded edge and the leather
        rows[-1:] = [np.column_stack([R + way * 0.0020, np.full(n, high - 0.0005) + 0.002 * toe]), np.column_stack([R + way * lip, np.full(n, high) + 0.002 * toe])]
    V = np.concatenate(rows) + (0, 0, floor)
    f = a.tris(shapes.grid(n, len(rows)))
    v2, f2 = shell.cut_out(rows[0][:, :2], [], np.zeros((0, 2)), 0.001)
    k = cKDTree(rows[0][:, :2]).query(v2)[1]
    f2 = k[f2]
    if np.cross(*(V[f2[0, j]] - V[f2[0, 0]] for j in (1, 2)))[2] > 0:
        f2 = f2[:, ::-1]
    m = np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]])
    if (m * (V[f].mean(1) - V.mean(0)) * (1, 1, 0)).sum() < 0:
        f = f[:, ::-1]
    return V, np.concatenate([f, f2]), np.r_[np.zeros(len(f), int), np.ones(len(f2), int)]


def lace_spots(tree, s, foot, high, rows, low=0.030, wide=0.0178):
    """Where the laces turn on both sides of the tongue: places and the ways out of the leather. The same look at the instep as gear.laces."""
    P, N = [], []
    for z in np.linspace(low, high, rows + 1):
        for k in (-1, 1):
            h, n, *_ = tree.ray_cast(mounts.Vector((s * (foot[0] + 0.004) + k * wide, -0.6, z + 0.40)), mounts.Vector((0, 0.78, -0.625)))
            if h is not None:
                P.append(h), N.append(n)
    return np.array(P), np.array(N)


def lace_hook(name, at, out, side, pal, W):
    """A speed hook: a flat neck riveted to the boot and a round head bent over the lace."""
    m = mounts.Flat(at + out * 0.0002, out)
    way = np.sign((m(np.array([1.0]), np.array([0.0]), np.array([0.0])) - m(np.array([0.0]), np.array([0.0]), np.array([0.0])))[0, 0]) * side  # u to the outside of the boot

    def paint(t):
        k = Ink(t, pal, "polymer", pal["eyelet"], rough=0.36)
        k.m = np.full(len(t.P), 0.75, np.float32)
        return k.worn(t.e, 0.35, 0.0010).done()
    q = np.arange(8) / 8 * 2 * np.pi
    head = np.stack([np.cos(q), np.sin(q)], 1) * 0.0048 + (way * 0.0052, 0)
    neck = mounts.box(0.0110, 0.0042, 0.0006, 1, (way * 0.0005, 0))
    return [mounts.pad(name, m, head, [(0.0004, 0.0024), (0.0, 0.0032), (0.0, 0.0040), (0.0014, 0.0050)], paint, W=W, scale=1.2), mounts.pad(name + " neck", m, neck, [(0, 0.0), (0, 0.0024)], paint, W=W, scale=1.0)]


def boot_pieces(q, B, bx, bW, pal, paint, lace, rows=5, high=0.150, bow=0.0, count=760, lugs=24, lip=0.0025, lace_r=0.0017, hooks=True):
    """Both boots: suede and canvas above, a lugged sole, laces."""
    out, foot, shin = [], B["foot_l"][1], B["calf_l"][1]
    soft = lambda y: sew.blend(y, sew.nearest(bx, np.column_stack([y[:, :2], np.maximum(y[:, 2], 0.004)]), bW)[0], 0.03)
    for s in (1, -1):
        me = (q["kind"] == 0) & (q["side"] == s)
        x, F = c.compact(q["x"], q["F"][me[q["F"]].all(1)])[:2]
        y, T = a.lighter(x, F, count)
        m = y[T].mean(1)
        mid = np.interp(m[:, 2], [foot[2], shin[2]], [foot[0], shin[0]])
        lab = a.tidy((np.abs(m[:, 0]) > np.where(m[:, 2] < 0.10, foot[0] + 0.004, mid)).astype(int), T, 3, 20)
        w = soft(y)
        tree = c.bvh(x, F)
        at, out_ = lace_spots(tree, s, foot, high, rows, 0.030 if bow else 0.022)
        hooked = (at[:, 2] > 0.100) & hooks

        def p_boot(t, at=at, hooked=hooked):
            t.spots = at, hooked
            return paint(t)
        out.append(a.Piece(f"boot {s}", y, T, a.hi(x, F), lab, p_boot, 1.0, W=w))
        for i in np.nonzero(hooked)[0]:
            out.extend(lace_hook(f"hook {s} {i}", at[i], out_[i], np.sign(at[i, 0] - s * (foot[0] + 0.004)), pal, sew.nearest(y, at[i][None], w)[0][0]))
        v, f, lab = sole(q, s, lugs, lip=lip)

        def p_sole(t):
            k = Ink(t, pal, "gum")
            z, side = t.P[:, 2] + 0.020, t.N[:, 2] > -0.6
            k.cut(np.where(side, z - 0.0150, 9), 0.0010, 0.0006, 0.30).cut(np.where(side, z - 0.0300, 9), 0.0010, 0.0006, 0.25)
            
            u, w = np.abs(t.P[:, 0]) - foot[0], t.P[:, 1]
            chev = np.abs(np.mod((w + 0.7 * np.abs(u)) / 0.024, 1) - 0.5) * 0.024 - 0.0045  # blocks like arrowheads under the foot
            k.up(np.where(side, 0, 0.0030 * step(0.0, 0.0014, chev))).dim(np.where(side, 0, 0.35 * step(0.0012, -0.0010, chev)))
            return k.dust(np.where(side, 0.25 * step(0.016, 0.0, z), 0.4)).worn(np.where(side, np.abs(z - 0.0365), 9), 0.2, 0.003).done()
        out.append(a.Piece(f"sole {s}", v, f, a.hi(v, f), lab, p_sole, 0.95, W=soft(v)))
        v, f = gear.laces(tree, s, foot, 0.030, high, rows, lace_r, bow) if bow else field.lacing(tree, s, foot, rows, high)
        out.append(a.Piece(f"laces {s}", v, f, a.hi(v, f), np.zeros(len(a.tris(f)), int), lace, 0.7, W=sew.nearest(y, v, w)[0]))
    return out


def desert_boot(t, B, pal, high, cap=False, quilt=False):
    """Suede on the foot and round the laces, canvas on the shaft, double rows of stitches, eyelets. cap = a seam over the toes, quilt = padded bands on the shaft."""
    k = Ink(t, pal, "suede")
    x, y, z = t.P.T
    foot = B["foot_l"][1]
    ax = np.abs(x) - foot[0] - 0.004
    front = t.N[:, 1] < 0.35
    toe = foot[1] - 0.120
    # the facing round the laces: a band on both sides of the tongue, from the toes up
    up = (z > 0.055) & (y > toe + 0.012)
    wide = 0.030 + 0.006 * step(0.10, 0.06, z)
    face = np.where(up & front, np.abs(ax) - wide, 9)
    tongue = np.where(up & front, np.abs(ax) - 0.0105, 9)
    vamp = z - 0.066 + 0.55 * np.clip(y - foot[1] + 0.03, 0, 1) * (y < foot[1] + 0.035) - 1.2 * np.clip(y - foot[1] - 0.035, 0, 1)  # the lower edge of the canvas
    heel = np.where(y > foot[1] + 0.005, z - 0.098 + 0.9 * np.clip(foot[1] + 0.055 - y, 0, 1), 9)
    low = np.minimum(vamp, heel)
    cloth = (low > 0) & (face > 0) & (z < high - 0.030) & (y > foot[1] - 0.060)
    strip = np.where((y > foot[1] + 0.02) & (z > 0.09), np.abs(np.abs(x) - foot[0]) - 0.013, 9)
    cloth &= strip > 0
    k.over(cloth, "sailcloth")
    if quilt:
        for q in (high - 0.062, high - 0.094, high - 0.126):
            d = np.where(cloth, np.abs(z - q), 9)
            k.sew(d, x + y, 0.0, 0.0036).up(0.0016 * np.minimum(d / 0.010, 1) * cloth)
    else:
        for i, q in enumerate((0.112, 0.124, 0.137)):
            k.up(0.0009 * np.sin((z - q) * 2 * np.pi / 0.013 + 2 * st.n_(t.P, 22, 671, 2)) * cloth * np.exp(-((z - 0.124) / 0.022) ** 2))
    k.up(-0.0012 * cloth - 0.0016 * (tongue < 0)).dim(0.16 * (tongue < 0))
    lines = [face, np.where((face > 0) & (z < high - 0.03), low, 9), strip, np.where(z > 0.05, z - high + 0.030, 9)]
    if cap:
        lines.append(np.where(z > 0.03, y - toe - 0.9 * ax ** 2 * 7, 9))
    for d in lines:
        k.seam(-d, x * 0.7 + y + z, (0.0026, 0.0060), deep=0.0009, roll=0.0005, pucker=0.0, much=0.42, gap=0.0036)
    k.cut(tongue, 0.0016, 0.0010, 0.55)
    spots, hooks = getattr(t, "spots", (np.zeros((0, 3)), np.zeros(0, bool)))
    for q, hook in zip(spots, hooks):  # brass eyelets painted to match; the hooks above them are shapes, with a rivet below
        e = np.linalg.norm(t.P - q.astype(np.float32), axis=1)
        ring = step(0.0050, 0.0044, e)
        k.dim(0.35 * step(0.0066, 0.0048, e) * (1 - ring)).tint(pal["eyelet"], 0.95 * ring).up(0.0010 * ring * step(0.0050, 0.0036, e))
        if not hook:
            k.hole(e - 0.0021, 0.0016, 0.85)
        k.m = np.maximum(k.m, 0.75 * ring * (e > 0.0021)).astype(np.float32)
        k.r = (k.r * (1 - ring) + 0.38 * ring).astype(np.float32)
    crease = np.exp(-((y - foot[1] + 0.070) / 0.020) ** 2) * step(0.03, 0.055, z)
    w = np.abs(st.n_(t.P * np.float32([0.5, 1.7, 1.0]), 80, 681, 2))
    c_ = np.exp(-(w / 0.10) ** 2) * crease
    k.dim(0.16 * c_).up(-0.0007 * c_)
    k.tint(pal["suede_dark"], 0.35 * step(0.3, 1.4, st.n_(t.P, 34, 691, 4, 0.6) + 0.5 * step(0.055, 0.035, z)))
    return k.worn(t.hem, 0.3, 0.003).dust(0.5 * step(0.07, 0.03, z)).done()


def lace_paint(pal):
    return lambda t: Ink(t, pal, "web", pal["lace"], across=t.P[:, 2] + t.P[:, 0]).done()
