"""Measure how a Hunter's hands lie on every weapon: how deep they are in it, how far the finger is from the trigger and how far the wrists bend.

python tools/holds.py build/characters/marshal.glb ../../content/weapons"""
import os
import sys

import bpy  # noqa: F401  Brings mathutils.
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:1] = [os.path.join(HERE, "moves"), HERE]  # Not this folder: it has an arms.py of its own.
import arms
import clasp
import stand
from body import Body, unit
from hands import Hold

model, weapons = sys.argv[1:3]
b = Body(model)
print(f"{os.path.basename(model)[:-4]:14}{'hand':7}{'deepest':>9}{'where':>12}{'on the trigger':>16}{'wrist aiming, ready':>21}{'deepest when calm':>19}")
for gun, kind in arms.KINDS.items():
    path, h = f"{weapons}/carried/{gun}.glb", Hold(f"{weapons}/{gun}.glb")
    g = arms.Weapon(b, h, kind, lambda arms=False: stand.stance(b, arms=arms), path)
    held = [g.aim(), g.ready()] if kind in ("long", "pistol") else []
    v, f = clasp.mesh(path)
    for s in "rl" if held else "r":
        hand = clasp.Hand(b, s)
        solid = clasp.Solid.kept(v, f, np.round(h.hand(s)["middle"][0][0], 3), os.path.join(clasp.HERE, "build", "holds", f"{gun}-{s}.npz"))
        forearms = [P.D["weapon"].T @ unit(P.D["lowerarm_" + s] @ b.offset("lowerarm_" + s, "hand_" + s)) for P in held]
        fit = clasp.Fit(hand, [solid], g.hands[s], h.trigger() if s == "r" and held else None, forearms)
        wrist, D = g.hands[s]
        d = -1000 * fit.distance(hand.shape(fit.D0, wrist))
        off = f"{abs(fit.report(g.hands[s])[2][2]):.1f} mm off" if fit.trigger is not None else ""
        bent = ", ".join(f"{a:.0f}" for a in fit.wrists(D["hand_" + s])[:, 0])
        calm = ""
        if s in g.calm:
            wrist, D = g.calm[s]
            calm = f"{max(-1000 * fit.distance(hand.shape(np.stack([D[n] for n in hand.bones]), wrist)).min(), 0):.1f} mm"
        print(f"{gun:14}{'right' if s == 'r' else 'left':7}{max(d.max(), 0):6.1f} mm{hand.bones[hand.w[d.argmax()].argmax()][:-2]:>12}{off:>16}{bent:>21}{calm:>19}")
