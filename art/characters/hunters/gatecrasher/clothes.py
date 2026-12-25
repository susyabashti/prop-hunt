"""The Gatecrasher's clothes: how each piece is cut and how it falls."""
import numpy as np

import cloth as c
import fit
import skel
import tailor
import where
from hunters.gatecrasher import body as body_

ORDER = [[["shirt"], ["vest"], ["shoes", "gloves"]], [["trousers"]]]


def stand():
    H = body_.person()
    return H, skel.relaxed(H)


def shirt(H, B, body, bodies):
    """A loose holiday shirt, open at the neck, with sleeves turned up to the elbow."""
    return tailor.shirt(H, B, body, bodies, sleeve=0.97, opening=(0.100, 0.060), ease=(0.011, 0.023, 0.016), folds=(0.045, 0.070), seed=61, up=0.002)


def vest(H, B, body, bodies):
    """A waistcoat with leather sides."""
    n, w = B["neck_01"][1], B["pelvis"][1]
    thick = body_.SIZE["upper arm"] / 200 / np.pi

    def cut(m):
        ax, front = np.abs(m[:, 0]), m[:, 1] < n[1] - 0.005
        v0, top = w[2] + 0.268, n[2] - 0.010
        vneck = front & (ax < 0.010 + 0.092 * np.clip((m[:, 2] - v0) / (top - v0), 0, 1) ** 0.90) & (m[:, 2] > v0)
        nape = ~front & (m[:, 2] > n[2] + 0.000) & (ax < 0.080)
        hem = np.where(front, w[2] + 0.030 - 0.030 * np.exp(-((ax - 0.050) / 0.035) ** 2) + 0.03 * np.exp(-(ax / 0.016) ** 2), w[2] + 0.030)
        return tailor.armhole(m, B, thick) | vneck | nape | (ax < 0.078) & (m[:, 2] > n[2] + 0.010) | (m[:, 2] < hem)
    return tailor.vest(H, B, body, bodies, cut, seed=62)


def shoes(H, B, body, bodies):
    return tailor.shoes(H)


def trousers(H, B, body, bodies):
    """Pale summer trousers with a crease."""
    return tailor.trousers(H, B, body, bodies, where.load("gatecrasher", "shoes"), seed=63)


def gloves(H, B, body, bodies):
    """Thin leather gloves with a strap at the wrist."""
    return fit.gloves(H, B, thick=0.0019, loose=0.0016, start=0.80, full=(1.0, 0.86))
