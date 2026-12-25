"""Nonna: seventy-two, small, sturdy and not to be argued with. House dress, apron, wool shawl, rubber gloves and boots."""
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, -1.0), (Z, -3)], "spine_01": [(Y, 1.0), (X, 2)], "spine_03": [(Z, 4), (X, 3)], "neck_01": [(X, 2)], "head": [(Z, 4), (X, -3)],
    "thigh_l": [(Y, 4.0), (Z, 5)], "thigh_r": [(Y, -4.5), (Z, -4)], "calf_l": [(X, 1.5)], "calf_r": [(X, 1)], "foot_l": [(Y, -4)], "foot_r": [(Y, 4.5)],
    "clavicle_l": [(Y, 2)], "clavicle_r": [(Y, -2)], "upperarm_l": [(Y, 4), (X, -2)], "upperarm_r": [(Y, -6), (X, 5)],
    "lowerarm_l": [(X, 16)], "lowerarm_r": [(X, 9)]}
CURL = dict(l=30, r=24)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
