"""The list of props. Each map file registers its props here with the facts designers need."""

PROPS = {}
MAPS = {
    "village": "Sunlit Mediterranean village plaza",
    "workshop": "Clockwork toy workshop",
    "harbor": "Golden-hour harbor tavern and pier",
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
