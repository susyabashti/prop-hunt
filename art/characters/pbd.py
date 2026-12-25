"""A small cloth solver (position based dynamics) written for clothes on a body.

Threads keep their length, the body pushes back, gravity pulls. Fast enough to try a cut in seconds."""
import time

import numpy as np
from scipy.spatial import cKDTree


def matching(E, n, seed=0):
    """Split edges into groups in which no point appears twice."""
    rng = np.random.default_rng(seed)
    left = np.arange(len(E))
    out = []
    while len(left):
        pr = rng.random(len(left))
        best = np.full(n, 2.0)
        np.minimum.at(best, E[left, 0], pr)
        np.minimum.at(best, E[left, 1], pr)
        ok = (best[E[left, 0]] == pr) & (best[E[left, 1]] == pr)
        out.append(left[ok])
        left = left[~ok]
    # merge the many tiny last groups by applying them together with averaging
    return out


class Body:
    """A solid thing cloth rests on, known by dense surface points and normals. reach = an open sheet, like the shaft of a boot, only holds what is this near."""

    def __init__(self, x, n, reach=None):
        self.x, self.n, self.tree, self.reach = x, n, cKDTree(x), reach

    def push(self, p, gap):
        d, i = self.tree.query(p, k=3, workers=4)
        w = 1 / np.maximum(d, 1e-5) ** 2
        w /= w.sum(1, keepdims=True)
        q, n = (self.x[i] * w[..., None]).sum(1), (self.n[i] * w[..., None]).sum(1)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        h = ((p - q) * n).sum(1)
        hit = h < gap
        if self.reach:
            hit &= d[:, 0] < self.reach
        return hit, n, np.maximum(gap - h, 0) * hit


def springs(F, n):
    """Threads (quad sides), shear (diagonals) and bending (across two quads)."""
    s = np.unique(np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1), axis=0)
    d = np.unique(np.sort(np.concatenate([F[:, [0, 2]], F[:, [1, 3]]]), 1), axis=0)
    # bending: opposite corners of neighbouring quads along each thread direction
    key = {}
    b = []
    E = np.stack([F, np.roll(F, -1, 1)], 2)
    a, c = np.minimum(E[..., 0], E[..., 1]), np.maximum(E[..., 0], E[..., 1])
    k = (a.astype(np.int64) * n + c).ravel()
    order = np.argsort(k, kind="stable")
    ks = k[order]
    same = np.nonzero(ks[1:] == ks[:-1])[0]
    f0, e0 = np.divmod(order[same], 4)
    f1, e1 = np.divmod(order[same + 1], 4)
    # side e runs F[e]→F[e+1]; the far points are F[e-1] next to F[e] and F[e+2] next to F[e+1]
    p0, q0 = F[f0, (e0 + 3) % 4], F[f0, (e0 + 2) % 4]
    p1, q1 = F[f1, (e1 + 3) % 4], F[f1, (e1 + 2) % 4]
    flip = F[f0, e0] == F[f1, e1]
    b = np.concatenate([np.stack([p0, np.where(flip, p1, q1)], 1), np.stack([q0, np.where(flip, q1, p1)], 1)])
    return s, d, np.unique(np.sort(b, 1), axis=0)


def drape(x, F, rest, pin, bodies, gap=0.004, steps=160, iters=10, dt=1 / 60, gravity=1.0, stretch=1.0, shear=0.35, bend=0.12, damp=0.03, friction=0.5,
          self_gap=0.0045, scale=None, target=None, seed=0, sew=None, wind=None, quiet=False, name="cloth"):
    """rest = the cut pattern as points in space (its side lengths are kept). scale(mid, direction) → length factor per thread.
    pin 0..1 per point; target = where pinned points should end up. sew = extra pairs pulled together."""
    t0 = time.time()
    n = len(x)
    S, D, B = springs(F, n)
    E = np.concatenate([S, D, B])
    k = np.concatenate([np.full(len(S), stretch), np.full(len(D), shear), np.full(len(B), bend)])
    v = rest[E[:, 1]] - rest[E[:, 0]]
    L = np.linalg.norm(v, axis=1)
    if scale is not None:
        L = L * scale((rest[E[:, 0]] + rest[E[:, 1]]) / 2, v / np.maximum(L, 1e-9)[:, None])
    if sew is not None and len(sew):
        E = np.concatenate([E, sew])
        k = np.concatenate([k, np.full(len(sew), 0.5)])
        L = np.concatenate([L, np.zeros(len(sew))])
    G = [g for g in matching(E, n, seed)]
    big = [g for g in G if len(g) > 60]
    small = [g for g in G if len(g) <= 60]
    if small:
        big.append(np.concatenate(small))
    pre = [(E[g, 0], E[g, 1], L[g], k[g]) for g in big]
    w = 1.0 - np.clip(pin, 0, 1)
    p, vel = x.copy(), np.zeros_like(x)
    home = x if target is None else target
    r0 = None
    for s in range(steps):
        old = p.copy()
        vel[:, 2] -= gravity * dt
        if wind is not None:
            vel += wind * dt
        p = p + vel * dt * w[:, None]
        if target is not None:
            a = min(1, (s + 1) / (steps * 0.5))
            p += (x + (home - x) * a - p) * pin[:, None]
        else:
            p += (home - p) * pin[:, None]
        for it in range(iters):
            for j, (a, b, l, q) in enumerate(pre):
                d = p[b] - p[a]
                ln = np.sqrt((d * d).sum(1)) + 1e-9
                wa, wb = w[a], w[b]
                c = ((ln - l) / ln * q / np.maximum(wa + wb, 1e-6))[:, None] * d
                if j == len(pre) - 1 and small:
                    np.add.at(p, a, c * wa[:, None] * 0.5)
                    np.add.at(p, b, -c * wb[:, None] * 0.5)
                else:
                    p[a] += c * wa[:, None]
                    p[b] -= c * wb[:, None]
            if it % 3 == 2 or it == iters - 1:
                for B_ in bodies:
                    hit, nr, push = B_.push(p, gap)
                    m = nr * push[:, None]
                    p += m * np.maximum(w, 0.15)[:, None]
                    if it == iters - 1:
                        mv = p - old
                        tang = mv - nr * (mv * nr).sum(1, keepdims=True)
                        p[hit] -= tang[hit] * friction * w[hit][:, None]
        if self_gap and s % 2 == 1:
            tr = cKDTree(p)
            pr = tr.query_pairs(self_gap, output_type="ndarray")
            if len(pr):
                far = np.linalg.norm(rest[pr[:, 0]] - rest[pr[:, 1]], axis=1) > 2.2 * self_gap
                pr = pr[far]
                d = p[pr[:, 1]] - p[pr[:, 0]]
                ln = np.linalg.norm(d, axis=1) + 1e-9
                c = (0.35 * (self_gap - ln) / ln)[:, None] * d
                np.add.at(p, pr[:, 0], -c * w[pr[:, 0]][:, None])
                np.add.at(p, pr[:, 1], c * w[pr[:, 1]][:, None])
        vel = (p - old) / dt * (1 - damp)
        sp = np.linalg.norm(vel, axis=1, keepdims=True)
        vel *= np.minimum(1, 1.5 / np.maximum(sp, 1e-6))
        if s > steps * 0.8:
            vel *= 0.85
    if not quiet:
        d = np.linalg.norm(p[S[:, 1]] - p[S[:, 0]], axis=1) / np.maximum(L[:len(S)], 1e-9)
        print(f"{name}: {n} points, {time.time() - t0:.1f} s, thread stretch {np.percentile(d, 5):.3f} to {np.percentile(d, 95):.3f}, still moving {np.abs(vel).mean() * 1000:.1f} mm/s", flush=True)
    return p
