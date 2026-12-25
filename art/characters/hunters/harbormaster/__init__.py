"""The Harbormaster: sixty-three, broad as a door, white beard. Cable-knit jumper, yellow oilskins, knitted hat and rubber boots."""
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, -1.0), (Z, 4)], "spine_01": [(Y, 1.0), (X, -1)], "spine_03": [(Z, -5), (X, 1)], "neck_01": [(X, 2)], "head": [(Z, -4), (X, 1)],
    "thigh_l": [(Y, 6.5), (Z, 6)], "thigh_r": [(Y, -6.0), (Z, -7)], "calf_l": [(X, 1)], "calf_r": [(X, 2)], "foot_l": [(Y, -6)], "foot_r": [(Y, 5.5)],
    "clavicle_l": [(Y, 2)], "clavicle_r": [(Y, -2)], "upperarm_l": [(Y, 4), (X, -3)], "upperarm_r": [(Y, -5), (X, 5)],
    "lowerarm_l": [(X, 12)], "lowerarm_r": [(X, 8)]}
CURL = dict(l=24, r=30)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
HAT_ROW = 2  # the lowest row of the hat
