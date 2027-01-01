"""Shows the fabrics on a Hunter in Blender, as the game draws them: draw.dress(<the .glb it came from>), after the import."""
import json
import os
import struct
import sys
import tempfile

import bpy

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from fabrics import FABRICS

SQUARES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../content/fabrics/fabrics.jpg")


class Nodes:
    def __init__(self, tree):
        self.t = tree

    def new(self, kind, *inputs, **how):
        n = self.t.nodes.new(kind)
        for k, v in how.items():
            setattr(n, k, v)
        for i, v in enumerate(inputs):
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, n.inputs[i])
            elif v is not None:
                n.inputs[i].default_value = v
        return n

    def m(self, operation, *inputs):
        return self.new("ShaderNodeMath", *inputs, operation=operation).outputs[0]


def picture(path, name):
    im = bpy.data.images.load(path, check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    im.name = name
    im.pack()
    return im


def into(links, socket):
    return next((l.from_socket for l in links if l.to_socket == socket), None)


def dress(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    g, blob = json.loads(b[20:20 + n]), b[28 + n:]
    for m in g.get("materials", []):
        use = m.get("extras", {}).get("fabric")
        if not use:
            continue
        im = g["images"][g["textures"][use["index"]]["source"]]
        v = g["bufferViews"][im["bufferView"]]
        with tempfile.TemporaryDirectory() as tmp:
            f = os.path.join(tmp, "fabric.png")
            with open(f, "wb") as out:
                out.write(blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])
            where = picture(f, im["name"])
        weave(bpy.data.materials[m["name"]].node_tree, where)


def weave(t, where):
    N = Nodes(t)
    m = N.m
    squares = bpy.data.images.get("fabrics") or picture(SQUARES, "fabrics")
    uv = N.new("ShaderNodeUVMap").outputs[0]
    spot = N.new("ShaderNodeSeparateColor", N.new("ShaderNodeTexImage", uv, image=where, interpolation="Closest").outputs[0])
    red, green, blue = (m("ROUND", m("MULTIPLY", q, 255.0)) for q in spot.outputs[:3])
    kind = m("FLOOR", m("DIVIDE", m("ADD", red, 0.5), 8.0))
    strong = m("DIVIDE", m("SUBTRACT", red, m("MULTIPLY", kind, 8.0)), 7.0)
    turn = m("MULTIPLY", green, 6.283185307 / 256)
    c, s = m("COSINE", turn), m("SINE", turn)
    at = N.new("ShaderNodeSeparateXYZ", uv)
    often = m("MULTIPLY", blue, 0.5)
    x = m("MULTIPLY", m("ADD", m("MULTIPLY", c, at.outputs[0]), m("MULTIPLY", s, at.outputs[1])), often)
    y = m("MULTIPLY", m("SUBTRACT", m("MULTIPLY", c, at.outputs[1]), m("MULTIPLY", s, at.outputs[0])), often)
    edge = 0.5 / 512  # the squares lie under one another, so stay clear of the next
    up = m("ADD", m("MULTIPLY", m("FRACT", y), 1 - 2 * edge), edge)
    v = m("SUBTRACT", 1.0, m("DIVIDE", m("SUBTRACT", kind, up), float(len(FABRICS))))
    thread = N.new("ShaderNodeSeparateColor", N.new("ShaderNodeTexImage", N.new("ShaderNodeCombineXYZ", m("FRACT", x), v).outputs[0], image=squares).outputs[0])
    sx, sy = (m("MULTIPLY", m("SUBTRACT", m("MULTIPLY", q, 2.0), 1.0), strong) for q in thread.outputs[:2])
    light = m("ADD", 1.0, m("MULTIPLY", m("SUBTRACT", m("MULTIPLY", thread.outputs[2], 2.0), 1.0), strong))

    links = list(t.links)
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    bump = next(n for n in t.nodes if n.type == "NORMAL_MAP")
    base, relief = into(links, b.inputs["Base Color"]), into(links, bump.inputs["Color"])  # both before a link is replaced, or Blender reads one that is gone
    t.links.new(N.new("ShaderNodeVectorMath", base, N.new("ShaderNodeCombineXYZ", light, light, light).outputs[0], operation="MULTIPLY").outputs[0], b.inputs["Base Color"])
    old = N.new("ShaderNodeSeparateColor", relief)
    nx = m("SUBTRACT", old.outputs[0], m("MULTIPLY", 0.5, m("SUBTRACT", m("MULTIPLY", c, sx), m("MULTIPLY", s, sy))))
    ny = m("SUBTRACT", old.outputs[1], m("MULTIPLY", 0.5, m("ADD", m("MULTIPLY", s, sx), m("MULTIPLY", c, sy))))
    t.links.new(N.new("ShaderNodeCombineColor", nx, ny, old.outputs[2]).outputs[0], bump.inputs["Color"])
