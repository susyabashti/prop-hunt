"""The material library.

Names, colours and roughness ranges follow the design system's foundations. Each function returns a
recipe. The recipe is turned into a shader when the prop is finished, because grain size, wear
and creases all depend on how big the prop is.

Every recipe ends in `finish`, which adds the things all surfaces share: worn outer corners,
grime in the creases, and a little dust at the foot. No light is painted in.
"""
from .nodes import Graph, lin

P = {  # palette, from art/foundations
    "plaster": "#e6d5b8", "terracotta": "#bf7450", "cobble": "#a0978a", "timber": "#a9835c",
    "olive": "#8b9560", "sea": "#7fa3a8", "oak": "#b5713a", "brass": "#e2a93b",
    "copper": "#d0703f", "iron": "#4b4a50", "cherry": "#c5352b", "teal": "#1f8f88",
    "cobalt": "#2b63c6", "leather": "#8a4b2a", "cream": "#f2e2c4", "ink": "#2b1d16",
    "steel": "#b9bcc2",
}


def hexof(c):
    return P.get(c, c)


class Recipe:
    def __init__(self, name, fn, args):
        self.name, self.fn, self.args = name, fn, args
        self.key = name + "|" + getattr(fn, "__qualname__", "") + str(id(fn)) + "|" + repr(sorted(args.items()))
        self.live = args.pop("_live", None)

    def build(self, size):
        g = Graph(self.name, size)
        self.fn(g, size, **self.args)
        return g.mat


def recipe(name):
    def wrap(fn):
        def make(*a, **k):
            names = fn.__code__.co_varnames[2:fn.__code__.co_argcount]
            k.update(zip(names, a))
            return Recipe(name, fn, k)
        make.__doc__ = fn.__doc__
        return make
    return wrap


def finish(g, S, color, rough, metal=0.0, height=None, bump=1.0, edge=None, edge_rough=None,
           edge_metal=None, edge_amount=1.0, edge_width=0.012, crease="#5a3d3a", crease_amount=0.75,
           crease_rough=0.12, crease_metal=None, gradient=1.0, emit=None, sss=0.0, coat=0.0,
           sheen=0.0):
    ao = g.ao(S * 0.14)
    dark = g.step(0.92, 0.25, ao)
    # Worn outer corners, broken up so they do not look machined
    if edge is not None:
        e = g.edges(S * edge_width)
        brk = g.step(0.36, 0.62, g.noise(g.p, 7.0 / S, 3.0, 0.6))
        e = g.clamp(g.mul(g.mul(e, g.add(0.25, brk)), edge_amount))
        color = g.mix(color, edge, e)
        if edge_rough is not None:
            rough = g.fmix(rough, edge_rough, e)
        if edge_metal is not None:
            metal = g.fmix(metal, edge_metal, e)
    # Creases collect a darker, warmer version of the colour
    c = g.mul(dark, crease_amount)
    color = g.mix(color, g.mix(color, crease, 1.0, "MULTIPLY"), c)
    rough = g.clamp(g.add(rough, g.mul(dark, crease_rough)))
    if crease_metal is not None:
        metal = g.fmix(metal, crease_metal, c)
    # Dust and scuffs gather at the foot. This is dirt, not painted light: the game does the lighting.
    if gradient:
        foot = tuple(1 - (1 - v) * gradient for v in (0.84, 0.81, 0.82))
        color = g.mix(color, g.mix(foot, (1, 1, 1), g.step(-0.10, 0.55, g.up)), 1.0, "MULTIPLY")
    color = g.limits(color, 0.02, 0.85)
    bsdf = g.node("BsdfPrincipled")
    bsdf.name = "SURFACE"
    g.put(bsdf.inputs["Base Color"], color)
    g.put(bsdf.inputs["Roughness"], rough)
    g.put(bsdf.inputs["Metallic"], metal)
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.08
    bsdf.inputs["Sheen Weight"].default_value = sheen
    if sss:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.4, 0.2)
        bsdf.inputs["Subsurface Scale"].default_value = S * 0.03
    if height is not None:
        b = g.node("Bump")
        b.inputs["Strength"].default_value = 1.0
        b.inputs["Distance"].default_value = S * 0.012 * bump
        g.put(b.inputs["Height"], height)
        g.put(bsdf.inputs["Normal"], b.outputs[0])
    if emit:
        g.put(bsdf.inputs["Emission Color"], emit[0])
        bsdf.inputs["Emission Strength"].default_value = emit[1]
    out = g.node("OutputMaterial")
    out.name = "OUT"
    g.t.links.new(bsdf.outputs[0], out.inputs[0])
    # Channels for the bake: base colour, and AO / roughness / metal packed together
    pc = g.mix(color, color, 0.0)
    pc.node.name = "BAKE_COLOR"
    orm = g.node("CombineColor")
    orm.name = "BAKE_ORM"
    g.put(orm.inputs[0], g.step(-0.15, 1.0, ao))
    g.put(orm.inputs[1], rough)
    g.put(orm.inputs[2], metal)


# ------------------------------------------------------------------ wood


def _grain(g, S, lines, spacing):
    """Few, wide, carved grain lines. Returns (groove, lit lip, soft tone)."""
    x, y, z = g.split(g.p)
    k = 1.0 / (S * spacing)
    slow = g.vec(g.mul(x, k * 0.35), g.mul(y, k * 0.35), g.mul(z, k * 0.05))
    wander = g.noise(slow, 1.0, 1.0)
    v = g.add(g.mul(g.length(x, y), k), g.mul(wander, 5.0))
    fade = g.step(0.34, 0.60, g.noise(g.vec(g.mul(x, k * 0.6), g.mul(y, k * 0.6), g.mul(z, k * 0.085)), 1.0, 1.0))

    def line(shift, w):
        t = g.absolute(g.sub(g.frac(g.add(v, shift)), 0.5))
        return g.mul(g.step(0.5 - w, 0.5, t), fade)

    groove = g.mul(line(0.0, 0.17), lines)
    lip = line(0.2, 0.13)
    tone = g.noise(g.vec(g.mul(x, k * 0.8), g.mul(y, k * 0.8), g.mul(z, k * 0.10)), 1.0, 2.0)
    return groove, lip, tone


def _wood(g, S, color, light, dark, rough, lines, spacing, edge, edge_amount, coat, bump, vary=1.0):
    groove, lip, tone = _grain(g, S, lines, spacing)
    base = g.mix(color, light, g.step(0.35, 0.75, tone))
    base = g.mix(base, light, g.mul(lip, 0.45 * lines))
    base = g.mix(base, dark, g.mul(groove, 0.72))
    r = g.sub(g.rnd, 0.5)
    base = g.tint(base, g.mul(r, 0.025 * vary), 1.0, g.add(1.0, g.mul(r, 0.34 * vary)))
    ro = g.add(rough, g.add(g.mul(groove, 0.12), g.mul(g.sub(tone, 0.5), 0.16)))
    h = g.sub(g.mul(tone, 0.35), g.mul(groove, 1.0))
    finish(g, S, base, ro, 0.0, h, bump, edge, rough + 0.12, None, edge_amount, crease="#5b3a34",
           coat=coat)


@recipe("WoodOak")
def oak(g, S, color="oak", rough=0.5, lines=1.0, spacing=0.05, wear=0.8, bump=1.0, vary=1.0):
    """Oiled satin oak: barrels, crates, furniture."""
    c = hexof(color)
    _wood(g, S, c, g.tint(c, 0.008, 0.92, 1.35), g.tint(c, -0.012, 1.12, 0.42), rough, lines, spacing,
          g.tint(c, 0.012, 0.62, 1.95), wear, 0.0, bump, vary)


@recipe("WoodPlank")
def timber(g, S, color="timber", rough=0.74, lines=1.0, spacing=0.05, wear=0.9, bump=1.2, vary=1.0):
    """Sun-bleached planks: carts, piers, crates left outside."""
    c = hexof(color)
    _wood(g, S, c, g.tint(c, 0.0, 0.8, 1.3), g.tint(c, -0.01, 1.2, 0.42), rough, lines, spacing,
          g.tint(c, 0.01, 0.6, 1.7), wear, 0.0, bump, vary)


@recipe("WoodPainted")
def painted(g, S, color="cherry", rough=0.5, wear=1.0, under="timber", lines=0.5, spacing=0.05,
            coat=0.0, vary=0.5, chips=0.35, pattern=None):
    """Paint over timber. Chipped corners show the wood."""
    c = hexof(color)
    groove, lip, tone = _grain(g, S, lines, spacing)
    base = g.mix(c, g.tint(c, 0.01, 0.92, 1.22), g.step(0.3, 0.8, tone))
    base = g.mix(base, g.tint(c, -0.01, 1.05, 0.6), g.mul(groove, 0.5))
    if pattern:
        base = pattern(g, S, base)
    r = g.sub(g.rnd, 0.5)
    base = g.tint(base, 0.0, 1.0, g.add(1.0, g.mul(r, 0.3 * vary)))
    u = hexof(under)
    raw = g.mix(g.tint(u, 0.0, 0.9, 1.35), g.tint(u, 0.0, 1.1, 0.6), g.mul(groove, 0.8))
    # Chips: the worn corner mask, cut into crisp flakes
    e = g.edges(S * 0.014)
    n = g.noise(g.p, 9.0 / S, 3.0, 0.65)
    chip = g.step(0.36, 0.42, g.add(g.mul(e, 0.62 * wear), g.mul(g.sub(n, 0.5), 1.9 * chips)))
    chip = g.mul(chip, g.step(0.03, 0.10, e))
    scuff = g.noise(g.stretch(1, 1, 0.35), 13.0 / S, 4.0, 0.7)
    chip = g.most(chip, g.step(0.685 - 0.05 * wear * chips / 0.35, 0.70 - 0.05 * wear * chips / 0.35, scuff))
    col = g.mix(base, raw, chip)
    ro = g.fmix(g.add(rough, g.mul(g.sub(tone, 0.5), 0.12)), 0.76, chip)
    h = g.sub(g.sub(g.mul(tone, 0.2), g.mul(groove, 0.6)), g.mul(chip, 0.8))
    finish(g, S, col, ro, 0.0, h, 0.8, coat=coat)


@recipe("EnamelChipped")
def enamel(g, S, color="cobalt", rough=0.24, wear=1.0, under="iron", chips=0.35, pattern=None):
    """Glossy enamel over sheet metal. Chipped rims show dark iron."""
    c = hexof(color)
    big = g.noise(g.p, 2.5 / S, 2.0)
    col = g.mix(g.tint(c, -0.01, 1.05, 0.88), g.tint(c, 0.01, 0.95, 1.14), g.step(0.3, 0.7, big))
    if pattern:
        col = pattern(g, S, col)
    e = g.edges(S * 0.013)
    n = g.noise(g.p, 10.0 / S, 3.0, 0.65)
    chip = g.step(0.36, 0.42, g.add(g.mul(e, 0.6 * wear), g.mul(g.sub(n, 0.5), 2.4 * chips)))
    chip = g.mul(chip, g.step(0.03, 0.10, e))
    nick = g.noise(g.p, 15.0 / S, 4.0, 0.7)
    chip = g.most(chip, g.step(0.70 - 0.05 * wear * chips / 0.35, 0.715 - 0.05 * wear * chips / 0.35, nick))
    u = hexof(under)
    col = g.mix(col, g.mix(u, "#8a5030", g.step(0.45, 0.65, n)), chip)
    h = g.sub(g.mul(big, 0.5), g.mul(chip, 0.8))
    finish(g, S, col, g.fmix(rough, 0.55, chip), g.mul(chip, 0.7), h, 0.6, coat=0.6, crease_amount=0.6)


# ------------------------------------------------------------------ metal


def _metal(g, S, c, rough, hammer, brush, patina, patina_amount, edge_amount, dents=0.0, metal=1.0):
    big = g.noise(g.p, 3.0 / S, 2.0)
    col = g.mix(g.tint(c, -0.012, 1.05, 0.80), g.tint(c, 0.012, 0.92, 1.12), g.step(0.3, 0.7, big))
    h = g.mul(big, 0.5)
    ro = g.add(rough, g.mul(g.sub(big, 0.5), 0.22))
    if hammer:
        d = g.cells(g.p, 13.0 / S * hammer, "SMOOTH_F1", 0.35)
        h = g.add(h, g.mul(g.step(0.0, 0.75, d), 1.1))
        col = g.mix(col, g.tint(c, 0.01, 0.9, 1.2), g.mul(g.step(0.35, 0.75, d), 0.4))
    if brush:
        b = g.noise(g.stretch(1, 1, 0.03), 60.0 / S, 2.0, 0.6)
        ro = g.add(ro, g.mul(g.sub(b, 0.5), 0.3 * brush))
        h = g.add(h, g.mul(b, 0.10 * brush))
    if dents:
        h = g.add(h, g.mul(g.noise(g.p, 22.0 / S, 3.0, 0.6), dents))
    ao = g.ao(S * 0.14)
    spots = g.noise(g.p, 9.0 / S, 4.0, 0.62)
    pat = g.clamp(g.mul(g.step(0.50, 0.72, g.add(g.mul(g.inv(ao), 0.62), g.mul(spots, 0.62))), patina_amount))
    col = g.mix(col, patina, pat)
    ro = g.fmix(ro, 0.72, pat)
    me = g.fmix(metal, 0.25, pat)
    finish(g, S, col, ro, me, h, 0.55, g.tint(c, 0.01, 0.72, 1.55), max(0.12, rough - 0.12), 1.0,
           edge_amount, 0.011, crease="#4a3230", crease_amount=0.8, crease_rough=0.2, gradient=0.6)


@recipe("Brass")
def brass(g, S, color="brass", rough=0.27, hammer=0.0, brush=0.3, patina="#6b4a22", tarnish=0.75,
          metal=1.0):
    """Warm brass with dark tarnish in the creases."""
    _metal(g, S, hexof(color), rough, hammer, brush, patina, tarnish, 0.8, metal=metal)


@recipe("CopperHammered")
def copper(g, S, color="copper", rough=0.30, hammer=1.0, brush=0.0, patina="#4f9a86", tarnish=0.55):
    """Hammered copper with a little green in the creases."""
    _metal(g, S, hexof(color), rough, hammer, brush, patina, tarnish, 0.8)


@recipe("IronForged")
def iron(g, S, color="iron", rough=0.52, hammer=0.6, patina="#7a4128", tarnish=0.45):
    """Wrought iron with worn bright corners and a hint of rust."""
    _metal(g, S, hexof(color), rough, hammer, 0.0, patina, tarnish, 0.75, 0.2)


@recipe("SteelBrushed")
def steel(g, S, color="steel", rough=0.32, brush=1.0, patina="#6d6258", tarnish=0.35):
    """Brushed steel for tools and blades."""
    _metal(g, S, hexof(color), rough, 0.0, brush, patina, tarnish, 0.6)


# ------------------------------------------------------------------ clay, stone, plaster


@recipe("Terracotta")
def terracotta(g, S, color="terracotta", rough=0.82, rings=1.0, dust=0.6, moss=0.0):
    """Unglazed clay with throwing rings and a dusty rim."""
    c = hexof(color)
    x, y, z = g.split(g.p)
    n = g.noise(g.p, 4.0 / S, 3.0)
    wave = g.sin(g.add(g.mul(z, 95.0 / S), g.mul(n, 3.0)))
    col = g.mix(g.tint(c, -0.008, 1.05, 0.82), g.tint(c, 0.01, 0.92, 1.18), g.step(0.3, 0.72, n))
    col = g.mix(col, g.tint(c, -0.01, 1.1, 0.7), g.mul(g.step(0.1, 1.0, wave), 0.22 * rings))
    lime = g.mul(g.step(0.55, 0.75, g.noise(g.p, 6.0 / S, 4.0, 0.65)), dust * 0.55)
    col = g.mix(col, g.tint(c, 0.015, 0.45, 1.65), lime)
    col = g.tint(col, 0.0, 1.0, g.add(0.86, g.mul(g.rnd, 0.28)))
    speck = g.noise(g.p, 60.0 / S, 2.0, 0.6)
    h = g.add(g.mul(wave, 0.12 * rings), g.add(g.mul(n, 0.4), g.mul(speck, 0.10)))
    if moss:
        m = g.add(g.mul(g.inv(g.ao(S * 0.14)), 0.35), g.mul(g.noise(g.p, 7.0 / S, 4.0, 0.65), 0.75))
        m = g.mul(g.step(0.50, 0.58, m), moss)
        col = g.mix(col, g.mix("#5f7a2e", "#a3b04a", g.noise(g.p, 40.0 / S, 2.0)), m)
        h = g.add(h, m)
    finish(g, S, col, rough, 0.0, h, 1.0, g.tint(c, 0.015, 0.6, 1.6), 0.9, None, 0.7, crease="#6b3a34")


@recipe("CeramicGlazed")
def glazed(g, S, color="cobalt", rough=0.11, crackle=0.0, pattern=None, pool=0.6):
    """Thick shiny glaze that pools darker in the creases. `pattern(g, S, base)` paints on it."""
    c = hexof(color)
    n = g.noise(g.p, 3.0 / S, 2.0)
    col = g.mix(g.tint(c, -0.01, 1.05, 0.85), g.tint(c, 0.01, 0.95, 1.12), g.step(0.3, 0.7, n))
    if pattern:
        col = pattern(g, S, col)
    finish(g, S, col, g.add(rough, g.mul(g.sub(n, 0.5), 0.05)), 0.0, g.mul(n, 0.6), 0.5,
           g.tint(c, 0.015, 0.7, 1.5), 0.2, None, 0.45, 0.009, crease="#40405a", crease_amount=pool,
           crease_rough=0.03, gradient=0.8, coat=1.0)


@recipe("Cobblestone")
def stone(g, S, color="cobble", rough=0.78, moss=0.0, chips=1.0, blocks=0.0, wet=0.0):
    """Soft carved stone. `moss` grows on top faces and in the creases."""
    c = hexof(color)
    big = g.noise(g.p, 2.6 / S, 3.0)
    fine = g.noise(g.p, 22.0 / S, 4.0, 0.65)
    pits = g.step(0.34, 0.12, g.cells(g.p, 11.0 / S, "F1"))
    pits = g.mul(pits, g.step(0.45, 0.62, g.noise(g.p, 5.0 / S, 1.0)))
    col = g.mix(g.tint(c, -0.015, 1.15, 0.80), g.tint(c, 0.01, 0.85, 1.22), g.step(0.3, 0.7, big))
    col = g.mix(col, g.tint(c, 0.0, 1.0, 0.72), g.mul(g.step(0.55, 0.75, fine), 0.35))
    col = g.mix(col, g.tint(c, 0.0, 1.1, 0.6), g.mul(pits, 0.5 * chips))
    col = g.tint(col, g.mul(g.sub(g.rnd, 0.5), 0.02), 1.0, g.add(0.86, g.mul(g.rnd, 0.28)))
    ro = rough
    h = g.sub(g.add(g.mul(big, 0.8), g.mul(fine, 0.25)), g.mul(pits, 0.6 * chips))
    if moss:
        ao = g.ao(S * 0.14)
        m = g.add(g.mul(g.inv(ao), 0.7), g.mul(g.noise(g.p, 6.0 / S, 4.0, 0.65), 0.55))
        m = g.add(m, g.mul(g.step(0.3, 0.95, g.facing_up()), 0.10))
        m = g.mul(g.step(0.50, 0.60, m), moss)
        mc = g.mix("#5f7a2e", "#a3b04a", g.noise(g.p, 40.0 / S, 2.0))
        col = g.mix(col, mc, m)
        ro = g.fmix(rough, 0.95, m)
        h = g.add(h, g.mul(m, g.add(0.7, g.noise(g.p, 50.0 / S, 2.0))))
    finish(g, S, col, ro, 0.0, h, 1.3, g.tint(c, 0.01, 0.6, 1.5), 0.85, None, 0.55, crease="#5c5058")


@recipe("Plaster")
def plaster(g, S, color="plaster", rough=0.88, trowel=1.0):
    """Hand-trowelled wall plaster."""
    c = hexof(color)
    n = g.noise(g.p, 3.0 / S, 4.0, 0.6, 0.8)
    f = g.noise(g.stretch(1, 1, 0.45), 9.0 / S, 3.0, 0.6, 1.0)
    col = g.mix(g.tint(c, -0.012, 1.25, 0.84), g.tint(c, 0.008, 0.85, 1.12), g.step(0.3, 0.7, n))
    col = g.tint(col, 0.0, 1.0, g.add(0.95, g.mul(g.rnd, 0.1)))
    finish(g, S, col, rough, 0.0, g.add(n, g.mul(f, 0.7 * trowel)), 0.8, g.tint(c, 0.01, 0.6, 1.25), None,
           None, 0.4, crease="#8a6a5c")


# ------------------------------------------------------------------ cloth, leather, fibre


@recipe("Canvas")
def canvas(g, S, color="cream", rough=0.85, weave=1.0, stripe=None, stripe_width=0.12, sheen=0.3,
           pattern=None, axis=0):
    """Heavy woven cloth. `stripe` adds broad painted stripes of a second colour."""
    c = hexof(color)
    x, y, z = g.split(g.p)
    k = 620.0 / S * weave
    w = g.add(g.absolute(g.sin(g.mul(g.add(x, y), k))), g.absolute(g.sin(g.mul(z, k))))
    n = g.noise(g.p, 3.5 / S, 3.0)
    col = c
    if stripe:
        u = (x, z)[axis]
        t = g.absolute(g.sub(g.frac(g.div(u, stripe_width * 2)), 0.5))
        s = g.step(0.243, 0.257, t)
        col = g.mix(c, hexof(stripe), s)
    if pattern:
        col = pattern(g, S, col)
    col = g.mix(g.tint(col, -0.008, 1.08, 0.82), g.tint(col, 0.008, 0.95, 1.10), g.step(0.3, 0.7, n))
    col = g.tint(col, 0.0, 1.0, g.add(0.92, g.mul(w, 0.06)))
    finish(g, S, col, rough, 0.0, g.add(g.mul(w, 0.07), g.mul(n, 0.7)), 0.8, g.tint(col, 0.01, 0.75, 1.35),
           0.9, None, 0.6, crease="#5e4348", sheen=sheen)


@recipe("Velvet")
def velvet(g, S, color="cherry", rough=0.85, pattern=None):
    """Plush velvet with a soft glow at grazing angles."""
    c = hexof(color)
    n = g.noise(g.p, 4.0 / S, 3.0, 0.55, 0.6)
    col = g.mix(g.tint(c, -0.01, 1.06, 0.72), g.tint(c, 0.012, 0.92, 1.25), g.step(0.32, 0.68, n))
    if pattern:
        col = pattern(g, S, col)
    f = g.noise(g.p, 130.0 / S, 2.0)
    finish(g, S, col, rough, 0.0, g.add(n, g.mul(f, 0.12)), 0.9, g.tint(c, 0.012, 0.75, 1.6), 0.95, None,
           0.6, 0.02, crease="#3c2436", sheen=1.0)


@recipe("LeatherStitched")
def leather(g, S, color="leather", rough=0.5, pebble=1.0, wear=0.9):
    """Pebbled leather with pale worn edges."""
    c = hexof(color)
    d = g.cells(g.p, 42.0 / S * pebble, "F1")
    n = g.noise(g.p, 4.0 / S, 3.0)
    col = g.mix(g.tint(c, -0.01, 1.05, 0.72), g.tint(c, 0.012, 0.95, 1.28), g.step(0.3, 0.7, n))
    col = g.mix(col, g.tint(c, -0.01, 1.1, 0.55), g.mul(g.step(0.35, 0.62, d), 0.35))
    col = g.tint(col, 0.0, 1.0, g.add(0.86, g.mul(g.rnd, 0.28)))
    finish(g, S, col, g.add(rough, g.mul(g.sub(n, 0.5), 0.2)), 0.0, g.sub(g.mul(n, 0.7), g.mul(d, 0.45)), 0.7,
           g.tint(c, 0.02, 0.7, 1.9), 0.65, None, wear, 0.014, crease="#4a2a26")


@recipe("Rope")
def fibre(g, S, color="#cda770", rough=0.86, scale=1.0, contrast=1.0, wear=0.5):
    """Hemp, wicker and straw: long fibres that follow the strand."""
    c = hexof(color)
    f = g.noise(g.stretch(1, 1, 0.06), 95.0 / S * scale, 3.0, 0.6)
    n = g.noise(g.p, 3.0 / S, 2.0)
    col = g.mix(g.tint(c, -0.012, 1.18, 1 - 0.42 * contrast), g.tint(c, 0.012, 0.85, 1 + 0.32 * contrast),
                g.step(0.3, 0.7, f))
    col = g.mix(col, g.tint(c, -0.01, 1.1, 0.75), g.mul(g.step(0.5, 0.75, n), 0.4))
    r = g.sub(g.rnd, 0.5)
    col = g.tint(col, g.mul(r, 0.02), 1.0, g.add(1.0, g.mul(r, 0.36)))
    finish(g, S, col, rough, 0.0, g.add(g.mul(f, 0.7), g.mul(n, 0.4)), 0.8, g.tint(c, 0.01, 0.65, 1.55), None,
           None, wear, crease="#5a3a2c", crease_amount=0.9)


# ------------------------------------------------------------------ everything else


@recipe("Rubber")
def smooth(g, S, color="cherry", rough=0.4, coat=0.0, wear=0.0, mottle=1.0, pattern=None, bump=0.4,
           sss=0.0, gradient=1.0):
    """Moulded surfaces: rubber, wax, enamel, soap, fruit."""
    c = hexof(color)
    n = g.noise(g.p, 3.2 / S, 2.0)
    col = g.mix(g.tint(c, -0.012 * mottle, 1.05, 1 - 0.14 * mottle),
                g.tint(c, 0.012 * mottle, 0.95, 1 + 0.12 * mottle), g.step(0.3, 0.7, n))
    if pattern:
        col = pattern(g, S, col)
    col = g.tint(col, 0.0, 1.0, g.add(0.93, g.mul(g.rnd, 0.14)))
    finish(g, S, col, g.add(rough, g.mul(g.sub(n, 0.5), 0.12)), 0.0, n, bump, g.tint(c, 0.01, 0.8, 1.35),
           rough + 0.1, None, wear, crease="#54343c", coat=coat, sss=sss, gradient=gradient)


@recipe("Leaf")
def leafy(g, S, color="#7f9a3c", tip="#c3c95e", rough=0.48, vein=0.1):
    """Waxy leaves: a pale centre vein and sunlit tips. Set `vein` to the leaf width."""
    c = hexof(color)
    x, y, z = g.split(g.p)
    # Leaves are laid out with the centre line at x=0 in part space (y after the grain swap)
    mid = g.step(0.10 * vein, 0.02 * vein, g.absolute(y))
    ribs = g.step(0.55, 0.95, g.sin(g.mul(g.sub(z, g.mul(g.absolute(y), 0.9)), 34.0 / vein)))
    r = g.sub(g.rnd, 0.5)
    col = g.tint(c, g.mul(r, 0.045), 1.0, g.add(1.0, g.mul(r, 0.55)))
    col = g.mix(col, tip, g.add(g.mul(mid, 0.6), g.mul(ribs, 0.13)))
    finish(g, S, col, rough, 0.0, g.sub(g.mul(ribs, 0.3), g.mul(mid, 0.7)), 0.35, tip, None, None, 0.35, 0.006,
           crease="#3d4a30", crease_amount=0.85, sheen=0.15)


@recipe("Paper")
def paper(g, S, color="#ead7ae", rough=0.88, lines=0.0, axis=0, pattern=None):
    """Page edges, labels and parchment."""
    c = hexof(color)
    n = g.noise(g.p, 5.0 / S, 4.0, 0.6)
    col = g.mix(g.tint(c, -0.012, 1.3, 0.80), g.tint(c, 0.0, 0.9, 1.05), g.step(0.25, 0.65, n))
    h = g.mul(n, 0.4)
    if lines:
        u = g.split(g.p)[axis]
        l = g.noise(g.vec(g.mul(u, lines / S), 0.0, 0.0), 1.0, 2.0, 0.7)
        col = g.mix(col, g.tint(c, -0.02, 1.35, 0.62), g.step(0.45, 0.68, l))
        h = g.add(h, l)
    if pattern:
        col = pattern(g, S, col)
    finish(g, S, col, rough, 0.0, h, 0.8, g.tint(c, 0.0, 0.7, 1.15), None, None, 0.4, crease="#7a5a44")


@recipe("Custom")
def custom(g, S, build):
    """For one-off surfaces: build(g, S) returns the arguments for `finish`."""
    finish(g, S, **build(g, S))


# ------------------------------------------------------------------ see-through and glowing parts
# These are not baked. They keep simple settings that the game's own glass and glow shaders read.


class Live(Recipe):
    def __init__(self, name, **k):
        super().__init__(name, None, dict(k))
        self.k = k
        self.key = name + "|" + repr(sorted(k.items()))

    def build(self, size):
        import bpy
        k = self.k
        m = bpy.data.materials.new(self.name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.name = "SURFACE"
        b.inputs["Base Color"].default_value = (*lin(hexof(k["color"])), 1)
        b.inputs["Roughness"].default_value = k.get("rough", 0.05)
        b.inputs["IOR"].default_value = k.get("ior", 1.45)
        b.inputs["Transmission Weight"].default_value = k.get("clear", 0.0)
        b.inputs["Coat Weight"].default_value = k.get("coat", 0.0)
        if k.get("glow"):
            b.inputs["Emission Color"].default_value = (*lin(hexof(k.get("glow_color", k["color"]))), 1)
            b.inputs["Emission Strength"].default_value = k["glow"]
        m["live"] = True
        return m


def glass(color="#bfe3da", rough=0.05, clear=0.96, **k):
    """Blown glass."""
    return Live("GlassBottle", color=color, rough=rough, clear=clear, **k)


def liquid(color="#d9a520", glow=0.25, rough=0.08, clear=0.0, **k):
    """Liquid inside a bottle. The game tilts and sloshes this part."""
    return Live("Liquid", color=color, rough=rough, glow=glow, clear=clear, coat=1.0, **k)


def glow(color="#ffb347", strength=6.0):
    """Flames, lamp cores and embers."""
    return Live("Glow", color=color, rough=0.6, glow=strength)
