"""Build the gloves: python -m hands.build [cut ...]

Writes build/hands/<cut>.glb with a pair of gloves on one skeleton each (wrist at the origin of its hand,
metres, +x little finger, +y back of the hand, +z fingertips) and the textures finishes read:
  <cut>-detail.png  red and green: slope of seams, stitches and creases, blue: how deep they lie
  <cut>-masks.png   red: occlusion, green: spots that rub, blue: material number x 25
"""
import os
import sys

import bpy  # noqa: F401  first, because the other Blender modules depend on it
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

import detail
from gltf import Glb
from hands import arm, base, gloves, size
from hands.base import FINGERS, LINKS, unit

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "build/hands")
FACES = 7000
CUFF_BOX = (.66, .02, .98, .30)  # the part of the texture left for a long cuff
SIZE = int(os.environ.get("HAND_TEXELS", 4096))


def finger_share(mesh, joints):
    J = [j.name for j in joints]
    return np.stack([mesh["w"][:, [J.index(b) for b in LINKS[f][(0 if f == "thumb" else 1):-1]]].sum(1) for f in FINGERS], 1)


def wrist_edge(v, f, same):
    """The open edge of the glove as 44 evenly spaced points."""
    tri = same[f]
    count = {}
    for t in tri:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            count[(a, b)] = count.get((a, b), 0) + 1
    nxt = {a: b for a, b in count if (b, a) not in count}
    first = {}
    for i, s in enumerate(same):
        first.setdefault(s, i)
    start = next(iter(nxt))
    loop = [start]
    while nxt[loop[-1]] != start:
        loop.append(nxt[loop[-1]])
    idx = np.array([first[s] for s in loop])
    P = v[idx]
    # even spacing
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1))])
    u = np.linspace(0, s[-1], 45)[:-1]
    return np.stack([np.interp(u, s, np.append(P[:, k], P[0, k])) for k in range(3)], 1)


def hem(R):
    """Turn the wrist edge over into a soft rolled hem. Returns rings of points."""
    out = R - R.mean(0)
    out[:, 2] = 0
    out = unit(out)
    back = np.array([0, 0, -1.0])
    prof = [(-3.0, -.7), (0.6, .3), (2.4, 1.0), (4.6, 1.25), (6.6, .9), (7.6, 0), (7.4, -1.1), (6.0, -1.7), (2.0, -1.9), (-8.0, -2.1)]
    return [R + back * a + out * b for a, b in prof]


def cuff(R, prof, lap, who):
    """Carry the glove on up the arm of `who`. The first rings ease from the wrist edge into the round of the arm.
    lap: how far the cuff is sewn over the glove, or 0 for a glove made in one piece."""
    c = R.mean(0)
    a = np.arctan2((R[:, 1] - c[1]) / np.ptp(R[:, 1]), (R[:, 0] - c[0]) / np.ptp(R[:, 0]))
    side = unit((R - c) * [1, 1, 0])
    rings = [R + [0, 0, lap] - side * .3, R + [0, 0, lap + .5] + side * .55, R + [0, 0, lap - .5] + side * 1.05] if lap else [R + [0, 0, 1.5] - side * .35]
    tip = min(range(len(prof)), key=lambda i: prof[i][0])
    for i, (z, off) in enumerate(prof):
        inside = i > tip  # The lining goes back in, narrower than the arm at that place, so it stays under the glove.
        x, y = arm.outline(z + 6 * inside, a, who, gloved=inside)
        x1, y1 = arm.outline(z + 6 * inside, a + 1e-3, who, gloved=inside)
        n = unit(np.stack([y1 - y, x - x1], 1))
        wave = gloves.noise(np.stack([np.cos(a) * 20, np.sin(a) * 20, np.full(len(a), z * .9)], 1), 14.0) - .5
        q = np.stack([x + n[:, 0] * (off + 1.8 * wave), y + n[:, 1] * (off + 1.8 * wave), np.full(len(a), z)], 1)
        t = min(1, (i + 1) / 3) if i < len(prof) - 1 else .6
        q[:, :2] = q[:, :2] * t + (R + side * ((1.0 if lap else .15) if i < 3 else -.9))[:, :2] * (1 - t)
        if i < 2:
            q[:, 2] = np.minimum(z, R[:, 2] - 2.0 * (i + 1))
        rings.append(q)
    return rings


def strip_uv(rings, box, rows=2):
    """Lay a tube out as rows of texture inside box (u0, v0, u1, v1)."""
    n, m = len(rings), len(rings[0])
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff([r[0] for r in rings], axis=0), axis=1))])
    along /= along[-1]
    u0, v0, u1, v1 = box
    v, uv, f = [], [], []
    per = m // rows
    h = (v1 - v0) / rows
    for r in range(rows):
        base_ = len(v)
        for i in range(n):
            for j in range(per + 1):
                v.append((i, (r * per + j) % m))
                uv.append((u0 + (u1 - u0) * j / per, v0 + h * (r + .04 + .92 * along[i])))
        w = per + 1
        for i in range(n - 1):
            for j in range(per):
                a, b = base_ + i * w + j, base_ + i * w + j + 1
                f += [(a, b, b + w), (a, b + w, a + w)]
    V = np.array([rings[i][j] for i, j in v])
    return V, np.array(uv), np.array(f)


def smooth_normals(v, f):
    key = np.unique(np.round(v, 3), axis=0, return_inverse=True)[1].reshape(-1)
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    acc = np.zeros((key.max() + 1, 3))
    for k in range(3):
        np.add.at(acc, key[f[:, k]], fn)
    return unit(acc[key])


def outward(v, n, f):
    """Make the winding agree with the normals."""
    g = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    bad = (g * n[f].sum(1)).sum(1) < 0
    f = f.copy()
    f[bad] = f[bad][:, [0, 2, 1]]
    return f


def reduce(v, n, uv, f, w, same, faces):
    """Fewer triangles for the game, keeping the texture layout and the smooth shading."""
    import bpy
    uniq, inv = np.unique(same, return_inverse=True)
    inv = inv.reshape(-1)
    pos = np.zeros((len(uniq), 3)); pos[inv] = v
    me = bpy.data.meshes.new("glove")
    me.from_pydata(pos.tolist(), [], inv[f].tolist())
    lay = me.uv_layers.new(name="uv")
    lay.data.foreach_set("uv", uv[f.reshape(-1)].astype(np.float32).reshape(-1))
    ob = bpy.data.objects.new("glove", me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("less", "DECIMATE")
    m.ratio = faces / len(f)
    m.use_collapse_triangulate = True
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = ev.to_mesh()
    out.calc_loop_triangles()
    V = np.array([p.co for p in out.vertices])
    corner = np.array([t.loops for t in out.loop_triangles])
    vert = np.array([l.vertex_index for l in out.loops])
    UV = np.array([l.uv for l in out.uv_layers[0].data])
    key = np.concatenate([vert[:, None], np.round(UV * 1e5).astype(int)], 1)
    _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
    pick = vert[first]
    dist, near = cKDTree(v).query(V[pick], k=4)
    k = 1 / (dist + .05)
    k /= k.sum(1, keepdims=True)
    N = unit((n[near] * k[..., None]).sum(1))
    W = (w[near] * k[..., None]).sum(1)
    ob.to_mesh_clear()
    bpy.data.objects.remove(ob)
    return V[pick], N, UV[first], back.reshape(-1)[corner], W, lambda q: (q[near] * k[..., None]).sum(1)


def top4(w):
    j = np.argsort(-w, 1)[:, :4]
    q = np.take_along_axis(w, j, 1)
    return j, q / q.sum(1, keepdims=True)


def texture(cut, mesh, own, at, rim, size):
    """Paint the fields of a cut into its two textures."""
    rv, rn, along, ruv, rf = rim
    n0 = len(mesh["v"])
    attrs = np.concatenate([np.concatenate([mesh["v"], mesh["n"], own, np.zeros((n0, 1))], 1),
                            np.concatenate([rv, rn, along[:, None], np.zeros((len(rv), 4)), np.ones((len(rv), 1))], 1)]).astype(np.float32)
    img, hit = detail.raster(np.concatenate([mesh["uv"], ruv]), np.concatenate([mesh["f"], rf + n0]), attrs, size)
    q = img[hit]
    rimmed = q[:, 11] > .5
    h = gloves.Hand(at, q[:, :3], unit(q[:, 3:6] + 1e-9), q[:, 6:11])
    out = gloves.CUTS[cut](h)
    if cut in gloves.CUFFS:
        p, face = q[rimmed, :3], q[rimmed, 3:6]
        end = gloves.CUFFS[cut][0](p, (face[:, 0] * (p[:, 0] - 1.1) + face[:, 1] * (p[:, 1] + 1.5) > 0).astype(np.float32), q[rimmed, 6])
    else:
        end = dict(zone=gloves.Z["trim"], h=.12 * gloves.noise(q[rimmed, :3], 3.0), dirt=0)
    for k, x in end.items():
        out[k][rimmed] = x
    H = np.zeros((size, size), np.float32); D = np.zeros_like(H); zone = np.zeros((size, size), np.uint8)
    H[hit], D[hit], zone[hit] = out["h"], out["dirt"], out["zone"]
    # texels per millimetre, measured where it matters: across the back of the hand
    t = mesh["f"]
    a3 = np.linalg.norm(np.cross(mesh["v"][t[:, 1]] - mesh["v"][t[:, 0]], mesh["v"][t[:, 2]] - mesh["v"][t[:, 0]]), axis=1).sum()
    d1, d2 = mesh["uv"][t[:, 1]] - mesh["uv"][t[:, 0]], mesh["uv"][t[:, 2]] - mesh["uv"][t[:, 0]]
    step = np.sqrt(np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]).sum() / a3) * size
    inner = hit.copy()
    inner[1:-1, 1:-1] &= hit[:-2, 1:-1] & hit[2:, 1:-1] & hit[1:-1, :-2] & hit[1:-1, 2:]
    gx, gy = np.zeros_like(H), np.zeros_like(H)
    gx[:, 1:-1] = (H[:, 2:] - H[:, :-2]) / 2 * step
    gy[1:-1] = (H[2:] - H[:-2]) / 2 * step
    gx, gy = np.where(inner, gx, 0), np.where(inner, gy, 0)
    det = np.stack([gx / detail.SLOPE * .5 + .5, gy / detail.SLOPE * .5 + .5, .5 + .5 * np.clip(D, 0, 1)], -1)
    fill = hit.astype(np.float32)
    soft = lambda a, r: gaussian_filter(np.where(hit, a, 0), r) / np.maximum(gaussian_filter(fill, r), 1e-3)
    k = size / 4096
    rub = np.clip((soft(H, 2 * k) - soft(H, 26 * k)) * 1.5, 0, 1) * hit
    knob = np.zeros_like(H)
    knob[hit] = np.where(rimmed, .12 if cut in gloves.CUFFS else .3, .30 * h.on * gloves.ease(h.len - 12, h.len, h.t) + .22 * h.on * (h.finger > 0) * gloves.bump(h.t - h.knots[:, 1], 7) * (h.side < 1.1))
    occ = np.clip(1 - .55 * soft(D, 2.5 * k) - .8 * np.clip(soft(H, 14 * k) - soft(H, 2 * k), 0, .5), 0, 1)
    msk = np.stack([np.where(hit, occ, 1), np.clip(rub + knob, 0, 1), zone * 25 / 255], -1)
    to8 = lambda a: (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
    msk = to8(msk)
    # spread material numbers a little past the islands
    for _ in range(6):
        gap = ~hit
        for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            m = np.roll(hit, s, ax) & gap
            msk[m] = np.roll(msk, s, ax)[m]
            hit = hit | m
            gap = ~hit
    return to8(det)[::-1], msk[::-1]


def held(cut, mesh):
    """Which bones move each point. A stud moves in one piece, with the leather under its middle."""
    w = mesh["w"].copy()
    if cut == "studded":
        up = mesh["n"][:, 1] > .1
        for x, z in gloves.STUDS:
            r = np.hypot(mesh["v"][:, 0] - x, mesh["v"][:, 2] - z) + 99 * ~up
            w[r < 6.2] = w[r.argmin()]
    return w


def mirror(v, n, f):
    return v * [-1, 1, 1], n * [-1, 1, 1], f[:, [0, 2, 1]]


def main():
    cuts = [c for c in sys.argv[1:] if c in gloves.CUTS] or list(gloves.CUTS)
    os.makedirs(OUT, exist_ok=True)
    mesh, joints, at = base.load(2)
    J = [j.name for j in joints]
    own = finger_share(mesh, joints)
    nj = len(joints)

    def on_arm(z):
        w = np.zeros((len(z), nj))
        a = gloves.ease(6, -34, z)
        w[:, J.index("forearm")], w[:, J.index("wrist")] = a, 1 - a
        return w

    for cut in cuts:
        h = gloves.Hand(at, mesh["v"], mesh["n"], own)
        fld = gloves.CUTS[cut](h)
        flat = mesh["v"] + mesh["n"] * (fld["form"] + .35 * np.clip(fld["h"], -1, 1))[:, None]
        long = cut in gloves.CUFFS

        def glove(who):
            """The surface and the wrist end of this cut for the hand of `who`."""
            v = size.fit(flat, mesh["n"], h, own, at, who)
            n = smooth_normals(v, mesh["f"])
            n = np.where((n * mesh["n"]).sum(1, keepdims=True) < 0, -n, n)
            edge = wrist_edge(v, mesh["f"], mesh["same"])
            rings = cuff(edge, *gloves.CUFFS[cut][1:], who) if long else hem(edge)
            rv, ruv, rf = strip_uv(rings, CUFF_BOX if long else (.02, .76, .33, .95))
            rn = smooth_normals(rv, rf)
            ring = (rv[:, None] - np.array(rings).reshape(-1, 3)[None] == 0).all(2).argmax(1) // len(edge)
            out = ring == 4  # by here the outer face looks away from the arm
            if (rn[out] * (rv[out] - rings[4].mean(0)) * [1, 1, 0]).sum() < 0:
                rn = -rn
            along = np.concatenate([[0], np.cumsum([np.linalg.norm(b - a, axis=1).mean() for a, b in zip(rings, rings[1:])])])[ring]
            if long and not gloves.CUFFS[cut][2]:  # one piece: shaded as one, too
                t = gloves.ease(2, 12, along)[:, None]
                rn = unit(n[cKDTree(v).query(rv)[1]] * (1 - t) + rn * t)
            return v, n, edge, rv, rn, along, ruv, outward(rv, rn, rf)

        v, n, edge, rv, rn, along, ruv, rf = glove("nonna" if cut == "rubber" else size.SLIM)  # Only Nonna wears rubber.
        v2, n2, _, rv2, rn2, *_ = glove(size.BROAD)
        V, N, UV, F, W, spread = reduce(v, n, mesh["uv"], mesh["f"], held(cut, mesh), mesh["same"], FACES)
        F = outward(V, N, F)
        move, turn = np.concatenate([spread(v2 - v), rv2 - rv]), np.concatenate([unit(N + spread(n2 - n)) - N, rn2 - rn])
        end = on_arm(rv[:, 2])
        if long:  # leaves the wrist moving exactly as the glove does there, so the join never opens
            t = gloves.ease(0, 16, edge[:, 2].min() + 4 - rv[:, 2])[:, None]
            end = mesh["w"][cKDTree(v).query(rv)[1]] * (1 - t) + end * t
        F = np.concatenate([F, rf + len(V)]); W = np.concatenate([W, end])
        V, N, UV = np.concatenate([V, rv]), np.concatenate([N, rn]), np.concatenate([UV, ruv])

        glb, roots = Glb(), []
        for side in ("left", "right"):
            s = 1 if side == "left" else -1
            nodes, inv = {}, []
            for j in joints:
                fr, p = j.frame.copy(), j.pos * [s, 1, 1] * .001
                if s < 0:
                    fr = fr * np.array([[-1], [1], [1]]) * np.array([[-1, 1, 1]])
                M = np.eye(4); M[:3, :3], M[:3, 3] = fr, p
                nodes[j.name] = [glb.node(f"{side}-{j.name}"), M]
                inv.append(np.linalg.inv(M))
            for j in joints:
                i, M = nodes[j.name]
                L = M if j.parent is None else np.linalg.inv(nodes[j.parent][1]) @ M
                glb.nodes[i].update(translation=L[:3, 3].tolist(), rotation=quat(L[:3, :3]).tolist())
                if j.parent:
                    glb.nodes[nodes[j.parent][0]].setdefault("children", []).append(i)
            skin_ = glb.skin(side, [nodes[j.name][0] for j in joints], inv)
            a, b, c = (V, N, F) if s > 0 else mirror(V, N, F)
            jj, ww = top4(W)
            broad = {"broad": (move * [s * .001, .001, .001], turn * [s, 1, 1])}
            k = glb.mesh(f"{side}-glove", a * .001, b, UV, c, joints=jj, weights=ww, material="glove", shapes=broad)
            roots.append(glb.node(side, children=[nodes["wrist"][0], glb.node(f"{side}-glove", mesh=k, skin=skin_)]))
        glb.save(os.path.join(OUT, cut + ".glb"), roots)
        det, msk = texture(cut, mesh, own, at, (rv, rn, along, ruv, rf), SIZE)
        Image.fromarray(det).save(os.path.join(OUT, cut + "-detail.png"))
        Image.fromarray(msk).save(os.path.join(OUT, cut + "-masks.png"))
        np.savez(os.path.join(OUT, cut + "-solve.npz"), v=V, n=N, f=F, w=W, broad=move)
        print(cut, len(F), "triangles per glove", flush=True)


def quat(R):
    """Rotation matrix to x, y, z, w."""
    k = np.array([[R[0, 0] - R[1, 1] - R[2, 2], 0, 0, 0], [R[0, 1] + R[1, 0], R[1, 1] - R[0, 0] - R[2, 2], 0, 0],
                  [R[0, 2] + R[2, 0], R[1, 2] + R[2, 1], R[2, 2] - R[0, 0] - R[1, 1], 0],
                  [R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1], np.trace(R)]]) / 3
    w, v = np.linalg.eigh(k)
    q = v[:, -1]
    return q * (1 if q[3] >= 0 else -1)


if __name__ == "__main__":
    main()
