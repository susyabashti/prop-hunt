"""The weapons, each modelled at real size from photographs of the real thing."""
from roster.ak47 import ak47
from roster.deagle import deagle
from roster.glock18 import glock18
from roster.karambit import karambit
from roster.m4a1s import m4a1s
from roster.mallet import mallet
from roster.mp5 import mp5
from roster.r870 import r870
from roster.radian import radian

WEAPONS = {"mp5": mp5, "m4a1-s": m4a1s, "ak-47": ak47, "remington-870": r870, "desert-eagle": deagle, "glock-18": glock18, "karambit": karambit, "mallet": mallet, "radian-model-1": radian}
