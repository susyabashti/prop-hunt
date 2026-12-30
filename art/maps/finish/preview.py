"""Pictures of a finished map, in the light of the approved art book, with some of its props standing in it.

    python art/maps/finish/preview.py village MAP.glb OUT [view ...]

SCALE and SPP in the environment make quick, small pictures.
"""
import importlib
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..")
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(HERE, "..", "..", "props")]

import bpy  # noqa: E402
from kit import build, setting  # noqa: E402
from settings.render import finish  # noqa: E402

sys.path.insert(0, os.path.dirname(HERE))  # The maps, before the folders of props that have the same names.

VIEWS = {  # Eye, what it looks at, both in the map's own metres, and the lens in mm.
    "village": {
        "square": ((8.8, 2.0, 1.5), (-3.0, 2.3, -5.0), 18), "tavern": ((2.5, 1.62, 3.6), (-9.5, 2.3, -1.2), 24), "arcade": ((-3.6, 1.62, 1.0), (-2.0, 2.4, -11.0), 22),
        "bakery": ((1.4, 1.62, 3.0), (12.0, 2.2, -4.0), 24), "lane": ((-8.5, -1.4, 14.6), (4.0, -1.2, 11.5), 22), "sea": ((-1.0, 5.0, -12.2), (2.0, .5, 14.0), 20),
        "taproom": ((-11.0, 1.62, 4.6), (-19.0, 1.2, -.4), 18), "cellar": ((-11.0, -1.4, 9.6), (-18.5, -2.0, -.5), 18), "loft": ((-10.6, 5.0, 4.6), (-18.0, 4.2, -1.0), 18),
        "alley": ((8.4, 1.62, -16.2), (-6.0, 2.3, -17.0), 22), "court": ((11.0, 1.62, -17.0), (17.5, 1.9, -9.8), 20), "potter": ((13.0, 1.62, 9.6), (19.0, 1.5, 2.0), 20),
        "yard": ((-13.0, 1.62, -14.0), (-18.0, 1.8, -8.0), 20), "roof": ((13.0, 5.0, -1.2), (18.0, 4.3, -8.0), 20), "gallery": ((-11.0, 5.0, -12.0), (6.0, 4.6, -13.2), 20),
        "wash": ((4.2, -1.4, 9.4), (9.0, -2.2, 3.6), 18), "above": ((24, 26, 27), (-1, 0, -2), 30), "cobbles": ((-2.2, 1.5, 3.0), (-.6, 0, 1.0), 40), "terrace": ((-10.2, 1.62, 9.9), (-17.0, 1.2, 6.2), 20),
        "bakehouse": ((17.3, 1.62, -1.2), (19.4, 1.1, -6.2), 18), "fountain": ((-2.4, 1.5, 2.2), (1.2, 1.0, -1.2), 30), "flowers": ((-7.0, 2.0, 4.6), (-9.5, 1.3, 4.2), 40),
        "eaves": ((-7.2, 4.6, 5.2), (-9.5, 5.6, 2.2), 30), "stalls": ((-1.8, 1.62, -3.4), (-6.5, 1.2, -6.0), 26)},
    "workshop": {
        "hall": ((-4.6, 5.0, -8.8), (1.5, 3.2, 8.0), 18), "clock": ((3.2, 2.2, 12.6), (-.6, 4.0, -8.0), 20), "castle": ((-5.4, 1.62, 9.2), (1.0, 1.4, 3.0), 22), "pit": ((3.6, 1.62, -1.8), (-1.0, .2, -6.4), 22),
        "roof": ((-6.8, 5.0, 3.0), (6.0, 8.4, -4.0), 18), "slide": ((3.0, 1.62, 9.6), (8.0, 2.0, 6.5), 22), "gallery": ((-7.0, 5.0, 5.4), (-5.8, 4.8, -9.0), 20), "window": ((0, 5.0, .1), (.6, 4.6, 13.6), 20),
        "paint": ((-9.2, 1.62, 1.0), (-16.0, 1.2, -6.4), 18), "sewing": ((-17.4, 1.62, 4.6), (-10.4, 1.1, 12.0), 18), "brushes": ((-9.2, 1.62, -10.2), (-17.0, 1.4, -12.4), 18), "behind": ((7.2, 1.62, -11.0), (-4.0, 1.3, -12.6), 18),
        "office": ((9.2, 1.62, -6.8), (16.5, 1.2, -12.4), 18), "library": ((9.2, 1.62, -5.0), (15.0, 1.2, 1.8), 18), "shop": ((9.4, 1.62, 12.8), (15.5, 1.0, 6.2), 18),
        "kites": ((-9.4, 5.0, .2), (-15.0, 5.4, -9.0), 18), "theatre": ((-10.0, 5.0, 3.0), (-16.6, 4.6, 12.4), 20), "clockroom": ((7.2, 5.0, -13.0), (-3.0, 4.6, -11.2), 18), "beds": ((17.6, 5.0, -6.2), (10.6, 4.2, -13.0), 18),
        "inventor": ((9.2, 5.0, 2.0), (15.6, 5.2, -3.4), 18), "trains": ((9.0, 5.0, 12.6), (15.6, 4.0, 6.4), 18),
        "engine": ((-5.0, -1.58, -3.4), (1.2, -1.5, -7.0), 18), "store": ((-10.0, -1.6, -6.2), (-16.6, -2.2, 3.0), 18), "boiler": ((10.0, -1.6, -5.2), (17.0, -2.1, -7.6), 18), "packing": ((10.8, -1.6, -2.0), (15.6, -2.2, 8.6), 18),
        "above": ((26, 34, 30), (0, 0, 0), 30)},
    "harbor": {
        "quay": ((9.4, 2.0, 3.6), (-8.0, 1.9, -1.0), 20), "ship": ((-12.6, 1.9, 13.6), (0.5, 1.8, 4.6), 20), "deck": ((5.6, 2.62, 8.4), (-6.0, 3.0, -1.0), 20), "pier": ((-11.8, 1.62, 3.0), (-12.6, 1.2, 15.0), 20),
        "tower": ((-8.4, 1.8, 12.4), (-18.2, 2.8, 12.6), 22), "market": ((2.6, 1.62, 1.4), (9.2, 1.5, -4.6), 20), "yard": ((.6, 1.62, 1.2), (.2, 1.8, -8.0), 20), "stalls": ((11.8, 1.62, -8.8), (4.6, 1.0, -3.0), 18),
        "tavern": ((-3.4, 1.62, -2.2), (-10.4, 1.3, -5.6), 18), "kitchen": ((-7.4, 1.62, -9.0), (-12.2, 1.1, -7.6), 18), "rum": ((-2.6, -1.6, -.4), (-11.4, -2.0, -6.2), 18), "tunnel": ((-3.0, -1.6, -4.7), (6.0, -2.0, -4.7), 20),
        "ice": ((10.4, -1.38, -1.8), (4.2, -2.2, -8.6), 18), "sands": ((-8.8, -1.5, 3.2), (4.0, -1.6, 10.0), 18), "under": ((13.4, -1.38, 2.4), (3.4, -1.4, 8.6), 18), "hold": ((5.0, -.8, 8.4), (-5.6, -1.2, 5.4), 18),
        "cabin": ((-3.0, 2.62, 8.4), (-6.4, 2.1, 5.6), 18), "quarterdeck": ((-6.0, 5.02, 8.8), (0.4, 5.0, -2.0), 20), "bunks": ((-7.9, 5.02, -2.2), (-10.4, 4.0, -8.6), 18), "best": ((-3.2, 5.02, -2.1), (-6.6, 4.2, -8.6), 18),
        "loft": ((10.6, 5.02, -9.0), (4.6, 4.8, -3.4), 18), "shed": ((20.2, 1.62, 1.3), (15.0, 1.8, -7.4), 18), "slip": ((17.2, -1.4, 9.0), (17.2, .8, -6.0), 20), "office": ((-16.8, 1.62, -8.8), (-20.6, 1.2, -3.2), 18),
        "signal": ((-16.6, 5.02, -9.0), (-20.0, 4.8, 6.0), 20), "lane": ((-15.6, 1.62, -11.4), (0, 1.8, -12.2), 20), "smoke": ((2.0, 1.62, -11.9), (-2.0, 1.7, -12.6), 18), "bait": ((5.4, 1.62, 13.6), (9.0, 1.2, 14.6), 18),
        "lamproom": ((-16.9, 5.02, 11.4), (-19.0, 4.8, 14.6), 20), "above": ((26, 34, 34), (0, 0, 0), 30), "bay": ((-4.0, 1.8, 14.6), (-30.0, 3.0, 70.0), 24), "town": ((2.0, 5.0, 14.0), (-3.0, 5.0, -14.0), 18)},
    "kitchen": {
        "room": ((14.5, 17.0, 5.6), (-9.0, 5.2, -11.0), 19), "east": ((-13.5, 15.5, 16.6), (9.0, 7.0, -8.0), 19), "floor": ((-3.0, 1.62, 8.6), (-7.0, 4.4, -12.0), 18), "south": ((-8.0, 1.62, -9.4), (4.0, 5.0, 12.0), 18),
        "worktop": ((5.8, 10.62, -12.4), (-9.0, 10.6, -16.0), 22), "window": ((-4.5, 11.0, -8.0), (.5, 14.6, -19.0), 18), "sink": ((-1.6, 10.7, -11.9), (-8.0, 8.4, -15.6), 20), "fridge": ((-15.0, 3.02, -9.9), (-16.6, 4.4, -17.0), 18),
        "fridge front": ((-9.6, 4.6, -2.0), (-15.6, 7.0, -11.0), 20), "shelf in the fridge": ((-13.0, 6.82, -10.6), (-17.6, 6.4, -16.4), 18), "freezer": ((-13.2, 14.42, -10.2), (-17.6, 13.8, -16.6), 18), "door": ((-8.0, 4.0, 1.0), (-19.6, 8.0, -2.4), 20),
        "cooker": ((8.0, 3.4, -3.2), (16.4, 5.0, -11.0), 20), "oven": ((15.7, 5.02, -6.6), (15.4, 5.0, -16.0), 18), "hotplates": ((12.0, 11.02, -10.6), (18.0, 10.6, -17.0), 20), "under the sink": ((-8.4, 2.82, -11.7), (-6.4, 3.0, -17.4), 18),
        "pans": ((8.4, 2.82, -12.4), (-1.0, 2.8, -16.8), 18), "behind": ((9.4, 1.9, -19.4), (.4, 6.8, -20.0), 18), "hollow wall": ((21.4, 1.62, -.8), (21.9, 2.2, 10.0), 18), "nest": ((21.3, 1.62, 11.8), (22.4, 1.6, 17.0), 18), "back stairs": ((-22.0, 1.62, 16.8), (-22.0, 4.6, 8.0), 18),
        "larder": ((13.0, 2.02, 7.6), (15.0, 2.4, 17.4), 18), "middle shelf": ((18.6, 9.22, 13.8), (9.6, 9.0, 9.0), 18), "top shelf": ((10.0, 15.62, 15.0), (17.2, 15.4, 8.6), 18), "table": ((8.0, 9.22, 10.8), (-6.0, 8.8, 15.4), 20), "long shelf": ((7.6, 15.62, 15.8), (-14.0, 15.0, 17.0), 20),
        "table front": ((-2.0, 3.0, 2.8), (-2.0, 9.0, 16.0), 18), "calendar": ((-1.5, 9.4, 12.0), (8.6, 14.2, 9.2), 22), "board": ((9.0, 12.0, -3.0), (20.0, 15.6, -1.6), 20), "tunnel": ((3.8, 1.62, -1.2), (-3.0, 1.0, .2), 20), "slippers": ((-5.4, 2.2, 7.8), (-10.6, .4, 3.8), 24)},
    "gulch": {
        "main street": ((-15.0, 5.2, 13.4), (-8.0, 1.2, -6.0), 18), "north": ((-10.6, 1.62, 11.6), (-13.5, 2.6, -12.0), 20), "east": ((-13.6, 1.62, 8.4), (12.0, 2.2, 8.8), 20), "gallows": ((-7.4, 1.62, 5.4), (-17.0, 2.6, 13.6), 20),
        "stable": ((-14.4, 1.62, 3.6), (-5.0, 2.4, -5.0), 20), "saloon front": ((-7.2, 1.62, 3.4), (-16.0, 2.6, -1.0), 20), "saloon": ((-17.0, 1.82, 3.0), (-24.0, 1.3, -2.6), 18), "store front": ((20.8, 1.7, 7.6), (18.6, 2.3, 1.0), 22), "gate": ((14.0, 1.62, 11.8), (25.0, 2.6, 5.6), 20),
        "hotel": ((3.2, 1.62, 12.4), (12.0, 2.6, 2.0), 20), "bank front": ((4.6, 1.62, 5.4), (-6.0, 2.6, 14.5), 20), "bank": ((-5.0, 1.82, 15.4), (-12.0, 1.4, 19.6), 18), "sheriff": ((-17.8, 1.82, 9.8), (-24.0, 1.4, 16.0), 18),
        "graveyard": ((-13.0, 1.62, -12.0), (-21.0, 1.6, -21.5), 20), "mine": ((18.0, 1.62, -3.6), (22.4, 1.6, -13.0), 20), "in the mine": ((19.4, -1.4, -14.0), (10.0, -2.0, -19.0), 18), "tunnel": ((-14.0, -1.4, 15.4), (-21.6, -1.8, 15.4), 18),
        "saloon cellar": ((-17.2, -1.4, 3.6), (-23.8, -2.0, -3.0), 18), "hotel room": ((12.2, 5.0, 2.2), (6.4, 4.2, -4.6), 18), "roofs": ((-20.0, 5.0, 13.0), (4.0, 4.6, 6.0), 18), "yard": ((16.6, 1.62, -7.0), (6.0, 1.6, -16.0), 20), "post": ((-13.4, 1.62, 1.6), (-14.3, 1.7, 3.4), 40),
        "general store": ((19.2, 1.82, 1.8), (15.4, 1.3, -3.8), 18), "barn": ((2.2, 1.62, -15.2), (-5.4, 2.2, -21.4), 18), "barber": ((-16.8, 1.82, -5.2), (-24.0, 1.4, -9.8), 18), "undertaker": ((-16.8, 1.82, -13.0), (-24.0, 1.4, -17.6), 18),
        "grocer": ((15.8, 1.82, 20.4), (8.6, 1.4, 16.6), 18), "assay": ((4.2, 1.82, 20.4), (-3.4, 1.4, 15.4), 18), "dark house": ((.2, 1.82, -12.2), (-5.0, 1.4, -8.6), 18), "lobby": ((6.6, 1.82, -5.0), (12.6, 1.4, 1.0), 18),
        "loft": ((16.0, 5.0, 15.0), (8.0, 4.4, 21.0), 18), "stable loft": ((3.0, 5.0, -5.0), (-5.0, 4.4, 2.0), 18), "in the stable": ((3.0, 1.62, -5.0), (-5.0, 1.8, 2.0), 18), "upstairs": ((-17.0, 5.0, 4.0), (-24.0, 4.4, -3.0), 18),
        "above": ((26, 36, 34), (0, 0, 0), 30)},
    "baths": {
        "pool": ((10.7, 2.1, 9.3), (-3.0, -.2, -3.4), 19), "blue deck": ((10.4, 1.7, -7.4), (-10.0, 1.6, 2.0), 20), "red deck": ((-10.6, 1.7, 8.8), (10.0, 1.4, -2.0), 20), "deep": ((-8.3, -1.6, 1.2), (-2.0, -2.4, -4.6), 18), "warm pool": ((6.3, 1.8, -10.4), (-3.6, 0, -14.8), 18),
        "blue showers": ((-12.9, 1.7, -7.3), (-20.2, 1.0, -14.2), 18), "red showers": ((19.8, 1.75, -7.3), (13.4, 1.0, -1.0), 18), "club room": ((-12.8, 1.7, 5.2), (-20.0, 1.2, -3.6), 18), "boats": ((-12.8, 1.7, 7.0), (-20.6, .9, 15.0), 18),
        "sauna": ((18.0, 1.7, -8.6), (20.6, .8, -15.4), 18), "tickets": ((12.8, 1.7, 15.8), (19.0, 1.0, 6.6), 18), "passage": ((-11.4, 1.7, 15.8), (4.0, 1.2, 14.8), 20), "kiosk": ((5.0, 1.7, 13.4), (1.0, 1.2, 10.0), 18),
        "boilers": ((-13.2, -1.35, 4.8), (-18.2, -2.0, -3.6), 18), "portholes": ((-4.7, -1.35, 4.2), (-6.5, -1.52, 2.3), 17), "corridor": ((-3.6, -1.35, 8.8), (9.0, -1.8, 8.2), 20), "laundry": ((13.2, -1.35, 5.2), (18.6, -2.0, -3.4), 18),
        "pool steps": ((8.2, 3.2, -.5), (5.7, -1.2, 3.5), 20), "step ends": ((6.6, 1.0, 1.4), (7.8, -.9, 3.6), 30), "medals": ((-15.3, 4.95, .55), (-15.9, 4.05, -.6), 20), "trophies": ((-12.8, 5.1, 5.2), (-20.0, 4.4, -3.6), 18), "office": ((12.8, 5.1, 15.8), (19.0, 4.3, 6.6), 18), "terrace": ((-11.2, 5.1, -16.0), (6.0, 4.0, -11.0), 20), "sun deck": ((20.6, 5.1, 3.2), (13.0, 4.0, -12.0), 20), "stand": ((11.0, 5.1, 11.6), (-8.0, 4.2, 15.6), 20),
        "blue roof": ((-12.6, 5.1, -16.2), (-20.0, 4.2, -8.0), 20), "board": ((-5.0, 5.1, -9.0), (2.0, -.5, 4.0), 18), "above": ((24, 34, 32), (0, 0, 0), 30)},
    "layover": {
        "above": ((30, 26, 30), (0, 0, 0), 30), "river": ((-11.0, -2.5, -7.4), (6.0, 0, 0), 18), "south bank": ((13.0, 2.6, 13.0), (-1.0, 2.0, 1.0), 20), "camp": ((3.6, 2.4, 9.6), (11.5, 1.4, 16.0), 20),
        "station": ((-6.4, 2.0, 9.4), (-17.0, 2.7, 12.4), 20), "roof": ((.4, 5.45, -8.0), (0, 4.4, 14.0), 20), "ledge": ((-12.0, 5.4, -18.4), (4.0, 1.0, 4.0), 20), "waterfall": ((12.0, -2.5, 1.0), (24.0, -.6, 6.0), 20),
        "ice cave": ((-14.6, -2.6, -9.6), (-21.0, -1.8, -13.6), 18), "passage": ((-16.6, -1.6, -17.4), (-10.0, .6, -17.8), 18), "grotto": ((21.4, -2.6, 4.0), (23.4, -2.0, -2.0), 18), "shelter": ((20.2, 1.9, 17.4), (16.4, 1.1, 15.4), 16),
        "cabin": ((.2, 2.82, 10.4), (0, 2.0, -8.0), 18), "torn side": ((-1.6, 2.82, 1.0), (3.0, 1.6, -2.4), 18), "cockpit": ((.3, 2.82, -9.9), (0, 2.2, -13.0), 16), "lounge": ((.6, 2.82, 11.8), (-1.2, 1.8, 15.0), 16), "galley": ((-1.4, 2.82, -7.6), (2.2, 2.0, -9.6), 18),
        "hold bar": ((-1.6, .1, 5.6), (1.0, -.7, 10.4), 16), "luggage": ((.6, .1, .2), (-.6, -.7, -8.4), 18), "tunnel": ((-2.0, -1.2, 14.3), (-12.0, -1.8, 14.3), 20), "station cellar": ((-14.2, -1.2, 13.6), (-22.0, -2.0, 14.6), 18),
        "station room": ((-14.6, 1.82, 13.6), (-23.0, 1.2, 10.6), 18), "back room": ((-14.8, 1.82, 14.9), (-22.6, 1.4, 17.0), 18), "loft": ((-15.0, 5.0, 16.2), (-21.0, 4.4, 10.0), 18), "deck": ((-13.4, 5.0, 8.6), (-2.0, 2.2, 3.6), 20),
        "west wing": ((-16.6, 5.0, 6.4), (-3.0, 1.8, 3.6), 20), "broken wing": ((16.0, -2.4, 1.6), (4.0, 1.4, 5.0), 20), "north bank": ((13.0, 2.4, -9.6), (1.0, 1.8, -6.0), 20), "tail": ((-7.8, 2.0, 19.6), (.6, 3.2, 14.0), 20), "engine": ((-4.4, 1.62, -1.6), (-6.0, 1.0, 2.4), 28),
        "shelter from outside": ((20.8, 2.0, 9.4), (18.6, 1.3, 14.0), 20), "out of the passage": ((-3.6, 2.4, -9.2), (-7.0, 1.2, -13.4), 20), "gorge east": ((12.0, -2.5, 1.0), (3.0, -.4, 3.4), 20), "under the plane": ((.2, -2.6, -3.0), (2.6, -1.0, 5.0), 18), "gorge west": ((-3.6, -2.4, -3.4), (2.4, -1.0, -10.4), 18), "behind the waterfall": ((17.6, -2.6, 3.6), (22.0, -2.8, 3.8), 20)},
    "lido": {
        "pool": ((-10.6, 2.6, 8.8), (2.4, .6, -6.0), 18), "from the tower": ((0, 5.05, -5.4), (.4, -2.6, 2.6), 17), "deep end": ((7.6, -1.4, 1.2), (-3.4, -2.2, -5.6), 18), "mint side": ((-4.6, 1.7, 8.0), (-13.0, 1.7, -7.0), 20), "coral side": ((4.6, 1.7, 8.2), (13.0, 2.3, -6.0), 20),
        "beach": ((-16.4, 1.75, 16.0), (8.0, .8, 11.0), 20), "jetty": ((.6, 1.9, 21.2), (-2.0, 2.4, 0), 20), "lookout": ((4.2, 1.7, 10.2), (13.0, 1.4, 17.0), 20), "sea": ((10.4, 3.5, 13.0), (-4.0, 0, 26.0), 18),
        "hall": ((2.0, 1.7, -10.6), (-1.6, 1.3, -16.6), 18), "showers": ((-4.8, 1.7, -10.7), (-10.4, 1.1, -16.4), 18), "lockers": ((11.4, 1.7, -10.7), (5.4, 1.1, -16.2), 18), "cabins": ((-15.0, 1.7, 8.0), (-17.8, 1.2, -6.0), 18),
        "cafe": ((14.2, 1.7, -6.4), (18.2, 1.1, 1.0), 18), "parlour": ((14.2, 1.7, 7.4), (19.2, 1.2, 3.4), 18), "lounge": ((3.4, 5.1, -10.7), (-2.4, 4.3, -16.4), 18), "ballroom": ((14.2, 5.1, 1.2), (18.8, 4.6, -6.6), 18),
        "pumps": ((-4.8, -1.35, -8.7), (3.0, -2.0, -15.4), 18), "laundry": ((-14.9, -1.35, 3.4), (-19.4, -2.1, -4.8), 18), "ice cellar": ((18.9, -1.35, -5.4), (14.8, -2.1, 2.4), 18), "pipes": ((5.9, -1.35, -11.3), (17.0, -1.7, -11.6), 20),
        "west deck": ((-14.6, 5.1, 8.4), (-18.6, 4.4, -6.0), 20), "tea terrace": ((19.2, 5.1, 7.4), (-2.0, 2.0, -2.0), 20), "balcony": ((12.6, 5.1, 3.6), (4.0, 4.4, -12.0), 20), "roofs": ((-15.0, 5.1, -10.6), (2.0, 5.6, -13.0), 20), "garden": ((12.8, 1.7, -8.2), (18.0, 1.8, -16.0), 20), "towel yard": ((-12.8, 1.7, -8.8), (-19.0, 1.3, -15.6), 20),
        "above": ((22, 32, 36), (0, 0, 1), 30)}}
DIM = {"village": {"taproom": 2.3, "cellar": 2.4, "loft": 1.4, "wash": 1.8, "bakehouse": 2.6, "potter": .5},  # How much longer the picture is lit, where it is dark.
       "workshop": {"hall": 1.8, "clock": 1.8, "castle": 1.8, "pit": 2, "roof": 1.6, "slide": 1.8, "gallery": 1.8, "window": 1, "kites": 2, "theatre": 2, "clockroom": 2.4, "beds": 2, "inventor": 2, "trains": 2,
                    "paint": 2.2, "sewing": 2.2, "brushes": 2.4, "behind": 2.6, "office": 2.4, "library": 2.4, "shop": 2.2, "engine": 2.8, "store": 2.8, "boiler": 2.6, "packing": 2.8},
       "harbor": {"stalls": 1.4, "tavern": 2.0, "kitchen": 2.2, "rum": 2.6, "tunnel": 2.6, "ice": 2.4, "under": .8, "sands": .5, "hold": 2.4, "cabin": 2.0, "bunks": 2.2, "best": 2.2, "loft": 1.9, "shed": 1.6, "slip": .6,
                  "office": 1.8, "smoke": 2.0, "bait": 1.6},
       "kitchen": {"room": 0.2, "east": 0.2, "floor": 0.4, "south": 0.6, "worktop": .8, "window": .7, "sink": .8, "fridge": 0.6, "fridge front": 0.2, "shelf in the fridge": 0.6, "freezer": 0.6, "door": 0.4, "cooker": 0.4, "oven": 0.8, "hotplates": 0.0,
                   "under the sink": 1.2, "pans": 1.2, "behind": 1.4, "hollow wall": 1.4, "nest": 1.2, "back stairs": 1.4, "larder": 1.0, "middle shelf": 1.0, "top shelf": 1.0, "table": 0.4, "long shelf": 0.4, "table front": 0.4, "calendar": 0.2, "board": 0.2, "tunnel": 0.4, "slippers": 0.4},
       "gulch": {"saloon": 2.0, "bank": 2.0, "sheriff": 2.0, "in the mine": 2.8, "tunnel": 2.8, "saloon cellar": 2.6, "hotel room": 1.8, "general store": 2.0, "barn": 1.8, "barber": 1.8, "undertaker": 2.0, "grocer": 2.0, "assay": 2.0, "dark house": 2.4, "lobby": 2.0, "loft": 2.0, "stable loft": 2.0, "in the stable": 1.8, "upstairs": 1.8},
       "baths": {"warm pool": 1.4, "blue showers": 1.8, "red showers": 1.8, "club room": 2.0, "boats": 2.0, "sauna": 2.0, "tickets": 2.0, "passage": 2.0, "kiosk": 2.0, "boilers": 2.4, "portholes": 2.0, "corridor": 2.4, "laundry": 2.4, "trophies": 1.8, "office": 1.8},
       "layover": {"ice cave": .8, "passage": 2.0, "grotto": 2.2, "shelter": 1.0, "cabin": 1.6, "torn side": 1.0, "cockpit": 1.4, "lounge": 1.8, "galley": 1.8, "hold bar": 2.4, "luggage": 2.0, "tunnel": 1.6, "station cellar": 2.2, "station room": 2.0, "back room": 2.0, "loft": 1.8},
       "lido": {"pool": 0, "hall": 1.6, "showers": 1.8, "lockers": 1.8, "cabins": 1.8, "cafe": 1.7, "parlour": 1.7, "lounge": 1.4, "ballroom": 1.7, "pumps": 2.4, "laundry": 2.4, "ice cellar": 2.2, "pipes": 2.4}}

SKIES = {"gulch": ([(0, "#ffc79a", 1.25), (.9, "#4668b0", 1), (.07, "#fbb39a", 1.15), (.18, "#e79aa8", 1.05), (.42, "#8f8fcb", 1)], "#ffc9c0")}  # The old town stood under a pink evening.


def turned(p):
    return p[0], -p[2], p[1]


def from_the_front(m):
    """The game draws surfaces from the front only, so whatever faces the wrong way must be missing here too."""
    t = m.node_tree
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    surface = out.inputs["Surface"].links[0].from_socket
    mix, clear, side = (t.nodes.new("ShaderNode" + n) for n in ("MixShader", "BsdfTransparent", "NewGeometry"))
    t.links.new(side.outputs["Backfacing"], mix.inputs[0])
    t.links.new(surface, mix.inputs[1])
    t.links.new(clear.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs["Surface"])


def water(s, w):
    lo, hi = (w["lo"], w["hi"]) if isinstance(w, dict) else w[:2]
    me = bpy.data.meshes.new("water")
    y = hi[1]
    me.from_pydata([turned(p) for p in ((lo[0], y, lo[2]), (lo[0], y, hi[2]), (hi[0], y, hi[2]), (hi[0], y, lo[2]))], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new("water")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value, b.inputs["Alpha"].default_value = (.05, .42, .50, 1), .06, .55
    me.materials.append(m)
    s.collection.objects.link(bpy.data.objects.new("water", me))


def main(name, model, out, wanted):
    layout = importlib.import_module(name).build()
    s = build.reset()
    bpy.ops.import_scene.gltf(filepath=model)
    for m in bpy.data.materials:
        if m.use_nodes and m.name not in ("foliage", "Grass", "clear", "fall", "net"):
            from_the_front(m)
    # Props stand where a round could put them.
    folder = os.path.join(ROOT, "content", "props", name)
    q = random.Random(4)
    props = json.load(open(os.path.join(folder, "props.json")))["props"]
    places = {}
    for spot in layout.spots if not os.environ.get("BARE") else ():
        fits = [p for p in props if p["tier"] in spot["tiers"]]
        p = q.choice(fits)
        x, y, z = spot["at"]
        places.setdefault(p["id"], []).append((*turned((x, y - .35, z)), -spot["yaw"] + q.uniform(-20, 20)))
        if min(spot["tiers"]) < 3 and q.random() < .8:
            a, t = q.uniform(0, 6.28), q.choice([p for p in props if p["tier"] == 3])
            places.setdefault(t["id"], []).append((*turned((x + 1.0 * math.cos(a), y - .35, z + 1.0 * math.sin(a))), q.uniform(0, 360)))
    if not os.environ.get("BARE"):
        for slug, where in places.items():
            setting.load_prop(os.path.join(folder, slug + ".glb"), where)
    setting.light(s, azimuth=180 - layout.sun_heading, clouds=(.35, .2, 0), tones=SKIES.get(name))
    for l in layout.lamps:
        data = bpy.data.lights.new("lamp", "POINT")
        data.energy, data.shadow_soft_size = 26 * (l["strength"] if l["strength"] < 30 else l["strength"] * .15) * (l["radius"] / 5) ** 2, .06
        data.color = [((int(l["colour"][i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4 for i in (1, 3, 5)]
        ob = bpy.data.objects.new("lamp", data)
        ob.location = turned(l["at"])
        ob.visible_shadow = True
        s.collection.objects.link(ob)
    for w in layout.waters:  # The game draws the water that one can swim in. This only stands in for it.
        water(s, w)
    for o in bpy.data.objects:  # Lamp glass must not hold its own light in.
        if o.type == "MESH" and any(m and m.name.split(".")[0] in ("glow", "flame", "ember", "clear") for m in o.data.materials):
            o.visible_shadow = False
    if name in DIM and name != "village":  # Indoors the game brightens the picture, as eyes do. An even light in every corner stands in for that.
        s.cycles.use_fast_gi, s.cycles.fast_gi_method, s.cycles.ao_bounces_render = True, "ADD", 2
        s.world.light_settings.ao_factor, s.world.light_settings.distance = .10, 2.5
    scale, spp = float(os.environ.get("SCALE", 1)), int(os.environ.get("SPP", 48))
    os.makedirs(out, exist_ok=True)
    for view in wanted or VIEWS[name]:
        eye, at, lens = VIEWS[name][view]
        dim = DIM.get(name, {}).get(view, 0)
        setting.picture(s, "/tmp/preview.png" if not os.environ.get("TAG") else f"/tmp/preview{os.environ['TAG']}.png", turned(eye), turned(at), lens, (int(1600 * scale), int(900 * scale)), spp, .75 + dim)
        finish(s.render.filepath, os.path.join(out, view + ".webp"))
        print("view", view, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
