"""Folds in a pushed-up sleeve, found by pushing cloth up an arm.

The cloth is a tube of points that keep their distance from each other. It is given more length than
there is room for, a little at a time, and buckles into folds the way a real sleeve does.
"""
import numpy as np


def drape(flat, room, slack, stiff=.4, turns=420, seed=1):
    """flat: rows of points along the sleeve (rows, round, 3), the first and last row held in place.
    room: for places along the arm, the middle and half size of the round space the cloth stays out of,
    as (z, across, up, half width, half height).
    slack: how many times longer the cloth is than the room it has, per row.
    Returns the same points, moved."""
    rng = np.random.default_rng(seed)
    p = flat.copy()
    n, m = p.shape[:2]
    wrap = lambda q, k: np.roll(q, -k, 1)
    size = lambda d: np.linalg.norm(d, axis=-1, keepdims=True)
    round_, long_ = size(wrap(flat, 1) - flat), size(flat[1:] - flat[:-1])
    want = np.asarray(slack, float).reshape(-1, 1, 1)[:-1]
    free = np.ones((n, 1, 1))
    free[[0, -1]] = 0
    # small uneven bumps decide where the first folds appear
    z, a = np.arange(n)[:, None], np.linspace(0, 2 * np.pi, m, endpoint=False)[None]
    bumps = sum(rng.uniform(.3, 1) * np.sin(z * rng.uniform(.12, .45) + a * rng.integers(1, 5) * rng.choice([-1, 1]) + rng.uniform(0, 6.28)) for _ in range(14))
    axis = p.mean(1, keepdims=True)
    p += (p - axis) / size(p - axis) * (.35 * bumps[..., None]) * free

    def pull(i, j, rest, k, only_short=False):
        """Move two sets of points towards their proper distance. i and j are index pairs into rows and columns."""
        d = p[j] - p[i]
        L = size(d) + 1e-9
        c = (L - rest) / L
        if only_short:
            c = np.minimum(c, 0)
        wi, wj = free[i[0][:, 0]], free[j[0][:, 0]]
        c = k * c * d / np.maximum(wi + wj, 1)
        p[i] += c * wi
        p[j] -= c * wj

    cols = np.arange(m)
    for t in range(turns):
        grow = 1 + (want - 1) * min(1, t / (turns * .55))
        Lv = long_ * grow
        for odd in (0, 1):
            r = np.arange(odd, n - 1, 2)[:, None]
            pull((r, cols[None]), (r + 1, cols[None]), Lv[r[:, 0]], .9)
            c = np.arange(odd, m, 2)[None]
            rows = np.arange(n)[:, None]
            pull((rows, c), (rows, (c + 1) % m), round_[:, c[0]], .9)
            # slanting threads, so the weave can shear only a little
            for s in (1, -1):
                pull((r, cols[None]), (r + 1, (cols[None] + s) % m), np.sqrt(Lv[r[:, 0]] ** 2 + round_[r[:, 0]] ** 2), .25)
        # cloth resists sharp bends: points a few steps apart push each other away
        for far, keep in ((2, .93), (4, .84), (7, .70)):
            for odd in range(2 * far):
                r = np.arange(odd, n - far, 2 * far)[:, None]
                pull((r, cols[None]), (r + far, cols[None]), Lv[r[:, 0]] * far * keep, stiff, True)
        # and never crumples at the size of its own threads
        for ax in (0, 1):
            bend = lambda q: (np.roll(q, 1, ax) + np.roll(q, -1, ax)) / 2 - q if ax else np.concatenate([q[:1] * 0, (q[2:] + q[:-2]) / 2 - q[1:-1], q[:1] * 0])
            p -= .12 * free * bend(bend(p))
        # stay outside the arm
        cx, cy, w, h = (np.interp(p[..., 2], room[0], q) for q in room[1:])
        x, y = p[..., 0] - cx, p[..., 1] - cy
        push = 1 / np.clip((np.abs(x / w) ** 2.25 + np.abs(y / h) ** 2.25) ** (1 / 2.25), .3, 1)
        move = (push - 1) * free[..., 0]
        p[..., 0] += x * move
        p[..., 1] += y * move
        p[..., 1] -= .02 * free[..., 0]  # a little weight
    return p
