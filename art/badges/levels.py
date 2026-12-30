"""The forty level badges: one sheriff's star that grows. Eight ranks, five steps each."""
from kit import *
IRON, COPPER, BRASS, SILVER, GOLD, BLUED, WHITE, BLACK = (.24, .225, .22), (.80, .36, .20), (.78, .52, .20), (.82, .84, .88), (1.0, .66, .20), (.10, .16, .34), (.95, .93, .90), (.035, .032, .04)
HAT = smooth([(-.62, .02), (-.50, -.10), (-.22, -.17), (0, -.185), (.22, -.17), (.50, -.10), (.62, .02), (.44, .00), (.30, .03), (.235, .25), (.13, .335), (0, .27), (-.13, .335), (-.235, .25), (-.30, .03), (-.44, .00)], 8)
def hat(x, y, s, z, m, band):
    P = [(x + s * a, y + s * b) for a, b in HAT]; puff(P, z, .11 * s + .03, m, soft=.12 * s); tube(P, .018 * s + .004, z + .012, m)
    tube(smooth([(x + s * a, y + s * b) for a, b in [(-.285, .055), (-.15, .015), (0, .0), (.15, .015), (.285, .055)]], 6, False), .026 * s, z + .105 * s, band, closed=False)
def laurel(k, z, m, R=1.0, span=2.25, L=.30, W=.07):
    """Two branches from the bottom, k pairs of leaves each."""
    for side in (-1, 1):
        pts = [(R * cos(-pi / 2 + side * (.12 + span * i / 7 * j / 20 * 1)), R * sin(-pi / 2 + side * (.12 + span * i / 7 * j / 20))) for i in [k - .3] for j in range(21)]; tube(pts, .018, z + .02, m, closed=False)
        for i in range(k):
            a = -pi / 2 + side * (.16 + span * i / 7); x, y = R * cos(a), R * sin(a); t = a + side * pi / 2
            leaf(x, y, t - side * .62, L, W, z + .015, m, .07, tip=.8); leaf(x, y, t + side * .42, L * .8, W * .9, z + .01, m, .07, tip=.8); leaf(x, y, t - side * .08, L * .95, W * .9, z + .03, m, .08, tip=.8)
def wing(k, z, m, R=.62):
    for side in (-1, 1):
        for i in range(k):
            a = .74 - i * .215; L = .88 - .07 * i; x = R * cos(a * .8); y = R * sin(a * .8) - .02
            leaf(side * x, y, a if side > 0 else pi - a, L, .098, z + .014 * i, m, .08, bend=-.12 * side, tip=1.3)
        for i in range(max(0, k - 1)):
            a = .66 - i * .24; x = R * cos(a * .8); y = R * sin(a * .8) - .03
            leaf(side * x, y, a if side > 0 else pi - a, .50 - .03 * i, .085, z + .10 + .012 * i, m, .07, bend=-.12 * side, tip=1.2)
def horns(k, z, m, tipm):
    g = 1 + .035 * k; f = .46 + .108 * k
    for sd in (-1, 1):
        P = smooth([(.74, .10), (.95, .08), (1.16 * min(g, 1.12), .20), (1.30 * min(g, 1.09), .48 * g), (1.25 * min(g, 1.10), .82 * g)], 9, False); P = [(.74 + (x - .74) * f, .10 + (y - .10) * f) for x, y in P]; n = len(P); cut = int(n * .72)
        tube([(sd * x, y) for x, y in P[:cut + 1]], .15, z, m, closed=False, taper=[1 - .82 * i / n for i in range(cut + 1)]); tube([(sd * x, y) for x, y in P[cut:]], .15, z, tipm, closed=False, taper=[max(.02, 1.04 - .82 * i / n - .22 * ((i - cut) / (n - cut)) ** 2) for i in range(cut, n)])
        for i in (int(n * .22), cut): x, y = P[i]; dx, dy = P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]; q = hypot(dx, dy); r = .15 * (1 - .82 * i / n) * 1.12; tube([(sd * (x - dy / q * r * cos(u)), y + dx / q * r * cos(u), r * sin(u)) for u in [tau * j / 24 for j in range(24)]], .022, z, tipm)
def rays(n, R, z, m, w=.045, r0=.6, alt=1, rot=pi / 2):
    for i in range(n): L = (R if i % 2 == 0 else R * alt) - r0; a = rot + tau * i / n; leaf(r0 * cos(a), r0 * sin(a), a, L, w, z, m, .05, tip=.9)
def core(R, m, inner, balls, n=6, face=None, num=None, ink=None, size=.40):
    """The star that every level shares, with the number on it."""
    o = ngon(n, R, pi / 2, R * .60); plate([o], .10, .10, m, .03); star(n, R * .82, R * .49, .20, .13, inner)
    if balls:
        for x, y in ngon(n, R * 1.02, pi / 2): ball(x, y, .16, balls, m)
    if face: disc(R * .54, .24, face, .08); tube(ngon(64, R * .54), .026, .32, m)
    if num is not None: number(num, size * 1.28, .32 if face else .30, ink or m, .09, .012)
def level(n):
    t, k = (n - 1) // 5, (n - 1) % 5 + 1; M = lambda c, r=.2, w=.5, o=.6: metal(c, r, w, o)
    if t == 0:                                             # 1 to 5: worn iron, a bare star.
        m = M(IRON, .42, 1, 1.2); core(.78 + .02 * k, m, M((.27, .25, .24), .5, 1, 1.2), .055 + .012 * k if k > 1 else 0, face=M((.20, .185, .18), .5, 1) if k > 2 else None, num=n, ink=metal((.75, .73, .70), .16, 0, .2), size=.44)
        if k > 3: rope(.86 * .54, .022, .335, m, 48)
        if k > 4: tube(ngon(6, .84, pi / 2, .84 * .62), .02, .21, M((.70, .68, .66), .3))
    elif t == 1:                                           # 6 to 10: copper, a ring closes around the star.
        m = M(COPPER, .28, .8, 1); d = M((.42, .17, .10), .4, 1, 1); ring(.98, .15, 0, m, .10); core(.80, m, d, 0, face=enamel((.16, .05, .03), 0), num=n, ink=metal((1, .75, .55), .16, 0, .2), size=.38)
        if k > 1: rope(.98, .024, .06, m, 84)
        if k > 2: disc(.85, .0, enamel((.20, .045, .02), 40), .04); tube(ngon(6, .74, pi / 2, .74 * .6), .017, .21, M((1, .72, .5)))
        if k > 3: [ball(*p, .11, .046, M((1, .74, .52), .2)) for p in ngon(18, .905, pi / 18)]
        if k > 4: [ball(x, y, .17, .085, M((1, .6, .4), .2)) for x, y in ngon(6, .84, pi / 2)]
    elif t == 2:                                           # 11 to 15: brass, a wreath grows up both sides.
        m = M(BRASS, .22, .6, .9); laurel(k + 1, -.03, m, .92); ring(.82, .09, .0, m, .10); disc(.76, .0, enamel((.02, .20, .09), 36), .05); core(.72, m, M((.95, .70, .32), .22), .06, face=enamel((.015, .12, .055), 0), num=n, ink=metal((1, .85, .5), .16, 0, .2), size=.35)
    elif t == 3:                                           # 16 to 20: silver, cartridges fan out behind.
        m = M(SILVER, .13, .4, .8); b, c = M((.86, .60, .24), .2), M((.85, .40, .24), .2); K = 4 + 2 * k; ring(.84, .10, .02, m, .11); disc(.77, .02, enamel((.01, .07, .30), 48), .05); core(.74, m, M((.9, .92, .96), .16), .062, face=enamel((.008, .045, .2), 0), num=n, ink=metal(SILVER, .14, 0, .2), size=.35)
        for i in range(K): a = pi / 2 + tau * (i + .5) / K; bullet(.80 * cos(a), .80 * sin(a), a, .52, .03, b, c, .072)
        rope(.845, .018, .115, m, 80)
    elif t == 4:                                           # 21 to 25: gold, a sunburst.
        m = M(GOLD, .16, .4, .9); N = 12 if k == 1 else 24; rays(N, 1.0 + .06 * k, -.03, m, .055 if k > 1 else .08, .55, 1 if k == 1 else .84)
        if k > 2: rays(N, .92 + .04 * k, -.06, M((.95, .5, .14), .22), .04, .55, 1, pi / 2 + pi / N)
        ring(.80, .09, .0, m, .11); disc(.74, .0, enamel((.42, .012, .015), 48), .05); core(.72, m, M((1, .74, .3), .14), .065, face=enamel((.28, .006, .01), 0), num=n, ink=metal((1, .8, .42), .16, 0, .2), size=.35)
        if k > 3: [jewel(x, y, .19, .075, gem((.8, .02, .03)), m) for x, y in ngon(6, .735, pi / 2)]
        if k > 4: rope(.80, .02, .11, m, 76)
    elif t == 5:                                           # 26 to 30: gold on blued steel, wings spread.
        m = M(GOLD, .15, .4, .9); s = M(BLUED, .18, .4, .6); wing(k + 2, -.10, m); ring(.80, .16, .0, s, .10); tube(ngon(96, .80), .026, .05, m); tube(ngon(96, .64), .020, .09, m); disc(.66, .0, enamel((.10, .015, .30), 48), .05); core(.70, m, M((1, .74, .3), .14), .06, face=enamel((.06, .008, .2), 0), num=n, ink=metal((1, .8, .42), .16, 0, .2), size=.34)
        [ball(*p, .10, .028, m) for p in ngon(20, .72, pi / 20)]
        if k > 2: jewel(0, .72, .16, .085, gem((.36, .06, .9)), m)
        if k > 4: laurel(3, .04, m, .88, L=.24, W=.055)
    elif t == 6:                                           # 31 to 35: white gold, long horns and stones.
        m = M(WHITE, .12, .3, .8); g = M(GOLD, .15, .4, .9)
        horns(k, .02, m, g)
        rays(16, .98, -.07, g, .07, .5, .84); ring(.80, .10, .0, m, .12); disc(.73, .0, enamel((.0, .22, .26), 48), .05); core(.74, g, m, .0, face=enamel((.0, .13, .16), 0), num=n, ink=metal(GOLD, .14, 0, .2), size=.35)
        for i, (x, y) in enumerate(ngon(6, .76, pi / 2)): jewel(x, y, .16, .085 if i < k + 1 else .05, gem((.02, .75, .78)) if i < k + 1 else m, g)
        if k > 4: rope(.80, .02, .125, g, 76)
    else:                                                  # 36 to 40: black and gold, everything, and the hat at the very top.
        m = M(GOLD, .12, .3, .9); b = M(BLACK, .14, .3, .3); rays(28, 1.10 + .035 * k, -.08, m, .05, .5, .84); rays(28, 1.0 + .03 * k, -.10, b, .05, .5, 1, pi / 2 + pi / 28)
        if k > 1: wing(3 if k == 2 else 5, -.05, m, .60)
        if k > 3: laurel(5, .0, m, .88, L=.24, W=.055)
        ring(.80, .15, .0, b, .12); tube(ngon(96, .80), .028, .06, m); tube(ngon(96, .65), .022, .11, m); disc(.66, .0, enamel((.55, .10, .0), 48, glow=.10), .06); core(.70, m, M((1, .76, .34), .12), .0, face=b, num=n, ink=metal((1, .82, .45), .16, 0, .2), size=.35)
        fire = gem((1, .22, .02), .5)
        for i, (x, y) in enumerate(ngon(6, .72, pi / 2)): jewel(x, y, .17, .088, fire if i < 2 * k - 1 else b, m)
        [ball(*p, .12, .024, m) for p in ngon(30, .725, pi / 30)]
        if k > 4: hat(0, .80, .95, .22, m, fire)
SCALE = 2.9
