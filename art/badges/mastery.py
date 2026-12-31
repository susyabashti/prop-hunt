"""The weapon level badge: one horseshoe for every weapon. Four metals, five nails."""
from levels import *
def shoe(R, r, gap, top):
    a0 = pi / 2 + gap; out = [(R * cos(a0 + (tau - 2 * gap) * i / 60), R * 1.06 * sin(a0 + (tau - 2 * gap) * i / 60)) for i in range(61)]; g2 = gap * 1.12; inn = [(r * cos(a0 + .02 + (tau - 2 * gap - .04) * i / 60), r * 1.10 * sin(a0 + .02 + (tau - 2 * gap - .04) * i / 60)) for i in range(61)]
    return out, inn
def level(n):
    t, k = (n - 1) // 4 if False else (n - 1) // 5, (n - 1) % 5 + 1; M = metal
    m = [M(IRON, .36, 1, 1.1), M(BRASS, .2, .6, .9), M(SILVER, .13, .4, .8), M(GOLD, .13, .4, .9)][t]; e = [M((.12, .11, .11), .5, 1, 1), enamel((.02, .20, .09), 0), enamel((.01, .07, .32), 0), enamel((.45, .012, .015), 0)][t]
    stud = [M((.8, .78, .75), .2, 0, .3), gem((.05, .75, .25), .25), gem((.10, .35, 1), .3), gem((.95, .03, .04), .35)][t]; g = M(GOLD, .15, .4, .9)
    out, inn = shoe(.95, .56, .40, 0); plate([out + inn[::-1]], .0, .15, m, .035, 3)
    o2, i2 = shoe(.835, .675, .47, 0); plate([o2 + i2[::-1]], .135, .03, e, .006); tube(o2 + i2[::-1], .012, .16, m)
    if t >= 1:
        b, c = M((.86, .60, .24), .2), M((.85, .40, .24), .2)
        for sx in (-1, 1): bullet(-sx * .92, -.92, pi / 2 - sx * .78, 2.6, -.20, b, c, .15)
    if t >= 2: laurel(6, -.10, M(SILVER if t == 2 else GOLD, .15, .4, .9), 1.05, span=2.4, L=.30)
    if t >= 3: rays(26, 1.42, -.2, g, .06, .5, .84); rays(26, 1.28, -.24, M((.95, .45, .12), .2), .05, .5, 1, pi / 2 + pi / 26)
    for i, a in enumerate([-pi / 2, -pi / 2 - .95, -pi / 2 + .95, -pi / 2 - 1.85, -pi / 2 + 1.85]):
        x, y = .755 * cos(a), .755 * 1.08 * sin(a)
        if i < k: jewel(x, y, .16, .088, stud, m, 8, .5)
        else: disc(.05, .15, M((.02, .02, .02), .6), .02, loc=(x, y))
    disc(.44, .02, [M((.11, .10, .10), .5, 1), enamel((.012, .10, .05), 0), enamel((.008, .045, .2), 0), enamel((.28, .006, .01), 0)][t], .06); tube(ngon(80, .44), .03, .08, m); number(n, .66 if n < 10 else .58, .08, M([(.8, .78, .75), (1, .85, .5), SILVER, (1, .8, .42)][t], .15, 0, .2), .09, .012)
SCALE = 3.05
