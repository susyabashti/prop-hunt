"""The Strongman's game pieces and how each one is painted."""
import numpy as np

import assemble as a
import bare
import cloth as c
import fingers
import fit
import field
import sew
import shapes
import skel
import stuff as st
import where
from hunters.strongman import body as look
from hunters.strongman import clothes as sc
from hunters.strongman import ink
from skinpaint import step

ORANGE, IRON = "#b8431f", "#4c4a48"
WIDE = 0.052  # of the cargo strap


def hand_hook():
    """A docker's hand hook: a turned wooden handle across a bent iron rod. It hangs from its handle at (0, 0, 0), flat against y. Returns the wood and the iron."""
    prof = [(0.0004, -0.058), (0.0100, -0.057), (0.0135, -0.048), (0.0150, -0.026), (0.0128, -0.006), (0.0128, 0.006), (0.0150, 0.026), (0.0135, 0.048), (0.0100, 0.057), (0.0004, 0.058)]
    wood = sew.lathe(prof, 10, "x")
    t = np.radians(np.linspace(180, 395, 13))
    P = np.concatenate([[(0, 0, 0.0), (0, 0, -0.045), (0, 0, -0.095)], np.stack([0.034 + 0.034 * np.cos(t), 0 * t, -0.118 + 0.034 * np.sin(t)], 1)])
    r = np.r_[np.full(len(P) - 6, 0.0048), np.linspace(0.0047, 0.0008, 6)]
    iron = shapes.tube(P, r, 7, up=(0, 1.0, 0))
    collar = sew.lathe([(0.0050, -0.022), (0.0085, -0.020), (0.0085, -0.014), (0.0050, -0.012)], 9)
    return wood, sew.merge(iron, collar)[:2]


def whistle():
    """A small brass call pipe, hanging from its ring at (0, 0, 0)."""
    tube = sew.lathe([(0.0003, -0.050), (0.0042, -0.0500), (0.0050, -0.0485), (0.0050, -0.0180), (0.0056, -0.0170), (0.0056, -0.0140), (0.0044, -0.0125), (0.0040, -0.0075), (0.0003, -0.0070)], 9)
    t = np.linspace(0, 2 * np.pi, 10, endpoint=False)
    ring = shapes.tube(np.stack([0.0042 * np.cos(t), 0 * t, -0.0035 + 0.0042 * np.sin(t)], 1), 0.0009, 4, closed=True)
    return sew.merge(tube, ring)[:2]


def pieces():
    H = look.person()
    B = skel.relaxed(H)
    trousers, boots, gloves, hat = (where.load("strongman", k) for k in ("trousers", "boots", "gloves", "hat"))
    o = field.Outfit(H, B)
    skin = bare.Skin(H, B)
    H.bare = skin
    w, neck, pelvis = sc.waist(B), B["neck_01"][1], B["pelvis"][1]
    names = o.names
    arm = [i for i, k in enumerate(names) if k.split("_")[0] in ("upperarm", "lowerarm", *field.HAND)]
    hand = [i for i, k in enumerate(names) if k.split("_")[0] in field.HAND]

    def shows(p, q):
        if q[hand].sum() > 0.6:
            return False
        if q[arm].sum() > 0.5:
            return fit.frac(p, B, "lowerarm_l" if p[0] > 0 else "lowerarm_r") < 0.945
        return p[2] > w - 0.012
    bodyskin = skin.piece(shows, bare.painter(skin, look.SKIN["base"], look.SKIN["like"], **{k: look.SKIN[k] for k in ("red", "sun", "freckles")}, **look.BODY_SKIN,
                                              marks=[dict(at=("u", 0.40, 82), side=1, size=0.138, picture=ink.barrel()), dict(at=("l", 0.36, 70), side=-1, size=0.092, picture=ink.weight())],
                                              scars=[(1, [("f", 0.30, 0.36), ("f", 0.36, 0.33), ("f", 0.43, 0.32)])]))

    o.cap(hat, p_cap)
    tx, tF, tW = o.trousers(trousers, w - 0.004, lambda t: field.canvas(t, o, w, "#3b332b", thread="#8d7c62", chalk=0.26), 3440)
    o.boots(boots, lambda t: field.boot_leather(t, B, high=0.245), field.boot_sole, lambda t: field.hide(t, "#1f1b19", "#6b5a4a"), field.lace)

    # ---- a lifting belt, broad at the back, and the working belt under it
    fine, trunk = skin.x, skin.W[:, arm].sum(1) < 0.35
    round_ = np.concatenate([fine[trunk & (np.abs(fine[:, 2] - w) < 0.10)], tx[tx[:, 2] > w - 0.10]])
    at = o.belt(round_, w, lambda t: field.belt_leather(t, "#5b3620", "#a5744a", "#c9aa78", holes=2, tooled=True, seed=122), wide=0.066, back=0.112, thick=0.0075, name="lifting belt")
    v, f = field.prongs()
    o.on("buckle", v, f, lambda t: field.steel(t, "#8d8c8a", 0.34, 0.5), at(0.0, 0.0004), (0, -1, 0))
    lo = w - 0.082
    at2 = o.belt(tx, lo, lambda t: field.belt_leather(t, "#2b1d15", "#7c5a3c", "#8d734d", holes=1, seed=222), wide=0.038, thick=0.0040, name="working belt", gap=0.0020)
    v, f = sew.buckle()
    o.on("plate", v * (0.82, 0.92, 1), f, field.brass, at2(0.0, 0.0004), (0, -1, 0))
    o.shells(at2, 0.46, field.shell, field.brass, lambda t: field.hide(t, "#2b1d15", "#7c5a3c"), n=5)
    o.pouch(at2, -0.98, 0.092, 0.108, 0.036, lambda t: field.pouch_paint(t, "#35251a", "#8a6844"), drop=0.030)
    o.pouch(at2, 2.30, 0.120, 0.095, 0.040, lambda t: field.pouch_paint(t, "#4a3a28", "#8b7a5c", cloth=True, stud="#5d5b57", seed=171), drop=0.020, name="bag")
    # a hand hook on a ring
    p = at2(-1.75, 0.020, -0.006)
    d = np.array([np.sin(-1.75), -np.cos(-1.75), 0])
    side = np.cross(d, field.UP)
    M = np.stack([side, d, field.UP], 1)
    lean = np.radians(9)
    M = M @ np.array([[np.cos(lean), 0, np.sin(lean)], [0, 1, 0], [-np.sin(lean), 0, np.cos(lean)]])
    (wv, wf), (iv, if_) = hand_hook()
    o.solid("hook handle", wv @ M.T + p + (0, 0, 0.012), wf, lambda t: field.wood((t), along=0), 0.9, at=p)
    o.solid("hook", iv @ M.T + p + (0, 0, 0.012), if_, lambda t: field.steel(t, IRON, 0.46, 0.9), 0.9, at=p)
    u = np.linspace(0, 2 * np.pi, 9)[:-1]
    loop = np.stack([0.013 * np.cos(u), 0.014 * np.sin(u), 0 * u], 1)
    v = np.concatenate([loop + (0, 0, -0.014), loop + (0, 0, 0.014)]) @ np.stack([side, d, field.UP], 1).T + p + (0, 0, -0.006)
    j = np.arange(8)
    o.solid("hook loop", v, np.stack([j, (j + 1) % 8, (j + 1) % 8 + 8, j + 8], 1), lambda t: field.hide(t, "#2b1d15", "#7c5a3c"), 0.7, at=p)

    # ---- the cargo strap over his left shoulder, with a star and a buckle
    F = skin.F[trunk[skin.F].all(1)]
    sx = np.concatenate([fine, tx + 0])
    F = np.concatenate([F, tF[np.abs(tx[tF].mean(1)[:, 2] - w) < 0.16] + len(fine)])
    P, N, t_ = o.sling(sx, F, (0.112, neck[1] - 0.05, neck[2] - 0.03), (-0.178, pelvis[1] - 0.06, w + 0.085), WIDE, 0.0042, lambda t: field.sling_leather(t, WIDE, "#3a271c", "#87603f"), name="strap")
    front = np.arange(len(P) // 2)
    i = front[np.abs(P[front, 2] - (neck[2] - 0.135)).argmin()]
    v, f = sew.badge(0.0225)
    o.on("star", v, f, field.star, P[i], N[i], up=field.UP + 0.0 * t_[i], lift=0.0004)
    i = front[np.abs(P[front, 2] - (neck[2] - 0.30)).argmin()]
    v, f = field.prongs(0.050, 0.066)
    o.on("strap buckle", v, f, lambda t: field.steel(t, "#7d7b78", 0.38, 0.7), P[i], N[i], up=np.cross(N[i], t_[i]), lift=0.0002)

    # ---- a cord with a call pipe
    P, N = o.cord(fine, skin.F[trunk[skin.F].all(1)], (0, neck[1] + 0.055, neck[2] + 0.012), (0, neck[1] - 0.09, neck[2] - 0.105), 0.0016, p_cord)
    v, f = whistle()
    n = N[0]
    up = field.UP - n * n[2]
    up /= np.linalg.norm(up)
    M = np.stack([np.cross(n, up), n, up], 1)  # flat on the chest
    o.solid("pipe", v @ M.T + P[0] + n * 0.0042, f, field.brass, 1.0, at=P[0])

    hand_ = fingers.pieces(gloves, H, B, lambda t: fingers.leather(t, "#2a211c", "#75604b", "#8f7c60"), lambda t: fingers.skin(t, "#a37053", age=0.6, dirt=0.4), fingers.edge)
    return H, B, bodyskin, o.out, hand_


def p_cap(t):
    return field.cap_wool(t, ORANGE, "#d98a5e")


def p_cord(t):
    w = np.sin(t.get("s") * 2 * np.pi / 0.0032 + 3 * np.arctan2(t.N[:, 2], t.N[:, 0]))
    return dict(color=st.shade(st.base(t, "#2a211b"), 1 + 0.18 * w), rough=np.full(len(w), 0.8, np.float32), height=0.00025 * w)


def build(res):
    """Body, bones and {sheet: (object, pieces, pictures)}."""
    H, B, skin, body, hand = pieces()
    return H, B, a.sheets(skin=([skin], res), body=(body, res), gloves=(hand, res // 2))
