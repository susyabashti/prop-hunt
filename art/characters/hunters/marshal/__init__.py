"""The Marshal: a weathered lawman of about fifty in a felt hat, leather vest, jeans and boots."""
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, 1.5), (Z, 3)], "spine_01": [(Y, -1.5), (X, 1)], "spine_03": [(Z, -4), (X, 1)], "neck_01": [(X, 2)], "head": [(Z, -5), (X, 1)],
    "thigh_l": [(Y, 5.5), (Z, 4)], "thigh_r": [(Y, -5.5), (Z, -6)], "calf_l": [(X, 1)], "calf_r": [(X, 2)], "foot_l": [(Y, -5)], "foot_r": [(Y, 5)],
    "clavicle_l": [(Y, 3)], "clavicle_r": [(Y, -3)], "upperarm_l": [(Y, 11), (X, -4)], "upperarm_r": [(Y, -13), (X, 6)],
    "lowerarm_l": [(X, 14)], "lowerarm_r": [(X, 6)]}
CURL = dict(l=22, r=28)  # degrees per finger joint
GROUND = -0.022  # the boots lift the feet by this much
HAT_ROW = 26  # where the crown meets the brim
