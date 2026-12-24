"""Build the gloved first-person arms: python -m hands.build [cut ...]

Writes build/hands/<cut>.glb with both hands on one skeleton each (wrist at the origin of its hand,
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
from hands import arm as arms
from hands import base, gloves
from hands.base import FINGERS, LINKS, unit

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "build/hands")
FACES = 7000
CLOTH, CUFF = 9, 10
SIZE = int(os.environ.get("HAND_TEXELS", 4096))


def finger_share(mesh, joints):
    J = [j.name for j in joints]
    return np.stack([mesh["w"][:, [J.index(b) for b in LINKS[f][(0 if f == "thumb" else 1):-1]]].sum(1) for f in FINGERS], 1)


def hem(v, n, f, same):
    """Turn the open wrist edge over into a soft rolled hem. Returns rings and the edge order."""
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
    R = np.stack([np.interp(u, s, np.append(P[:, k], P[0, k])) for k in range(3)], 1)
    c = R.mean(0)
    out = R - c
    out[:, 2] = 0
    out = unit(out)
    back = np.array([0, 0, -1.0])
    prof = [(-3.0, -.7), (0.6, .3), (2.4, 1.0), (4.6, 1.25), (6.6, .9), (7.6, 0), (7.4, -1.1), (6.0, -1.7), (2.0, -1.9), (-8.0, -2.1)]
    return [R + back * a + out * b for a, b in prof]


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
    return V[pick], N, UV[first], back.reshape(-1)[corner], W, pick


def top4(w):
    j = np.argsort(-w, 1)[:, :4]
    q = np.take_along_axis(w, j, 1)
    return j, q / q.sum(1, keepdims=True)


def texture(cut, mesh, own, at, rim, size):
    """Paint the fields of a cut into its two textures."""
    rv, ruv, rf = rim
    n0 = len(mesh["v"])
    attrs = np.concatenate([np.concatenate([mesh["v"], mesh["n"], own, np.zeros((n0, 1))], 1),
                            np.concatenate([rv, np.zeros((len(rv), 8)), np.ones((len(rv), 1))], 1)]).astype(np.float32)
    img, hit = detail.raster(np.concatenate([mesh["uv"], ruv]), np.concatenate([mesh["f"], rf + n0]), attrs, size)
    q = img[hit]
    rimmed = q[:, 11] > .5
    h = gloves.Hand(at, q[:, :3], unit(q[:, 3:6] + 1e-9), q[:, 6:11])
    out = gloves.CUTS[cut](h)
    out["zone"][rimmed] = gloves.Z["trim"]
    out["h"][rimmed] = .12 * gloves.noise(q[rimmed, :3], 3.0)
    out["dirt"][rimmed] = 0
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
    knob[hit] = np.where(rimmed, .3, .30 * h.on * gloves.ease(h.len - 12, h.len, h.t) + .22 * h.on * (h.finger > 0) * gloves.bump(h.t - h.knots[:, 1], 7) * (h.side < 1.1))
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

    # arm and sleeve share one texture: arm in the left half, sleeve in the right
    pieces = []
    for part, zone, u0 in ((arms.forearm(), gloves.Z["skin"], .01), (arms.rolled_sleeve(), CLOTH, .51)):
        v, n, f, uv = np.array(part.v), np.array(part.n), np.array(part.f), np.array(part.uv, float)
        isl = np.array(part.isl)
        uv = (uv - uv.min(0)) / (uv.max(0) - uv.min(0) + 1e-9)
        if isl.max() > 0:  # rows of islands side by side
            k = isl.max() + 1
            for i in range(k):
                q = uv[isl == i]
                q = (q - q.min(0)) / (q.max(0) - q.min(0) + 1e-9)
                uv[isl == i] = np.stack([(i + .02 + .96 * q[:, 0]) / k, q[:, 1]], 1)
        uv = uv * [.48, .98] + [u0, .01]
        pieces.append((v, n, f, uv, np.full(len(v), zone), on_arm(v[:, 2])))
    off = np.cumsum([0] + [len(p[0]) for p in pieces])
    arm = [np.concatenate([p[k] + (off[i] if k == 2 else 0) for i, p in enumerate(pieces)]) for k in range(6)]

    for cut in cuts:
        h = gloves.Hand(at, mesh["v"], mesh["n"], own)
        fld = gloves.CUTS[cut](h)
        v = mesh["v"] + mesh["n"] * (fld["form"] + .35 * np.clip(fld["h"], -1, 1))[:, None]
        n = smooth_normals(v, mesh["f"])
        n = np.where((n * mesh["n"]).sum(1, keepdims=True) < 0, -n, n)
        rings = hem(v, n, mesh["f"], mesh["same"])
        rv, ruv, rf = strip_uv(rings, (.02, .76, .33, .95))
        rn = smooth_normals(rv, rf)
        mid = np.array([r.mean(0) for r in rings]).mean(0)
        ref = np.concatenate([rings[4]]).mean(0)
        if ((rn[:45] * (rv[:45] - mid)).sum(1)).mean() < 0:
            rn = -rn
        rf = outward(rv, rn, rf)
        V, N, UV, F, W, _ = reduce(v, n, mesh["uv"], mesh["f"], mesh["w"], mesh["same"], FACES)
        F = outward(V, N, F)
        F = np.concatenate([F, rf + len(V)]); W = np.concatenate([W, on_arm(rv[:, 2])])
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
            kids = [nodes["wrist"][0]]
            for name, (a, b, c, d, e, w) in (("glove", (V, N, F, UV, None, W)), ("arm", (arm[0], arm[1], arm[2], arm[3], arm[4], arm[5]))):
                if s < 0:
                    a, b, c = mirror(a, b, c)
                jj, ww = top4(w)
                k = glb.mesh(f"{side}-{name}", a * .001, b, d, c, zone=e, joints=jj, weights=ww, material=name)
                kids.append(glb.node(f"{side}-{name}", mesh=k, skin=skin_))
            roots.append(glb.node(side, children=kids))
        glb.save(os.path.join(OUT, cut + ".glb"), roots)
        det, msk = texture(cut, mesh, own, at, (rv, ruv, rf), SIZE)
        Image.fromarray(det).save(os.path.join(OUT, cut + "-detail.png"))
        Image.fromarray(msk).save(os.path.join(OUT, cut + "-masks.png"))
        np.savez(os.path.join(OUT, cut + "-solve.npz"), v=V, n=N, f=F, w=W)
        print(cut, len(F), "glove +", len(arm[2]), "arm and sleeve triangles per side", flush=True)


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
