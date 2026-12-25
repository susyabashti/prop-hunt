"""Where things are kept. Nothing written here belongs in the repo: `build/` is ignored by git."""
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
OUT = os.environ.get("HUNTER_OUT", os.path.join(REPO, "build", "characters"))


def out(*p):
    f = os.path.join(OUT, *p)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    return f


def save(who, piece, **data):
    np.savez(out(who, "clothes", piece + ".npz"), **data)


def load(who, piece):
    """A draped piece of clothing from the last build, or None."""
    f = out(who, "clothes", piece + ".npz")
    return dict(np.load(f)) if os.path.exists(f) else None
