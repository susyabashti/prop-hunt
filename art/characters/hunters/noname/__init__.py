"""No Name: a drifter of about fifty. A wool poncho thrown over one shoulder, a fleece-lined vest and a hat with a flat top."""
NAME = "No Name"
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
HAT_ROW = 26  # the row of the hat that lies on the head
STAND = {
    "pelvis": [(Y, 1.5), (Z, 4)], "spine_01": [(Y, -1.5), (X, 1)], "spine_03": [(Z, -5), (X, 1)], "neck_01": [(X, 2)], "head": [(Z, -5), (Y, 1), (X, 3)],
    "thigh_l": [(Y, 6), (Z, 6)], "thigh_r": [(Y, -5), (Z, -6)], "calf_l": [(X, 2)], "calf_r": [(X, 1)], "foot_l": [(Y, -5)], "foot_r": [(Y, 4)],
    "clavicle_l": [(Y, 3)], "clavicle_r": [(Y, -3)], "upperarm_l": [(Y, 11), (X, -3)], "upperarm_r": [(Y, -4), (X, 4)],
    "lowerarm_l": [(X, 12)], "lowerarm_r": [(X, 8)]}
CURL = dict(l=24, r=26)  # degrees per finger joint
GROUND = -0.022  # the boots lift the feet by this much
# how he stands around (moves/stand.py)
WAYS = dict(first="r", shifts=(5.8, 11.0), looks=((1.6, -28, 2), (4.4, -6, -2), (7.0, 36, 1), (9.4, 30, -3), (11.6, 0, 0)), wide=12, hands=(("l", 4.0), ("r", 9.2)), shrug=7.6, sway=0.8)
# what the left hand does when he is picked (moves/show.py)
PICKED = dict(length=1.7, at=(0.45, 0.60, 0.95, 1.10), wrist=((0.205, -0.045, 0.125), (0.185, -0.055, 0.122), (0.185, -0.055, 0.122), (0.225, -0.040, 0.160)),
              points=((-0.52, 0.84, 0.06),) * 4, across=((-0.50, -0.36, 0.78),) * 4, fingers=(9, 13, 58, 64), thumb=26, nod=((0.2, 2), (0.62, -9), (0.95, -8), (1.25, 2)), face="suspicious")
# what is taken off the finished body (balance.py)
BALANCE = dict(hips=0.012, seat=0.030, thigh=0.014, knee=0.05, crotch=(0.09, 0.035), wrapped=True, fringe=9)


def _hip(p):
    """Where his poncho hangs over his right hip: there the arm presses it against vest and belt. p = points, z up, looking along +y at him."""
    from skinpaint import step
    return step(0.02, -0.03, p[:, 0]) * step(-0.27, -0.22, p[:, 0]) * step(-0.03, -0.07, p[:, 1]) * step(1.40, 1.32, p[:, 2])


def _hem(p):
    """The lower edge of the part folded round his shoulders, in front: the poncho below must not come out over it."""
    from skinpaint import step
    return step(1.60, 1.57, p[:, 2]) * step(0.02, -0.03, p[:, 1])


SETTLE = (dict(pick=lambda low, high: low[2] < 0.9 and high[0] - low[0] > 0.5, at=_hip, gap=0.007, arms=0.35),
          dict(pick=lambda low, high: low[2] > 1.4 and high[0] - low[0] > 0.5, at=_hem, gap=0.004, arms=2, under=lambda low, high: low[2] < 0.9 and high[0] - low[0] > 0.5))
# vest and fleece on his right side, always under the poncho, and the fleece round his neck, under what is folded over it
UNSEEN = (dict(pick=lambda low, high: low[2] > 1.05 and high[2] > 1.45 and high[0] < 0.25 and low[0] < -0.19 and low[2] < 1.35, at=lambda p: p[:, 0] < -0.125),
          dict(pick=lambda low, high: 1.2 < low[2] < 1.4 and high[2] > 1.58 and -0.13 < low[0] and high[0] < 0.13, at=lambda p: p[:, 2] > 1.535))
# In a slide he sits on his trousers, as low as the Marshal. Measured with the poncho, whose edge hangs far below the hip, he would float 15 cm above the ground.
SITS = 0.0
