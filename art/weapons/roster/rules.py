"""The timing of each weapon in the match rules, and whether the clips keep to it.

The game decides when a shot, a reload or a blow counts. A clip that disagrees looks broken, so
clips.py prints every difference this finds.
"""
import os
import re

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../game/sim/weapons.cpp")
SLACK = .011  # seconds, under one step of the game


def read():
    """{weapon: {field: number}} from the weapon table."""
    text = re.sub(r"//.*", "", open(FILE).read())
    table = {}
    for block in re.findall(r"\{\s*(\.id\s*=.*?)\}", text, re.S):
        table[re.search(r'\.id\s*=\s*"([^"]+)"', block)[1]] = {k: float(v) for k, v in re.findall(r"\.(\w+)\s*=\s*(-?[\d.]+)f?", block)}
    return table


def differences(name, clips, rule):
    """Lines that say what does not fit. clips: the moves of one weapon."""
    between, single = 60 / rule["shots_per_minute"], "reload-start" in clips

    def at(clip, event):
        return next(e[0] for e in clips[clip]["events"] if e[1] == event)

    want = [("draw", "ready", at("draw", "ready"), rule["draw"])]
    for style, field in (("reload", "reload"), ("reload-fast", "fast_reload"), ("reload-rush", "fast_reload"), ("reload-race", "fast_reload")):
        if style not in clips:
            continue
        want.append((style, "ready", at(style, "ready"), rule[field]))
        if single:
            want += [(style, "end", clips[style]["length"], rule[field]), (style + "-start", "end", clips[style + "-start"]["length"], rule.get(field + "_start", 0))]
        if style + "-empty" in clips:
            want.append((style + "-empty", "ready", at(style + "-empty", "ready"), rule[field + "_empty"]))
    if "show" in clips or rule.get("show"):
        want.append(("show", "end", clips["show"]["length"] if "show" in clips else 0, rule.get("show", 0)))
    if "swing_hits_after" in rule:
        want.append(("fire", "hit", at("fire", "hit"), rule["swing_hits_after"]))
    out = [f"{name} {clip}: {what} at {t:.3f} s, the rules say {r:.3f}" for clip, what, t, r in want if abs(t - r) > SLACK]
    done = max([e[0] for e in clips["fire"]["events"] if e[1] == "ready"] + [keys[-1][0] for part, keys in clips["fire"].get("parts", {}).items() if part in ("bolt", "slide", "pump")], default=0)
    if done > between + SLACK:
        out.append(f"{name} fire: still moving at {done:.3f} s, the next shot can come at {between:.3f}")
    return out
