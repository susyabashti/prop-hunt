"""The Detective: a balaclava, a deerstalker and a pipe. Nobody has ever seen his face, and he likes it that way."""
NAME = "The Detective"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, -1.2), (Z, 4)], "spine_01": [(Y, 1.2), (X, 1)], "spine_03": [(Z, -5), (X, 1)], "neck_01": [(X, 3)], "head": [(Z, -7), (Y, 2), (X, 2)],
    "thigh_l": [(Y, 5), (Z, 5)], "thigh_r": [(Y, -4.5), (Z, -7)], "calf_l": [(X, 2)], "calf_r": [(X, 1)], "foot_l": [(Y, -4)], "foot_r": [(Y, 4)],
    "clavicle_l": [(Y, 2)], "clavicle_r": [(Y, -2)], "upperarm_l": [(Y, 9), (X, -3)], "upperarm_r": [(Y, -9), (X, 4)],
    "lowerarm_l": [(X, 13)], "lowerarm_r": [(X, 9)]}
CURL = dict(l=24, r=26)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
# how they stand around (moves/stand.py)
WAYS = dict(first="l", shifts=(6.2, 12.0), looks=((1.5, -32, 2), (4.2, -36, -8), (6.0, 2, 0), (7.8, 38, 3), (10.4, 24, -11), (12.2, 0, 0)), wide=11, hands=(("l", 5.0), ("r", 9.6)), shrug=8.8, sway=0.9)
# what the left hand does when they are picked (moves/show.py)
PICKED = dict(length=1.7, at=(0.45, 0.60, 0.92, 1.08), wrist=((0.170, -0.060, 0.080), (0.140, -0.085, 0.060), (0.140, -0.085, 0.060), (0.215, -0.040, 0.140)),
              points=((-0.52, 0.84, 0.06),) * 4, across=((-0.50, -0.36, 0.78),) * 4, fingers=(14, 26, 54, 62), thumb=22, nod=((0.2, 1), (0.60, -9), (0.95, -7), (1.25, 1)), face="suspicious")
# what is taken off the finished body (balance.py)
BALANCE = dict(hips=0.018, seat=0.044, thigh=0.022, knee=0.10, crotch=(0.11, 0.02), sleeves=(0.060, 0.55))
