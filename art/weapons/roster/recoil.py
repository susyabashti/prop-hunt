"""How a shot moves each weapon in the hands. Written into the clip files by clips.py and played by the game
(game/play/recoil.cpp) and by the page (page/recoil.js).

A clip that jumps the same way at every shot looks like a machine, and a burst starts it again and again. So
the kick is not in the clip. A shot pushes the weapon, springs bring it back, and what is left of one shot is
still there at the next. This never moves the aim: how the view climbs belongs to the match rules.

What a shot pushes with follows from the masses. The bullet, or the shot and its wad, and the powder leave at
the front, and the weapon goes back with the same momentum:

  weapon          leaves         weighs   goes back at   energy
  mp5              3.7 Ns         3.1 kg    1.2 m/s        2 J
  m4a1-s           5.6            3.9       1.45           4
  ak-47            7.6            4.4       1.7            6.5
  remington-870   16.2            3.4       4.8           39
  desert-eagle    11.2            2.0       5.6           31
  glock-18         3.4            .94       3.6            6

A shoulder takes a rifle's push within a few hundredths of a second and gives it back slowly. The barrel lies
above where the shoulder holds, so the muzzle rises. A pistol has only wrists behind it, and most of the push
goes into turning it up. After the shot the bolt runs back and hits its stop, then closes: two more small
knocks, the first backwards and the second forwards.
"""
STEP = .002  # seconds. The same steps as the game takes.


def swing(speed, stiff, damping, seconds=.6):
    """Where a spring is after a push, step by step."""
    at, out = 0.0, []
    for _ in range(int(seconds / STEP)):
        speed += (-stiff * at - damping * speed) * STEP
        at += speed * STEP
        out.append(at)
    return out


def shoulder(peak, quick, slow):
    """Pushed to peak at once, then back slowly without passing the start. quick, slow: how fast, per second."""
    stiff, damping = quick * slow, quick + slow
    return [peak / max(swing(1, stiff, damping)), stiff, damping]


def shiver(peak, beat, dies):
    """Swings to both sides and dies away. beat: how fast it swings, in radians a second. dies: from 0, never, to 1, at once."""
    stiff, damping = beat * beat, 2 * dies * beat
    return [peak / max(swing(1, stiff, damping)), stiff, damping]


def recoil(about, back, up, side, roll, loose, braced, knocks):
    """about: what the weapon turns about, in its own space (mm): the butt in the shoulder, or the wrists.
    back in metres, up, side and roll in degrees: how each is pushed. The muzzle goes up, and to either side.
    loose: how much one shot differs from the next. braced: how much is left of it from the third shot of a
    burst on, once the body leans into it.
    knocks: (seconds after the shot, part of the push back, part of the push up)
    Shots less than .07 s apart (a machine pistol) push with about a third: the game and the page both see to that."""
    return dict(about=[v / 1000 for v in about], back=back, up=up, side=side, roll=roll, loose=loose, braced=braced, knocks=[list(k) for k in knocks])


RECOIL = {
    "mp5": recoil((0, 175, -345), shoulder(.0095, 120, 17), shoulder(.55, 90, 18), shiver(.22, 62, .35), shiver(.55, 75, .30), .35, .85, [(.030, .30, .25), (.062, -.28, -.35)]),
    "m4a1-s": recoil((0, 170, -450), shoulder(.009, 120, 18), shoulder(.90, 85, 17), shiver(.25, 55, .38), shiver(.65, 66, .32), .30, .85, [(.040, .20, .15), (.082, -.16, -.25)]),
    "radian-model-1": recoil((0, 168, -380), shoulder(.0117, 118, 17), shoulder(1.17, 84, 16), shiver(.33, 54, .38), shiver(.85, 64, .32), .31, .85, [(.040, .22, .16), (.082, -.17, -.26)]),
    "ak-47": recoil((0, 165, -440), shoulder(.018, 100, 9.5), shoulder(1.15, 70, 13), shiver(.45, 46, .36), shiver(1.35, 56, .30), .35, .85, [(.040, .32, .28), (.088, -.24, -.38)]),
    "remington-870": recoil((0, 105, -485), shoulder(.040, 90, 7.5), shoulder(2.8, 60, 7.5), shiver(1.0, 26, .45), shiver(2.6, 34, .38), .25, 1, []),
    "glock-18": recoil((0, 50, -172), shoulder(.020, 80, 12), shoulder(17, 40, 14), shiver(1.1, 26, .50), shiver(2.4, 32, .42), .30, .9, [(.040, .20, .05), (.085, -.30, -.10)]),
    "desert-eagle": recoil((0, 40, -190), shoulder(.030, 70, 11), shiver(27, 14, .60), shiver(1.6, 24, .50), shiver(3.6, 30, .42), .25, .9, [(.050, .20, .05), (.112, -.30, -.10)]),
}
