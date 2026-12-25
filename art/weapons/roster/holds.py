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

SUPPORT = dict(hand="left", at="support", shift=(16, -10, -34), rest=(0, -20, 84), palm=(-.72, .69, 0), fingers=(-.4, .3, .86), push=[((-.7, .7, 0), 45)], ratio=(1, .5, .8),
               aim=dict(to="support", shift=(25, 8, 40), facing=(-1, 0, 0)))
SAFE = dict(to="trigger", shift=(-20, 26, 46), like=(20, -8, 14, 8))
# four fingers hooked over the front of a handle, palm to the rear
HOOK = dict(hand="left", at="charge", shift=(4, 2, 4), rest=(-14, -13, 124), palm=(0, -.45, -.9), fingers=(-1, -.18, 0), push=[((0, 0, -1), 16)],
            limits=dict(index=(20, 50, 40), middle=(20, 52, 40), ring=(26, 58, 44), pinky=(30, 60, 46)), aim=dict(to="charge", shift=(20, 14, -14), facing=(-.2, -.9, .3)))
M4_GRIP = {**AK_GRIP, "shift": (-6, 34, -24)}
MP5_GRIP = {**AK_GRIP, "shift": (-6, 40, -20)}
PUMP_GRIP = {**AK_GRIP, "shift": (-12, 18, -16), "palm": (.75, .45, .48), "fingers": (-.5, -.05, .86), "push": [((1, 0, 0), 25), ((0, .3, 1), 25), ((1, 0, 0), 6)]}
PISTOL_GRIP = {**AK_GRIP, "shift": (-6, 36, -22), "reach": {"index": {**TRIGGER, "shift": (-2, -4, 7)}}}
CLAW = dict(hand="right", at="ring", rest=(-24, -30, 106), palm=(0, -.61, .79), fingers=(.88, -.38, -.29), push=[], fixed=dict(index=(55, 45, 25)), aim=dict(to="ring", shift=(20, -4, 14), facing=(-.6, .3, -.6)))
# the ring hangs on a straight index finger, clear of the fist, so the knife can whirl
SPIN = dict(hand="right", at="ring", rest=(-23, -9, 127), palm=(0, -.61, .79), fingers=(1, 0, 0), push=[], fixed=dict(index=(4, 10, 8), middle=(70, 92, 50), ring=(74, 92, 50), pinky=(76, 90, 50)), aim=dict(to="ring", shift=(-19, -17, 36), facing=(0, .61, -.79)))
FLAT = dict(index=(8, 10, 8), middle=(10, 12, 8), ring=(12, 14, 10), pinky=(14, 16, 12))  # an open hand, for a slap

HOLDS = {
    "mp5": {
        "support": {**SUPPORT, "shift": (18, -14, -44), "palm": (-.8, .6, 0), "push": [((-.8, .6, 0), 45)]},
        "grip": MP5_GRIP,
        "safe": {**MP5_GRIP, "reach": {"index": SAFE}},
        "magazine": dict(hand="left", at="magazine", shift=(12, -78, 14), rest=(0, -20, 78), palm=(-1, 0, .1), fingers=(-.05, .30, .95), push=[((-1, 0, 0), 40)], on=["magazine"],
                         aim=dict(to="magazine", shift=(7, -40, -20), facing=(-.4, 0, .9))),
        "charge": dict(hand="left", at="charge", shift=(10, 0, 4), rest=(-14, -13, 124), palm=(-.25, -.1, -.95), fingers=(-.55, .83, .05), push=[((0, 0, -1), 20)], on=["charge"],
                       limits=dict(index=(20, 50, 40), middle=(20, 52, 40), ring=(40, 70, 44), pinky=(50, 76, 46)), aim=dict(to="charge", shift=(12, -6, -14), facing=(-.4, .2, .9))),
        "slap": dict(hand="left", at="charge", shift=(8, 6, 0), rest=(-4, -18, 72), palm=(-.35, -.93, 0), fingers=(-.55, .2, .81), push=[((-.3, -.95, 0), 40)], on=["charge", "base"],
                     fixed=FLAT, aim=dict(to="charge", shift=(30, 20, -40), facing=(-.4, -.9, 0))),
    },
    "remington-870": {
        "support": dict(hand="left", at="pump", shift=(20, -14, -16), rest=(0, -20, 72), palm=(-.55, .83, 0), fingers=(-.52, -.30, .78), push=[((-.6, .8, 0), 45)], ratio=(1, .8, .8), on=["pump"],
                        aim=dict(to="pump", shift=(26, 8, 44), facing=(-1, 0, 0))),
        "grip": PUMP_GRIP,
        "safe": {**PUMP_GRIP, "reach": {"index": {**SAFE, "shift": (-20, 34, 40)}}},
        "load": dict(hand="left", at="shell", shift=(0, 0, -4), rest=(-10, -29, 126), palm=(-.25, .96, .1), fingers=(-.42, -.18, .89), push=[], on=["shell"],
                     fixed=dict(index=(10, 24, 16), middle=(14, 26, 18), ring=(34, 44, 24), pinky=(46, 50, 28)), aim=dict(to="shell", shift=(5, 9, -24), facing=(-.3, -.95, .1))),
    },
    "desert-eagle": {
        "support": dict(hand="left", at="support", shift=(30, 4, 6), rest=(-6, -20, 70), palm=(-.86, .12, -.5), fingers=(-.42, -.30, .86), push=[],  # wrapped over the right hand
                        fixed=dict(index=(44, 62, 30), middle=(48, 64, 32), ring=(50, 64, 32), pinky=(52, 62, 32)), aim=dict(to="trigger", shift=(20, 20, -6), facing=(-1, 0, 0))),
        "grip": PISTOL_GRIP,
        "safe": {**PISTOL_GRIP, "reach": {"index": {**SAFE, "shift": (-19, 20, 22), "like": (12, -16, 24, 14)}}},
        "magazine": dict(hand="left", at="magazine", shift=(16, 4, 8), rest=(0, -20, 72), palm=(-.6, .75, -.28), fingers=(-.15, .25, .95), push=[((-.6, .75, 0), 40)], on=["magazine"],
                         aim=dict(to="magazine", shift=(12, 34, -14), facing=(-1, 0, 0))),
        "slide": dict(hand="left", at="slide", shift=(4, 14, 2), rest=(-2, -20, 88), palm=(.05, -.98, -.15), fingers=(-.93, -.05, .36), push=[((0, -1, 0), 40)], on=["slide"],
                      aim=dict(to="slide", shift=(16, -4, 10), facing=(-1, 0, 0))),
    },
    "karambit": {
        # reverse grip: the index finger goes through the ring and the blade comes out by the little finger
        "grip": CLAW,
        "open": SPIN,
    },
    "mallet": {
        "grip": dict(hand="right", at="grip", shift=(0, 0, 0), rest=(4, -20, 82), palm=(1, 0, 0), fingers=(0, .12, 1), push=[((1, 0, 0), 40)], on=["base"], aim=dict(to="grip", shift=(8, 30, 16), facing=(-.7, 0, -.7))),
        "open": dict(hand="right", at="grip", shift=(-34, -6, 0), rest=(4, -20, 82), palm=(1, .1, 0), fingers=(0, .12, 1), push=[], fixed=dict(index=(14, 24, 16), middle=(18, 26, 16), ring=(22, 28, 18), pinky=(26, 30, 20)),
                     aim=dict(to="grip", shift=(-8, 40, -6), facing=(-.9, 0, -.4))),
    },
    "ak-47": {
        "support": SUPPORT,
        "grip": AK_GRIP,
        "safe": {**AK_GRIP, "reach": {"index": SAFE}},
        "magazine": dict(hand="left", at="magazine", shift=(14, -74, 6), rest=(0, -20, 78), palm=(-1, 0, .1), fingers=(-.05, .42, .9), push=[((-1, 0, 0), 40)], on=["magazine"],
                         aim=dict(to="magazine", shift=(9, -34, -34), facing=(-.4, 0, .9))),
        "charge": {**HOOK, "on": ["bolt"]},
    },
    "m4a1-s": {
        "support": {**SUPPORT, "shift": (18, -14, -20)},
        "grip": M4_GRIP,
        "safe": {**M4_GRIP, "reach": {"index": SAFE}},
        "magazine": dict(hand="left", at="magazine", shift=(14, -58, -2), rest=(0, -20, 78), palm=(-1, 0, .1), fingers=(-.05, .34, .93), push=[((-1, 0, 0), 40)], on=["magazine"],
                         aim=dict(to="magazine", shift=(9, -20, -36), facing=(-.4, 0, .9))),
        "charge": {**HOOK, "shift": (12, 4, 6), "on": ["charge"], "aim": dict(to="charge", shift=(24, 10, -20), facing=(-.2, -.7, .6))},
        "slap": dict(hand="left", at="catch", shift=(2, 4, 0), rest=(-8, -18, 62), palm=(-1, .05, 0), fingers=(-.12, .62, .78), push=[((-1, 0, 0), 40)], on=["base", "bolt-catch"],
                     fixed=FLAT, aim=dict(to="catch", shift=(14, 40, -52), facing=(-.8, -.4, 0))),
    },
}
