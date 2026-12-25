"""The Tinker: a quick, tall mechanic of about twenty-eight in a cobalt work shirt, a leather apron and lace-up boots."""
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, -2.0), (Z, -4)], "spine_01": [(Y, 2.0), (X, -1)], "spine_03": [(Z, 5), (X, -1)], "neck_01": [(X, 2)], "head": [(Z, 6), (Y, 2), (X, -1)],
    "thigh_l": [(Y, 4), (Z, 8)], "thigh_r": [(Y, -4), (Z, -3)], "calf_l": [(X, 3)], "calf_r": [(X, 1)], "foot_l": [(Y, -3)], "foot_r": [(Y, 3)],
    "clavicle_l": [(Y, 3)], "clavicle_r": [(Y, -3)], "upperarm_l": [(Y, 12), (X, 3)], "upperarm_r": [(Y, -10), (X, -3)],
    "lowerarm_l": [(X, 10)], "lowerarm_r": [(X, 16)]}
CURL = dict(l=24, r=20)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
