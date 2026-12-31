"""The list of every sound in the game. Each is a function that returns samples, plus how the game should play it.

    @sound("weapons/ak-47/fire", "AK-47 shot", variants=5, loud=-9, bus="weapons", near=3, far=90)
    def ak_fire(rng, i): ...

`loud` is the loudness of the file. `gain` is a trim in the mix. Between `near` and `far` metres a sound fades out.
"""
import zlib
from dataclasses import dataclass, field

import numpy as np

from . import dsp, sources


@dataclass
class Sound:
    id: str
    title: str
    make: object
    group: str = ""
    say: str = ""              # One plain sentence for the listening page.
    variants: int = 1
    bus: str = "world"
    loud: float = -16.0        # LUFS over the loudest tenth of a second. Overall loudness for loops.
    ceiling: float = -1.0
    gain: float = 0.0
    near: float = 1.5
    far: float = 40.0
    falls: float = 0.85        # How fast it fades in between. 1 is as in the open air, less carries better.
    walls: float = 1.0         # How much walls take from it. Whistles have to get through.
    pitch: float = 0.0         # Random change each time, as a share: 0.04 is up to 4% either way.
    priority: int = 5          # 0 to 10. When too much plays at once, the lowest goes first.
    loop: bool = False
    stereo: bool = False       # Not placed in the world: music, menus and your own weapon.
    raw: bool = False          # Already mixed. Only the peaks are checked.
    window: float = 0.1
    lead: bool = False         # `make` returns the samples and when they land. Every variant then lands equally long after its start.
    made_from: list = field(default_factory=list)

    def files(self):
        return [self.id if self.variants == 1 else f"{self.id}-{i + 1}" for i in range(self.variants)]

    def render(self, i):
        rng = np.random.default_rng(zlib.crc32(f"{self.id}#{i}".encode()))
        sources.used.clear()
        x = self.make(rng, i)
        if self.lead:
            x, lands = x
            x = np.concatenate([np.zeros((dsp.seconds(self.lands() - lands), *x.shape[1:])), x])
        self.made_from = sorted(sources.used)
        if self.raw or self.loop:
            level = dsp.loudness_overall(x) if self.loud is not None else 0
            x = dsp.limit(x * dsp.db(self.loud - level), self.ceiling) if not self.raw else dsp.limit(x, self.ceiling)
            return x
        return dsp.finish(x, self.loud, self.window, self.ceiling, front=not self.lead)

    def lands(self):
        """Seconds from the start of the file to the moment that matters: the latest of all variants."""
        return max(self.make(np.random.default_rng(0), i)[1] for i in range(self.variants)) if self.lead else 0.0


SOUNDS = {}


def sound(id, title, **options):
    def keep(make):
        assert id not in SOUNDS, f"{id} is listed twice"
        SOUNDS[id] = Sound(id, title, make, **options)
        return make
    return keep
