"""Nonna: seventy-two, small, sturdy and not to be argued with. House dress, apron, wool shawl, rubber gloves and boots."""
NAME = "Nonna"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, -1.0), (Z, -3)], "spine_01": [(Y, 1.0), (X, 2)], "spine_03": [(Z, 4), (X, 3)], "neck_01": [(X, 2)], "head": [(Z, 4), (X, -3)],
    "thigh_l": [(Y, 4.0), (Z, 5)], "thigh_r": [(Y, -4.5), (Z, -4)], "calf_l": [(X, 1.5)], "calf_r": [(X, 1)], "foot_l": [(Y, -4)], "foot_r": [(Y, 4.5)],
    "clavicle_l": [(Y, 2)], "clavicle_r": [(Y, -2)], "upperarm_l": [(Y, 4), (X, -2)], "upperarm_r": [(Y, -6), (X, 5)],
    "lowerarm_l": [(X, 16)], "lowerarm_r": [(X, 9)]}
CURL = dict(l=30, r=24)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
BALANCE = dict(band=0.22, fall=0.8, over=((0.125, 1.239, 0.156), 0.13, 0.010))  # what joints.py and balance.py change
# how they stand around (moves/stand.py)
WAYS = dict(first="l", shifts=(4.8, 10.2), looks=((0.9, -30, -6), (3.0, 26, 4), (5.6, 30, -12), (7.6, -4, 2), (10.6, -36, 0), (12.6, 0, 0)), wide=12, hands=(("l", 3.4), ("r", 7.9)), shrug=11.6, sway=0.8, beside=(12, 35))
# what the left hand does when they are picked (moves/show.py)
PICKED = dict(length=1.9, at=(0.45, 0.62, 0.80, 0.98, 1.16, 1.30), wrist=((0.185, -0.170, 0.235), (0.150, -0.165, 0.245), (0.195, -0.170, 0.235), (0.150, -0.165, 0.245), (0.195, -0.170, 0.235), (0.180, -0.175, 0.235)),
              points=((0.10, 0.97, 0.10), (-0.22, 0.95, 0.12), (0.18, 0.95, 0.10), (-0.22, 0.95, 0.12), (0.18, 0.95, 0.10), (0.05, 0.97, 0.12)), across=((0.70, 0.0, 0.70),) * 6,
              fingers=(4, 68, 72, 72), thumb=30, nod=((0.3, 3), (0.62, -5), (0.98, 0), (1.35, -4)), face="suspicious")
