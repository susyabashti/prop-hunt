"""The Tinker: a quick, tall mechanic of about twenty-eight in a cobalt work shirt, a leather apron and lace-up boots."""
NAME = "The Tinker"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, -2.0), (Z, -4)], "spine_01": [(Y, 2.0), (X, -1)], "spine_03": [(Z, 5), (X, -1)], "neck_01": [(X, 2)], "head": [(Z, 6), (Y, 2), (X, -1)],
    "thigh_l": [(Y, 4), (Z, 8)], "thigh_r": [(Y, -4), (Z, -3)], "calf_l": [(X, 3)], "calf_r": [(X, 1)], "foot_l": [(Y, -3)], "foot_r": [(Y, 3)],
    "clavicle_l": [(Y, 3)], "clavicle_r": [(Y, -3)], "upperarm_l": [(Y, 12), (X, 3)], "upperarm_r": [(Y, -10), (X, -3)],
    "lowerarm_l": [(X, 10)], "lowerarm_r": [(X, 16)]}
CURL = dict(l=24, r=20)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
# how they stand around (moves/stand.py)
WAYS = dict(first="l", shifts=(4.0, 8.2), looks=((0.8, 24, 14), (2.4, -28, 6), (4.6, -36, -10), (6.7, 10, 0), (8.9, 40, 3), (11.7, 0, -1)), wide=10, hands=(("r", 2.6), ("l", 6.6), ("r", 10.8)), shrug=5.4, sway=1.25)
# what the left hand does when they are picked (moves/show.py)
PICKED = dict(length=1.8, at=(0.44, 0.60, 0.78, 0.96, 1.14), wrist=((0.235, -0.125, 0.165), (0.215, -0.120, 0.170), (0.265, -0.125, 0.160), (0.215, -0.120, 0.170), (0.255, -0.130, 0.165)),
              points=((0.06, 0.98, 0.10), (-0.24, 0.96, 0.10), (0.26, 0.95, 0.10), (-0.24, 0.96, 0.10), (0.16, 0.97, 0.12)), across=((0.93, 0.0, 0.36),) * 5,
              fingers=(5, 6, 8, 11), thumb=8, nod=((0.3, 0), (0.60, -4), (0.90, 3), (1.35, -2)), face="happy")
# what is taken off the finished body (balance.py)
BALANCE = dict(seat=0.020, thigh=0.016, knee=0.18, sleeves=(0.052, 0.65), underarm=14, front=(
    (0.80, 0.150, 0.0), (0.98, 0.155, 0.040), (1.04, 0.165, 0.048), (1.16, 0.183, 0.050), (1.24, 0.186, 0.075), (1.32, 0.190, 0.100), (1.36, 0.180, 0.115),
    (1.42, 0.165, 0.115), (1.46, 0.140, 0.100), (1.50, 0.130, 0.0)))
