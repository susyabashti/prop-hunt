"""Chunky, bevelled building blocks.

Every function here makes one part of a prop, already bevelled, with a material and with two
per-vertex attributes that the materials read:

  gco  position inside the part, in metres, with the grain running along Z. It is stored before
       the part is bent or placed, so wood grain and weave follow the part wherever it goes.
  rnd  one random number per part, so that no two planks have exactly the same colour.

Units are metres and Z is up. The export step converts to +Y up.
"""
import math
import random

import bpy  # first: it makes bmesh and mathutils importable
import bmesh
from mathutils import Euler, Matrix, Vector, noise

TAU = math.tau


class Prop:
    """The parts of the prop being built, and its own repeatable random numbers."""

    def __init__(self, seed):
        self.parts = []
        self.rng = random.Random(seed)


_current = Prop("default")


def begin(seed):
    global _current
    _current = Prop(seed)
    return _current


def rng():
    return _current.rng


def V(*a):
    return Vector(a)


# ---------------------------------------------------------------- finishing a part


def _seams_by_axis(bm):
    """Cut the UVs where the surface turns from one main direction to another."""

    def side(n):
        a = [abs(c) for c in n]
        i = a.index(max(a))
        return i * 2 + (n[i] < 0)

    bm.faces.ensure_lookup_table()
    sides = {f.index: side(f.normal) for f in bm.faces}
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a, b = e.link_faces
            if sides[a.index] != sides[b.index]:
                e.seam = True


def part(bm, mat, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, grain="z", g=1.0, bend=None,
         axis_seams=False, centre_grain=False, raw=False, keep=True, matrix=None):
    """Turn a bmesh into a finished part. Rotations are in degrees.
    `raw` keeps the exact part coordinates, for materials that change through the thickness,
    such as crust and crumb."""
    bm.normal_update()
    if axis_seams:
        for i, f in enumerate(bm.faces):
            f.index = i
        _seams_by_axis(bm)
    me = bpy.data.meshes.new("part")
    r = _current.rng
    gl = bm.verts.layers.float_vector.new("gco")
    rl = bm.verts.layers.float.new("rnd")
    rnd = r.random()
    off = V(0, 0, 0 if raw else r.uniform(-9, 9))
    if not (centre_grain or raw):
        a = r.uniform(0, TAU)
        off += V(math.cos(a), math.sin(a), 0) * r.uniform(0.25, 0.6)
    for v in bm.verts:
        c = v.co
        q = {"z": V(c.x, c.y, c.z), "x": V(c.y, c.z, c.x), "y": V(c.z, c.x, c.y)}[grain]
        v[gl] = q * g + off
        v[rl] = rnd
    if bend:
        for v in bm.verts:
            v.co = Vector(bend(v.co.copy()))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    ob = bpy.data.objects.new("part", me)
    s = scale if hasattr(scale, "__len__") else (scale,) * 3
    m = Matrix.LocRotScale(Vector(loc), Euler([math.radians(a) for a in rot], "XYZ"), Vector(s))
    me.transform(matrix @ m if matrix is not None else m)
    if m.determinant() < 0:
        me.flip_normals()
    ob["mat"] = mat.key
    ob["_spec"] = mat.key
    SPECS[mat.key] = mat
    bpy.context.scene.collection.objects.link(ob)
    if keep:
        _current.parts.append(ob)
    return ob


SPECS = {}


def moved(obs, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Place a group of parts together."""
    s = scale if hasattr(scale, "__len__") else (scale,) * 3
    m = Matrix.LocRotScale(Vector(loc), Euler([math.radians(a) for a in rot], "XYZ"), Vector(s))
    for o in obs:
        o.data.transform(m)
        if m.determinant() < 0:
            o.data.flip_normals()
    return obs


def group(fn, *a, **k):
    """Run a builder and return just the parts it made."""
    n = len(_current.parts)
    fn(*a, **k)
    return _current.parts[n:]


# ---------------------------------------------------------------- boxes and planks


def box(sx, sy, sz, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=None, seg=2, wonk=0.0, cuts=None,
        taper=None, bend=None, grain=None, **kw):
    """A block with rounded edges. `wonk` nudges the corners so it looks hand cut.
    `taper` scales the top: (x, y). `cuts` subdivides it so that it can be bent."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    small = min(sx, sy, sz)
    r = _current.rng
    for v in bm.verts:
        top = v.co.z > 0
        v.co = V(v.co.x * sx, v.co.y * sy, v.co.z * sz)
        if taper and top:
            v.co.x *= taper[0]
            v.co.y *= taper[1]
        if wonk:
            v.co += V(*(r.uniform(-1, 1) * wonk * small for _ in range(3)))
    b = small * 0.18 if bevel is None else bevel
    if cuts:
        dims = [sx, sy, sz]
        for ax, n in enumerate(cuts):
            if n:
                es = [e for e in bm.edges
                      if abs((e.verts[0].co - e.verts[1].co)[ax]) > dims[ax] * 0.6]
                bmesh.ops.subdivide_edges(bm, edges=es, cuts=n, use_grid_fill=True)
        sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle() > 0.6]
    else:
        sharp = list(bm.edges)
    bm.normal_update()
    if b > 0:
        bmesh.ops.bevel(bm, geom=sharp, offset=b, segments=seg, profile=0.5, affect="EDGES",
                        clamp_overlap=True)
    if grain is None:
        grain = "xyz"[[sx, sy, sz].index(max(sx, sy, sz))]
    return part(bm, mat, loc, rot, bend=bend, grain=grain, axis_seams=True, **kw)


def beam(a, b, w, d, mat, up=(0, 0, 1), **kw):
    """A plank from point a to point b."""
    a, b = Vector(a), Vector(b)
    z = (b - a).normalized()
    u = Vector(up)
    if abs(z.dot(u.normalized())) > 0.98:
        u = V(0, 1, 0)
    x = u.cross(z).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = (a + b) / 2
    return box(w, d, (b - a).length, mat, matrix=m, grain="z", **kw)


# ---------------------------------------------------------------- turned shapes


def rounded(pts, seg=3):
    """A polyline whose corners are rounded. Points are (r, z) or (r, z, corner radius)."""
    out = []
    n = len(pts)
    for i, p in enumerate(pts):
        c = Vector(p[:2])
        rad = p[2] if len(p) > 2 else 0
        if rad and 0 < i < n - 1:
            a, b = Vector(pts[i - 1][:2]), Vector(pts[i + 1][:2])
            da, db = a - c, b - c
            la, lb = da.length, db.length
            k = min(rad, la * 0.49, lb * 0.49)
            p0, p1 = c + da / la * k, c + db / lb * k
            for j in range(seg + 1):
                t = j / seg
                out.append(p0.lerp(c, t).lerp(c.lerp(p1, t), t))
        else:
            out.append(c)
    return out


def curve(pts, n=6):
    """A smooth curve through the points."""
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for j in range(n):
            t = j / n
            out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (3 * b - a - 3 * c + d) * t ** 3))
    out.append(P[-2])
    return out


def lathe(profile, mat, loc=(0, 0, 0), rot=(0, 0, 0), seg=40, wobble=0.0, flute=None, bend=None,
          arc=None, **kw):
    """Spin a (r, z) profile around Z. `flute` = (count, depth) gives a scalloped wall."""
    pts = [Vector(p[:2]) for p in profile]
    bm = bmesh.new()
    rings = []
    ph = _current.rng.uniform(0, 9)
    for p in pts:
        if p.x < 1e-5:
            rings.append([bm.verts.new((0, 0, p.y))])
            continue
        ring = []
        for i in range(seg):
            a = TAU * i / seg
            r = p.x
            if flute:
                r *= 1 + flute[1] * math.cos(a * flute[0])
            if wobble:
                r *= 1 + wobble * noise.noise(V(math.cos(a) * 1.3, math.sin(a) * 1.3, p.y * 3 + ph))
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), p.y)))
        rings.append(ring)
    turn = 0.0
    for k in range(len(rings) - 1):
        A, B = rings[k], rings[k + 1]
        if len(A) == 1 and len(B) == 1:
            continue
        for i in range(seg):
            j = (i + 1) % seg
            if len(A) == 1:
                bm.faces.new((A[0], B[j], B[i]))
            elif len(B) == 1:
                bm.faces.new((A[i], A[j], B[0]))
            else:
                bm.faces.new((A[i], A[j], B[j], B[i]))
        if 0 < k and len(A) > 1:
            d0, d1 = pts[k] - pts[k - 1], pts[k + 1] - pts[k]
            if d0.length > 1e-7 and d1.length > 1e-7:
                turn += d0.angle(d1)
            if turn > 0.9:
                turn = 0
                for i in range(seg):
                    e = bm.edges.get((A[i], A[(i + 1) % seg]))
                    if e:
                        e.seam = True
        if len(A) > 1 and len(B) > 1:
            e = bm.edges.get((A[0], B[0]))
            if e:
                e.seam = True
    if len(rings[0]) > 1 and len(rings[-1]) > 1 and (pts[0] - pts[-1]).length < 1e-5:
        bmesh.ops.remove_doubles(bm, verts=rings[0] + rings[-1], dist=1e-5)
    return part(bm, mat, loc, rot, bend=bend, **kw)


def cyl(r, h, mat, loc=(0, 0, 0), rot=(0, 0, 0), r2=None, bevel=None, seg=28, **kw):
    """A cylinder standing on its base, with rounded rims."""
    r2 = r if r2 is None else r2
    b = min(r, r2, h) * 0.2 if bevel is None else bevel
    return lathe(rounded([(0, 0), (r, 0, b), (r2, h, b), (0, h)]), mat, loc, rot, seg=seg, **kw)


def ring(r, thick, h, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=None, seg=40, **kw):
    """A flat band: inner radius r, wall `thick`, height h."""
    b = min(thick, h) * 0.3 if bevel is None else bevel
    q = [(r, h / 2), (r, h, b), (r + thick, h, b), (r + thick, 0, b), (r, 0, b), (r, h / 2)]
    return lathe(rounded(q, 2), mat, loc, rot, seg=seg, **kw)


def ball(r, mat, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, sub=3, shape=None, **kw):
    """A sphere with even faces. `shape(v)` can push the points around."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2 ** sub - 1, use_grid_fill=True)
    s = scale if hasattr(scale, "__len__") else (scale,) * 3
    for v in bm.verts:
        c = v.co
        x2, y2, z2 = c.x ** 2, c.y ** 2, c.z ** 2
        n = V(c.x * math.sqrt(1 - y2 / 2 - z2 / 2 + y2 * z2 / 3),
              c.y * math.sqrt(1 - z2 / 2 - x2 / 2 + z2 * x2 / 3),
              c.z * math.sqrt(1 - x2 / 2 - y2 / 2 + x2 * y2 / 3))
        if shape:
            n = Vector(shape(n))
        v.co = V(n.x * r * s[0], n.y * r * s[1], n.z * r * s[2])
    return part(bm, mat, loc, rot, axis_seams=True, **kw)


def bolt(loc, mat, r=0.02, rot=(0, 0, 0), h=0.6, seg=10):
    """A domed rivet or nail head, pointing along Z before rotation."""
    pr = [(0, 0), (r, 0)] + [(r * math.cos(a), r * h * math.sin(a)) for a in (0.5, 1.0)] + [(0, r * h)]
    pr = [(0, r * h), (r * 0.62, r * h * 0.86), (r * 0.95, r * h * 0.45), (r, -r * 0.2)][::-1]
    return lathe(pr, mat, loc, rot, seg=seg)


# ---------------------------------------------------------------- swept shapes


def _frames(P, closed):
    n = len(P)
    T = []
    for i in range(n):
        if closed:
            d = P[(i + 1) % n] - P[i - 1]
        else:
            d = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        T.append(d.normalized())
    u = V(0, 0, 1) if abs(T[0].z) < 0.9 else V(1, 0, 0)
    X = [(u - T[0] * u.dot(T[0])).normalized()]
    for i in range(1, n):
        x = X[-1]
        ax = T[i - 1].cross(T[i])
        if ax.length > 1e-8:
            ang = T[i - 1].angle(T[i])
            x = Matrix.Rotation(ang, 3, ax.normalized()) @ x
        X.append((x - T[i] * x.dot(T[i])).normalized())
    if closed:
        ax = T[-1].cross(T[0])
        x = X[-1]
        if ax.length > 1e-8:
            x = Matrix.Rotation(T[-1].angle(T[0]), 3, ax.normalized()) @ x
        gap = math.atan2(T[0].dot(x.cross(X[0])), x.dot(X[0]))
        X = [Matrix.Rotation(gap * i / n, 3, T[i]) @ X[i] for i in range(n)]
    return [(t, x, t.cross(x)) for t, x in zip(T, X)]


def tube(points, r, mat, seg=10, closed=False, radii=None, flat=1.0, caps=True, outline=None,
         g=1.0, smooth=0, twist=0.0, loc=(0, 0, 0), rot=(0, 0, 0), matrix=None):
    """Sweep a round (or `outline`) section along a path, with rounded ends.
    `flat` squashes the section. `radii` sets a thickness for each point."""
    P = [Vector(p) for p in points]
    R = list(radii) if radii else [1.0] * len(P)
    if smooth:
        if closed:
            Q = P[-1:] + P + P[:2]
            RR = R[-1:] + R + R[:2]
            P2 = curve(Q, smooth)[smooth:-smooth]
            R2 = [x[0] for x in curve([(a, 0, 0) for a in RR], smooth)][smooth:-smooth]
            P, R = P2[:-1] if (P2[0] - P2[-1]).length < 1e-6 else P2, R2
        else:
            P, R = curve(P, smooth), [x[0] for x in curve([(a, 0, 0) for a in R], smooth)]
    sec = outline or [(math.cos(TAU * i / seg), math.sin(TAU * i / seg) * flat) for i in range(seg)]
    if not closed and caps:
        # Round the ends by adding two shrinking rings
        d0, d1 = (P[0] - P[1]).normalized(), (P[-1] - P[-2]).normalized()
        a, b = R[0] * r, R[-1] * r
        P = [P[0] + d0 * a * 0.45, P[0] + d0 * a * 0.3] + P + [P[-1] + d1 * b * 0.3, P[-1] + d1 * b * 0.45]
        R = [R[0] * 0.45, R[0] * 0.8] + R + [R[-1] * 0.8, R[-1] * 0.45]
    F = _frames(P, closed)
    bm = bmesh.new()
    gl = bm.verts.layers.float_vector.new("gco")
    rl = bm.verts.layers.float.new("rnd")
    q = _current.rng
    rnd, oz = q.random(), q.uniform(-9, 9)
    rings, s = [], 0.0
    for i, (p, (t, x, y)) in enumerate(zip(P, F)):
        if i:
            s += (p - P[i - 1]).length
        ring_ = []
        for (u, v) in sec:
            if twist:
                c, si = math.cos(twist * s), math.sin(twist * s)
                u, v = u * c - v * si, u * si + v * c
            w = bm.verts.new(p + (x * u + y * v) * r * R[i])
            w[gl] = V(u * r * g, v * r * g, s * g + oz)
            w[rl] = rnd
            ring_.append(w)
        rings.append(ring_)
    m = len(sec)
    N = len(rings)
    for i in range(N if closed else N - 1):
        A, B = rings[i], rings[(i + 1) % N]
        for j in range(m):
            k = (j + 1) % m
            bm.faces.new((A[j], A[k], B[k], B[j]))
        e = bm.edges.get((A[0], B[0]))
        e.seam = True
    if closed:
        for j in range(m):
            bm.edges.get((rings[0][j], rings[0][(j + 1) % m])).seam = True
    elif caps:
        for R_ in (rings[0], rings[-1]):
            f = bm.faces.new(R_)
            for e in f.edges:
                e.seam = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("part")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    ob = bpy.data.objects.new("part", me)
    mm = Matrix.LocRotScale(Vector(loc), Euler([math.radians(a) for a in rot], "XYZ"), V(1, 1, 1))
    me.transform(matrix @ mm if matrix is not None else mm)
    ob["mat"] = mat.key
    SPECS[mat.key] = mat
    bpy.context.scene.collection.objects.link(ob)
    _current.parts.append(ob)
    return ob


def circle(r, n=32, z=0.0, axis="z"):
    out = []
    for i in range(n):
        c, s = r * math.cos(TAU * i / n), r * math.sin(TAU * i / n)
        out.append({"z": (c, s, z), "x": (z, c, s), "y": (c, z, s)}[axis])
    return out


def hoop(R, r, mat, loc=(0, 0, 0), rot=(0, 0, 0), n=40, seg=10, flat=1.0, **kw):
    """A round ring lying flat."""
    return tube(circle(R, n), r, mat, seg=seg, closed=True, flat=flat, loc=loc, rot=rot, **kw)


def rope(points, r, mat, strands=3, pitch=None, closed=False, seg=6, step=None, loc=(0, 0, 0),
         rot=(0, 0, 0)):
    """Twisted rope along a path."""
    P = [Vector(p) for p in points]
    if closed:
        P = P + [P[0]]
    L = [0.0]
    for a, b in zip(P, P[1:]):
        L.append(L[-1] + (b - a).length)
    pitch = pitch or r * 7
    turns = max(1, round(L[-1] / pitch)) if closed else L[-1] / pitch
    n = max(8, int(L[-1] / (step or r * 1.1)))
    Q, j = [], 0
    for i in range(n if closed else n + 1):
        s = L[-1] * i / n
        while j < len(L) - 2 and L[j + 1] < s:
            j += 1
        Q.append(P[j].lerp(P[j + 1], (s - L[j]) / max(L[j + 1] - L[j], 1e-9)))
    F = _frames(Q, closed)
    out = []
    for k in range(strands):
        pts = []
        for i, (p, (t, x, y)) in enumerate(zip(Q, F)):
            a = TAU * (k / strands + turns * i / n)
            pts.append(p + (x * math.cos(a) + y * math.sin(a)) * r * 0.5)
        out.append(tube(pts, r * 0.56, mat, seg=seg, closed=closed, loc=loc, rot=rot))
    return out


# ---------------------------------------------------------------- flat cut-outs


def plate(outline, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=None, seg=2, bend=None,
          grain="y", **kw):
    """A flat shape cut from a sheet: outline in XY, thickness along Z, rounded edges."""
    bm = bmesh.new()
    vs = [bm.verts.new((p[0], p[1], -depth / 2)) for p in outline]
    f = bm.faces.new(vs)
    res = bmesh.ops.extrude_face_region(bm, geom=[f])
    top = [v for v in res["geom"] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top, vec=(0, 0, depth))
    bm.normal_update()
    b = depth * 0.25 if bevel is None else bevel
    rim = [e for e in bm.edges if len(e.link_faces) == 2
           and any(abs(f.normal.z) > 0.9 for f in e.link_faces)
           and any(abs(f.normal.z) < 0.1 for f in e.link_faces)]
    if b > 0:
        bmesh.ops.bevel(bm, geom=rim, offset=b, segments=seg, profile=0.5, affect="EDGES",
                        clamp_overlap=True)
    big = [f for f in bm.faces if len(f.verts) > 4]
    bmesh.ops.triangulate(bm, faces=big)
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a, c = (abs(f.normal.z) > 0.5 for f in e.link_faces)
            if a != c:
                e.seam = True
    side = [e for e in bm.edges if all(abs(f.normal.z) < 0.5 for f in e.link_faces)
            and abs(e.verts[0].co.z - e.verts[1].co.z) > depth * 0.3]
    if side:
        side[0].seam = True
    return part(bm, mat, loc, rot, bend=bend, grain=grain, **kw)


def smooth2d(pts, n=5, closed=True):
    """A rounded 2D outline through the points."""
    P = [V(p[0], p[1], 0) for p in pts]
    Q = P[-1:] + P + P[:2] if closed else P
    c = curve(Q, n)
    if closed:
        c = c[n:-n - 0][: len(P) * n]
    return [(p.x, p.y) for p in c]


def gear(r, teeth, w, mat, loc=(0, 0, 0), rot=(0, 0, 0), spokes=5, hub=0.24, rim=0.2, tooth=0.16,
         hub_mat=None):
    """A chunky gear lying flat, w thick."""

    def make():
        inner = r * (1 - rim)
        ring(inner, r * rim, w, mat, (0, 0, -w / 2), seg=teeth * 4)
        tw = TAU * r / teeth * 0.5
        for i in range(teeth):
            a = TAU * i / teeth
            box(r * tooth * 1.5, tw, w * 0.94, mat, (math.cos(a) * r * (1 + tooth * 0.42),
                math.sin(a) * r * (1 + tooth * 0.42), 0), (0, 0, math.degrees(a)),
                bevel=min(tw, w) * 0.2, bend=None)
        for i in range(spokes):
            a = TAU * (i + 0.5) / spokes
            box(inner - r * hub * 0.6, r * 0.17, w * 0.62, mat,
                (math.cos(a) * (inner + r * hub) / 2, math.sin(a) * (inner + r * hub) / 2, 0),
                (0, 0, math.degrees(a)), bevel=w * 0.12)
        cyl(r * hub, w * 1.25, hub_mat or mat, (0, 0, -w * 0.625), seg=24, bevel=w * 0.15)
        cyl(r * hub * 0.5, w * 1.6, hub_mat or mat, (0, 0, -w * 0.8), seg=16, bevel=w * 0.12)

    return moved(group(make), loc, rot)


# ---------------------------------------------------------------- soft shapes


def modifier(ob, kind, **kw):
    m = ob.modifiers.new("m", kind)
    for k, v in kw.items():
        setattr(m, k, v)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob


def melt(obs, voxel, mat, smooth=8, faces=4000, grain_scale=1.0, shape=None):
    """Fuse several parts into one smooth body, like moulded vinyl or carved wood."""
    P = _current.parts
    for o in obs:
        P.remove(o)
    base = join(obs)
    modifier(base, "REMESH", mode="VOXEL", voxel_size=voxel, use_smooth_shade=True)
    if smooth:
        modifier(base, "SMOOTH", factor=0.5, iterations=smooth)
    n = len(base.data.polygons) * 2
    if n > faces:
        modifier(base, "DECIMATE", ratio=faces / n)
    bm = bmesh.new()
    bm.from_mesh(base.data)
    for l in list(bm.verts.layers.float_vector) + list(bm.verts.layers.float):
        pass
    for name in ("gco",):
        l = bm.verts.layers.float_vector.get(name)
        if l:
            bm.verts.layers.float_vector.remove(l)
    l = bm.verts.layers.float.get("rnd")
    if l:
        bm.verts.layers.float.remove(l)
    for e in bm.edges:
        e.seam = False
    if shape:
        for v in bm.verts:
            v.co = Vector(shape(v.co.copy()))
    bpy.data.objects.remove(base)
    return part(bm, mat, axis_seams=True, g=grain_scale)


def carve(ob, cutters, mat=None):
    """Cut shapes out of a part. Materials see the exact part coordinates afterwards."""
    for c in cutters:
        _current.parts.remove(c)
    cut = join(cutters)
    modifier(ob, "BOOLEAN", object=cut, operation="DIFFERENCE", solver="EXACT", use_self=True)
    bpy.data.objects.remove(cut)
    me = ob.data
    r = _current.rng.random()
    for name in ("gco", "rnd"):
        if name in me.attributes:
            me.attributes.remove(me.attributes[name])
    me.attributes.new("gco", "FLOAT_VECTOR", "POINT").data.foreach_set(
        "vector", [c for v in me.vertices for c in v.co])
    me.attributes.new("rnd", "FLOAT", "POINT").data.foreach_set("value", [r] * len(me.vertices))
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    for i, f in enumerate(bm.faces):
        f.index = i
    _seams_by_axis(bm)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle() > 0.7:
            e.seam = True
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    if mat:
        ob["mat"] = mat.key
        SPECS[mat.key] = mat
    return ob


def join(obs):
    """Merge objects into the first one, keeping materials and attributes."""
    ctx = {"active_object": obs[0], "object": obs[0], "selected_objects": obs,
           "selected_editable_objects": obs}
    if len(obs) > 1:
        with bpy.context.temp_override(**ctx):
            bpy.ops.object.join()
    return obs[0]


def sheet(nx, ny, fn, thick, mat, soft=1, **kw):
    """Cloth: fn(u, v) gives a point for u and v from 0 to 1. Thickened and softened."""
    bm = bmesh.new()
    gl = {}
    vs = [[bm.verts.new(Vector(fn(i / nx, j / ny))) for j in range(ny + 1)] for i in range(nx + 1)]
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    bm.normal_update()
    ob = part(bm, mat, **kw)
    # Weave coordinates come from the sheet itself, so stripes follow the folds.
    at = ob.data.attributes["gco"].data
    k = 0
    lu = max((Vector(fn(1, .5)) - Vector(fn(0, .5))).length, 1e-3)
    lv = max((Vector(fn(.5, 1)) - Vector(fn(.5, 0))).length, 1e-3)
    for i in range(nx + 1):
        for j in range(ny + 1):
            at[k].vector = (i / nx * lu, 0, j / ny * lv)
            k += 1
    modifier(ob, "SOLIDIFY", thickness=thick, offset=0)
    if soft:
        modifier(ob, "SUBSURF", levels=soft)
    ob.data.shade_smooth()
    for e in ob.data.edges:
        e.use_seam = False
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for i, f in enumerate(bm.faces):
        f.index = i
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle() > 0.7:
            e.seam = True
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def leaf(mat, length, width, loc, rot, curl=0.35, fold=0.25, thick=None):
    """One plump leaf that starts at `loc` and points along +Y before rotation."""
    bm = bmesh.new()
    prof = [(0.0, 0.10), (0.18, 0.62), (0.45, 1.0), (0.75, 0.72), (1.0, 0.0)]
    rows = []
    for t, w in prof:
        y = t * length
        z = curl * length * (t - t * t * 1.5)
        x = w * width / 2
        zz = z + fold * x
        if w == 0:
            rows.append([bm.verts.new((0, y, z))])
        else:
            rows.append([bm.verts.new((-x, y, zz)), bm.verts.new((0, y, z)), bm.verts.new((x, y, zz))])
    for a, b in zip(rows, rows[1:]):
        if len(b) == 1:
            bm.faces.new((a[0], a[1], b[0]))
            bm.faces.new((a[1], a[2], b[0]))
        else:
            bm.faces.new((a[0], a[1], b[1], b[0]))
            bm.faces.new((a[1], a[2], b[2], b[1]))
    return part(bm, mat, loc, rot, grain="y", centre_grain=True)
