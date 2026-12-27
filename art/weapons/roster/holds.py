"""How each hand sits on each weapon. Read by grips.py, which closes the hand the way grasp.py explains.

How the hand comes in:
  hand      left or right
  palm      the way the palm faces
  fingers   the way straight fingers would point
  at        the socket the hand goes to, moved by shift (mm)
  rest      the spot of the hand that goes there, in the axes of a left hand (see hands/base.py)
  pose      how a finger is bent at the start, and where it likes to stay: three bends, or for the
            thumb flex, spread and twist at its root and then two bends
  free      how far the hand may turn from this, in degrees
What it has to do:
  goals     a fingertip pad ("index"), a finger bone ("index-middle") or the web of the thumb ("web")
            that has a place to be: to a socket, moved by shift, within so many millimetres.
            facing is where the pad looks, along where the finger points
  touch     how much each part of the hand wants to lie on the weapon. 1 if not said, 0 for not at all
  stiff     fingers that keep their pose
What counts as the weapon:
  on, off   only these parts, or all but these
  over      also the other hand, in this hold
  goes      a part that is moved while it is held, and the places it goes to: the hand keeps clear of the
            rest of the weapon all the way
A hold can start from another one (like), taken away from there by some millimetres (away). If it moves
one finger (only), the rest of the hand stays where it was, so the hand never slips while the finger
goes to the trigger.

Axes: +x left of the weapon, +y up, +z towards the muzzle. "front" is the front of the trigger, and
"pulled" the same spot with the trigger pulled.
"""
# finger shapes for a hand that holds nothing
FREE = {
    "open": {"thumb-metacarpal": (2, -6, 4), "thumb-phalanx-proximal": (6, 0, 0), "thumb-phalanx-distal": (10, 0, 0), "index-finger-phalanx-proximal": (14, -4, 0), "index-finger-phalanx-intermediate": (18, 0, 0), "middle-finger-phalanx-proximal": (18, 0, 0),
             "middle-finger-phalanx-intermediate": (22, 0, 0), "ring-finger-phalanx-proximal": (22, 2, 0), "ring-finger-phalanx-intermediate": (26, 0, 0), "pinky-finger-phalanx-proximal": (24, 6, 0),
             "pinky-finger-phalanx-intermediate": (28, 0, 0), "index-finger-phalanx-distal": (10, 0, 0), "middle-finger-phalanx-distal": (12, 0, 0), "ring-finger-phalanx-distal": (14, 0, 0), "pinky-finger-phalanx-distal": (14, 0, 0)},
    "claw": {"thumb-metacarpal": (6, -12, 8), "thumb-phalanx-proximal": (12, 0, 0), "thumb-phalanx-distal": (18, 0, 0), "index-finger-phalanx-proximal": (26, -4, 0), "index-finger-phalanx-intermediate": (42, 0, 0),
             "middle-finger-phalanx-proximal": (30, 0, 0), "middle-finger-phalanx-intermediate": (46, 0, 0), "ring-finger-phalanx-proximal": (34, 0, 0), "ring-finger-phalanx-intermediate": (48, 0, 0),
             "pinky-finger-phalanx-proximal": (36, 5, 0), "pinky-finger-phalanx-intermediate": (48, 0, 0), "index-finger-phalanx-distal": (24, 0, 0), "middle-finger-phalanx-distal": (26, 0, 0),
             "ring-finger-phalanx-distal": (26, 0, 0), "pinky-finger-phalanx-distal": (26, 0, 0)},
    "hook": {"thumb-metacarpal": (10, -14, 10), "thumb-phalanx-proximal": (18, 0, 0), "thumb-phalanx-distal": (26, 0, 0), "index-finger-phalanx-proximal": (36, -3, 0), "index-finger-phalanx-intermediate": (56, 0, 0),
             "middle-finger-phalanx-proximal": (42, 0, 0), "middle-finger-phalanx-intermediate": (60, 0, 0), "ring-finger-phalanx-proximal": (46, 0, 0), "ring-finger-phalanx-intermediate": (62, 0, 0),
             "pinky-finger-phalanx-proximal": (48, 4, 0), "pinky-finger-phalanx-intermediate": (62, 0, 0), "index-finger-phalanx-distal": (30, 0, 0), "middle-finger-phalanx-distal": (32, 0, 0),
             "ring-finger-phalanx-distal": (32, 0, 0), "pinky-finger-phalanx-distal": (32, 0, 0)},
    "curled": {"thumb-metacarpal": (12, -16, 12), "thumb-phalanx-proximal": (18, 0, 0), "thumb-phalanx-distal": (24, 0, 0), "index-finger-phalanx-proximal": (38, -2, 0), "index-finger-phalanx-intermediate": (52, 0, 0),
               "middle-finger-phalanx-proximal": (46, 0, 0), "middle-finger-phalanx-intermediate": (58, 0, 0), "ring-finger-phalanx-proximal": (52, 0, 0), "ring-finger-phalanx-intermediate": (60, 0, 0),
               "pinky-finger-phalanx-proximal": (54, 4, 0), "pinky-finger-phalanx-intermediate": (60, 0, 0), "index-finger-phalanx-distal": (28, 0, 0), "middle-finger-phalanx-distal": (30, 0, 0),
               "ring-finger-phalanx-distal": (30, 0, 0), "pinky-finger-phalanx-distal": (30, 0, 0)},
    "fist": {"thumb-metacarpal": (22, -14, 26), "thumb-phalanx-proximal": (32, 0, 0), "thumb-phalanx-distal": (38, 0, 0), "index-finger-phalanx-proximal": (56, -2, 0), "index-finger-phalanx-intermediate": (78, 0, 0),
             "middle-finger-phalanx-proximal": (64, 0, 0), "middle-finger-phalanx-intermediate": (82, 0, 0), "ring-finger-phalanx-proximal": (68, 0, 0), "ring-finger-phalanx-intermediate": (82, 0, 0),
             "pinky-finger-phalanx-proximal": (70, 3, 0), "pinky-finger-phalanx-intermediate": (80, 0, 0), "index-finger-phalanx-distal": (44, 0, 0), "middle-finger-phalanx-distal": (46, 0, 0),
             "ring-finger-phalanx-distal": (46, 0, 0), "pinky-finger-phalanx-distal": (44, 0, 0)},
}

def trigger_hand(web, middle=None, thumb=(18, -16, 44), ring=None, pinky=None, close=8, press=0, **more):
    """The right hand high up behind the grip: the web of the thumb at its back, the thumb forward along
    the left side, three fingers round the front and the index finger on the trigger. The tips of the three
    lie on the left side of the grip, side by side; close says how near they must come to their spots.
    press: how many mm the index finger sinks in at the trigger, so that thin gloves reach it as well."""
    goals = dict(web=dict(to="grip", shift=web, within=4), index=dict(to="front", shift=(0, 0, -press), within=.5, facing=(0, 0, -1)),
                 thumb=dict(to="grip", shift=tuple(a + b for a, b in zip(web, thumb)), within=7, along=(-.45, -.35, .82)))
    goals.update({f: dict(to="grip", shift=spot, within=close, facing=(-1, 0, -.3)) for f, spot in dict(middle=middle, ring=ring, pinky=pinky).items() if spot})
    return {**dict(hand="right", at="grip", shift=web, rest=(-42, -19, 75), palm=(.93, -.25, .27), fingers=(-.22, .2, .95), goals=goals, free=14,
                   pose=dict(thumb=(20, -20, 34, 28, 34), index=(12, 30, 30), middle=(48, 65, 42), ring=(52, 66, 44), pinky=(55, 50, 40)),
                   touch={"index-tip": 0, "index-middle": 0, "index-root": .2, "web": 1}), **more}


def beside(up, ahead):
    """The index finger straight along the frame, off the trigger."""
    return dict(like="grip", only="index", goals=dict(index=dict(to="trigger", shift=(-16, up, ahead), within=6, facing=(1, 0, 0), along=(.1, .1, 1))),
                pose=dict(index=(8, 12, 8)), touch={"index-tip": 1.5, "index-middle": 1})


def pull(press=0):
    """The index finger with the trigger pulled. press: as in trigger_hand."""
    return dict(like="grip", only="index", goals=dict(index=dict(to="pulled", shift=(0, 0, -press), within=.5, facing=(0, 0, -1))), touch={"index-tip": 0, "index-middle": 0, "index-root": 0})


def under(shift, thumb=(26, 4, 30), at="support"):
    """The left hand from below and from the left: palm under the handguard, thumb along its left side,
    four fingers up the right side."""
    return dict(hand="left", at=at, shift=shift, rest=(0, -20, 78), palm=(-.35, .93, .05), fingers=(-.6, -.05, .8),
                goals=dict(thumb=dict(to=at, shift=thumb, within=8, facing=(-1, 0, 0), along=(0, .2, 1))), pose=dict(thumb=(0, -5, 10, 8, 10)), touch=dict(web=0, heel=.2))


def round_magazine(shift, thumb):
    """The left hand takes a long magazine from the left: fingers round its front, thumb behind."""
    return dict(hand="left", at="magazine", shift=shift, rest=(0, -20, 78), palm=(-1, 0, .1), fingers=(-.05, .36, .92),
                goals=dict(thumb=dict(to="magazine", shift=thumb, within=8)), pose=dict(thumb=(10, -30, 20, 20, 24)), touch=dict(web=.3, heel=.2))


def grip_magazine(base, index, thumb, middle, lean=0.0):
    """The left hand closed round the lower half of a rifle magazine: the first finger straight up its front, the thumb on its
    left side, the other fingers round the front onto its right. Places are from the socket of the magazine, lean is how far
    its front goes ahead for every mm it goes up."""
    up, back = (0, 1, lean), (0, lean, -1)
    return dict(hand="left", at="magazine", on=["magazine", "rounds"], shift=base, rest=(0, -20, 78), palm=(-1, 0, .1), fingers=(-.1, .35, .93), free=30,
                goals=dict(index=dict(to="magazine", shift=index, within=3, facing=back, along=up), thumb=dict(to="magazine", shift=thumb, within=5, facing=(-1, 0, 0), along=up),
                           middle=dict(to="magazine", shift=middle, within=6, facing=(1, 0, 0))),
                pose=dict(thumb=(10, -30, 20, 20, 24), index=(8, 14, 8), middle=(50, 65, 40), ring=(55, 70, 40), pinky=(55, 70, 40)), touch=dict(web=0, heel=.6, hollow=1))


def bring(index, thumb, middle, base=(0, 0, 20), lean=0.0, **k):
    """The left hand with a new magazine, on its way from the belt to the well: its foot in the heel of the hand, the first
    finger straight up its front to feel for the well, the thumb and the other fingers closed on its sides. The hand opens only
    when the palm drives it home, in the hold "magazine". Places are from the socket of the magazine, base is the front of its
    foot, lean how far it goes ahead for every mm it goes up."""
    up, back = (0, 1, lean), (0, lean, -1)
    return dict(hand="left", at="magazine", on=["magazine", "rounds"], shift=base, rest=(-4, -20, 56), palm=(0, lean + .25, -1), fingers=(0, 1, lean + .25), free=22,
                goals=dict(index=dict(to="magazine", shift=index, within=2, facing=back, along=up), thumb=dict(to="magazine", shift=thumb, within=4, facing=(-1, 0, 0), along=up),
                           middle=dict(to="magazine", shift=middle, within=5, facing=(1, 0, 0))),
                pose=dict(index=(8, 14, 8), thumb=(14, -20, 14, 14, 16)), touch=dict(web=0, heel=.8, hollow=1), **k)


def seat(base=(0, -18, 0), lean=0.0, **k):
    """The same hand a moment later: the fingers have let go, and the palm drives the magazine home. It comes from below, in line with the arm."""
    return dict(hand="left", at="magazine", shift=base, rest=(-4, -20, 44), palm=(-.15, .68, -.72), fingers=(-.15, .72, .68), over="safe", free=5,
                pose=dict(index=(20, 18, 10), middle=(26, 22, 12), ring=(30, 26, 14), pinky=(34, 28, 16), thumb=(0, -26, 8, 10, 12)), stiff=("index", "middle", "ring", "pinky", "thumb"),
                touch={**NOWHERE, "heel": .6, "hollow": .3}, **k)


# an open hand, for a slap
FLAT = dict(index=(8, 10, 8), middle=(10, 12, 8), ring=(12, 14, 10), pinky=(14, 16, 12), thumb=(-6, 0, 0, 6, 8))
# the same a little drawn in, for a blow with the heel of the hand
STRIKE = dict(index=(14, 26, 16), middle=(16, 28, 18), ring=(20, 30, 20), pinky=(22, 30, 20), thumb=(0, -6, 6, 12, 14))
# half closed, as a hand is that strikes hard and is ready to grab
HALF = dict(index=(40, 56, 32), middle=(46, 62, 36), ring=(52, 66, 38), pinky=(56, 66, 38), thumb=(8, -12, 14, 18, 20))
FOUR = ("index", "middle", "ring", "pinky")
NOWHERE = dict.fromkeys(("heel", "hollow", "knuckles", "web", *(f"{f}-{k}" for f in ("thumb", *FOUR) for k in ("root", "middle", "tip"))), 0)

HOLDS = {
    "mp5": {
        "support": under((10, -34, -28), (24, 2, 20)),
        "grip": trigger_hand((0, 43, -11), (13, -4, 18), (18, -18, 44), ring=(14, -18, 12), pinky=(15, -32, 6), close=3, press=1, palm=(.97, -.15, .2), fingers=(-.1, .42, .9)),
        "safe": beside(24, 40),
        "pull": pull(),
        # gripped like a rifle magazine is: closed round its curved lower half, never carried on the palm; the old one and the new
        "magazine": grip_magazine((12, -142, 45), (2, -90, 36), (11, -102, 18), (-11, -116, 46), -.38),
        "insert": grip_magazine((12, -142, 45), (2, -90, 36), (11, -102, 18), (-11, -116, 46), -.38),
        # the first finger round the front of the handle, the thumb behind it, the others in a fist beside the weapon
        "charge": dict(hand="left", at="charge", goes=(["charge"], [dict(z=-45), dict(z=-86), dict(z=-86, roll=-17), dict(z=-86, roll=-34)], (0, 252.3, 212)), shift=(10, 0, 4), rest=(-22, -13, 104), palm=(-.55, -.1, -.82), fingers=(-.3, .85, .3), free=30,
                       goals={"index-middle": dict(to="charge", shift=(5, 2, 14), within=2, facing=(0, 0, -1)), "thumb": dict(to="charge", shift=(6, 2, -10), within=5, facing=(0, 0, 1))},
                       pose=dict(index=(50, 62, 36), middle=(72, 98, 58), ring=(76, 100, 60), pinky=(76, 98, 58), thumb=(8, -20, 16, 24, 28)), stiff=("middle", "ring", "pinky"), touch={**NOWHERE, "index-middle": 1, "index-tip": .5, "thumb-tip": 1}),
        "slap": dict(hand="left", at="charge", shift=(8, 6, 0), rest=(-4, -18, 72), palm=(-.35, -.93, 0), fingers=(-.55, .2, .81), pose=FLAT, stiff=(*FOUR, "thumb"),
                     touch={**NOWHERE, "hollow": .7, "knuckles": 1}),
        # for the show inspection. Thumb and first finger hook the head of the stock's pin on the left and yank it out
        "latch": dict(hand="left", at="pin", goes=(["pin"], [dict(x=17), dict(x=34)]), shift=(1, 0, 0), rest=(-14, -26, 124), palm=(-.3, .1, .95), fingers=(-.35, .92, .1), free=45,
                      goals=dict(thumb=dict(to="pin", shift=(3, 0, -4.8), within=2, facing=(0, 0, .9)), index=dict(to="pin", shift=(3, 0, 4.8), within=2, facing=(0, 0, -.9))),
                      pose=dict(index=(44, 44, 24), middle=(62, 68, 40), ring=(68, 72, 44), pinky=(70, 70, 42), thumb=(16, -18, 20, 22, 22)), touch={**NOWHERE, "thumb-tip": 1, "index-tip": 1}),
        # the whole hand under the end cap, fingers up its right side and the thumb up its left, to rip the stock off and drive it back
        "stock": dict(hand="left", at="stock", goes=(["stock", "pin"], [dict(z=-70), dict(z=-150)]), shift=(2, -20, 0), rest=(-4, -20, 75), palm=(.1, 1, 0), fingers=(-.95, 0, .3), free=40,
                      pose=dict(index=(44, 60, 34), middle=(50, 66, 38), ring=(54, 68, 38), pinky=(58, 68, 38), thumb=(10, -20, 16, 20, 22))),
        # a fist from below round the bolt carrier and the spring's tube, as the group slides out of the back
        "group": dict(hand="left", at="carrier", goes=(["bolt", "spring", "chambered"], [dict(z=-180), dict(z=-200)]), shift=(2, -6, -4), rest=(-10, -22, 82), palm=(-.2, .98, 0), fingers=(-.93, -.3, .2), free=30, off=["stock", "pin"], on=["bolt", "spring", "chambered"],
                      goals=dict(index=dict(to="carrier", shift=(-13, 12, 24), within=4, facing=(1, -.3, 0)), middle=dict(to="carrier", shift=(-13, 12, 3), within=4, facing=(1, -.3, 0)),
                                 ring=dict(to="carrier", shift=(-13, 10, -18), within=5, facing=(1, -.3, 0)), thumb=dict(to="carrier", shift=(12, 14, 12), within=6, facing=(-.7, -.7, 0)), pinky=dict(to="carrier", shift=(-12, 8, -36), within=7, facing=(1, -.3, 0))),
                      pose=dict(index=(56, 72, 44), middle=(62, 78, 46), ring=(66, 80, 48), pinky=(68, 82, 48), thumb=(14, -20, 22, 28, 32)), touch={**NOWHERE, "hollow": 1, "middle-middle": 1, "index-middle": 1, "ring-middle": .8}),
        # the heel of the hand against the end of the spring, to slam the whole group home
        "drive": dict(hand="left", at="spring", goes=(["spring", "bolt", "chambered"], [dict(z=-60), dict(z=-130)]), shift=(2, -2, -2), rest=(-4, -22, 40), palm=(0, 0, 1), fingers=(-.75, .66, 0), pose=HALF, stiff=(*FOUR, "thumb"), free=25, off=["stock", "pin"], touch={**NOWHERE, "heel": 1}),
    },
    "remington-870": {
        "support": {**under((8, -26, -5), at="pump"), "off": ["shell"]},
        # a straight stock: the hand lies over its wrist, thumb across the top
        "grip": trigger_hand((0, 10, -24), None, (20, -14, 36), ring=(18, -30, -46), pinky=(17, -33, -62), close=3, palm=(.97, -.24, -.08), fingers=(.02, -.36, .93), off=["shell"],
                             pose=dict(thumb=(7, -14, 34, 24, 28), index=(6, 16, 39), middle=(60, 58, 36), ring=(50, 58, 34), pinky=(44, 62, 34))),
        "safe": {**beside(32, 36), "off": ["shell"]},
        "pull": {**pull(), "off": ["shell"]},
        # a shell held in the curled fingers from below, the thumb on its brass to push it in. It stays clear of the gun on its way to the tube
        "load": dict(hand="left", at="shell", shift=(0, 0, -6), rest=(-8, -20, 110), palm=(-1, 0, 0), fingers=(-.2, .2, .95), on=["shell"], free=40,
                     goes=(["shell"], [dict(x=3, y=-32, z=-108, pitch=-11), dict(x=0, y=-18, z=-94, pitch=-8), dict(x=0, y=-9, z=-76, pitch=-4)]),
                     goals={"thumb": dict(to="shell", shift=(0, 0, -37), within=3, facing=(0, 0, 1)), "index-tip": dict(to="shell", shift=(11, -7, -16), within=4, facing=(-1, 0, 0)),
                            "middle-tip": dict(to="shell", shift=(11, -7, 3), within=4, facing=(-1, 0, 0)), "ring-tip": dict(to="shell", shift=(10, -11, 20), within=8, facing=(-1, .5, 0)),
                            "index-middle": dict(to="shell", shift=(0, -13, -15), within=9, facing=(0, 1, 0)), "middle-middle": dict(to="shell", shift=(0, -13, 4), within=9, facing=(0, 1, 0))},
                     pose=dict(thumb=(10, -10, 16, 20, 20), index=(55, 70, 35), middle=(62, 75, 38), ring=(70, 80, 42), pinky=(72, 82, 45)),
                     touch={**NOWHERE, "thumb-tip": 1.5, "index-middle": 1, "middle-middle": 1, "ring-middle": .5, "index-tip": 1, "middle-tip": 1}),
        # the first shell of an empty gun comes up from below in the hooked fingers, the hand lying as it does under the forend
        "cradle": dict(hand="left", at="shell", on=["shell"], rest=(0, -20, 76), palm=(.29, -.95, .12), fingers=(-.8, -.17, .58), free=30,
                       goes=(["shell"], [dict(x=-34, y=-70, z=-96, pitch=-6, roll=4), dict(x=-30, y=26, z=-88), dict(x=-27, y=29.4, z=-88)]),
                       goals={"index-middle": dict(to="shell", shift=(-12, 1, 18), within=4, facing=(1, 0, 0)), "middle-middle": dict(to="shell", shift=(-12, 1, -1), within=4, facing=(1, 0, 0)),
                              "ring-middle": dict(to="shell", shift=(-11, -3, -19), within=6, facing=(1, .3, 0)), "index-tip": dict(to="shell", shift=(-3, 11, 16), within=5, facing=(0, -1, 0)),
                              "middle-tip": dict(to="shell", shift=(-3, 11, -4), within=5, facing=(0, -1, 0)), "thumb": dict(to="shell", shift=(10, 8, 16), within=5, facing=(-.8, -.6, 0))},
                       pose=dict(thumb=(12, -12, 18, 20, 22), index=(50, 65, 35), middle=(56, 70, 38), ring=(62, 75, 40), pinky=(66, 78, 42)),
                       touch={**NOWHERE, "thumb-tip": 1.2, "index-middle": 1, "middle-middle": 1, "ring-middle": .6, "hollow": .5}),
        # over the top of the receiver with a shell between the fingers and the thumb on its brass, to press it into the open port on the right
        "port": dict(hand="left", at="shell", on=["shell"], goes=(["shell"], [dict(x=-29, y=29.4, z=-88), dict(x=-15, y=29.4, z=-88)]), held=dict(x=-70, y=26, z=-128, yaw=9, pitch=9, roll=27, elbow=(-150, 170, -60)), shift=(0, 6, 0), rest=(0, -34, 112), palm=(.45, -.89, 0), fingers=(-.89, -.45, .10), free=8,
                     goals=dict(index=dict(to="shell", shift=(-10, 4, -20), within=2, facing=(1, .3, 0)), middle=dict(to="shell", shift=(-10, 4, -1), within=2, facing=(1, .3, 0)), ring=dict(to="shell", shift=(-10, 4, 18), within=3, facing=(1, 0, 0)), thumb=dict(to="shell", shift=(2, 0, -37), within=3, facing=(0, 0, 1))),
                     pose=dict(index=(40, 50, 28), middle=(42, 52, 30), ring=(42, 52, 30), pinky=(44, 52, 32), thumb=(10, -10, 16, 20, 20)), touch={**NOWHERE, "thumb-tip": 1.2, "index-tip": 1, "middle-tip": 1, "ring-tip": 1}),
        # a shell between thumb and two fingers, for the show inspection: thrown into the open port from in front of the eyes
        "toss": dict(hand="left", at="shell", shift=(0, 0, -4), rest=(-10, -29, 126), palm=(-.25, .96, .1), fingers=(-.42, -.18, .89), on=["shell"], free=30,
                     goals=dict(thumb=dict(to="shell", shift=(9, 2, -14), within=2, facing=(-1, 0, 0)), index=dict(to="shell", shift=(-9, -2, 8), within=2, facing=(1, .3, 0)),
                                middle=dict(to="shell", shift=(-8, -5, -10), within=2, facing=(1, .5, 0))),
                     pose=dict(ring=(44, 50, 28), pinky=(50, 54, 30)), touch={**NOWHERE, "thumb-tip": 1, "index-tip": 1, "middle-tip": 1}),
        # for the show inspection: the cap of the magazine tube spun from below, the barrel taken in the fist from above
        "cap": {**under((6, -12, -2), (16, 0, 14), at="cap"), "rest": (0, -22, 110), "free": 45, "goes": (["cap"], [dict(z=16), dict(y=-30, z=50)]),
                "goals": dict(index=dict(to="cap", shift=(-14, 4, 0), within=5, facing=(1, 0, 0)), thumb=dict(to="cap", shift=(12, 8, 0), within=5, facing=(-.7, -.7, 0))),
                "pose": dict(index=(48, 66, 40), middle=(54, 72, 42), ring=(62, 78, 44), pinky=(66, 80, 46), thumb=(0, -5, 10, 8, 10))},
        "barrel": {**under((4, -6, 0), (10, 8, 16), at="barrel"), "free": 40, "on": ["barrel"],
                   "pose": dict(index=(52, 70, 42), middle=(58, 76, 44), ring=(62, 78, 46), pinky=(66, 80, 46), thumb=(16, -16, 26, 28, 32))},
    },
    "desert-eagle": {
        # wrapped over the right hand
        "support": dict(hand="left", at="support", shift=(30, 4, 6), rest=(-6, -20, 70), palm=(-.86, .12, -.5), fingers=(-.42, -.30, .86), over="grip", free=25,
                        goals=dict(thumb=dict(to="trigger", shift=(20, 12, 0), within=8, facing=(-1, 0, 0), along=(-.1, .1, 1))), pose=dict(thumb=(0, -10, 10, 10, 12))),
        # the same hand a little higher and further ahead, the thumb on the slide catch
        "catch": dict(hand="left", at="support", shift=(32, 16, 18), rest=(-6, -20, 70), palm=(-.86, .12, -.5), fingers=(-.42, -.30, .86), over="grip", free=35,
                      goals=dict(thumb=dict(to="trigger", shift=(20, 26, 22), within=4, facing=(-1, 0, 0), along=(-.1, .3, 1))), pose=dict(thumb=(0, -10, 10, 10, 12)), touch=dict(web=0, heel=.3)),
        "grip": trigger_hand((0, 36, -22), (18, 4, 32)),
        "safe": beside(22, 22),
        "pull": pull(),
        "bring": bring((0, 68, 46), (14, 34, 10), (-14, 30, 6), (0, -8, 16), .28),
        "seat": seat((0, -9, 0), lean=.28),
        "magazine": dict(hand="left", at="magazine", shift=(6, -10, 0), rest=(0, -20, 72), palm=(-.35, .93, -.1), fingers=(-.45, .1, .88), over="safe", free=25, pose=dict(thumb=(0, -10, 10, 14, 18)), touch=dict(web=0)),
        "slide": dict(hand="left", at="slide", goes=(["slide", "safety"], [dict(z=-50), dict(z=-54)]), shift=(4, 14, 2), rest=(-2, -20, 88), palm=(.05, -.98, -.15), fingers=(-.93, -.05, .36), over="safe", free=25, touch=dict(web=0, heel=0, hollow=.3)),
        # for the show inspection: the pin and the lever pinched across the frame, the barrel and then the slide taken from above
        "lever": dict(hand="left", at="lever", rest=(-14, -24, 110), shift=(14, 4, 0), palm=(0, .7, .7), fingers=(0, .72, -.69), over="safe", free=40,
                      goals=dict(thumb=dict(to="lever", shift=(-4.5, 5, -3), within=3, facing=(1, 0, 0)), index=dict(to="pin", shift=(4, 0, 0), within=4, facing=(-1, 0, 0))),
                      pose=dict(index=(30, 40, 26), middle=(60, 70, 40), ring=(66, 72, 44), pinky=(68, 70, 42), thumb=(10, -10, 18, 20, 20)), touch={**NOWHERE, "thumb-tip": 1, "index-tip": 1}),
        "barrel": dict(hand="left", at="barrel", goes=(["barrel"], [dict(z=14), dict(y=45, z=18)]), shift=(2, 16, 26), rest=(-6, -22, 86), palm=(0, -1, 0), fingers=(-.98, -.1, .15), over="safe", free=30,
                       pose=dict(index=(36, 52, 32), middle=(40, 58, 36), ring=(44, 60, 36), pinky=(50, 62, 36), thumb=(10, -20, 16, 20, 22))),
        "carry": dict(hand="left", at="slide", goes=(["slide", "safety", "recoil"], [dict(z=60), dict(y=50, z=70)]), shift=(2, 16, 14), rest=(-2, -20, 88), palm=(.05, -.98, -.15), fingers=(-.93, -.05, .36), over="safe", free=25,
                      pose=dict(index=(40, 56, 34), middle=(44, 60, 36), ring=(48, 62, 38), pinky=(52, 64, 38), thumb=(12, -20, 18, 22, 24)), touch=dict(web=0, heel=0, hollow=.3)),
    },
    # thinner and more upright in the grip than the Desert Eagle, the stop for the slide far back above it
    "glock-18": {
        "support": dict(hand="left", at="support", shift=(24, 8, 12), rest=(-6, -20, 70), palm=(-.72, .1, -.69), fingers=(-.69, -.1, .72), over="grip", free=14,
                        goals=dict(thumb=dict(to="trigger", shift=(18, 12, 0), within=8, facing=(-1, 0, 0), along=(-.1, .1, 1))), pose=dict(thumb=(0, -10, 10, 10, 12))),
        # the same hand a little higher, the thumb down on the slide stop
        "catch": dict(hand="left", at="support", shift=(28, 8, 2), rest=(-6, -20, 70), palm=(-.86, .12, -.5), fingers=(-.42, -.30, .86), over="grip", free=35,
                      goals=dict(thumb=dict(to="catch", shift=(3, -5, 0), within=3, facing=(-1, 0, 0), along=(-.1, .3, 1))), pose=dict(thumb=(0, -10, 10, 10, 12)), touch=dict(web=0, heel=.3)),
        "grip": trigger_hand((0, 29, -13), (16, 4, 30), (17, -15, 44), ring=(16, -16, 28), pinky=(16, -34, 22), press=1.4),
        "safe": beside(24, 24),
        # the right thumb on the selector lever, the rest of the hand as it is: above it, and where it has pushed it to
        "lever": dict(like="grip", only="thumb", goals=dict(thumb=dict(to="selector", shift=(3, -3, -8), within=3, facing=(-1, 0, 0), along=(-.25, .45, .85))),
                      pose=dict(thumb=(10, -20, 20, 20, 20)), touch={}),
        "lever-down": dict(like="grip", only="thumb", goals=dict(thumb=dict(to="selector", shift=(3, -11, -6), within=3, facing=(-1, 0, 0), along=(-.25, .1, 1))),
                           pose=dict(thumb=(10, -20, 20, 20, 20)), touch={}),
        # the right thumb on the slide stop
        "stop": dict(like="safe", only="thumb", goals=dict(thumb=dict(to="catch", shift=(3, -2, -14), within=4, facing=(-1, 0, 0), along=(-.2, .1, 1))), pose=dict(thumb=(10, -20, 20, 20, 20)), touch={}),
        "pull": pull(1.4),
        "bring": bring((0, 68, 39), (11, 34, 8), (-11, 30, 4), (0, -14, 14), .37),
        "seat": seat(lean=.37),
        "magazine": dict(hand="left", at="magazine", shift=(6, -10, 0), rest=(0, -20, 72), palm=(-.2, .96, -.1), fingers=(-.36, .1, .93), over="safe", free=12, pose=dict(thumb=(0, -10, 10, 14, 18)), touch=dict(web=0)),
        "slide": dict(hand="left", at="slide", goes=(["slide", "selector"], [dict(z=-36), dict(z=-40)]), shift=(4, 14, -20), rest=(-2, -20, 88), palm=(-.5, -.85, .1), fingers=(-.85, .5, -.1), over="safe", free=14, touch=dict(web=0, heel=0, hollow=.3)),
        # for the show inspection: the same over the grooves at the very back, so that the port stays in the picture
        "rack": dict(hand="left", at="slide", goes=(["slide", "selector"], [dict(z=-36), dict(z=-40)]), shift=(4, 15, -32), rest=(-2, -20, 88), palm=(-.45, -.88, .16), fingers=(-.87, .47, .12), over="safe", free=14,
                     pose=dict(thumb=(24, -4, 44, 40, 40)), stiff=("thumb",), touch=dict(web=0, heel=0, hollow=.3)),
        # both tabs of the slide lock pinched from below, and the slide taken from above
        "tabs": dict(hand="left", at="takedown", rest=(-14, -24, 110), shift=(14, 4, 0), palm=(0, .7, .7), fingers=(0, .72, -.69), over="safe", free=40,
                     goals=dict(thumb=dict(to="takedown", shift=(-16.5, -1, 0), within=3, facing=(1, 0, 0)), index=dict(to="takedown", shift=(16.5, -1, 0), within=4, facing=(-1, 0, 0))),
                     pose=dict(index=(30, 40, 26), middle=(84, 96, 60), ring=(86, 96, 60), pinky=(88, 94, 60), thumb=(10, -10, 18, 20, 20)), touch={**NOWHERE, "thumb-tip": 1, "index-tip": 1}),
        # the slide turned over in the show: the fist closed round its rear half
        "flip": dict(hand="left", at="slide", shift=(2, 18, -30), rest=(-2, -20, 88), palm=(.05, -.98, -.15), fingers=(-.93, -.05, .36), over="safe", free=40,
                     pose=dict(index=(58, 80, 50), middle=(62, 84, 50), ring=(65, 84, 50), pinky=(68, 82, 48), thumb=(20, -18, 30, 34, 36)), stiff=FOUR, touch=dict(web=0, heel=0, hollow=.3)),
        "carry": dict(hand="left", at="slide", goes=(["slide", "selector", "recoil", "barrel"], [dict(z=62), dict(y=50, z=72)]), shift=(2, 14, 4), rest=(-2, -20, 88), palm=(.05, -.98, -.15), fingers=(-.93, -.05, .36), over="safe", free=25,
                      pose=dict(index=(40, 56, 34), middle=(44, 60, 36), ring=(48, 62, 38), pinky=(52, 64, 38), thumb=(12, -20, 18, 22, 24)), touch=dict(web=0, heel=0, hollow=.3)),
    },
    "karambit": {
        # reverse grip: the index finger goes through the ring and the blade comes out by the little finger
        "grip": dict(hand="right", at="ring", rest=(-24, -30, 106), palm=(0, -.61, .79), fingers=(.88, -.38, -.29), free=25,
                     goals={"index-middle": dict(to="ring", within=1.5, along=(1, 0, 0))}, pose=dict(index=(55, 45, 25), middle=(62, 76, 44), ring=(64, 78, 44), pinky=(64, 74, 42)), touch={"index-tip": 0, "index-root": 0}),
        # the ring hangs on a straight index finger, clear of the fist, so the knife can whirl
        "open": dict(hand="right", at="ring", rest=(-23, -9, 127), palm=(0, -.61, .79), fingers=(1, 0, 0), free=6, stiff=(*FOUR, "thumb"),
                     goals={"index-middle": dict(to="ring", within=1.5, along=(1, 0, 0))}, pose=dict(index=(4, 10, 8), middle=(70, 92, 50), ring=(74, 92, 50), pinky=(76, 90, 50), thumb=(26, -24, 20, 30, 34)),
                     touch=NOWHERE),
        # the other way round: a full fist on the handle, the blade out by the thumb and first finger
        "forward": dict(hand="right", at="grip", rest=(-30, 4, 100), palm=(0, -.61, .79), fingers=(-.88, .38, .29), free=40,
                        pose=dict(index=(62, 72, 42), middle=(66, 78, 44), ring=(68, 78, 44), pinky=(66, 74, 42))),
        # the other hand takes the blade by its flats, thumb and first finger, to wipe it off
        "pinch": dict(hand="left", at="grip", shift=(0, 47, 79), rest=(-10, -24, 90), palm=(-.51, .07, -.85), fingers=(.81, -.28, -.51), free=80,
                      goals={"thumb-tip": dict(to="grip", shift=(-6, 47, 79), within=3, facing=(1, 0, 0)), "index-tip": dict(to="grip", shift=(6, 47, 79), within=3, facing=(-1, 0, 0))},
                      pose=dict(index=(46, 40, 24), middle=(66, 84, 50), ring=(72, 88, 52), pinky=(76, 88, 52), thumb=(18, -22, 22, 22, 24)), stiff=("middle", "ring", "pinky"), touch={**NOWHERE, "thumb-tip": 1, "index-tip": 1}),
    },
    "mallet": {
        "grip": dict(hand="right", at="grip", rest=(4, -20, 82), palm=(1, 0, 0), fingers=(0, .12, 1), free=25, pose=dict(thumb=(16, -30, 24, 24, 30), index=(60, 66, 38), middle=(62, 68, 40), ring=(62, 68, 40), pinky=(60, 64, 38))),
        "open": dict(like="grip", away=(-22, -4, 0), pose=dict(index=(14, 24, 16), middle=(18, 26, 16), ring=(22, 28, 18), pinky=(26, 30, 20), thumb=(-6, -10, 0, 8, 10)), stiff=(*FOUR, "thumb"), touch=NOWHERE),
        # for the show inspection. The other hand, flat, under the face that strikes into it
        "palm": dict(hand="left", at="grip", shift=(0, 289, 80), rest=(0, -8, 68), palm=(-.01, 0, -1), fingers=(-.93, .36, -.08), free=25, pose=FLAT, stiff=(*FOUR, "thumb"),
                     touch={**NOWHERE, "hollow": 1, "heel": 1}),
        # and closed round the head, to try whether it is still tight
        "head": dict(hand="left", at="grip", shift=(0, 289, 0), rest=(-20, -20, 80), palm=(0, -1, 0), fingers=(-1, 0, 0), free=40,
                     pose=dict(index=(52, 64, 40), middle=(56, 68, 42), ring=(58, 70, 42), pinky=(58, 66, 40), thumb=(16, -30, 22, 24, 28))),
    },
    "ak-47": {
        "support": under((10, -30, -22)),
        "grip": trigger_hand((0, 29, -21), (13, -1, 10), ring=(14, -16, 0), pinky=(15, -29, -8), close=2, press=1.6, palm=(.97, -.1, .2), fingers=(-.1, .2, .95)),
        "safe": beside(24, 40),
        "pull": pull(1.6),
        "magazine": {**round_magazine((14, -88, 26), (10, -66, -30)), "fingers": (-.05, .55, .83)},
        # lower down and with the thumb on the release behind it, to rock the magazine out and in
        "strip": {**round_magazine((14, -60, -6), None), "goes": (["magazine", "rounds", "release"], [dict(pitch=-14), dict(pitch=-30), dict(pitch=-47)], (0, 172, 2)), "fingers": (-.05, .55, .83), "free": 35, "goals": dict(thumb=dict(to="magazine", shift=(6, -40, -42), within=5))},
        # a new one comes from the belt in the closed hand: held near its foot, the first finger up its front. The same hand knocks
        # the old one out with it
        "insert": grip_magazine((14, -142, 76), (2, -92, 76), (13, -100, 40), (-13, -118, 92), -.75),
        "knock": grip_magazine((14, -142, 76), (2, -92, 76), (13, -100, 40), (-13, -118, 92), -.75),
        # over the top cover while the rifle lies on its left side: the last two fingers hook round the front of the handle
        "charge": dict(hand="left", at="charge", goes=(["bolt"], [dict(z=-46), dict(z=-92)]), held=dict(x=-30, y=66, z=-150, yaw=16, pitch=12, roll=78, elbow=(-160, 150, -90)), shift=(-14, 4, 10), rest=(16, -14, 112), palm=(.12, .05, -1), fingers=(-.05, -1, -.1), free=30,
                       goals={"pinky-middle": dict(to="charge", shift=(8, 2, 13), within=1, facing=(0, 0, -1)), "ring-middle": dict(to="charge", shift=(-10, 2, 13), within=4, facing=(0, 0, -1))},
                       pose=dict(index=(34, 50, 30), middle=(44, 62, 36), ring=(50, 70, 42), pinky=(52, 70, 42), thumb=(2, -14, 8, 14, 16)), touch={**NOWHERE, "ring-middle": 1, "pinky-middle": 1}),
        # as "charge", but for the show inspection: all four fingers hooked hard round the handle
        "haul": dict(hand="left", at="charge", goes=(["bolt"], [dict(z=-46), dict(z=-92)]), held=dict(x=-30, y=66, z=-150, yaw=16, pitch=12, roll=78, elbow=(-160, 150, -90)), shift=(-14, 4, 10), rest=(16, -14, 112), palm=(.12, .05, -1), fingers=(-.05, -1, -.1), free=35,
                     goals={"middle-middle": dict(to="charge", shift=(6, 2, 13), within=2, facing=(0, 0, -1)), "ring-middle": dict(to="charge", shift=(-8, 2, 13), within=4, facing=(0, 0, -1))},
                     pose=dict(index=(58, 76, 46), middle=(52, 74, 46), ring=(58, 80, 50), pinky=(66, 82, 50), thumb=(6, -16, 16, 24, 30)), stiff=("index", "thumb"), touch={**NOWHERE, "middle-middle": 1, "ring-middle": 1}),
        # the right hand, off the grip: two fingers come from behind along the receiver and hook round the front of the handle
        "bolt": dict(hand="right", at="charge", goes=(["bolt"], [dict(z=-46), dict(z=-92)]), held=dict(x=-52, y=36, z=-150, yaw=13, pitch=11, roll=27), shift=(-10, 0, 6), rest=(20, -20, 108), palm=(.9, -.25, -.35), fingers=(.25, .1, .96), free=35,
                     goals={"index-middle": dict(to="charge", shift=(-6, 2, 13), within=2, facing=(0, 0, -1))},
                     pose=dict(index=(46, 66, 36), middle=(56, 74, 42), ring=(62, 78, 44), pinky=(64, 76, 42), thumb=(4, -14, 8, 14, 16)), touch={**NOWHERE, "index-middle": 1, "index-tip": .5}),
        # for the show inspection. The heel of the hand strikes down on the back of the cover
        "seat": dict(hand="left", at="cover", goes=(["cover", "spring"], [dict(pitch=14, y=18)]), shift=(0, 14, -62), rest=(-4, -22, 40), palm=(0, -1, 0), fingers=(-.85, .1, .5), pose=dict(index=(34, 52, 32), middle=(40, 58, 34), ring=(46, 62, 36), pinky=(50, 62, 36), thumb=(8, -12, 14, 22, 24)), stiff=(*FOUR, "thumb"), free=30, touch={**NOWHERE, "heel": 1}),
        # the whole hand over the back of the cover, fingers down its right side and the thumb down its left, to tear it off
        "cover": dict(hand="left", at="cover", goes=(["cover", "spring"], [dict(pitch=14, y=18)]), shift=(0, 16, -45), rest=(-4, -20, 75), palm=(.1, -1, 0), fingers=(-.95, 0, .3), free=30,
                      goals=dict(thumb=dict(to="cover", shift=(20, -4, -62), within=8, facing=(-1, 0, 0))), pose=dict(index=(30, 40, 24), middle=(34, 44, 26), ring=(36, 46, 28), pinky=(38, 46, 28), thumb=(10, -20, 14, 14, 18))),
        # the end of the recoil spring between thumb and first finger
        "spring": dict(hand="left", at="spring", goes=(["spring", "cover"], [dict(y=30, z=-92)]), shift=(2, 0, 0), rest=(-14, -26, 124), palm=(-.3, -.75, .58), fingers=(-.7, -.1, .7), free=70, off=["cover", "bolt"],
                       goals={"thumb-tip": dict(to="spring", shift=(6, 2, -2), within=3, facing=(-1, 0, 0)), "index-tip": dict(to="spring", shift=(-6, 0, -2), within=3, facing=(1, 0, 0))},
                       pose=dict(index=(56, 70, 40), middle=(72, 90, 54), ring=(78, 92, 56), pinky=(80, 92, 56), thumb=(20, -22, 26, 30, 32)), stiff=("middle", "ring", "pinky"), touch={**NOWHERE, "thumb-tip": 1, "index-tip": 1, "index-middle": 1}),
        # the back end of the bolt carrier between the thumb on its left and two fingers on its right, from behind, so that the long
        # piston and the bolt stay in sight
        "carrier": dict(hand="left", at="carrier", goes=(["bolt"], [dict(z=-156), dict(y=90, z=-156)]), shift=(4, 10, -36), rest=(-10, -24, 90), palm=(.1, -.85, .5), fingers=(-.5, -.1, .86), free=75, off=["cover", "spring"],
                        goals={"thumb-tip": dict(to="carrier", shift=(13, -4, -26), within=5, facing=(-1, 0, 0)), "index-middle": dict(to="carrier", shift=(-15, -1, -20), within=5, facing=(1, 0, 0)), "middle-middle": dict(to="carrier", shift=(-15, -3, -34), within=6, facing=(1, 0, 0))},
                        pose=dict(index=(46, 62, 36), middle=(56, 74, 44), ring=(70, 86, 50), pinky=(74, 88, 52), thumb=(18, -24, 22, 26, 30)), touch={**NOWHERE, "thumb-tip": 1, "index-middle": 1, "middle-middle": 1}),
    },
    "m4a1-s": {
        "support": under((10, -34, -5), (32, 4, 40)),
        "grip": trigger_hand((0, 42, -6), (17, 12, 20)),
        "safe": beside(24, 40),
        "pull": pull(),
        # gripped, never carried on the palm: the old one to rip it out, a new one from the belt until it is home
        "magazine": grip_magazine((14, -92, 10), (2, -40, 36), (12, -52, -16), (-12, -66, 36), -.3),
        "insert": grip_magazine((14, -92, 10), (2, -40, 36), (12, -52, -16), (-12, -66, 36), -.3),
        # the palm on the bolt catch, the fingers up along the receiver
        "slap": dict(hand="left", at="catch", shift=(4, 4, 0), rest=(-6, -18, 66), palm=(-1, .02, -.06), fingers=(-.05, .72, .69), pose=FLAT, stiff=FOUR, free=30, goals=dict(thumb=dict(to="catch", shift=(20, 24, -52), within=6, facing=(-1, 0, 0))), touch={**NOWHERE, "hollow": 1, "knuckles": .6, "heel": .6}),
        # for a rifle that swings open: the palm on the left of the handguard, the fingers up over its top, the thumb towards the receiver
        "swing": dict(hand="left", at="support", goes=(["upper", "handle", "suppressor", "front-sight", "assist", "cover", "charge", "bolt", "chambered"], [dict(pitch=35), dict(pitch=68)], (0, 173.4, -56.7)), shift=(31, 2, 8), rest=(0, -20, 78), palm=(-1, 0, 0), fingers=(-.2, .95, .1), free=25,
                      goals=dict(thumb=dict(to="support", shift=(30, 6, -48), within=10, facing=(-1, 0, 0), along=(0, .25, -1))), pose=dict(thumb=(0, -10, 10, 8, 10)), touch=dict(web=0, heel=.2)),
        # the right hand takes the head of the rear pin between its thumb and first finger
        "pin": dict(hand="right", at="takedown", goes=(["takedown"], [dict(x=-10), dict(x=-20)]), held=dict(x=-90, y=60, z=-120, yaw=-20, pitch=12, roll=30), shift=(0, 0, 0), rest=(-14, -26, 124), palm=(.3, -.55, .75), fingers=(.8, .5, .3), free=40,
                    goals=dict(thumb=dict(to="takedown", shift=(0, -4.6, -2.5), within=1.5, facing=(0, .9, .3)), index=dict(to="takedown", shift=(0, 4.8, 2), within=1.5, facing=(0, -.9, -.3))),
                    pose=dict(index=(42, 40, 22), middle=(58, 62, 36), ring=(64, 68, 40), pinky=(66, 66, 40), thumb=(16, -18, 20, 22, 22)), touch={**NOWHERE, "thumb-tip": 1, "index-tip": 1}),
        # the heel of a hand slams the rear pin out from the left, and in again from the right
        "ram": dict(hand="left", at="takedown", shift=(25, 0, 0), rest=(-4, -22, 40), palm=(-1, 0, 0), fingers=(0, .55, .83), pose=STRIKE, stiff=(*FOUR, "thumb"), free=25, off=["handle"], touch={**NOWHERE, "heel": 1}),
        "slam": dict(hand="right", at="takedown", goes=(["takedown"], [dict(x=-10), dict(x=-20)]), shift=(-20, 0, 0), rest=(-4, -22, 40), palm=(1, 0, 0), fingers=(0, .2, .98), pose=STRIKE, stiff=(*FOUR, "thumb"), free=25, touch={**NOWHERE, "heel": 1}),
        # and hits the forward assist
        "assist": dict(hand="right", at="takedown", goes=(["assist"], [dict(z=3)]), shift=(-9, 23, -33), rest=(-4, -22, 40), palm=(.15, 0, .99), fingers=(-.45, .88, -.1), pose=STRIKE, stiff=(*FOUR, "thumb"), free=30, touch={**NOWHERE, "heel": 1}),
        # a whole fist round the handle, to tear it back
        "yank": dict(hand="left", at="charge", goes=(["charge"], [dict(z=-45), dict(z=-88)]), held=dict(x=-78, y=36, z=-245, yaw=17, pitch=11, roll=-16, elbow=(-150, 60, -60)),
                     shift=(12, 0, 6), rest=(-22, -13, 104), palm=(-.35, -.35, -.87), fingers=(-.75, .62, .1), free=35,
                     goals={"index-middle": dict(to="charge", shift=(16, 2, 20), within=3, facing=(0, 0, -1)), "thumb": dict(to="charge", shift=(4, 2, -14), within=8, facing=(0, 0, 1))},
                     pose=dict(index=(52, 74, 42), middle=(68, 92, 54), ring=(74, 96, 56), pinky=(74, 94, 54), thumb=(16, -18, 20, 26, 30)), stiff=("middle", "ring", "pinky"), touch={**NOWHERE, "index-middle": 1, "index-tip": .5, "thumb-tip": 1}),
        # the first finger round the front of the handle's left wing, where the latch is, the thumb behind it
        "charge": dict(hand="left", at="charge", goes=(["charge"], [dict(z=-45), dict(z=-88)]), held=dict(x=-78, y=36, z=-245, yaw=17, pitch=11, roll=-16, elbow=(-150, 60, -60)),
                       shift=(20, 0, 8), rest=(-24, -13, 112), palm=(-.25, -.1, -.95), fingers=(-.6, .75, .1), free=30,
                       goals={"index-middle": dict(to="charge", shift=(21, 1, 22), within=2, facing=(0, 0, -1)), "thumb": dict(to="charge", shift=(18, 2, -12), within=5, facing=(0, 0, 1))},
                       pose=dict(index=(45, 60, 34), middle=(56, 70, 40), ring=(60, 74, 40), pinky=(62, 74, 40)), touch={**NOWHERE, "index-middle": 1, "index-tip": .5, "thumb-tip": 1}),
    },
    "radian-model-1": {
        # the right thumb on the left paddle of the safety lever, to turn it between single and automatic
        "lever": dict(like="grip", only="thumb", goals=dict(thumb=dict(to="lever", within=4, facing=(-1, 0, 0))), touch={"thumb-tip": 1}),
        "lever-auto": dict(like="grip", only="thumb", goals=dict(thumb=dict(to="lever-auto", within=4, facing=(-1, 0, 0))), touch={"thumb-tip": 1}),
        # the trigger finger up and forward onto the bolt release, without the hand leaving the grip
        "paddle": dict(like="grip", only="index", goals=dict(index=dict(to="paddle", within=3, facing=(1, 0, 0), along=(.1, .75, .65))), pose=dict(index=(8, 12, 8)), touch={"index-tip": 1.5}),
        "support": {**under((22, -16, -5), (24, 8, 36)), "palm": (-.8, .6, .05), "fingers": (-.5, -.3, .81)},
        # the grip is deeper at the back than the M4A1-S's, under its long tang
        "grip": trigger_hand((0, 40, -15), (17, 10, 24)),
        "safe": beside(24, 40),
        "pull": pull(),
        # a magazine is gripped, never carried on the palm: the old one to rip it out, a new one from the belt until it is home
        "magazine": grip_magazine((14, -70, 10), (2, -18, 34), (12, -30, -18), (-12, -44, 34), -.38),
        "insert": grip_magazine((14, -70, 10), (2, -18, 34), (12, -30, -18), (-12, -44, 34), -.38),
        # the palm on the bolt catch, the fingers up along the receiver
        "slap": dict(hand="left", at="catch", shift=(4, 4, 0), rest=(-6, -18, 66), palm=(-1, .02, -.06), fingers=(-.05, .72, .69), pose=FLAT, stiff=FOUR, free=30, goals=dict(thumb=dict(to="catch", shift=(20, 24, -52), within=6, facing=(-1, 0, 0))), touch={**NOWHERE, "hollow": 1, "knuckles": .6, "heel": .6}),
        # the first finger round the front of the handle's left wing, where the latch is, the thumb behind it
        "charge": dict(hand="left", at="charge", goes=(["charge"], [dict(z=-45), dict(z=-88)]), held=dict(x=-78, y=36, z=-245, yaw=17, pitch=11, roll=-16, elbow=(-150, 60, -60)),
                       shift=(20, 0, 8), rest=(-24, -13, 112), palm=(-.25, -.1, -.95), fingers=(-.6, .75, .1), free=30,
                       goals={"index-middle": dict(to="charge", shift=(21, 1, 22), within=2, facing=(0, 0, -1)), "thumb": dict(to="charge", shift=(18, 2, -12), within=5, facing=(0, 0, 1))},
                       pose=dict(index=(45, 60, 34), middle=(56, 70, 40), ring=(60, 74, 40), pinky=(62, 74, 40)), touch={**NOWHERE, "index-middle": 1, "index-tip": .5, "thumb-tip": 1}),
    },
}

# The show inspection handles the Radian as it does the M4A1-S, about its own pins. Its forward assist sits further
# ahead of the rear pin.
for _k in ("yank", "ram", "swing", "assist", "slam"):
    HOLDS["radian-model-1"][_k] = dict(HOLDS["m4a1-s"][_k])
HOLDS["radian-model-1"]["swing"]["goes"] = (*HOLDS["m4a1-s"]["swing"]["goes"][:2], (0, 164.4, 0.4))
HOLDS["radian-model-1"]["assist"]["shift"] = (-12, 23, 11)
# the Radian's left wing is a broad paddle: the fingers go further out and further ahead to lie on its front, the thumb behind it
HOLDS["radian-model-1"]["yank"]["goals"] = {"index-middle": dict(to="charge", shift=(23, 2, 29), within=3, facing=(0, 0, -1)), "thumb": dict(to="charge", shift=(8, 2, -16), within=8, facing=(0, 0, 1))}
