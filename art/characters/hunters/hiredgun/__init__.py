"""The Hired Gun: a soldier in brown-olive from helmet to belt, with a pack on his back. Nobody knows his face, or who pays him."""
NAME = "The Hired Gun"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, 1.2), (Z, -4)], "spine_01": [(Y, -1.2), (X, 1)], "spine_03": [(Z, 5), (X, 1)], "neck_01": [(X, 2)], "head": [(Z, 5), (X, 1)],
    "thigh_l": [(Y, 5), (Z, 6)], "thigh_r": [(Y, -5.5), (Z, -6)], "calf_l": [(X, 1)], "calf_r": [(X, 2)], "foot_l": [(Y, -4)], "foot_r": [(Y, 4.5)],
    "clavicle_l": [(Y, 1)], "clavicle_r": [(Y, -1)], "upperarm_l": [(Y, 4), (X, 2)], "upperarm_r": [(Y, -4), (X, -2)],
    "lowerarm_l": [(X, 12)], "lowerarm_r": [(X, 15)]}
CURL = dict(l=26, r=24)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
# how they stand around (moves/stand.py)
WAYS = dict(first="r", shifts=(6.8, 12.6), looks=((1.6, 36, 1), (4.4, 30, -6), (6.2, 0, 0), (8.0, -38, 2), (10.6, -20, -4), (12.4, 0, 0)), wide=13, hands=(("r", 5.4), ("l", 10.2)), shrug=9.4, sway=0.8)
# what the left hand does when they are picked (moves/show.py)
PICKED = dict(length=1.7, at=(0.45, 0.60, 0.92, 1.08), wrist=((0.170, -0.060, 0.080), (0.140, -0.085, 0.060), (0.140, -0.085, 0.060), (0.215, -0.040, 0.140)),
              points=((-0.52, 0.84, 0.06),) * 4, across=((-0.50, -0.36, 0.78),) * 4, fingers=(14, 26, 54, 62), thumb=22, nod=((0.2, 1), (0.60, 7), (0.95, 6), (1.25, 0)), face="suspicious")
# what is taken off the finished body (balance.py)
BALANCE = dict(hips=0.012, seat=0.036, thigh=0.018, knee=0.06, crotch=(0.11, 0.02), wrapped=True)
