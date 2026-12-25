"""The Detective's clothes: how each piece is cut and how it falls."""
import numpy as np

import cloth as c
import fingers
import skel
import tailor
import where
from hunters.detective import body as body_
from skinpaint import step

ORDER = [[["shirt"], ["vest"], ["boots", "gloves"]], [["trousers"]]]


def stand():
    H = body_.person()
    return H, skel.relaxed(H)


def shirt(H, B, body, bodies):
    """A blue work shirt with the top button open and the sleeves rolled above the elbow."""
    return tailor.shirt(H, B, body, bodies, sleeve=0.90, opening=(0.075, 0.044), ease=(0.011, 0.020, 0.014), folds=(0.045, 0.060), seed=81, up=0.004)


def vest(H, B, body, bodies):
    """A canvas load vest: closed in front with a zip, square at the waist."""
    n, w = B["neck_01"][1], B["pelvis"][1]
    thick = body_.SIZE["upper arm"] / 200 / np.pi

    def cut(m):
        ax, front = np.abs(m[:, 0]), m[:, 1] < n[1] - 0.005
        v0, top = n[2] - 0.215, n[2] - 0.010
        u = np.clip((m[:, 2] - v0) / (top - v0), 0, 1)
        vneck = front & (ax < 0.006 + 0.082 * u ** 0.75 + 0.022 * step(0.62, 1.0, u)) & (m[:, 2] > v0)
        nape = ~front & (m[:, 2] > n[2] - 0.004) & (ax < 0.108)  # wide enough for the collar of the shirt
        return tailor.armhole(m, B, thick) | vneck | nape | (ax < 0.104) & (m[:, 2] > n[2] + 0.010) | (m[:, 2] < w[2] + 0.062)
    return tailor.vest(H, B, body, bodies, cut, out=0.028, gap=0.0160, bend=0.5, longer=0.012, seed=82)


def boots(H, B, body, bodies):
    return tailor.shoes(H, ease=0.0068, tall=0.215)


def trousers(H, B, body, bodies):
    """Dark work trousers that fall over the boots."""
    return tailor.trousers(H, B, body, bodies, where.load("detective", "boots"), ease=(0.009, 0.023, 0.013), folds=(0.028, 0.055), drop=0.030, slant=0.010, seed=83)


def gloves(H, B, body, bodies):
    return fingers.gloves(H, B)
