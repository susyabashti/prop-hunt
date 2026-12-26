"""A small language for writing shader node graphs as ordinary expressions."""
import bpy


def lin(hexa):
    """sRGB hex to the linear RGB that shaders work in."""
    h = hexa.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


class Graph:
    def __init__(self, name, size):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.t = self.mat.node_tree
        self.t.nodes.clear()
        self.size = size
        self._cache = {}

    # -- plumbing
    def put(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, socket)
        elif isinstance(v, str):
            socket.default_value = (*lin(v), 1)
        elif socket.type == "RGBA" and hasattr(v, "__len__"):
            socket.default_value = (*v[:3], 1)
        elif socket.type == "RGBA":
            socket.default_value = (v, v, v, 1)
        else:
            socket.default_value = v

    def node(self, kind, **props):
        n = self.t.nodes.new("ShaderNode" + kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node("Math", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(n.inputs[i], v)
        return n.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def div(self, a, b): return self.math("DIVIDE", a, b)
    def least(self, a, b): return self.math("MINIMUM", a, b)
    def most(self, a, b): return self.math("MAXIMUM", a, b)
    def absolute(self, a): return self.math("ABSOLUTE", a)
    def frac(self, a): return self.math("FRACT", a)
    def floor(self, a): return self.math("FLOOR", a)
    def sin(self, a): return self.math("SINE", a)
    def power(self, a, b): return self.math("POWER", a, b)
    def angle(self, y, x): return self.math("ARCTAN2", y, x)
    def inv(self, a): return self.math("SUBTRACT", 1.0, a)
    def clamp(self, a): return self.math("ADD", a, 0.0, clamp=True)
    def length(self, x, y): return self.math("SQRT", self.add(self.mul(x, x), self.mul(y, y)))

    def step(self, lo, hi, x):
        """0 below lo, 1 above hi, smooth between. lo may be larger than hi."""
        if lo > hi:
            return self.inv(self.step(hi, lo, x))
        n = self.node("MapRange", interpolation_type="SMOOTHSTEP")
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], lo)
        self.put(n.inputs[2], hi)
        return n.outputs[0]

    def mix(self, a, b, t, mode="MIX"):
        n = self.node("Mix", data_type="RGBA", blend_type=mode, clamp_factor=True)
        self.put(n.inputs[0], t)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def fmix(self, a, b, t):
        return self.add(self.mul(a, self.inv(t)), self.mul(b, t))

    def limits(self, col, lo, hi):
        """Keep a colour away from pure black and pure white, so bounced light behaves."""
        a = self.node("VectorMath", operation="MAXIMUM")
        b = self.node("VectorMath", operation="MINIMUM")
        self.put(a.inputs[0], col)
        a.inputs[1].default_value = (lo,) * 3
        self.t.links.new(a.outputs[0], b.inputs[0])
        b.inputs[1].default_value = (hi,) * 3
        return b.outputs[0]

    def tint(self, col, hue=0.0, sat=1.0, val=1.0):
        n = self.node("HueSaturation")
        self.put(n.inputs["Hue"], self.add(hue, 0.5) if not isinstance(hue, float) else hue + 0.5)
        self.put(n.inputs["Saturation"], sat)
        self.put(n.inputs["Value"], val)
        self.put(n.inputs["Color"], col)
        return n.outputs[0]

    # -- inputs
    def attr(self, name, out="Vector"):
        k = ("attr", name, out)
        if k not in self._cache:
            self._cache[k] = self.node("Attribute", attribute_name=name).outputs[out]
        return self._cache[k]

    @property
    def p(self):
        return self.attr("gco")

    @property
    def rnd(self):
        return self.attr("rnd", "Fac")

    @property
    def up(self):
        """0 at the foot of the prop, 1 at the top."""
        return self.attr("hgt", "Fac")

    def split(self, v):
        k = ("split", v.as_pointer())
        if k not in self._cache:
            n = self.node("SeparateXYZ")
            self.t.links.new(v, n.inputs[0])
            self._cache[k] = (n.outputs[0], n.outputs[1], n.outputs[2])
        return self._cache[k]

    def vec(self, x, y, z):
        n = self.node("CombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def stretch(self, sx, sy, sz):
        x, y, z = self.split(self.p)
        return self.vec(self.mul(x, sx), self.mul(y, sy), self.mul(z, sz))

    def noise(self, v, scale, detail=2.0, rough=0.5, warp=0.0):
        n = self.node("TexNoise")
        self.put(n.inputs["Vector"], v)
        self.put(n.inputs["Scale"], scale)
        self.put(n.inputs["Detail"], detail)
        self.put(n.inputs["Roughness"], rough)
        self.put(n.inputs["Distortion"], warp)
        return n.outputs[0]

    def cells(self, v, scale, feature="F1", smooth=None, jitter=1.0):
        n = self.node("TexVoronoi", feature=feature)
        self.put(n.inputs["Vector"], v)
        self.put(n.inputs["Scale"], scale)
        self.put(n.inputs["Randomness"], jitter)
        if smooth is not None:
            self.put(n.inputs["Smoothness"], smooth)
        return n.outputs["Distance"]

    def cell_id(self, v, scale):
        n = self.node("TexVoronoi", feature="F1")
        self.put(n.inputs["Vector"], v)
        self.put(n.inputs["Scale"], scale)
        s = self.node("SeparateColor")
        self.t.links.new(n.outputs["Color"], s.inputs[0])
        return s.outputs[0]

    def image(self, path, u, v):
        """A picture from a file. u and v run from 0 to 1, from its lower left corner."""
        n = self.node("TexImage", interpolation="Cubic", extension="EXTEND")
        n.image = bpy.data.images.load(path, check_existing=True)
        self.t.links.new(self.vec(u, v, 0.0), n.inputs[0])
        return n.outputs["Color"], n.outputs["Alpha"]

    # -- masks that depend on the shape
    def ao(self, dist=None):
        """1 in the open, 0 deep in a crease. One shared lookup per material, because it is slow."""
        if "ao" not in self._cache:
            n = self.node("AmbientOcclusion", samples=4)
            self.put(n.inputs["Distance"], self.size * 0.14)
            keep = self.math("ADD", n.outputs["AO"], 0.0)
            keep.node.name = "MASK_AO"
            self._cache["ao"] = keep
        return self._cache["ao"]

    def facing_up(self):
        g = self.node("NewGeometry")
        return self.split(g.outputs["Normal"])[2]

    def edges(self, radius):
        """1 along outward corners, 0 on flat faces and in creases."""
        if "edge" not in self._cache:
            b = self.node("Bevel", samples=4)
            self.put(b.inputs["Radius"], radius)
            g = self.node("NewGeometry")
            d = self.node("VectorMath", operation="DOT_PRODUCT")
            self.t.links.new(b.outputs[0], d.inputs[0])
            self.t.links.new(g.outputs["Normal"], d.inputs[1])
            keep = self.math("ADD", self.step(0.012, 0.16, self.inv(d.outputs["Value"])), 0.0)
            keep.node.name = "MASK_EDGE"
            self._cache["edge"] = self.mul(keep, self.step(0.62, 0.88, self.ao()))
        return self._cache["edge"]
