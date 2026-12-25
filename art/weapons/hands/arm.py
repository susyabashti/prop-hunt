"""Bare forearm and sleeve, in the hand's own axes. The arm runs from the wrist back to the elbow."""
import math

import numpy as np

from hands.gloves import bump, ease, noise
from kit import skin


def ring_shape(z, a):
    """Outline of a forearm at z (negative, millimetres from the wrist) for angles a."""
    s = np.interp(-z, [0, 25, 60, 110, 170, 230, 270, 300], [0, 1, 2, 3, 4, 5, 6, 7])
    wide = np.interp(s, range(8), [23.0, 24.4, 26.4, 31.5, 38.5, 42.0, 41.5, 41.0])
    tall = np.interp(s, range(8), [15.5, 17.0, 19.6, 25.5, 33.0, 36.5, 37.0, 37.5])
    c, q = np.cos(a), np.sin(a)
    e = 2 / 2.25
    x = wide * np.sign(c) * np.abs(c) ** e
    y = tall * np.sign(q) * np.abs(q) ** e
    # muscle on the thumb side near the elbow, tendons at the wrist
    x -= ease(90, 200, -z) * 4.0 * np.clip(-c, 0, 1) ** 2
    y -= 1.4 * (1 - ease(30, 90, -z)) * (bump(a - 4.45, .16) + bump(a - 4.85, .14)) * -1
    return x + 1.1, y - .6 - 3.0 * ease(60, 200, -z)


def forearm(z0=-20.0, z1=-290.0, seg=40):
    """Skin up to the wrist, closed with a round end so a sharply bent wrist never shows a gap."""
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    rings = []
    for t in (4, 22, 42, 62, 78):
        k = math.radians(t)
        x, y = ring_shape(0.0, a)
        rings.append(np.stack([x * math.sin(k) * .95, y * math.sin(k) * .95, np.full(seg, 15 * math.cos(k) - 6)], 1))
    for z in np.concatenate([np.linspace(z0, -70, 9), np.linspace(-85, z1, 12)]):
        x, y = ring_shape(z, a)
        rings.append(np.stack([x, y, np.full(seg, z)], 1))
    return skin(rings, 70, caps=(False, False))


def rolled_sleeve(lip=-68.0, end=-420.0, seg=56, ease_=7.0, roll=46.0):
    """A work shirt sleeve turned up twice. lip is where the turned edge sits."""
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    prof = [(lip - 22, 2.0), (lip - 6, 2.6), (lip - 1.2, 3.4), (lip, 5.0), (lip - 1.0, 6.6), (lip - 4, 7.6), (lip - 12, 8.0), (lip - 24, 8.2), (lip - roll + 6, 8.0), (lip - roll + 1.2, 7.4),
            (lip - roll, 6.2), (lip - roll + 1.0, 5.0), (lip - roll - 1.5, 4.6), (lip - roll - 10, 5.4), (lip - roll - 24, 6.8), (lip - roll - 40, 7.6), (lip - roll - 60, 7.8), (lip - roll - 84, 7.6), (-300, 7.4), (-350, 7.8), (end, 7.4)]
    rings = []
    for i, (z, off) in enumerate(prof):
        x, y = ring_shape(min(z, -20), a)
        n = np.stack([x - 1.1, y + .6], 1); n /= np.linalg.norm(n, axis=1)[:, None]
        q = np.stack([x, y, np.full(seg, z)], 1)
        band = z > lip - roll + .5
        wave = (noise(np.stack([np.cos(a) * 26, np.sin(a) * 26, np.full(seg, z * .35 + (0 if band else 60))], 1), 13) - .5)
        deep = (noise(np.stack([np.cos(a) * 30 + z * .25, np.sin(a) * 30, np.full(seg, z * .55)], 1), 11) - .5)
        amp = (2.4 if band else 7.0 * ease(lip - roll + 2, lip - roll - 22, z)) * (0 if i < 2 else 1)
        o = off + ease_ * .5 * (i > 2) + amp * (wave if band else deep)
        tilt = 3.5 * np.sin(a - .6)  # the turned edge never sits quite square
        q[:, 0] += n[:, 0] * o; q[:, 1] += n[:, 1] * o; q[:, 2] += tilt + (2.2 * wave if band else 0)
        rings.append(q)
    return skin(rings, 62, caps=(False, False))
