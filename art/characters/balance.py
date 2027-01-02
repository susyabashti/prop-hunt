"""Balance between the parts of a finished Hunter: narrower hips and thighs, a seat, fuller knees, closer sleeves.

Skin, clothes and gear move together, because a point only moves by where it is. What lies outside another layer stays outside it.
Each Hunter says how much in BALANCE in hunters/<id>/__init__.py: hips, how much comes off each side in metres; sleeves, how far from the
bones of the arm cloth may stay as it is, and what is left of anything further out; front, what stands off the chest: for each height, where the
chest is and how far the rest comes back to it; seat, how far the trousers go back behind the hips, and thigh, how far they go back in front, in
metres; knee, how much wider they get around it, as a share; crotch, how far it is below the joints of the hips and how far down it should go. joints.py
reads band, for an apron that is tied over a dress; fall, for a skirt that hangs below the knees; underarm, for wide sleeves: how many points of the cloth share the pull of a raised arm; gusset,
the same for loose trousers whose legs meet low down; relax, for knots in the cloth: where they are; hard, for buttons: how large, in metres, a loose piece may be that keeps its shape; sewn, for buttons on a long coat: how far, in metres, the cloth may be whose movement they take on; stiff, for pocket flaps: how large one may be that bends evenly and not at one corner; tuck, how much further in, in metres, lies what a sleeve, a vest or a scarf covers; and fringe, how many points a tassel has."""
import numpy as np
from scipy.interpolate import PchipInterpolator

SIDES = dict(l=1.0, r=-1.0)
TROUSERS = {"seat", "thigh", "knee", "crotch"}


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def hips(v, P0, much):
    out = np.zeros_like(v)
    for s, x in SIDES.items():
        top, knee = P0["thigh_" + s], P0["calf_" + s]
        t = np.clip((top[1] - v[:, 1]) / (top[1] - knee[1]), 0, 1)
        high = ease(top[1] - v[:, 1], -0.03, 0.10) * (1 - ease(t, 0.55, 1.0))
        far = (v[:, 0] - (top[0] + (knee[0] - top[0]) * t)) * x
        out[:, 0] -= x * much * high * ease(far, -0.03, 0.08)
    return out


# Metres below the joint of the hip for a leg of 43 cm down to the knee, and how much of the change is made there.
SEAT = np.array([(-0.08, 0), (-0.03, 0.12), (0.0, 0.40), (0.04, 0.80), (0.08, 1.0), (0.13, 0.90), (0.19, 0.60), (0.27, 0.28), (0.36, 0.08), (0.43, 0)]).T
THIGH = np.array([(-0.04, 0), (0.02, 0.20), (0.09, 0.65), (0.15, 1.0), (0.23, 1.0), (0.31, 0.65), (0.39, 0.20), (0.45, 0)]).T
KNEE = np.array([(0.18, 0), (0.28, 0.25), (0.36, 0.60), (0.43, 1.0), (0.51, 1.0), (0.58, 0.55), (0.66, 0.35), (0.80, 0.20), (0.87, 0)]).T


def at_height(table, t):
    return PchipInterpolator(*table)(np.clip(t, table[0, 0], table[0, -1]))


def trousers(v, P0, seat=0.0, thigh=0.0, knee=0.0, crotch=(0.0, 0.0)):
    """The cloth from the belt to the shoes, as someone sees it who stands beside them."""
    out = np.zeros_like(v)
    top, size = P0["thigh_l"][1], (P0["thigh_l"][1] - P0["calf_l"][1]) / 0.43
    down = (top - v[:, 1]) / size
    for s, x in SIDES.items():
        hip, bend, foot = P0["thigh_" + s], P0["calf_" + s], P0["foot_" + s]
        a, b = np.clip((hip[1] - v[:, 1]) / (hip[1] - bend[1]), 0, 1)[:, None], np.clip((bend[1] - v[:, 1]) / (bend[1] - foot[1]), 0, 1)[:, None]
        off = v - (hip + (bend - hip) * a + (foot - bend) * b)  # From the middle of the leg.
        mine = ease(v[:, 0] * x, -0.015, 0.015)
        behind = ease(-off[:, 2], -0.05, 0.06)
        # Least between the two halves of the seat.
        out[:, 2] -= mine * seat * at_height(SEAT, down) * behind * (0.72 + 0.28 * ease(np.abs(v[:, 0]), 0.0, 0.05))
        out[:, 2] -= mine * thigh * at_height(THIGH, down) * (1 - behind)
        wide = mine * knee * at_height(KNEE, down)
        out[:, 0] += wide * off[:, 0]
        out[:, 2] += 0.6 * wide * off[:, 2]
    at, lower = crotch
    if lower:
        near = np.exp(-(v[:, 0] / 0.055) ** 2)
        out[:, 1] -= lower * near * ease(down, at - 0.11, at - 0.01) * (1 - ease(down, at + 0.01, at + 0.19))
    return out


def sleeves(v, P0, keep, rest):
    """Towards the nearest point on the bones, between the shoulder and the wrist."""
    out = np.zeros_like(v)
    for s, x in SIDES.items():
        points = [P0[n + s] for n in ("upperarm_", "lowerarm_", "hand_")]
        near, far, along = None, np.full(len(v), np.inf), np.zeros(len(v))
        for i, (a, b) in enumerate(zip(points, points[1:])):
            t = np.clip((v - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            q = a + t[:, None] * (b - a)
            d = np.linalg.norm(v - q, axis=1)
            closer = d < far
            near = q if near is None else np.where(closer[:, None], q, near)
            far, along = np.where(closer, d, far), np.where(closer, i + t, along)
        much = ease(along, 0.35, 0.75) * (1 - ease(along, 1.75, 1.95)) * (v[:, 0] * x > 0)  # The other arm is no matter.
        off = np.maximum(far - keep, 0) * (1 - rest) * much
        out -= (v - near) / np.maximum(far, 1e-6)[:, None] * off[:, None]
    return out


def front(v, rows):
    """Back towards the chest. A thing with a shape of its own, such as a tool in a pocket, moves as a whole."""
    high, chest, back = np.array(rows).T
    c, b = np.interp(v[:, 1], high, chest), np.interp(v[:, 1], high, back)
    z = v[:, 2]
    near, whole = c + (z - c) * 0.25, z - b
    soft = 0.006
    new = soft * np.logaddexp(near / soft, whole / soft)
    out = np.zeros_like(v)
    out[:, 2] = np.minimum(new - z, 0) * ease(z, c - 0.01, c + 0.02) * (b > 0)
    return out


def move(v, n, W, names, P0, how):
    """New places and normals for points at `v` in the rest. W: how much each of the bones `names` holds them."""
    column = lambda *k: W[:, [i for i, b in enumerate(names) if b.startswith(k)]].sum(1)[:, None]
    arms = np.clip(column("upperarm", "lowerarm") * 1.5, 0, 1)
    legs = 1 - np.clip(column("upperarm", "lowerarm", "hand", "index", "middle", "ring", "pinky", "thumb") * 4, 0, 1)

    def off(p):
        d = np.zeros_like(p)
        if "hips" in how:
            d += legs * hips(p, P0, how["hips"])
        if TROUSERS & how.keys():
            d += legs * trousers(p, P0, **{k: how[k] for k in TROUSERS & how.keys()})
        if "front" in how:
            d += legs * front(p, how["front"])
        if "sleeves" in how:
            d += arms * sleeves(p, P0, *how["sleeves"])
        return d
    e, d = 1e-3, off(v)
    J = np.stack([np.eye(3)[k] + (off(v + np.eye(3)[k] * e) - off(v - np.eye(3)[k] * e)) / (2 * e) for k in range(3)], 2)
    m = np.linalg.solve(J.transpose(0, 2, 1), n[:, :, None])[:, :, 0]
    m *= np.sign(np.linalg.det(J))[:, None]  # Where depths trade places, the outside is still the outside.
    return v + d, m / np.linalg.norm(m, axis=1, keepdims=True)
