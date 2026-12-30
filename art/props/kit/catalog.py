"""The list of props. Each map file registers its props here with the facts designers need."""

PROPS = {}
CLUTTER = {}
MAPS = {
    "village": "Sunlit Mediterranean village plaza",
    "workshop": "Clockwork toy workshop",
    "harbor": "Golden-hour harbor tavern and pier",
    "kitchen": "The rats' kitchen",
    "gulch": "Redrock Gulch, a Wild West town",
    "baths": "The Rivals' Baths, an old swimming bath",
    "layover": "Frozen Layover, an airliner on a glacier",
    "lido": "The Coral Lido, a swimming bath by the sea",
}
TIERS = {1: ("Large", 150, 200), 2: ("Medium", 100, 125), 3: ("Tiny", 50, 75)}


def prop(map_, tier, slug, name, hp, look, tell, body="box", sound="wood", yaw=28, pitch=16,
         surface=None):
    """look: what it is made of and what makes it recognisable.
    tell: what gives it away in play, or why it is good to hide as.
    body: the collision shape: box, cylinder or capsule.
    surface: extra gloss for the whole prop, as glTF extensions: coat or sheen."""
    lo, hi = TIERS[tier][1:]
    assert lo <= hp <= hi, f"{slug}: {hp} HP is outside {lo} to {hi} for tier {tier}"

    def wrap(fn):
        PROPS[slug] = dict(map=map_, tier=tier, slug=slug, name=name, hp=hp, look=look, tell=tell, body=body,
                           sound=sound, yaw=yaw, pitch=pitch, surface=surface or {}, build=fn)
        return fn
    return wrap


def thing(map_, slug, name, scale, grams, shape, material, look, flutters=False, hull=None,
          surface=None, yaw=28, pitch=24):
    """A small loose thing that only scatters. Nobody can hide as one, so it has no HP.
    scale: how much larger than life it is. The props are drawn chunky, such as a hand bell 62 cm
    tall, and at its real size a button beside them could not be seen from standing height.
    shape: what the physics uses: ball, box or cylinder, the last one upright.
    material: a name from map.json, which decides how it sounds.
    flutters: falls slowly and flies up when someone runs past.
    hull: width, depth and height, before `scale`, of the body the physics uses, around the axis x = y = 0. Give it when
    a handle sticks out. Without it, the size is measured and the origin is the middle of the whole thing."""
    assert shape in ("ball", "box", "cylinder"), slug

    def wrap(fn):
        CLUTTER[slug] = dict(map=map_, tier=0, slug=slug, name=name, scale=scale, grams=grams, shape=shape, body=None,
                             material=material, look=look, flutters=flutters, hull=hull, yaw=yaw, pitch=pitch,
                             surface=surface or {}, build=fn)
        return fn
    return wrap
