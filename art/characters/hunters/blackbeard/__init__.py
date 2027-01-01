"""Blackbeard: a sea captain with a braided beard, burning matches under his hat and more pistols than hands."""
NAME = "Blackbeard"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
HAT_ROW = 26  # the row of the hat that lies on the head
STAND = {
    "pelvis": [(Y, 1.0), (Z, 3)], "spine_01": [(Y, -1.0), (X, -2)], "spine_03": [(Z, -4), (X, -1)], "neck_01": [(X, 2)], "head": [(Z, -5), (Y, 2), (X, 3)],
    "thigh_l": [(Y, 7), (Z, 8)], "thigh_r": [(Y, -7), (Z, -7)], "calf_l": [(X, 1)], "calf_r": [(X, 1)], "foot_l": [(Y, -5)], "foot_r": [(Y, 5)],
    "clavicle_l": [(Y, 2)], "clavicle_r": [(Y, -2)], "upperarm_l": [(Y, 1), (X, -3)], "upperarm_r": [(Y, -2), (X, 4)],
    "lowerarm_l": [(X, 14)], "lowerarm_r": [(X, 10)]}
CURL = dict(l=28, r=24)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
# how he stands around (moves/stand.py)
WAYS = dict(first="l", shifts=(5.0, 10.0), looks=((1.2, -30, 4), (3.2, -8, -4), (5.6, 34, 2), (7.8, 30, -8), (9.6, -12, 2), (11.8, 0, 0)), wide=14, hands=(("l", 3.6), ("r", 8.0)), shrug=6.4, sway=1.1, beside=(10, 24))
# what the left hand does when he is picked (moves/show.py)
PICKED = dict(length=1.6, at=(0.42, 0.58, 0.86, 1.02), wrist=((0.190, -0.030, 0.130), (0.170, -0.045, 0.125), (0.170, -0.045, 0.125), (0.220, -0.030, 0.165)),
              points=((-0.52, 0.84, 0.06),) * 4, across=((-0.50, -0.36, 0.78),) * 4, fingers=(9, 13, 50, 60), thumb=26, nod=((0.2, 2), (0.60, -8), (0.95, -6), (1.25, 2)), face="angry")
# what is taken off the finished body (balance.py)
BALANCE = dict(band=0.10, fall=0.8, wrapped=True, tied=True, held=(0.006, 0.040), hung=((-0.161, 1.043, 0.210, 0.125),), relax=((0.340, 1.315, 0.092, 0.065),))
