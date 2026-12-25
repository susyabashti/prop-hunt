"""Balance between the parts of a finished Hunter: narrower hips and thighs, closer sleeves.

Skin, clothes and gear move together, because a point only moves by where it is. What lies outside another layer stays outside it.
Each Hunter says how much in BALANCE in hunters/<id>/__init__.py: hips, how much comes off each side in metres; sleeves, how far from the
bones of the arm cloth may stay as it is, and what is left of anything further out; front, what stands off the chest: for each height, where the
chest is and how far the rest comes back to it."""
import numpy as np

SIDES = dict(l=1.0, r=-1.0)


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
        much = ease(along, 0.35, 0.75) * (1 - ease(along, 1.75, 1.95))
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
        if "front" in how:
            d += legs * front(p, how["front"])
        if "sleeves" in how:
            d += arms * sleeves(p, P0, *how["sleeves"])
        return d
    e, d = 1e-3, off(v)
    J = np.stack([np.eye(3)[k] + (off(v + np.eye(3)[k] * e) - off(v - np.eye(3)[k] * e)) / (2 * e) for k in range(3)], 2)
    m = np.linalg.solve(J.transpose(0, 2, 1), n[:, :, None])[:, :, 0]
    return v + d, m / np.linalg.norm(m, axis=1, keepdims=True)
