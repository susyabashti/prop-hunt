"""The small extra picture that says which fabric each spot of a Hunter's sheet is made of.

Three numbers for a spot. Red: the fabric, one more than its place in FABRICS, times 8, plus how strong it is from 0 to 7.
Green: how far the cloth is turned on the sheet, to the left, in 256ths of a full turn. Blue: twice how often the fabric's
square fits across the sheet. Never blend or squeeze this picture: store it as PNG. The game reads it in
game/render/fabric.h, and the review pages in page.js here."""
import os
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from fabrics import FABRICS

NUMBER = {n: k for k, n in enumerate(FABRICS)}


def grains(X, F, uv, piece, ways):
    """Per triangle: how far the cloth is turned on the sheet, and how many metres the sheet is wide there. X: points, F:
    triangles, uv: one per corner (m,3,2), up is up. piece: a number per triangle, ways[number]: the way its threads run, or
    None for up, or along the piece if it is a long one that does not stand."""
    m = len(F)
    _, corner = np.unique(np.round(np.concatenate([F.reshape(-1, 1), uv.reshape(-1, 2) * 1e5], 1)).astype(np.int64), axis=0, return_inverse=True)
    corner = corner.reshape(m, 3)
    n = corner.max() + 1
    a = np.concatenate([corner[:, 0], corner[:, 1]])
    b = np.concatenate([corner[:, 1], corner[:, 2]])
    island = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (n, n)), directed=False)[1][corner[:, 0]]
    k = island.max() + 1
    P = X[F]
    e1, e2, d1, d2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0], uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    fine = np.abs(det) > 1e-12
    det = np.where(fine, det, 1)
    U = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det[:, None]  # metres of cloth for one step to the right on the sheet
    V = (e2 * d1[:, :1] - e1 * d2[:, :1]) / det[:, None]
    size = np.linalg.norm(np.cross(e1, e2), axis=1) / 2 * fine
    flat = np.abs(det) / 2 * fine
    total = lambda v: np.bincount(island, v, k)
    wide = np.sqrt(total(size) / np.maximum(total(flat), 1e-12))
    way = np.tile([0.0, 0, 1], (k, 1))
    for q in range(k):
        t = np.nonzero(island == q)[0]
        given = ways[piece[t[0]]]
        if given is not None:
            way[q] = given
            continue
        c = P[t].mean(1)
        w = size[t] + 1e-12
        c = c - (c * w[:, None]).sum(0) / w.sum()
        val, vec = np.linalg.eigh((c * w[:, None]).T @ c / w.sum())
        if val[2] > 5 * val[1]:
            way[q] = vec[:, 2] * (1 if vec[2, 2] >= 0 else -1)
    w = way[island]
    at = np.stack([total((w * U).sum(1) * size), total((w * V).sum(1) * size)], 1)  # U and V stand square on each other, near enough
    turn = np.arctan2(at[:, 1], at[:, 0]) - np.pi / 2
    return turn[island], wide[island]


def layers(cloth, n):
    """What a painter gave as `cloth`, for n spots: the fabric's number (0 for none) and its strength."""
    number, strong = np.zeros(n, np.float32), np.zeros(n, np.float32)
    for name, mask in ([(cloth, 1.0)] if isinstance(cloth, str) else cloth or []):
        mask = np.broadcast_to(np.asarray(mask, np.float32), (n,))
        over = mask >= 0.5 if name is None else (mask > 0.07) & ((mask >= 0.5) | (number == 0))
        number[over] = 0 if name is None else NUMBER[name] + 1
        strong[over] = 0 if name is None else mask[over]
    return number, strong


def picture(number, strong, turn, wide):
    """All four (h,w) -> (h,w,3) bytes."""
    mm = np.array([1e9] + [f["mm"] for f in FABRICS.values()])
    k = number.astype(int)
    r = np.where(k > 0, k * 8 + np.clip(np.rint(strong * 7), 1, 7), 0)
    g = np.rint(turn / (2 * np.pi) * 256) % 256
    b = np.where(k > 0, np.clip(np.rint(2000 * wide / mm[k]), 1, 255), 0)
    return np.stack([r, g, b], -1).astype(np.uint8)
