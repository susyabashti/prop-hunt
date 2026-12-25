"""Build the Hunters' forearms and sleeves: python -m hands.build_arms [hunter ...]

Writes build/arms/<hunter>.glb with a left and a right arm on the same bones as the gloves
(<side>-wrist and <side>-forearm), so any glove fits any Hunter. The finished pictures are inside
the file, and next to it as <hunter>-color, -normal and -orm.png.
"""
import io
import os
import sys

import numpy as np
from PIL import Image

from gltf import Glb
from hands import arm, arm_paint
from hands.gloves import ease

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build/arms")
SIZE = int(os.environ.get("ARM_TEXELS", 2048))


def shape(who):
    P, N, U, F = [], [], [], []
    for _, tube, (v0, v1) in arm.parts(who):
        p, uv, f = tube.mesh(v0, v1)
        P.append(p), N.append(arm.normals(p, f)), U.append(uv), F.append(f + sum(len(q) for q in P[:-1]))
    return tuple(np.concatenate(q) for q in (P, N, U, F))


def main():
    os.makedirs(OUT, exist_ok=True)
    for who in sys.argv[1:] or arm.HUNTERS:
        p, n, uv, f = shape(who)
        bend = ease(6, -34, p[:, 2])  # 0 moves with the hand, 1 with the forearm
        joints = np.tile(np.array([[0, 1, 0, 0]]), (len(p), 1))
        weights = np.stack([1 - bend, bend, 0 * bend, 0 * bend], 1)
        pictures = arm_paint.sheets(who, SIZE)
        glb, roots = Glb(), []
        for name, im in zip(("color", "normal", "orm"), pictures):
            Image.fromarray(im).save(os.path.join(OUT, f"{who}-{name}.png"))
        glb.picture_material(f"{who}-arm", *[png(im) for im in pictures])
        for side, s in (("left", 1), ("right", -1)):
            fore = glb.node(f"{side}-forearm")
            wrist = glb.node(f"{side}-wrist", children=[fore])
            bones = glb.skin(f"{side}-arm", [wrist, fore], [np.eye(4)] * 2)
            k = glb.mesh(f"{side}-arm", p * [s * .001, .001, .001], n * [s, 1, 1], uv, f if s > 0 else f[:, [0, 2, 1]], joints=joints, weights=weights, material=f"{who}-arm")
            roots.append(glb.node(side, children=[wrist, glb.node(f"{side}-arm", mesh=k, skin=bones)]))
        glb.save(os.path.join(OUT, who + ".glb"), roots)
        print(who, len(f), "triangles per arm,", os.path.getsize(os.path.join(OUT, who + ".glb")) // 1024, "KB", flush=True)


def png(im):
    b = io.BytesIO()
    Image.fromarray(im).save(b, "PNG")
    return b.getvalue()


if __name__ == "__main__":
    main()
