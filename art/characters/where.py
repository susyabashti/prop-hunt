"""Where things are kept. Nothing written here belongs in the repo: `build/` is ignored by git."""
import importlib
import os
import sys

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


def hunters():
    """The names of all Hunters' folders."""
    return sorted(k for k in os.listdir(os.path.join(HERE, "hunters")) if os.path.exists(os.path.join(HERE, "hunters", k, "__init__.py")))


def hunter(who):
    """What hunters/<id>/__init__.py says about a Hunter."""
    if HERE not in sys.path:
        sys.path.append(HERE)
    return importlib.import_module("hunters." + who)
