"""Old Crow: an old one-eyed rider in a long wool overcoat, with a crow's feather in his hat band."""
NAME = "Old Crow"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, -1.2), (Z, -3)], "spine_01": [(Y, 1.2), (X, 0)], "spine_03": [(Z, 4), (X, 2)], "neck_01": [(X, 1)], "head": [(Z, 6), (Y, -2), (X, 1)],
    "thigh_l": [(Y, 6), (Z, 7)], "thigh_r": [(Y, -6), (Z, -7)], "calf_l": [(X, 2)], "calf_r": [(X, 1)], "foot_l": [(Y, -5)], "foot_r": [(Y, 5)],
    "clavicle_l": [(Y, 3)], "clavicle_r": [(Y, -3)], "upperarm_l": [(Y, 2), (X, 3)], "upperarm_r": [(Y, -2), (X, -2)],
    "lowerarm_l": [(X, 10)], "lowerarm_r": [(X, 13)]}
CURL = dict(l=24, r=27)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
HAT_ROW = 26  # where the crown meets the brim
# how he stands around (moves/stand.py): slow, and his head turns further to the side on which he sees nothing
WAYS = dict(first="l", shifts=(6.2, 11.6), looks=((1.4, -38, 2), (4.0, -30, -5), (6.4, 20, 2), (8.8, 12, -7), (10.6, -6, 2), (12.0, 0, 0)), wide=12, hands=(("r", 4.2), ("l", 9.2)), shrug=7.6, sway=1.0, beside=(10, 24))
# what the left hand does when he is picked (moves/show.py)
PICKED = dict(length=1.7, at=(0.45, 0.62, 0.95, 1.12), wrist=((0.205, -0.045, 0.125), (0.185, -0.055, 0.122), (0.185, -0.055, 0.122), (0.225, -0.040, 0.160)),
              points=((-0.52, 0.84, 0.06),) * 4, across=((-0.50, -0.36, 0.78),) * 4, fingers=(9, 13, 56, 62), thumb=26, nod=((0.2, 2), (0.62, -12), (0.98, -10), (1.3, 2)), face="suspicious")
# what is taken off the finished body (balance.py)
BALANCE = dict(band=0.10, fall=0.8, wrapped=True, tied=True, underarm=14, hard=0.050, sewn=0.030, stiff=0.230)
