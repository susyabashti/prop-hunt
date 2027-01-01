"""Blackbeard's game pieces and how each one is painted."""
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

import assemble as a
import cloth as c
import field
import fingers
import fit
import gear
import sew
import shapes
import skel
import stuff as st
import tailor
import where
from hunters.blackbeard import body as look
from hunters.blackbeard import clothes as bc
from hunters.nonna.sheets import hangs
from skinpaint import rgb, step

BLACK, WORN, THONG, CRIMSON = "#1e1a18", "#6f5a45", "#7d6a4d", "#7c1a16"
PEWTER, BRASS, BLUED = "#8f8f8b", "#a8823f", "#4a4b4e"
UP = np.array([0, 0, 1.0])


# ---------------------------------------------------------------- shapes

def turned(x, axis, end, prof, n=24, reach=0.11):
    """A broad stiff edge turned back over a limb: a cuff or the top of a boot. axis = (start, end) of the limb, end = where the edge is along it in metres,
    prof = for every row, how far back from the edge it is and how far off the cloth."""
    u0, u1 = (np.asarray(q, float) for q in axis)
    d = (u1 - u0) / np.linalg.norm(u1 - u0)
    e1 = np.cross(d, (0, 1.0, 0))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    s = (x - u0) @ d
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rows, R = [], None
    close = np.linalg.norm(x - u0 - d * s[:, None], axis=1) < reach
    last = s[close].max() - 0.008 if (s[close].max() - end) < 0.05 else 9
    for h, o in prof:
        at = end - h
        p = x[(np.abs(s - min(at, last)) < 0.010) & close]
        q = p - u0 - d * ((p - u0) @ d)[:, None]
        mid = (q.max(0) + q.min(0)) / 2
        an, r = np.arctan2((q - mid) @ e2, (q - mid) @ e1), np.linalg.norm(q - mid, axis=1)
        now = np.array([r[np.abs((an - k + np.pi) % (2 * np.pi) - np.pi) < 0.28].max(initial=0.02) for k in th])
        for _ in range(3):
            now = (np.roll(now, 1) + 2 * now + np.roll(now, -1)) / 4
        R = now if R is None or o <= 0 else np.maximum(now, R - 0.002)
        rows.append(u0 + mid + d * at + (e1 * np.cos(th)[:, None] + e2 * np.sin(th)[:, None]) * (R + o)[:, None])
    V = np.concatenate(rows)
    F = shapes.grid(n, len(prof))
    m = np.repeat([r.mean(0) for r in rows], n, 0)
    if ((V - m) * c.normals(V, F))[2 * n:5 * n].sum() < 0:
        F = F[:, ::-1]
    return V, F


def turned_piece(name, x, axis, end, prof, n, W, scale=1.0, **how):
    """turned() as a game piece. W = gives the bone weights of its points."""
    v, f = turned(x, axis, end, prof, n, **how)
    k = np.linspace(0, len(prof) - 1, (len(prof) - 1) * 4 + 1)
    fine = np.array(prof, float)
    for _ in range(1):
        fine = np.stack([np.interp(k, np.arange(len(prof)), fine[:, j]) for j in range(2)], 1)
    hv, hf = turned(x, axis, end, fine, 4 * n, **how)
    ang = np.tile(np.linspace(0, 2 * np.pi, 4 * n, endpoint=False), len(k))
    T = a.tris(f)
    j = T % n
    lab = np.where(np.ptp(j, 1) > n // 2, 1, (j.min(1) >= n // 2).astype(int))
    h = a.hi(hv, hf, row=np.repeat(k, 4 * n).astype(np.float32), cs=np.stack([np.cos(ang), np.sin(ang)], 1).astype(np.float32))
    return a.Piece(name, v, T, h, lab, p_cuff, scale, [(0, 1)], W=W(v)), v, f


def pistol():
    """A small flintlock, our own shape: barrel along +x, its flat side towards y, the butt down and back. Returns wood, steel and brass parts."""
    k = np.linspace(0, 1, 8)
    x = np.interp(k, [0, 0.10, 0.28, 0.42, 0.55, 1], [-0.092, -0.084, -0.046, -0.010, 0.030, 0.165])
    z = np.interp(k, [0, 0.10, 0.28, 0.42, 0.55, 1], [-0.078, -0.058, -0.018, -0.003, -0.004, -0.001])
    r = np.interp(k, [0, 0.10, 0.28, 0.42, 0.55, 1], [0.0145, 0.0135, 0.0120, 0.0135, 0.0115, 0.0085])
    wood = shapes.tube(np.stack([x, 0 * x, z], 1), r, 6, up=(0, 1.0, 0))
    barrel = sew.lathe([(0.0003, -0.032), (0.0098, -0.032), (0.0092, 0.030), (0.0074, 0.160), (0.0086, 0.166), (0.0086, 0.178), (0.0052, 0.1785), (0.0046, 0.168), (0.0003, 0.166)], 7)
    b = np.column_stack([barrel[0][:, 2], barrel[0][:, 0], barrel[0][:, 1] + 0.0105])
    plate = shapes.slab(np.array([(-0.034, -0.009), (-0.005, -0.012), (0.032, -0.006), (0.034, 0.004), (0.004, 0.008), (-0.032, 0.004)]), np.full(6, 0.0150), np.full(6, 0.0110))
    turn = lambda v: np.column_stack([v[:, 0], v[:, 2], v[:, 1]])
    cock = shapes.tube(np.array([(-0.014, 0.0165, 0.000), (-0.021, 0.0175, 0.016), (-0.014, 0.0165, 0.029), (-0.001, 0.0150, 0.031)]), np.array([0.0052, 0.0040, 0.0042, 0.0034]), 5, up=(0, 1.0, 0))
    pan = shapes.tube(np.array([(0.012, 0.0150, 0.010), (0.017, 0.0150, 0.021), (0.019, 0.0145, 0.034)]), np.array([0.0062, 0.0050, 0.0026]), 5, up=(0, 1.0, 0))
    steel = sew.merge((b, barrel[1]), (turn(plate[0]), np.asarray(plate[1])[:, ::-1]), cock, pan)[:2]
    t = np.linspace(0, np.pi, 6)
    guard = shapes.tube(np.stack([0.002 + 0.024 * np.cos(t), 0 * t, -0.014 - 0.021 * np.sin(t)], 1), 0.0021, 4, up=(0, 1.0, 0))
    cap = sew.lathe([(0.0004, -0.0110), (0.0110, -0.0085), (0.0172, -0.0005), (0.0165, 0.0070), (0.0140, 0.0085)], 7)
    f = np.array([-0.35, 0, -1.0]) / np.hypot(0.35, 1)
    M = np.stack([np.cross((0, 1.0, 0), -f), (0, 1.0, 0), -f], 1)
    ring = sew.lathe([(0.0098, -0.005), (0.0110, -0.004), (0.0110, 0.004), (0.0098, 0.005)], 7)
    brass = sew.merge(guard, (cap[0] @ M.T + (-0.0935, 0, -0.082), cap[1]), (np.column_stack([ring[0][:, 2] + 0.118, ring[0][:, 0], ring[0][:, 1] * 1.35 + 0.0045]), ring[1]))[:2]
    return wood, steel, brass


def hourglass(h=0.043, r=0.0195):
    """A small sand glass in a brass frame, standing upright. Returns frame, glass and sand."""
    plate = lambda z: sew.lathe([(0.0004, z - 0.0026), (r * 1.18, z - 0.0026), (r * 1.25, z), (r * 1.18, z + 0.0026), (0.0004, z + 0.0026)], 8)
    posts = [shapes.tube(np.array([(r * 1.02 * np.cos(k), r * 1.02 * np.sin(k), q) for q in (-h, 0.0, h)]), np.array([0.0021, 0.0028, 0.0021]), 4) for k in np.radians((90, 210, 330))]
    frame = sew.merge(plate(-h), plate(h), *posts)[:2]
    glass = sew.lathe([(0.0125, -h + 0.002), (0.0155, -h * 0.62), (0.0118, -h * 0.24), (0.0028, 0.0), (0.0118, h * 0.24), (0.0155, h * 0.62), (0.0125, h - 0.002)], 7)
    return frame, glass


def whip(d, along, pitch=0.0135, long=0.0085, wide=0.0024, slant=0.55):
    """Thick leather lacing that goes over an edge or a seam in slanted turns. d = signed or plain distance to it. Returns the lacing and the holes at its ends."""
    k = np.abs(np.mod(along / pitch + slant * d / pitch, 1) - 0.5) * pitch
    d = np.abs(d)
    on = step(wide, wide * 0.55, k) * step(long, long * 0.86, d)
    hole = step(wide * 1.5, wide * 0.7, np.hypot(k, d - long))
    return on, hole, np.clip(1 - (k / wide) ** 2, 0, 1) * on


def sleeve_panels(m, arm, B):
    """Panels for long sleeves, which open flat along their undersides: 2 to 4 on the left, 5 to 7 on the right, -1 on the body."""
    lab = np.full(len(m), -1)
    for s, first in (("l", 2), ("r", 5)):
        an = []
        for bone in ("upperarm_", "lowerarm_"):
            u0, u1 = B[bone + s][1:3]
            ax = (u1 - u0) / np.linalg.norm(u1 - u0)
            e1 = np.array([1.0 if s == "l" else -1.0, 0, 0.6])
            e1 -= ax * (e1 @ ax)
            e1 /= np.linalg.norm(e1)
            an.append((np.degrees(np.arctan2((m - u0) @ np.cross(ax, e1), (m - u0) @ e1)), ax))
        below = (m - B["lowerarm_" + s][1]) @ (an[0][1] + an[1][1]) > 0
        lab = np.where((arm > 0.45) & ((m[:, 0] > 0) == (s == "l")), first + np.digitize(np.where(below, an[1][0], an[0][0]), (-60, 60)), lab)
    return lab


# ---------------------------------------------------------------- the pieces

def hat_pieces(hat):
    """A regular mesh taken from the detailed one, the underside of the brim (the side one sees, because the brim is turned up), and the edge between them."""
    out = []
    x, F, row = hat["x"], hat["F"], hat["row"]
    N = c.normals(x, F)
    nu = int((row == 0).sum())
    brim = x[41 * nu:42 * nu]  # more columns where the edge of the brim turns, so that its outline stays round
    go = np.roll(brim, -2, 0) - brim
    go /= np.linalg.norm(go, axis=1, keepdims=True)
    bend = np.arccos(np.clip((go * np.roll(go, 2, 0)).sum(1), -1, 1))
    bend = np.convolve(np.r_[bend[-4:], bend, bend[:4]], np.ones(9) / 9, "valid") ** 0.6
    much = np.cumsum(bend / bend.mean() + 0.6)
    cols = np.unique(np.searchsorted(much, np.linspace(0, much[-1], 44, endpoint=False)))
    hh = a.hi(x, F, rest=hat["rest"], row=row.astype(np.float32), ridge=sew.ridges(x, F, 8), th=np.stack([np.sin(hat["theta"]), np.cos(hat["theta"])], 1).astype(np.float32))
    pick = [3, 8, 11, 13, 15, 19, 24, 27, 29, 30, 32, 35, 38, 41]
    ring = lambda q, r: np.array([q[k * nu + cols] for k in r]).reshape(-1, 3)
    y, T = ring(x, pick), a.tris(shapes.grid(len(cols), len(pick)))[:, ::-1]  # cut along the same diagonals as the underside, or it shows through in the bends
    T = np.concatenate([T, np.stack([np.zeros(len(cols) - 2, int), np.arange(1, len(cols) - 1), np.arange(2, len(cols))], 1)])
    mr = np.repeat(pick, len(cols))[T].mean(1)
    sector = (T.min(1) % len(cols)) * 3 // len(cols)
    lab = np.where(mr < 12, 0, np.where(mr < 25, 1 + sector, 4 + sector))
    out.append(a.Piece("hat", y, T, hh, lab, p_hat, 1.0, [(1, 2), (2, 3), (4, 5), (5, 6)], bone="head"))
    low = [27, 29, 30, 32, 35, 38, 41]
    inner = np.interp(row, [26, 30, 38, 41], [0.0032, 0.0068, 0.0068, 0.0032])[:, None]  # far enough apart where the brim bends, or the coarse outside shows through
    under = x - N * inner
    un, uT = ring(under, low), a.tris(shapes.grid(len(cols), len(low)))
    ux, uF, ur, urow, ut, uo = c.compact(under, F[(row >= 26)[F].all(1)][:, ::-1], hat["rest"], row, hh["th"], sew.ridges(x, F, 8))
    out.append(a.Piece("hat under", un, uT, a.hi(ux, uF, rest=ur, row=urow.astype(np.float32), ridge=-uo, th=ut), (uT.min(1) % len(cols)) * 3 // len(cols), p_hat, 1.1, [(0, 1), (1, 2)], bone="head"))
    q = np.arange(len(cols))
    ex = np.concatenate([x[41 * nu + cols], under[41 * nu + cols]])
    eF = np.stack([q + len(q), (q + 1) % len(q) + len(q), (q + 1) % len(q), q], 1)
    out.append(a.Piece("hat edge", ex, a.tris(eF), a.hi(ex, eF), np.tile((q > 0) + (q >= len(q) // 2).astype(int), 2), p_hatedge, 0.8, [(1, 2)], bone="head"))
    return out


def pieces():
    H = look.person()
    B = skel.relaxed(H)
    o = field.Outfit(H, B)
    names = o.names
    shirt, coat, skirt, breeches, boots, gloves, hat = (where.load("blackbeard", k) for k in ("shirt", "coat", "skirt", "breeches", "boots", "gloves", "hat"))
    w, neck, hips = bc.waist(B), B["neck_01"][1], B["pelvis"][1]
    eyes = (H.joint("l-eye") + H.joint("r-eye")) / 2
    pelvis = np.eye(len(names))[names.index("pelvis")]
    held = lambda x, W, off, on: W + step(w + off, w + on, x[:, 2:]) * (pelvis - W)  # what the belt holds goes with the hips
    for q in hat_pieces(hat):
        o.out.append(q)

    # ---- the coat: body and sleeves
    x, F, arm, along, rest = coat["x"], coat["F"], coat["arm"], coat["along"], coat["rest"]
    F = F[~(((x[:, 2] < w - 0.012) & (arm < 0.4)) | (along > 0.955) & (arm > 0.5))[F].any(1)]
    F = c.largest(F, len(x))
    body_ = held(x, tailor.without_legs(coat["W"], names, x[:, 2], hips[2]), 0.13, 0.025)
    W = coat["W"] + (body_ - coat["W"]) * step(0.45, 0.15, arm)[:, None]  # the hands hang as low as the belt: the sleeves have no part in it
    x, F, W, arm, along, rest = c.compact(x, F, W, arm, along, rest)
    W = sew.ease_weights(x, F, W, reach=0.05, it=80)
    h = a.hi(x, F, rest=rest, ridge=sew.ridges(x, F), arm=arm.astype(np.float32), along=along.astype(np.float32))
    y, T = a.lighter(x, F, 2080)
    m = y[T].mean(1)
    ra, = sew.nearest(x, m, arm)
    lab = sleeve_panels(m, ra, B)
    lab = np.where(lab < 0, (m[:, 1] > neck[1] + 0.012).astype(int), lab)
    cw = sew.nearest(x, y, W)[0]
    o.out.append(a.Piece("coat", y, T, h, a.tidy(lab, T, 4, 15), lambda t: p_coat(t, B, w), 1.0, [(2, 3), (3, 4), (5, 6), (6, 7)], W=cw))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0055)
    o.add("coat edge", v, f, p_edge, 0.6, W=sew.nearest(y, v, cw)[0])
    cx, cF, cW = x, F, W
    trunk = arm < 0.30

    # ---- the shirt: only what shows in the open front
    x, F = shirt["x"], shirt["F"]
    over = dict(x=cx, F=cF)
    x, k = fit.tuck(x, F, over, 0.0045, 0.06, shirt["arm"] < 0.6)
    edge = cKDTree(cx[(c.border(cF, len(cx)) > 0) & trunk]).query(x)[0]
    gone = ((k > 0) & (edge > 0.020)) | (shirt["arm"] > 0.35) | (x[:, 2] < w - 0.02) | (x[:, 1] > neck[1] + 0.05)
    G = c.largest(F[~sew.hidden(F, gone)], len(x))
    near = cKDTree(cx).query(x)[1]
    W = held(x, tailor.without_legs(shirt["W"], names, x[:, 2], hips[2]), 0.13, 0.025)
    W = np.where((edge < 0.012)[:, None] | (k > 0)[:, None], cW[near], W)
    x, G, W, rest = c.compact(x, G, W, shirt["rest"])
    W = sew.ease_weights(x, G, W, reach=0.05, it=60)
    h = a.hi(x, G, rest=rest, ridge=sew.ridges(x, G))
    y, T = a.lighter(x, G, 480)
    o.out.append(a.Piece("shirt", y, T, h, np.zeros(len(T), int), p_shirt, 0.9, W=sew.nearest(x, y, W)[0]))
    sx, sF = x, G

    # ---- its wide collar
    b = c.border(cF, len(cx)) > 0
    i = np.nonzero(b & trunk & (cx[:, 0] > 0) & (cx[:, 2] > w + 0.01) & (cx[:, 1] < neck[1]))[0]
    q = sew.loop(cx, cF, cx[i[cx[i, 2].argmin()]])
    p = cx[q]
    up_ = p[:, 2] > w + 0.005
    cut = np.nonzero(up_ & ~np.roll(up_, 1))[0]
    best = max((np.r_[p[s:], p[:s]][:int(np.argmin(np.r_[up_[s:], up_[:s], False]))] for s in cut), key=len) if len(cut) else p
    if best[0, 0] < 0:
        best = best[::-1]
    mid = (best[0] + best[-1]) / 2
    best = np.concatenate([mid[None], best])
    lay = tailor.Under((cx, cF), (sx, sF))
    vx, vF, vt, vq = tailor.collar(best, lay, neck, wide=0.088, point=0.118, start=0.20, stand=0.030, lean=24, lift=0.0105, nu=110, nv=16)
    kW = cW[cKDTree(cx).query(vx)[1]]
    kW = sew.blend(vx, kW, 0.03)
    h = a.hi(vx, vF, ct=vt.astype(np.float32), cq=vq.astype(np.float32))
    nu = 110
    cols, rows_ = np.unique(np.r_[np.arange(0, nu, 5), nu - 1]), [0, 2, 3, 5, 8, 12, 15]
    idx = np.array([[r * nu + k for k in cols] for r in rows_]).ravel()
    f = shapes.grid(len(cols), len(rows_), closed=False)
    if (c.normals(vx[idx], f) * c.normals(vx, vF)[idx]).sum() < 0:
        f = f[:, ::-1]
    o.out.append(a.Piece("collar", vx[idx], a.tris(f), h, np.zeros(2 * len(f), int), p_collar, 1.1, W=kW[idx]))
    v, f = sew.rim(vx[idx], a.tris(f), c.normals(vx[idx], f), 0.0045)
    o.add("collar edge", v, f, p_edge, 0.6, W=sew.nearest(vx, v, kW)[0])

    # ---- cuffs, turned far back
    for s in "lr":
        ax = B["lowerarm_" + s][1:3]
        long = np.linalg.norm(ax[1] - ax[0])
        me = cx[(arm > 0.5) & ((cx[:, 0] > 0) == (s == "l"))] if len(arm) == len(cx) else cx
        u0, d = ax[0], (ax[1] - ax[0]) / long
        piece, v, f = turned_piece("cuff" + s, me, ax, 0.945 * long, [(0.026, -0.016), (0.000, -0.007), (-0.006, 0.0035), (0.001, 0.0085), (0.050, 0.0110), (0.104, 0.0170), (0.107, 0.0135), (0.099, 0.0040)], 18,
                                   lambda q: sew.blend(q, sew.nearest(cx, q, cW)[0], 0.05))
        cuffW = piece.W
        o.out.append(piece)
        # two pewter buttons on the outside of each
        out_ = np.array([1.0 if s == "l" else -1.0, 0.0, 0.55])
        out_ -= d * (out_ @ d)
        tree = c.bvh(v, f)
        for g in (0.045, 0.085):
            c0 = u0 + d * (0.945 * long - g)
            hit, nr, *_ = tree.ray_cast(Vector(c0 + out_ / np.linalg.norm(out_) * 0.12), Vector(-out_ / np.linalg.norm(out_)))
            if hit is not None:
                o.solid(f"cuff button{s}{g}", stud()[0] @ sew.frame(nr).T + np.array(hit), stud()[1], p_pewter, 0.9, at=hit)
                o.out[-1].W = np.repeat(sew.nearest(v, np.array(hit)[None], cuffW)[0], len(o.out[-1].x), 0)

    # ---- the lower half of the coat
    x, F = skirt["x"], skirt["F"]
    silk = where.load("blackbeard", "sash")
    an, sn = (np.arctan2(q[:, 0], -(q[:, 1] - silk["C"][1])) for q in (x, silk["x"]))
    edges_ = np.linspace(-np.pi, np.pi, 61)
    foot_ = np.array([silk["x"][(sn >= p_) & (sn < q_), 2].min() for p_, q_ in zip(edges_, edges_[1:])])
    seen = x[:, 2] < np.interp(an, (edges_[1:] + edges_[:-1]) / 2, foot_, period=2 * np.pi) + 0.020  # what the sash covers would only come through it
    x, F, *more = c.compact(x, F[seen[F].any(1)], *(skirt[k] for k in ("rest", "q", "u")))
    skirt = dict(skirt, x=x, F=F, **dict(zip(("rest", "q", "u"), more)))
    sw = hangs(x, B)
    h = a.hi(x, F, rest=skirt["rest"], ridge=sew.ridges(x, F), q=skirt["q"].astype(np.float32), u=skirt["u"].astype(np.float32))
    y, T = a.lighter(x, F, 1250)
    u_, = sew.nearest(x, y[T].mean(1), skirt["u"])
    lab = np.clip(((u_ + 1) * 2).astype(int), 0, 3)
    kw = sew.nearest(x, y, sw)[0]
    o.out.append(a.Piece("coat skirt", y, T, h, a.tidy(lab, T), lambda t: p_skirt(t, w), 1.0, [(0, 1), (2, 3)], W=kw))
    v, f = sew.rim(y, T, c.normals(y, T), 0.0055)
    o.add("skirt edge", v, f, p_edge, 0.5, W=sew.nearest(y, v, kw)[0])
    kx, kF, low_, low_points = x, F, c.bvh(y, T), y

    # ---- breeches and boots
    o.trousers(breeches, w - 0.01, lambda t: p_breeches(t, o, w), 850)
    bx, _, bW = c.surface(H, 1)
    shoes, uppers = tailor.shoe_pieces(boots, B, bW, bx, (lambda t: p_boot(t, B), field.boot_sole, field.boot_sole), (480, 130, 70), (1.0, 0.5, 0.5))
    o.out += shoes
    for s, k in ((1, "l"), (-1, "r")):
        x, F = uppers[s][:2]
        for _ in range(3):  # its rings are far apart
            x, F = c.catmull(x, F)
        top = x[:, 2].max()
        foot = np.array([*x[np.abs(x[:, 2] - top + 0.05) < 0.03][:, :2].mean(0), 0.0])
        ax = (foot, foot + UP)
        calf = np.eye(len(names))[names.index("calf_" + k)]
        o.out.append(turned_piece("boot top" + k, x, ax, top + 0.014, [(0.026, -0.001), (-0.004, 0.0045), (-0.006, 0.0095), (0.003, 0.0135), (0.056, 0.0145), (0.112, 0.0190), (0.115, 0.0155), (0.104, 0.0050)], 18,
                                  lambda q: np.repeat(calf[None], len(q), 0), 0.9, reach=0.16)[0])

    # ---- a crimson sash, as the cloth fell (clothes.sash), and the belt over it
    fixed = lambda v: np.repeat(pelvis[None], len(v), 0)
    x, F, C0 = silk["x"], silk["F"], silk["C"]
    h = a.hi(x, F, by_facing=0.012, ridge=sew.ridges(x, F, 8), v=silk["v"].astype(np.float32), th=np.stack([np.cos(silk["th"]), np.sin(silk["th"])], 1).astype(np.float32))
    y, T = a.lighter(c.relax(x, F, 12, 0.5), F, 1000)  # smoother than the cloth itself, or its folds would cross
    m = y[T].mean(1)
    lab = np.clip(((np.arctan2(m[:, 0], m[:, 1] - C0[1]) + np.pi) / (2 * np.pi / 3)).astype(int), 0, 2)
    o.out.append(a.Piece("sash", y, T, h, a.tidy(lab, T), p_sash, 1.1, [(0, 1), (1, 2)], W=fixed(y)))
    sash_x, sash_a, sash_r = x, np.arctan2(x[:, 0], -(x[:, 1] - C0[1])), np.hypot(x[:, 0], x[:, 1] - C0[1])

    def sash(t, lift=0.0, up=0.0):
        """A place on the sash, this far round and this far above the middle of the belt."""
        k = (np.abs((sash_a - t + np.pi) % (2 * np.pi) - np.pi) < 0.05) & (np.abs(sash_x[:, 2] - w - up) < 0.008)
        r = sash_r[k].max() + lift
        return np.array([r * np.sin(t), C0[1] - r * np.cos(t), w + up])
    at = o.belt(x[np.abs(x[:, 2] - w) < 0.021], w - 0.002, lambda t: p_belt(t, w - 0.002), wide=0.054, thick=0.0050, n=36, name="belt", W=fixed)
    v, f = field.prongs(0.074, 0.080, 1)
    o.on("buckle", v, f, p_pewter, at(0.0, 0.0006), (0, -1, 0))
    o.out[-1].W, o.out[-1].bone = None, "pelvis"
    for j in range(2):  # its two ends
        x, F = silk[f"x{j}"], silk[f"F{j}"]
        n_, m_ = silk[f"size{j}"]
        h = a.hi(x, F, by_facing=0.012, ridge=sew.ridges(x, F, 8), tu=np.tile(np.linspace(-0.5, 0.5, n_), m_).astype(np.float32), tv=np.repeat(np.linspace(0, 1, m_), n_).astype(np.float32))
        y, T = a.lighter(x, F, 270)
        two = np.argsort(-y[:, 2])[:2]
        Wy = hangs(y, B)
        v, f = tie(y, T, low_points, two, y[two].mean(0) + UP * 0.02)
        o.out.append(a.Piece(f"sash end{j}", v, f, h, np.zeros(len(f), int), p_sash_end, 1.1, W=hangs(v, B)))
    M = np.stack([silk["side"], UP, silk["d"]], 1)  # seen from outside: to his left, up, towards us
    for n_, (v, f, more) in enumerate(knot()):
        q = v @ M.T + silk["knot"]
        low, lT = a.lighter(q, f, 110)
        o.out.append(a.Piece(f"sash knot{n_}", low, lT, a.hi(q, f, ridge=sew.ridges(q, f, 3), fold=more), np.zeros(len(lT), int), p_knot, 1.1, W=fixed(low)))

    # ---- two slings crossed over the chest, with pistols
    lie = [(cx, cF[trunk[cF].all(1)]), (sx, sF), (vx, vF)]
    X, FF, m = [], [], 0
    for x_, f_ in lie:
        X.append(x_), FF.append(a.tris(f_) + m)
        m += len(x_)
    X, FF = np.concatenate(X), np.concatenate(FF)
    soft = gear.nearest_weights((cx[trunk], cW[trunk]), (vx, kW))
    wood, steel, brass = pistol()
    for j, (over_, under_, wide) in enumerate((((0.110, neck[1] - 0.05, neck[2] - 0.03), (-0.175, hips[1] - 0.06, w + 0.120), 0.060), ((-0.112, neck[1] - 0.05, neck[2] - 0.03), (0.178, hips[1] - 0.06, w + 0.115), 0.050))):
        P, N, t_ = o.sling(X, FF, over_, under_, wide, 0.0044, lambda t, wide=wide: p_sling(t, wide), name=f"sling{j}", gap=0.0015 + 0.0052 * (j == 0), n=46)
        o.out[-1].W = soft(o.out[-1].x, 0.05)
        half = np.arange(len(P) // 2)
        spots = ((neck[2] - 0.285, 0), (neck[2] - 0.395, 0)) if j == 0 else ((neck[2] - 0.185, 1),)
        for n_, (z, behind) in enumerate(spots):
            pick = np.arange(len(P) // 2, len(P) - 2) if behind else half
            i = pick[np.abs(P[pick, 2] - z).argmin()]
            n, along_ = N[i], t_[i]
            e = np.cross(along_, n)
            e = e * (1 if e[2] < 0 else -1)  # the barrel points down, across the strap
            e = e + 0.18 * (-UP) + along_ * (0.12 if n_ else 0.02)
            e -= n * (e @ n)
            e /= np.linalg.norm(e)
            z_ = np.cross(n, e)
            if z_[2] < 0:  # the butt hangs on the lower side
                z_ = -z_
            M = np.stack([e, np.cross(z_, e), z_], 1)
            if M[:, 1] @ n < 0:  # the lock looks outwards
                M = M * (1, -1, 1)
            flip = np.linalg.det(M) < 0
            c0 = P[i] + n * 0.0185 + e * (0.022 if n_ else -0.040)  # the lower one further in, clear of the hanging arm
            Wp = soft(P[i][None] - n * 0.01)
            for nm, (v, f), paint in (("wood", wood, p_wood), ("steel", steel, p_steel), ("brass", brass, p_brass)):
                f = a.tris(f)
                o.solid(f"pistol {nm}{j}{n_}", v @ M.T + c0, f[:, ::-1] if flip else f, paint, 1.0, at=c0)
                o.out[-1].W = np.repeat(Wp, len(v), 0)
            # the loop that holds it
            t = np.linspace(0, 2 * np.pi, 11)[:-1]
            L = np.stack([0.0155 * np.cos(t), 0.0185 * np.sin(t)], 1)
            v = np.concatenate([c0 + e * q + n * (L[:, 1:] * k_) + z_ * (L[:, :1] * k_ + 0.003) for q, k_ in ((0.054, 0.98), (0.055, 1.06), (0.078, 1.00), (0.079, 0.92))])
            f = sew.outward(v, shapes.grid(10, 4))
            o.add(f"loop{j}{n_}", v, f, lambda t: field.hide(t, "#2b2019", "#7a6046"), 0.7, W=np.repeat(Wp, len(v), 0))
    # one more, stuck in the sash
    t0 = 0.62
    d = np.array([np.sin(t0), -np.cos(t0), 0])
    side = np.array([np.cos(t0), np.sin(t0), 0])
    e = -UP * 0.90 + side * 0.44 - d * 0.02
    e /= np.linalg.norm(e)
    z_ = np.cross(d, e)
    z_ = z_ if z_[0] > 0 else -z_
    z_ = -z_
    M = np.stack([e, d - e * (d @ e), z_], 1)
    c0 = sash(t0, 0.014, 0.060)
    flip = np.linalg.det(M) < 0
    for nm, (v, f), paint in (("wood", wood, p_wood), ("steel", steel, p_steel), ("brass", brass, p_brass)):
        f = a.tris(f)
        o.solid(f"belt pistol {nm}", v @ M.T + c0, f[:, ::-1] if flip else f, paint, 1.0, "pelvis")
    # ---- a sand glass on a short strap at his right
    t0 = -0.74
    frame, glass = hourglass()
    d = np.array([np.sin(t0), -np.cos(t0), 0])
    p = at(t0, 0.031, -0.090)
    for nm, (v, f), paint in (("frame", frame, p_brass), ("glass", glass, p_glass)):
        o.solid("sand " + nm, v + p, f, paint, 1.0, at=p)
        o.out[-1].W = hangs(np.repeat(p[None], len(v), 0) + (0, 0, 0.06), B)
    P = np.array([at(t0, -0.006, 0.027), at(t0, 0.0005, 0.018), at(t0, 0.0005, -0.016), at(t0, 0.014, -0.032), p + UP * 0.045])
    o.out.append(gear.tubing("sand strap", P, 0.0032, lambda t: field.hide(t, "#2b2019", "#7a6046"), k=5, parts=1))
    o.out[-1].W = np.repeat(hangs(p[None] + (0, 0, 0.06), B), len(o.out[-1].x), 0)

    # ---- pewter buttons down his right edge, the cockade, beads and ribbons in the beard, and the matches
    edge_ = cx[b & trunk & (cx[:, 0] < 0) & (cx[:, 1] < neck[1])]
    tree = c.bvh(cx, cF)
    for i, z in enumerate(np.linspace(w + 0.095, w + 0.265, 4)):
        q = edge_[np.abs(edge_[:, 2] - z).argmin()]
        hit, nr, *_ = tree.ray_cast(Vector((q[0] - 0.024, -1, z)), Vector((0, 1, 0)))
        if hit is not None:
            o.solid(f"button{i}", stud(0.0115)[0] @ sew.frame(nr).T + np.array(hit), stud()[1], p_pewter, 1.0, at=hit)
            o.out[-1].W = np.repeat(soft(np.array(hit)[None]), len(o.out[-1].x), 0)
    # the brass star every Hunter wears, on the left of his coat
    own, m = [q for q in o.out if q.name in ("coat", "coat edge", "collar")], 0
    for q in own:
        q.at, m = m, m + len(q.x)
    front = c.bvh(np.concatenate([q.x for q in own]), np.concatenate([q.F + q.at for q in own]))
    hit, nr, *_ = front.ray_cast(Vector((0.138, -1, neck[2] - 0.185)), Vector((0, 1, 0)))
    v, f = tin_star()
    o.solid("star", v @ sew.frame(np.array(nr) * (-1 if nr[1] > 0 else 1)).T + np.array(hit), f, field.star, 1.4, at=hit)
    o.out[-1].W = np.repeat(soft(np.array(hit)[None]), len(v), 0)
    htree = c.bvh(hat["x"], hat["F"])
    hit, nr, *_ = htree.ray_cast(Vector((0.098, -1, eyes[2] + 0.098)), Vector((0, 1, 0)))
    nr = np.array(nr) * (-1 if nr[1] > 0 else 1)
    (v, f), (bv, bf) = cockade()
    M = sew.frame(nr)
    o.solid("cockade", v @ M.T + np.array(hit) + nr * 0.0095, f, p_cockade, 1.0, "head", )
    o.out[-1].hi["lx"] = v.astype(np.float32)
    o.solid("cockade button", bv @ M.T + np.array(hit) + nr * 0.0155, bf, p_pewter, 1.0, "head")

    for i, (C, O) in enumerate(look.braid_lines(H, look.Solid(H), eyes)):
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        for s, r, long, paint in ((L[-1] - 0.012, 0.0098, 0.0110, p_pewter), (L[-1] - 0.026, 0.0088, 0.0070, p_ribbon)) if i % 2 == 0 else ((L[-1] - 0.012, 0.0092, 0.0140, p_pewter),):
            p0 = np.array([np.interp(s, L, C[:, k]) for k in range(3)])
            d = np.array([np.interp(s + 0.004, L, C[:, k]) - np.interp(s - 0.004, L, C[:, k]) for k in range(3)])
            v, f = sew.lathe([(r * 0.62, -long / 2), (r * 0.95, -long * 0.42), (r, 0), (r * 0.95, long * 0.42), (r * 0.62, long / 2)], 6)
            o.solid(f"bead{i}{s:.3f}", v @ sew.frame(d + (1e-4, 0, 0)).T + p0, f, paint, 1.0, at=p0)
            o.out[-1].W = np.repeat(look.sag(eyes, p0[None], names), len(v), 0)
    for i, P in enumerate(look.matches(H, eyes)):
        o.out.append(gear.tubing(f"match{i}", P, 0.0034, p_match, k=4, parts=2))
        o.out[-1].W = look.sag(eyes, o.out[-1].x, names)

    hand = fingers.pieces(gloves, H, B, p_glove, lambda t: fingers.skin(t, "#8f5f43", age=0.95, dirt=0.55), fingers.edge, 1080, 1060)
    return H, B, o.out, hand


def stud(r=0.0098):
    return sew.lathe([(r, 0.0), (r, 0.0018), (r * 0.66, 0.0044), (0.0004, 0.0054)], 8)


def tie(v, f, points, two, at):
    """One thin triangle from two points of a small piece to the coat it hangs on, near `at`, under the belt. joints.py (tied) then moves both alike."""
    return np.concatenate([v, points[np.linalg.norm(points - at, axis=1).argmin()][None]]), np.concatenate([a.tris(f), [[*two, len(v)]]])


def tin_star(r=0.027):
    """Five points and a raised middle."""
    t = np.radians(90 + 36 * np.arange(10))
    k = np.where(np.arange(10) % 2 == 0, r, r * 0.46)
    o = np.stack([k * np.cos(t), k * np.sin(t)], 1)
    v = np.concatenate([np.column_stack([o, 0 * t - 0.002]), np.column_stack([o, 0 * t + 0.0022]), [[0, 0, 0.0062]]])
    i = np.arange(10)
    j = (i + 1) % 10
    return v, np.concatenate([np.stack([i, j, j + 10], 1), np.stack([i, j + 10, i + 10], 1), np.stack([i + 10, j + 10, 0 * i + 20], 1)])


def knot(n=40, k=56):
    """Where the sash is tied: one turn lies across, and another is pulled over it from above, both full of folds. Points are to his left, up and towards us."""
    out = []
    for (long, high, deep), turn, mid, folds, seed in (((0.036, 0.019, 0.017), 12, (0.0, 0.004, -0.002), 5, 1.0), ((0.030, 0.0165, 0.0155), 72, (0.001, 0.000, 0.0085), 4, 2.6)):
        s, a_ = np.meshgrid(np.linspace(-1, 1, n), np.linspace(0, 2 * np.pi, k, endpoint=False), indexing="ij")
        fat = np.sqrt(np.clip(1 - np.abs(s) ** 2.6, 0, 1)) * 0.97 + 0.03
        fold = np.sin(folds * a_ + 1.6 * s + 0.7 * np.sin(2.3 * s + seed) + seed)
        r = fat * (1 + 0.13 * fold * (1 - 0.3 * np.abs(s)))
        p = np.stack([long * s, high * r * np.cos(a_) * (1 + 0.20 * np.abs(s)), deep * r * np.sin(a_)], -1).reshape(-1, 3)
        q = np.radians(turn)
        R = np.array([[np.cos(q), -np.sin(q), 0], [np.sin(q), np.cos(q), 0], [0, 0, 1]])
        v = p @ R.T + mid
        out.append((v, sew.outward(v - mid, shapes.grid(k, n)), fold.ravel().astype(np.float32)))
    return out


def cockade(r=0.030, n=14):
    """A rosette of pleated ribbon."""
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    wave = np.where(np.arange(n) % 2, 1.0, -1.0)
    rows = [np.stack([q * r * np.cos(th), q * r * np.sin(th), h + k * wave], 1) for q, h, k in ((0.16, 0.0060, 0.0), (0.45, 0.0058, 0.0008), (0.80, 0.0040, 0.0018), (1.0, 0.0015, 0.0026), (0.96, -0.0030, 0.0))]
    v = np.concatenate(rows)
    return (v, sew.outward(v, shapes.grid(n, len(rows)))), stud(0.0085)


# ---------------------------------------------------------------- how each piece is painted

def old_leather(t, wear=0.0, seed=3, col=BLACK, worn=WORN):
    """Black leather, years at sea: brown where it rubs, grey with salt, cracked where it bends."""
    C, h, r = st.leather(t, col, worn, wear, 0.5, 0.46, seed)  # the grain itself comes from the close-up of real leather
    big = st.n_(t.P, 7, seed + 20, 4, 0.6)
    C = st.mix(C, "#4b3526", 0.30 * step(0.1, 1.2, big))
    f1, f2, _ = st.c_(t.P * (1, 1, 0.55), 70, seed + 21)
    crack = step(0.06, 0.0, f2 - f1) * step(0.1, 0.9, st.n_(t.P, 15, seed + 22, 3))
    C = st.mix(C, worn, 0.45 * crack)
    return C, h - 0.00025 * crack, r


def lace(C, h, r, d, along, **how):
    """Rawhide lacing over a seam."""
    on, hole, high = whip(d, along, **how)
    C = st.shade(C, 1 - 0.65 * hole * (1 - on) - 0.30 * step(0.012, 0.004, np.abs(d)) * (1 - on))
    n = np.clip(0.75 + 0.35 * high, 0, 1.1)
    C = C * (1 - on[:, None]) + (rgb(THONG).astype(np.float32) * n[:, None]) * on[:, None]
    return C, h - 0.0010 * hole * (1 - on) + 0.0016 * high, r * (1 - on) + 0.72 * on


def p_coat(t, B, w):
    rd, arm = t.get("ridge"), t.get("arm")
    x, y, z = t.P.T
    neck = B["neck_01"][1]
    elbow = np.exp(-((t.get("along") - 0.02) / 0.16) ** 2) * (arm > 0.5) * step(-0.1, 0.5, t.N[:, 1])
    shoulder = np.clip(t.N[:, 2], 0, 1) ** 2 * step(neck[2] - 0.16, neck[2] - 0.04, z)
    wear = 0.55 * step(0.006, 0.0, t.hem) + np.clip(rd * 130, 0, 0.40) + 0.40 * elbow + 0.22 * shoulder
    C, h, r = old_leather(t, wear, 3)
    C = st.shade(C, 1 - np.clip(-rd * 110, 0, 0.35))
    side = tailor.across(t, ([w, neck[2] - 0.12, neck[2]], [neck[1] + 0.012] * 3))
    cut = step(0.0016, 0.0003, side) * (arm < 0.4)
    C, h = st.shade(C, 1 - 0.5 * cut), h - 0.0007 * cut
    for d, a_ in ((np.where(arm < 0.4, side, 9), z), (np.where((y > neck[1] + 0.03) & (arm < 0.2), np.abs(x), 9), z)):
        k, g = st.stitch(d, a_, 0.0055, 0.0050, 0.0011)
        C, h = st.mix(st.shade(C, 1 - 0.3 * g), "#7d6a4e", 0.7 * k), h - 0.0003 * g + 0.0003 * k
    d, way = tailor.armhole_seam(t.Q, arm, B, at=-0.006, r=0.095)
    far = tailor.armhole_seam(t.Q, arm, B, at=-0.106, r=0.095)[0]  # tells the two sides of the seam apart
    seam = step(0.0016, 0.0003, d)
    d = np.where(far < 0.1, -d, d)
    C, h = st.shade(C, 1 - 0.5 * seam), h - 0.0008 * seam
    C, h, r = lace(C, h, r, np.where(np.abs(d) < 0.05, d, 9), way, pitch=0.0165, long=0.0120, wide=0.0030)
    C = st.mix(C, "#8d8576", 0.16 * step(0.4, 1.4, st.n_(t.P, 10, 44, 4) + 0.7 * shoulder))
    return dict(color=C, rough=r, height=h, cloth="leather")


def p_skirt(t, w):
    rd, q, u = t.get("ridge"), t.get("q"), t.get("u")
    z = t.P[:, 2]
    low = step(0.55, 1.0, q)
    wear = 0.60 * step(0.007, 0.0, t.hem) + np.clip(rd * 110, 0, 0.40) + 0.22 * low
    C, h, r = old_leather(t, wear, 5)
    C = st.shade(C, 1 - np.clip(-rd * 110, 0, 0.45))
    for at in (0.007, 0.013):
        k, g = st.stitch(np.where(q > 0.06, t.hem, 9), st.run(t.P), at, 0.0056, 0.0013)
        C, h = st.mix(st.shade(C, 1 - 0.35 * g), "#7d6a4e", 0.75 * k), h - 0.0004 * g + 0.0003 * k
    for c0 in (0.48, -0.48):  # the side seams
        d = np.abs(u - c0) * 0.62
        cut = step(0.0016, 0.0003, d)
        k, g = st.stitch(d, z, 0.0055, 0.0050, 0.0011)
        C, h = st.mix(st.shade(C, 1 - 0.3 * g - 0.5 * cut), "#7d6a4e", 0.7 * k), h - 0.0003 * g + 0.0003 * k - 0.0006 * cut
    # a pocket with a deep flap on each side
    px = (np.abs(u) - 0.66) * 0.62
    pz = (q - 0.30) * 0.50
    fl = np.maximum(np.abs(px) - 0.072, np.abs(pz) - 0.036 - 0.014 * np.cos(px * 65) * (pz > 0))
    inside = fl < 0
    k, g = st.stitch(np.where(inside, -fl, 9), px + pz, 0.0050, 0.0050, 0.0011)
    C = st.shade(C, 1 - 0.55 * step(0.0035, 0.0, np.abs(fl)) * ~inside - 0.3 * g)
    C = st.mix(C, WORN, 0.35 * step(0.004, 0.0, np.abs(fl)) * inside)
    C, h = st.mix(C, "#7d6a4e", 0.7 * k), h + 0.0024 * step(0.0, 0.0022, -fl) - 0.0003 * g
    salt = step(0.62, 1.0, q + 0.10 * st.n_(t.P, 14, 47, 4)) * (0.35 + 0.3 * st.n_(t.P, 60, 48, 3))
    C = st.mix(C, "#9a9080", np.clip(0.55 * salt, 0, 0.45))
    return dict(color=C, rough=np.clip(r + 0.25 * np.clip(salt, 0, 1), 0, 0.95), height=h, cloth="leather")


def p_collar(t):
    q, ct = t.get("cq"), t.get("ct")
    C, h, r = old_leather(t, 0.50 * step(0.006, 0.0, t.hem) + 0.35 * np.exp(-((q - 0.24) / 0.06) ** 2), 7, "#241e1a", "#7a6149")
    for at in (0.007, 0.013):
        k, g = st.stitch(np.where(q > 0.4, t.hem, 9), ct * 1.05 + 0.3 * q, at, 0.0056, 0.0013)
        C, h = st.mix(st.shade(C, 1 - 0.35 * g), "#8d7856", 0.75 * k), h - 0.0004 * g + 0.0003 * k
    return dict(color=C, rough=r, height=h, cloth="leather")


def p_cuff(t):
    row, cs = t.get("row"), t.get("cs")
    ang = np.arctan2(cs[:, 1], cs[:, 0]) * 0.055
    C, h, r = old_leather(t, 0.65 * np.exp(-((row - 5.2) / 0.4) ** 2) + 0.45 * np.exp(-((row - 2.4) / 0.6) ** 2), 9, "#241e1a", "#7a6149")
    d = (row - 4.74) * 0.052
    C, h, r = lace(C, h, r, d, ang, pitch=0.0170, long=0.0070, wide=0.0027)
    return dict(color=C, rough=r, height=h, cloth="leather")


def p_edge(t):
    C, h, r = st.leather(t, "#3a2c21", "#8a6f52", 0.45, 0.8, 0.60, 5)
    return dict(color=C, rough=r, height=h, cloth="leather")


def p_shirt(t):
    C, h, r = st.cotton(t, "#73674f")
    rd = t.get("ridge")
    C = st.mix(C, "#9a8d72", np.clip(rd * 160, 0, 0.35))
    C = st.mix(C, "#3f3528", np.clip(-rd * 150, 0, 0.45))
    C = st.mix(C, "#4a3c2a", 0.50 * step(0.0, 1.2, st.n_(t.Q, 9, 61, 4, 0.6)) + 0.35 * step(0.016, 0.0, t.hem))
    k, g = st.stitch(t.hem, st.run(t.P), 0.0060, 0.0042, 0.0009)
    return dict(color=st.mix(st.shade(C, 1 - 0.25 * g), "#8b7a5c", 0.5 * k), rough=r, height=0.3 * h - 0.0002 * g, cloth="linen")


def p_breeches(t, o, w):
    """Sailcloth with woven stripes, and the buttoned flap that breeches had in front."""
    d = field.canvas(t, o, w, "#37302a", thread="#8a7a60", patches=False, seed=261)
    C, h, r = d["color"], d["height"], d["rough"]
    m = np.array(d.get("metal", np.zeros(len(C), np.float32)), np.float32)
    x, y, z = t.Q.T
    u = np.arctan2(np.abs(x) - 0.11, -y) * 0.09
    k = np.abs(np.mod(u / 0.021, 1) - 0.5) * 0.021
    C = st.mix(C, "#75654e", 0.42 * step(0.0022, 0.0014, k))
    C = st.mix(C, "#1c1713", 0.35 * step(0.0012, 0.0004, np.abs(k - 0.0042)))
    px, pz = t.P[:, 0], t.P[:, 2]
    front = t.N[:, 1] < -0.1
    low = w - 0.185 + 0.12 * np.abs(px)
    side_ = np.where(front & (pz > low), np.abs(np.abs(px) - 0.056), 9)
    cut = step(0.0022, 0.0006, side_)
    q, g = st.stitch(np.where(front & (pz > low), np.where(np.abs(px) < 0.056, 0.056 - np.abs(px), 9), 9), pz, 0.0055, 0.0042, 0.0010)
    C, h = st.mix(st.shade(C, 1 - 0.65 * cut - 0.25 * g), "#8a7a60", 0.75 * q), h - 0.0012 * cut + 0.0009 * step(0.056, 0.053, np.abs(px)) * (front & (pz > low))
    for b in (w - 0.083, w - 0.118, w - 0.153):
        e = np.where(front, np.hypot(np.abs(px) - 0.042, pz - b), 9)
        on = step(0.0082, 0.0074, e)
        C = st.shade(C, 1 - 0.5 * step(0.0115, 0.0080, e) * (1 - on))
        C = st.mix(C, PEWTER, 0.85 * on)
        C = st.shade(C, 1 - 0.35 * on * step(0.0016, 0.0006, np.abs(e - 0.0052)))
        h, m, r = h + 0.0022 * on * np.sqrt(np.clip(1 - (e / 0.0085) ** 2, 0, 1)), np.maximum(m, 0.8 * on), r * (1 - on) + 0.42 * on
    return dict(d, color=C, height=h, rough=r.astype(np.float32), metal=m.astype(np.float32), cloth=[("sailcloth", 1.0), (None, m)])


def p_boot(t, B):
    x, y, z = t.P.T
    foot = B["foot_l"][1]
    scuff = np.clip(st.n_(t.P * (1, 0.4, 1), 60, 14, 3), 0, 1)
    toe = step(foot[1] - 0.06, foot[1] - 0.15, y)
    bend = np.exp(-((y - foot[1] + 0.072) / 0.022) ** 2) * step(0.03, 0.06, z)
    ankle = np.exp(-((z - 0.130) / 0.040) ** 2) + 0.6 * np.exp(-((z - 0.200) / 0.030) ** 2)
    w1, w2 = np.abs(st.n_(t.P * (0.5, 1.6, 1.0), 85, 15, 2)), np.abs(st.n_(t.P * (0.5, 0.6, 1.9), 55, 16, 2))
    crease = np.exp(-(w1 / 0.10) ** 2) * bend + np.exp(-(w2 / 0.12) ** 2) * ankle
    C, h, r = old_leather(t, 0.45 * toe * (0.3 + scuff) + 0.35 * step(0.06, 0.0, z) * scuff + 0.28 * crease, 11, "#2a201a", "#86694b")
    C, h = st.shade(C, 1 - 0.35 * crease), h - 0.0013 * crease
    d, s = st.line(np.stack([y - foot[1], z], 1), st.smooth([(0.070, 0.060), (0.020, 0.072), (-0.030, 0.100), (-0.060, 0.140)]))
    for q, a_ in ((d, s), (np.where(z > 0.1, t.seam, 9), z)):
        cut = step(0.0014, 0.0003, q)
        k, g = st.stitch(q, a_, 0.0045, 0.0048, 0.0011)
        C, h = st.mix(st.shade(C, 1 - 0.30 * g - 0.45 * cut), "#8d7553", 0.75 * k), h - 0.0004 * g + 0.0003 * k - 0.0006 * cut
    # a broad strap with a pewter buckle over the instep
    st_ = np.abs(z - 0.118 + 0.42 * (y - foot[1] + 0.02))
    on = step(0.0155, 0.0145, st_) * (y < foot[1] + 0.055)
    C = st.shade(C, 1 - 0.45 * step(0.021, 0.0155, st_) * (1 - on) * (y < foot[1] + 0.055))
    C = st.mix(C, "#4a3628", 0.35 * on)
    h = h + 0.0024 * on
    ax = (np.abs(x) - foot[0]) - 0.040
    bk = np.maximum(np.abs(ax) * 0 + np.abs(y - foot[1] + 0.028) - 0.018, st_ - 0.020)
    ring = step(0.0, -0.0010, bk) * step(-0.0065, -0.0055, bk) * (np.abs(x) > foot[0] + 0.012)
    C = st.mix(C, PEWTER, 0.9 * ring)
    dust = step(0.11, -0.01, z) * (0.35 + 0.35 * st.n_(t.P, 26, 18, 3))
    C = st.mix(C, "#8f8471", np.clip(dust, 0, 0.5))
    return dict(color=C, rough=np.clip(r + 0.3 * np.clip(dust, 0, 1) - 0.15 * ring, 0, 0.95), height=h + 0.0022 * ring, metal=(0.85 * ring).astype(np.float32), cloth=[("leather", 1.0), (None, ring)])


def silk(t, rd, fold=None):
    """Crimson silk that has seen a lot of sun and salt: paler on the folds, dark and dirty in them, with a fine weave."""
    high = np.clip(rd * 150, 0, 1)
    low = np.clip(-rd * 150, 0, 1)
    C = st.shade(st.base(t, CRIMSON), 1.0 + 0.10 * st.n_(t.P, 16, 30, 3))
    C = st.mix(C, "#a8463a", 0.45 * high)
    C = st.mix(C, "#2c0c0b", 0.62 * low)
    C = st.mix(C, "#43201a", 0.45 * step(0.3, 1.5, st.n_(t.P, 11, 33, 4)))
    C = st.mix(C, "#a98a78", 0.16 * step(0.6, 1.6, st.n_(t.P, 23, 37, 4)))  # salt
    return C, np.zeros(len(C), np.float32), (0.66 + 0.16 * low - 0.06 * high).astype(np.float32)


def stripes(C, e, at=((0.050, 0.014), (0.085, 0.005))):
    """Woven lines of old gold along an edge. e = how far from it, as a part of the width."""
    for m, wide in at:
        C = st.mix(C, "#a5864a", 0.70 * step(wide, wide * 0.6, np.abs(e - m)))
    return C


def p_sash(t):
    C, h, r = silk(t, t.get("ridge"))
    v = t.get("v")
    return dict(color=stripes(C, np.minimum(v, 1 - v)), rough=r, height=h, cloth="sprang silk")


def p_sash_end(t):
    u, v = t.get("tu"), t.get("tv")
    C, h, r = silk(t, t.get("ridge"))
    C = stripes(C, 0.5 - np.abs(u), ((0.040, 0.007),))
    for at, wide in ((0.80, 0.010), (0.835, 0.018), (0.87, 0.010)):
        C = st.mix(C, "#a5864a", 0.75 * step(wide, wide * 0.7, np.abs(v - at)))
    cord = 0.5 + 0.5 * np.sin(u * 2 * np.pi * 15)  # the fringe: twisted cords with dark between them
    fr = step(0.915, 0.925, v)
    C = st.mix(C, "#a5864a", 0.55 * fr)
    C = st.shade(C, 1 - fr * 0.80 * step(0.45, 0.10, cord))
    return dict(color=C, rough=r, height=h + 0.0012 * fr * cord, cloth=[("sprang silk", 1.0), (None, fr)])


def p_knot(t):
    C, h, r = silk(t, t.get("ridge") + 0.004 * t.get("fold"))
    return dict(color=C, rough=r, height=h, cloth="sprang silk")


def p_glove(t):
    d = fingers.leather(t, "#1f1b19", "#64543f", "#8f7c60", studs="#8d8a82")
    return dict(d, cloth=[("leather", 1.0), (None, d.get("metal", 0))])


class Level:
    """Spots on a belt that lies level, with their height on it measured and not looked up, so that its seams run straight."""

    def __init__(self, t, z, w):
        self.t, self.h = t, (t.P[:, 2] - z) / w

    def __getattr__(self, k):
        return getattr(self.t, k)

    def get(self, k):
        return self.h.astype(np.float32) if k == "h" else self.t.get(k)


def p_belt(t, z):
    t = Level(t, z, 0.054)
    d = field.belt_leather(t, "#241a14", "#7a5b40", "#8d744f", holes=1, seed=322)
    return dict(d, cloth=[("leather", 1.0), (None, d["metal"])])


def p_sling(t, wide):
    r = field.sling_leather(t, wide, "#2c201a", "#806448", "#9b8158")
    return dict(r, cloth=[("leather", 1.0), (None, r.get("metal", 0))])


def p_hat(t):
    row, rd = t.get("row"), t.get("ridge")
    th = np.arctan2(t.get("th")[:, 0], -t.get("th")[:, 1])
    C, h, r = st.felt(t, "#1d1a1b", "#6d6257")
    C = st.mix(C, "#4a4038", 0.45 * step(0.1, 1.3, st.n_(t.Q, 16, 17, 4, 0.62)))
    C = st.mix(C, "#6f6152", np.clip(rd * 120, 0, 0.45) + 0.40 * step(0.020, 0.0, t.hem) * step(-0.3, 0.8, st.n_(t.Q, 50, 18, 3)) * (row > 27))
    salt = np.exp(-((t.Q[:, 2] - 0.022 - 0.008 * np.sin(th * 3) - 0.004 * st.n_(t.Q, 40, 19, 2)) / 0.0022) ** 2) * (row < 26) * (row > 12)
    C = st.mix(C, "#8d8576", 0.30 * salt)  # where sweat has dried
    band = step(0.0135, 0.0125, t.Q[:, 2]) * (row < 26.5) * (row > 12)
    C = st.mix(C, "#2b1d17", 0.9 * band)
    h = h + 0.0016 * band
    C, h, r = lace(C, h, r, np.where(row > 29, t.hem - 0.0045, 9), th * 0.205, pitch=0.0150, long=0.0072, wide=0.0023)
    return dict(color=C, rough=r, height=h, cloth=[("felt", 1.0), ("leather", band)])


def p_hatedge(t):
    C, h, r = st.felt(t, "#1b1819")
    k = np.abs(np.mod(np.arctan2(t.P[:, 0], -t.P[:, 1]) * 0.205 / 0.0150, 1) - 0.5) * 0.0150
    on = step(0.0028, 0.0017, k)
    return dict(color=st.mix(C, THONG, 0.9 * on), rough=r, height=h, cloth="felt")


def p_cockade(t):
    q = np.linalg.norm(t.get("lx")[:, :2], axis=1)
    C = st.shade(st.base(t, CRIMSON), 0.85 + 0.25 * st.n_(t.P, 200, 52, 2))
    C = st.mix(C, "#1a1516", step(0.021, 0.020, q) * step(0.0115, 0.0125, q))
    return dict(color=C, rough=np.full(len(C), 0.7, np.float32), cloth="silk", height=np.zeros(len(C), np.float32))


def p_pewter(t):
    return st.metal(t, PEWTER, "#35322e", 0.40, 4, 0.75)


def p_brass(t):
    return st.metal(t, BRASS, "#4a3317", 0.34, 1, 0.65)


def p_steel(t):
    """Iron that was filed smooth by hand and has seen salt: fine scratches, brown pits, bright edges."""
    d = st.metal(t, "#7c7c7e", "#39322c", 0.20, 2, 0.50)
    line = st.n_(t.P * (1, 0.06, 1), 1300, 61, 2)
    pit = step(0.8, 1.6, st.n_(t.P, 420, 62, 3))
    C = st.mix(st.shade(d["color"], 1 + 0.07 * line), "#4a3020", 0.60 * pit)
    if len(getattr(t.piece, "rims", ())):
        bright = step(0.0011, 0.0002, cKDTree(t.piece.rims).query(t.P, workers=4)[0]) * step(-1.2, 0.6, st.n_(t.P, 260, 63, 2))
        C = st.mix(C, "#b4b4b2", 0.75 * bright)
    return dict(d, color=C, rough=(d["rough"] + 0.05 * line + 0.25 * pit).astype(np.float32), metal=(d["metal"] * (1 - 0.6 * pit)).astype(np.float32), height=0.00002 * line - 0.00012 * pit)


def p_wood(t):
    """Walnut, oiled by hands: the grain runs along the stock, with dark pores, and it is pale and smooth where it was held."""
    q = t.P - t.P.mean(0)
    Q = q @ np.linalg.eigh(q.T @ q)[1]  # the last one runs along it
    wave = st.n_(Q * (1, 1, 0.25), 60, 70, 2)
    ring = 0.5 + 0.5 * np.sin(Q[:, 0] * 900 + Q[:, 1] * 500 + 3.2 * wave)
    fine = st.n_(Q * (1, 1, 0.035), 1500, 71, 2)
    pore = step(0.9, 1.7, st.n_(Q * (1, 1, 0.05), 1100, 73, 2))
    C = st.shade(st.base(t, "#4c2b18"), 0.86 + 0.26 * ring + 0.12 * fine)
    C = st.mix(C, "#8f6440", 0.35 * step(0.1, 1.3, st.n_(t.P, 40, 72, 3)) + 0.35 * step(0.003, 0.0, t.edge))
    C = st.mix(C, "#1a0f09", 0.65 * pore)
    return dict(color=C, rough=(0.40 + 0.16 * pore + 0.05 * fine).astype(np.float32), height=0.00003 * fine - 0.00012 * pore)


def p_glass(t):
    z = t.P[:, 2]
    z = (z - z.min()) / max(np.ptp(z), 1e-6)
    C = st.base(t, "#3c4746")
    sand = np.maximum(step(0.30, 0.27, z) * 1.0, step(0.56, 0.58, z) * step(0.80, 0.77, z))
    C = st.mix(C, "#c9a872", 0.92 * sand)
    return dict(color=C, rough=np.full(len(C), 0.12, np.float32), height=np.zeros(len(C), np.float32))


def p_ribbon(t):
    return dict(color=st.shade(st.base(t, "#8c1f19"), 0.9 + 0.2 * st.n_(t.P, 300, 81, 2)), rough=np.full(len(t.P), 0.7, np.float32), cloth="silk", height=np.zeros(len(t.P), np.float32))


def p_match(t):
    """Slow match: a thick cord of hemp that glows at its end."""
    s = t.get("s")
    left = s.max() - s
    twist = 0.5 + 0.5 * np.sin(s * 2 * np.pi / 0.0060 + 2 * t.get("turn"))
    C = st.shade(st.base(t, "#7d6a4c"), 0.60 + 0.5 * twist)
    C = st.mix(C, "#1b1614", step(0.026, 0.012, left))
    C = st.mix(C, "#ff6a1c", step(0.0095, 0.0055, left + 0.002 * st.n_(t.P, 400, 91, 2)))
    return dict(color=C, rough=np.full(len(C), 0.9, np.float32), height=0.0008 * twist)


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, body, hand = pieces()
    hung = ("sash", "belt", "buckle", "sling", "wood", "steel", "brass", "pistol", "loop", "glass", "frame", "cockade", "hat", "button", "collar", "ring", "ribbon", "fuse", "match")
    gear = [p for p in body if p.name.startswith(hung) and not p.name.startswith("collar")]  # a sheet of its own, so that both are sharp up close
    for p in body:
        if p.name.startswith(("pistol", "belt pistol", "buckle", "sand frame", "star", "button", "cuff button", "cockade button")):
            p.own["N"], p.rims = a.crisp(p.x, p.F), a.rims(p.x, p.F)
            p.scale *= 1.7 if "pistol" in p.name else 1.2
        elif p.name in ("sash", "belt", "sling0", "sling1"):
            p.hi = a.finer(p.hi)
            if p.name == "sash":
                p.own["v"] = a.on_corners(p, "v")
    return H, B, a.sheets(body=([p for p in body if p not in gear], res), gear=(gear, res), gloves=(hand, res // 2))
