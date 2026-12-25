"""The Marshal: a weathered lawman of about fifty in a felt hat, leather vest, jeans and boots."""
NAME = "The Marshal"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, 1.5), (Z, 3)], "spine_01": [(Y, -1.5), (X, 1)], "spine_03": [(Z, -4), (X, 1)], "neck_01": [(X, 2)], "head": [(Z, -5), (X, 1)],
    "thigh_l": [(Y, 5.5), (Z, 4)], "thigh_r": [(Y, -5.5), (Z, -6)], "calf_l": [(X, 1)], "calf_r": [(X, 2)], "foot_l": [(Y, -5)], "foot_r": [(Y, 5)],
    "clavicle_l": [(Y, 3)], "clavicle_r": [(Y, -3)], "upperarm_l": [(Y, 11), (X, -4)], "upperarm_r": [(Y, -13), (X, 6)],
    "lowerarm_l": [(X, 14)], "lowerarm_r": [(X, 6)]}
CURL = dict(l=22, r=28)  # degrees per finger joint
GROUND = -0.022  # the boots lift the feet by this much
HAT_ROW = 26  # where the crown meets the brim
# how they stand around (moves/stand.py)
WAYS = dict(first="r", shifts=(5.6, 11.4), looks=((1.3, 34, 1), (3.9, 4, -2), (6.9, -40, 2), (9.6, -14, -8), (11.0, 2, 0)), wide=11, hands=(("r", 4.6), ("l", 9.0)), shrug=8.4, sway=1.0)
# what the left hand does when they are picked (moves/show.py)
PICKED = dict(length=1.7, at=(0.45, 0.60, 0.95, 1.10), wrist=((0.205, -0.045, 0.125), (0.185, -0.055, 0.122), (0.185, -0.055, 0.122), (0.225, -0.040, 0.160)),
              points=((-0.52, 0.84, 0.06),) * 4, across=((-0.50, -0.36, 0.78),) * 4, fingers=(9, 13, 58, 64), thumb=26, nod=((0.2, 2), (0.62, -13), (0.95, -12), (1.25, 2)), face="happy")
# what is taken off the finished body (balance.py)
BALANCE = dict(hips=0.018, seat=0.045, thigh=0.024, knee=0.16, crotch=(0.09, 0.045), sleeves=(0.058, 0.55))
