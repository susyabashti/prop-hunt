"""Shell after shell: a clip to raise the weapon, one for each shell, and one to go back. They are made one by one, each with its own way to keep
the arms out of the weapon, so here the ends are brought together."""
import numpy as np

from arms import ease
from body import from_quat, part_way, to_quat

NEAR = 0.15  # Seconds of a clip in which it comes over to the pose where it meets the next one.
AFTER = 0.10  # For a shell there is only the moment after it has gone in.
PARTS = ("feed", "action", "spare")  # These have to fit in the weapon as they are.


def moved(track, goal, first, seconds, turns):
    """A track that is at `goal` at its start (first) or at its end, and is left as it was `seconds` away from there."""
    t, v = track
    end = t[0] if first else t[-1]
    if len(t) == 1 and np.abs(v[0] - goal).max() < 1e-5:
        return track
    k = 1 - ease(0, seconds, np.abs(t - end))
    here = v[0] if first else v[-1]
    if not turns:
        return t, v + k[:, None] * (goal - here)
    change = from_quat(goal) @ from_quat(here).T
    out = [to_quat(part_way(np.eye(3), change, a) @ from_quat(q)) for a, q in zip(k, v)]
    for i in range(1, len(out)):
        if out[i] @ out[i - 1] < 0:
            out[i] = -out[i]
    return t, np.array(out)


def joined(start, one, end, lengths):
    """The tracks of the three clips, as Body.tracks() gives them, so that each goes on where the one before it stops. That is always how a shell
    begins, with the next one in the hand. lengths: of the three."""
    out = [dict(start), dict(one), dict(end)]
    for key, (_, v) in one.items():
        if key[0] in PARTS:
            continue
        for i, (first, seconds) in enumerate(((False, NEAR), (False, AFTER), (True, NEAR))):
            t, w = out[i][key]
            if len(t) == 1:  # It has stayed the same so far.
                t = np.linspace(0, lengths[i], round(lengths[i] * 60) + 1)
                w = np.repeat(w, len(t), axis=0)
                if np.abs(w[0] - v[0]).max() < 1e-5:
                    continue
            out[i][key] = moved((t, w), v[0], first, min(seconds, lengths[i]), key[1] == "rotation")
    return out
