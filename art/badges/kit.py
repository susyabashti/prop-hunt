"""Badge maker: metal, enamel and gem parts for medals, drawn with Blender's Cycles.
A badge lies in the x-y plane, about one unit in radius, and faces +z."""
import bpy, math, os, random
from math import sin, cos, pi, tau, hypot, atan2
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../content/ui/fonts/lilita-one.ttf')
MATS = {}
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); MATS.clear()
    s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.use_denoising = True; s.cycles.max_bounces = 5; s.cycles.glossy_bounces = 4
    s.render.film_transparent = True; s.view_settings.view_transform = 'Standard'; s.view_settings.look = 'None'
    s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGBA'
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); s.collection.objects.link(cam); s.camera = cam
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = 2.7; cam.location = (0, 0, 8)
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; n, l = w.node_tree.nodes, w.node_tree.links
    # A small studio to reflect: dark floor, bright sky, a dim band behind the camera.
    tc = n.new('ShaderNodeTexCoord'); sep = n.new('ShaderNodeSeparateXYZ'); ramp = n.new('ShaderNodeValToRGB'); mp = n.new('ShaderNodeMapRange'); mp.inputs[1].default_value = -1
    l.new(tc.outputs['Generated'], sep.inputs[0]); l.new(sep.outputs[1], mp.inputs[0]); l.new(mp.outputs[0], ramp.inputs[0])
    e = ramp.color_ramp.elements; e[0].position = 0; e[0].color = (.10, .07, .06, 1); e[1].position = 1; e[1].color = (.75, .82, .95, 1)
    for p, c in [(.30, (.05, .035, .03, 1)), (.44, (.50, .42, .34, 1)), (.56, (.56, .53, .5, 1)), (.64, (.12, .11, .12, 1)), (.78, (1.1, 1.1, 1.1, 1))]: k = e.new(p); k.color = c
    l.new(ramp.outputs[0], n['Background'].inputs[0]); n['Background'].inputs[1].default_value = 1.0
    def area(x, y, z, sx, sy, p, c):
        d = bpy.data.lights.new('a', 'AREA'); d.shape = 'RECTANGLE'; d.size = sx; d.size_y = sy; d.energy = p; d.color = c; o = bpy.data.objects.new('a', d); s.collection.objects.link(o); o.location = (x, y, z)
        from mathutils import Vector; o.rotation_euler = (-Vector((x, y, z))).to_track_quat('-Z', 'Y').to_euler()
    area(-3.2, 4.2, 4.2, 3, 1.5, 520, (1, .97, .9)); area(4.4, 1.0, 2.6, .8, 3.4, 260, (1, .86, .7)); area(-1, -4.4, 2.2, 4, .7, 130, (.75, .85, 1))
def add(name, data, mat, loc=(0, 0, 0), rot=0):
    o = bpy.data.objects.new(name, data); bpy.context.scene.collection.objects.link(o); o.location = loc; o.rotation_euler[2] = rot
    if mat and not data.materials: data.materials.append(mat)
    return o
def metal(c, rough=.2, wear=.5, old=.6):
    k = ('m', c, rough, wear, old)
    if k in MATS: return MATS[k]
    m = MATS[k] = bpy.data.materials.new('metal'); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; b = n['Principled BSDF']; b.inputs['Metallic'].default_value = 1
    ao = n.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = .12; ao.samples = 6
    mix = n.new('ShaderNodeMix'); mix.data_type = 'RGBA'; pw = n.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 1 + 2 * old
    l.new(ao.outputs['AO'], pw.inputs[0]); l.new(pw.outputs[0], mix.inputs['Factor']); mix.inputs['A'].default_value = (c[0] * .12, c[1] * .09, c[2] * .07, 1); mix.inputs['B'].default_value = (*c, 1); l.new(mix.outputs['Result'], b.inputs['Base Color'])
    tc = n.new('ShaderNodeTexCoord'); no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 5; no.inputs['Detail'].default_value = 6; l.new(tc.outputs['Object'], no.inputs[0])
    mr = n.new('ShaderNodeMapRange'); mr.inputs[3].default_value = rough * (1 - .5 * wear); mr.inputs[4].default_value = rough * (1 + 1.2 * wear); l.new(no.outputs[0], mr.inputs[0]); l.new(mr.outputs[0], b.inputs['Roughness'])
    n2 = n.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 9; n2.inputs['Detail'].default_value = 3; l.new(tc.outputs['Object'], n2.inputs[0]); bu = n.new('ShaderNodeBump'); bu.inputs['Strength'].default_value = .10 + .25 * wear; bu.inputs['Distance'].default_value = .02; l.new(n2.outputs[0], bu.inputs['Height']); l.new(bu.outputs[0], b.inputs['Normal'])
    return m
def enamel(c, rays=40, deep=.55, glow=0):
    k = ('e', c, rays, deep, glow)
    if k in MATS: return MATS[k]
    m = MATS[k] = bpy.data.materials.new('enamel'); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; b = n['Principled BSDF']
    b.inputs['Metallic'].default_value = .75; b.inputs['Roughness'].default_value = .28; b.inputs['Coat Weight'].default_value = 1; b.inputs['Coat Roughness'].default_value = .03
    tc = n.new('ShaderNodeTexCoord'); sep = n.new('ShaderNodeSeparateXYZ'); l.new(tc.outputs['Object'], sep.inputs[0]); at = n.new('ShaderNodeMath'); at.operation = 'ARCTAN2'; l.new(sep.outputs[1], at.inputs[0]); l.new(sep.outputs[0], at.inputs[1])
    mu = n.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = rays; l.new(at.outputs[0], mu.inputs[0]); si = n.new('ShaderNodeMath'); si.operation = 'SINE'; l.new(mu.outputs[0], si.inputs[0])
    bu = n.new('ShaderNodeBump'); bu.inputs['Strength'].default_value = .5 if rays else 0; bu.inputs['Distance'].default_value = .012; l.new(si.outputs[0], bu.inputs['Height']); l.new(bu.outputs[0], b.inputs['Normal'])
    ln = n.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; l.new(tc.outputs['Object'], ln.inputs[0]); r = n.new('ShaderNodeValToRGB'); l.new(ln.outputs['Value'], r.inputs[0]); r.color_ramp.elements[0].color = (*[min(1, x * 1.25 + .03) for x in c], 1); r.color_ramp.elements[1].color = (*[x * (1 - deep) for x in c], 1); r.color_ramp.elements[1].position = .95; l.new(r.outputs[0], b.inputs['Base Color'])
    if glow: b.inputs['Emission Color'].default_value = (*c, 1); b.inputs['Emission Strength'].default_value = glow
    return m
def gem(c, glow=.25):
    k = ('g', c, glow)
    if k in MATS: return MATS[k]
    m = MATS[k] = bpy.data.materials.new('gem'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Metallic'].default_value = .85; b.inputs['Roughness'].default_value = .09; b.inputs['Coat Weight'].default_value = 1; b.inputs['Coat Roughness'].default_value = .02
    b.inputs['Emission Color'].default_value = (*c, 1); b.inputs['Emission Strength'].default_value = glow; return m
def mesh(v, f, mat, name='m', loc=(0, 0, 0), rot=0, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update()
    if smooth: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    return add(name, me, mat, loc, rot)
def ngon(n, r, rot=0, r2=None):
    if r2 is None: return [(r * cos(rot + tau * i / n), r * sin(rot + tau * i / n)) for i in range(n)]
    return [((r if i % 2 == 0 else r2) * cos(rot + pi * i / n), (r if i % 2 == 0 else r2) * sin(rot + pi * i / n)) for i in range(2 * n)]
def plate(polys, z, th, mat, bev=.02, seg=2, loc=(0, 0), rot=0):
    """A flat piece with chamfered edges. polys[0] is the outline, the rest are holes."""
    cu = bpy.data.curves.new('plate', 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = max(th / 2 - bev, .001); cu.bevel_depth = bev; cu.bevel_resolution = seg; cu.offset = -bev
    for p in polys:
        s = cu.splines.new('POLY'); s.points.add(len(p) - 1); s.use_cyclic_u = True
        for q, (x, y) in zip(s.points, p): q.co = (x, y, 0, 1)
    return add('plate', cu, mat, (loc[0], loc[1], z + th / 2), rot)
def tube(pts, r, z, mat, closed=True, loc=(0, 0), rot=0, smooth=False, taper=None):
    cu = bpy.data.curves.new('tube', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 4; cu.use_fill_caps = True
    s = cu.splines.new('POLY'); s.points.add(len(pts) - 1); s.use_cyclic_u = closed
    for q, p in zip(s.points, pts): q.co = (p[0], p[1], p[2] if len(p) > 2 else 0, 1)
    if taper: s.points.foreach_set('radius', taper)
    s.use_smooth = True
    return add('tube', cu, mat, (loc[0], loc[1], z), rot)
def star(n, R, r, z, h, mat, rot=pi / 2, loc=(0, 0), base=.03):
    """A faceted star: every point has a ridge that runs to the middle."""
    p = ngon(n, R, rot, r); v = [(x, y, 0) for x, y in p] + [(x, y, base) for x, y in p] + [(0, 0, h)]; m = len(p)
    return mesh(v, [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)] + [(m + i, m + (i + 1) % m, 2 * m) for i in range(m)], mat, 'star', (loc[0], loc[1], z))
def lathe(prof, mat, z=0, n=96, loc=(0, 0), smooth=True):
    v, f, k = [], [], len(prof)
    for i in range(n):
        a = tau * i / n; v += [(r * cos(a), r * sin(a), h) for r, h in prof]
    for i in range(n):
        for j in range(k - 1): a, b = i * k + j, ((i + 1) % n) * k + j; f.append((a, b, b + 1, a + 1))
    o = mesh(v, f, mat, 'lathe', (loc[0], loc[1], z), smooth=smooth); return o
def ring(R, w, z, mat, h=.05): return lathe([(R - w, 0), (R - w, h * .5)] + [(R - w / 2 - w / 2 * cos(pi * (.08 + .84 * i / 10)), h * .5 + h * .62 * sin(pi * (.08 + .84 * i / 10))) for i in range(11)] + [(R, h * .5), (R, 0)], mat, z, 160)
def disc(R, z, mat, h=.03, dome=0, loc=(0, 0)): return lathe([(R, 0), (R, h * .7), (R - h * .3, h)] + [((R - h * .3) * cos(t * pi / 16), h + dome * sin(t * pi / 16)) for t in range(1, 9)], mat, z, loc=loc)
def ball(x, y, z, r, mat, flat=1):
    k = 'ball'; me = bpy.data.meshes.get(k + mat.name)
    if not me:
        import bmesh; bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=16, radius=1); me = bpy.data.meshes.new(k + mat.name); bm.to_mesh(me); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.materials.append(mat)
    o = add('ball', me, None, (x, y, z)); o.scale = (r, r, r * flat); return o
def jewel(x, y, z, r, mat, set_=None, n=8, h=.45):
    """A cut stone, in a round setting if a metal is given."""
    a = ngon(n, r, pi / n); b = ngon(n, r * .62); v = [(p[0], p[1], 0) for p in a] + [(p[0], p[1], r * h) for p in b]
    f = [tuple(range(n, 2 * n))]
    for i in range(n): f += [(i, n + (i + 1) % n, n + i), (i, (i + 1) % n, n + (i + 1) % n)]
    mesh(v, f, mat, 'jewel', (x, y, z))
    if set_: tube(ngon(40, r * 1.08), r * .16, z, set_, loc=(x, y))
def leaf(x, y, a, L, W, z, mat, h=.05, bend=0, tip=.55):
    n = 12; v, f = [], []
    for i in range(n + 1):
        t = i / n; w = W * (sin(pi * min(1, t ** tip)) ** .8 if 0 < t < 1 else 0); c = bend * t * t * L
        v += [(t * L, c + w, 0), (t * L, c, h * min(1, t * 7) * (.35 + .65 * sin(pi * min(1, t * .9 + .1)))), (t * L, c - w, 0)]
    for i in range(n): k = 3 * i; f += [(k, k + 1, k + 4, k + 3), (k + 1, k + 2, k + 5, k + 4)]
    return mesh(v, f, mat, 'leaf', (x, y, z), a)
def rope(R, r, z, mat, n=64, loc=(0, 0)):
    for i in range(n):
        a = tau * i / n; o = ball(loc[0] + R * cos(a), loc[1] + R * sin(a), z, r, mat); o.scale = (r * .62, r * 1.5, r); o.rotation_euler[2] = a + .75
def bullet(x, y, a, L, z, brass, tip, r=None):
    r = r or L * .13; prof = [(0, 0), (r * .98, 0), (r * 1.02, L * .012), (r * 1.02, L * .045), (r * .9, L * .055), (r * .9, L * .075), (r, L * .09), (r, L * .56), (r * .7, L * .64), (r * .7, L * .70)]; top = [(r * .66, L * .70), (r * .64, L * .78), (r * .5, L * .88), (r * .25, L * .97), (0, L)]
    for p, m in ((prof, brass), (top, tip)): o = lathe(p, m, z, 32, (x, y)); o.rotation_euler = (0, pi / 2, 0); o.rotation_euler = (o.rotation_euler[0], pi / 2, a)
def number(t, size, z, mat, th=.05, bev=.008, loc=(0, 0), grow=0):
    c = bpy.data.curves.new('num', 'FONT'); c.body = str(t); c.font = bpy.data.fonts.get('Lilita One') or bpy.data.fonts.load(FONT, check_existing=True); c.size = size; c.extrude = th / 2; c.bevel_depth = bev; c.bevel_resolution = 2; c.offset = grow; c.align_x = 'CENTER'; o = add('num', c, mat)
    bpy.context.view_layer.update(); b = o.bound_box; o.location = (loc[0] - (b[0][0] + b[6][0]) / 2, loc[1] - (b[0][1] + b[6][1]) / 2, z + th / 2); return o
def puff(poly, z, h, mat, holes=(), res=220, soft=.18, loc=(0, 0)):
    """A soft, swollen shape inside an outline, such as a leaf of gold pressed from behind."""
    import numpy as np; from PIL import Image, ImageDraw; from scipy.ndimage import distance_transform_edt as edt, gaussian_filter as gf
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]; x0, y0 = min(xs) - .03, min(ys) - .03; s = max(max(xs) - x0, max(ys) - y0) + .03; k = 2; im = Image.new('L', (res * k, res * k)); d = ImageDraw.Draw(im); q = lambda P: [((x - x0) / s * res * k, (y - y0) / s * res * k) for x, y in P]
    d.polygon(q(poly), fill=255); [d.polygon(q(p), fill=0) for p in holes]; m = np.array(im.resize((res, res), Image.BOX)) > 127; e = edt(m) * s / res; H = h * np.sqrt(np.clip(1 - (1 - np.clip(e / soft, 0, 1)) ** 2, 0, 1)); H = gf(H, 1.6)
    idx = -np.ones((res, res), int); ys_, xs_ = np.nonzero(m); idx[ys_, xs_] = range(len(ys_)); v = [(x0 + (x + .5) * s / res, y0 + (y + .5) * s / res, float(H[y, x])) for y, x in zip(ys_, xs_)]
    a, b, c, dd = idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]; g = (a >= 0) & (b >= 0) & (c >= 0) & (dd >= 0); f = list(map(tuple, np.stack([a[g], b[g], c[g], dd[g]], 1).tolist())); return mesh(v, f, mat, 'puff', (loc[0], loc[1], z), smooth=True)
def smooth(P, n=8, closed=True):
    out = []; m = len(P)
    for i in range(m if closed else m - 1):
        p0, p1, p2, p3 = [P[(i + k) % m] if closed else P[min(max(i + k, 0), m - 1)] for k in (-1, 0, 1, 2)]
        for j in range(n):
            t = j / n; out.append(tuple(.5 * (2 * p1[c] + (p2[c] - p0[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t * t + (3 * p1[c] - p0[c] - 3 * p2[c] + p3[c]) * t ** 3) for c in (0, 1)))
    return out if closed else out + [P[-1]]
def shoot(path, size=320, samples=40, scale=None):
    s = bpy.context.scene; s.render.resolution_x = s.render.resolution_y = size; s.cycles.samples = samples; s.render.filepath = path
    if scale: s.camera.data.ortho_scale = scale
    bpy.ops.render.render(write_still=True)

def finish(path, lift=1.12, glow=.35):
    import numpy as np; from PIL import Image; from scipy.ndimage import gaussian_filter as gf
    a = np.array(Image.open(path).convert('RGBA')).astype(float) / 255; c, al = a[..., :3], a[..., 3:]; c = np.clip(c * lift, 0, 1); c = c + .16 * (c - .42) * (1 - np.abs(2 * c - 1)) * 2; hot = np.clip(c - .82, 0, 1) * al / .18; r = a.shape[0] / 90
    g = np.stack([gf(hot[..., i], r) for i in range(3)], -1); c = 1 - (1 - np.clip(c, 0, 1)) * (1 - glow * np.clip(g, 0, 1)); Image.fromarray((np.concatenate([np.clip(c, 0, 1), al], -1) * 255 + .5).astype('uint8')).save(path)
