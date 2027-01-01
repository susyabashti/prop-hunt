"""The American Sniper: a bearded marksman with his cap on backwards, in desert cloth, a green pullover and a coyote plate carrier."""
NAME = "American Sniper"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
STAND = {
    "pelvis": [(Y, 1.8), (Z, -4)], "spine_01": [(Y, -1.8), (X, -1)], "spine_03": [(Z, 5), (X, 1)], "neck_01": [(X, 2)], "head": [(Z, 5), (Y, -2), (X, 1)],
    "thigh_l": [(Y, 6), (Z, 7)], "thigh_r": [(Y, -5.5), (Z, -6)], "calf_l": [(X, 2)], "calf_r": [(X, 1)], "foot_l": [(Y, -4.5)], "foot_r": [(Y, 4.5)],
    "clavicle_l": [(Y, 1.5)], "clavicle_r": [(Y, -1.5)], "upperarm_l": [(Y, 5), (X, 1)], "upperarm_r": [(Y, -5), (X, -2)],
    "lowerarm_l": [(X, 13)], "lowerarm_r": [(X, 11)]}
CURL = dict(l=25, r=27)  # degrees per finger joint
GROUND = -0.020  # the boots lift the feet by this much
# how he stands around (moves/stand.py)
WAYS = dict(first="r", shifts=(6.2, 12.0), looks=((1.6, 26, 3), (3.4, 34, 1), (6.0, 2, 0), (8.2, -32, 2), (10.2, -22, -5), (12.4, 0, 0)), wide=12, hands=(("r", 4.2), ("l", 8.8)), shrug=7.2, sway=0.7)
# what the left hand does when he is picked (moves/show.py)
PICKED = dict(length=1.7, at=(0.45, 0.60, 0.92, 1.08), wrist=((0.175, -0.050, 0.095), (0.150, -0.075, 0.080), (0.150, -0.075, 0.080), (0.215, -0.040, 0.145)),
              points=((-0.52, 0.84, 0.06),) * 4, across=((-0.50, -0.36, 0.78),) * 4, fingers=(12, 20, 52, 60), thumb=24, nod=((0.2, 1), (0.60, 6), (0.95, 5), (1.25, 0)), face="suspicious")
# what is taken off the finished body (balance.py)
BALANCE = dict(hips=0.012, seat=0.036, thigh=0.018, knee=0.06, crotch=(0.11, 0.02), wrapped=True)
