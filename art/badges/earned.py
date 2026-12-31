"""The badges you earn: twelve, each with a shape of its own."""
from levels import *
import bpy, os
from mathutils import Matrix, Vector
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../content/weapons/')
G = lambda: metal(GOLD, .14, .4, .9); S = lambda: metal(SILVER, .13, .4, .8); BL = lambda: metal((.01, .009, .01), .25, 0)
def model(name, mats, L, loc, rot, flip=1, depth=.5):
    """One of the game's own weapons, cast in metal: L long, seen from its side."""
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=P + name + '.glb'); new = [o for o in bpy.data.objects if o not in old]; ms = [o for o in new if o.type == 'MESH']; bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in ms for c in o.bound_box]; lo, hi = [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]; ext = [hi[i] - lo[i] for i in range(3)]; ax = max(range(3), key=lambda i: ext[i]); thin = min(range(3), key=lambda i: ext[i]); up = 3 - ax - thin; s = L / ext[ax]; R = Matrix(((0, 0, 0, 0),) * 4)
    R[0][ax] = s * flip; R[1][up] = s; R[2][thin] = s * depth; R[3][3] = 1; mid = Matrix.Translation(-Vector([(lo[i] + hi[i]) / 2 for i in range(3)])); T = Matrix.Translation(loc) @ Matrix.Rotation(rot, 4, 'Z') @ R @ mid
    for o in ms:
        w = T @ o.matrix_world; me = o.data.copy(); me.transform(w); 
        if w.determinant() < 0: me.flip_normals()
        me.materials.clear(); add(name, me, mats)
    for o in new: bpy.data.objects.remove(o)
def base(m, e, R=.86, n=48): ring(R, .12, .0, m, .11); disc(R - .10, .0, enamel(e, n), .05)
def draw(i):
    g, s = G(), S(); d = metal((.9, .48, .15), .2, .5, 1)
    if i == 'quick-draw':
        rays(20, 1.22, -.10, g, .07, .5, .80); base(g, (.42, .012, .015)); model('desert-eagle', s, 1.75, (.02, .03, .30), .72); model('desert-eagle', g, 1.75, (-.02, .03, .52), pi - .72 + pi, -1); star(5, .20, .085, .72, .08, gem((1, .05, .03), .3), loc=(0, .86)); tube(ngon(5, .23, pi / 2, .10), .024, .72, g, loc=(0, .86))
    elif i == 'posse':
        Q = smooth([(-.80, .72), (-.40, .80), (0, .98), (.40, .80), (.80, .72), (.84, .15), (.62, -.52), (0, -1.05), (-.62, -.52), (-.84, .15)], 8); plate([Q], 0, .13, g, .04, 3); plate([[(x * .87, y * .87) for x, y in Q]], .12, .03, enamel((.01, .05, .22), 40), .006); tube([(x * .87, y * .87) for x, y in Q], .02, .14, g)
        star(5, .50, .20, .16, .16, g, loc=(0, -.20), base=.05)
        for j in range(5): a = pi / 2 + (j - 2) * .52; star(5, .17, .07, .16, .08, s, loc=(.66 * cos(a), -.10 + .66 * sin(a)), base=.04)
        laurel(6, -.06, g, .98, span=2.0, L=.30)
    elif i == 'bullseye':
        w, r = enamel((.80, .76, .66), 0, .1), enamel((.50, .012, .015), 0, .2); ring(1.0, .11, .0, s, .12); disc(.90, .0, r, .05); disc(.68, .05, w, .03); disc(.46, .08, r, .03); tube(ngon(80, .68), .018, .085, s); tube(ngon(80, .46), .018, .115, s)
        for j in range(4): a = j * pi / 2; leaf(1.36 * cos(a), 1.36 * sin(a), a + pi, 1.02, .085, .14, g, .12, tip=.7)
        jewel(0, 0, .16, .17, gem((1, .03, .03), .5), g, 10)
    elif i == 'close-shave':
        ring(.90, .10, .0, g, .10); disc(.81, .0, enamel((.20, .02, .36), 40), .05); model('karambit', s, 2.45, (.12, .40, .30), .0); model('karambit', g, 2.45, (-.12, -.40, .30), pi); jewel(0, 0, .30, .15, gem((.5, .06, 1), .4), g, 8)
    elif i == 'old-school':
        T = 16; Q = []
        for j in range(T):
            for f, r in ((-.32, .86), (-.2, 1.02), (.2, 1.02), (.32, .86)): a = tau * (j + f) / T; Q.append((r * cos(a), r * sin(a)))
        plate([Q, ngon(60, .66)[::-1]], 0, .13, metal(BRASS, .22, .6, 1), .03, 3); disc(.70, -.02, enamel((.015, .17, .08), 40), .05); tube(ngon(80, .66), .024, .12, g); model('mallet', g, 1.9, (0, .02, .30), .80, depth=.7); model('mallet', d, 1.9, (0, .02, .55), pi - .80, -1, depth=.7)
    elif i == 'last-second':
        ring(.92, .15, .0, g, .14); disc(.80, .0, enamel((.80, .76, .66), 0, .1), .06); tube(ngon(40, .15), .04, .06, g, loc=(0, 1.16)); plate([[(-.09, .88), (.09, .88), (.11, 1.04), (-.11, 1.04)]], .0, .16, g, .03, 3)
        for j in range(12): a = pi / 2 - tau * j / 12; plate([[(-.075, -.018 - .014 * (j % 3 == 0)), (.075, -.018 - .014 * (j % 3 == 0)), (.075, .018 + .014 * (j % 3 == 0)), (-.075, .018 + .014 * (j % 3 == 0))]], .06, .03, BL(), .005, loc=(.66 * cos(a), .66 * sin(a)), rot=a) if j else None
        jewel(0, .66, .07, .10, gem((1, .03, .03), .5), g); plate([[(0, 0), (-.13, .0), (0, .52), (.0, .52), (.13, 0)][1:4] + [(.13, 0)]], .10, .04, BL(), .01, rot=.52); leaf(0, 0, pi / 2 + .52, .60, .06, .12, d, .05); leaf(0, 0, pi / 2 + .04, .44, .075, .10, g, .05); ball(0, 0, .14, .075, g); rays(12, 1.24, -.12, d, .08, .5, 1, pi / 2 + pi / 12)
    elif i == 'last-standing':
        rays(24, 1.24, -.10, g, .06, .5, .84); ring(.90, .10, .0, g, .11); disc(.82, .0, enamel((.95, .30, .03), 30, .75, .05), .05); e = enamel((.02, .34, .12), 0, .1)
        C = [(-.13, -.74), (-.13, -.16), (-.30, -.16), (-.30, .16), (-.36, .22), (-.42, .22), (-.48, .16), (-.48, -.22), (-.40, -.34), (-.13, -.34)]; Q = [(-.15, -.72), (-.15, -.26), (-.27, -.26), (-.27, .12), (-.37, .22), (-.47, .12), (-.47, -.32), (-.36, -.46), (-.15, -.46)]
        O = [(-.16, -.74), (-.16, -.34), (-.30, -.34), (-.30, .08), (-.395, .18), (-.49, .08), (-.49, -.42), (-.40, -.52), (-.16, -.52)]
        body = smooth([(-.17, -.76), (-.17, -.30), (-.30, -.28), (-.31, .10), (-.41, .21), (-.52, .10), (-.52, -.34), (-.40, -.50), (-.18, -.50 + .02)][:1] + [(-.17, -.40), (-.36, -.40), (-.50, -.28), (-.52, .08), (-.42, .20), (-.32, .08), (-.30, -.14), (-.17, -.18), (-.17, .52), (0, .74), (.17, .52), (.17, .04), (.30, .08), (.32, .30), (.42, .42), (.52, .30), (.50, -.06), (.36, -.18), (.17, -.18), (.17, -.76)], 5); puff(body, .06, .20, e, soft=.17, res=300); tube(body, .026, .075, g)
        for x in (-.07, .07): tube([(x, -.66), (x, .55)], .012, .245, g, closed=False)
        P2 = smooth([(-.70, -.62), (-.3, -.70), (0, -.66), (.35, -.72), (.70, -.60), (.52, -.86), (0, -1.0), (-.52, -.86)], 6); puff(P2, .10, .12, d, soft=.14); jewel(0, .80, .20, .09, gem((1, .15, .35), .4), g)
    elif i == 'nerves':
        E1 = smooth([(-1.12, .0), (-.62, .42), (0, .60), (.62, .42), (1.12, 0), (.62, -.42), (0, -.60), (-.62, -.42)], 8); plate([E1], .0, .13, g, .04, 3); E2 = [(x * .86, y * .80) for x, y in E1]; plate([E2], .12, .03, enamel((.82, .80, .74), 0, .15), .006); tube(E2, .02, .14, g)
        ring(.50, .08, .14, g, .08); disc(.44, .14, enamel((.02, .16, .62), 26, .2), .05, .05); disc(.20, .22, BL(), .04, .03); ball(-.13, .17, .28, .055, metal((1, 1, 1), .1, 0))
        for j in range(9): a = pi / 2 + (j - 4) * .30; leaf(.95 * cos(a), .52 * sin(a) + .02, a, .46 - .03 * abs(j - 4), .065, -.04, g, .07, tip=.7)
        for j in range(5): a = -pi / 2 + (j - 2) * .34; leaf(.80 * cos(a), .52 * sin(a), a, .26, .05, -.04, d, .06, tip=.7)
    elif i == 'close-call':
        H = smooth([(0, .52), (.26, .80), (.62, .82), (.88, .52), (.82, .10), (.46, -.40), (0, -.86), (-.46, -.40), (-.82, .10), (-.88, .52), (-.62, .82), (-.26, .80)], 7); wing(5, -.10, s, .74); puff(H, .02, .30, enamel((.62, .008, .02), 0, .25), soft=.34, res=320); tube(H, .055, .05, g)
        disc(.13, .28, BL(), .05, loc=(.20, .20)); tube(ngon(24, .135), .03, .335, s, loc=(.20, .20))
        for A in ([(.20, .33), (.13, .46), (.22, .56), (.16, .70)], [(.09, .13), (-.08, .08), (-.16, -.06), (-.34, -.10)], [(.28, .10), (.36, -.04), (.30, -.16), (.38, -.28)], [(.17, .07), (.12, -.10), (.18, -.22)]): tube([(x, y, .30 - .28 * max(0, hypot(x, y - .05) - .25) ** 1.3) for x, y in A], .014, .035, BL(), closed=False)
    elif i == 'fox':
        c, w, k = metal((.95, .34, .08), .2, .3, .6), enamel((.90, .84, .74), 0, .1), BL(); V = dict(et=(.70, 1.02, 0), eo=(.80, .28, 0), ei=(.20, .50, .10), ch=(.98, -.10, 0), fo=(0, .42, .20), br=(0, -.12, .42), ey=(.38, .10, .22), jw=(.42, -.60, .02), ns=(0, -.80, .30), nt=(.13, -.70, .26), em=(.56, .44, .12)); M_ = lambda p, sx: (sx * p[0], p[1], p[2] + .06)
        for sx in (-1, 1):
            for T, mt in [(('et', 'eo', 'em'), c), (('et', 'em', 'ei'), k), (('eo', 'ey', 'em'), c), (('em', 'ey', 'ei'), c), (('ei', 'ey', 'fo'), c), (('fo', 'ey', 'br'), c), (('eo', 'ch', 'ey'), c), (('ch', 'jw', 'ey'), w), (('ey', 'jw', 'nt'), w), (('ey', 'nt', 'br'), c), (('jw', 'ns', 'nt'), w), (('nt', 'ns', 'br'), k)]:
                v = [M_(V[q], sx) for q in T]; mesh(v, [(0, 1, 2) if (v[1][0] - v[0][0]) * (v[2][1] - v[0][1]) - (v[1][1] - v[0][1]) * (v[2][0] - v[0][0]) > 0 else (0, 2, 1)], mt)
            tube([M_(V[q], sx) for q in ('fo', 'ei', 'et', 'eo', 'ch', 'jw', 'ns')], .030, .0, g, closed=False); tube([M_(V['br'], sx), M_(V['ey'], sx), M_(V['eo'], sx)], .012, .012, g, closed=False); tube([M_(V[q], sx) for q in ('ch', 'ey', 'nt')], .012, .012, g, closed=False)
            Q = smooth([(sx * a, b) for a, b in [(.22, .02), (.36, .12), (.52, .14), (.42, .0), (.30, -.04)]], 5); puff(Q, .27, .06, gem((1, .62, .02), .6), soft=.06); tube(Q, .014, .285, k); ball(sx * .37, .06, .31, .035, k)
        rays(18, 1.30, -.14, d, .07, .4, .82)
    elif i == 'ghost':
        ring(.98, .12, .0, s, .12); disc(.88, .0, enamel((.12, .03, .34), 40, .5), .05); [star(4, .10, .03, .06, .05, s, loc=q) for q in [(-.62, .30), (.64, .10), (-.52, -.44), (.50, .56)]]
        B = smooth([(-.44, -.62), (-.46, .10), (-.30, .46), (0, .58), (.30, .46), (.46, .10), (.44, -.62), (.29, -.48), (.15, -.66), (0, -.50), (-.15, -.66), (-.29, -.48)], 7); puff(B, .08, .26, metal((.93, .95, 1.0), .2, 0, .3), soft=.30, res=320); tube(B, .022, .09, s)
        for sx in (-1, 1): puff(smooth([(sx * .16 + .085 * cos(a), .06 + .125 * sin(a)) for a in [tau * j / 10 for j in range(10)]], 3), .335, .03, BL(), soft=.07); ball(sx * .16 - .03, .11, .37, .022, s)
        puff(smooth([(.07 * cos(a), -.19 + .055 * sin(a)) for a in [tau * j / 10 for j in range(10)]], 3), .335, .03, BL(), soft=.05); hat(0, .46, 1.12, .34, g, gem((.5, .1, 1), .4))
    elif i == 'bounty':
        b = metal((.95, .90, .82), .24, .3, 1.1); horns(3, .10, b, g); K = smooth([(-.36, .46), (0, .54), (.36, .46), (.56, .22), (.42, .0), (.32, -.34), (.27, -.78), (.12, -.98), (-.12, -.98), (-.27, -.78), (-.32, -.34), (-.42, .0), (-.56, .22)], 7); puff(K, .10, .30, b, soft=.26, res=320); tube(K, .024, .11, g); tube([(-.80, .12), (.80, .12)], .15, .02, b, closed=False)
        for sx in (-1, 1):
            puff(smooth([(sx * a, c) for a, c in [(.16, .06), (.30, .17), (.40, .08), (.33, -.08), (.20, -.10)]], 5), .36, .02, BL(), soft=.06); jewel(sx * .29, .035, .375, .075, gem((1, .05, .02), .7)); puff(smooth([(sx * a, c) for a, c in [(.05, -.72), (.12, -.62), (.16, -.76), (.10, -.86)]], 5), .345, .02, BL(), soft=.05)
        star(5, .17, .07, .39, .08, g, loc=(0, .30), base=.03); rays(22, 1.28, -.16, d, .07, .4, .84)
SCALE = 2.95
