"""Measure how a Hunter's hands lie on every weapon: how deep they are in it, how far the finger is from the trigger, how far the wrists bend, and how much
more or less one finger bends at a joint than the one beside it, in degrees. More than 30 looks like a deformed finger. Last, how far the thumb points away from
the hand: more than about 45 and it stands up in the air.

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
from body import Body
from hands import Hold

model, weapons = sys.argv[1:3]
b = Body(model)
print(f"{os.path.basename(model)[:-4]:14}{'hand':7}{'deepest':>9}{'where':>12}{'on the trigger':>16}{'wrist aiming, ready':>21}{'calm in a match, in a menu':>28}{'fingers':>9}{'thumb':>7}")
for gun, kind in arms.KINDS.items():
    path, h = f"{weapons}/carried/{gun}.glb", Hold(f"{weapons}/{gun}.glb")
    g = arms.Weapon(b, h, kind, lambda arms=False: stand.stance(b, arms=arms), path)
    held = [g.aim(), g.ready()] if kind in ("long", "pistol") else []
    solid = clasp.Solid.kept(*clasp.mesh(path), os.path.join(clasp.HERE, "build", "holds", f"{gun}.npz"))
    for s in "rl" if held else "r":
        hand = clasp.Hand(b, s)
        forearms = g.forearms(held)[s]

        def depth(hold):
            """How deep each point of the hand is in the weapon, in millimetres."""
            wrist, D = hold
            return -1000 * solid(hand.shape(np.stack([D[n] for n in hand.bones]), wrist))
        fit = clasp.Fit(hand, [], g.hands[s], h.trigger() if s == "r" and held else None, forearms)
        d = depth(g.hands[s])
        off = ""
        if fit.trigger is not None:
            p = hand.shape(fit.D0, g.hands[s][0])
            off = f"{abs(p[hand.pad].mean(0)[2] - fit.trigger[2]) * 1000:.1f} mm off"
        bent = ", ".join(f"{a:.0f}" for a in fit.wrists(g.hands[s][1]["hand_" + s])[:, 0])
        calm = ", ".join(f"{max(depth(q[s]).max(), 0):.1f}" for q in (g.calm, getattr(g, "over", {})) if s in q)
        all_ = [q[s][1] for q in (g.hands, g.calm, getattr(g, "over", {})) if s in q]
        thumb = max(np.degrees(np.arccos((D["thumb_03_" + s] @ hand.nail) @ (D["hand_" + s] @ hand.along))) for D in all_)
        apart = max(np.abs(np.diff(hand.bends(np.stack([D[n] for n in hand.bones]))[s == "r":], axis=0)).max() for D in all_)
        print(f"{gun:14}{'right' if s == 'r' else 'left':7}{max(d.max(), 0):6.1f} mm{hand.bones[hand.w[d.argmax()].argmax()][:-2]:>12}{off:>16}{bent:>21}{calm:>28}{apart:>9.0f}{thumb:>7.0f}")
