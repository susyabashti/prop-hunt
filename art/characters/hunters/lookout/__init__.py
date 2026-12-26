"""The Lookout: forty-four, sees everything a mile away and nothing up close. Headband, padded vest, tank top, binoculars and field trousers."""
NAME = "The Lookout"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, -1.5), (Z, -3)], "spine_01": [(Y, 1.5), (X, 1)], "spine_03": [(Z, 4), (X, 1)], "neck_01": [(X, 2)], "head": [(Z, 5), (X, 0)],
    "thigh_l": [(Y, 5.5), (Z, 7)], "thigh_r": [(Y, -6), (Z, -4)], "calf_l": [(X, 2)], "calf_r": [(X, 1)], "foot_l": [(Y, -5)], "foot_r": [(Y, 5)],
    "clavicle_l": [(Y, 3)], "clavicle_r": [(Y, -3)], "upperarm_l": [(Y, 11), (X, 4)], "upperarm_r": [(Y, -12), (X, -4)],
    "lowerarm_l": [(X, 8)], "lowerarm_r": [(X, 13)]}
CURL = dict(l=28, r=24)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
# how he stands around (moves/stand.py)
WAYS = dict(first="r", shifts=(4.6, 9.4), looks=((0.9, 42, 3), (2.6, 30, 6), (4.4, -36, 2), (6.4, -44, 5), (8.6, 6, -6), (10.8, 28, 2), (12.6, 0, 0)), wide=12, hands=(("l", 3.2), ("r", 7.6)), shrug=10.6, sway=1.05)
# what the left hand does when they are picked (moves/show.py)
PICKED = dict(length=1.7, at=(0.45, 0.60, 0.95, 1.10), wrist=((0.205, -0.045, 0.125), (0.185, -0.055, 0.122), (0.185, -0.055, 0.122), (0.225, -0.040, 0.160)),
              points=((-0.52, 0.84, 0.06),) * 4, across=((-0.50, -0.36, 0.78),) * 4, fingers=(9, 13, 20, 26), thumb=20, nod=((0.2, 2), (0.62, -4), (0.95, -4), (1.25, 3)), face="suspicious")
# what is taken off the finished body (balance.py)
BALANCE = dict(hips=0.018, seat=0.042, thigh=0.022, knee=0.08, crotch=(0.11, 0.02))
