"""What a level's badge sits in when it is reached: a heavy steel seat, and the brass collar in it that turns and locks."""
from kit import *
SCALE = 2.5
GUN, EDGE, BRASS, DARK = (.115, .12, .135), (.40, .41, .44), (.80, .50, .19), (.035, .034, .04)


def draw(part):
    if part == 'seat':
        m, e, d = metal(GUN, .30, .7, 1.1), metal(EDGE, .20, .6, .9), metal(DARK, .42, .8, 1.2)
        # From the outside in: a chamfered flange, a step down, a wall, and a dark turned floor.
        lathe([(1.20, 0), (1.20, .07), (1.165, .11), (.985, .11), (.965, .09), (.965, .03)], m, 0, 200)
        lathe([(1.166, .108), (1.160, .118), (1.140, .118), (1.134, .108)], e, 0, 200)
        lathe([(.985, .10), (.978, .125), (.955, .125), (.945, .10), (.94, -.10)], e, 0, 200)
        lathe([(.95, -.10)] + [(.95 - .05 * i, -.10 - .012 * (i % 2)) for i in range(1, 19)] + [(0, -.10)], d, 0, 200, smooth=False)
        for i in range(48):                        # Marks around the edge, as on a dial.
            a = tau * i / 48; r0, r1 = (1.02, 1.115) if i % 6 == 0 else (1.075, 1.115); w = .006
            mesh([(r0, -w, 0), (r1, -w, 0), (r1, w, 0), (r0, w, 0)], [(0, 1, 2, 3)], metal(BRASS, .2, .3, .2), 'mark', (0, 0, .113), a)
        for i in range(8):                         # Bolts.
            a = tau * (i + .5) / 8; x, y = 1.055 * cos(a), 1.055 * sin(a)
            lathe([(.058, 0), (.058, .012), (.050, .016), (0, .016)], d, .108, 40, (x, y)); plate([ngon(6, .042, i * .7)], .12, .045, e, .006, loc=(x, y))
    else:                                          # The collar. Four lugs hold the badge.
        m = metal(BRASS, .20, .6, .9)
        lathe([(.935, 0), (.935, .10), (.915, .13), (.85, .13), (.83, .10), (.83, 0)], m, 0, 200)
        rope(.882, .016, .135, m, 120)
        for i in range(4):
            a = pi / 4 + tau * i / 4; ca, sa = cos(a), sin(a)
            P = [(.80, -.105), (.945, -.13), (.945, .13), (.80, .105)]
            plate([[(x * ca - y * sa, x * sa + y * ca) for x, y in P]], .07, .12, m, .016); x, y = .872 * ca, .872 * sa
            lathe([(.040, 0), (.040, .02), (.028, .03), (0, .03)], metal(GUN, .25, .5), .185, 40, (x, y))
