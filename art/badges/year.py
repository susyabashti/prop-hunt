"""The badge of the year: the lid of a golden barrel, with somebody looking out. Drawn as '2027-3' for the third time in 2027."""
from levels import *
STONE = [((.85, .88, .95), .12), ((.02, .70, .22), .3), ((.04, .22, 1), .4), ((.45, .06, 1), .4), ((1, .02, .04), .4)]
def draw(i):
    year, k = i.split('-'); k = int(k); m, d = metal(GOLD, .13, .4, .9), metal((.86, .46, .14), .2, .5, 1); c, glow = STONE[k - 1]; st = gem(c, glow); en = enamel(tuple(x * .45 for x in c), 48, glow=.03)
    rays(32, 1.34, -.14, m, .055, .6, .86); rays(32, 1.20, -.18, d, .05, .6, 1, pi / 2 + pi / 32); laurel(7, -.02, m, 1.0, span=2.2, L=.32, W=.08)
    ring(.99, .17, .0, m, .13); disc(.86, .0, en, .05); [ball(*p, .2, .032, d) for p in ngon(16, .905, pi / 16)]
    # Five planks, cut by the lid's edge, with a slot to look out of.
    R, W = .74, .74 * 2 / 5
    for j in range(5):
        x0, x1 = -R + j * W + .008, -R + (j + 1) * W - .008; top = [(x, (R * R - x * x) ** .5) for x in [x0 + (x1 - x0) * q / 8 for q in range(9)]]
        plate([[(x, min(y, 9)) for x, y in top] + [(x1, .30), (x0, .30)]], .05, .13, d if j % 2 else m, .02, 3) if min(p[1] for p in top) > .32 else None
        plate([[(x0, .04), (x1, .04)] + [(x, -y) for x, y in top[::-1]]], .05, .13, d if j % 2 else m, .02, 3)
    plate([[(-.66, .01), (.66, .01), (.62, .33), (-.62, .33)]], .04, .03, metal((.01, .008, .008), .5, 0), .005)
    tube([(-.72, .335), (.72, .335)], .03, .19, m, closed=False); tube([(-.74, .01), (.74, .01)], .03, .19, m, closed=False)
    for sx in (-1, 1):
        P = smooth([(sx * .25 + a, .165 + b) for a, b in [(-.17, .03), (-.08, .10), (.06, .11), (.17, .05), (.10, -.10), (-.06, -.11)]], 6); puff(P, .08, .09, st, soft=.12); tube(P, .012, .085, m)
        plate([ngon(20, .042, 0)], .165, .02, metal((.01, .008, .008), .3, 0), .004, loc=(sx * .25 + .05, .165)); ball(sx * .25 - .03, .205, .165, .02, metal((1, 1, 1), .1, 0))
    hat(0, .80, 1.28, .25, m, st)
    P = [(-.62, -.62), (.62, -.62), (.70, -.76), (.62, -.90), (-.62, -.90), (-.70, -.76)]; plate([P], .16, .10, m, .025, 3); plate([[(x * .93, -.76 + (y + .76) * .78) for x, y in P]], .25, .02, enamel(tuple(x * .10 for x in c), 0), .004); number(year, .33, .265, metal((1, .86, .5), .15, 0, .2), .05, .008, loc=(0, -.76))
    for j in range(k): star(5, .13, .055, .20, .07, st, loc=((j - (k - 1) / 2) * .27, -1.05 + .035 * abs(j - (k - 1) / 2)), base=.05); 
    for j in range(k): tube(ngon(5, .15, pi / 2, .065), .016, .20, m, loc=((j - (k - 1) / 2) * .27, -1.05 + .035 * abs(j - (k - 1) / 2)))
SCALE = 2.95
