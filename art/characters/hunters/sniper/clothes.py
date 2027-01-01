"""The American Sniper's clothes: how each piece is cut and how it falls."""
import numpy as np

import cloth as c
import field
import fit
import skel
import tailor
import uniform
import where
from hunters.sniper import body as body_

ORDER = [[["shirt"], ["boots", "gloves"]], [["trousers"]]]
OPEN = (0.060, 0.046)  # how far the zip is down below the base of the neck, and half the width of the opening there


TALL = 0.275  # the boots: most of the shaft shows below the trousers


def stand():
    H = body_.person()
    return H, skel.relaxed(H)


def waist(B):
    """Where the belt sits."""
    return B["pelvis"][1][2] + 0.042


def shirt(H, B, body, bodies):
    """A pullover with a short zip, which is down, and roomy sleeves of field cloth. The collar is sewn on in sheets.py."""
    q = uniform.combat_shirt(H, B, body, bodies, high=0.016, room=0.006, arms=0.017, folds=(0.034, 0.105), lived=0.034, seed=101)
    neck, (deep, wide) = B["neck_01"][1], OPEN
    x, F = q["x"], q["F"]
    m = x[F].mean(1)
    v0 = neck[2] - deep
    cut = (m[:, 1] < neck[1]) & (m[:, 2] > v0) & (np.abs(m[:, 0]) < 0.003 + wide * np.clip((m[:, 2] - v0) / deep, 0, 1.5) ** 0.85)
    x, F, rest, W, arm, cuff = c.compact(x, tailor.sound(F[~cut], len(x)), q["rest"], q["W"], q["arm"], q["cuff"])
    return dict(x=tailor.trimmed(x, F, 30), F=F, W=W, rest=rest, arm=arm, cuff=cuff)


def boots(H, B, body, bodies):
    return field.boots(H, tall=TALL, ease=0.0090)


def trousers(H, B, body, bodies):
    return field.bloused(H, B, body, bodies, where.load("sniper", "boots"), waist(B), seed=103, roomy=1.45, blouse=0.16)


def gloves(H, B, body, bodies):
    return fit.gloves(H, B, thick=0.0024, loose=0.0013, start=0.88, full=(1.02, 0.92))
