"""The Gatecrasher: a big man in a loud shirt and a hand-painted mask who was not on the guest list."""
NAME = "The Gatecrasher"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, 1.0), (Z, -3)], "spine_01": [(Y, -1.0), (X, -1)], "spine_03": [(Z, 4), (X, -1)], "neck_01": [(X, 3)], "head": [(Z, 6), (Y, -4), (X, 3)],
    "thigh_l": [(Y, 5), (Z, 7)], "thigh_r": [(Y, -6), (Z, -5)], "calf_l": [(X, 1)], "calf_r": [(X, 1)], "foot_l": [(Y, -4)], "foot_r": [(Y, 5)],
    "clavicle_l": [(Y, 2)], "clavicle_r": [(Y, -2)], "upperarm_l": [(Y, 7), (X, 3)], "upperarm_r": [(Y, -8), (X, -4)],
    "lowerarm_l": [(X, 10)], "lowerarm_r": [(X, 14)]}
CURL = dict(l=26, r=22)  # degrees per finger joint
GROUND = -0.020  # the shoes lift the feet by this much
# how they stand around (moves/stand.py)
WAYS = dict(first="r", shifts=(4.8, 9.6), looks=((1.0, 30, 6), (2.8, 6, -4), (5.2, -36, 4), (7.4, -30, -9), (9.0, 14, 2), (11.4, 0, 0)), wide=12, hands=(("l", 3.4), ("r", 7.8)), shrug=6.2, sway=1.1)
# what the left hand does when they are picked (moves/show.py)
PICKED = dict(length=1.6, at=(0.42, 0.58, 0.86, 1.02), wrist=((0.190, -0.030, 0.130), (0.170, -0.045, 0.125), (0.170, -0.045, 0.125), (0.220, -0.030, 0.165)),
              points=((-0.52, 0.84, 0.06),) * 4, across=((-0.50, -0.36, 0.78),) * 4, fingers=(9, 13, 50, 60), thumb=26, nod=((0.2, 2), (0.60, -8), (0.95, -6), (1.25, 2)), face="suspicious")
# what is taken off the finished body (balance.py)
BALANCE = dict(hips=0.015, seat=0.046, thigh=0.026, knee=0.10, crotch=(0.11, 0.02), sleeves=(0.054, 0.35))
