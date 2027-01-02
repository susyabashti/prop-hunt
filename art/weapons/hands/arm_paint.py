"""Colour, relief and surface of the Hunters' forearms and sleeves, painted straight onto their sheet.

Relief is in millimetres. No light is painted into the colour: shade lives in the occlusion channel.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

from hands import arm, worn
from hands.gloves import bump, ease, noise


def linear(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def srgb(c):
    return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)


def mix(a, b, t):
    t = np.asarray(t)[..., None] if np.ndim(t) else t
    return a + (b - a) * t


class Sheet:
    """One tube, laid flat: w texels round the arm, h along it."""
    def __init__(self, tube, w, h):
        self.tube, self.w, self.h = tube, w, h
        t, s = (np.arange(w) + .5) / w, (np.arange(h) + .5) / h * tube.long[-1]
        self.a, self.s = np.meshgrid(arm.SEAM + t * 2 * math.pi, s)
        self.t = np.broadcast_to(t, (h, w))
        self.z = np.interp(self.s, tube.long, tube.rows[:, 0])
        still, out, _ = tube.flat(self.a, self.s)
        full = tube.at(self.a, self.s)
        self.p = still.astype(np.float32)
        side = lambda q, ax: np.stack([np.gradient(q[..., i], axis=ax) for i in range(3)], -1)
        size = lambda q: np.linalg.norm(q, axis=-1)
        self.du, self.dv = np.maximum(size(side(still, 1)), 1e-3), np.maximum(size(side(still, 0)), 1e-3)  # millimetres per texel
        self.round = self.du.mean(1, keepdims=True) * w  # girth at each row
        self.fold = ((full - still) * out).sum(-1)       # how far folds stand out
        # Slopes the game's coarse mesh leaves out: the true surface as seen from the mesh's own normals.
        A, S = np.meshgrid(arm.SEAM + np.linspace(0, 1, tube.seg + 1) * 2 * math.pi, tube.long)
        rough = tube.at(A, S)
        at = [np.broadcast_to(np.interp(s, tube.long, np.arange(len(tube.long)))[:, None], (h, w)), self.t * tube.seg]
        fine = lambda q: np.stack([map_coordinates(q[..., i], at, order=1) for i in range(3)], -1)
        unit = lambda q: q / (np.linalg.norm(q, axis=-1, keepdims=True) + 1e-12)
        _, _, faces = tube.mesh(0, 1)
        n = unit(fine(arm.normals(rough.reshape(-1, 3), faces).reshape(rough.shape)))
        t_ = fine(side(rough, 1))
        t_ = unit(t_ - n * (n * t_).sum(-1, keepdims=True))
        b = np.cross(n, t_)
        b *= np.sign((b * side(still, 0)).sum(-1, keepdims=True))
        true = np.cross(side(full, 1), side(full, 0))
        true = unit(true * np.sign((true * n).sum(-1, keepdims=True)))
        up = np.maximum((true * n).sum(-1), .3)
        self.lean = [np.clip((true * q).sum(-1) / up, -1.6, 1.6) for q in (t_, b)]

    def noise(self, scale, shift=0.0):
        return noise((self.p + shift).reshape(-1, 3), scale).reshape(self.h, self.w)

    def grain(self, across, along, shift=0.0):
        """Noise stretched along or round the arm: sizes in millimetres."""
        k = round(float(self.round.mean()) / across / 32) or 1  # whole turns of the noise block, so it joins up
        q = np.stack([(self.t * 32 * k).ravel(), ((self.s + shift) / along).ravel(), np.full(self.w * self.h, shift % 32)], 1)
        return noise(q, 1.0).reshape(self.h, self.w)

    def cells(self, pitch, seed):
        """Nearest and second nearest of scattered points, in units of pitch."""
        rng = np.random.default_rng(seed)
        g, L = float(self.round.max()), float(self.tube.long[-1])
        n = int(g * L / pitch ** 2)
        q = np.stack([rng.random(n) * g, rng.random(n) * L], 1)
        q = np.concatenate([q, q[q[:, 0] < 4 * pitch] + [g, 0], q[q[:, 0] > g - 4 * pitch] - [g, 0]])
        d, _ = cKDTree(q).query(np.stack([(self.t * g).ravel(), self.s.ravel()], 1), k=2, workers=-1)
        return (d[:, 0] / pitch).reshape(self.h, self.w), (d[:, 1] / pitch).reshape(self.h, self.w)

    def away(self, paths):
        """Distance in millimetres from the nearest of some paths given as (angle, z)."""
        g, pts = float(self.round.mean()), []
        for path in paths:
            q = np.array(path, float)
            k = np.linspace(0, len(q) - 1, len(q) * 24)
            q = np.stack([np.interp(k, np.arange(len(q)), q[:, i]) for i in (0, 1)], 1)
            u, s = ((q[:, 0] - arm.SEAM) / (2 * math.pi)) % 1 * g, np.interp(-q[:, 1], -self.tube.rows[:, 0], self.tube.long)
            pts += [np.stack([u + o, s], 1) for o in (0, g, -g)]
        k = 2  # half size is plenty for something this soft
        d, _ = cKDTree(np.concatenate(pts)).query(np.stack([(self.t[::k, ::k] * g).ravel(), self.s[::k, ::k].ravel()], 1), workers=-1)
        small = d.reshape(self.t[::k, ::k].shape)
        yy, xx = np.mgrid[0:self.h, 0:self.w] / k
        return map_coordinates(small, [yy, xx], order=1, mode="nearest")

    def strokes(self, where, count, length, way, seed, spread=.4, bend=.5, width=2):
        """Hairs or loose fibres. where: how likely in each spot, way: direction as (round, along). Returns cover."""
        rng = np.random.default_rng(seed)
        p = np.clip(where, 0, 1).ravel()
        k = rng.integers(0, len(p), count * 14)
        k = k[rng.random(len(k)) < p[k]][:count]
        y, x = np.divmod(k, self.w)
        du, dv = self.du[y, x], self.dv[y, x]
        way = way(self.a[y, x], self.z[y, x]) if callable(way) else np.full(len(k), way)
        ang = way + rng.normal(0, spread, len(k))
        curl, L = rng.normal(bend, .35, len(k)), length * rng.uniform(.45, 1.3, len(k))
        im = Image.new("L", (self.w * 2, self.h * 2), 0)
        d = ImageDraw.Draw(im)
        X, Y = [x * 2.0], [y * 2.0]
        for i in range(6):
            X.append(X[-1] + np.cos(ang) * L / 6 / du * 2)
            Y.append(Y[-1] + np.sin(ang) * L / 6 / dv * 2)
            ang = ang + curl / 6
        X, Y, tone = np.stack(X, 1), np.stack(Y, 1), rng.integers(110, 256, len(k))
        for i in range(len(k)):
            for turn in (0, -self.w * 2) if X[i].max() > self.w * 2 else (0, self.w * 2) if X[i].min() < 0 else (0,):
                q = list(zip((X[i] + turn).tolist(), Y[i].tolist()))
                d.line(q[:5], fill=int(tone[i]), width=width)
                d.line(q[4:], fill=int(tone[i] * .7), width=max(1, width - 1))
        return np.asarray(im.resize((self.w, self.h), Image.BOX), np.float32) / 255


def finish(sheet, col, h, rough, ao):
    """Relief to slopes, and everything to bytes, top row first."""
    wrap = np.concatenate([h[:, -1:], h, h[:, :1]], 1)
    gx = (wrap[:, 2:] - wrap[:, :-2]) / 2 / sheet.du
    gy = np.gradient(h, axis=0) / sheet.dv
    n = np.stack([sheet.lean[0] - gx, sheet.lean[1] - gy, np.ones_like(gx)], -1)  # green points up the finished picture, as glTF asks
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    # what lies lower than its surroundings sees less light
    k = 1 / float(sheet.du.mean())
    h = h + sheet.fold
    low = sum(np.clip(gaussian_filter(h, r * k, mode=("nearest", "wrap")) - h, 0, None) / r for r in (.8, 2.5, 7)) * .7
    return as_bytes(np.clip(col, .012, .80), n, np.stack([ao * (1 - np.clip(low, 0, .55)), rough, np.zeros_like(rough)], -1))


def as_bytes(col, n, orm):
    return [(np.clip(q, 0, 1) * 255 + .5).astype(np.uint8) for q in (srgb(col), n * .5 + .5, orm)]


def vein_paths(seed):
    """The veins people know from their own arm: one up the thumb side, one up the other, and links between them."""
    rng = np.random.default_rng(seed)
    z = np.arange(-20, -430, -22.0)
    sway = lambda k, a: np.cumsum(rng.normal(0, a, len(z))) * .5 + .10 * np.sin(-z / k + rng.random() * 6)
    one, two, mid = 2.35 + .0016 * z + sway(24, .055), .85 + .0010 * z + sway(31, .05), 1.65 + sway(27, .06)
    under = -2.05 + sway(33, .05)
    out = [np.stack([q, z], 1) for q in (one, two, under)] + [np.stack([mid, z], 1)[:7]]
    # thin blue ones under the pale skin of the inner arm
    inner = [np.stack([at + sway(k, .05), z], 1)[:n] for at, k, n in ((-1.15, 21, 9), (-1.62, 26, 6), (-2.55, 19, 11))]
    for a, b, i, j in ((one, mid, 6, 6), (mid, two, 3, 5), (one, two, 9, 12), (two, under, 7, 10)):
        t = np.linspace(0, 1, 6)
        out.append(np.stack([a[i] + (b[j] - a[i]) * t + .05 * np.sin(t * 7), z[i] + (z[j] - z[i]) * t], 1))
    return out, inner


def tattoo(sheet, ink):
    """How much ink is in each spot. Its picture is never mirrored, on the right arm either."""
    pic = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ink", ink["picture"] + ".png"))
    pic = np.asarray(pic, np.float32) / 255
    round_ = np.cumsum(sheet.du, 1)
    middle = round_[:, [int(((math.radians(ink["turn"]) - arm.SEAM) / (2 * math.pi)) % 1 * sheet.w)]]
    x = (middle - round_) / ink["size"] * (1 if ink["side"] == "left" else -1)
    y = (sheet.z - ink["at"]) / ink["size"]
    return map_coordinates(pic, [(y + .5) * len(pic) - .5, (x + .5) * len(pic) - .5], order=1)


def skin(sheet, who, edge):
    """edge: where a sleeve starts to cover the arm, or None. Returns the skin without a tattoo and with it."""
    h, z = arm.HUNTERS[who], sheet.z
    back, thumb = np.sin(sheet.a), -np.cos(sheet.a)
    out = ease(-.45, .75, back + .35 * thumb)  # the side that gets the sun
    col = np.broadcast_to(linear(h["skin"]), (*z.shape, 3)).copy()
    pale = 1.13 if who != "tinker" else 1.10
    col *= mix(np.array([pale, pale * 1.03, pale * 1.05]), np.array([.93, .90, .87]), out)
    big, mid, small = sheet.noise(34), sheet.noise(13, 50), sheet.noise(4.5, 90)
    col *= (.90 + .20 * big)[..., None]
    blood = h["red"] * (.55 * ease(.45, .85, mid) + .45 * ease(.5, .9, small) * out)
    col = mix(col, col * [1.10, .87, .82], blood * .8)
    col = mix(col, col * [.97, 1.02, .86], .5 * ease(.55, .9, sheet.noise(19, 130)))
    # veins lift the skin and cool its colour
    paths, inner = vein_paths(h.get("seed", 7 + len(who)))
    far, thin = sheet.away(paths), sheet.away(inner)
    wide = 2.0 + 1.3 * sheet.noise(22, 170)
    strong = h["veins"] * (.35 + .65 * ease(.3, .7, sheet.noise(30, 210)))
    vein = np.exp(-(far / wide) ** 2) * strong
    H = .50 * np.exp(-(far / (wide * 1.65)) ** 2) * strong
    col = mix(col, col * [.78, .93, 1.02], np.clip(vein, 0, 1) * (.55 if who != "tinker" else .2))
    blue = np.exp(-(thin / (1.0 + .8 * big)) ** 2) * ease(.25, .65, sheet.noise(24, 230)) * (1 - out) * h["veins"]
    col = mix(col, col * [.70, .88, 1.0], blue * .55)
    H += .18 * np.exp(-(thin / 2.0) ** 2) * h["veins"] * (1 - out)
    # the fine net of lines all skin has, stretched round the arm, with a pore here and there
    f1, f2 = sheet.cells(1.25, 3)
    net = ease(.16, .0, f2 - f1)
    g1, _ = sheet.cells(2.6, 4)
    pore = np.exp(-(g1 / .13) ** 2)
    H += -.050 * net - .075 * pore + .05 * (sheet.noise(2.2) - .5) + .35 * (small - .5) * .5
    col *= (1 - .07 * net - .16 * pore)[..., None]
    # thin older skin crinkles: the net of lines gets deeper, and soft folds run round the arm
    if h["age"] > .3:
        d1, d2 = sheet.cells(3.4, 14)
        crinkle = ease(.34, .0, d2 - d1 + .25 * (sheet.noise(1.6, 41) - .5))
        soft = sheet.grain(9, 3.2, 5) - .5
        H += h["age"] ** 2 * (.34 * soft - .035 * crinkle)
        col *= (1 - .02 * h["age"] ** 2 * crinkle)[..., None]
    if h["freckles"]:
        spots = np.zeros(z.shape)
        for pitch, size, keep, seed in ((6.0, .13, .30, 5), (15, .11, .40, 6), (31, .11, .55, 8)):
            d, _ = sheet.cells(pitch, seed)
            d = d + .10 * (sheet.noise(pitch * .22, seed * 9) - .5)
            spots = np.maximum(spots, ease(size, size * .45, d) * ease(1 - keep, 1.1 - keep, sheet.noise(pitch * 1.7, seed * 31)))
        col = mix(col, col * [.62, .47, .38], spots * h["freckles"] * (.12 + .5 * out))
    looks = [col]
    if h.get("ink"):  # old ink, a little uneven, under the hair
        looks.append(mix(col, linear("#26343a"), .80 * tattoo(sheet, h["ink"]) * (.80 + .30 * mid) * (1 - .3 * pore)))
    # hair grows from the thumb side over the back of the arm, thinner near the hand
    if h["hair"]:
        where = ease(-.25, .75, back + .15 * np.cos(sheet.a)) * ease(-18, -75, z) * (.35 + .65 * ease(.3, .7, big))
        lie = lambda a, z_: math.pi + .55 + .5 * np.sin(a)  # across the arm, leaning towards the hand
        length = 15 if who == "marshal" else 9
        root = sheet.strokes(where, h["hair"], length, lie, 21, .38, .7)
        soft = sheet.strokes(where, h["hair"] * 2, length * .6, lie, 22, .5, .5, 1)
        grey = sheet.strokes(where, h["hair"] // 5, length, lie, 23, .45, .7)
        tone = linear(h["hair_color"])
        looks = [mix(c, c * .62, np.clip(gaussian_filter(root, (1.2, 1.6)) * .55, 0, 1)) for c in looks]
        looks = [mix(c, tone, np.clip(root * .72 + soft * .30, 0, .85)) for c in looks]
        if h["age"] > .4:
            looks = [mix(c, linear("#b9ab98"), grey * .55) for c in looks]
        H += .07 * np.clip(root + soft * .5 + grey, 0, 1)
    # a little dirt from work, and the crease the glove leaves
    dust = ease(.55, .8, sheet.noise(17, 260)) * ease(-150, -40, z) * (.0 if who == "nonna" else .22)
    looks = [mix(c, c * [.62, .55, .48], dust) for c in looks]
    rough = .50 + .10 * (small - .5) + .10 * net + .05 * (1 - out) - .05 * np.clip(vein, 0, 1) + (.03 if who == "nonna" else 0)
    ao = np.ones(z.shape)
    ao *= .45 + .55 * ease(-16, -40, z)
    if edge is not None:
        ao *= .16 + .84 * ease(edge - 5, edge + 24, z)
    return [finish(sheet, c, H, rough, ao) for c in looks]


def stitches(sheet, off, along, pitch, width=.42):
    """A line of thread: off is the distance from the line, along the place on it, both in millimetres."""
    on = np.abs((along / pitch) % 1 - .5) < .33
    return bump(off, width) * on


def shirt(sheet, who):
    v = arm.HUNTERS[who]["sleeve"]
    lip, roll, n = v["lip"], v["roll"], v["layers"]
    z, s = sheet.z, sheet.s
    turn = np.interp(lip, sheet.tube.rows[:4, 0], sheet.tube.long[:4])
    turn = sheet.tube.long[3]                                   # where the cloth folds over
    out_end = sheet.tube.long[10]                               # raw end of the turned-back part
    inner, band = s < turn, (s >= turn) & (s < out_end + .4)
    face, wrong = linear(v["color"]), linear(v["inside"])
    col = np.where((inner | band)[..., None], wrong, face)
    if n == 1:
        col = np.broadcast_to(face, (*z.shape, 3)).copy()
        col[band] = wrong
    # yarn: threads of uneven thickness, both ways
    warp, weft = sheet.grain(.9, 16), sheet.grain(15, .8, 7)
    fine = sheet.grain(.55, .6, 13)
    yarn = .5 * warp + .5 * weft
    col = col * (.86 + .20 * yarn + .10 * fine)[..., None]
    blue = who == "tinker"
    if blue:  # dyed threads over pale ones
        col = mix(col, linear("#a9bed6"), .16 * ease(.55, .9, fine) + .10 * ease(.6, .9, weft))
    H = .055 * yarn + .075 * fine
    # the long seam on the underside, felled flat and sewn twice
    g = sheet.round
    side = ((sheet.t - .16 + .5) % 1 - .5) * g + 1.2 * np.sin(z / 40)
    ridge = ease(-4.2, -3.7, side) * ease(4.2, 3.7, side)
    H += .45 * ridge
    sewn = np.maximum(stitches(sheet, side - 2.9, s, 2.5), stitches(sheet, side + 2.9, s, 2.5))
    pull = .30 * bump(np.abs(side) - 2.9, 1.0) * np.sin(s / 2.5 * 2 * math.pi) ** 2
    H -= pull * (sheet.noise(9, 71) * .8)
    # the hem of the turned-back part, or the edge of its layers
    e = out_end - 1.4 - s
    if n == 1:
        sewn = np.maximum(sewn, stitches(sheet, e - 9, sheet.t * g, 2.6) * band)
        H += .40 * ease(0, 1, e) * ease(11, 10, e) * band
        H -= .28 * bump(e - 9, 1.1) * band * (.3 + sheet.noise(5, 17))
    else:
        for k in (1.6, 3.6):
            H -= .8 * bump(s - turn - k, .45) * (s > turn - 1)
    thread = linear("#e9dfc6" if not blue else "#d7c08a")
    col = mix(col, thread, np.clip(sewn, 0, 1) * .85)
    H += .20 * sewn
    H += .35 * (sheet.noise(7, 44) - .5)
    # wear: paler where folds rub, dirt towards the hand
    fold = sheet.fold - gaussian_filter(sheet.fold, (40, 60), mode=("nearest", "wrap"))
    rub = ease(.8, 3.0, fold) * (.4 + .6 * sheet.noise(6, 81))
    near = ease(out_end + 4, turn - 3, s) + ease(lip - roll - 70, lip - roll, z) * .4
    col = mix(col, np.clip(col * 1.35 + .02, 0, .8), rub * (.35 if blue else .16))
    dirt = np.clip(near, 0, 1) * ease(.35, .75, .6 * sheet.noise(14, 91) + .4 * sheet.noise(4, 95))
    dust = linear(v["dust"])
    if blue:  # oil soaks in and spreads
        spots = ease(.60, .74, .62 * sheet.noise(38, 140) + .38 * sheet.noise(9, 150)) * (.45 + .4 * sheet.noise(5, 170))
        small = ease(.86, .92, sheet.noise(11, 160)) * .7
        oil = np.clip(np.maximum(spots, small) + dirt * .22, 0, 1) * v["stain"]
        col = mix(col, dust, oil * .72)
        rough = .92 - .16 * oil
    else:
        col = mix(col, dust, dirt * v["stain"])
        rough = np.full(z.shape, .93)
    ao = np.ones(z.shape)
    ao[inner] = .30 + .25 * ease(0, turn, s)[inner]
    gap = s - out_end                                         # in the shade of the turned-back edge
    ao *= 1 - .62 * np.exp(-np.clip(gap, 0, None) / 4.5) * (gap > -.6)
    return finish(sheet, col, H, rough - .04 * yarn, ao)


def loops(across, along, wide=3.7, tall=3.2):
    """Knit stitches: columns of small V shapes. Height from 0 to 1."""
    f = (across / wide) % 1 - .5
    leg = np.clip(1 - ((np.abs(f) - .25) / .25) ** 2, 0, 1) ** .5
    v = (along / tall + np.abs(f) * 1.5) % 1 - .5
    return leg * np.clip(1 - (v / .52) ** 2, 0, 1) ** .6


def purl(across, along, wide=3.7, tall=3.2):
    """The other side of the stitch: rows of small bumps."""
    dots = lambda x, y: np.clip(1 - ((x % 1 - .5) / .52) ** 2 - ((y % 1 - .5) / .5) ** 2, 0, 1) ** .5
    return np.maximum(dots(across / wide, along / tall), dots(across / wide + .5, along / tall + .5))


def knit(sheet, who):
    v = arm.HUNTERS[who]["sleeve"]
    lip, roll = v["lip"], v["roll"]
    a, z, s = sheet.a, sheet.z, sheet.s
    wob = 1.3 * (sheet.noise(19, 12) - .5)                   # hands never knit perfectly evenly
    x, y = arm.cable_cell(a, s + wob)
    x = x + .8 * (sheet.noise(16, 60) - .5)
    r, across = arm.rope(x, arm.cable_cell(a, z)[1] + 0 * wob)
    on = ease(-.6, .5, r) * (np.abs(x) < 11.5)
    twist = np.abs(np.abs(x) - 18.3) < 3.7
    rib = np.clip(1 - ((np.abs(x) - 18.3) / 3.7) ** 2, 0, 1) ** .5
    lean = np.sign(x) * (np.abs(x) - 18.3)
    high = purl(x, s + wob) * .9
    high = np.where(twist, 1.5 * rib + .8 * loops(np.abs(x) - 18.3 + 3.7, s + wob + lean * .9), high)
    strand = 2.4 * on + 1.0 * loops(across + 5.55, s + wob)
    body = np.where(on > .5, strand, high)
    # the cuff: two stitches up, two down
    k = 28
    q = (sheet.t * k) % 1
    up = ease(.02, .14, q) * ease(.58, .46, q)
    cx = q * 7.4
    cuff = up * (1.5 + .9 * loops(cx - .15, s + wob, 1.95 * 1.0 + 1.75)) + (1 - up) * .55 * purl(cx, s + wob)
    t = ease(lip - roll + 3, lip - roll - 5, z)
    H = cuff * (1 - t) + body * t
    H = H + .5 * (sheet.noise(1.3, 5) - .5) * .5
    low = np.clip(H / 3.4, 0, 1)
    col = linear(v["color"]) * (.72 + .26 * low)[..., None] * (.90 + .20 * sheet.noise(9, 7))[..., None]
    col = mix(col, col * [1.05, .99, .86], ease(.5, .8, sheet.noise(24, 15)) * .6)
    # loose fibres stand off the yarn
    fuzz = sheet.strokes(np.ones(z.shape), 16000, 5.0, lambda a_, z_: np.random.default_rng(5).random(len(a_)) * 6.28, 31, .5, 1.6, 1)
    col = mix(col, np.clip(col * 1.35 + .05, 0, .8), fuzz * .42)
    H = H + .16 * fuzz
    # greyed by work towards the hand, mostly on top of the stitches and in the cuff
    near = ease(lip - roll - 60, lip - 4, z)
    grime = near * ease(.25, .8, .55 * sheet.noise(17, 33) + .45 * sheet.noise(5, 35)) + .35 * ease(.62, .8, sheet.noise(30, 39))
    col = mix(col, linear(v["worn"]) * (.7 + .4 * low)[..., None], np.clip(grime, 0, 1) * .62)
    ao = np.ones(z.shape)
    inside = s < sheet.tube.long[3]
    ao[inside] = .35
    return finish(sheet, col, H, np.full(z.shape, .94) - .03 * low, ao)


def printed(u, v, ground, colors):
    """A desert pattern of our own, as in art/characters: small squares in flat clouds that lie across the cloth. u round the arm and v along it, in millimetres."""
    def clouds(g, scale, shift):
        q = np.stack([np.floor(u / g) * g, np.floor(v / g) * g * 1.5, np.full(u.shape, shift)], -1)
        return noise(q.reshape(-1, 3), scale).reshape(u.shape)
    mid, dark, pale = (linear(q) for q in colors)
    col = np.broadcast_to(linear(ground), (*u.shape, 3)).copy()
    grain = clouds(4.6, 6, 90)
    for tone, g, scale, shift, much in ((pale, 4.6, 22, 30, .22), (mid, 6.9, 25, 50, .36), (dark, 4.6, 18, 70, .15)):
        q = clouds(g, scale, shift) + .28 * grain
        col[q > np.quantile(q, 1 - much)] = tone
    return col


def cuffed(sheet, who):
    """A long sleeve of twill or ripstop: a cuff with a tab on the back of the wrist, a sewn seam below."""
    v = arm.HUNTERS[who]["sleeve"]
    lip, seam = v["lip"], v["lip"] - v["cuff"]
    z, s, g = sheet.z, sheet.s, sheet.round
    u = sheet.t * round(float(g[np.abs(z[:, 0] - lip + 20) < 15].mean()) / 2.6) * 2.6  # round the cuff, in whole stitches
    inner = s < sheet.tube.long[3]
    even = sheet.t * round(float(g.mean()) / 6.0) * 6.0         # the same, in whole squares all the way round
    col = np.broadcast_to(linear(v["color"]), (*z.shape, 3)).copy()
    if v.get("print"):
        col = printed(sheet.t * 322.0, s, v["color"], v["print"])
    fine, warp = sheet.grain(.55, .6, 13), sheet.grain(.9, 16)
    if v["weave"] == "ripstop":                                # a stronger thread every six millimetres, both ways
        grid = np.maximum(bump((even / 6.0 + .5) % 1 * 6.0 - 3.0, .32), bump((s / 6.0 + .5) % 1 * 6.0 - 3.0, .32))
        H = .05 * warp + .06 * fine + .13 * grid
        col *= (.90 + .12 * fine + .10 * grid)[..., None]
    else:                                                      # twill: fine ribs that climb across the cloth
        rib = np.sin((sheet.t * round(float(g.mean()) / .9) + s / 1.2) * 2 * math.pi)
        H = .04 * rib + .05 * fine
        col *= (.90 + .07 * rib + .10 * fine)[..., None]
    thread, sewn = linear(v["thread"]), np.zeros(z.shape)

    def seam_at(off, along, rows, deep=.55):
        nonlocal H, sewn
        H = H - deep * bump(off, .5) + .25 * ease(0, 1, off) * ease(rows[-1] + 2, rows[-1] + .6, off)
        for r in rows:
            pull = bump(off - r, 1.0)
            H = H - .22 * pull * (.4 + .6 * np.cos(along / 2.6 * 2 * math.pi) ** 2)
            sewn = np.maximum(sewn, stitches(sheet, off - r, along, 2.6))
    seam_at(z - seam, u, (2.8, 6.2))                          # where the cuff is set on
    seam_at(lip - 1.2 - z, u, (2.6,), .2)
    below = ((sheet.t - .10 + .5) % 1 - .5) * g               # the long seam under the arm
    seam_at(np.where(z < seam, below, 99), s, (2.8, 6.2))
    # the tab on the back of the cuff
    x, y = ((sheet.t - .5 + .5) % 1 - .5) * g, z - (lip - v["cuff"] / 2 + 1)
    d = np.maximum(np.abs(x) - 29, np.abs(y) - 13.5)
    on = ease(.3, -.3, d) * ~inner
    H += .9 * on - .5 * bump(d - .5, .6)
    sewn = np.maximum(sewn * (1 - on), stitches(sheet, d + 2.4, x + y, 2.6) * on)
    if v["tab"] == "velcro":
        e = np.maximum(np.abs(x - 15), np.abs(y)) - 10.5
        hook = ease(.3, -.3, e) * ~inner
        loops_ = sheet.noise(1.1, 300)
        col = mix(col, linear("#4c4733") * (.75 + .5 * loops_)[..., None], hook)
        H += hook * (.5 + .7 * loops_)
        sewn = np.maximum(sewn * (1 - hook), stitches(sheet, e + 1.6, x + y, 2.4) * ~inner)
    else:
        r = np.hypot(x - 19, y)
        face = ease(5.6, 5.1, r) * ~inner
        holes = sum(bump(np.hypot(x - 19 - i * 1.3, y - j * 1.3), .45) for i in (-1, 1) for j in (-1, 1)) * face
        H += face * (1.5 + .5 * ease(3.0, 4.2, r)) - 1.2 * holes
        col = mix(col, linear("#8f7f68") * (1 - .6 * np.clip(holes, 0, 1))[..., None], face)
        sewn = sewn * (1 - face)
    col = mix(col, thread, np.clip(sewn, 0, 1) * .85)
    H += .18 * sewn + .35 * (sheet.noise(7, 44) - .5)
    # wear: paler where folds rub, a little dust towards the hand
    fold = sheet.fold - gaussian_filter(sheet.fold, (40, 60), mode=("nearest", "wrap"))
    rub = ease(.8, 3.0, fold) * (.4 + .6 * sheet.noise(6, 81))
    col = mix(col, np.clip(col * 1.3 + .015, 0, .8), rub * .18)
    dirt = ease(seam - 90, lip, z) * ease(.35, .75, .6 * sheet.noise(14, 91) + .4 * sheet.noise(4, 95))
    col = mix(col, linear(v["dust"]), dirt * v["stain"] * .6)
    ao = np.ones(z.shape)
    ao[inner] = .35
    return finish(sheet, col, H, np.full(z.shape, .92), ao)


def coat(sheet, who):
    """Black leather after years at sea: brown where it rubs, grey with salt, cracked where it bends, and laced by hand."""
    v = arm.HUNTERS[who]["sleeve"]
    s, z, g = sheet.s, sheet.z, sheet.t * sheet.round
    lip, edge, end = (float(sheet.tube.long[k]) for k in (3, 12, 15))  # the cuff turns at the lip, its raw edge, and where the sleeve begins
    cuff, inside, sleeve = (s >= lip) & (s < edge), s < lip, s > end
    black, worn = linear(v["color"]), linear(v["worn"])
    # the grain of cowhide: small pebbles with furrows between, larger where the skin was loose, and a few long wrinkles
    a1, a2 = sheet.cells(1.5, 51)
    b1, b2 = sheet.cells(3.6, 52)
    furrow, wide = ease(.26, .0, a2 - a1), ease(.20, .0, b2 - b1 + .3 * (sheet.noise(2.1, 53) - .5))
    big, mid, small = sheet.noise(36, 54), sheet.noise(12, 55), sheet.noise(4, 56)
    H = -.13 * furrow - .15 * wide * ease(.3, .7, mid) + .05 * (small - .5) + .30 * (mid - .5)
    col = np.broadcast_to(black, (*z.shape, 3)) * (.80 + .45 * big)[..., None]
    col = mix(col, linear("#4b3526"), .20 * ease(.48, .85, mid * .6 + big * .4))
    # worn brown: along the edges, on the folds, and in scuffs
    fold = sheet.fold - gaussian_filter(sheet.fold, (40, 60), mode=("nearest", "wrap"))
    rub = .42 * ease(.5, 3.2, fold) * sleeve * (.35 + .65 * mid)
    rub = np.maximum(rub, .85 * ease(7, 0, np.abs(s - edge)) * (.35 + .65 * small))
    rub = np.maximum(rub, .60 * ease(6, 0, np.abs(s - lip - 1)) * (.35 + .65 * small))
    rub = np.maximum(rub, .50 * ease(.70, .88, sheet.noise(21, 57)) * ease(.35, .7, small))
    grain = 1 - .55 * furrow - .35 * wide                     # only the tops of the grain rub off
    col = mix(col, worn, np.clip(rub * grain, 0, 1) * .62)
    scratch = sheet.strokes(ease(.4, .7, mid), 420, 13, 1.2, 58, 1.4, .1, 1)
    col, H = mix(col, worn * 1.25, scratch * .30), H - .05 * scratch
    salt = ease(.58, .80, .6 * sheet.noise(17, 59) + .4 * small) * ease(.25, .8, sheet.noise(44, 60))
    col = mix(col, linear("#8d8577"), .16 * salt * (.4 + .6 * np.maximum(furrow, wide)))
    # cracks across the folds
    crease = ease(.6, 2.6, -fold) * sleeve
    c1, c2 = sheet.cells(5.0, 61)
    crack = ease(.10, .0, c2 - c1) * (.25 + .75 * crease) * ease(.45, .8, mid)
    col, H = mix(col, linear("#5d4a39"), .5 * crack), H - .16 * crack
    col = col * (1 - .22 * crease)[..., None]
    # the seam of the sleeve, along the little finger, sewn on both sides
    off = ((sheet.t - .30 + .5) % 1 - .5) * sheet.round + 1.5 * np.sin(z / 50)
    H += .55 * ease(-4.6, -3.9, off) * ease(1.0, .2, off) * sleeve
    sewn = np.maximum(stitches(sheet, off + 2.9, s, 3.4, .50), stitches(sheet, off - 2.4, s, 3.4, .50)) * sleeve
    holes = (bump(off + 2.9, .9) + bump(off - 2.4, .9)) * sleeve
    H += .30 * sewn - .16 * holes
    col = mix(col, linear("#8d744f") * .8, np.clip(sewn, 0, 1) * .8)
    # rawhide whipped round the edge of the cuff: a stitch every 17 mm, slanting a little, with a hole at both ends
    d, count = s - (edge - 11.5), round(float(sheet.round[int(np.abs(s[:, 0] - edge + 11.5).argmin()), 0]) / 15.5)
    turn = sheet.t * count
    rng = np.random.default_rng(62)
    which, across = np.floor(turn).astype(int) % count, ((turn % 1) - .5) * sheet.round / count
    lean, slip, long = rng.normal(.10, .09, count)[which], rng.normal(0, .7, count)[which], rng.uniform(3.4, 4.5, count)[which]
    there = np.ones(count)
    there[[3, count - 6]] = 0                                 # two have worn through
    x = across - slip - lean * d
    on = ease(1.45, 1.05, np.abs(x)) * ease(long, long - .7, np.abs(d)) * there[which] * cuff
    hole = np.exp(-((x / 1.25) ** 2 + ((np.abs(d) - long) / 1.1) ** 2)) * cuff
    dip = np.exp(-(x / 3.2) ** 2) * ease(long + 3, long, np.abs(d)) * cuff
    H += -.35 * dip * there[which] - 1.0 * hole * (1 - on)
    H += on * (1.25 * np.sqrt(np.clip(1 - (x / 1.5) ** 2, 0, 1)) * np.clip(1 - (d / (long + .5)) ** 4, 0, 1) + .12 * (sheet.noise(.9, 63) - .5))
    col = col * (1 - .75 * hole * (1 - on))[..., None] * (1 - .25 * dip * (1 - on))[..., None]
    col = mix(col, linear(v["thong"]) * (.62 + .5 * small + .15 * sheet.noise(1.1, 64))[..., None], on * .96)
    # the raw edge of thick leather shows its brown inside
    raw = ease(1.9, .9, np.abs(s - edge))
    col = mix(col, linear("#5a432f") * (.7 + .5 * small)[..., None], .75 * raw)
    rough = .56 + .10 * furrow + .08 * wide + .14 * np.clip(rub, 0, 1) + .10 * salt - .06 * ease(.5, .9, big)
    rough = mix(mix(rough[..., None], .74, on), .88, .8 * raw)[..., 0]
    # the lining of the cuff's far side and of the opening: rough flesh side, in shade
    back = inside | ((s >= edge) & (s <= end))
    col = np.where(back[..., None], linear("#3a2c21") * (.7 + .5 * mid)[..., None], col)
    rough = np.where(back, .92, rough)
    ao = np.ones(z.shape)
    ao[inside] = .25 + .45 * ease(0, lip, s)[inside]
    ao[(s >= edge) & (s <= end)] = .35
    ao *= 1 - .72 * np.exp(-np.clip(v["lip"] - v["cuff"] - z, 0, None) / 7.0) * sleeve
    ao[sleeve & (z > v["lip"] - v["cuff"])] = .22
    return finish(sheet, col, H, np.clip(rough, .3, .95), ao * (1 - .35 * hole * (1 - on)))


def pewter(size):
    """The buttons: cast, dented and dull grey, dark round the rim. The lowest strip of the sheet."""
    n = int(round(arm.STRIP * size))
    y, x = (np.mgrid[0:n, 0:n] + .5) / n * 2 - 1
    r = np.hypot(x, y) / .84
    q = np.stack([x.ravel() * 8, y.ravel() * 8, 0 * x.ravel()], 1)
    dents, fine = noise(q + 5, 3.0).reshape(n, n), noise(q + 40, .7).reshape(n, n)
    dark = np.clip(ease(.72, 1.0, r) * .75 + .5 * ease(.55, .8, fine) * ease(.4, .7, dents), 0, 1)
    col = mix(np.broadcast_to(linear("#a9a69d"), (n, n, 3)) * (.85 + .25 * dents)[..., None], linear("#35322e"), dark)
    h = .55 * dents + .06 * fine
    gy, gx = np.gradient(h, 2 * arm.BUTTON / .84 / n)
    slope = np.stack([-gx, -gy, np.ones_like(gx)], -1)
    out = []
    for q, flat in zip((col, slope / np.linalg.norm(slope, axis=-1, keepdims=True), np.stack([1 - .4 * dark, .36 + .25 * dark + .1 * fine, np.ones_like(r)], -1)), ((.02,) * 3, (0, 0, 1), (1, .5, 1))):
        strip = np.ones((n, size, 3)) * flat
        strip[:, :n] = q
        out.append(strip)
    return as_bytes(*out)


def overcoat(sheet, who):
    """Heavy charcoal wool, woven in herringbone: dark threads along the sleeve and paler ones across, which step sideways by
    one each time and turn back after twenty-four. The same cloth as on the Hunter's model, see "herringbone" in art/fabrics."""
    v = arm.HUNTERS[who]["sleeve"]
    s, z = sheet.s, sheet.z
    lip = float(sheet.tube.long[3])
    lining = s < lip
    # none runs perfectly straight
    columns = 2 * round(float(sheet.round[sheet.h // 2, 0]) / 40)
    across = sheet.t * columns * 24 + .30 * (sheet.noise(7, 72) - .5) + .9 * (sheet.noise(40, 73) - .5) * np.sin(sheet.t * math.pi) ** 2
    along = s * 1.2 + .30 * (sheet.noise(7, 74) - .5) + 1.6 * (sheet.noise(34, 75) - .5)
    i, j = np.floor(across).astype(int), np.floor(along).astype(int)
    step = np.where((i // 24) % 2 == 0, i % 24, 23 - i % 24)
    k = (j + step) % 4
    dark = k < 2                                              # the thread along the sleeve lies on top
    fx, fy = across - i - .5, along - j - .5
    # where a thread comes up, it is round across its own way, and dives at both ends of the two threads that it crosses
    ends = np.where(dark, np.where(k == 0, fy - .5, fy + .5), np.where((k == 2) ^ ((i // 24) % 2 == 1), fx - .5, fx + .5))
    thread = np.sqrt(np.clip(1 - (np.where(dark, fx, fy) / .54) ** 2, 0, 1)) * np.clip(1 - (ends / 1.12) ** 4, 0, 1)
    ply = np.where(dark, np.sin((along * 1.3 + fx * 1.6) * 2 * math.pi), np.sin((across * 1.3 + fy * 1.6) * 2 * math.pi))  # two strands twisted
    fuzz = sheet.noise(.7, 76)
    H = .28 * thread + .035 * ply * thread + .10 * (fuzz - .5)
    big, mid, small = sheet.noise(34, 77), sheet.noise(11, 78), sheet.noise(3.2, 79)
    # every thread has its own shade, because the wool was dyed before it was spun
    rng = np.random.default_rng(80)
    shade = np.where(dark, rng.normal(1, .13, 4096)[i % (columns * 24)], rng.normal(1, .13, 4096)[j % 4096])
    col = np.where(dark[..., None], linear(v["color"]), linear(v["weft"])) * (shade * (.78 + .36 * thread) * (.84 + .32 * big))[..., None]
    col = mix(col, linear(v["fleck"]), .24 * ease(.84, .95, sheet.grain(1.1, 2.6, 81)) * thread)
    # fulled and brushed: short hairs lie over the weave and blur it
    hair = sheet.strokes(np.ones(z.shape), 30000, 4.6, lambda a_, z_: np.random.default_rng(82).normal(1.4, .9, len(a_)), 83, .5, 1.1, 1)
    col = mix(col, linear("#6f6a66"), hair * .30)
    H += .07 * hair
    # the seam behind the little finger, pressed open
    off = ((sheet.t - .32 + .5) % 1 - .5) * sheet.round + 1.3 * np.sin(z / 55)
    seam = bump(off, .8)
    H += (.45 * ease(9, 6.5, np.abs(off)) - 1.1 * seam) * ~lining
    col *= (1 - .45 * seam)[..., None]
    # the hem is turned in and sewn a finger from the edge. The stitches pull the cloth down
    e = s - lip - 11
    sewn = stitches(sheet, e, sheet.t * sheet.round, 6.0, .55)
    H += .55 * ease(0, -2.5, e) * ~lining - .55 * bump(e, 1.5) - .25 * bump(e, 1.2) * np.sin(sheet.t * sheet.round / 6 * 2 * math.pi) ** 2 + .15 * sewn
    col = mix(col * (1 - .28 * bump(e, 1.4))[..., None], linear("#1d1c1e"), .75 * np.clip(sewn, 0, 1))
    # years on a horse: thin and dusty at the edge, paler where folds rub
    fold = sheet.fold - gaussian_filter(sheet.fold, (40, 60), mode=("nearest", "wrap"))
    edge = ease(6, 0, np.abs(s - lip - 1)) * (.35 + .65 * small)
    dust = np.clip(.40 * edge + .16 * ease(.6, 3.2, fold) * (.3 + .7 * mid) + .24 * ease(.58, .85, sheet.noise(23, 84)) * ease(.3, .7, small) * ease(-190, -20, z), 0, .6)
    col = mix(col, linear(v["dust"]) * (.75 + .5 * thread)[..., None], dust)
    col *= (1 - .18 * ease(.6, 2.8, -fold))[..., None]
    # inside: a smooth dark lining
    col = np.where(lining[..., None], linear("#2a2422") * (.8 + .4 * mid)[..., None], col)
    H = np.where(lining, .04 * sheet.grain(.5, 9, 85), H)
    ao = .80 + .20 * thread
    ao[lining] = .22 + .45 * ease(0, lip, s)[lining]
    return finish(sheet, col, H, np.where(lining, .6, .95 - .03 * thread), ao)


def striped(sheet, who):
    """An old cotton shirt with fine stripes of washed-out blue and grey, which run along the sleeve and round the cuff. The cloth is gathered into the cuff, and
    one button of pale horn closes it on the back of the wrist. The same cloth as on the Hunter's model."""
    v = arm.HUNTERS[who]["sleeve"]
    lip, seam = v["lip"], v["lip"] - v["cuff"]
    z, s, g = sheet.z, sheet.s, sheet.round
    inner, cuff = s < sheet.tube.long[3], z > seam
    big, mid, small = sheet.noise(34, 101), sheet.noise(12, 102), sheet.noise(4, 103)
    warp, weft, fine = sheet.grain(.55, 7, 104), sheet.grain(7, .55, 105), sheet.grain(.5, .5, 106)
    # threads, a third of a millimetre apart, over and under
    i, j = sheet.t * round(float(g.mean()) / .36) * math.pi, s / .36 * math.pi
    over = np.sin(i) * np.sin(j)
    col = np.broadcast_to(linear(v["color"]), (*z.shape, 3)) * (.82 + .16 * warp + .12 * weft + .12 * fine + .06 * over)[..., None]
    H = .035 * over + .045 * warp + .045 * weft + .03 * fine
    # the stripes, never quite even
    along = sheet.t * round(float(g.mean()) / 10.5)
    p = np.where(cuff, s / 10.5, along) + .05 * (small - .5)
    a, b = np.abs(p % 1 - .5), np.abs((p + .31) % 1 - .5)
    worn = .75 + .35 * mid
    col = mix(col, linear(v["dark"]), .66 * ease(.355, .415, a) * worn * (.85 + .15 * fine))
    col = mix(col, linear(v["pale"]), .46 * ease(.43, .47, b) * worn)
    H += .10 * ease(.355, .40, a)                            # the dark threads are a little thicker
    # seams: where the cuff is set on, its edge, and the long one under the arm
    u = sheet.t * round(float(g[np.abs(z[:, 0] - lip + 20) < 15].mean()) / 2.4) * 2.4
    sewn, cut = np.zeros(z.shape), np.zeros(z.shape)
    below = np.where(cuff, 99, ((sheet.t - .12 + .5) % 1 - .5) * g)
    for off, way, rows in ((z - seam, u, (2.2, 5.0)), (lip - 1.0 - z, u, (4.2,)), (below, s, (1.8, 6.0))):
        cut = np.maximum(cut, bump(off, .55))
        H += .30 * ease(0, .8, off) * ease(rows[-1] + 2, rows[-1] + .8, off)
        for r in rows:
            H -= .24 * bump(off - r, .9) * (.4 + .6 * np.cos(way / 2.4 * 2 * math.pi) ** 2)
            sewn = np.maximum(sewn, stitches(sheet, off - r, way, 2.4))
    H -= .55 * cut
    # gathers: small folds that begin at the cuff and run out up the sleeve
    k = 2 * math.pi * sheet.t
    pleat = .5 + .5 * np.sin(19 * k + 2.2 * np.sin(2 * k + .8) + 1.3 * np.sin(5 * k))
    near = ease(seam - 46, seam - 3, z) * ~cuff
    H += .95 * near * pleat * (.55 + .7 * mid)
    col *= (1 - .30 * near * (1 - pleat) ** 2)[..., None]
    # the slit of the cuff and its button, on the back of the wrist towards the little finger
    x, y = ((sheet.t - .40 + .5) % 1 - .5) * g, z - (lip - v["cuff"] / 2 - 2)
    lap = bump(x + 7.5, .5) * cuff
    H += .8 * ease(-8, -7, x) * ease(40, 20, x) * cuff - .5 * lap
    sewn = np.maximum(sewn, stitches(sheet, x + 5.2, s, 2.4) * cuff)
    r = np.hypot(x, y)
    face, shade = ease(5.9, 5.4, r) * cuff, bump(np.maximum(r - 5.9, 0), 1.6) * cuff
    holes = np.clip(sum(bump(np.hypot(x - e * 1.35, y - f * 1.35), .5) for e in (-1, 1) for f in (-1, 1)), 0, 1) * face
    cross = np.clip(bump(np.abs(x) - 1.35, .32) * ease(1.9, 1.5, np.abs(y)), 0, 1) * face
    slot = bump(y, .45) * ease(8.6, 8.0, np.abs(x)) * cuff * (1 - face)
    H += face * (1.5 + .45 * ease(3.2, 4.4, r)) - .9 * holes + .35 * cross - .3 * shade - .35 * slot
    horn = linear(v["horn"]) * (.80 + .22 * sheet.grain(4, .8, 107) + .12 * small)[..., None]
    sewn = sewn * (1 - face)
    col = mix(col * (1 - .42 * cut - .45 * shade * (1 - face))[..., None], linear(v["thread"]), .72 * np.clip(sewn, 0, 1))
    col = mix(mix(mix(col, linear("#4b5058"), .6 * slot), horn * (1 - .65 * holes)[..., None], face), linear("#8e8d84"), .9 * cross)
    H += .16 * sewn + .30 * (sheet.noise(7, 108) - .5) * (1 - face)
    # years of washing and riding: paler on the folds, threadbare at the edge, trail dust towards the hand
    fold = sheet.fold - gaussian_filter(sheet.fold, (40, 60), mode=("nearest", "wrap"))
    rub = np.maximum(ease(.8, 3.0, fold) * (.35 + .65 * mid) * .26, ease(3.4, .4, np.abs(s - sheet.tube.long[3])) * (.3 + .7 * small) * .55) * (1 - face)
    col = mix(col, linear("#b4b8b8"), rub)
    dirt = np.clip(.30 * ease(seam - 80, lip, z) * ease(.35, .75, .6 * mid + .4 * small) + .16 * ease(.55, .85, big), 0, 1) * (1 - .7 * face)
    col = mix(col, linear(v["dust"]), dirt)
    ao = 1 - .22 * ease(.6, 2.8, -fold) - .25 * near * (1 - pleat) ** 2
    ao[inner] = .30
    return finish(sheet, col, H, mix(np.full((*z.shape, 1), .90), .45, face)[..., 0], np.clip(ao, .1, 1))


PAINT = {"shirt": shirt, "knit": knit, "cuffed": cuffed, "coat": coat, "overcoat": overcoat, "striped": striped}


def sheets(who, size=2048):
    """Colour, normal and occlusion-roughness-metal pictures for one Hunter."""
    out = [np.zeros((size, size, 3), np.uint8) for _ in range(3)]
    out[1][:] = (128, 128, 255)
    cover = arm.HUNTERS[who]["sleeve"]
    for name, tube, (v0, v1) in arm.parts(who):
        lo, hi = int(round(v0 * size)), int(round(v1 * size))
        sheet = Sheet(tube, size, hi - lo)
        done, *with_ink = skin(sheet, who, cover["lip"] if cover else None) if name == "skin" else [PAINT[name](sheet, who)]
        for o, d in zip(out, done):
            o[lo:hi] = d
            o[max(lo - 6, 0):lo], o[hi:hi + 6] = d[0], d[-1]
        if with_ink:
            i, j, lower = arm.inked(who)
            rows = [round((v0 + (v1 - v0) * tube.long[k] / tube.long[-1]) * size) + spare for k, spare in ((i, -6), (j, 6))]
            for o, d in zip(out, with_ink[0]):
                o[rows[0] - round(lower * size):rows[1] - round(lower * size)] = d[rows[0] - lo:rows[1] - lo]
    if arm.HUNTERS[who].get("wrists"):
        for o, d in zip(out, as_bytes(*worn.sheet(size))):
            o[:len(d)] = d
    if (cover or {}).get("buttons"):
        for o, d in zip(out, pewter(size)):
            o[:len(d) - 2] = d[:-2]
    return [o[::-1] for o in out]
