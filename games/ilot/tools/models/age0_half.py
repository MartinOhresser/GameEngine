"""Age 0: the tools half put together, as seen while they are made: the head sits on its haft, the cord that
binds it is not there yet.

Each is the very model of the finished tool in hand, with its cord taken away (and the thong wound round its grip, which
looks like one): same seed, same place, so one is swapped for the other with the same numbers in model3d.InView.
*_vue_manche is the haft alone, before the head comes onto it.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

from age0_camp import (BOIS_DUR, BOIS_DUR_BOUT, BOUCHON_ROUGE, LIEGE, SILEX, canne_peche_vue, hachette_pierre_vue,
                       maillet_vue)
from age0_knap import PICK_SEED, SAW_SEED, seed_of
from age0_tools import SILEX_SCIE, SILEX_VIF, pioche_vue, scie_vue
from common import CORDE, CUIR, ECORCE, FER, VOILE, Model, T, kit

TAGS = ("age0", "outil", "vue_fps")
GESTURES = Path(__file__).resolve().parents[3] / "gestes3d" / "tools" / "make_models.py"


def unbound(model: Model, node: str, *without) -> Model:
    """model, without the parts of its node that are of one of the materials without."""
    names = {material.name for material in without}
    for child in model.root.children:
        if child.name == node:
            child.parts = [(mesh, material) for mesh, material in child.parts if material.name not in names]
    return model


@kit.model("hachette_pierre_vue_nue", ground=None, seed=seed_of("hachette_pierre_vue"), tags=TAGS)
def hachette_pierre_vue_nue(v):
    """The hatchet in hand, its head set on the haft and not yet bound: in the place of hachette_pierre_vue."""
    return unbound(hachette_pierre_vue(v), "outil", CORDE, CUIR)


@kit.model("pioche_vue_nue", ground=None, seed=PICK_SEED, tags=TAGS)
def pioche_vue_nue(v):
    """The pick in hand, its head not yet bound: in the place of pioche_vue."""
    return unbound(pioche_vue(v), "outil", CORDE, CUIR)


@kit.model("scie_vue_nue", ground=None, seed=SAW_SEED, tags=TAGS)
def scie_vue_nue(v):
    """The saw in hand, frame and blade together, no cord yet to hold them tight: in the place of scie_vue."""
    return unbound(scie_vue(v), "outil", CORDE, CUIR, ECORCE)      # (nor the stick that twists the cord)


@kit.model("maillet_vue_nue", ground=None, seed=seed_of("maillet_vue"), tags=TAGS)
def maillet_vue_nue(v):
    """The mallet in hand, its head not yet bound: in the place of maillet_vue."""
    return unbound(maillet_vue(v), "outil", CORDE, CUIR)


@kit.model("canne_peche_vue_nue", ground=None, seed=seed_of("canne_peche_vue"), tags=TAGS)
def canne_peche_vue_nue(v):
    """The rod in hand before its cords: no wrapped grip, no line, and so no float nor hook. In the place of
    canne_peche_vue."""
    return unbound(canne_peche_vue(v), "outil", CORDE, CUIR, VOILE, LIEGE, BOUCHON_ROUGE, FER)


@kit.model("rod_handle_nue", ground=None, seed=seed_of("rod_handle"), tags=TAGS)
def rod_handle_nue(v):
    """The same for the rod the game holds, that of games/gestes3d: the bare cane and its empty reel. In the place
    of rod_handle."""
    found = importlib.util.spec_from_file_location("gestures_models", GESTURES)
    gestures = importlib.util.module_from_spec(found)
    found.loader.exec_module(gestures)
    m = unbound(gestures.rod_handle(v), "tool", CORDE, CUIR)
    m.socket("grip", T.translate(0, 0.17, 0), T.rotate_y(math.pi / 2))      # where the hand is
    return m


# ---------------------------------------------------------------------- the hafts alone
@kit.model("hachette_pierre_vue_manche", ground=None, seed=seed_of("hachette_pierre_vue"), tags=TAGS)
def hachette_pierre_vue_manche(v):
    """The haft of the hatchet in hand, waiting for its head: in the place of hachette_pierre_vue."""
    return unbound(hachette_pierre_vue(v), "outil", CORDE, CUIR, SILEX)


@kit.model("pioche_vue_manche", ground=None, seed=PICK_SEED, tags=TAGS)
def pioche_vue_manche(v):
    """The haft of the pick in hand, waiting for its head: in the place of pioche_vue."""
    return unbound(pioche_vue(v), "outil", CORDE, CUIR, SILEX)


@kit.model("scie_vue_manche", ground=None, seed=SAW_SEED, tags=TAGS)
def scie_vue_manche(v):
    """The frame of the saw in hand, waiting for its blade: in the place of scie_vue."""
    return unbound(scie_vue(v), "outil", CORDE, CUIR, ECORCE, SILEX_SCIE, SILEX_VIF)


@kit.model("maillet_vue_manche", ground=None, seed=seed_of("maillet_vue"), tags=TAGS)
def maillet_vue_manche(v):
    """The handle of the mallet in hand, waiting for its head: in the place of maillet_vue."""
    return unbound(maillet_vue(v), "outil", CORDE, CUIR, BOIS_DUR, BOIS_DUR_BOUT)
