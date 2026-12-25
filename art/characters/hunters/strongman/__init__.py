"""The Strongman: thirty-eight, left the circus because nothing there was heavy enough. Bare chest, knitted cap, cargo strap, lifting belt, work trousers and boots."""
NAME = "The Strongman"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, 1.0), (Z, 2)], "spine_01": [(Y, -1.0), (X, -1)], "spine_03": [(Z, -3), (X, -1)], "neck_01": [(X, 3)], "head": [(Z, -4), (X, 1)],
    "thigh_l": [(Y, 7.5), (Z, 6)], "thigh_r": [(Y, -7.5), (Z, -7)], "calf_l": [(X, 1)], "calf_r": [(X, 1)], "foot_l": [(Y, -7)], "foot_r": [(Y, 7)],
    "clavicle_l": [(Y, 2)], "clavicle_r": [(Y, -2)], "upperarm_l": [(Y, 11), (X, -4)], "upperarm_r": [(Y, -12), (X, 3)],
    "lowerarm_l": [(X, 12)], "lowerarm_r": [(X, 9)]}
CURL = dict(l=30, r=32)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
HAT_ROW = 2  # the lowest row of the cap
# how he stands around (moves/stand.py)
WAYS = dict(first="l", shifts=(6.8, 12.4), looks=((1.6, -30, 2), (4.4, -6, 0), (6.6, 36, 4), (9.4, 10, -7), (11.6, 0, 0)), wide=14, hands=(("r", 3.8), ("l", 9.6)), shrug=8.0, sway=0.8)
# what the left hand does when they are picked (moves/show.py)
PICKED = dict(length=1.8, at=(0.48, 0.62, 1.00, 1.14), wrist=((0.245, -0.030, 0.050), (0.222, -0.034, 0.030), (0.222, -0.034, 0.030), (0.260, -0.010, 0.120)),
              points=((-0.52, 0.84, 0.06),) * 4, across=((-0.50, -0.36, 0.78),) * 4, fingers=(9, 13, 58, 64), thumb=26, nod=((0.2, 2), (0.62, -9), (0.95, -8), (1.25, 1)), face="happy")
# what is taken off the finished body (balance.py)
BALANCE = dict(hips=0.020, seat=0.042, thigh=0.022, knee=0.05, crotch=(0.11, 0.02))
