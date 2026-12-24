"""How each hand sits on each weapon. Read by grips.py, which presses the palm on and closes the
fingers until they touch.

palm: the way the palm faces. fingers: the way straight fingers would point. at: the socket the
hand rests near, moved by shift (mm). rest: the spot of the hand that goes there, in hand axes.
push: directions to press the hand on until it touches. aim: where the thumb pad lies.
reach: where a fingertip pad goes. on: the parts of the weapon that count.
Axes: +x left of the weapon, +y up, +z towards the muzzle.
"""
TRIGGER = dict(to="trigger", shift=(-2, -6, 7), like=(28, 0, 48, 25))

# finger shapes for a hand that holds nothing
FREE = {
    "open": {"thumb-metacarpal": (6, 4, 10), "index-finger-phalanx-proximal": (14, -4, 0), "index-finger-phalanx-intermediate": (18, 0, 0), "middle-finger-phalanx-proximal": (18, 0, 0),
             "middle-finger-phalanx-intermediate": (22, 0, 0), "ring-finger-phalanx-proximal": (22, 2, 0), "ring-finger-phalanx-intermediate": (26, 0, 0), "pinky-finger-phalanx-proximal": (24, 6, 0),
             "pinky-finger-phalanx-intermediate": (28, 0, 0), "index-finger-phalanx-distal": (10, 0, 0), "middle-finger-phalanx-distal": (12, 0, 0), "ring-finger-phalanx-distal": (14, 0, 0), "pinky-finger-phalanx-distal": (14, 0, 0)},
    "curled": {"thumb-metacarpal": (14, 8, 25), "thumb-phalanx-proximal": (14, 0, 0), "thumb-phalanx-distal": (20, 0, 0), "index-finger-phalanx-proximal": (38, -2, 0), "index-finger-phalanx-intermediate": (52, 0, 0),
               "middle-finger-phalanx-proximal": (46, 0, 0), "middle-finger-phalanx-intermediate": (58, 0, 0), "ring-finger-phalanx-proximal": (52, 0, 0), "ring-finger-phalanx-intermediate": (60, 0, 0),
               "pinky-finger-phalanx-proximal": (54, 4, 0), "pinky-finger-phalanx-intermediate": (60, 0, 0), "index-finger-phalanx-distal": (28, 0, 0), "middle-finger-phalanx-distal": (30, 0, 0),
               "ring-finger-phalanx-distal": (30, 0, 0), "pinky-finger-phalanx-distal": (30, 0, 0)},
}

AK_GRIP = dict(hand="right", at="grip", shift=(-6, 30, -24), rest=(-34, -8, 46), palm=(.85, 0, .5), fingers=(-.5, 0, .86), push=[((1, 0, 0), 25), ((0, 0, 1), 25), ((1, 0, 0), 6)],
               on=["base", "trigger"], aim=dict(to="grip", shift=(20, 28, 34), facing=(-1, .1, 0), like=(10, 10, 60, 10, 20)), reach={"index": TRIGGER})

HOLDS = {
    "ak-47": {
        "support": dict(hand="left", at="support", shift=(16, -10, -34), rest=(0, -20, 84), palm=(-.72, .69, 0), fingers=(-.4, .3, .86), push=[((-.7, .7, 0), 45)], ratio=(1, .5, .8),
                        aim=dict(to="support", shift=(25, 8, 40), facing=(-1, 0, 0))),
        "grip": AK_GRIP,
        "safe": {**AK_GRIP, "reach": {"index": dict(to="trigger", shift=(-20, 26, 46), like=(20, -8, 14, 8))}},
        "magazine": dict(hand="left", at="magazine", shift=(14, -74, 6), rest=(0, -20, 78), palm=(-1, 0, .1), fingers=(-.05, .42, .9), push=[((-1, 0, 0), 40)], on=["magazine"],
                         aim=dict(to="magazine", shift=(9, -34, -34), facing=(-.4, 0, .9))),
        "charge": dict(hand="left", at="charge", shift=(4, 2, 4), rest=(-14, -13, 124), palm=(0, -.45, -.9), fingers=(-1, -.18, 0), push=[((0, 0, -1), 16)], on=["bolt"], limits=dict(index=(20, 50, 40), middle=(20, 52, 40), ring=(26, 58, 44), pinky=(30, 60, 46)),
                       aim=dict(to="charge", shift=(20, 14, -14), facing=(-.2, -.9, .3))),
    },
}
