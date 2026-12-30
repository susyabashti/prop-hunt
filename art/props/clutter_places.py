"""Lay the small loose things out on the maps: python art/props/clutter_places.py [--root CHECKOUT] [map ...]

Writes content/maps/<map>/clutter.json. GROUPS says what lies where and why. The exact place of each thing
is chosen at random around that point, always the same way, among the places that keep the rules:

- it rests on a solid of map.json, flat and with its whole foot on it, and touches nothing else
- 60 cm from every place where an object of the round can stand, so that clutter never points at a Prop
- 1 m from where players start, and clear of doorways

With --check it writes nothing and reports things in the existing files that break a rule.
"""
import argparse
import importlib
import json
import math
import os
import random
import struct
import sys

import numpy as np
from scipy.spatial import ConvexHull

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "../.."))
SPOT, START, LEVEL, MOST = .60, 1.0, 1.2, 200
STANDS = {"clay-cup": .45, "tin-mug": .5, "cork": .25}   # How often it stands. Otherwise it lies on its side.

# x, height, z, how far apart, what. "apple*3" is three apples and "gold-coin^4" is one stack of four coins.
# Rugs, tablecloths and the paving around the fountain are drawn up to 12 mm above their solid, so nothing flat
# goes there: it would be buried.
GROUPS = {
    "village": [
        # the square: fruit rolls off the stalls, leaves fall from the olive tree, coins miss the fountain
        (-4.2, 0, -5.1, .8, "apple*3 lemon*1"), (-3.7, .88, -6.2, .5, "apple*2"), (6.9, 0, -4.5, .8, "lemon*3 apple*1"),
        (-5.6, 0, -.6, .7, "clay-cup*1 lemon*2"), (3.6, 0, 6.5, .7, "apple*2 gold-leaf*1"), (8.7, 0, 5.6, .9, "gold-leaf*3 pebble*1"),
        (5.4, 0, 3.8, .8, "gold-leaf*3"), (6.3, 0, -2.0, .6, "gold-coin*3 pebble*1"), (-3.0, 0, 3.0, .7, "pebble*2 gold-coin*1"),
        # the tavern and its terrace
        (-12.0, 0, 7.2, 1.0, "vine-leaf*4"), (-14.6, 0, 9.6, .9, "vine-leaf*3 cork*1"), (-13.3, .80, 8.4, .7, "clay-cup*2"),
        (-12.5, .82, 2.4, .7, "clay-cup*2 cork*1"), (-16.5, .82, 2.0, .8, "cork*1"), (-15.5, 1.05, -.9, 1.2, "gold-coin^3"), (-14.9, 0, 1.0, .9, "cork*2"),
        (-14.6, .88, -4.8, .9, "lemon*2"), (-12.4, 0, -4.3, .8, "apple*2 lemon*1"),
        # the yards and the lanes behind
        (-17.0, 0, -12.6, 1.1, "wood-shaving*4"), (-7.0, 0, -16.8, 1.3, "gold-leaf*2 pebble*2"), (2.4, 0, -17.0, 1.2, "vine-leaf*2 pebble*1"),
        (-6.4, 0, -12.4, .9, "apple*2 gold-leaf*1"), (-3.6, 0, -13.0, .8, "gold-coin*2"), (6.0, .88, -12.1, .9, "gold-coin*2"),
        (19.2, 0, -16.2, .9, "wood-shaving*2 gold-leaf*1"), (15.4, 0, 7.4, 1.0, "clay-cup*2 pebble*2"),
        # the lower lane and the cellar
        (-4.6, -3, 13.6, 1.1, "pebble*3"), (8.9, -3, 15.4, 1.0, "vine-leaf*3"), (-12.6, -3, 15.4, 1.0, "gull-feather*1 pebble*1"),
        (17.0, -3, 16.0, 1.0, "pebble*2 gull-feather*1"), (-15.8, -3, .4, 1.0, "cork*3"), (7.5, -3, 7.7, .9, "pebble*2"),
        # upstairs
        (-5.4, 3.4, -12.8, 1.0, "vine-leaf*2"), (5.6, 3.4, -12.6, .9, "vine-leaf*3"), (16.4, 3.4, -2.6, 1.0, "gull-feather*2"),
        (-15.0, 3.4, -5.0, 1.0, "gull-feather*1 clay-cup*1"),
    ],
    "workshop": [
        # the great hall: a castle siege in toy blocks, and work left on the benches
        (-1.4, 0, 4.2, .7, "toy-block*3 toy-block^2"), (1.5, 0, 6.3, .6, "toy-block*2 marble*1"), (3.7, 0, 5.0, .8, "toy-block*3"),
        (5.4, 0, 12.2, .8, "marble*3"), (-4.7, .92, -.6, 1.1, "small-cog*2 pencil*1"), (-3.6, 0, -.4, .7, "wood-shaving*2 small-cog*1"),
        (4.2, .92, .2, .9, "wood-shaving*2 pencil*1"), (3.1, 0, .8, .7, "wood-shaving*2"), (2.2, .60, 12.0, .8, "marble*2 button*1"),
        (-3.2, 0, -11.1, .8, "small-cog*3"),
        # paint, cloth and paper
        (-11.4, 0, -6.2, .9, "pencil*2 marble*1"), (-18.1, .92, -5.9, 1.2, "pencil*1"), (-14.4, 0, -10.6, .9, "pencil*1 wood-shaving*1"),
        (-11.2, 0, 6.0, .8, "button*3"), (-13.4, .86, 6.8, 1.0, "button*2 button^3 pencil*1"), (-14.6, 0, 8.5, .8, "button*2"),
        (14.8, .92, -8.4, .9, "pencil*2"), (15.2, 0, -10.2, .7, "pencil*1 wood-shaving*1"), (12.8, .80, .8, .7, "toy-block*1 marble*1"),
        (12.8, 0, -5.0, .9, "marble*2 pencil*1"),
        # the shop
        (12.2, 0, 8.6, .9, "toy-block*2 marble*2"), (11.9, .95, 7.0, 1.0, "button*1 marble*1"), (16.4, 0, 12.2, .8, "toy-block^2 toy-block*1"),
        # below: the works and the packing room
        (1.2, -3.2, 1.2, .9, "small-cog*3"), (-.7, -2.28, 2.5, 1.1, "small-cog*2 pencil*1"), (-4.2, -3.2, -6.8, .9, "small-cog*2"),
        (-11.0, -3.2, -1.7, .9, "button*2 small-cog*1"), (13.0, -3.2, 5.4, 1.0, "wood-shaving*3 toy-block*1"), (12.8, -2.3, 3.6, 1.0, "toy-block*2"),
        # above: kites, puppets, a flying machine and the railway
        (-6.8, 3.4, -3.0, .8, "marble*1"), (-18.1, 4.3, -9.1, 1.0, "wood-shaving*1 pencil*1"), (-12.0, 3.4, -11.8, .9, "wood-shaving*2"),
        (-12.2, 3.4, 8.0, .9, "button*3"), (13.6, 4.32, -1.9, .9, "small-cog*2 apple*1"), (13.4, 3.4, -3.6, .9, "small-cog*1 wood-shaving*2"),
        (13.2, 3.4, 9.1, .9, "toy-block*2 marble*1"),
    ],
    "harbor": [
        # the sands at low tide
        (-2.4, -3, 2.2, 1.0, "seashell*3 pebble*2"), (3.4, -3, 2.6, 1.0, "seashell*2"), (13.4, -3, 9.8, 1.0, "seashell*2 pebble*2"),
        (-14.6, -3, 5.2, 1.0, "seashell*2 gull-feather*1"), (-5.0, -3, 11.8, .9, "pebble*2 seashell*1"),
        # the quay, the piers and the lanes
        (.4, 0, 1.0, 1.0, "gull-feather*2"), (-5.4, 0, .4, .8, "cork*2 tin-mug*1"), (9.6, 0, .8, 1.0, "gull-feather*1 seashell*1"),
        (1.6, 0, -5.4, .9, "cork*2 gull-feather*1"), (-11.8, 0, 7.0, .9, "gull-feather*1 seashell*1"), (-4.0, 0, 13.6, .9, "gull-feather*1 cork*1"),
        (11.8, 0, 6.8, .9, "seashell*1 gull-feather*1"), (-8.0, 0, -11.4, 1.0, "pebble*2 cork*1"), (10.4, 0, -11.6, 1.0, "gull-feather*1 pebble*2"),
        # the tavern: empty mugs, corks and lost money
        (-5.4, .80, -2.6, .6, "tin-mug*2"), (-10.6, 0, -4.4, .7, "tin-mug*1 cork*1"), (-6.9, 1.05, -4.4, 1.4, "tin-mug*2 gold-coin^3"),
        (-8.0, 0, -1.9, .8, "cork*2 tin-mug*1"), (-4.2, 0, -5.4, .8, "gold-coin*3"), (-10.0, 0, -7.6, .8, "lemon*2 apple*1"),
        (-20.2, .95, -5.9, .9, "gold-coin*1 gold-coin^4 pencil*1"),
        # the fish market and the boat shed
        (7.5, 0, -4.7, .8, "lemon*2 seashell*1"), (5.8, .85, -3.4, .6, "lemon*2"), (15.0, 0, -6.2, .9, "wood-shaving*3"),
        (20.6, .92, -8.5, .7, "wood-shaving*1 pencil*1"), (7.2, .90, 14.7, .7, "cork*2"),
        # the ship: a trail of gold leads to the captain
        (-2.6, -2.4, 7.8, .9, "gold-coin*4"), (2.0, -2.4, 6.2, .9, "cork*1 tin-mug*1"), (3.6, 1, 6.2, .9, "cork*1 tin-mug*1"),
        (1.0, 1, 7.8, .8, "gold-coin*2"), (-4.5, 1.85, 8.6, .8, "gold-coin^5 gold-coin*2"), (-3.1, 1, 5.2, .5, "gold-coin*2"),
        # the cellars
        (-8.0, -3, -3.0, 1.0, "cork*3 tin-mug*1"), (.4, -3, -4.7, 1.5, "gold-coin*4"),
        # upstairs
        (-9.0, 3.4, -.1, .9, "gull-feather*2"), (8.4, 3.4, -5.8, 1.0, "cork*2"), (-18.4, 3.4, -3.6, .9, "gull-feather*2"),
        (-10.4, 3.4, -7.2, .8, "tin-mug*1 cork*1"),
    ],
    "baths": [
        # the decks: what the sea and the swimmers bring in
        (-10.6, 0, -1.6, .9, "seashell*2 pebble*2"), (-10.8, 0, 5.4, .9, "seashell*1 button*2"), (-4.6, 0, 5.8, 1.0, "gold-coin*2 seashell*2"), (4.4, 0, 9.2, 1.0, "apple*3 cork*1"),
        (10.8, 0, -6.4, .9, "seashell*3"), (10.6, 0, 4.6, .9, "gold-coin*2 pebble*1"), (5.6, 0, -5.0, 1.0, "lemon*2 gull-feather*1"), (-3.2, 0, -8.4, .8, "button*2 seashell*1"),
        # the bottom of the pool, for whoever dives: coins thrown in for luck
        (-6.8, -3, -4.6, 1.2, "gold-coin*4"), (-4.6, -3, .2, 1.0, "gold-coin*3 marble*2"), (-7.6, -3, -.6, .8, "gold-coin^3 seashell*1"), (5.6, -1.4, 4.4, 1.2, "gold-coin*3 marble*1"), (4.0, -1.4, -.4, 1.0, "gold-coin*2 seashell*1"),
        # bathrooms and the sauna
        (-15.6, 0, -9.4, 1.0, "button*3"), (-19.2, 0, -9.0, 1.0, "button*1 seashell*2"), (16.8, 0, -1.4, 1.0, "button*3 gold-coin*1"), (20.2, 0, -5.4, .9, "marble*3"), (14.8, 0, -12.0, .8, "wood-shaving*2"), (18.4, 0, -10.0, .8, "tin-mug*1 cork*1"),
        # the club room, the boats and the ticket hall
        (-14.6, 0, 3.2, 1.0, "cork*3"), (-18.6, 0, 3.0, 1.0, "gold-coin*2 cork*1"), (-16.2, 0, 13.0, 1.0, "wood-shaving*4"), (-19.4, 0, 9.0, 1.0, "cork*2 pebble*2"), (14.6, 0, 12.8, 1.0, "gold-coin*3"), (18.8, 0, 15.0, 1.0, "gold-coin*1 pencil*1"),
        # the kiosk, the store and the long passage
        (5.6, 0, 12.8, .7, "apple*2 lemon*1"), (1.2, 0, 13.0, .7, "apple*1 pencil*1"), (-7.4, 0, 12.8, .8, "cork*3"), (-4.4, 0, 15.8, 1.0, "seashell*2 button*1"), (8.6, 0, 15.8, 1.0, "gold-coin*2 pebble*1"),
        # below
        (-15.4, -3, 2.4, 1.0, "pebble*3"), (-19.4, -3, -2.6, 1.0, "small-cog*2"), (2.0, -3, 8.4, 1.0, "marble*2 seashell*1"), (-4.4, -3, 5.4, .9, "seashell*2"), (15.4, -3, 2.6, 1.0, "button*4"), (19.2, -3, -1.6, 1.0, "button*2"),
        # upstairs and on the roofs
        (-15.4, 3.4, 2.6, 1.0, "gold-coin*2"), (15.6, 3.4, 12.4, 1.0, "pencil*3"), (-15.2, 3.4, -12.0, 1.1, "gull-feather*2 seashell*1"), (2.6, 3.4, -12.6, 1.1, "gull-feather*1 seashell*2"), (17.8, 3.4, -8.6, 1.1, "gull-feather*2"),
        (15.0, 3.4, .4, 1.0, "lemon*2 tin-mug*1"), (-16.4, 3.4, 10.6, 1.1, "gull-feather*2"), (4.8, 3.4, 12.6, 1.0, "apple*1 button*2"), (-6.6, 3.4, 12.6, 1.0, "gull-feather*1 pebble*2"),
    ],
    "gulch": [
        # the street: the grocer's apples, the farrier's pebbles, wind-blown leaves
        (6.0, 0, 12.0, 1.2, "apple*4"), (12.0, 0, 11.6, 1.2, "apple*2 lemon*3"), (0, 0, 6.6, 1.3, "pebble*4"), (17.4, 0, 8.6, 1.3, "pebble*3 gold-leaf*2"),
        (-14.4, 0, 6.4, 1.0, "gold-leaf*2 pebble*2"), (-13.4, 0, -2.2, 1.1, "gold-coin*2 pebble*2"), (-12.6, 0, -9.0, 1.1, "gold-leaf*3"),
        # the saloon: mugs, corks and lost money
        (-20.6, .2, .4, 1.2, "tin-mug*2 cork*3"), (-18.4, .2, -2.8, 1.0, "gold-coin*4"), (-18.0, .2, 3.2, 1.0, "tin-mug*1 gold-coin*2"), (-20.0, 3.4, -.4, 1.2, "tin-mug*1 cork*2"),
        # the barber, the undertaker and the sheriff
        (-20.0, .2, -7.4, 1.2, "button*3"), (-19.6, .2, -15.6, 1.2, "wood-shaving*6 pencil*1"), (-20.0, 3.4, -15.8, 1.2, "button*2"), (-19.4, .2, 12.0, 1.1, "tin-mug*1 pencil*1"),
        (-18.6, 0, -20.6, 1.3, "gold-leaf*4 vine-leaf*2"),
        # the bank, the assay office and the shops: somebody was in a hurry
        (-7.0, .2, 17.4, 1.2, "gold-coin*6 gold-coin^3"), (.6, .2, 17.0, 1.2, "pebble*3 gold-coin*2 pencil*1"), (12.0, .2, 18.4, 1.4, "apple*3 lemon*2 button*1"), (17.4, .2, -.6, 1.0, "button*3 pencil*2"),
        (12.4, 3.4, 17.8, 1.4, "apple*2 wood-shaving*2"), (1.0, 3.4, 17.6, 1.2, "tin-mug*1 pebble*2"),
        # the stable, the barn, the dark house and the hotel
        (-1.0, 0, -1.6, 1.4, "apple*3 wood-shaving*2"), (-1.0, 3.4, -1.6, 1.4, "apple*2"), (-1.4, 0, -18.0, 1.4, "wood-shaving*3 pebble*2"), (-2.6, .2, -10.4, 1.1, "marble*3 button*2"), (-2.6, 3.4, -10.6, 1.1, "toy-block*3 marble*1"),
        (9.0, .2, -1.4, 1.2, "gold-coin*2 button*1"), (9.0, 3.4, -.6, 1.2, "pencil*1 button*2"),
        # the yard and the rock
        (12.0, 0, -9.4, 1.4, "pebble*4 wood-shaving*2"), (21.6, 0, -4.0, 1.2, "pebble*3"), (4.6, 0, -17.0, 1.0, "gold-leaf*2 pebble*2"),
        # the cellars, the tunnel and the mine: what the miners dropped
        (-20.0, -3, 2.0, 1.2, "cork*4 tin-mug*1"), (-18.0, -3, 13.6, 1.4, "gold-coin*2 pebble*2"), (-8.6, -3, 18.0, 1.2, "gold-coin*5 gold-coin^4"), (-2.0, -3, 9.6, 1.2, "pebble*3"),
        (9.4, -3, -1.6, 1.2, "cork*2 lemon*1"), (14.0, -3, -16.6, 1.6, "pebble*5 tin-mug*1"), (17.8, -3, -18.0, 1.2, "pebble*3 gold-coin*1"),
    ],
    "layover": [
        # the cabin and the lounge: what rolled out of pockets on the way down
        (.7, 1.2, -5.0, 1.0, "button*2 pencil*1"), (0, 1.2, -9.2, .9, "tin-mug*1 gold-coin*2"), (.6, 1.2, .8, 1.0, "marble*3 pencil*1"), (0, 1.2, 7.6, 1.0, "gold-coin*2 button*2"), (0, 1.2, 13.0, 1.1, "tin-mug*2 toy-block*2"),
        # the bar and the luggage below
        (0, -1.5, 8.6, 1.1, "cork*5 clay-cup*2"), (.4, -1.5, 6.6, .9, "cork*2 gold-coin*2"), (0, -1.5, -6.4, 1.2, "button*3 marble*2 pencil*1"), (.2, -1.5, -.6, .9, "toy-block*2 button*1"),
        # the station: pencils everywhere, and tea
        (-17.0, .2, 11.2, 1.1, "pencil*3 tin-mug*1"), (-19.0, .2, 15.8, 1.0, "tin-mug*2 lemon*1"), (-15.0, .2, 14.8, 1.0, "wood-shaving*4 pencil*1"), (-21.4, 3.4, 13.4, 1.1, "button*3 tin-mug*1"), (-15.6, 3.4, 10.4, 1.0, "pencil*3 gold-coin*1"),
        (-16.2, -2.8, 14.2, 1.3, "apple*3 pebble*4"), (-20.8, -2.8, 14.4, 1.2, "pebble*5 wood-shaving*2"),
    ],
    "lido": [
        # the terrace: what falls out of beach bags
        (-11.0, 0, -1.6, 1.4, "seashell*3 gold-coin*1"), (-11.2, 0, 1.0, 1.2, "lemon*2 button*2"), (11.4, 0, -2.4, 1.2, "gold-coin*2 tin-mug*1"), (0, 0, 8.6, 1.5, "seashell*3 marble*2"), (10.8, 0, 9.0, 1.3, "lemon*2 cork*2"), (0, 0, -8.2, 1.3, "gold-coin*2 button*1"),
        # the dry pool, where everything lost in the water turns up
        (-4.6, -3, -3.2, 1.4, "gold-coin*3 button*2 gull-feather*1"), (4.8, -3, -3.4, 1.4, "seashell*2 marble*3 gold-coin*2"), (-5.2, -1.4, 3.6, 1.2, "toy-block*2 gold-coin*2"), (4.4, -1.4, 3.6, 1.3, "seashell*2 button*1"),
        # the sand
        (-10.0, 0, 12.6, 1.5, "seashell*5 pebble*3"), (-3.4, 0, 12.8, 1.5, "seashell*4 gull-feather*2"), (6.4, 0, 12.6, 1.4, "seashell*4 pebble*2"), (16.8, 0, 12.6, 1.4, "seashell*4 gull-feather*1 pebble*2"),
        # indoors
        (-8.4, 0, -11.4, 1.1, "button*2 marble*1"), (9.6, 0, -11.5, 1.1, "button*2 gold-coin*2"), (-15.6, 0, -1.2, 1.2, "button*3 gold-coin*1"), (15.6, 0, -4.4, 1.2, "lemon*2 clay-cup*1"), (15.0, 0, 6.4, 1.0, "lemon*1 tin-mug*1"),
        # the roofs, the lounge and the ballroom
        (-16.6, 3.4, 4.0, 1.4, "seashell*2 gull-feather*2"), (16.4, 3.4, 5.6, 1.3, "clay-cup*2 lemon*1"), (.4, 3.4, -11.2, 1.0, "cork*2 button*1"), (15.6, 3.4, -.8, 1.3, "cork*3 button*2"),
        # below
        (0, -3, -11.8, 1.4, "small-cog*4 pencil*1"), (-16.8, -3, 2.6, 1.3, "button*5"), (10.6, -3, -11.5, 1.0, "pebble*2 small-cog*1"), (16.8, -3, -2.2, 1.3, "lemon*2 cork*1"), (17.6, 0, -9.8, 1.2, "seashell*1 pebble*3"),
    ],
}


# ---------------------------------------------------------------- rotations and shapes


def quat(axis, degrees):
    h = math.radians(degrees) / 2
    return np.array([*(np.array(axis) * math.sin(h)), math.cos(h)])


def times(a, b):
    av, bv = a[:3], b[:3]
    return np.array([*(a[3] * bv + b[3] * av + np.cross(av, bv)), a[3] * b[3] - av @ bv])


def matrix(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def corners(path):
    """Every vertex of a model, as the game places it."""
    raw = open(path, "rb").read()
    n = struct.unpack_from("<I", raw, 12)[0]
    doc, data = json.loads(raw[20:20 + n]), raw[28 + n:]
    out = []
    for node in doc["nodes"]:
        assert not {"rotation", "scale", "matrix"} & set(node), path
        for p in doc["meshes"][node["mesh"]]["primitives"]:
            a = doc["accessors"][p["attributes"]["POSITION"]]
            v = doc["bufferViews"][a["bufferView"]]
            at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
            out.append(np.frombuffer(data, "<f4", a["count"] * 3, at).reshape(-1, 3) + node.get("translation", [0, 0, 0]))
    return np.concatenate(out)


class Solids:
    """The solids of a map, asked many points at a time."""

    def __init__(self, solids):
        self.all = [(s, np.array(s["at"]), np.array(s["size"]), matrix(s.get("turn", [0, 0, 0, 1]))) for s in solids]
        self.reach = np.array([[*(at + r @ [0, z[1] / 2, 0]), np.linalg.norm(z) / 2] for _, at, z, r in self.all])

    def near(self, p, r):
        d = np.linalg.norm(self.reach[:, :3] - p, axis=1) - self.reach[:, 3]
        return [self.all[i] for i in np.nonzero(d < r)[0]]

    @staticmethod
    def inside(near, points):
        """Which points are in a solid. A capsule counts as its cylinder."""
        out = np.zeros(len(points), bool)
        for s, at, size, r in near:
            q = (points - at) @ r
            tall = (q[:, 1] > 0) & (q[:, 1] < size[1])
            if s["shape"] == "box":
                out |= tall & (abs(q[:, 0]) < size[0] / 2) & (abs(q[:, 2]) < size[2] / 2)
            elif s["shape"] == "hull":
                if "sides" not in s:
                    s["sides"] = ConvexHull(np.array(s["corners"].split(), float).reshape(-1, 3), qhull_options="QJ").equations
                out |= (q @ s["sides"][:, :3].T + s["sides"][:, 3]).max(1) < 0
            else:
                out |= tall & ((q[:, 0] / size[0] * 2) ** 2 + (q[:, 2] / size[2] * 2) ** 2 < 1)
        return out


class Place:
    def __init__(self, root, name, kinds, folder):
        with open(os.path.join(root, "content/maps", name, "map.json")) as f:
            self.map = json.load(f)
        self.solids = Solids(self.map["solids"])
        self.wet = [s for s in self.solids.all if s[0]["material"] == "water"]
        self.kinds = kinds
        self.shape = {k: corners(os.path.join(folder, d["model"])) for k, d in kinds.items()}
        self.spots = np.array([s["at"] for s in self.map["spots"]])
        self.starts = np.array([s["at"] for side in self.map["spawns"].values() for s in side])
        if os.path.join(root, "art/maps") not in sys.path:
            sys.path.insert(0, os.path.join(root, "art/maps"))
        self.doors = [o for o in importlib.import_module(name).build().openings if o["kind"] != "window"]

    def problem(self, points, foot, floor):
        """Why a thing with these corners may not lie here, or None. `foot` are the corners that touch."""
        c = (points.min(0) + points.max(0)) / 2
        r = max(np.hypot(*(points - c)[:, [0, 2]].T))
        for p, far, why in ((self.spots, SPOT + r, "a spot"), (self.starts, START + r, "a start")):
            if (np.hypot(p[:, 0] - c[0], p[:, 2] - c[2])[abs(p[:, 1] - floor) < LEVEL] < far).any():
                return "too close to " + why
        for o in self.doors:
            along, across = (c[0], c[2]) if o["axis"] == "x" else (c[2], c[0])
            if abs(along - o["along"]) < o["width"] / 2 + .1 and abs(across - o["across"]) < o["thick"] / 2 + .7 \
                    and o["sill"] - .3 < floor < o["head"]:
                return "in a doorway"
        near = self.solids.near(c, .6)
        # Its foot, and a finger's width around it, has something flat right below
        mid = foot.mean(0)
        wide = mid + (foot - mid) * (1 + .02 / max(.01, np.hypot(*(foot - mid)[:, [0, 2]].T).max()))
        for d, want in ((-.004, True), (.004, False)):
            q = wide.copy()
            q[:, 1] = floor + d
            if (self.solids.inside(near, q) != want).any():
                return "not on a floor" if want else "inside something"
        big = c + (points - c) * (1 + .02 / r)
        big[:, 1] = np.maximum(points[:, 1], floor) + .004
        if self.solids.inside(near, big).any():
            return "inside something"
        if self.solids.inside(self.wet, points - [0, .02, 0]).any():
            return "in water"
        return None

    def lay(self, kind, q):
        """The corners of a thing turned by q and set down at height 0, and how high its origin then is."""
        p = self.shape[kind] @ matrix(q).T
        low = p[:, 1].min()
        return p - [0, low, 0], -low

    def fill(self, groups, rng):
        done, things = [], []
        for x, y, z, spread, what in groups:
            for word in what.split():
                kind, n, high = (word.split("^")[0], 1, int(word.split("^")[1])) if "^" in word else \
                    (word.split("*")[0], int(word.split("*")[1]), 1)
                for _ in range(n):
                    self.put(kind, high, (x, y, z), spread, rng, done, things)
        return things

    def put(self, kind, high, at, spread, rng, done, things):
        why = {}
        for attempt in range(400):
            q, plain = turned(kind, high, rng)
            points, up = self.lay(kind, q)
            a, r = rng.uniform(0, math.tau), spread * (1 + attempt / 300) * math.sqrt(rng.random())
            p = np.array([at[0] + math.cos(a) * r, at[1], at[2] + math.sin(a) * r])
            here = points + p
            foot = here[points[:, 1] < .004]
            size = np.hypot(*points[:, [0, 2]].T).max()
            if any(abs(b[1] - p[1]) < .3 and math.dist((p[0], p[2]), (b[0], b[2])) < size + s + .01 for b, s in done):
                fault = "on another thing"
            else:
                fault = self.problem(here, foot, at[1])
            if not fault:
                break
            why[fault] = why.get(fault, 0) + 1
        else:
            raise SystemExit(f"no room for {kind} at {at}: {why}")
        done.append((p, size))
        for i in range(high):
            one = dict(id=kind, at=[round(float(v), 4) for v in p + [0, up + i * points[:, 1].max(), 0]])
            if plain is None:
                one["turn"] = [round(float(v), 4) for v in q]
            else:
                one["yaw"] = (plain + rng.randint(-14, 14)) % 360 if i else plain
            things.append(one)


def turned(kind, high, rng):
    """How a thing happens to lie: a rotation, and its yaw if it simply stands."""
    yaw = rng.randrange(360)
    y = quat((0, 1, 0), yaw)
    if high > 1:
        return y, yaw
    if kind in STANDS and rng.random() > STANDS[kind]:
        handle = quat((0, 1, 0), rng.uniform(25, 155) if kind == "tin-mug" else rng.uniform(0, 360))
        return times(y, times(quat((1, 0, 0), 90), handle)), None
    if kind == "toy-block":
        return times(y, times(quat((1, 0, 0), 90 * rng.randrange(4)), quat((0, 0, 1), 90 * rng.randrange(4)))), None
    if kind == "marble":
        return times(y, quat((1, 0, 0), rng.uniform(0, 180))), None
    if kind == "apple" and rng.random() < .5:
        return times(y, quat((1, 0, 0), rng.uniform(50, 110))), None
    if kind in ("button", "seashell") and rng.random() < .3:
        return times(y, quat((1, 0, 0), 180)), None
    return y, yaw


def check(place, things):
    faults = []
    if len(things) > MOST:
        faults.append(f"{len(things)} things, and {MOST} is the most")
    for i, t in enumerate(things):
        q = np.array(t["turn"]) if "turn" in t else quat((0, 1, 0), t["yaw"])
        points = place.shape[t["id"]] @ matrix(q).T + t["at"]
        low = points[:, 1].min()
        below = [u for u in things[:i] if u["id"] == t["id"] and math.dist(u["at"][::2], t["at"][::2]) < .01 and 0 < t["at"][1] - u["at"][1] < .5]
        if below:                       # In a stack: only the lowest one is asked.
            continue
        fault = place.problem(points, points[points[:, 1] < low + .004], round(low, 2))
        if fault:
            faults.append(f"{t['id']} at {t['at']} is {fault}")
    return faults


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("maps", nargs="*")
    ap.add_argument("--root", default=ROOT, help="the checkout whose maps are used")
    ap.add_argument("--models", default=os.path.join(ROOT, "content/clutter"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    with open(os.path.join(a.models, "clutter.json")) as f:
        kinds = {k["id"]: k for k in json.load(f)["kinds"]}
    bad = 0
    for name in a.maps or GROUPS:
        place = Place(a.root, name, kinds, a.models)
        path = os.path.join(ROOT, "content/maps", name, "clutter.json")
        if a.check:
            with open(path) as f:
                things = json.load(f)["things"]
        else:
            things = place.fill(GROUPS[name], random.Random(name))
        faults = check(place, things)
        bad += len(faults)
        print(name, len(things), "things,", len({t["id"] for t in things}), "kinds", *faults, sep="\n  " if faults else " ")
        if not a.check and not faults:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write('{"format": 1, "things": [\n' + ",\n".join("  " + json.dumps(t) for t in things) + "\n]}\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
