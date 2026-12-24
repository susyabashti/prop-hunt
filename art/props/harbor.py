"""Map 3: Golden-hour harbor tavern and pier. 19 props."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from kit import materials as M
from kit.bits import cooper, folded_cloth, handle_arc, scatter_ball
from kit.catalog import prop
from kit.shapes import (TAU, V, ball, beam, bolt, box, carve, circle, curve, cyl, group, hoop, lathe, leaf, melt, moved,
                        part, plate, ring, rng, rope, rounded, sheet, smooth2d, tube)

MAP = "harbor"
iron, brass, oak, timber, steel = M.iron, M.brass, M.oak, M.timber, M.steel
INK = "#2b1d16"
HEMP = "#cda770"


def hemp(scale=1.0):
    return M.fibre(HEMP, .88, scale=scale)


def letters(text, size, depth, mat, loc, rot):
    """Raised lettering, cut from the same rounded sheet as everything else."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.extrude, cu.bevel_depth = text, size, depth / 2, depth * .18
    cu.align_x, cu.align_y, cu.offset = "CENTER", "CENTER", size * .022
    cu.resolution_u = 4
    o = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return part(bm, mat, loc, rot, axis_seams=True)


def fish(L, back, belly, loc, rot, curl=.12):
    """A plump silver fish, nose along +X."""
    def skin(g, S):
        x, y, z = g.split(g.p)
        n = g.noise(g.p, 26.0, 2.0)
        col = g.mix(belly, back, g.step(-.10 * L, .06 * L, g.add(z, g.mul(g.sub(n, .5), .03))))
        bars = g.mul(g.step(.1, .8, g.sin(g.add(g.mul(x, 46.0 / L * .5), g.mul(n, 3.0)))), g.step(.01 * L, .08 * L, z))
        col = g.mix(col, "#16323f", g.mul(bars, .55))
        sc = g.cells(g.p, 58.0 / L * .5, "F1")
        eye = g.length(g.sub(x, .365 * L), g.sub(z, .030 * L))
        col = g.mix(col, "#f7e2a0", g.step(.030 * L, .027 * L, eye))
        col = g.mix(col, "#141014", g.step(.018 * L, .015 * L, eye))
        gill = g.mul(g.step(.010 * L, .004 * L, g.absolute(g.sub(g.length(g.sub(x, .42 * L), z), .20 * L))), g.step(.30 * L, .28 * L, x))
        col = g.mix(col, "#8a3a3a", g.mul(gill, .7))
        M.finish(g, S, col, .24, .35, g.mul(sc, -.35), .35, None, crease_amount=.4, coat=.5)

    m = M.Recipe("Fish", skin, {})

    def bend(p):
        t = p.x / L
        return V(p.x, p.y + curl * L * t * t, p.z + curl * .35 * L * t * t)

    def make():
        ob = ball(1, m, scale=(.5 * L, .095 * L, .155 * L), sub=3, raw=True,
                  shape=lambda v: V(v.x, v.y * (1 - .55 * max(0, -v.x) ** 1.4), v.z * (1 - .62 * max(0, -v.x) ** 1.3)), bend=bend)
        for up in (1, -1):
            plate(smooth2d([(-.44 * L, 0), (-.50 * L, up * .05 * L), (-.63 * L, up * .155 * L), (-.60 * L, up * .055 * L), (-.55 * L, 0)], 3), .018 * L,
                  M.smooth(back, .35, coat=.4), rot=(90, 0, 0), bevel=.004 * L, bend=lambda p: V(p.x, p.y, p.z) + V(0, 0, -curl * L * .27))
        plate(smooth2d([(-.13 * L, .13 * L), (.06 * L, .14 * L), (.02 * L, .215 * L), (-.10 * L, .195 * L)], 3), .014 * L, M.smooth(back, .35, coat=.4), rot=(90, 0, 0), bevel=.003 * L)
        for s in (-1, 1):
            leaf(M.smooth(belly, .3, coat=.4), .15 * L, .08 * L, (.16 * L, s * .090 * L, -.03 * L), (-12, 0, 100 if s > 0 else 80), curl=.1)
    return moved(group(make), loc, rot)


# ================================================================== tier 1


@prop(MAP, 1, "ship-anchor", "Iron ship anchor", 200,
      "Forged iron with a timber stock, worn bright edges and a wrap of hemp rope.",
      "Instantly recognised, so use the chandler's yard where anchors are stacked.", "box", "metal", yaw=26)
def ship_anchor():
    ir = iron(tarnish=.75)
    box(.115, .115, 1.18, ir, (0, 0, .72), bevel=.026, seg=3, taper=(.78, .78), cuts=(0, 0, 3))
    for s in (-1, 1):  # curved arms
        P = curve([(0, 0, .13), (s * .20, 0, .155), (s * .38, 0, .27), (s * .50, 0, .47)], 6)
        tube(P, .078, ir, radii=[1.25 - .55 * i / (len(P) - 1) for i in range(len(P))], flat=.86, seg=14)
        fl = [(-.145, -.14), (0, -.19), (.145, -.14), (.105, .06), (0, .225), (-.105, .06)]
        moved(group(lambda: plate(fl, .040, ir, bevel=.013, seg=3)), (s * .47, 0, .47), (0, s * 90 - s * 24, 90))
    ball(1, ir, (0, 0, .125), scale=(.115, .088, .105), sub=3)
    wood = oak("#8a5a32", rough=.65)
    for s in (-1, 1):  # stock, tapering to the ends
        box(.62, .125, .125, wood, (s * .30, 0, 1.17), bevel=.026, seg=3, wonk=.05, cuts=(4, 0, 0),
            bend=lambda p, s=s: V(p.x, p.y * (1 - .26 * max(0, s * p.x + .31) / .62), p.z * (1 - .26 * max(0, s * p.x + .31) / .62) - .03 * ((s * p.x + .31) / .62) ** 2))
        for x in (.16, .40):
            k = 1 - .26 * (x) / .62
            box(.058, .125 * k + .030, .125 * k + .030, ir, (s * x, 0, 1.17 - .03 * (x / .62) ** 2), bevel=.012, seg=3)
    moved(group(lambda: hoop(.105, .027, ir, n=36, seg=12)), (0, 0, 1.415), (90, 0, 28))
    ball(.062, ir, (0, 0, 1.315), sub=2)
    r = hemp()
    for k in range(4):
        rope([(math.cos(a) * .088, math.sin(a) * .088, .90 + k * .046 + .008 * math.sin(a)) for a in [TAU * i / 20 for i in range(20)]], .024, r, closed=True, pitch=.13)
    rope(curve([(.07, -.07, .90), (.14, -.12, .68), (.20, -.19, .40), (.23, -.26, .10), (.16, -.33, .028), (-.02, -.35, .026), (-.18, -.27, .026), (-.28, -.31, .026)], 6), .024, r, pitch=.13)


@prop(MAP, 1, "rum-cask", "Oak rum cask", 180,
      "Dark tarred oak lying in a timber cradle, with a branded lid and a wooden spigot.",
      "Rolls if you push off a slope. Stack beside others along the quay.", "box", yaw=56)
def rum_cask():
    R, H = .47, 1.12
    wood = oak("#9a5a2e", rough=.56)

    def lying():
        cooper(R, H, wood, iron(tarnish=.7), 14, lid_mat=oak("#b8783f"), hoop_at=(.09, .27, .73, .91))
    # Lid faces the front: turn the cask's axis to point along -Y, then +X for the long view
    moved(group(lying), (H / 2, 0, R + .20), (0, -90, 0))
    x = H / 2 - H * .055 + .030
    letters("RUM", .30, .016, M.smooth("#3a2018", .7, bump=1.0), (x, 0, R + .235), (90, 0, 90))
    letters("X X X", .115, .014, M.smooth("#3a2018", .7, bump=1.0), (x, 0, R + .045), (90, 0, 90))
    lathe(rounded([(0, 0), (.040, 0), (.034, .10, .008), (.024, .115), (0, .118)]), wood, (x, 0, R - .115), (0, 90, 0), seg=18)
    tube([(x + .085, 0, R - .06), (x + .085, 0, R - .17)], .016, oak("#6d3a20"), radii=[1.5, .8])
    dark = timber("#8a6a48")
    for s in (-1, 1):  # cradle
        cx = s * .30
        top = [(-.50, 0), (.50, 0), (.50, .30)]
        arc = [(math.cos(a) * (R + .035), R + .20 + math.sin(a) * (R + .035)) for a in [math.radians(-38 - 104 * i / 12) for i in range(13)]]
        out = [(-.50, .0), (.50, .0), (.50, arc[0][1])] + arc + [(-.50, arc[-1][1])]
        plate(out, .11, dark, (cx, 0, 0), (90, 0, 90), bevel=.018, seg=3, grain="x")
    for s in (-1, 1):
        beam((-.44, s * .43, .085), (.44, s * .43, .085), .085, .085, dark, bevel=.016, seg=3)
        for cx in (-.30, .30):
            bolt((cx, s * .475 + s * .026, .085), iron(), .018, (-90 * s, 0, 0))


@prop(MAP, 1, "rowboat", "Wooden rowboat hull", 175,
      "Overlapping painted planks in teal and cream, propped dry on timber chocks.",
      "The biggest prop on the pier. Teammates can crouch in its shade.", "box", yaw=46)
def rowboat():
    L, B, D = 2.30, 1.02, .50
    rows, nx = 6, 26

    def hull(t, v):
        """t: -1 stern to 1 bow. v: 0 keel to 1 rail."""
        fore = max(0, t)
        wide = (1 - fore ** 2.3) * (1 - .30 * max(0, -t) ** 2)
        y = B / 2 * wide * math.sin(v * math.pi / 2) ** .62
        z = .0 + D * v ** 1.35 + .17 * fore ** 2.4 * (0.35 + .65 * v) + .07 * max(0, -t) ** 2 * v
        x = L / 2 * t + .10 * fore ** 2 * v
        return V(x, y, z)

    paint = [M.painted("teal", chips=.5, rough=.55), M.painted("cream", chips=.5, rough=.55), M.painted("cherry", chips=.5, rough=.55)]
    keel_z = .22
    for s in (-1, 1):
        for r in range(rows):
            v0, v1 = r / rows, (r + 1) / rows + .035
            bm = bmesh.new()
            grid = []
            for i in range(nx + 1):
                t = -1 + 2 * i / nx
                a, b = hull(t, max(v0, .02)), hull(t, min(v1, 1.02))
                n = V(0, b.z - a.z, -(b.y - a.y))
                n = n.normalized() if n.length > 1e-6 else V(0, 1, 0)
                o, th = .024, .026
                q = [a + n * o, a.lerp(b, .5) + n * o * .55, b + n * .002, b - n * th, a.lerp(b, .5) + n * (o * .55 - th), a + n * (o - th)]
                grid.append([bm.verts.new((p.x, s * p.y, p.z + keel_z)) for p in q])
            for i in range(nx):
                for j in range(6):
                    k = (j + 1) % 6
                    bm.faces.new((grid[i][j], grid[i][k], grid[i + 1][k], grid[i + 1][j]))
            bm.faces.new(grid[0])
            bm.faces.new(grid[-1])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle() > .9]
            bmesh.ops.bevel(bm, geom=sharp, offset=.006, segments=2, affect="EDGES", clamp_overlap=True)
            part(bm, paint[2] if r == rows - 1 else paint[1] if r == rows - 2 else paint[0], grain="x", axis_seams=True)
    wood = timber("#b08a5e")
    rail = [hull(-1 + 2 * i / 24, 1.0) for i in range(25)]
    for s in (-1, 1):
        tube([(p.x, s * (p.y + .012), p.z + keel_z + .012) for p in rail], .034, wood, flat=.8, seg=10)
    stem = [(hull(1, v).x + .018, 0, hull(1, v).z + keel_z) for v in (0, .2, .4, .6, .8, 1.0, 1.12)]
    tube([(.72, 0, keel_z - .012), (.98, 0, keel_z + .004)] + stem, .040, wood, smooth=2, seg=10)
    tube([(-L / 2 - .02, 0, keel_z - .004), (0, 0, keel_z - .018), (.76, 0, keel_z - .012)], .040, wood, seg=10)
    # Transom at the stern
    e = [hull(-1, v) for v in [i / 8 for i in range(9)]]
    plate([(p.y + .01, p.z) for p in e[1:]] + [(-(p.y + .01), p.z) for p in e[:0:-1]], .045, wood, (-L / 2 + .005, 0, keel_z), (90, 0, 90), bevel=.010, seg=3, grain="x")
    for t in (-.52, .05, .55):  # benches
        p = hull(t, .74)
        box(.20, p.y * 2, .036, wood, (p.x, 0, p.z + keel_z), bevel=.010, seg=3, grain="y")
    for t in (-.75, -.25, .28, .72):  # ribs
        for s in (-1, 1):
            tube([V(q.x, s * (q.y - .020), q.z + keel_z + .02) for q in [hull(t, v) for v in (.05, .2, .45, .7, .97)]], .018, wood, smooth=2, seg=8)
    for s in (-1, 1):  # rowlocks
        p = hull(-.12, 1.0)
        box(.13, .05, .035, wood, (p.x, s * p.y, p.z + keel_z + .045), bevel=.009)
        tube([(p.x - .035, s * p.y, p.z + keel_z + .12), (p.x - .03, s * p.y, p.z + keel_z + .075), (p.x + .03, s * p.y, p.z + keel_z + .075), (p.x + .035, s * p.y, p.z + keel_z + .12)], .012, brass(), smooth=3)
    dark = timber("#8a6a48")
    for x in (-.62, .62):  # chocks
        box(.15, .86, .115, dark, (x, 0, .058), bevel=.018, seg=3, grain="y")
        for s in (-1, 1):
            p = hull(x / (L / 2), .52)
            box(.12, .11, p.z + keel_z - .06, dark, (x, s * (p.y + .035), (p.z + keel_z + .05) / 2 + .02), (s * 14, 0, 0), bevel=.016, seg=3)
    rope(curve([(1.17, 0, .82), (1.26, .03, .62), (1.25, .06, .30), (1.18, .02, .03), (1.02, -.10, .022), (.92, -.26, .022)], 6), .017, hemp(), pitch=.10)


@prop(MAP, 1, "fishing-crate", "Large fishing crate", 165,
      "Salt-bleached slats with rope handles, heaped with nets, cork floats and fish.",
      "Smells right by the fish market. Seagulls circle it for a moment when you lock.", "box", yaw=32)
def fishing_crate():
    wood, dark = timber("#b3946c"), timber("#8a6a48")
    L, W, H = 1.18, .82, .62
    for i in range(6):
        box(L - .04, W / 6 * .94, .035, wood, (0, (i - 2.5) * W / 6, .06), bevel=.009)
    for s in (-1, 1):
        box(L * .98, .09, .045, dark, (0, s * W * .32, .022), bevel=.010)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(.10, .10, H + .055, dark, (sx * (L / 2 - .05), sy * (W / 2 - .05), (H + .055) / 2 + .03), bevel=.020, seg=3)
    for i, z in enumerate((.155, .315, .475, .625)):
        for s in (-1, 1):
            box(L + .06, .038, .125, wood, (0, s * (W / 2 + .018), z), (0, rng().uniform(-.7, .7), 0), wonk=.12, bevel=.011)
            box(.038, W - .02, .125, wood, (s * (L / 2 + .018), 0, z), (rng().uniform(-.7, .7), 0, 0), wonk=.12, bevel=.011)
            for t in (-1, 1):
                bolt((t * (L / 2 - .05), s * (W / 2 + .038), z), iron(tarnish=.9), .014, (s * -90, 0, 0))
    r = hemp()
    for s in (-1, 1):
        x = s * (L / 2 + .045)
        rope(curve([(x, -.17, .545), (x + s * .06, -.14, .47), (x + s * .075, 0, .425), (x + s * .06, .14, .47), (x, .17, .545)], 6), .024, r, pitch=.13)
        for t in (-1, 1):
            ball(.042, r, (x + s * .01, t * .17, .548), sub=2)
    # A mound of net, with floats and fish on top
    mound = lambda x, y: .60 + .13 * math.cos(x / (L / 2) * 1.35) * math.cos(y / (W / 2) * 1.35) + .018 * math.sin(x * 17 + 1) * math.sin(y * 19)
    ball(1, M.fibre("#3f6d70", .95, scale=.6), (0, 0, .56), scale=(L / 2 - .05, W / 2 - .05, .15), sub=4,
         shape=lambda v: v * (1 + .05 * math.sin(v.x * 11 + v.y * 6) * math.sin(v.y * 9)))
    net = M.fibre("#7fb5ae", .85, scale=.8)
    for k in range(-7, 8):
        for d in (-1, 1):
            pts = []
            for i in range(17):
                u = (i / 16 - .5) * 2
                x = u * L / 2 * .94
                y = d * u * .46 + k * .13
                if abs(y) < W / 2 - .06:
                    pts.append((x, y, mound(x, y) + .012))
            if len(pts) > 2:
                tube(pts, .0085, net, seg=5)
    cork = M.smooth("#c78f55", .85, bump=2.0, mottle=2.0)
    for x, y, a, c in ((-.42, -.22, 20, "cherry"), (-.30, .20, 110, "cream"), (.42, .22, 60, "cherry"), (.08, -.30, -10, "cream")):
        moved(group(lambda: (lathe(rounded([(.018, -.07), (.060, -.07, .02), (.066, 0, .02), (.060, .07, .02), (.018, .07)], 3), cork, seg=20),
                             lathe(rounded([(.05, -.026), (.0675, -.026, .003), (.0675, .026, .003), (.05, .026)], 2), M.painted(c, chips=.5), seg=20))),
              (x, y, mound(x, y) + .055), (90, 0, a))
    fish(.52, "#3f7f96", "#e8e4d4", (-.04, .06, .80), (74, 4, 24))
    fish(.46, "#4a8f8a", "#efe6cf", (.24, -.10, .79), (-72, -6, 150))
    fish(.42, "#c8583f", "#f5dcc0", (-.24, -.06, .775), (78, 8, -32))


@prop(MAP, 1, "deck-cannon", "Cannon on timber carriage", 200,
      "Forged iron barrel with brass rings, on a stepped oak carriage with rope tackle.",
      "Slow to turn. The barrel follows your camera until you lock.", "box", "metal", yaw=36)
def deck_cannon():
    ir, br = iron("#54535c", rough=.42, tarnish=.35), brass()
    wood = oak("#a5612f")

    def gun():  # muzzle along +Z, breech at 0
        lathe(rounded([(0, -.16), (.045, -.155, .02), (.060, -.10, .02), (.035, -.065, .015), (.060, -.03, .02), (.165, 0, .03), (.205, .03, .02), (.205, .085, .02), (.190, .10, .006),
                       (.178, .40, .006), (.192, .41, .008), (.192, .455, .008), (.170, .465, .006), (.140, 1.06, .02), (.140, 1.10, .008), (.158, 1.115, .008), (.158, 1.15, .008),
                       (.140, 1.165, .02), (.170, 1.29, .03), (.172, 1.34, .02), (.150, 1.365, .012), (.092, 1.365, .012), (.086, 1.20), (0, 1.20)], 3), ir, seg=44)
        for r, z in ((.189, .16), (.172, .62), (.149, .98)):
            hoop(r, .014, br, (0, 0, z), n=44, seg=8)
        cyl(.022, .03, br, (0, -.195, .055), (90, 0, 0), bevel=.006, seg=14)
    ax = .56
    # Barrel along +X (muzzle right), raised a little, with the touch hole facing up
    moved(group(gun), (-.50, 0, .60), (0, 84, 0))
    tube([(-.02, -.34, ax + .02), (-.02, .34, ax + .02)], .062, ir, seg=16)
    for s in (-1, 1):
        side = [(-.66, .16), (.46, .16), (.50, .22), (.50, .52), (.42, .58), (.11, .58), (.07, .50), (-.10, .50), (-.13, .58), (-.17, .60), (-.24, .60), (-.24, .47), (-.45, .47), (-.45, .34), (-.66, .34)]
        plate(side, .105, wood, (0, s * .275, 0), (90, 0, 0), bevel=.018, seg=3, grain="x")
        box(.24, .125, .035, ir, (-.02, s * .275, .635), bevel=.010, bend=lambda p: V(p.x, p.y, p.z - .0 + .02 * (1 - (p.x / .12) ** 2)), cuts=(4, 0, 0))
        for x in (-.105, .070):
            bolt((x, s * .275, .650), ir, .017)
        for x, z in ((-.55, .25), (.38, .27), (.38, .47), (-.34, .40)):
            bolt((x, s * .331, z), ir, .022, (-90 * s, 0, 0))
        for x, r in ((-.46, .125), (.32, .145)):
            moved(group(lambda: (lathe(rounded([(0, -.05), (r, -.05, .016), (r, .05, .016), (0, .05)], 3), wood, seg=28), ring(r - .006, .017, .062, ir, (0, 0, -.031), seg=30),
                                 cyl(.040, .150, ir, (0, 0, -.06), bevel=.010, seg=16))), (x, s * .395, r + .014), (-90 * s, 0, 0))
        moved(group(lambda: hoop(.040, .012, ir, n=20, seg=8)), (.20, s * .348, .39), (90, 0, 0))
        rope(curve([(.20, s * .365, .355), (.02, s * .385, .25), (-.20, s * .385, .245), (-.44, s * .36, .30), (-.62, s * .22, .40), (-.655, s * .10, .52)], 6), .019, hemp(), pitch=.10)
    for x in (-.46, .32):
        box(.12, .72, .11, wood, (x, 0, .150), bevel=.018, seg=3, grain="y")
    box(.10, .46, .16, wood, (.42, 0, .34), bevel=.016, seg=3, grain="y")
    box(.40, .24, .055, wood, (-.36, 0, .370), (0, -2, 0), bevel=.012, seg=3)
    plate([(-.17, 0), (.15, 0), (.15, .085), (-.17, .018)], .17, oak("#c98a4c"), (-.38, 0, .398), (90, 0, 0), bevel=.008, grain="x")
    # Ready shot on the deck
    for x, y in ((.80, -.30), (.955, -.27), (.865, -.15)):
        ball(.075, ir, (x, y, .075), sub=3)
    ball(.075, ir, (.872, -.24, .195), sub=3)


@prop(MAP, 1, "lobster-traps", "Stacked lobster traps", 170,
      "Three bent-wood traps with teal netting, brick weights and painted buoys.",
      "You can see through the slats, so do not hide a teammate behind it.", "box", yaw=34)
def lobster_traps():
    wood, dark = timber("#b3885a"), timber("#8a6644")
    net = M.fibre("#5fa79e", .85, scale=.8)
    L, W, H = .92, .52, .44

    def trap():
        for i in range(5):
            box(L, .070, .024, wood, (0, (i - 2) * W / 5, .036), wonk=.1, bevel=.006)
        for x in (-L / 2 + .03, 0, L / 2 - .03):
            box(.055, W + .02, .040, dark, (x, 0, .020), bevel=.010, grain="y")
            tube([(x, math.cos(a) * W / 2, .05 + math.sin(a) * (H - .06)) for a in [math.pi * i / 16 for i in range(17)]], .0225, dark, seg=8, flat=.8)
        for i in range(8):
            a = math.pi * (i + .5) / 8
            r = 1.045
            box(L + .02, .058, .018, wood, (0, math.cos(a) * W / 2 * r, .05 + math.sin(a) * (H - .06) * r), (math.degrees(math.atan2(math.sin(a) * W / 2, math.cos(a) * (H - .06))) - 90 if False else math.degrees(math.atan2(math.sin(a) * W / 2, math.cos(a) * (H - .06))) + 90, 0, 0), wonk=.12, bevel=.005)
        for s in (-1, 1):  # netted ends with a round entrance
            x = s * (L / 2 - .035)
            hoop(.082, .013, dark, (x, 0, .205), (0, 90, 0), n=20, seg=8)
            for k in range(-4, 5):
                for d in (-1, 1):
                    pts = []
                    for i in range(15):
                        y = (i / 14 - .5) * W
                        z = .06 + (H - .05) * (.5 + d * (i / 14 - .5)) + k * .085
                        if z > .055 and (y / (W / 2)) ** 2 + ((z - .05) / (H - .06)) ** 2 < .93 and math.hypot(y, z - .205) > .080:
                            pts.append((x, y, z))
                        elif len(pts) > 1:
                            tube(pts, .0062, net, seg=5)
                            pts = []
                        else:
                            pts = []
                    if len(pts) > 1:
                        tube(pts, .0062, net, seg=5)
        for x in (-.22, .22):
            box(.19, .10, .055, M.terracotta("#b2553c"), (x, .0, .076), (0, 0, 8), bevel=.011)

    moved(group(trap), (0, -.285, 0), (0, 0, 1.5))
    moved(group(trap), (.03, .285, 0), (0, 0, -2))
    moved(group(trap), (-.02, .0, .435), (0, 0, 6))

    def buoy(c1, c2):
        def art(g, S, base):
            z = g.split(g.p)[2]
            return g.mix(g.mix(c1, c2, g.step(.128, .131, z)), c1, g.step(.196, .199, z))
        lathe(curve([(0, 0), (.040, .004), (.076, .06), (.080, .16), (.060, .25), (.028, .30), (0, .305)], 4), M.painted("cream", pattern=art, chips=.5), seg=24, raw=True)
        tube([(0, 0, .28), (0, 0, .41)], .015, dark)
        tube([(0, 0, .02), (0, 0, -.05)], .015, dark)
    moved(group(lambda: buoy("#c5352b", "#f2e2c4")), (-.31, -.545, .062), (-14, 7, 0))
    moved(group(lambda: buoy("#1f8f88", "#f0b32c")), (.14, -.335, .605), (-31, 24, 0))
    rope(curve([(-.30, -.56, .40), (-.22, -.60, .30), (-.10, -.585, .16), (.05, -.62, .03), (.22, -.60, .022), (.33, -.68, .022), (.22, -.74, .022), (.08, -.70, .022)], 5), .013, hemp(), pitch=.08)


# ================================================================== tier 2


@prop(MAP, 2, "hemp-rope", "Coiled hemp rope", 105,
      "Thick three-strand hemp stacked in a neat coil, with a whipped end.",
      "The best hiding spot on the pier. There is a coil by every bollard.", "cylinder", "fabric", pitch=26)
def hemp_rope():
    m = hemp(.9)
    r = .046
    pts = []
    for k in range(5):
        R = (.335, .325, .34, .32, .315)[k]
        n = 40
        for i in range(n):
            a = TAU * i / n + k * .02
            z = r + (k + i / n) * r * 1.72
            pts.append((R * math.cos(a) + .008 * math.sin(a * 3 + k), R * math.sin(a) + .008 * math.cos(a * 2 + k), z))
    pts += [(.28, .03, .455), (.17, .12, .47), (.02, .13, .455), (-.11, .05, .44), (-.18, -.10, .43), (-.24, -.24, .44), (-.31, -.36, .41), (-.36, -.44, .29), (-.40, -.48, .15), (-.44, -.50, .05), (-.52, -.44, .046)]
    rope(curve(pts, 1), r, m, pitch=.24, seg=7, step=.036)
    pts2 = []
    for k in range(3):
        R = .235 + .004 * k
        for i in range(32):
            a = TAU * i / 32 + k * .02
            pts2.append((R * math.cos(a), R * math.sin(a), r + (k + i / 32) * r * 1.72))
    rope(pts2, r, m, pitch=.24, seg=6, step=.045)
    for k in range(4):
        moved(group(lambda: hoop(.049, .0085, M.fibre("cherry", .8), n=18, seg=6)), (-.462 - .0 - k * .016, -.488 + k * .012, .0475), (0, 90, -36))


@prop(MAP, 2, "life-buoy", "Red-and-white life buoy", 110,
      "Fat cork ring in cherry and cream canvas, hung with rope on a dock bollard.",
      "Easy to spot, but every railing has one.", "box", "fabric", yaw=20)
def life_buoy():
    def art(g, S, base):
        x, y, z = g.split(g.p)
        a = g.absolute(g.sub(g.frac(g.add(g.div(g.angle(y, x), TAU / 4), .5)), .5))
        return g.mix(base, "#c5352b", g.step(.172, .165, a))
    m = M.canvas("#f7ecd6", weave=1.0, sheen=.1, rough=.6, pattern=art)
    R, r = .285, .098

    def make():
        q = [(R + r * math.cos(a), r * .86 * math.sin(a)) for a in [TAU * i / 18 for i in range(18)]]
        ob = lathe(q + [q[0]], m, seg=60, raw=True)
        rp = hemp()
        for i in range(4):
            a0 = math.pi / 4 + i * math.pi / 2
            hoop(r * 1.02, .013, rp, (R * math.cos(a0), R * math.sin(a0), 0), (90, 0, math.degrees(a0)), n=26, seg=7, flat=1.0)
            hoop(r * 1.02, .013, rp, (R * math.cos(a0 + .075), R * math.sin(a0 + .075), 0), (90, 0, math.degrees(a0 + .075)), n=26, seg=7)
            P = [(math.cos(a) * (R + r + .012 + .045 * math.sin(math.pi * t)), math.sin(a) * (R + r + .012 + .045 * math.sin(math.pi * t)), .0)
                 for t, a in [(j / 10, a0 + .04 + (math.pi / 2 - .0) * j / 10) for j in range(11)]]
            rope(P, .0125, rp, pitch=.075)
    moved(group(make), (0, -.150, .445), (82, 0, 0))
    wood = timber("#94714a")
    lathe(rounded([(0, 0), (.115, 0, .01), (.108, .62, .008), (.118, .70, .02), (.100, .755, .02), (0, .765)], 3), wood, (0, .075, 0), seg=22, wobble=.05)
    ring(.106, .014, .055, iron(tarnish=.8), (0, .075, .60), seg=26)
    box(.44, .44, .045, wood, (0, .02, .022), bevel=.012, seg=3)
    tube([(0, -.02, .66), (0, -.12, .67), (0, -.17, .72)], .016, iron(), smooth=3)


@prop(MAP, 2, "treasure-chest", "Wooden treasure chest", 125,
      "Dark oak, iron bands and a brass lock, propped open over a heap of gold.",
      "Nobody can resist walking over to look. Use that.", "box", yaw=30)
def treasure_chest():
    wood, ir, br = oak("#8f5228"), iron(), brass()
    L, W, H = .76, .50, .32
    for i in range(3):
        z = .035 + (i + .5) * (H - .035) / 3
        for s in (-1, 1):
            box(L, .040, (H - .035) / 3 * .985, wood, (0, s * (W / 2 - .02), z), bevel=.009, wonk=.06)
            box(.040, W - .07, (H - .035) / 3 * .985, wood, (s * (L / 2 - .02), 0, z), bevel=.009, wonk=.06)
    box(L + .03, W + .03, .045, oak("#7a4522"), (0, 0, .022), bevel=.012, seg=3)
    box(L - .06, W - .06, .02, M.velvet("#6b1f24"), (0, 0, H * .55), bevel=.002)
    for x in (-L / 2 + .075, L / 2 - .075):
        for s in (-1, 1):
            box(.075, .022, H, ir, (x, s * (W / 2 + .004), H / 2 + .004), bevel=.007)
            for z in (.07, .16, .25):
                bolt((x, s * (W / 2 + .015), z), ir, .014, (-90 * s, 0, 0))
    for s in (-1, 1):
        for sy in (-1, 1):
            box(.030, .075, H, ir, (s * (L / 2 + .002), sy * (W / 2 - .035), H / 2 + .004), bevel=.007)
        handle = [(s * (L / 2 + .008), -.075, .215), (s * (L / 2 + .045), -.065, .175), (s * (L / 2 + .05), 0, .155), (s * (L / 2 + .045), .065, .175), (s * (L / 2 + .008), .075, .215)]
        tube(handle, .014, ir, smooth=4)

    def lid():  # hinge line at y=0, z=0, closed lid spans y from -W to 0
        n = 7
        R, rise = W / 2, .17
        for i in range(n):
            a0 = math.pi * (i + .5) / n
            y, z = -W / 2 + math.cos(a0) * (R - .015), math.sin(a0) * rise
            nx = math.atan2(math.sin(a0) * R, math.cos(a0) * rise)
            box(L, math.pi * (R + rise) / 2 / n * 1.06, .036, wood, (0, y, z + .02), (math.degrees(nx) - 90, 0, 0), bevel=.008, wonk=.05)
        arc = [(-W / 2 + math.cos(a) * (R - .025), math.sin(a) * (rise - .004)) for a in [math.pi * i / 14 for i in range(15)]]
        for s in (-1, 1):
            plate([(p[0], max(p[1], 0) + .008) for p in arc], .034, wood, (s * (L / 2 - .025), 0, 0), (90, 0, 90), bevel=.007, grain="x")
        for x in (-L / 2 + .075, L / 2 - .075, 0):
            pts = [V(x, -W / 2 + math.cos(a) * (R + .012), math.sin(a) * (rise + .014) + .018) for a in [math.pi * i / 18 for i in range(19)]]
            w = .040 if x else .034
            tube(pts, w, ir if x else br, outline=[(-1, -.22), (1, -.22), (1, .22), (-1, .22)], caps=False)
            for i in (3, 7, 11, 15):
                a = math.pi * i / 18
                p = V(x, -W / 2 + math.cos(a) * (R + .020), math.sin(a) * (rise + .023) + .018)
                bolt(p, ir if x else br, .013, (math.degrees(math.atan2(math.sin(a) * R, math.cos(a) * rise)) - 90, 0, 0))
        box(L + .012, .030, .045, ir, (0, -W + .008, .018), bevel=.008)
        box(.11, .026, .10, br, (0, -W - .008, .0), bevel=.010, seg=3)
    moved(group(lid), (0, W / 2, H + .006), (-58, 0, 0))
    box(.16, .030, .17, br, (0, -W / 2 - .008, H - .095), bevel=.012, seg=3)
    cyl(.024, .012, M.smooth("#1b1412", .6), (0, -W / 2 - .018, H - .085), (90, 0, 0), bevel=.002, seg=18)
    box(.014, .012, .045, M.smooth("#1b1412", .6), (0, -W / 2 - .024, H - .115), bevel=.002)
    # Gold: a mound with loose coins, two gems and a string of pearls
    gold = brass("#ffb02e", rough=.26, tarnish=.12, metal=.68)
    hm = lambda x, y: H * .80 + .145 * math.cos(x / (L / 2) * 1.35) * math.cos(y / (W / 2) * 1.30)
    ball(1, brass("#e8962a", rough=.36, tarnish=.5, metal=.7), (0, 0, H * .74), scale=(L / 2 - .045, W / 2 - .045, .155), sub=4, shape=lambda v: v * (1 + .035 * math.sin(v.x * 23) * math.sin(v.y * 21 + v.x * 9)))
    q = rng()
    for i in range(95):
        x, y = q.uniform(-1, 1) * (L / 2 - .075), q.uniform(-1, 1) * (W / 2 - .075)
        lathe(rounded([(0, 0), (.026, 0), (.030, .001, .002), (.030, .008, .002), (.024, .0075), (0, .0065)], 1), gold, (x, y, hm(x, y) + .002), (q.uniform(-38, 38), q.uniform(-38, 38), 0), seg=14)
    for x, y, c in ((-.17, -.10, "#c5264a"), (.20, -.04, "#1f9f7a"), (.03, -.15, "#2b63c6")):
        lathe([(0, -.030), (.034, .004), (.026, .022), (0, .024)], M.smooth(c, .05, coat=1, bump=0, mottle=.5), (x, y, hm(x, y) + .030), (24, 12, 0), seg=8)
    pearl = M.smooth("#f6ecdc", .16, coat=1)
    P = curve([(.12, -.02, 0), (.20, -.12, 0), (.27, -.19, 0), (.285, -.245, 0), (.30, -.285, 0), (.27, -.292, 0)], 5)
    for i, p in enumerate(P):
        z = hm(p.x, p.y) + .012 if p.y > -.225 else H + .014 if p.y > -.262 else H - .02 - .020 * (i - 21)
        ball(.0125, pearl, (p.x, p.y, max(z, .12)), sub=1)


@prop(MAP, 2, "porthole-lantern", "Brass porthole lantern", 110,
      "A ship's lamp with a thick round window, brass cage and a warm live flame.",
      "Glows at dusk like all the others on the pier.", "cylinder", "metal", yaw=16)
def porthole_lantern():
    b = brass()
    lathe(rounded([(0, 0), (.165, 0, .012), (.175, .025, .010), (.150, .050, .012), (.142, .075), (.142, .36), (.152, .375, .008), (.152, .395, .008), (.110, .435, .02), (.075, .480, .015),
                   (.082, .495, .006), (.082, .512, .006), (.045, .535, .012), (0, .540)], 3), M.enamel("teal", rough=.3, chips=.45), seg=40)
    for r, z in ((.176, .024), (.146, .082), (.153, .385), (.083, .503)):
        hoop(r, .0095, b, (0, 0, z), n=42, seg=8)

    def port():
        lathe(rounded([(.088, -.02), (.088, .048, .008), (.122, .052, .010), (.128, .020, .010), (.128, -.04)][::-1], 3), b, seg=44)
        for i in range(8):
            a = TAU * (i + .5) / 8
            bolt((math.cos(a) * .108, math.sin(a) * .108, .046), b, .0105)
        lathe(curve([(.090, .010), (.07, .030), (.04, .042), (0, .047)], 4)[::-1], M.glass("#ffe9c0", rough=.03), seg=36)
        cyl(.089, .012, M.glow("#ffb04a", 2.6), (0, 0, -.004), bevel=.002, seg=32)
        lathe(curve([(0, -.052), (.020, -.036), (.026, -.012), (.016, .022), (.005, .046), (0, .052)], 4), M.glow("#fff0b0", 6.0), (0, -.008, .022), (-90, 0, 0), seg=16, scale=(1, .5, 1))
        for t in (-.034, .034):
            tube([(t, -.092, .046), (t * 1.1, -.05, .064), (t * 1.15, 0, .070), (t * 1.1, .05, .064), (t, .092, .046)], .0072, b, smooth=3, seg=8)
        tube([(-.092, 0, .046), (-.05, 0, .062), (0, 0, .076), (.05, 0, .062), (.092, 0, .046)], .0072, b, smooth=3, seg=8)
    moved(group(port), (0, -.160, .222), (90, 0, 0))
    for s in (-1, 1):  # small side lights
        moved(group(lambda: (lathe(rounded([(.040, 0), (.040, .026, .005), (.060, .026, .006), (.062, -.02)][::-1], 2), b, seg=26), cyl(.041, .010, M.glow("#ffa53e", 3.0), (0, 0, .004), bevel=.002, seg=22))), (s * .150, 0, .222), (0, s * 90, 0))
        cyl(.020, .030, b, (s * .138, 0, .385), (0, s * 90, 0), bevel=.006, seg=14)
    tube([(-.165, 0, .385), (-.185, 0, .50), (-.12, 0, .615), (0, 0, .650), (.12, 0, .615), (.185, 0, .50), (.165, 0, .385)], .0125, iron(), smooth=5)
    lathe(curve([(0, -.055), (.018, -.05), (.022, 0), (.018, .05), (0, .055)], 3), oak(), (0, 0, .652), (0, 90, 0), seg=16)


@prop(MAP, 2, "wooden-oar", "Wooden oar", 100,
      "Varnished oar with a cherry-striped blade, stood upright in a stone-filled tub.",
      "Thin and tall. Nearly impossible to hit from the side.", "capsule", yaw=16)
def wooden_oar():
    def art(g, S, base):
        z = g.split(g.p)[2]
        c = g.mix(base, "#f2e2c4", g.step(.20, .204, z))
        return g.mix(c, "#c5352b", g.mul(g.step(.262, .266, z), g.step(.400, .396, z)))
    blade = M.painted("#b9793f", pattern=art, chips=.45, under="#d9b07a", rough=.42)
    out = smooth2d([(-.030, -.10), (.030, -.10), (.046, .02), (.092, .14), (.108, .32), (.100, .47), (.045, .525), (-.045, .525), (-.100, .47), (-.108, .32), (-.092, .14), (-.046, .02)], 4)

    def oar():
        plate(out, .040, blade, (0, 0, 1.26), (90, 0, 0), bevel=.012, seg=3, raw=True,
              bend=lambda p: V(p.x, p.y, p.z * (1 - .35 * max(0, p.y) / .5) + .030 * (p.y / .5) ** 2))
        tube([(0, 0, .06), (0, 0, .5), (0, 0, .95), (0, 0, 1.24), (0, -.002, 1.45)], .031, oak("#b9793f", rough=.42), smooth=3, radii=[1.1, 1.1, 1, .95, .45], seg=14)
        lathe(rounded([(.028, 0), (.041, 0, .008), (.041, .15, .008), (.028, .15)], 3), M.leather(), (0, 0, .70), seg=18)
        hoop(.040, .011, M.leather(), (0, 0, .855), n=20, seg=8)
    moved(group(oar), rot=(3, 4, 0))
    cooper(.165, .27, timber("#94714a"), iron(tarnish=.8), 9, belly=-.02, hoop_at=(.20, .78), hoop_h=.12, thick=.036, open_top=True, top_scale=1.14)
    st = [M.stone(c) for c in ("#a0978a", "#8c8a8c", "#b7a68e")]
    q = rng()
    for i in range(22):
        a, r = q.uniform(0, TAU), .135 * math.sqrt(q.random())
        ball(1, st[i % 3], (math.cos(a) * r, math.sin(a) * r, .225 + q.uniform(-.015, .025)), (q.uniform(0, 90), q.uniform(0, 90), q.uniform(0, 90)), scale=(.044, .036, .030), sub=2)
    cyl(.15, .03, M.smooth("#6b5a48", .95), (0, 0, .19), bevel=.004)


@prop(MAP, 2, "ice-bucket", "Fishmonger's ice bucket", 115,
      "Galvanised pail with a cobalt band, packed with clear ice and three fresh fish.",
      "Drips and leaves a wet, shiny ring on the planks if you stay too long.", "cylinder", "metal", yaw=20)
def ice_bucket():
    st = steel("#a9b1b8", rough=.42, brush=.5, patina="#7a8a90", tarnish=.5)
    lathe(rounded([(0, .02), (.185, .02, .01), (.192, 0, .006), (.202, 0, .006), (.205, .03), (.218, .13), (.226, .14, .005), (.222, .155), (.258, .40), (.272, .405, .010), (.272, .428, .010), (.254, .430, .006), (.246, .40), (.19, .05, .01), (0, .045)], 3), st, seg=48)
    lathe(rounded([(.2225, .19), (.2335, .19, .003), (.2475, .285, .003), (.2370, .285)], 2), M.enamel("cobalt", chips=.5, rough=.3), seg=48)
    for s in (-1, 1):
        box(.030, .085, .075, st, (s * .258, 0, .372), (0, s * 8, 0), bevel=.010, seg=3)
        moved(group(lambda: hoop(.024, .0085, st, n=18, seg=8)), (s * .284, 0, .385), (90, 0, 0))
    tube([(-.285, 0, .385), (-.30, -.10, .44), (-.22, -.235, .46), (0, -.315, .455), (.22, -.235, .46), (.30, -.10, .44), (.285, 0, .385)], .0105, st, smooth=5)
    lathe(curve([(0, -.075), (.020, -.07), (.025, 0), (.020, .07), (0, .075)], 4), oak(), (0, -.316, .456), (0, 90, 0), seg=16)
    lathe(rounded([(0, .37), (.243, .37), (.24, .40, .02), (0, .415)], 2), M.smooth("#cfe6ee", .22, coat=1, bump=1.4, sss=.4), seg=36, wobble=.04)
    ice, frost = M.glass("#e2f6ff", rough=.06), M.smooth("#e6f4f8", .18, coat=1, bump=1.2, sss=.5)
    q = rng()
    for i in range(40):
        a, r = q.uniform(0, TAU), .205 * math.sqrt(q.random())
        s = q.uniform(.045, .072)
        box(s, s * .9, s * .85, ice if i % 7 == 0 else frost, (math.cos(a) * r, math.sin(a) * r, .435 + .05 * (1 - (r / .21) ** 2) + q.uniform(-.012, .012)), (q.uniform(0, 90), q.uniform(0, 90), q.uniform(0, 90)),
            bevel=s * .16, seg=2, wonk=.10)
    fish(.46, "#2f6f94", "#e8e8dc", (-.075, -.03, .55), (84, 62, 12), curl=.10)
    fish(.42, "#3f8f8a", "#f0e8d2", (.07, .04, .535), (-86, 58, 168), curl=.10)
    fish(.38, "#d0603f", "#f7dcc0", (.02, -.09, .525), (88, 50, 60), curl=.08)


# ================================================================== tier 3


@prop(MAP, 3, "message-bottle", "Message in a bottle", 50,
      "Sea-green glass on its side with a rolled, ribbon-tied letter inside.",
      "Rolls on slopes. Lock before the pier tilts you away.", "capsule", "glass", yaw=18)
def message_bottle():
    def make():
        lathe(rounded([(0, 0), (.090, 0, .018), (.095, .03, .02), (.095, .245, .045), (.050, .325, .03), (.032, .37, .02), (.030, .445), (.041, .450, .006), (.041, .478, .008), (.024, .480),
                       (.023, .37, .02), (.042, .322, .03), (.086, .243, .04), (.086, .032, .012), (0, .018)], 2), M.glass("#7fcfb8", rough=.04), seg=28)
        cork = M.smooth("#c99a62", .9, bump=2.0, mottle=2.0)
        lathe(rounded([(0, .425), (.021, .425), (.023, .470), (.031, .515, .006), (0, .517)]), cork, seg=18, wobble=.04)
        pap = M.paper("#efd9a6")
        n = 46
        spiral = [((.026 + .0225 * i / n) * math.cos(TAU * 2.6 * i / n), (.026 + .0225 * i / n) * math.sin(TAU * 2.6 * i / n)) for i in range(n + 1)]

        def scroll(u, v):
            x, y = spiral[min(n, int(round(u * n)))]
            fl = 1 + .10 * (2 * v - 1) ** 4
            return (x * fl + .012, y * fl - .034, .045 + .215 * v)
        sheet(n, 6, scroll, .0035, pap, soft=0)
        hoop(.0515, .0055, M.velvet("cherry"), (.012, -.034, .150), n=28, seg=8, flat=.5)
        for s in (-1, 1):
            tube([(.012 + .0, -.085, .150), (.035, -.088, .150 + s * .022), (.045, -.082, .150 + s * .010), (.016, -.084, .150)], .0045, M.velvet("cherry"), smooth=3, seg=6)
        for k in range(4):
            hoop(.0335, .0052, hemp(), (0, 0, .385 + k * .0095), n=20, seg=6)
    moved(group(make), (-.25, 0, .094), (0, 87, 0))
    # A little beach sand and a shell keep it from rolling
    ball(1, M.smooth("#e2c898", .95, bump=2.5), (0, .015, .0), scale=(.22, .115, .034), sub=3, shape=lambda v: V(v.x * (1 + .12 * math.sin(v.y * 5 + 1)), v.y * (1 + .10 * math.sin(v.x * 6)), max(0, v.z)))
    moved(group(lambda: lathe(curve([(0, .034), (.014, .030), (.030, .012), (.034, 0), (0, .0)], 3), M.smooth("#f0b59a", .35, coat=.3), seg=36, flute=(9, .10))), (.13, -.095, .014), (18, 0, 0))


@prop(MAP, 3, "frying-pan", "Cast-iron frying pan", 75,
      "Black iron on three stubby feet, with two fried eggs and a curl of bacon.",
      "The toughest tiny prop. Bullets ring off it like a bell.", "cylinder", "metal", yaw=30, pitch=30)
def frying_pan():
    ir = iron("#3d3c42", rough=.42, hammer=.8, tarnish=.25)
    z0 = .075
    lathe(rounded([(0, z0), (.150, z0, .02), (.188, z0 + .068, .008), (.200, z0 + .072, .006), (.200, z0 + .084, .006), (.184, z0 + .082, .006), (.150, z0 + .020, .02), (0, z0 + .018)], 4), ir, seg=48)
    for i in range(3):
        a = TAU * i / 3 + .5
        c, s = math.cos(a), math.sin(a)
        tube([(c * .115, s * .115, z0 + .015), (c * .135, s * .135, .045), (c * .150, s * .150, .012)], .018, ir, smooth=3, radii=[1.3, .95, 1.1])
    for s in (-1, 1):
        ball(1, ir, (s * .200, 0, z0 + .076), scale=(.022, .035, .009), sub=2)
    P = [(0, -.185, z0 + .070), (0, -.26, z0 + .088), (0, -.36, z0 + .108), (0, -.42, z0 + .112)]
    tube(P, .021, ir, smooth=4, radii=[1.5, .95, 1.1, 1.35], flat=.62, seg=12)
    moved(group(lambda: hoop(.024, .0095, ir, n=20, seg=8)), (0, -.452, z0 + .114), (6, 0, 0))
    white = M.smooth("#fff6e2", .28, coat=.5, bump=.8, sss=.3)
    z = z0 + .0245
    for cx, cy, r, ph in ((-.052, .035, .080, 0), (.062, -.028, .076, 2)):
        ball(1, white, (cx, cy, z), scale=(r, r, .011), sub=3, shape=lambda v: V(v.x * (1 + .15 * math.sin(math.atan2(v.y, v.x) * 3 + ph) + .08 * math.sin(math.atan2(v.y, v.x) * 5)), v.y * (1 + .13 * math.cos(math.atan2(v.y, v.x) * 4 + ph)), v.z))
        ball(1, M.smooth("#f7a81e", .10, coat=1, sss=.4), (cx, cy, z + .008), scale=(.030, .030, .021), sub=3)
    def bacon(u, v):
        x = (u - .5) * .19
        return (x + .052, .092 + (v - .5) * .042 - .9 * x * x * 4 + .004 * math.sin(u * 20), z + .012 + .010 * math.sin(u * 17 + v))
    def streak(g, S, base):
        zc = g.split(g.p)[2]
        w = g.sin(g.add(g.mul(zc, 330.0), g.mul(g.noise(g.p, 25.0, 2.0), 3.0)))
        return g.mix(base, "#f3c9a0", g.step(.35, .8, w))
    sheet(26, 5, bacon, .0075, M.smooth("#b0402a", .3, coat=.5, pattern=streak), soft=0)


@prop(MAP, 3, "brass-compass", "Brass compass", 60,
      "A pocket compass with its lid up, an enamel rose dial and a red needle.",
      "The needle still points at the nearest Hunter. Only you can see that.", "box", "metal", yaw=14, pitch=30)
def brass_compass():
    b = brass()
    R = .150
    lathe(rounded([(0, 0), (.115, 0, .010), (R, .018, .015), (R + .006, .045, .008), (R, .066, .008), (R - .014, .068, .004), (R - .018, .052, .003), (0, .050)], 3), b, seg=56)
    for z in (.030, .052):
        hoop(R + .003, .0050, b, (0, 0, z), n=52, seg=8)

    def dial(g, S, base):
        x, y, z = g.split(g.p)
        r, a = g.length(x, y), g.angle(y, x)
        col = "#f6e8c8"

        def star_(n, r0, r1, off, c1, c2):
            nonlocal col
            t = g.sub(g.frac(g.add(g.mul(a, n / TAU), .5 + off)), .5)     # -0.5..0.5 inside one point
            w = g.mul(g.absolute(t), 2.0 * TAU / n / 2)
            # a kite from the hub to the tip
            edge = g.mul(g.sub(1.0, g.div(r, r1)), r0)
            inside = g.step(.0012, -.0008, g.sub(g.mul(g.sin(w), r), g.least(edge, g.mul(r, 1.2))))
            col = g.mix(col, g.mix(c1, c2, g.step(-.001, .001, t)), g.mul(inside, g.step(r1, r1 - .001, r)))
        for r_, w in ((.123, .0018), (.108, .0012), (.052, .0010)):
            col = g.mix(col, "#7a4a22", g.step(w, w * .5, g.absolute(g.sub(r, r_))))
        tick = g.mul(g.step(.13, .09, g.absolute(g.sub(g.frac(g.mul(a, 36 / TAU)), .5))), g.mul(g.step(.108, .109, r), g.step(.123, .122, r)))
        col = g.mix(col, "#7a4a22", tick)
        star_(4, .042, .084, .5, "#c98a2e", "#e8bb62")
        star_(4, .046, .106, 0.0, "#1f4f9c", "#3f7fd0")
        return col
    lathe(rounded([(0, .0525), (.131, .0525), (.131, .049), (0, .049)][::-1], 1), M.glazed("#f6e8c8", rough=.2, pattern=dial, pool=.3), seg=48, raw=True)
    for s, c in ((1, "cherry"), (-1, "#e9e2d2")):
        plate([(-.013, 0), (.013, 0), (0, .092)], .0060, M.smooth(c, .22, coat=.6), (0, 0, .0625), (0, 0, 24 if s > 0 else 204), bevel=.0015)
    lathe(rounded([(0, .055), (.013, .055), (.013, .068, .004), (0, .070)], 3), b, seg=18)

    def lid():  # inside face toward the dial
        lathe(rounded([(0, .004), (R - .018, .004, .004), (R - .012, .016, .004), (R - .002, .016, .005), (R + .003, .004, .008), (R - .012, -.014, .02), (.06, -.024, .02), (0, -.026)][::-1], 3), b, seg=56)
        for r in (.060, .105):
            hoop(r, .0035, b, (0, 0, .0045), n=44, seg=6)
        plate([(r * math.cos(a), r * math.sin(a)) for i in range(16) for r, a in [(((.054, .022)[i % 2]), TAU * i / 16)]], .007, b, (0, 0, .006), bevel=.0018)
    moved(group(lid), (0, .150 + .048, .066 + .142), (-108 + 180 if False else 72, 0, 0))
    cyl(.012, .080, b, (-.04, .158, .064), (0, 90, 0), bevel=.003, seg=14)
    lathe(rounded([(0, 0), (.018, 0, .003), (.018, .030, .005), (0, .032)], 3), b, (0, -.150, .040), (90, 0, 0), seg=16)
    moved(group(lambda: hoop(.036, .0080, b, n=28, seg=8)), (0, -.212, .032), (18, 0, 0))


@prop(MAP, 3, "grog-mug", "Ceramic grog mug", 60,
      "Chunky stoneware dipped in teal glaze, with drips, a fat handle and a foam cap.",
      "Every tavern table has six. Line up with them.", "cylinder", "ceramic", yaw=30, surface=dict(coat=.5))
def grog_mug():
    def dip(g, S):
        x, y, z = g.split(g.p)
        a = g.angle(y, x)
        n = g.noise(g.vec(g.mul(x, 14.0), g.mul(y, 14.0), 0.0), 1.0, 1.0)
        line = g.add(.085, g.add(g.mul(g.sin(g.mul(a, 5.0)), .014), g.mul(g.sub(n, .5), .085)))
        gl = g.step(-.002, .002, g.sub(z, line))
        bead = g.mul(gl, g.step(.022, .004, g.sub(z, line)))
        sp = g.step(.62, .70, g.noise(g.p, 95.0, 2.0))
        clay = g.mix(g.mix("#c9a27a", "#dcb98f", n), "#6e4a30", g.mul(sp, .7))
        teal = g.mix(g.mix("#1f8f88", "#2fb0a4", n), "#0f5f62", g.mul(bead, .75))
        teal = g.mix(teal, "#b98a4a", g.mul(g.step(.262, .278, z), .8))
        col = g.mix(clay, teal, gl)
        rough = g.fmix(.72, .10, gl)
        M.finish(g, S, col, rough, 0.0, g.add(g.mul(n, .3), g.add(g.mul(gl, .9), g.mul(bead, .6))), .9, None, crease="#40405a", crease_amount=.6, crease_rough=.03)
    m = M.Recipe("CeramicGlazed", dip, {})
    lathe(rounded([(0, .006), (.080, 0, .008), (.096, .004, .010), (.112, .06, .04), (.112, .16, .05), (.102, .262, .02), (.106, .280, .008), (.096, .286, .006), (.090, .262, .01), (.096, .16), (0, .15)], 4), m, seg=48, raw=True)
    tube([(.098, 0, .232), (.150, 0, .245), (.196, 0, .200), (.194, 0, .125), (.150, 0, .068), (.100, 0, .066)], .0215, M.glazed("teal"), smooth=6, radii=[1.25, 1.05, 1, 1, 1.05, 1.3], flat=1.25, seg=12)
    foam = M.smooth("#fff3da", .55, sss=.4, bump=1.6)
    q = rng()

    def froth():
        ball(1, foam, (0, 0, .272), scale=(.090, .090, .034), sub=3)
        for i in range(15):
            a, r = q.uniform(0, TAU), q.uniform(.02, .078)
            ball(q.uniform(.020, .034), foam, (math.cos(a) * r, math.sin(a) * r, .285 + q.uniform(-.004, .014)), sub=2)
        for a, d in ((-2.05, .055), (-1.0, .030)):
            c, s = math.cos(a), math.sin(a)
            tube([(c * .085, s * .085, .292), (c * .112, s * .112, .282), (c * .116, s * .116, .282 - d)], .018, foam, smooth=3, radii=[1.1, 1, .95])
    melt(group(froth), .0055, foam, smooth=4, faces=3200)


@prop(MAP, 3, "sailors-cap", "Folded sailor's cap", 55,
      "Crisp cream canvas with a folded brim, navy ribbon and a brass anchor pin.",
      "Silent and flat. Drop onto a barrel and vanish.", "cylinder", "fabric", yaw=24, pitch=22)
def sailors_cap():
    c = M.canvas("#f8efdc", weave=1.1)
    navy = M.canvas("#27406e", weave=1.1)
    lathe(rounded([(.150, .012), (.158, .06), (.166, .115, .02), (.150, .150, .035), (.09, .166, .04), (0, .170)], 5), c, seg=60, wobble=.05)
    for i in range(8):  # stitched panels of the crown
        a = TAU * i / 8
        tube([(math.cos(a) * r, math.sin(a) * r, z) for r, z in ((.014, .1715), (.075, .1690), (.120, .1615), (.150, .144))], .0026, M.fibre("#cdb98f", .8), smooth=3, seg=6)
    ball(1, c, (0, 0, .172), scale=(.016, .016, .008), sub=2)
    # Turned-up brim: rises outside the crown, folded lower at one side
    brim = lathe(rounded([(.150, .010), (.158, .0, .008), (.182, .002, .012), (.190, .055), (.196, .100, .006), (.187, .104, .005), (.178, .055), (.168, .018), (.150, .018)], 4), c, seg=60)
    for v in brim.data.vertices:
        a = math.atan2(v.co.y, v.co.x)
        k = v.co.z / .10
        dip = .5 + .5 * math.cos(a + 1.1)
        v.co.z *= 1 - .26 * dip ** 2 + .035 * math.sin(a * 5)
        v.co.x *= 1 + (.05 * dip + .012 * math.sin(a * 4)) * k
        v.co.y *= 1 + (.05 * dip + .012 * math.sin(a * 4)) * k
    for z in (.028, .042):
        t = hoop(.1915 if z > .03 else .1900, .0025, navy, (0, 0, z), n=60, seg=6)
    lathe(rounded([(.154, .098), (.1685, .098, .002), (.1690, .128, .002), (.156, .128)], 2), navy, seg=60)
    # Ribbon tails
    for s in (-1, 1):
        def tail(u, v, s=s):
            y = .168 + .070 * v + .02 * math.sin(v * 5)
            return (s * .018 + s * .040 * v + (u - .5) * .030, y, max(.006, .112 - .19 * v * v - .03 * v) + .003 * math.sin(v * 14))
        sheet(3, 12, tail, .004, navy, soft=0)
    b = brass()
    moved(group(lambda: (cyl(.024, .006, b, bevel=.002, seg=24), tube([(0, -.014, .008), (0, .012, .008)], .0026, iron(), seg=6),
                         tube([(-.012, -.004, .008), (-.008, -.012, .008), (0, -.0145, .008), (.008, -.012, .008), (.012, -.004, .008)], .0026, iron(), seg=6),
                         tube([(-.007, .006, .008), (.007, .006, .008)], .0022, iron(), seg=6))), (0, -.187, .076), (84, 0, 0))


@prop(MAP, 3, "glass-float", "Glass fishing float", 50,
      "A hand-blown sea-glass globe in a knotted hemp net, with bubbles in the glass.",
      "Rolls fast and shatters loudly. Best in a pile of nets.", "capsule", "glass", yaw=20)
def glass_float():
    R = .155
    gl = M.glass("#58b9b0", rough=.05)
    ball(R, gl, (0, 0, R + .012), sub=3)
    ball(1, M.glass("#a8e6dc", rough=.03), (-.03, -.02, R + .02), scale=(.012, .010, .013), sub=2)
    ball(1, gl, (0, 0, R * 2 + .010), scale=(.034, .034, .012), sub=2)
    r = hemp()
    c = V(0, 0, R + .012)
    rows = 6
    n = 8
    lat = [math.radians(-62 + 124 * k / rows) for k in range(rows + 1)]

    def pt(k, i, out=1.035):
        a = TAU * (i + .5 * (k % 2)) / n
        return c + V(math.cos(lat[k]) * math.cos(a), math.cos(lat[k]) * math.sin(a), math.sin(lat[k])) * R * out
    for k in range(rows):
        for i in range(n):
            for d in (0, 1) if k % 2 else (0, -1):
                a, b = pt(k, i), pt(k + 1, i + d)
                m = ((a + b) / 2 - c).normalized() * R * 1.04 + c
                tube([a, m, b], .0066, r, smooth=2, seg=6, caps=False)
    for k in range(1, rows):
        for i in range(n):
            ball(.0125, r, pt(k, i, 1.045), sub=1)
    for z_, s in ((lat[-1], 1), (lat[0], -1)):
        rope([(math.cos(a) * R * 1.045 * math.cos(z_), math.sin(a) * R * 1.045 * math.cos(z_), c.z + math.sin(z_) * R * 1.045) for a in [TAU * i / 24 for i in range(24)]], .0125, r, closed=True, pitch=.07)
    rope(curve([(.055, .02, .318), (.10, .05, .350), (.05, .08, .385), (-.02, .04, .365), (-.055, -.02, .318)], 6), .0115, r, pitch=.07)
    # Rests in a small twist of rope
    rope([(math.cos(a) * .088, math.sin(a) * .088, .017) for a in [TAU * i / 24 for i in range(24)]], .017, r, closed=True, pitch=.09)


@prop(MAP, 3, "ship-in-a-bottle", "Miniature ship in a bottle", 50,
      "A tiny three-masted ship under sail inside a clear bottle, on an oak cradle.",
      "The rarest find on the map. Mantelpieces and window sills only.", "box", "glass", yaw=14)
def ship_in_a_bottle():
    cz = .165

    def bottle():
        lathe(rounded([(0, 0), (.108, 0, .022), (.114, .03, .02), (.114, .285, .055), (.060, .365, .035), (.036, .405, .02), (.034, .480), (.046, .486, .007), (.046, .516, .008), (.027, .518),
                       (.026, .405, .02), (.052, .360, .035), (.105, .283, .05), (.105, .032, .014), (0, .016)], 2), M.glass("#f0fbff", rough=.02), seg=28)
        lathe(rounded([(0, .455), (.024, .455), (.026, .510), (.035, .556, .007), (0, .558)]), M.smooth("#b5452e", .35, coat=.4), seg=18)
        hoop(.049, .006, hemp(), (0, 0, .47), n=22, seg=6)
    moved(group(bottle), (-.26, 0, cz), (0, 90, 0))
    # Sea: a slice of modelled waves in the lower third of the bottle
    def sea(u, v):
        x = -.215 + .262 * u
        w = .098 * math.sqrt(max(0, 1 - max(0, abs(u - .5) * 2 - .82) ** 2 * 9))
        return (x, (v - .5) * 2 * w * .97, cz - .034 + .0065 * math.sin(u * 22 + v * 5) * math.cos(v * 9))
    sheet(30, 14, sea, .004, M.smooth("#2b7f9c", .12, coat=1, mottle=2.5, bump=1.2), soft=0)
    lathe(rounded([(0, 0), (.095, 0), (.095, .250), (0, .250)], 1), M.smooth("#1f5f7c", .2), (-.205, 0, cz - .036), (0, 90, 0), seg=30, bend=lambda p: V(-max(-p.x, 0) if False else min(p.x, 0) if False else p.x, p.y, p.z)) if False else None
    hullm, cream = M.painted("#8a4b2a", chips=0, lines=.3), M.canvas("#fbf1da", weave=.8, sheen=0)

    def ship():
        ball(1, hullm, (0, 0, .010), scale=(.092, .024, .026), sub=3, shape=lambda v: V(v.x, v.y * (1 - .3 * max(0, v.x) ** 2), min(v.z, .45) + .42 * v.x * v.x))
        box(.050, .030, .014, hullm, (-.062, 0, .033), bevel=.003)
        for s in (-1, 1):
            tube([(-.090, s * .0145, .033), (-.03, s * .0235, .0235), (.04, s * .0205, .0235), (.088, s * .006, .034)], .0022, brass(), smooth=3, seg=6)
        tube([(.080, 0, .030), (.128, 0, .050)], .0026, oak(), seg=6)
        for x, h, sails in ((-.052, .098, ((.030, .030, .020), (.066, .024, .016))), (.004, .122, ((.030, .040, .026), (.070, .031, .021), (.101, .022, .014))), (.054, .100, ((.028, .032, .022), (.064, .025, .017)))):
            tube([(x, 0, .015), (x, 0, .012 + h)], .0024, oak(), seg=6)
            for z, w, hh in sails:
                tube([(x, -w * .9, z + hh * 1.25), (x, w * .9, z + hh * 1.25)], .0017, oak(), seg=6)
                sheet(5, 6, lambda u, v, x=x, z=z, w=w, hh=hh: (x + .003 + .013 * math.sin(math.pi * u) * (1 - .3 * v), (v - .5) * 2 * w * (.82 + .16 * (1 - u)), z + hh * 1.25 * u), .0012, cream, soft=0)
            box(.014, .0012, .006, M.smooth("cherry", .5), (x - .008, 0, .012 + h), bevel=.0003)
        for s in (-1, 1):
            for x0, z0, x1 in ((.004, .125, -.050), (.004, .125, .050), (.054, .105, .122)):
                tube([(x0, 0, z0), (x1, s * .012 if x1 < .1 else 0, .036)], .0008, hemp(), seg=4, caps=False)
    moved(group(ship), (-.085, 0, cz - .040), (0, -3, 8))
    w = oak("#7a4522")
    for x in (-.17, .055):
        arc = [(math.cos(a) * .121, cz + math.sin(a) * .121) for a in [math.radians(-28 - 124 * i / 12) for i in range(13)]]
        plate([(-.115, 0), (.115, 0), (.125, .03), (arc[0][0] + .012, arc[0][1] + .008)] + arc + [(arc[-1][0] - .012, arc[-1][1] + .008), (-.125, .03)], .036, w, (x, 0, 0), (90, 0, 90), bevel=.007, seg=3, grain="x")
    for s in (-1, 1):
        beam((-.17, s * .085, .026), (.055, s * .085, .026), .026, .026, w, bevel=.006)
    box(.085, .006, .026, brass(), (-.0575, -.1005, .026), bevel=.002)
