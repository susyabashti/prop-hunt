"""The Harbormaster: sixty-three, broad as a door, white beard. Cable-knit jumper, yellow oilskins, knitted hat and rubber boots."""
NAME = "The Harbormaster"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, -1.0), (Z, 4)], "spine_01": [(Y, 1.0), (X, -1)], "spine_03": [(Z, -5), (X, 1)], "neck_01": [(X, 2)], "head": [(Z, -4), (X, 1)],
    "thigh_l": [(Y, 6.5), (Z, 6)], "thigh_r": [(Y, -6.0), (Z, -7)], "calf_l": [(X, 1)], "calf_r": [(X, 2)], "foot_l": [(Y, -6)], "foot_r": [(Y, 5.5)],
    "clavicle_l": [(Y, 2)], "clavicle_r": [(Y, -2)], "upperarm_l": [(Y, 4), (X, -3)], "upperarm_r": [(Y, -5), (X, 5)],
    "lowerarm_l": [(X, 12)], "lowerarm_r": [(X, 8)]}
CURL = dict(l=24, r=30)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
HAT_ROW = 2  # the lowest row of the hat
# how they stand around (moves/stand.py)
WAYS = dict(first="r", shifts=(6.4, 12.2), looks=((1.8, -34, 5), (5.0, -8, 0), (7.4, 38, 6), (10.8, 0, -4)), wide=13, hands=(("l", 5.2), ("r", 10.0)), shrug=9.2, sway=0.85)
# what the left hand does when they are picked (moves/show.py)
PICKED = dict(length=1.8, at=(0.48, 0.62, 1.00, 1.14), wrist=((0.220, -0.060, 0.120), (0.196, -0.066, 0.108), (0.196, -0.066, 0.108), (0.235, -0.060, 0.170)),
              points=((-0.62, 0.76, 0.04),) * 4, across=((-0.20, -0.22, 0.95),) * 4, fingers=(4, 4, 5, 6), thumb=8, nod=((0.35, 4), (0.62, 3), (1.05, 3), (1.35, -6)), face="happy")
# what is taken off the finished body (balance.py)
BALANCE = dict(hips=0.015, seat=0.036, thigh=0.016, knee=0.04, sleeves=(0.062, 0.6), gusset=10, underarm=14, wrapped=True,
               relax=((0.41, 1.22, 0.19, 0.035), (0.20, 1.35, -0.02, 0.05), (0.17, 1.25, 0.03, 0.05), (0.436, 1.17, 0.155, 0.045)))
